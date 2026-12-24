#!/usr/bin/env python3
"""Atomic authoritative hub -> Provider v3 domain publication.

Domain Refresh is address authority, not provider repair. A successful run:
1. resolves the current terminal only from authoritative hub/channel/redirect sources;
2. persists that terminal in provider-overrides, provider-domain-history and provider-hubs;
3. reconciles only domain-routing derivatives connected to the previous terminal;
4. rebuilds managed CONFIG DATA and projects explicit old->current host moves into
   existing provider-owned runtime Lego for changed/stale Provider v3 bundles;
5. republishes changed bundles with their existing source-qualified namespace;
6. leaves every byte outside those domain-owned PROVIDER.* blocks (especially all
   CORE.* Lego) unchanged.

Manifest/release version synchronization is intentionally performed by the workflow
after this transaction, once the domain mutation and Provider CONFIG rebuild pass.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import copy
import hashlib
import json
import re
import urllib.parse
from pathlib import Path
from typing import Any

import materialize_provider_v3_all as allmat
import refresh_authoritative_hub_domains as refresh
import resolve_provider_hubs as resolver
from current_provider_scope import projection_active_provider_ids
from provider_materialization_generation import materialization_generation
from validate_domain_refresh_transaction import has_fresh_rollback_evidence
from provider_patch_blocks import (
    decode_managed_data,
    owned_span,
    replace_provider_fix,
    strip_managed_fix,
    validate_managed_fixes,
)

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "provider-overrides.json"
REGISTRY_PATH = ROOT / "provider-hubs.json"
HISTORY_PATH = ROOT / "provider-domain-history.json"
MANIFEST_PATH = ROOT / "manifest.json"
CATALOG_PATH = ROOT / "provider_catalog.json"
MATERIALIZATION_PATH = ROOT / "provider-v3-materialization.json"
STATIC_KNOWLEDGE_PATH = ROOT / "automation" / "provider-v3-static-knowledge.json"
PROVIDERS_DIR = ROOT / "providers"

DOMAIN_PATCH_FIELDS = {
    "official_site",
    "official_hub",
    "domain_substitutions",
    "replacements",
    "runtime_domain_replacements",
    # These are executable same-provider address authorities. Domain Refresh may
    # rotate only hosts explicitly mapped old -> current; route paths stay intact.
    "proof_search_bases",
    "proof_detail_bases",
    # Domain-owned subset only: validator permits host-only changes for known
    # site-root keys / base pools inside each provider Lego options object.
    "provider_lego_options",
}


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise SystemExit(f"{path}: object required")
    return value


def write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def canonical(value: object) -> str:
    return str(value or "").strip().casefold()


def active_publication_documents() -> tuple[
    dict[str, Any],
    dict[str, Any],
    dict[str, tuple[dict[str, Any], str]],
]:
    """Resolve exact active Global+France publication rows.

    Global publication authority remains manifest.json. Strict France-only
    identities remain first-class rows in provider_catalog.json and are never
    inserted into Global. The materialization ledger is the active union, so
    Domain Refresh must use the same identity set before it can rewrite CONFIG
    bytes or judge publication drift.
    """
    manifest = load(MANIFEST_PATH)
    catalog = load(CATALOG_PATH)
    publication: dict[str, tuple[dict[str, Any], str]] = {}

    for row in manifest.get("scrapers") or []:
        if not isinstance(row, dict):
            continue
        provider_id = canonical(row.get("id"))
        if not provider_id:
            continue
        if provider_id in publication:
            raise RuntimeError(f"duplicate Global provider identity: {provider_id}")
        publication[provider_id] = (row, "global-manifest")

    for record in catalog.get("providers") or []:
        if not isinstance(record, dict):
            continue
        scraper = record.get("scraper")
        projections = record.get("projections")
        if not isinstance(scraper, dict) or not isinstance(projections, dict):
            continue
        if projections.get("general") is not False or projections.get("vf") is not True:
            continue
        provider_id = canonical(record.get("canonicalId") or scraper.get("id"))
        if not provider_id:
            raise RuntimeError("France-only catalogue row has no provider identity")
        if provider_id in publication:
            raise RuntimeError(
                f"{provider_id}: France-only catalogue identity collides with Global"
            )
        publication[provider_id] = (scraper, "france-only-catalog")

    active_ids = set(projection_active_provider_ids())
    missing = sorted(active_ids - set(publication))
    if missing:
        raise RuntimeError(
            "Domain Refresh active projection authority missing providers: "
            + ",".join(missing)
        )
    active_publication = {
        provider_id: publication[provider_id]
        for provider_id in sorted(active_ids)
    }
    return manifest, catalog, active_publication


def domain_host(value: object) -> str:
    raw = str(value or "").strip()
    if not raw:
        return ""
    return resolver.host(raw if "://" in raw else f"https://{raw}")


def _authoritative_hub_configs(config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return hub configs where provider-hubs.json outranks legacy embedded config.

    resolve_provider_hubs.merge_hub_registry historically starts from
    provider-overrides.official_domain_hubs and then uses setdefault for the curated
    registry. That permits stale embedded values to shadow a newer registry row.
    Domain Refresh must invert that authority: curated provider-hubs is the current
    address registry; legacy-only entries remain available only when no curated row
    exists.
    """
    legacy = resolver.merge_hub_registry(config)
    clean_config = {"provider_patches": config.get("provider_patches") or {}}
    curated = resolver.merge_hub_registry(clean_config)
    legacy.update(curated)
    return legacy


