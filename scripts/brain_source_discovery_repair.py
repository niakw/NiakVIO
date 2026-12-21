#!/usr/bin/env python3
"""Brain bridge: source discovery -> override options -> materialize -> health proof.

This is not a standalone operator CLI.  The Brain repair loop calls
run_batch_source_discovery() for each batch.  Only providers whose current
materialized bytes pass the targeted deep health check keep the discovered
generic runtime Lego; all others are rolled back and re-materialized.
"""
from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
ORACLES = SCRIPTS / "brain_oracles"
PATCHES = SCRIPTS / "provider_patches"
for entry in (str(SCRIPTS), str(ORACLES), str(PATCHES)):
    if entry not in sys.path:
        sys.path.insert(0, entry)

from cloudflare_bypass import CloudflareBypassFetcher  # noqa: E402
from cloudflare_runtime_clearance import evidence_content_user_agent  # noqa: E402
from embed_source_discovery_runtime_v1 import apply as apply_discovery_lego  # noqa: E402
from provider_source_discovery import discover_provider_sources  # noqa: E402
from repair_identity_gate import automatic_repair_identity_gate  # noqa: E402

OVERRIDES = ROOT / "provider-overrides.json"
HUBS = ROOT / "provider-hubs.json"
HEALTH_CONFIG = ROOT / "health-config.json"
LEGO_SCRIPT = "scripts/provider_patches/embed_source_discovery_runtime_v1.py"
ALLOWED_PLACEHOLDERS = {"tmdbId", "id", "imdbId", "mediaType", "type", "season", "episode"}
AUTHORITY_FLAGS = ("publicationAuthority", "providerRepairCertified", "validatedRepair")


def cid(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def _load(path: Path, default: Any) -> Any:
    try:
        return json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, value: Any) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    os.replace(temp, path)


def _hub_patch(hubs: dict[str, Any], provider: str) -> dict[str, Any]:
    providers = hubs.get("providers") if isinstance(hubs, dict) and isinstance(hubs.get("providers"), dict) else {}
    value = providers.get(provider)
    if isinstance(value, dict):
        return value
    for key, item in providers.items():
        if cid(key) == provider and isinstance(item, dict):
            return item
    return {}


def site_for_provider(patch: dict[str, Any], hubs: dict[str, Any], provider: str) -> str:
    candidates: list[str] = []
    if isinstance(patch, dict):
        for key in ("official_site", "site", "base", "official_hub"):
            value = str(patch.get(key) or "").strip().rstrip("/")
            if value.startswith(("http://", "https://")):
                candidates.append(value)
    hub = _hub_patch(hubs, provider)
    for key in ("direct", "officialSite", "site", "base"):
        value = str(hub.get(key) or "").strip().rstrip("/")
        if value.startswith(("http://", "https://")):
            candidates.append(value)
    return candidates[0] if candidates else ""


def select_fixtures(fixtures_config: dict[str, Any], published_types: list[Any]) -> list[dict[str, Any]]:
    types = {cid(value) for value in (published_types or []) if cid(value)}
    selected: list[dict[str, Any]] = []

    def first(kind: str) -> dict[str, Any] | None:
        values = fixtures_config.get(kind) if isinstance(fixtures_config, dict) else None
        if isinstance(values, list):
            for item in values:
                if isinstance(item, dict) and str(item.get("tmdbId") or "").isdigit():
                    return copy.deepcopy(item)
        return None

    if not types or "movie" in types:
        fixture = first("movie")
        if fixture:
            fixture["mediaType"] = "movie"
            selected.append(fixture)
    tv_fixture = first("tv") if ("tv" in types or not types) else None
    if tv_fixture:
        tv_fixture["mediaType"] = "tv"
        selected.append(tv_fixture)
    elif "anime" in types or not types:
        anime = first("anime")
        if anime:
            anime["mediaType"] = "tv"
            selected.append(anime)
    if not selected:
        fallback = first("tv") or first("movie") or first("anime")
        if fallback:
            fallback["mediaType"] = "tv" if str(fallback.get("mediaType") or "").casefold() == "anime" else str(fallback.get("mediaType") or "movie").casefold()
            selected.append(fallback)
    return selected[:2]


def _route_supported(route: str) -> bool:
    text = str(route or "").strip()
    if not text.startswith("/") or "?" in text and "{" in text.split("?", 1)[1] and "q=" in text:
        return False
    lowered = text.casefold()
    if any(token in lowered for token in ("/api/", "/ajax", "/engine/", ".php", ".json", "search", "{query}", "{slug}", "{title}")):
        return False
    placeholders = {part.split("}", 1)[0] for part in text.split("{")[1:] if "}" in part}
    return bool(placeholders & {"tmdbId", "id"}) and placeholders <= ALLOWED_PLACEHOLDERS


def search_template_for(patch: dict[str, Any]) -> str:
    if not isinstance(patch, dict):
        return ""
    routes: list[str] = []
    for key in ("learned_routes", "candidate_learned_routes"):
        values = patch.get(key)
        if isinstance(values, list):
            routes.extend(str(item).strip() for item in values if str(item or "").strip())
    for route in routes:
        if not route.startswith("/") and not route.startswith(("http://", "https://")):
            continue
        if ".." in route or "//" in route.replace("://", "", 1):
            continue
        if any(token in route for token in ("{query}", "{search}", "{q}", "{title}")):
            return route
    return ""


def page_templates_for(patch: dict[str, Any], published_types: list[Any]) -> tuple[str, str]:
    movie_default = "/movies/{tmdbId}?streaming=true"
    tv_default = "/tv/{tmdbId}?streaming=true"
    existing = patch.get("provider_lego_options") if isinstance(patch, dict) else {}
    existing_options = existing.get(LEGO_SCRIPT) if isinstance(existing, dict) else {}
    routes: list[str] = []
    if isinstance(patch, dict):
        for key in ("learned_routes", "candidate_learned_routes"):
            values = patch.get(key)
            if isinstance(values, list):
                routes.extend(str(item).strip() for item in values if str(item or "").strip())
    for key in ("pageTemplate", "tvPageTemplate", "page_template", "tv_page_template"):
        if isinstance(existing_options, dict) and str(existing_options.get(key) or "").strip():
            routes.insert(0, str(existing_options[key]).strip())
    movie: str | None = None
    tv: str | None = None
    for route in routes:
        if not _route_supported(route):
            continue
        lowered = route.casefold()
        if movie is None and (
            "/movie" in lowered or lowered.startswith("/watch/movie") or lowered.startswith("/film")
        ) and "/tv" not in lowered and "/serie" not in lowered:
            movie = route
        if tv is None and (
            "/tv" in lowered or "/serie" in lowered or "/series" in lowered
            or "{season}" in route or "{episode}" in route
        ):
            tv = route
        if movie and tv:
            break
    return movie or movie_default, tv or tv_default


def _discovery_summary(report: dict[str, Any]) -> dict[str, Any]:
    working = report.get("workingSources") if isinstance(report.get("workingSources"), list) else []
    fixtures = []
    for row in report.get("fixtures") or []:
        if not isinstance(row, dict):
            continue
        fixtures.append({
            "tmdbId": str((row.get("fixture") or {}).get("tmdbId") or ""),
            "mediaType": str((row.get("fixture") or {}).get("mediaType") or ""),
            "pageStatus": int(row.get("pageStatus") or 0),
            "pageIdentityVerified": bool(row.get("pageIdentityVerified")),
            "searchTried": bool(row.get("searchTried")),
            "searchUsed": bool(row.get("searchUsed")),
            "discoveredSources": int(row.get("discoveredSources") or 0),
            "testedSources": int(row.get("testedSources") or 0),
            "workingSources": int(row.get("workingSources") or 0),
            "error": str(row.get("error") or ""),
        })
    return {
        "schemaVersion": 1,
        "kind": "brain-provider-source-discovery",
        "providerId": cid(report.get("providerId")),
        "discoveredSourceCount": int(report.get("discoveredSourceCount") or 0),
        "testedSourceCount": int(report.get("testedSourceCount") or 0),
        "workingSourceCount": len(working),
        "recommendedSourceTemplates": list(report.get("recommendedSourceTemplates") or [])[:8],
        "fixtures": fixtures,
        "generatedByBrain": True,
        "validatedRepair": False,
        "candidateMutationAllowed": False,
        **{flag: False for flag in AUTHORITY_FLAGS},
    }