def _registry_rows(registry: dict[str, Any]) -> dict[str, dict[str, Any]]:
    raw = registry.get("providers") or {}
    if isinstance(raw, dict):
        return {
            canonical(provider_id): row
            for provider_id, row in raw.items()
            if isinstance(row, dict) and canonical(provider_id)
        }
    if isinstance(raw, list):
        return {
            canonical(row.get("id")): row
            for row in raw
            if isinstance(row, dict) and canonical(row.get("id"))
        }
    raise SystemExit("provider-hubs.json providers must be object or array")


def _unique_urls(values: list[object]) -> list[str]:
    output: list[str] = []
    seen: set[str] = set()
    for raw in values:
        value = str(raw or "").strip()
        if not value or not resolver.is_http_url(value):
            continue
        identity = value.rstrip("/").casefold()
        if identity in seen:
            continue
        seen.add(identity)
        output.append(value)
    return output


def sync_registry_terminal(registry: dict[str, Any], provider_id: str, terminal: str) -> bool:
    """Persist current terminal while retaining older curated direct fallbacks."""
    rows = _registry_rows(registry)
    row = rows.get(canonical(provider_id))
    if not isinstance(row, dict):
        return False
    terminal = str(terminal or "").strip().rstrip("/")
    if not resolver.is_http_url(terminal):
        return False
    terminal_host = domain_host(terminal)
    if not terminal_host:
        return False

    authority = canonical(row.get("direct_authority"))
    pinned_direct = str(row.get("direct") or "").strip().rstrip("/")
    if authority == "operator_pin" and resolver.is_http_url(pinned_direct):
        if pinned_direct.casefold() != terminal.casefold():
            raise RuntimeError(
                f"{provider_id}: refuses observed terminal {terminal!r}; "
                f"registry operator_pin is pinned to {pinned_direct!r}"
            )

    normalized = terminal + "/"
    before = json.dumps(row, ensure_ascii=False, sort_keys=True)
    old_direct = row.get("direct")
    old_candidates = list(row.get("direct_candidates") or [])

    # A manual lifecycle/authority decision outranks passive Domain observation.
    # Keep newly observed terminals as bounded forensic candidates, but never
    # resurrect them as current authority until the manual-off reason is cleared
    # by an explicit requalification step.
    manual_off_reason = str(row.get("manual_off_reason") or "").strip()
    row["direct"] = None if manual_off_reason else normalized
    row["direct_candidates"] = _unique_urls([normalized, old_direct, *old_candidates])
    if (
        authority == "explicit_current"
        and pinned_direct
        and pinned_direct.casefold() != terminal.casefold()
    ):
        row["direct_authority_source"] = "domain-refresh-authoritative-source"
        row["direct_authority_observed_at"] = resolver.now_iso().split("T", 1)[0]

    allowed: list[str] = []
    for value in [terminal_host, *(row.get("allowed_terminal_hosts") or [])]:
        item = domain_host(value)
        if item and item not in allowed:
            allowed.append(item)
    for value in row["direct_candidates"]:
        item = domain_host(value)
        if item and item not in allowed:
            allowed.append(item)
    row["allowed_terminal_hosts"] = allowed
    return before != json.dumps(row, ensure_ascii=False, sort_keys=True)


def sync_registry_discovered_sources(
    registry: dict[str, Any],
    provider_id: str,
    observations: list[dict[str, Any]],
) -> bool:
    """Persist bounded fallback address feeds discovered from trusted hubs.

    Newly discovered sources are registry knowledge only on this transaction.
    They cannot authorize a provider terminal until a later Domain Refresh sees
    them in the pre-run registry, preserving the existing fail-closed authority
    validation.
    """
    rows = _registry_rows(registry)
    row = rows.get(canonical(provider_id))
    if not isinstance(row, dict):
        return False
    before = json.dumps(row, ensure_ascii=False, sort_keys=True)
    sources = [dict(source) for source in (row.get("sources") or []) if isinstance(source, dict)]
    existing = {
        (
            canonical(source.get("type")),
            str(source.get("url") or "").strip().rstrip("/").casefold(),
        )
        for source in sources
    }
    for observation in observations:
        if not isinstance(observation, dict) or observation.get("discovered_address_source") is not True:
            continue
        source_type = canonical(observation.get("source_type"))
        url = str(observation.get("url") or "").strip().rstrip("/")
        if source_type != "telegram_public" or not resolver.is_http_url(url):
            continue
        key = (source_type, url.casefold())
        if key in existing:
            continue
        sources.append({
            "type": "telegram_public",
            "url": url,
            "priority": int(observation.get("source_priority") or 90),
            "role": "fallback",
            "resolver": "latest_telegram_domain",
            "purpose": "Official address fallback discovered from authoritative hub link",
            "discovery": "authoritative_hub_link",
            "discovered_from": str(observation.get("discovered_from") or "").strip(),
        })
        existing.add(key)
    row["sources"] = sources
    return before != json.dumps(row, ensure_ascii=False, sort_keys=True)