def build_discovery_options(
    provider: str,
    patch: dict[str, Any],
    report: dict[str, Any],
    *,
    site_base: str,
    page_template: str,
    tv_page_template: str,
    timeout: int = 5,
    search_template: str = "",
) -> dict[str, Any] | None:
    suggested = report.get("suggestedLego") if isinstance(report.get("suggestedLego"), dict) else {}
    raw_options = suggested.get("options") if isinstance(suggested.get("options"), dict) else {}
    templates = [
        str(value).strip() for value in (raw_options.get("sourceTemplates") or [])
        if isinstance(value, str) and str(value).strip().startswith(("http://", "https://"))
    ][:4]
    if not templates:
        return None
    brand = ""
    if isinstance(patch, dict):
        brand = str(patch.get("brand") or patch.get("name") or patch.get("official_hub") or "").strip()
    options: dict[str, Any] = {
        "provider": cid(provider),
        "name": brand or str(raw_options.get("name") or cid(provider).replace("-", " ").title()),
        "siteBase": site_base.rstrip("/"),
        "pageTemplate": page_template,
        "tvPageTemplate": tv_page_template,
        "sourceTemplates": templates,
        "maxSources": max(4, min(12, len(templates) or 4)),
        "maxStreams": 3,
        "maxDepth": 2,
        "timeoutMs": max(3000, min(15000, int(timeout) * 1000)),
        "requireTitle": True,
        "dynamicSources": True,
    }
    search = str(raw_options.get("searchTemplate") or raw_options.get("search_template") or search_template or "").strip()
    if search:
        options["searchTemplate"] = search
    # Reuse the Lego's own validation before touching override DATA.
    apply_discovery_lego("", options, {"provider_id": cid(provider)})
    return options


def discover_provider_proposal(
    provider: str,
    patch: dict[str, Any],
    hubs: dict[str, Any],
    fixtures_config: dict[str, Any],
    *,
    fetcher_factory: Callable[[], Any] | None = None,
    discovery_fn: Callable[..., dict[str, Any]] = discover_provider_sources,
    max_sources: int = 6,
    max_probes: int = 8,
    timeout: int = 5,
    wait_ms: int = 25000,
    max_browser_fetches: int = 4,
) -> dict[str, Any]:
    provider = cid(provider)
    base = {"provider": provider, "status": "", "generatedByBrain": True, **{flag: False for flag in AUTHORITY_FLAGS}}
    patch = patch if isinstance(patch, dict) else {}
    scripts = [str(value) for value in (patch.get("provider_lego_scripts") or []) if str(value).strip()]
    if LEGO_SCRIPT in scripts:
        return {**base, "status": "already_configured"}
    if scripts:
        return {**base, "status": "has_provider_lego"}
    site_base = site_for_provider(patch, hubs, provider)
    fixtures = select_fixtures(fixtures_config, list(patch.get("published_types") or []))
    if not site_base:
        return {**base, "status": "no_site"}
    if not fixtures:
        return {**base, "status": "no_fixtures"}
    page_template, tv_page_template = page_templates_for(patch, list(patch.get("published_types") or []))
    search_template = search_template_for(patch)
    bypass: CloudflareBypassFetcher | None = None
    previous_user_agent = os.environ.get("NIAKVIO_CF_USER_AGENT")
    applied_user_agent = ""
    close: Callable[[], Any] | None = None
    report: dict[str, Any] = {}
    try:
        if fetcher_factory is not None:
            created = fetcher_factory()
            fetcher = getattr(created, "fetch", created)
            close = getattr(created, "close", None)
        else:
            if not str(previous_user_agent or "").strip():
                evidence_user_agent = evidence_content_user_agent(provider)
                if evidence_user_agent:
                    os.environ["NIAKVIO_CF_USER_AGENT"] = evidence_user_agent
                    applied_user_agent = evidence_user_agent
            bypass = CloudflareBypassFetcher(
                timeout=timeout,
                wait_ms=wait_ms,
                max_browser_fetches=max_browser_fetches,
            )
            fetcher = bypass.fetch
            close = bypass.close
        discovery_kwargs: dict[str, Any] = {
            "page_template": page_template,
            "tv_page_template": tv_page_template,
            "max_sources": max_sources,
            "max_probes": max_probes,
            "timeout": timeout,
            "fetcher": fetcher,
        }
        if search_template:
            discovery_kwargs["search_template"] = search_template
        report = discovery_fn(provider, site_base, fixtures, **discovery_kwargs)
    except Exception as error:  # discovery failure must not abort Brain
        return {**base, "status": "error", "error": f"{type(error).__name__}:{str(error)[:160]}", "siteBase": site_base}
    finally:
        if applied_user_agent:
            if previous_user_agent is None:
                os.environ.pop("NIAKVIO_CF_USER_AGENT", None)
            else:
                os.environ["NIAKVIO_CF_USER_AGENT"] = previous_user_agent
        if close:
            try:
                close()
            except Exception:
                pass
    bypass_stats = dict(bypass.stats) if bypass is not None else {}
    summary = _discovery_summary(report)
    summary["bypass"] = bypass_stats
    if summary["workingSourceCount"] <= 0:
        return {
            **base,
            "status": "no_working_source",
            "siteBase": site_base,
            "pageTemplate": page_template,
            "tvPageTemplate": tv_page_template,
            "searchTemplate": search_template,
            "discovery": summary,
        }
    try:
        options = build_discovery_options(
            provider,
            patch,
            report,
            site_base=site_base,
            page_template=page_template,
            tv_page_template=tv_page_template,
            timeout=timeout,
            search_template=search_template,
        )
    except Exception as error:
        return {
            **base,
            "status": "invalid_options",
            "error": f"{type(error).__name__}:{str(error)[:160]}",
            "siteBase": site_base,
            "discovery": summary,
        }
    if not options:
        return {**base, "status": "no_options", "siteBase": site_base, "discovery": summary}
    return {
        **base,
        "status": "ready",
        "siteBase": site_base,
        "pageTemplate": page_template,
        "tvPageTemplate": tv_page_template,
        "searchTemplate": search_template,
        "options": options,
        "discovery": summary,
    }