def _rewrite_connected_domain_map(
    mapping: dict[str, Any],
    before_host: str,
    next_host: str,
) -> bool:
    """Redirect only chains that actually lead to the previous site terminal."""
    if not next_host:
        return False
    original = json.dumps(mapping, ensure_ascii=False, sort_keys=True)
    edges = {
        domain_host(source): domain_host(target)
        for source, target in mapping.items()
        if domain_host(source) and domain_host(target)
    }

    def reaches_previous(value: object) -> bool:
        current = domain_host(value)
        seen: set[str] = set()
        for _ in range(16):
            if not current or current in seen:
                return False
            if current == before_host:
                return True
            seen.add(current)
            current = edges.get(current, "")
        return False

    for source in list(mapping):
        source_host = domain_host(source)
        if source_host == next_host:
            # A current terminal can never be a replacement source. Keeping it
            # would recreate fs27 -> fs16 style rollback cycles.
            mapping.pop(source, None)
            continue
        if before_host and reaches_previous(mapping.get(source)):
            mapping[source] = next_host

    if before_host and before_host != next_host:
        mapping[before_host] = next_host
    return original != json.dumps(mapping, ensure_ascii=False, sort_keys=True)


def _rewrite_domain_url(value: object, rewrites: dict[str, str]) -> object:
    if not isinstance(value, str) or not resolver.is_http_url(value):
        return value
    try:
        parsed = urllib.parse.urlparse(value)
    except ValueError:
        return value
    source_host = str(parsed.hostname or "").casefold()
    target_host = rewrites.get(source_host)
    if not target_host or target_host == source_host:
        return value
    port = f":{parsed.port}" if parsed.port else ""
    return urllib.parse.urlunparse((
        parsed.scheme or "https",
        target_host + port,
        parsed.path,
        parsed.params,
        parsed.query,
        parsed.fragment,
    )).rstrip("/")


def _rewrite_domain_url_list(values: object, rewrites: dict[str, str]) -> tuple[object, bool]:
    if not isinstance(values, list):
        return values, False
    output: list[Any] = []
    seen: set[str] = set()
    changed = False
    for raw in values:
        rewritten = _rewrite_domain_url(raw, rewrites)
        if rewritten != raw:
            changed = True
        key = json.dumps(rewritten, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if key in seen:
            changed = True
            continue
        seen.add(key)
        output.append(rewritten)
    return output, changed


def reject_unproven_historical_rollback(
    item: dict[str, Any],
    patch: dict[str, Any],
    history_row: dict[str, Any],
) -> bool:
    """Reject historical terminal rollback before any structured DATA mutation.

    The final transaction validator already enforces this policy. Repeating the
    same bounded predicate here prevents a known-stale terminal from being
    written/rematerialized for minutes only to be rejected at the final gate.
    """
    terminal = str(item.get("official_site") or "").strip().rstrip("/")
    current = str(patch.get("official_site") or "").strip().rstrip("/")
    if not terminal or not current or terminal.casefold() == current.casefold():
        return False
    historical = {
        str(row.get("url") or "").strip().rstrip("/").casefold()
        for row in history_row.get("previous") or []
        if isinstance(row, dict) and str(row.get("url") or "").strip()
    }
    if terminal.casefold() not in historical:
        return False
    if has_fresh_rollback_evidence(item, terminal):
        return False
    item["status"] = "hub_unresolved"
    item["reason"] = "historical_terminal_requires_fresh_authoritative_evidence"
    item["historical_rollback_rejected"] = True
    item["publication_authority"] = False
    return True


def sync_patch_domain_authority(
    patch: dict[str, Any],
    cfg: dict[str, Any],
    terminal: str,
) -> list[str]:
    """Update only address-authority DATA and its execution-domain derivatives."""
    changed: list[str] = []
    before_site = str(patch.get("official_site") or "").strip().rstrip("/")
    next_site = str(terminal or "").strip().rstrip("/")
    before_host = domain_host(before_site)
    next_host = domain_host(next_site)
    if not next_site or not next_host:
        return changed

    if before_site != next_site:
        patch["official_site"] = next_site
        changed.append("official_site")

    hub = str(cfg.get("hub") or "").strip().rstrip("/")
    if hub and str(patch.get("official_hub") or "").strip().rstrip("/") != hub:
        patch["official_hub"] = hub
        changed.append("official_hub")

    # Runtime domain substitution is the execution authority consumed by the
    # ProviderBase DATA model. Ensure old terminal URLs can follow the new site.
    for name in ("runtime_domain_replacements", "domain_substitutions"):
        mapping = patch.get(name)
        if not isinstance(mapping, dict):
            # Do not mutate a provider merely by observing its already-current
            # terminal. Create execution-domain memory only when an actual
            # terminal rotation needs an old-host -> new-host edge.
            if not before_host or before_host == next_host:
                continue
            mapping = {}
            patch[name] = mapping
        if _rewrite_connected_domain_map(mapping, before_host, next_host):
            changed.append(name)

    # Build-time replacements are preserved if present, but Domain Refresh does
    # not invent a new textual-rewrite layer solely for a domain move.
    replacements = patch.get("replacements")
    if isinstance(replacements, dict) and _rewrite_connected_domain_map(
        replacements, before_host, next_host
    ):
        changed.append("replacements")

    # Reconcile every executable same-provider address that is explicitly mapped
    # to the current terminal. This also repairs stale derivatives left by an
    # earlier partial Domain transaction even when official_site is already current.
    rewrites = _domain_runtime_rewrites(patch)
    if rewrites:
        for field in ("proof_search_bases", "proof_detail_bases"):
            rewritten, field_changed = _rewrite_domain_url_list(patch.get(field), rewrites)
            if field_changed:
                patch[field] = rewritten
                changed.append(field)

        provider_lego_options = patch.get("provider_lego_options")
        if isinstance(provider_lego_options, dict):
            site_keys = {
                "base", "site", "referer", "referrer", "origin",
                "base_url", "baseUrl", "site_url", "siteUrl",
            }
            site_list_keys = {"bases"}
            lego_changed = False
            for options in provider_lego_options.values():
                if not isinstance(options, dict):
                    continue
                for key in site_keys:
                    raw = options.get(key)
                    rewritten = _rewrite_domain_url(raw, rewrites)
                    if rewritten != raw:
                        options[key] = rewritten
                        lego_changed = True
                for key in site_list_keys:
                    rewritten, list_changed = _rewrite_domain_url_list(options.get(key), rewrites)
                    if list_changed:
                        options[key] = rewritten
                        lego_changed = True
            if lego_changed:
                changed.append("provider_lego_options")

    return sorted(set(changed))


def _domain_runtime_rewrites(patch: dict[str, Any]) -> dict[str, str]:
    """Return only explicit old-site -> current-site host migrations."""
    current_host = domain_host(patch.get("official_site"))
    if not current_host:
        return {}
    rewrites: dict[str, str] = {}
    for name in ("runtime_domain_replacements", "domain_substitutions"):
        mapping = patch.get(name)
        if not isinstance(mapping, dict):
            continue
        for source, target in mapping.items():
            source_host = domain_host(source)
            target_host = domain_host(target)
            if source_host and source_host != current_host and target_host == current_host:
                rewrites[source_host] = current_host
    return rewrites


def _replace_domain_host_tokens(text: str, rewrites: dict[str, str]) -> str:
    output = text
    for source, target in sorted(rewrites.items(), key=lambda item: -len(item[0])):
        pattern = rf"(?<![A-Za-z0-9.-]){re.escape(source)}(?![A-Za-z0-9.-])"
        output = re.sub(pattern, target, output, flags=re.IGNORECASE)
    return output


def project_domain_owned_provider_legos(
    text: str,
    provider_id: str,
    config_fix_id: str,
    patch: dict[str, Any],
) -> tuple[str, list[str]]:
    """Project explicit domain migrations into the provider-owned pre-Core region.

    Older published bundles can contain provider runtime code that predates managed
    PROVIDER.* Lego ownership. Domain Refresh may still migrate an explicitly
    authorized old host there, but it may not alter CONFIG (rebuilt separately)
    or any byte at/after the global Core boundary.
    """
    rewrites = _domain_runtime_rewrites(patch)
    if not rewrites:
        return text, []

    boundary = "/* NUVIO_GLOBAL_CORE_START_BOUNDARY_V1 */"
    if text.count(boundary) != 1:
        raise RuntimeError(
            f"{provider_id}: domain runtime projection requires one Core boundary"
        )
    boundary_at = text.index(boundary)
    config_span = owned_span(text, config_fix_id)
    if config_span is None or config_span[1] > boundary_at:
        raise RuntimeError(f"{provider_id}: CONFIG is not inside provider-owned pre-Core region")

    region = text[:boundary_at]
    core_suffix = text[boundary_at:]
    prefix = f"PROVIDER.{provider_id.upper()}."
    changed: list[str] = []
    provider_fix_ids: list[str] = []
    for fix_id in validate_managed_fixes(text):
        if fix_id == config_fix_id or not fix_id.startswith(prefix):
            continue
        span = owned_span(text, fix_id)
        if span is None or span[1] > boundary_at:
            continue
        provider_fix_ids.append(fix_id)
        before_block = text[span[0]:span[1]]
        if _replace_domain_host_tokens(before_block, rewrites) != before_block:
            changed.append(fix_id)

    # Detect historical raw runtime bytes separately so evidence can show when a
    # pre-managed provider runtime needed a host-only projection.
    raw_region = region
    for fix_id in [config_fix_id, *provider_fix_ids]:
        raw_region = strip_managed_fix(raw_region, fix_id)
    if _replace_domain_host_tokens(raw_region, rewrites) != raw_region:
        changed.append(f"PROVIDER.{provider_id.upper()}.RAW.DOMAIN")

    # CONFIG contains the old host as a substitution key by design. Never rewrite
    # that key. Project only the bytes before/after its managed span.
    projected_region = (
        _replace_domain_host_tokens(region[:config_span[0]], rewrites)
        + region[config_span[0]:config_span[1]]
        + _replace_domain_host_tokens(region[config_span[1]:], rewrites)
    )
    return projected_region + core_suffix, changed


def _strip_domain_owned_blocks(text: str, fix_ids: list[str]) -> str:
    output = text
    for fix_id in sorted(set(fix_ids)):
        output = strip_managed_fix(output, fix_id)
    return output


def _config_fix_id(text: str, provider_id: str) -> str:
    fix_ids = validate_managed_fixes(text)
    expected = f"PROVIDER.{provider_id.upper()}.CONFIG.V1"
    if expected in fix_ids:
        return expected
    matches = [
        fix_id
        for fix_id in fix_ids
        if fix_id.startswith("PROVIDER.") and fix_id.endswith(".CONFIG.V1")
    ]
    if len(matches) != 1:
        raise RuntimeError(f"{provider_id}: CONFIG Lego cardinality={len(matches)}")
    return matches[0]


def _data_digest(data: dict[str, Any]) -> str:
    raw = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


# DOMAIN_REFRESH_SOURCE_QUALIFIED_PUBLICATION_V3
def _safe_fragment(value: object) -> str:
    import re
    cleaned = re.sub(r"[^a-zA-Z0-9._-]+", "-", str(value or "").strip()).strip(".-")
    return cleaned[:120] or "provider"


def source_qualified_provider_name(provider_id: str, old_path: Path, digest: str) -> str:
    """Preserve the accepted generation's filename stage while rotating its hash."""
    parts = old_path.stem.split("--")
    if len(parts) >= 3:
        source = parts[-2]
        if source.endswith("-audit-quarantine"):
            source = source[: -len("-audit-quarantine")] or "nuvio"
        return f"{_safe_fragment(provider_id.casefold())}--{_safe_fragment(source)}--{digest[:16]}.js"
    return f"{_safe_fragment(provider_id.casefold())}-{digest[:16]}.js"


def _normalized_domain_projection(data: dict[str, Any]) -> dict[str, Any]:
    """Extract only provider-domain DATA owned by Domain Refresh."""
    def normalized_url(value: object) -> str:
        return str(value or "").strip().rstrip("/")

    substitutions = data.get("domainSubstitutions")
    if not isinstance(substitutions, dict):
        substitutions = {}
    return {
        "officialSite": normalized_url(data.get("officialSite")),
        "knownSite": normalized_url(data.get("knownSite")),
        "officialHub": normalized_url(data.get("officialHub")),
        "domainSubstitutions": {
            str(source or "").strip().casefold(): str(target or "").strip().casefold()
            for source, target in substitutions.items()
            if str(source or "").strip() and str(target or "").strip()
        },
    }


DOMAIN_CONFIG_DATA_FIELDS = ("officialSite", "knownSite", "officialHub", "domainSubstitutions")
DOMAIN_CONFIG_DOMAIN_DERIVED_URL_FIELDS = ("observedUrls", "origins")


def _project_domain_url_values(values: list[Any], rewrites: dict[str, str]) -> list[Any]:
    return [
        _replace_domain_host_tokens(str(value), rewrites)
        if isinstance(value, str)
        else value
        for value in values
    ]


def _stable_unique_domain_values(values: list[Any]) -> list[Any]:
    output: list[Any] = []
    seen: set[str] = set()
    for value in values:
        key = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if key in seen:
            continue
        seen.add(key)
        output.append(value)
    return output


def _selective_domain_url_projection(
    published_values: list[Any],
    expected_values: list[Any],
    rewrites: dict[str, str],
) -> list[Any] | None:
    """Project only mismatched URL positions explained by explicit host authority.

    Historical origins can legitimately remain in the structured model even when
    their host also appears in old->current substitution memory.  Rewriting the
    whole list would collapse that history.  Equal positions therefore stay
    byte-stable; only a mismatched position may move when its exact value reaches
    the expected value through the explicit Domain map.
    """
    if len(published_values) != len(expected_values):
        return None
    projected: list[Any] = []
    for published_value, expected_value in zip(published_values, expected_values):
        if published_value == expected_value:
            projected.append(published_value)
            continue
        if not isinstance(published_value, str) or not isinstance(expected_value, str):
            return None
        if _replace_domain_host_tokens(published_value, rewrites) != expected_value:
            return None
        projected.append(expected_value)
    return projected


def project_domain_owned_config_runtime_urls(
    published: dict[str, Any],
    expected: dict[str, Any],
    patch: dict[str, Any],
) -> dict[str, Any]:
    """Reconcile domain-derived CONFIG URL lists without rewriting route knowledge.

    observedUrls/origins also carry historical and third-party route evidence, so
    Domain Refresh may not blindly apply every runtime substitution to them.
    Change a field only when the exact structured-model delta is fully explained
    by the explicit old->current host map:
      - forward repair: rewriting published values yields expected values;
      - recovery: rewriting expected values yields the published values produced
        by the former over-broad projection.
    Every other mismatch remains outside Domain ownership and is left fail-closed
    for the full static audit / owning pipeline.
    """
    output = copy.deepcopy(published)
    rewrites = _domain_runtime_rewrites(patch)
    if not rewrites:
        return output
    for key in DOMAIN_CONFIG_DOMAIN_DERIVED_URL_FIELDS:
        published_values = published.get(key)
        expected_values = expected.get(key)
        if not isinstance(published_values, list) or not isinstance(expected_values, list):
            continue
        if published_values == expected_values:
            continue
        selective_forward = _selective_domain_url_projection(
            published_values,
            expected_values,
            rewrites,
        )
        forward = _project_domain_url_values(published_values, rewrites)
        deduped_forward = _stable_unique_domain_values(forward)
        prior_overprojection = _project_domain_url_values(expected_values, rewrites)
        recovered_prior_overprojection = (
            _stable_unique_domain_values(prior_overprojection)
            == _stable_unique_domain_values(published_values)
        )
        if (
            selective_forward == expected_values
            or forward == expected_values
            or deduped_forward == expected_values
            or prior_overprojection == published_values
            or recovered_prior_overprojection
        ):
            output[key] = copy.deepcopy(expected_values)
    return output


def project_domain_owned_config_data(
    published: dict[str, Any],
    expected: dict[str, Any],
) -> dict[str, Any]:
    """Overlay only Domain Refresh-owned CONFIG DATA onto published bytes."""
    # DOMAIN_CONFIG_DATA_OWNERSHIP_V1
    output = copy.deepcopy(published)
    for key in DOMAIN_CONFIG_DATA_FIELDS:
        if key in expected or key in output:
            output[key] = copy.deepcopy(expected.get(key))
    return output


def provider_domain_projection_drift_ids(provider_ids: list[str]) -> list[str]:
    """Find stale published CONFIG domain DATA without treating it as provider repair.

    A prior Domain Refresh can leave structured authority current while the
    content-addressed bundle still contains yesterday's site.  In that state no
    provider-overrides mutation occurs, so a changed-provider-only rebuild would
    stay idempotently wrong.  Compare only domain-owned projection fields and
    rematerialize those providers through the existing CONFIG-only path.
    """
    wanted = sorted(set(canonical(value) for value in provider_ids if canonical(value)))
    if not wanted:
        return []

    _manifest, _catalog, publication_by_id = active_publication_documents()
    overrides = load(CONFIG_PATH)
    static = load(STATIC_KNOWLEDGE_PATH)
    patches = overrides.get("provider_patches") or {}
    capabilities = overrides.get("provider_capabilities") or {}
    static_rows = static.get("providers") or {}
    drift: list[str] = []

    for provider_id in wanted:
        publication = publication_by_id.get(provider_id)
        entry = publication[0] if publication is not None else None
        patch = patches.get(provider_id) if isinstance(patches, dict) else None
        capability = capabilities.get(provider_id) if isinstance(capabilities, dict) else None
        static_row = static_rows.get(provider_id) if isinstance(static_rows, dict) else None
        if not all(isinstance(value, dict) for value in (entry, patch, capability, static_row)):
            continue

        rel = str(entry.get("filename") or "")
        path = ROOT / rel
        if not rel.startswith("providers/") or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        fix_id = _config_fix_id(text, provider_id)
        published = decode_managed_data(text, fix_id)

        model = allmat.provider_model(provider_id, patch, capability, static_row)
        expected = allmat.build_provider_data_model(
            provider_id,
            entry,
            known_site=model.get("knownSite"),
            provider_model=model,
        )
        if _normalized_domain_projection(published) != _normalized_domain_projection(expected):
            drift.append(provider_id)
            continue
        projected_urls = project_domain_owned_config_runtime_urls(published, expected, patch)
        if any(
            projected_urls.get(key) != published.get(key)
            for key in DOMAIN_CONFIG_DOMAIN_DERIVED_URL_FIELDS
        ):
            drift.append(provider_id)
    return drift


def provider_domain_runtime_projection_drift_ids(provider_ids: list[str]) -> list[str]:
    """Find stale explicit old-site hosts inside provider-owned runtime Lego."""
    wanted = sorted(set(canonical(value) for value in provider_ids if canonical(value)))
    if not wanted:
        return []
    _manifest, _catalog, publication_by_id = active_publication_documents()
    overrides = load(CONFIG_PATH)
    patches = overrides.get("provider_patches") or {}
    drift: list[str] = []
    for provider_id in wanted:
        publication = publication_by_id.get(provider_id)
        entry = publication[0] if publication is not None else None
        patch = patches.get(provider_id) if isinstance(patches, dict) else None
        if not isinstance(entry, dict) or not isinstance(patch, dict):
            continue
        rewrites = _domain_runtime_rewrites(patch)
        if not rewrites:
            continue
        rel = str(entry.get("filename") or "")
        path = ROOT / rel
        if not rel.startswith("providers/") or not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        config_fix_id = _config_fix_id(text, provider_id)
        projected, changed = project_domain_owned_provider_legos(
            text, provider_id, config_fix_id, patch
        )
        if changed and projected != text:
            drift.append(provider_id)
    return drift


def rebuild_provider_configs(provider_ids: list[str]) -> list[dict[str, str]]:
    """Rebuild only Domain-owned CONFIG DATA for changed providers, preserving Core and non-domain DATA."""
    if not provider_ids:
        return []
    manifest, catalog, publication_by_id = active_publication_documents()
    overrides = load(CONFIG_PATH)
    materialization = load(MATERIALIZATION_PATH)
    static = load(STATIC_KNOWLEDGE_PATH)

    active_ids = set(publication_by_id)
    material_rows = [row for row in materialization.get("providers") or [] if isinstance(row, dict)]
    material_ids = {canonical(row.get("provider")) for row in material_rows if canonical(row.get("provider"))}
    if len(material_rows) != len(active_ids):
        raise RuntimeError(
            "domain publication requires complete active Global+France materialization: "
            f"publication={len(active_ids)} materialization={len(material_rows)}"
        )
    if material_ids != active_ids:
        raise RuntimeError(
            "domain publication active identity mismatch: "
            f"missing={sorted(active_ids-material_ids)} extra={sorted(material_ids-active_ids)}"
        )

    material_by_id = {canonical(row.get("provider")): row for row in material_rows}
    patches = overrides.get("provider_patches") or {}
    capabilities = overrides.get("provider_capabilities") or {}
    static_rows = static.get("providers") or {}
    updates: list[dict[str, str]] = []

    for provider_id in sorted(set(canonical(value) for value in provider_ids if canonical(value))):
        publication = publication_by_id.get(provider_id)
        entry = publication[0] if publication is not None else None
        entry_authority = publication[1] if publication is not None else ""
        report = material_by_id.get(provider_id)
        patch = patches.get(provider_id)
        capability = capabilities.get(provider_id)
        static_row = static_rows.get(provider_id)
        if not all(isinstance(value, dict) for value in (entry, report, patch, capability, static_row)):
            raise RuntimeError(f"{provider_id}: incomplete Provider v3 structured state")

        model = allmat.provider_model(provider_id, patch, capability, static_row)
        expected_data = allmat.build_provider_data_model(
            provider_id,
            entry,
            known_site=model.get("knownSite"),
            provider_model=model,
        )

        old_rel = str(entry.get("filename") or "")
        old_path = ROOT / old_rel
        if not old_rel.startswith("providers/") or not old_path.is_file():
            raise RuntimeError(f"{provider_id}: published provider missing: {old_rel}")
        before = old_path.read_text(encoding="utf-8")
        fix_id = _config_fix_id(before, provider_id)
        before_span = owned_span(before, fix_id)
        if before_span is None:
            raise RuntimeError(f"{provider_id}: CONFIG span missing")
        previous_data = decode_managed_data(before, fix_id)
        if canonical(previous_data.get("providerId")) != provider_id:
            raise RuntimeError(f"{provider_id}: CONFIG providerId mismatch")
        data = project_domain_owned_config_data(previous_data, expected_data)
        data = project_domain_owned_config_runtime_urls(data, expected_data, patch)
        if canonical(data.get("providerId")) != provider_id:
            raise RuntimeError(f"{provider_id}: domain CONFIG projection changed providerId")

        payload = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        after = replace_provider_fix(
            before,
            fix_id,
            f"const NIAKVIO_PROVIDER_MODEL = Object.freeze({payload});",
            data=data,
        )
        after, runtime_fix_ids = project_domain_owned_provider_legos(
            after, provider_id, fix_id, patch
        )
        validate_managed_fixes(after)

        # Domain-only rebuilds start from already published fixed-point bytes.
        # Canonicalize the replacement through the same safe minimizer used by
        # publication, then re-check the Core/outside-CONFIG byte invariant below.
        before_fixed = allmat.minimize_text(before)
        if before_fixed.text != before:
            raise RuntimeError(
                f"{provider_id}: published provider is not minimizer fixed-point before CONFIG rebuild"
            )
        minimized = allmat.minimize_text(after)
        allmat.validate_transform(after, minimized.text)
        after = minimized.text
        validate_managed_fixes(after)

        after_span = owned_span(after, fix_id)
        if after_span is None:
            raise RuntimeError(f"{provider_id}: CONFIG span lost")
        expected_runtime_projection, _ = project_domain_owned_provider_legos(
            before, provider_id, fix_id, patch
        )
        expected_runtime_projection = allmat.minimize_text(expected_runtime_projection).text
        if strip_managed_fix(expected_runtime_projection, fix_id) != strip_managed_fix(after, fix_id):
            raise RuntimeError(
                f"{provider_id}: domain refresh changed bytes beyond CONFIG + authorized provider host projection"
            )

        raw = after.encode("utf-8")
        digest = hashlib.sha256(raw).hexdigest()
        new_rel = f"providers/{source_qualified_provider_name(provider_id, old_path, digest)}"
        new_path = ROOT / new_rel
        new_path.write_bytes(raw)
        entry["filename"] = new_rel
        if entry_authority not in {"global-manifest", "france-only-catalog"}:
            raise RuntimeError(f"{provider_id}: unknown publication authority {entry_authority!r}")
        report["file"] = new_rel
        report["sha256"] = digest
        report["providerDataSha256"] = _data_digest(data)
        if old_path != new_path and old_path.exists():
            old_path.unlink()
        updates.append({
            "provider": provider_id,
            "from": old_rel,
            "to": new_rel,
            "runtimeFixes": ",".join(runtime_fix_ids),
        })

    materialization["generation"] = materialization_generation(material_rows)
    materialization["providerCount"] = len(active_ids)
    materialization["activeProviderIdentityCount"] = len(active_ids)
    materialization["expectedProviderCount"] = len(active_ids)
    materialization["domainAuthorityOnlyUpdate"] = True
    materialization["domainAuthorityUpdatedProviders"] = [row["provider"] for row in updates]
    write(MANIFEST_PATH, manifest)
    write(CATALOG_PATH, catalog)
    write(MATERIALIZATION_PATH, materialization)
    return updates


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="health-output/provider-hub-report.json")
    parser.add_argument("--changes-output", default="health-output/domain-site-changes.json")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--mode", choices=("quick", "deep"), default="quick")
    parser.add_argument("--include-disabled", action="store_true")
    parser.add_argument("--provider", action="append", default=[])
    args = parser.parse_args()

    config = load(CONFIG_PATH)
    registry = load(REGISTRY_PATH)
    history = load(HISTORY_PATH)
    history.setdefault("schema_version", 1)
    history_rows = history.setdefault("providers", {})
    if not isinstance(history_rows, dict):
        raise SystemExit("provider-domain-history.json providers must be object")

    _manifest_scope, _catalog_scope, active_publication = active_publication_documents()
    current_provider_ids = set(active_publication)
    if not current_provider_ids:
        raise SystemExit("domain refresh has no active providers")

    hubs = _authoritative_hub_configs(config)
    selected = {canonical(value) for value in args.provider if canonical(value)}
    outside_scope = selected - current_provider_ids
    if outside_scope:
        raise SystemExit(
            "domain refresh refuses historical/non-current provider selection: "
            + ",".join(sorted(outside_scope))
        )
    work: list[tuple[str, dict[str, Any], dict[str, Any]]] = []
    for provider_id, cfg in sorted(hubs.items()):
        if provider_id not in current_provider_ids:
            continue
        if selected and provider_id not in selected:
            continue
        if not refresh.has_domain_refresh_source(cfg, args.mode):
            continue
        disabled = str(cfg.get("manifest_status") or "").casefold() in {
            "désactivé",
            "desactive",
            "disabled",
        }
        if disabled and not args.include_disabled:
            continue
        work.append((provider_id, dict(cfg), history_rows.setdefault(provider_id, {})))

    report: dict[str, Any] = {
        "schema_version": 5,
        "generated_at": resolver.now_iso(),
        "mode": args.mode,
        "authority": "provider-hubs-authoritative-terminal",
        "terminal_validation_required": False,
        "scope_provider_count": len(selected or current_provider_ids),
        "providers": {},
        "applied": 0,
    }
    changed_provider_ids: list[str] = []
    registry_changed_ids: list[str] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.workers, 16))) as pool:
        futures = {
            pool.submit(
                refresh.resolve_authoritative_hub_domain,
                provider_id,
                cfg,
                history_row,
                args.mode,
                args.timeout,
            ): (provider_id, cfg, history_row)
            for provider_id, cfg, history_row in work
        }
        for future in concurrent.futures.as_completed(futures):
            provider_id, cfg, history_row = futures[future]
            try:
                item = future.result()
            except Exception as exc:  # fail closed per provider, keep the rest observable
                item = {
                    "provider_id": provider_id,
                    "status": "hub_unresolved",
                    "reason": "exception",
                    "terminal_probe_skipped": True,
                    "error": f"{type(exc).__name__}: {exc}",
                }

            if args.apply:
                discovery_registry_changed = sync_registry_discovered_sources(
                    registry,
                    provider_id,
                    list(item.get("sources") or []),
                )
                if discovery_registry_changed:
                    registry_changed_ids.append(provider_id)
                    item["discovered_sources_persisted"] = True

            if args.apply and item.get("status") == "site_authoritative":
                patches = config.get("provider_patches") or {}
                patch = patches.get(provider_id) if isinstance(patches, dict) else None
                if not isinstance(patch, dict):
                    item["status"] = "hub_unresolved"
                    item["reason"] = "missing_provider_patch_domain_refresh_may_not_add_provider"
                elif reject_unproven_historical_rollback(item, patch, history_row):
                    item["applied_patch_fields"] = []
                    item["registry_synced"] = False
                    print(
                        "FIELD_DOMAIN_HISTORICAL_ROLLBACK_REJECTED "
                        f"provider={provider_id} terminal={str(item.get('official_site') or '')} "
                        "stage=pre-mutation publication=false",
                        flush=True,
                    )
                else:
                    terminal = str(item.get("official_site") or "").strip().rstrip("/")
                    # Guard registry authority before mutating any provider patch DATA.
                    registry_changed = sync_registry_terminal(registry, provider_id, terminal)
                    patch_fields = sync_patch_domain_authority(patch, cfg, terminal)
                    if registry_changed:
                        registry_changed_ids.append(provider_id)
                    if patch_fields:
                        changed_provider_ids.append(provider_id)
                        refresh._update_history_on_change(history_row, item)
                        report["applied"] += 1
                    item["applied_patch_fields"] = patch_fields
                    item["registry_synced"] = registry_changed
            report["providers"][provider_id] = item

    bundle_updates: list[dict[str, str]] = []
    projection_drift_ids: list[str] = []
    if args.apply:
        # Persist structured authority first so projection drift is measured
        # against exactly the same DATA that will be committed.
        write(CONFIG_PATH, config)
        write(REGISTRY_PATH, registry)
        history["updated_at"] = resolver.now_iso()
        write(HISTORY_PATH, history)

        # DOMAIN_REFRESH_CURRENT_SCOPE_PROJECTION_DRIFT_V1
        # Projection repair is read-only with respect to structured authority:
        # compare current accepted DATA to published CONFIG for every current
        # provider, even when this run's network resolver is inconclusive. This
        # catches stale bundles such as an accepted explicit-current domain that
        # was persisted in DATA but never rematerialized into published bytes.
        projection_scope_ids = sorted(selected or current_provider_ids)
        config_projection_drift_ids = provider_domain_projection_drift_ids(projection_scope_ids)
        runtime_projection_drift_ids = provider_domain_runtime_projection_drift_ids(projection_scope_ids)
        projection_drift_ids = sorted(
            set(config_projection_drift_ids) | set(runtime_projection_drift_ids)
        )
        rebuild_ids = sorted(set(changed_provider_ids) | set(projection_drift_ids))
        bundle_updates = rebuild_provider_configs(rebuild_ids)
        from sync_manifest_projection_rows import sync as sync_manifest_projections
        sync_manifest_projections(check=False)

    changes = {
        "schema_version": 3,
        "changed": sorted(set(changed_provider_ids)),
        "registry_changed": sorted(set(registry_changed_ids)),
        "projection_drift": sorted(set(projection_drift_ids)),
        "runtime_projection_drift": sorted(set(runtime_projection_drift_ids if args.apply else [])),
        "bundle_updates": bundle_updates,
        "allowed_patch_fields": sorted(DOMAIN_PATCH_FIELDS),
        "core_mutation": False,
    }
    output = ROOT / args.output
    changes_output = ROOT / args.changes_output
    write(output, report)
    write(changes_output, changes)

    resolved = sum(
        1 for row in report["providers"].values() if row.get("status") == "site_authoritative"
    )
    unresolved = sum(
        1 for row in report["providers"].values() if row.get("status") == "hub_unresolved"
    )
    print(
        "FIELD_DOMAIN_REFRESH_V2 "
        f"scope={len(current_provider_ids)} resolved={resolved} unresolved={unresolved} "
        f"applied={len(set(changed_provider_ids))} "
        f"registry={len(set(registry_changed_ids))} "
        f"projection_drift={len(set(projection_drift_ids))} "
        f"runtime_projection_drift={len(set(runtime_projection_drift_ids if args.apply else []))} "
        f"bundles={len(bundle_updates)} terminal_probe=false core_mutation=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