def apply_discovery_options(
    overrides_path: Path | str,
    provider: str,
    options: dict[str, Any],
) -> dict[str, Any]:
    path = Path(overrides_path)
    provider = cid(provider)
    data = _load(path, {})
    if not isinstance(data, dict):
        raise ValueError("provider overrides root must be an object")
    patches = data.setdefault("provider_patches", {})
    if not isinstance(patches, dict):
        raise ValueError("provider_patches must be an object")
    existing_patch = patches.get(provider)
    patch = existing_patch if isinstance(existing_patch, dict) else {}
    previous_scripts = copy.deepcopy(patch.get("provider_lego_scripts")) if "provider_lego_scripts" in patch else None
    previous_options_exists = "provider_lego_options" in patch
    previous_options = copy.deepcopy(patch.get("provider_lego_options")) if previous_options_exists else None
    scripts = [str(value) for value in (patch.get("provider_lego_scripts") or []) if str(value).strip()]
    if LEGO_SCRIPT not in scripts:
        scripts.append(LEGO_SCRIPT)
    patch["provider_lego_scripts"] = scripts
    options_map = patch.get("provider_lego_options") if isinstance(patch.get("provider_lego_options"), dict) else {}
    options_map = copy.deepcopy(options_map)
    options_map[LEGO_SCRIPT] = copy.deepcopy(options)
    patch["provider_lego_options"] = options_map
    patches[provider] = patch
    _write_json(path, data)
    return {
        "provider": provider,
        "patchExisted": isinstance(existing_patch, dict),
        "scripts": previous_scripts,
        "optionsExisted": previous_options_exists,
        "options": previous_options,
    }


def rollback_discovery_options(overrides_path: Path | str, provider: str, backup: dict[str, Any]) -> bool:
    path = Path(overrides_path)
    provider = cid(provider)
    data = _load(path, {})
    if not isinstance(data, dict):
        return False
    patches = data.get("provider_patches")
    if not isinstance(patches, dict):
        return False
    patch = patches.get(provider)
    if not isinstance(patch, dict):
        return False
    if backup.get("scripts") is None:
        patch.pop("provider_lego_scripts", None)
    else:
        patch["provider_lego_scripts"] = copy.deepcopy(backup.get("scripts"))
    options = patch.get("provider_lego_options")
    if not backup.get("optionsExisted"):
        if isinstance(options, dict):
            options = copy.deepcopy(options)
            options.pop(LEGO_SCRIPT, None)
            if options:
                patch["provider_lego_options"] = options
            else:
                patch.pop("provider_lego_options", None)
        else:
            patch.pop("provider_lego_options", None)
    else:
        restored = backup.get("options")
        patch["provider_lego_options"] = copy.deepcopy(restored) if isinstance(restored, dict) else {}
    if not backup.get("patchExisted") and not patch:
        patches.pop(provider, None)
    _write_json(path, data)
    return True


def playable_count(result: dict[str, Any]) -> int:
    evidence = result.get("evidence") if isinstance(result.get("evidence"), dict) else {}
    values = [int(evidence.get("streams_playable") or 0)]
    for test in result.get("tests") or []:
        if isinstance(test, dict):
            values.append(int(test.get("streams_playable") or 0))
    return max(values or [0])


def health_provider_passed(health: dict[str, Any], provider: str) -> bool:
    target = cid(provider)
    for result in health.get("results") or []:
        if not isinstance(result, dict):
            continue
        key = str(result.get("key") or "")
        if cid(key.split(":", 1)[-1].split("::", 1)[0]) != target:
            continue
        identity_ok, _reason = automatic_repair_identity_gate(result)
        if playable_count(result) > 0 and identity_ok:
            return True
    return False


def run_targeted_health(
    provider_ids: list[str],
    work_dir: Path | str,
    *,
    timeout: int = 180,
    runner: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    stage_dir = work_dir / "stage"
    output_dir = work_dir / "health"
    targets_file = work_dir / "targets.json"
    _write_json(targets_file, {"targets": [{"id": value} for value in sorted(provider_ids)]})
    run_command = runner or subprocess.run

    def invoke(command: list[str], env: dict[str, str], command_timeout: int) -> Any:
        return run_command(
            command,
            cwd=str(ROOT),
            env=env,
            timeout=command_timeout,
            capture_output=True,
            text=True,
        )

    try:
        stage_result = invoke(
            [sys.executable, "scripts/stage_published.py", "--stage", str(stage_dir), "--include-file", str(targets_file)],
            os.environ.copy(),
            max(30, min(120, timeout)),
        )
    except Exception as error:
        return {"ok": False, "error": f"stage_error:{type(error).__name__}", "health": {}}
    if int(getattr(stage_result, "returncode", 1) or 0) != 0:
        return {"ok": False, "error": "stage_failed", "health": {}}
    env = os.environ.copy()
    env.update({
        "NUVIO_STAGE": str(stage_dir),
        "NUVIO_CANDIDATES_PATH": str(stage_dir / "candidates.json"),
        "NUVIO_HEALTH_OUTPUT": str(output_dir),
        "NUVIO_HEALTH_RESULTS_FILENAME": "health-results.json",
        "NUVIO_HEALTH_CONCURRENCY": str(os.environ.get("NUVIO_HEALTH_CONCURRENCY") or "3"),
        "NUVIO_HEALTH_CONFIG": str(HEALTH_CONFIG),
    })
    try:
        health_result = invoke(["node", "scripts/health_check.mjs", "--deep"], env, timeout)
    except Exception as error:
        return {"ok": False, "error": f"health_error:{type(error).__name__}", "health": {}}
    report_path = output_dir / "health-results.json"
    health = _load(report_path, {})
    if not isinstance(health, dict) or not health:
        return {
            "ok": False,
            "error": f"health_failed_rc_{int(getattr(health_result, 'returncode', 1) or 0)}",
            "health": {},
        }
    return {"ok": True, "health": health, "stage": str(stage_dir), "output": str(output_dir)}


def _default_materialize(provider_ids: list[str]) -> None:
    targets = sorted({cid(value) for value in provider_ids if cid(value)})
    if not targets:
        return
    for provider in targets:
        subprocess.run(
            [sys.executable, "scripts/reconcile_provider_domain_metadata.py", "--rebuild", "--provider", provider],
            cwd=str(ROOT), check=True, capture_output=True, text=True,
        )
        subprocess.run(
            [sys.executable, "scripts/materialize_provider_v3_one.py", provider],
            cwd=str(ROOT), check=True, capture_output=True, text=True,
        )
    command = [sys.executable, "scripts/reconcile_targeted_provider_publication.py"]
    for provider in targets:
        command.extend(["--provider", provider])
    subprocess.run(command, cwd=str(ROOT), check=True, capture_output=True, text=True)
    subprocess.run(
        [sys.executable, "scripts/validate_published_provider_config.py"],
        cwd=str(ROOT), check=True, capture_output=True, text=True,
    )


def synthetic_accepted_row(provider: str, proposal: dict[str, Any]) -> dict[str, Any]:
    discovery = copy.deepcopy(proposal.get("discovery") or {})
    templates = proposal.get("sourceTemplates") or (proposal.get("options") or {}).get("sourceTemplates") or []
    return {
        "provider": cid(provider),
        "source": "brain-source-discovery",
        "acceptedProgram": {},
        "sourceDiscovery": discovery,
        "v3ProgramPersistence": {
            "status": "compiled",
            "source": "brain-source-discovery",
            "discoverySourceTemplates": len(templates),
        },
    }


def run_batch_source_discovery(
    batch: list[str],
    work_dir: Path | str,
    *,
    overrides_path: Path | str = OVERRIDES,
    hubs_path: Path | str = HUBS,
    health_config_path: Path | str = HEALTH_CONFIG,
    max_providers: int = 8,
    budget_seconds: int = 100,
    max_sources: int = 6,
    max_probes: int = 8,
    timeout: int = 5,
    wait_ms: int = 25000,
    max_browser_fetches: int = 4,
    health_timeout: int = 180,
    materialize_fn: Callable[[list[str]], None] | None = None,
    fetcher_factory: Callable[[], Any] | None = None,
    discovery_fn: Callable[..., dict[str, Any]] = discover_provider_sources,
    health_runner: Callable[..., Any] | None = None,
    health_checker: Callable[[dict[str, Any], str], bool] = health_provider_passed,
    log: Callable[[str], None] | None = None,
) -> dict[str, Any]:
    """Discover sources for eligible batch providers and keep only health-proven options."""
    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)
    overrides = _load(Path(overrides_path), {})
    patches = overrides.get("provider_patches") if isinstance(overrides, dict) and isinstance(overrides.get("provider_patches"), dict) else {}
    hubs = _load(Path(hubs_path), {})
    health_config = _load(Path(health_config_path), {})
    fixtures_config = health_config.get("fixtures") if isinstance(health_config, dict) else {}
    fixtures_config = fixtures_config if isinstance(fixtures_config, dict) else {}
    emit = log or (lambda line: print(line, flush=True))

    eligible: list[str] = []
    seen: set[str] = set()
    for raw in batch:
        provider = cid(raw)
        if not provider or provider in seen:
            continue
        seen.add(provider)
        patch = patches.get(provider) if isinstance(patches, dict) else {}
        patch = patch if isinstance(patch, dict) else {}
        if patch.get("provider_lego_scripts"):
            continue
        if not site_for_provider(patch, hubs, provider):
            continue
        if not select_fixtures(fixtures_config, list(patch.get("published_types") or [])):
            continue
        eligible.append(provider)
        if len(eligible) >= max(0, int(max_providers)):
            break

    report: dict[str, Any] = {
        "schemaVersion": 1,
        "kind": "brain-batch-source-discovery",
        "provider": "brain",
        "attemptedProviders": [],
        "preparedProviders": [],
        "acceptedProviders": [],
        "rolledBackProviders": [],
        "proposals": [],
        "skippedEligibleCount": 0,
        **{flag: False for flag in AUTHORITY_FLAGS},
    }
    if not eligible:
        return report
    started = time.monotonic()
    backups: dict[str, dict[str, Any]] = {}
    proposals: dict[str, dict[str, Any]] = {}
    for provider in eligible:
        if time.monotonic() - started >= max(1, int(budget_seconds)):
            report["skippedEligibleCount"] += 1
            emit(f"FIELD_PROVIDER_BRAIN_SOURCE_DISCOVERY provider={provider} status=budget_skipped")
            break
        report["attemptedProviders"].append(provider)
        proposal = discover_provider_proposal(
            provider,
            patches.get(provider) if isinstance(patches.get(provider), dict) else {},
            hubs,
            fixtures_config,
            fetcher_factory=fetcher_factory,
            discovery_fn=discovery_fn,
            max_sources=max_sources,
            max_probes=max_probes,
            timeout=timeout,
            wait_ms=wait_ms,
            max_browser_fetches=max_browser_fetches,
        )
        proposals[provider] = proposal
        discovery = proposal.get("discovery") if isinstance(proposal.get("discovery"), dict) else {}
        bypass = discovery.get("bypass") if isinstance(discovery.get("bypass"), dict) else {}
        emit(
            "FIELD_PROVIDER_BRAIN_SOURCE_DISCOVERY "
            f"provider={provider} status={proposal.get('status')} "
            f"discovered={int(discovery.get('discoveredSourceCount') or 0)} "
            f"tested={int(discovery.get('testedSourceCount') or 0)} "
            f"working={int(discovery.get('workingSourceCount') or 0)} "
            f"cf_detected={int(bypass.get('cloudflareDetected') or 0)} "
            f"browser_attempts={int(bypass.get('browserAttempts') or 0)} "
            f"browser_ok={int(bypass.get('browserSuccesses') or 0)} "
            f"browser_fail={int(bypass.get('browserFailures') or 0)} "
            f"error={proposal.get('error') or 'none'} "
            "generated_by_brain=true"
        )
        report["proposals"].append({key: value for key, value in proposal.items() if key != "options"})
        if proposal.get("status") != "ready" or not isinstance(proposal.get("options"), dict):
            continue
        try:
            backups[provider] = apply_discovery_options(overrides_path, provider, proposal["options"])
            report["preparedProviders"].append(provider)
        except Exception as error:
            proposal["status"] = "apply_error"
            proposal["error"] = f"{type(error).__name__}:{str(error)[:160]}"
            emit(f"FIELD_PROVIDER_BRAIN_SOURCE_DISCOVERY provider={provider} status=apply_error error={proposal['error']}")

    prepared = sorted(backups)
    if not prepared:
        return report
    materialize = materialize_fn or _default_materialize
    try:
        materialize(prepared)
    except Exception as error:
        report["error"] = f"materialize_failed:{type(error).__name__}"
        for provider in prepared:
            rollback_discovery_options(overrides_path, provider, backups[provider])
        try:
            materialize(prepared)
        except Exception:
            report["error"] += ":rollback_materialize_failed"
        report["rolledBackProviders"] = prepared
        report["preparedProviders"] = []
        return report

    discovery_work = work_dir / "source-discovery"
    health_result = run_targeted_health(prepared, discovery_work, timeout=health_timeout, runner=health_runner)
    report["healthOk"] = bool(health_result.get("ok"))
    if health_result.get("error"):
        report["healthError"] = str(health_result.get("error") or "")
    health = health_result.get("health") if isinstance(health_result.get("health"), dict) else {}
    accepted: list[str] = []
    rolled_back: list[str] = []
    for provider in prepared:
        if health_result.get("ok") and health_checker(health, provider):
            accepted.append(provider)
        else:
            rollback_discovery_options(overrides_path, provider, backups[provider])
            rolled_back.append(provider)
    if rolled_back:
        try:
            materialize(rolled_back)
        except Exception as error:
            report["error"] = (str(report.get("error") or "") + f" rollback_materialize_failed:{type(error).__name__}").strip()
    report["acceptedProviders"] = sorted(accepted)
    report["rolledBackProviders"] = sorted(rolled_back)
    report["preparedProviders"] = sorted(rolled_back)
    proposal_rows = {
        cid(row.get("provider")): row for row in report["proposals"]
        if isinstance(row, dict) and cid(row.get("provider"))
    }
    for provider in accepted:
        row = proposal_rows.get(provider)
        if row is None:
            row = {"provider": provider}
            report["proposals"].append(row)
        row["status"] = "accepted"
        row["sourceTemplates"] = list((proposals[provider].get("options") or {}).get("sourceTemplates") or [])
    return report
