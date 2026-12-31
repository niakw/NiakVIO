#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
import json
import re
import unicodedata
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "manifest.json"
VF_MANIFEST = ROOT / "vf/manifest.json"
PROVENANCE = ROOT / "PROVENANCE.json"
OVERRIDES = ROOT / "provider-overrides.json"
HUBS = ROOT / "provider-hubs.json"
TYPE_POLICY = ROOT / "provider-type-policy.json"
HEALTH_CONFIG = ROOT / "health-config.json"
HISTORICAL_CAPABILITY_FLOOR = ROOT / "tests/fixtures/provider-production-5.21.0-capabilities.json"
WORK = ROOT / ".provider-onboarding"

import sys
sys.path.insert(0, str(ROOT / "scripts"))
import provider_base_store as base_store  # noqa: E402
from apply_provider_overrides import apply_overrides  # noqa: E402
from provider_byte_stability import verify_bytes  # noqa: E402
from generate_language_manifests import france_only_catalog_rows  # noqa: E402
from sanitize_provider_v3_core_metadata_routes import derive_runtime_family  # noqa: E402


def load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def norm_id(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw:
        raise ValueError("provider id is required")
    return base_store.canonical_id(raw)


def refuse_non_provider_archive(provider_id: str, request: dict[str, Any]) -> None:
    """Fail closed before staging, domain exploration or candidate generation.

    Historical cultural media can remain in provider-old/ without re-entering
    a streaming catalogue merely because an archive file returns HTTP 200.
    """
    policy = load_json(ROOT / "provider-exclusion-policy.json", None)
    if not isinstance(policy, dict) or policy.get("reentryAllowed") is not False:
        raise ValueError("provider non-provider exclusion policy unavailable")
    excluded = [row for row in policy.get("providers") or [] if isinstance(row, dict)]
    excluded_ids = {base_store.canonical_id(row.get("id")) for row in excluded}
    kind = str(request.get("entityKind") or request.get("entity_kind") or "").strip().lower().replace("-", "_")
    refused_kinds = {str(value).strip().lower().replace("-", "_")
                     for value in policy.get("excludedEntityKinds") or []}
    strategy = str(request.get("strategy") or "").strip().lower()
    def fold_name(value: object) -> str:
        value = unicodedata.normalize("NFD", str(value or "")).lower()
        return "".join(char for char in value if not unicodedata.combining(char))
    requested_name = fold_name(request.get("name") or provider_id)
    excluded_phrases = [
        fold_name(value) for value in policy.get("excludedNamePhrases") or []
        if str(value or "").strip()
    ]
    if not excluded_phrases:
        raise ValueError("provider non-provider exclusion name policy unavailable")
    excluded_by_name = any(phrase in requested_name for phrase in excluded_phrases)
    urls = [str(request.get(field) or "") for field in
            ("hub", "hub_url", "direct", "direct_url", "telegram", "telegram_url", "api", "api_url")]
    for item in request.get("sources") or []:
        if isinstance(item, dict):
            urls.append(str(item.get("url") or ""))
    blocked_hosts = {
        str(host).strip().lower()
        for row in excluded
        for host in row.get("blockedHosts") or []
    }
    blocked_host_found = any(
        urlsplit(url).hostname and any(
            urlsplit(url).hostname.lower() == host
            or urlsplit(url).hostname.lower().endswith("." + host)
            for host in blocked_hosts
        )
        for url in urls if url.startswith(("https://", "http://"))
    )
    if (provider_id in excluded_ids or kind in refused_kinds or excluded_by_name
            or blocked_host_found or strategy == "open_archive_public_domain"):
        raise ValueError(
            f"{provider_id}: public library, cinemathèque or institutional media archive "
            "is outside NiakVIO's streaming-provider product scope"
        )


CREDENTIAL_REASON = "requires_operator_credentials_or_login"
CREDENTIAL_FLAG_KEYS = {
    "requires_login", "login_required", "needs_login", "login_only",
    "requires_credentials", "credentials_required", "needs_credentials",
    "requires_operator_credentials", "operator_credentials_required",
    "requires_operator_secrets", "requires_secrets", "secrets_required",
    "requires_auth", "auth_required", "authenticated_only",
    "requires_account", "account_required", "requires_subscription",
}
CREDENTIAL_VALUE_TOKENS = {
    "login", "login_required", "requires_login", "account", "account_required",
    "credentials", "credentials_required", "operator_credentials",
    "requires_operator_credentials", "operator_secrets", "secrets",
    "secrets_required", "auth", "auth_required", "authenticated",
    "requires_credentials", "requires_account", "requires_auth",
    "operator_credentials_or_login", "disabled_requires_operator_credentials",
}
CREDENTIAL_TEXT_MARKERS = (
    "requires_login", "login_required", "requires_operator_credentials",
    "operator_credentials", "requires_credentials", "credentials_required",
    "secrets_required", "requires_secrets", "auth_required", "requires_auth",
)
CREDENTIAL_URL_FIELDS = (
    "login", "login_url", "loginUrl", "auth", "auth_url", "authUrl",
    "credentials", "credentials_url", "credentialsUrl",
)
LOGIN_PATHS = {
    "/login", "/signin", "/sign-in", "/connexion", "/auth/login",
    "/account/login", "/members/login", "/user/login",
}


def _credential_value_required(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        token = value.strip().casefold().replace("-", "_").replace(" ", "_")
        return token in CREDENTIAL_VALUE_TOKENS or token in {"1", "true", "yes", "required"}
    return False


def _snake_key(value: Any) -> str:
    text = re.sub(r"(?<=[a-z0-9])([A-Z])", r"_\1", str(value or ""))
    return text.strip().casefold().replace("-", "_")


def _credential_reason_from_mapping(provider_id: str, value: Any) -> str:
    if not isinstance(value, dict):
        return ""
    for key, item in value.items():
        normalized_key = _snake_key(key)
        if normalized_key in CREDENTIAL_FLAG_KEYS and _credential_value_required(item):
            return f"flag:{normalized_key}"
        if normalized_key in {
            "access", "access_model", "auth", "authentication",
            "requirement", "requirements", "requires", "required", "mode", "value",
        }:
            if isinstance(item, dict):
                nested = _credential_reason_from_mapping(provider_id, item)
                if nested:
                    return nested
            elif _credential_value_required(item):
                return f"provider:{normalized_key}"
    for field in CREDENTIAL_URL_FIELDS:
        if str(value.get(field) or "").strip():
            return f"field:{field}"

    def check_url(raw: Any) -> str:
        text = str(raw or "").strip()
        if not text:
            return ""
        try:
            parsed = urlsplit(text)
        except ValueError:
            return ""
        path = (parsed.path or "").rstrip("/").casefold()
        if path in LOGIN_PATHS or any(path.startswith(prefix + "/") for prefix in LOGIN_PATHS):
            return "login_route"
        return ""

    for field in ("hub", "hub_url", "direct", "direct_url", "telegram", "telegram_url", "api", "api_url"):
        if check_url(value.get(field)):
            return f"url:{field}"
    for field in ("routes", "routeHints", "route_hints"):
        for raw in parse_list(value.get(field)):
            if raw.strip().startswith(("http://", "https://")):
                if check_url(raw):
                    return f"route:{field}"
            else:
                path = "/" + raw.strip().lstrip("/").split("?", 1)[0].rstrip("/").casefold()
                if path in LOGIN_PATHS or any(path.startswith(prefix + "/") for prefix in LOGIN_PATHS):
                    return f"route:{field}"
    for field in ("sources", "hub_sources", "providerBlocks", "provider_blocks"):
        raw_rows = value.get(field)
        if not isinstance(raw_rows, list):
            continue
        for row in raw_rows:
            if not isinstance(row, dict):
                continue
            if check_url(row.get("url")) or check_url(row.get("direct")) or check_url(row.get("api")):
                return f"source:{field}"
            nested = _credential_reason_from_mapping(provider_id, row)
            if nested:
                return nested
    for field in (
        "blocker", "blockers", "reason", "reasons", "activation_blockers",
        "requiredAccess", "required_access", "requiredAccessReason",
        "required_access_reason", "verdict", "status", "failureClass",
        "failure_class",
    ):
        raw = value.get(field)
        texts: list[str] = []
        if isinstance(raw, list):
            texts = [str(item or "").strip().casefold() for item in raw]
        elif raw not in (None, ""):
            texts = [str(raw).strip().casefold()]
        if any(marker in text for text in texts for marker in CREDENTIAL_TEXT_MARKERS):
            return f"marker:{field}"
    return ""


def operator_credential_reason(
    provider_id: str, request: dict[str, Any], report: dict[str, Any] | None = None,
) -> str:
    """Return the first login/operator-credential signal, or an empty string."""
    reason = _credential_reason_from_mapping(provider_id, request)
    if not reason and isinstance(report, dict):
        policy = report.get("policy")
        if isinstance(policy, dict):
            reason = _credential_reason_from_mapping(provider_id, policy)
        providers = report.get("providers")
        if not reason and isinstance(providers, list):
            for row in providers:
                if isinstance(row, dict) and norm_id(row.get("id")) == provider_id:
                    reason = _credential_reason_from_mapping(provider_id, row)
                    if not reason and isinstance(row.get("clients"), dict):
                        for client_row in row["clients"].values():
                            reason = _credential_reason_from_mapping(provider_id, client_row)
                            if reason:
                                break
                    if reason:
                        break
        if not reason:
            reason = _credential_reason_from_mapping(provider_id, report)
    return reason


def refuse_operator_credential_provider(
    provider_id: str, request: dict[str, Any], report: dict[str, Any] | None = None,
) -> None:
    """Fail closed before onboarding any provider that needs login or secrets.

    HDFull was archived after a secret preflight was discovered to be the only
    path to activation. New providers with credential requirements must stay
    out of the catalogue and pending queues instead of waiting for an operator.
    """
    reason = operator_credential_reason(provider_id, request, report)
    if reason:
        raise ValueError(
            f"{provider_id}: provider requires login or operator credentials "
            f"({reason}); onboarding refused, history only"
        )


CREDENTIAL_ARCHIVE_REASON = "disabled_requires_operator_credentials"
CREDENTIAL_ARCHIVE_NOTE = (
    "Archived: this provider requires an account or login, so it is disabled "
    "and kept in historical archive only."
)


def archived_credential_provider(provider_id: str) -> bool:
    lifecycle = load_json(ROOT / "automation/provider-disabled-lifecycle.json", {})
    archived = lifecycle.get("archived") if isinstance(lifecycle, dict) else {}
    row = archived.get(norm_id(provider_id)) if isinstance(archived, dict) else None
    return isinstance(row, dict) and str(row.get("reason") or "") in {
        CREDENTIAL_ARCHIVE_REASON, "disabled_requires_login",
    }


def archive_operator_credential_provider(
    provider_id: str,
    current: dict[str, Any],
    report: dict[str, Any],
    credential_detail: str = "",
) -> bool:
    """Disable and archive a provider whose Lab revealed a login requirement.

    The onboarding transaction must settle in terminal history (`provider-old/`)
    instead of leaving a disabled pending row. No secret is requested or stored.
    """
    provider_id = norm_id(provider_id)
    scope = normalized_scope(current.get("scope") or "global")
    target_manifest_path = VF_MANIFEST if scope == "france" else MANIFEST
    manifest = load_json(target_manifest_path, {})
    row = next(
        (
            item for item in manifest.get("scrapers") or []
            if isinstance(item, dict) and norm_id(item.get("id")) == provider_id
        ),
        None,
    )
    if not isinstance(row, dict):
        if archived_credential_provider(provider_id):
            print(
                "FIELD_PROVIDER_ONBOARDING_FINAL "
                f"id={provider_id} active=false scope={scope} "
                f"authority=archived reason={CREDENTIAL_ARCHIVE_REASON} idempotent=true"
            )
            return False
        raise ValueError(
            f"{provider_id}: missing staged {scope} manifest row during finalize"
        )

    now = datetime.now(timezone.utc)
    day = now.date()
    disabled_at = day.isoformat()
    purge_after = (day + timedelta(days=7)).isoformat()
    row["enabled"] = False
    row["disabledReason"] = CREDENTIAL_ARCHIVE_REASON
    row["disabledAt"] = disabled_at
    row["purgeAfter"] = purge_after
    row["lifecycleState"] = "disabled-retained"
    write_json(target_manifest_path, manifest)

    overrides = load_json(OVERRIDES, {})
    patch = (overrides.get("provider_patches") or {}).get(provider_id)
    if not isinstance(patch, dict):
        raise ValueError(f"{provider_id}: missing provider override row during finalize")
    patch.setdefault("manifest_overrides", {})["enabled"] = False
    notes = patch.get("notes") if isinstance(patch.get("notes"), list) else []
    if CREDENTIAL_ARCHIVE_NOTE not in notes:
        notes.append(CREDENTIAL_ARCHIVE_NOTE)
    patch["notes"] = notes
    capability = (overrides.get("provider_capabilities") or {}).get(provider_id)
    if isinstance(capability, dict):
        capability["validation"] = CREDENTIAL_ARCHIVE_REASON
    write_json(OVERRIDES, overrides)

    hubs = load_json(HUBS, {})
    hub_row = (hubs.get("providers") or {}).get(provider_id) if isinstance(hubs, dict) else None
    if isinstance(hub_row, dict):
        hub_row["manifest_status"] = "Archivé"
        write_json(HUBS, hubs)

    type_policy = load_json(TYPE_POLICY, {})
    if isinstance(type_policy, dict) and isinstance(type_policy.get("providers"), dict):
        if type_policy["providers"].pop(provider_id, None) is not None:
            write_json(TYPE_POLICY, type_policy)

    provenance = load_json(PROVENANCE, {})
    prov = (provenance.get("providers") or {}).get(provider_id)
    if not isinstance(prov, dict):
        raise ValueError(f"{provider_id}: missing provenance during finalize")
    prov["checked_at"] = now.isoformat()
    prov["check_mode"] = "onboarding_quick"
    prov["check_status"] = CREDENTIAL_ARCHIVE_REASON
    prov["activation_eligible"] = False
    prov["strict_activation_eligible"] = False
    prov["runtime_evidence_eligible"] = False
    prov["activation_mode"] = CREDENTIAL_ARCHIVE_REASON
    prov["activation_blockers"] = ["requires_operator_credentials_or_login"]
    lab = prov.get("onboarding_quick_lab") if isinstance(prov.get("onboarding_quick_lab"), dict) else {}
    lab.update({
        "credential_blocker": credential_detail or "lab_revealed_login",
        "all_playable": False,
        "safety_pass": bool((report.get("policy") or {}).get("safety_blocking_pass", True)),
        "scope": scope,
        "full_ok_claimed": False,
        "strict_activation_eligible": False,
        "runtime_evidence_eligible": False,
    })
    prov["onboarding_quick_lab"] = lab
    write_json(PROVENANCE, provenance)

    import manage_provider_lifecycle as lifecycle
    result = lifecycle.archive_onboarding_credential_provider(provider_id, day=day)
    print(
        "FIELD_PROVIDER_ONBOARDING_FINAL "
        f"id={provider_id} active=false scope={scope} "
        f"authority=archived reason={CREDENTIAL_ARCHIVE_REASON} "
        f"archived={str(result.get('archived')).lower()} "
        f"idempotent={str(result.get('idempotent', False)).lower()} "
        f"credential={credential_detail or 'lab_revealed_login'}"
    )
    return False


PENDING_VALIDATION_ROUTE_REASONS = {
    "observed_identity_executable_routes",
}


def pending_validation_routes(request: dict[str, Any], routes: list[str]) -> list[str]:
    """Expose only strong Route Discovery output to disabled pending validation.

    These routes stay proof-neutral: the provider remains disabled/pending and
    routeProofVersion stays zero. They exist solely so the current-byte census
    can execute the candidate and gather causal network/media evidence.
    """
    evidence = request.get("routeDiscoveryEvidence")
    if not isinstance(evidence, dict):
        return []
    reason = str(evidence.get("reason") or "").strip()
    if reason not in PENDING_VALIDATION_ROUTE_REASONS:
        return []
    try:
        route_count = int(evidence.get("routeCount") or 0)
    except (TypeError, ValueError):
        return []
    if route_count <= 0:
        return []
    out: list[str] = []
    for value in routes:
        route = str(value or "").strip()
        if (
            route
            and route not in out
            and base_store.provider_route_is_validation_candidate(route)
        ):
            out.append(route)
    return out[: min(24, route_count)]


def pending_runtime_family(strategy: str, routes: list[str]) -> str:
    """Classify only the executable pending plan, never unproven candidate routes."""
    model = {
        "strategy": str(strategy or "unknown").strip().casefold(),
        "sourceRuntimeFamily": "unknown",
        "routes": [str(value or "").strip() for value in routes if str(value or "").strip()],
    }
    return derive_runtime_family(model, respect_current=False)


def historical_formats(provider_id: str) -> list[str]:
    """Retain known manifest-format capability when an old ID is re-onboarded.

    The historical fixture is a metadata floor, not current playback proof.
    Explicit request formats always win; this fallback only prevents an
    onboarding transaction from silently erasing known format capability.
    """
    payload = load_json(HISTORICAL_CAPABILITY_FLOOR, {})
    providers = payload.get("providers") if isinstance(payload, dict) else {}
    row = providers.get(provider_id) if isinstance(providers, dict) else None
    values = row.get("formats") if isinstance(row, dict) else []
    return sorted({
        str(value).strip().casefold()
        for value in (values if isinstance(values, list) else [])
        if str(value).strip()
    })

def normalized_scope(value: Any) -> str:
    text = str(value or "global").strip().casefold().replace("_", "-")
    if text in {"global", "general", "shared"}:
        return "global"
    if text in {"france", "vf", "france-only"}:
        return "france"
    raise ValueError(f"unsupported provider manifest scope: {value}")


def sync_global_vf_projection(
    vf_manifest: dict[str, Any],
    entry: dict[str, Any],
    provider_id: str,
    *,
    include_vf: bool,
) -> dict[str, Any]:
    """Project one Global identity into VF without creating a duplicate provider identity."""
    rows = vf_manifest.setdefault("scrapers", [])
    matches = [
        index for index, row in enumerate(rows)
        if isinstance(row, dict) and norm_id(row.get("id")) == provider_id
    ]
    if len(matches) > 1:
        raise ValueError(f"{provider_id}: duplicate VF projection rows")
    if not include_vf:
        if matches:
            rows.pop(matches[0])
        return vf_manifest
    projected = dict(entry)
    filename = str(projected.get("filename") or "").strip()
    if filename and not filename.startswith("../"):
        projected["filename"] = "../" + filename
    if matches:
        rows[matches[0]] = projected
    else:
        rows.append(projected)
    return vf_manifest


def staged_existing_entry(
    provider_id: str,
    manifest: dict[str, Any],
    *,
    replace_existing: bool,
    root: Path = ROOT,
    scope: str = "global",
    vf_manifest: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Resolve a replacement without leaking identities across Global/France scopes."""
    france_only_ids = {
        norm_id(row.get("id"))
        for row in france_only_catalog_rows(root=root)
        if isinstance(row, dict) and row.get("id")
    }
    scope = normalized_scope(scope)
    global_ids = {
        norm_id(row.get("id"))
        for row in manifest.get("scrapers") or []
        if isinstance(row, dict) and row.get("id")
    }
    if scope == "global" and provider_id in france_only_ids:
        raise ValueError(
            f"provider id belongs to France-only catalog scope and cannot be staged into Global: {provider_id}"
        )
    if scope == "france" and provider_id in global_ids:
        raise ValueError(
            f"provider id belongs to Global scope and cannot be duplicated as France-only: {provider_id}"
        )
    target = manifest
    if scope == "france":
        target = vf_manifest if isinstance(vf_manifest, dict) else load_json(root / "vf/manifest.json", {"scrapers": []})
    existing = next(
        (
            row for row in target.get("scrapers") or []
            if isinstance(row, dict) and norm_id(row.get("id")) == provider_id
        ),
        None,
    )
    if isinstance(existing, dict) and not replace_existing:
        raise ValueError(f"provider already exists: {provider_id}")
    return existing if isinstance(existing, dict) else {}


def parse_list(value: Any) -> list[str]:
    if isinstance(value, list):
        raw = value
    else:
        raw = re.split(r"[,\n;]+", str(value or ""))
    out: list[str] = []
    seen: set[str] = set()
    for item in raw:
        text = str(item or "").strip()
        if text and text.casefold() not in seen:
            out.append(text)
            seen.add(text.casefold())
    return out


def normalized_types(value: Any) -> list[str]:
    aliases = {
        "movie": "movie",
        "film": "movie",
        "tv": "tv",
        "series": "tv",
        "serie": "tv",
        "show": "tv",
        "other": "tv",
        "anime": "anime",
        "anim": "anime",
    }
    out: list[str] = []
    for raw in parse_list(value):
        key = raw.strip().casefold()
        mapped = aliases.get(key)
        if mapped and mapped not in out:
            out.append(mapped)
    return out or ["movie", "tv"]


def normalized_url(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return ""
    parsed = urlsplit(text)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        raise ValueError(f"invalid public URL syntax: {text}")
    return text


def host(value: str) -> str:
    try:
        return (urlsplit(value).hostname or "").casefold()
    except ValueError:
        return ""


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def bool_value(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value or "").strip().casefold()
    if not text:
        return default
    return text in {"1", "true", "yes", "on", "oui"}


def materialize_onboarding_bundle(
    provider_id: str,
    entry: dict[str, Any],
    provider_model: dict[str, Any],
    base_relative: str,
) -> tuple[str, str, list[dict[str, Any]]]:
    """Compile one executable Provider v3 bundle from durable Base + structured DATA.

    The ProviderBase remains provider-neutral durable state. Publication must
    never be a byte-for-byte copy of that Base because the Base references
    NIAKVIO_PROVIDER_MODEL, which exists only after DATA composition.
    """
    base_path = ROOT / base_relative
    base = base_path.read_bytes()
    data = base_store.build_provider_data_model(
        provider_id,
        entry,
        known_site=provider_model.get("knownSite"),
        provider_model=provider_model,
    )
    bundle = base_store.compose_provider_bundle(provider_id, base, data)
    bundle, applied = apply_overrides(
        provider_id,
        bundle,
        phase="discovery",
        include_global_core=True,
        config_path=OVERRIDES,
    )
    bundle, _stability = verify_bytes(bundle)
    digest = hashlib.sha256(bundle).hexdigest()
    published_relative = f"providers/{provider_id}--nuvio--{digest[:16]}.js"
    published_path = ROOT / published_relative
    published_path.parent.mkdir(parents=True, exist_ok=True)
    published_path.write_bytes(bundle)
    return published_relative, digest, applied



def _move_exact(source: Path, target: Path) -> None:
    if not source.is_file():
        raise ValueError(f"pending provider artifact missing: {source.relative_to(ROOT)}")
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists():
        if source.read_bytes() != target.read_bytes():
            raise ValueError(f"pending provider artifact collision: {target.relative_to(ROOT)}")
        source.unlink()
        return
    source.replace(target)


def relocate_pending_artifacts(
    published_relative: str,
    base_relative: str,
    *,
    root: Path = ROOT,
) -> str:
    """Move a newly staged disabled/pending candidate out of executable directories."""
    root = root.resolve()
    source = (root / published_relative).resolve()
    base_source = (root / base_relative).resolve()
    active = (root / "providers").resolve()
    bases = (root / "provider-bases").resolve()
    if active not in source.parents:
        raise ValueError(f"pending provider is not in active provider directory: {published_relative}")
    if bases not in base_source.parents:
        raise ValueError(f"pending ProviderBase is not in active base directory: {base_relative}")
    disabled = (root / "provider-disabled" / source.name).resolve()
    disabled_base = (root / "provider-disabled" / "provider-bases" / base_source.name).resolve()
    # Use a root-local move helper here rather than the lifecycle module: bulk
    # staging is not yet lifecycle authority and must remain proof-neutral.
    def move(source_path: Path, target_path: Path) -> None:
        if not source_path.is_file():
            raise ValueError(f"pending artifact missing: {source_path.relative_to(root)}")
        target_path.parent.mkdir(parents=True, exist_ok=True)
        if target_path.exists():
            if source_path.read_bytes() != target_path.read_bytes():
                raise ValueError(f"pending artifact collision: {target_path.relative_to(root)}")
            source_path.unlink()
        else:
            source_path.replace(target_path)
    move(source, disabled)
    move(base_source, disabled_base)
    return disabled.relative_to(root).as_posix()


def relocate_bulk_pending_artifacts(
    published_relative: str,
    base_relative: str,
    *,
    root: Path = ROOT,
) -> str:
    """Compatibility alias for callers/tests predating generic pending staging."""
    return relocate_pending_artifacts(
        published_relative,
        base_relative,
        root=root,
    )


def first_fixture(media_type: str) -> dict[str, Any]:
    config = load_json(HEALTH_CONFIG, {})
    fixtures = config.get("fixtures") if isinstance(config.get("fixtures"), dict) else {}
    pool = fixtures.get(media_type) if isinstance(fixtures.get(media_type), list) else []
    if not pool:
        pool = fixtures.get("movie") if isinstance(fixtures.get("movie"), list) else []
    if not pool:
        raise ValueError("health-config contains no onboarding fixture")
    return dict(pool[0])


def ensure_absent(manifest: dict[str, Any], provider_id: str) -> None:
    ids = {
        norm_id(row.get("id"))
        for row in manifest.get("scrapers") or []
        if isinstance(row, dict) and str(row.get("id") or "").strip()
    }
    if provider_id in ids:
        raise ValueError(f"provider already exists: {provider_id}")


def request_sources(
    *,
    hub: str,
    direct: str,
    telegram: str,
    api: str,
    search_queries: list[str],
    structured_sources: Any = None,
) -> list[dict[str, Any]]:
    """Normalize legacy hub fields plus an arbitrary ordered source set.

    Each discovery source may own its resolver and fallback role. This keeps
    HTML hubs, Telegram address channels, redirectors and catalogue pages
    separate from executable provider origins while preserving legacy request
    compatibility.
    """
    rows: list[dict[str, Any]] = []
    allowed_types = {"hub", "telegram_public", "redirect", "search"}
    allowed_roles = {"primary", "supplementary", "fallback", "secondary", "backup"}
    allowed_resolvers = {
        "official_outbound",
        "latest_telegram_domain",
        "telegram_description",
        "redirect",
        "alias_outbound",
        "service_catalogue",
    }

    if isinstance(structured_sources, list):
        for raw in structured_sources:
            if not isinstance(raw, dict):
                continue
            source_type = str(raw.get("type") or "hub").strip().casefold()
            if source_type not in allowed_types:
                raise ValueError(f"unsupported provider hub source type: {source_type}")
            row: dict[str, Any] = {"type": source_type}
            if source_type == "search":
                query = str(raw.get("query") or "").strip()
                if not query:
                    continue
                row["query"] = query
            else:
                url = normalized_url(raw.get("url"))
                if not url:
                    continue
                row["url"] = url
            priority = int(raw.get("priority") or (35 if source_type == "search" else 100))
            row["priority"] = max(0, min(200, priority))
            role = str(raw.get("role") or raw.get("source_role") or "primary").strip().casefold()
            if role not in allowed_roles:
                raise ValueError(f"unsupported provider hub source role: {role}")
            row["role"] = role
            resolver_name = str(raw.get("resolver") or "").strip()
            if resolver_name:
                if resolver_name not in allowed_resolvers:
                    raise ValueError(f"unsupported provider hub resolver: {resolver_name}")
                row["resolver"] = resolver_name
            purpose = str(raw.get("purpose") or "").strip()
            if purpose:
                row["purpose"] = purpose
            for key in (
                "official_link_labels",
                "terminal_markers",
                "allowed_terminal_hosts",
                "allowed_terminal_host_patterns",
                "blocked_hosts",
            ):
                values = raw.get(key)
                if isinstance(values, list):
                    row[key] = [str(value).strip() for value in values if str(value).strip()]
            rows.append(row)

    def append_unique(row: dict[str, Any]) -> None:
        identity = (
            str(row.get("type") or ""),
            str(row.get("url") or row.get("query") or "").rstrip("/").casefold(),
        )
        for existing in rows:
            existing_identity = (
                str(existing.get("type") or ""),
                str(existing.get("url") or existing.get("query") or "").rstrip("/").casefold(),
            )
            if existing_identity == identity:
                return
        rows.append(row)

    if hub:
        append_unique({
            "type": "hub",
            "url": hub,
            "priority": 100,
            "role": "primary",
            "purpose": "Authoritative address reference",
        })
    # Direct terminal URLs and API origins live in direct_candidates/api_templates.
    # They are validated as terminal/API knowledge, never misclassified as hubs.
    if telegram:
        append_unique({
            "type": "telegram_public",
            "url": telegram,
            "priority": 80,
            "role": "fallback" if hub else "primary",
            "resolver": "latest_telegram_domain",
            "purpose": "Known public provider Telegram address feed",
        })
    for query in search_queries:
        append_unique({
            "type": "search",
            "query": query,
            "priority": 35,
            "role": "fallback",
            "purpose": "Fallback route discovery",
        })
    return rows


VOLATILE_ROUTE_QUERY_KEYS = {"k", "key", "token", "sig", "signature", "auth", "expires", "expiry", "exp"}


def _stable_route_hint(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw.startswith("/") or raw.startswith("/_next/"):
        return ""
    try:
        parsed = urlsplit(raw)
    except ValueError:
        return ""
    query_parts = [part for part in parsed.query.split("&") if part]
    if any(
        "=" in part
        and part.split("=", 1)[0].casefold() in VOLATILE_ROUTE_QUERY_KEYS
        and part.split("=", 1)[1].strip()
        for part in query_parts
    ):
        return ""
    path = parsed.path
    movie_title = re.fullmatch(r"/title/(movie|tv)/(\d+)-[^/?#]+", path, re.I)
    if movie_title:
        return f"/title/{movie_title.group(1).lower()}/{{id}}-{{slug}}"
    id_title = re.fullmatch(r"/title/(movie|tv)/(\d+)", path, re.I)
    if id_title:
        return f"/title/{id_title.group(1).lower()}/{{id}}"
    if not re.match(r"^/(?:api|search|watch|embed|player|play|video|videos|stream|streams|source|sources|server|servers|resolve|proxy|manifest|action)(?:/|$|\?)", raw, re.I):
        return ""
    return raw[:260]


def _stable_observed_url(value: Any) -> str:
    raw = str(value or "").strip()
    if not raw.startswith(("http://", "https://")):
        return ""
    try:
        parsed = urlsplit(raw)
    except ValueError:
        return ""
    if not parsed.hostname or parsed.hostname.casefold() in {"image.tmdb.org", "nextjs.org", "www.nextjs.org"}:
        return ""
    query_keys = {part.split("=", 1)[0].casefold() for part in parsed.query.split("&") if part}
    if query_keys & VOLATILE_ROUTE_QUERY_KEYS:
        return ""
    if "/_next/static/" in parsed.path:
        return ""
    if not re.search(r"(?:api|search|watch|embed|player|play|video|stream|source|server|resolve|proxy|manifest|action)", parsed.path + "?" + parsed.query, re.I):
        return ""
    return raw[:500]


def site_structure_knowledge() -> tuple[list[str], list[str]]:
    report = load_json(WORK / "routes" / "provider-site-structure.json", {})
    if not isinstance(report, dict):
        return [], []
    routes: list[str] = []
    observed: list[str] = []

    def add_route(value: Any) -> None:
        stable = _stable_route_hint(value)
        if stable and stable not in routes and len(routes) < 32:
            routes.append(stable)

    def add_observed(value: Any) -> None:
        stable = _stable_observed_url(value)
        if stable and stable not in observed and len(observed) < 32:
            observed.append(stable)

    for row in report.get("route_hints") or []:
        if isinstance(row, dict):
            add_route(row.get("value"))
        else:
            add_route(row)
    for section in ("pages", "next_chunks"):
        for row in report.get(section) or []:
            if not isinstance(row, dict):
                continue
            for value in row.get("route_hints") or []:
                add_route(value)
            for value in row.get("useful_absolute_urls") or []:
                add_observed(value)

    # Dynamic player pages often mint short-lived query tokens. Persist only
    # sanitized route shapes discovered by the read-only probe; never persist
    # token values or hashed Next chunk URLs.
    for row in report.get("runtime_routes") or []:
        if not isinstance(row, dict):
            continue
        add_route(row.get("final_path"))
        for key in ("route_hints", "runtime_chunk_route_hints", "runtime_api_patterns"):
            for value in row.get(key) or []:
                add_route(value)
        for chunk in row.get("runtime_chunks") or []:
            if not isinstance(chunk, dict):
                continue
            for value in chunk.get("route_hints") or []:
                add_route(value)
            for value in chunk.get("runtime_api_patterns") or []:
                add_route(value)
    return routes, observed



def structured_provider_blocks(request: dict[str, Any]) -> list[dict[str, Any]]:
    """Normalize repository-owned provider Blocs from structured onboarding DATA."""
    raw = request.get("providerBlocks")
    if raw is None:
        raw = request.get("provider_blocks")
    if raw in (None, []):
        return []
    if not isinstance(raw, list) or len(raw) > 8:
        raise ValueError("providerBlocks must be an array of at most 8 repository-owned Blocs")
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in raw:
        if not isinstance(item, dict):
            raise ValueError("providerBlocks entries must be objects")
        script = str(item.get("script") or "").strip().replace("\\", "/")
        parts = Path(script).parts
        if not script.startswith("scripts/provider_patches/") or not script.endswith(".py") or ".." in parts:
            raise ValueError(f"unsafe provider Bloc path: {script!r}")
        target = (ROOT / script).resolve()
        if ROOT not in target.parents or not target.is_file():
            raise ValueError(f"provider Bloc does not exist in repository: {script!r}")
        if script in seen:
            raise ValueError(f"duplicate provider Bloc: {script}")
        options = item.get("options") or {}
        if not isinstance(options, dict):
            raise ValueError(f"provider Bloc options must be an object: {script}")
        json.dumps(options, ensure_ascii=False, sort_keys=True)
        seen.add(script)
        out.append({"script": script, "options": options})
    return out


def stage(request_path: Path, *, bulk: bool = False) -> dict[str, Any]:
    request = load_json(request_path, {})
    provider_id = norm_id(request.get("id") or request.get("provider"))
    refuse_non_provider_archive(provider_id, request)
    refuse_operator_credential_provider(provider_id, request)
    name = str(request.get("name") or provider_id).strip() or provider_id
    types = normalized_types(request.get("types") or request.get("supportedTypes"))
    languages = [value.casefold() for value in parse_list(request.get("languages") or request.get("contentLanguage"))]
    formats = [value.casefold() for value in parse_list(request.get("formats"))]
    if not formats:
        formats = historical_formats(provider_id)
    hub = normalized_url(request.get("hub") or request.get("hub_url"))
    direct = normalized_url(request.get("direct") or request.get("direct_url"))
    telegram = normalized_url(request.get("telegram") or request.get("telegram_url"))
    api = normalized_url(request.get("api") or request.get("api_url"))
    category = str(request.get("category") or ("VF" if any(value.startswith("fr") for value in languages) else "International")).strip()
    strategy = str(request.get("strategy") or "html_scraper").strip().casefold()
    routes = parse_list(request.get("routes"))
    provider_blocks = structured_provider_blocks(request)
    validation_routes = pending_validation_routes(request, routes) if bulk else []
    aliases = parse_list(request.get("aliases")) or [provider_id]
    search_queries = parse_list(request.get("search_queries") or request.get("search"))
    if not search_queries:
        search_queries = [f'"{name}" official domain']

    address_sources = request_sources(
        hub=hub,
        direct=direct,
        telegram=telegram,
        api=api,
        search_queries=search_queries,
        structured_sources=request.get("sources") or request.get("hub_sources"),
    )
    authoritative_sources = [
        row for row in address_sources
        if str(row.get("type") or "") in {"hub", "telegram_public", "redirect"}
    ]
    preferred_sources = [
        row for row in authoritative_sources
        if str(row.get("role") or "primary").casefold() not in {"fallback", "secondary", "backup"}
    ]
    primary_source = (preferred_sources or authoritative_sources or [None])[0]
    if not hub and isinstance(primary_source, dict) and str(primary_source.get("type") or "") in {"hub", "redirect"}:
        hub = str(primary_source.get("url") or "")
    if not telegram:
        telegram_source = next(
            (
                row for row in authoritative_sources
                if str(row.get("type") or "") == "telegram_public"
            ),
            None,
        )
        if isinstance(telegram_source, dict):
            telegram = str(telegram_source.get("url") or "")

    vf = bool_value(request.get("vf"), any(value.startswith("fr") for value in languages))
    if vf and not any(value.startswith("fr") for value in languages):
        languages.insert(0, "fr")

    scope = normalized_scope(request.get("scope") or request.get("manifest_scope") or "global")
    if scope == "france":
        vf = True
        if not any(value.startswith("fr") for value in languages):
            languages.insert(0, "fr")
    manifest = load_json(MANIFEST, {})
    vf_manifest = load_json(VF_MANIFEST, {"scrapers": []})
    replace_existing = bool_value(request.get("replace_existing"), False)
    existing_entry = staged_existing_entry(
        provider_id,
        manifest,
        replace_existing=replace_existing,
        root=ROOT,
        scope=scope,
        vf_manifest=vf_manifest,
    )
    target_manifest = vf_manifest if scope == "france" else manifest
    target_manifest_path = VF_MANIFEST if scope == "france" else MANIFEST

    description = str(
        request.get("description")
        or existing_entry.get("description")
        or f"{name} provider managed by NiakVIO."
    ).strip()
    author = str(request.get("author") or existing_entry.get("author") or "NiakVIO").strip()
    version = str(request.get("version") or existing_entry.get("version") or "1.0.0").strip()

    overrides = load_json(OVERRIDES, {})
    overrides.setdefault("provider_patches", {})
    overrides.setdefault("provider_capabilities", {})
    overrides.setdefault("official_domain_hubs", {})

    # Discovery hubs/channels are address authority only. They must never be
    # promoted into executable provider origins during onboarding.
    origins = []
    for value in (direct, api):
        if value:
            origin = f"{urlsplit(value).scheme}://{urlsplit(value).netloc}"
            if origin not in origins:
                origins.append(origin)

    overrides["provider_patches"][provider_id] = {
        "notes": [
            "Created by the NiakVIO full-auto provider onboarding workflow from structured route knowledge only.",
            "Activation remains disabled until the onboarding quick Lab proves the provider on every requested runtime group.",
        ],
        "replacements": {},
        "runtime_domain_replacements": {},
        "route_replacements": {},
        "profiles": [],
        "capability": strategy,
        "official_hub": hub or telegram or None,
        "official_site": direct or None,
        "published_types": types,
        "manifest_overrides": {
            "enabled": False,
            "disabledPlatforms": [],
            "formats": formats,
        },
    }
    if strategy == "open_archive_public_domain":
        archive_base = (api or direct).rstrip("/")
        if archive_base != "https://archive.org":
            raise ValueError("open_archive_public_domain requires the official https://archive.org origin")
        if types != ["movie"]:
            raise ValueError("open_archive_public_domain currently supports the movie lane only")
        if provider_id != "internet-archive":
            raise ValueError("open_archive_public_domain requires a provider-scoped Lego binding")
        lego = "scripts/provider_patches/internet_archive_public_domain_runtime_v1.py"
        patch = overrides["provider_patches"][provider_id]
        patch["notes"].append(
            "Runtime searches only explicitly public-domain Internet Archive movie items and rechecks per-item license metadata before returning direct media."
        )
        patch["provider_lego_scripts"] = [lego]
        patch["provider_lego_options"] = {
            lego: {
                "base": archive_base,
                "provider": provider_id,
                "name": name,
                "max_streams": 4,
            }
        }
        patch["learned_routes"] = [
            "/advancedsearch.php",
            "/metadata/{identifier}",
            "/download/{identifier}/{file}",
        ]
        patch["identity_input"] = {
            # Provider runtime receives the typed TMDB identity and hydrates
            # title/year through NiakVIO Core before querying archive.org.
            # Keep this inside the supported identity schema so later
            # Provider-v3 rematerialization is deterministic.
            "mode": "tmdb_direct",
            "requires_tmdb_before_run": False,
            "required_fields": ["tmdbId", "mediaType"],
        }
    if provider_blocks:
        if strategy == "open_archive_public_domain":
            raise ValueError("open_archive_public_domain owns its provider Bloc and rejects providerBlocks override")
        patch = overrides["provider_patches"][provider_id]
        patch["provider_lego_scripts"] = [row["script"] for row in provider_blocks]
        patch["provider_lego_options"] = {
            row["script"]: dict(row["options"])
            for row in provider_blocks
        }
        patch["notes"].append(
            "Structured repository-owned Provider Blocs survive pending restage; "
            "they provide execution capability only and never grant playback/FULL/activation proof."
        )
        if api:
            patch["official_api"] = api

    if routes:
        # Inventory/onboarding routes are durable *candidate* knowledge only.
        # They have not yet proved whether an observed/site numeric identity is
        # TMDB, IMDb or provider-local. Never let a structured inventory hint
        # become executable authority before causal runtime proof promotes it.
        overrides["provider_patches"][provider_id]["candidate_learned_routes"] = routes[:24]

    overrides["provider_capabilities"][provider_id] = {
        "strategy": strategy,
        "validation": "bulk_onboarding_pending" if bulk else "onboarding_pending",
        "allow_html_url": strategy in {"html_scraper", "mixed_embed_resolver", "iframe"},
        "requires_direct_media": strategy in {"api_stream_resolver", "direct_media", "open_archive_public_domain"},
        "observed_origins": origins,
        "generated_from_manifest": True,
        "generated_from_manifest_or_stage": True,
        "catalogue_types": types,
    }
    if authoritative_sources:
        primary_authority = primary_source if isinstance(primary_source, dict) else authoritative_sources[0]
        primary_type = str(primary_authority.get("type") or "hub")
        resolver = str(primary_authority.get("resolver") or "").strip()
        if not resolver:
            resolver = "latest_telegram_domain" if primary_type == "telegram_public" else (
                "redirect" if primary_type == "redirect" else "official_outbound"
            )
        overrides["official_domain_hubs"][provider_id] = {
            "hub": str(primary_authority.get("url") or hub or telegram),
            "aliases": aliases,
            "resolver": resolver,
            "sources": address_sources,
            "official_link_labels": [
                "Entrer",
                "Accéder",
                "Accedez",
                "site officiel",
                "adresse officielle",
                "ouvrir",
                "website",
                "click here",
            ],
            "old_site_hosts": [],
            "old_api_hosts": [],
            "api_templates": [api] if api else [],
            "api_probe_routes": ["/", "/health", "/api"],
            "api_success_statuses": [200, 400, 401, 403, 404, 405, 429],
            "require_api_validation": False,
            "persist_official_site_without_api": True,
            **({"direct_fallback": direct} if direct else {}),
        }
    write_json(OVERRIDES, overrides)

    hubs = load_json(HUBS, {})
    hubs.setdefault("providers", {})
    direct_hosts = [value for value in [host(direct)] if value]
    hubs["providers"][provider_id] = {
        "id": provider_id,
        "name": name,
        "manifest_status": "Bulk Onboarding" if bulk else "Onboarding",
        "category": category,
        "hub": hub or None,
        "direct": direct or None,
        "telegram": telegram or None,
        "api": api or None,
        "source": "provider_onboarding_workflow",
        "schema_notes": "Address sources are evaluated in trust order and every terminal route is runtime-validated before persistence.",
        "aliases": aliases,
        "direct_candidates": [direct] if direct else [],
        "allowed_terminal_hosts": direct_hosts,
        "search_queries": search_queries,
        "sources": address_sources,
        "search_confirmation_runs": 2,
    }
    write_json(HUBS, hubs)

    type_policy = load_json(TYPE_POLICY, {"schema_version": 1, "providers": {}})
    type_policy.setdefault("providers", {})[provider_id] = {"supportedTypes": types}
    write_json(TYPE_POLICY, type_policy)

    entry: dict[str, Any] = {
        "id": provider_id,
        "name": name,
        "description": description,
        "version": version,
        "author": author,
        "supportedTypes": types,
        "filename": "",
        "enabled": False,
        "hasSettings": False,
        "formats": formats,
        "contentLanguage": languages,
        "disabledPlatforms": [],
    }

    provider_model = {
        "strategy": strategy,
        "knownSite": direct or None,
        "officialSite": direct or None,
        "officialHub": hub or telegram or None,
        "officialApi": api or None,
        "origins": origins,
        "observedUrls": [value for value in (api, direct) if value],
        "routes": validation_routes,
        "candidateRoutes": routes,
        "staticCandidatesExecutable": False,
        "sourceRuntimeFamily": pending_runtime_family(strategy, validation_routes),
    }
    base_relative, base_sha, _stripped = base_store.persist_clean_provider_seed(
        provider_id,
        entry,
        known_site=direct or None,
        provider_model=provider_model,
        overrides_path=OVERRIDES,
    )
    published_relative, published_sha, published_patches = materialize_onboarding_bundle(
        provider_id,
        entry,
        provider_model,
        base_relative,
    )
    # Every onboarding stage is fail-closed and disabled until its validation
    # path explicitly promotes it. Keep both provider bytes and ProviderBase out
    # of executable directories for bulk and single-provider probes alike.
    published_relative = relocate_pending_artifacts(published_relative, base_relative)
    entry["filename"] = ("../" + published_relative) if scope == "france" else published_relative
    scrapers = target_manifest.setdefault("scrapers", [])
    if replace_existing:
        replaced = False
        for index, row in enumerate(scrapers):
            if isinstance(row, dict) and norm_id(row.get("id")) == provider_id:
                scrapers[index] = entry
                replaced = True
                break
        if not replaced:
            raise ValueError(f"{provider_id}: replace_existing requested but manifest row disappeared")
    else:
        scrapers.append(entry)
    write_json(target_manifest_path, target_manifest)
    if scope == "global":
        sync_global_vf_projection(
            vf_manifest,
            entry,
            provider_id,
            include_vf=vf,
        )
        write_json(VF_MANIFEST, vf_manifest)

    provenance = load_json(PROVENANCE, {})
    providers = provenance.setdefault("providers", {})
    previous_provenance = providers.get(provider_id) if isinstance(providers.get(provider_id), dict) else {}
    providers[provider_id] = {
        **previous_provenance,
        "id": provider_id,
        "published_filename": published_relative,
        "sha256": published_sha,
        "patched_sha256": published_sha,
        "base_filename": base_relative,
        "base_sha256": base_sha,
        "base_source": base_store.CLEAN_RECONSTRUCTION_SOURCE,
        "clean_reconstruction_required": False,
        "clean_reconstruction_verified": True,
        "clean_reconstruction_authoring_version": base_store.CLEAN_RECONSTRUCTION_AUTHORING_VERSION,
        "clean_reconstruction_verified_at": iso_now(),
        "local_patches": published_patches,
        "source": "niakvio-onboarding",
        "source_name": "NiakVIO structured provider onboarding",
        "source_repository": "NiakVIO",
        "source_license": "GPL-3.0-only",
        "source_license_evidence": "LICENSE",
        "upstream_id": provider_id,
        "upstream_filename": None,
        "checked_at": iso_now(),
        "check_mode": "bulk_onboarding_pending" if bulk else "onboarding_quick",
        "check_status": "pending",
        "health_score": 0,
        "activation_eligible": False,
        "strict_activation_eligible": False,
        "runtime_evidence_eligible": False,
        "activation_mode": "bulk_onboarding_pending" if bulk else "onboarding_pending",
        "activation_blockers": ["bulk_census_full_ok_required"] if bulk else ["onboarding_quick_lab_pending"],
        "onboarding_rebuild": bool(replace_existing),
    }
    write_json(PROVENANCE, provenance)
    if not bulk:
        base_store.repair_legacy_bases()

    fixture = first_fixture(types[0])
    lab_config = {
        "providers": provider_id,
        "clients": ["tv", "desktop", "mobile"],
        "fixture": {
            "tmdbId": str(fixture.get("tmdbId") or ""),
            "mediaType": str(fixture.get("mediaType") or types[0]),
            "title": fixture.get("title") or fixture.get("label"),
            "year": fixture.get("year"),
            "season": fixture.get("season"),
            "episode": fixture.get("episode"),
            "expectedDurationMinutes": fixture.get("expectedDurationMinutes"),
        },
        "provider_timeout_ms": 12000,
        "retry_provider_timeouts": False,
        "max_settings_profiles": 1,
        "max_streams_per_runtime": 40,
        "probe_all_streams": True,
        "all_streams_safety_cap": 40,
        "playback_timeout_ms": 5000,
        "stream_sampling": "spread",
        "probe_concurrency": 4,
        "provider_concurrency": 1,
        "max_fetches": 18,
        "max_distinct_hosts": 12,
        "max_redirects": 4,
        "policy": {
            "blocking": False,
            "block_identity_contradictions": True,
            "require_identity_match": True,
        },
    }

    normalized = {
        "id": provider_id,
        "name": name,
        "types": types,
        "languages": languages,
        "formats": formats,
        "hub": hub,
        "direct": direct,
        "telegram": telegram,
        "api": api,
        "site": direct or hub or telegram,
        "vf": vf,
        "scope": scope,
        "strategy": strategy,
        "routes": routes,
        "fixture": lab_config["fixture"],
        "replace_existing": bool(replace_existing),
    }
    if not bulk:
        WORK.mkdir(parents=True, exist_ok=True)
        write_json(WORK / "current.json", normalized)
        write_json(WORK / "lab-config.json", lab_config)
    print(
        "FIELD_PROVIDER_ONBOARDING_STAGE "
        f"id={provider_id} types={','.join(types)} vf={str(vf).lower()} scope={scope} "
        f"replace_existing={str(replace_existing).lower()} bulk={str(bulk).lower()} "
        f"base={base_relative} published={published_relative}"
    )
    return normalized


def refresh(provider_id: str) -> dict[str, Any]:
    provider_id = norm_id(provider_id)
    current = load_json(WORK / "current.json", {})
    scope = normalized_scope(current.get("scope") or "global")
    target_manifest_path = VF_MANIFEST if scope == "france" else MANIFEST
    manifest = load_json(target_manifest_path, {})
    entry = next(
        (
            row for row in manifest.get("scrapers") or []
            if isinstance(row, dict) and norm_id(row.get("id")) == provider_id
        ),
        None,
    )
    if not isinstance(entry, dict):
        raise ValueError(f"{provider_id}: missing staged {scope} manifest row during route refresh")

    hubs = load_json(HUBS, {})
    hub_row = (hubs.get("providers") or {}).get(provider_id)
    if not isinstance(hub_row, dict):
        hub_row = {}
    overrides = load_json(OVERRIDES, {})
    patch = (overrides.get("provider_patches") or {}).get(provider_id)
    capability = (overrides.get("provider_capabilities") or {}).get(provider_id)
    patch = patch if isinstance(patch, dict) else {}
    capability = capability if isinstance(capability, dict) else {}

    direct = str(hub_row.get("direct") or patch.get("official_site") or current.get("direct") or "").strip()
    hub = str(hub_row.get("hub") or patch.get("official_hub") or current.get("hub") or "").strip()
    telegram = str(hub_row.get("telegram") or current.get("telegram") or "").strip()
    api = str(hub_row.get("api") or current.get("api") or "").strip()
    origins = [
        str(value).strip()
        for value in capability.get("observed_origins") or []
        if str(value).strip()
    ]
    for value in (direct, hub, telegram, api):
        if not value:
            continue
        try:
            origin = f"{urlsplit(value).scheme}://{urlsplit(value).netloc}"
        except ValueError:
            continue
        if origin and origin not in origins:
            origins.append(origin)

    discovered_routes, discovered_urls = site_structure_knowledge()
    routes = parse_list(current.get("routes"))
    for value in discovered_routes:
        if value not in routes and len(routes) < 32:
            routes.append(value)
    observed_urls = [value for value in (api, direct) if value]
    for value in discovered_urls:
        if value not in observed_urls and len(observed_urls) < 32:
            observed_urls.append(value)

    model = {
        "strategy": str(current.get("strategy") or patch.get("capability") or "html_scraper"),
        "knownSite": direct or hub or telegram or None,
        "officialSite": direct or None,
        "officialHub": hub or telegram or None,
        "officialApi": api or None,
        "origins": origins,
        "observedUrls": observed_urls,
        "routes": routes,
    }
    base_relative, base_sha, _stripped = base_store.persist_clean_provider_seed(
        provider_id,
        entry,
        known_site=direct or hub or telegram or None,
        provider_model=model,
        overrides_path=OVERRIDES,
    )
    published_relative, published_sha, published_patches = materialize_onboarding_bundle(
        provider_id,
        entry,
        model,
        base_relative,
    )
    if entry.get("enabled") is False:
        # Refresh runs before finalize. A disabled/pending manifest row must
        # keep its executable bundle and base in provider-disabled/, never in
        # the active managed directories.
        published_relative = relocate_pending_artifacts(published_relative, base_relative)
    entry["filename"] = (
        "../" + published_relative if scope == "france" else published_relative
    )
    write_json(target_manifest_path, manifest)

    provenance = load_json(PROVENANCE, {})
    row = (provenance.get("providers") or {}).get(provider_id)
    if not isinstance(row, dict):
        raise ValueError(f"{provider_id}: missing provenance during route refresh")
    row["published_filename"] = published_relative
    row["sha256"] = published_sha
    row["patched_sha256"] = published_sha
    row["base_filename"] = base_relative
    row["base_sha256"] = base_sha
    row["base_source"] = base_store.CLEAN_RECONSTRUCTION_SOURCE
    row["clean_reconstruction_required"] = False
    row["clean_reconstruction_verified"] = True
    row["clean_reconstruction_authoring_version"] = base_store.CLEAN_RECONSTRUCTION_AUTHORING_VERSION
    row["clean_reconstruction_verified_at"] = iso_now()
    row["local_patches"] = published_patches
    row["onboarding_route_refresh"] = {
        "direct": direct or None,
        "hub": hub or None,
        "telegram": telegram or None,
        "api": api or None,
        "discovered_routes": len(discovered_routes),
        "discovered_urls": len(discovered_urls),
    }
    write_json(PROVENANCE, provenance)
    base_store.repair_legacy_bases()

    current["direct"] = direct
    current["hub"] = hub
    current["telegram"] = telegram
    current["api"] = api
    current["site"] = direct or hub or telegram
    current["routes"] = routes
    current["observed_urls"] = observed_urls
    write_json(WORK / "current.json", current)
    print(
        "FIELD_PROVIDER_ONBOARDING_REFRESH "
        f"id={provider_id} scope={scope} direct={bool(direct)} hub={bool(hub)} telegram={bool(telegram)} "
        f"routes={len(routes)} observed_urls={len(observed_urls)} base={base_relative}"
    )
    return current



def finalize(provider_id: str, report_path: Path) -> bool:
    provider_id = norm_id(provider_id)
    report = load_json(report_path, {})
    current = load_json(WORK / "current.json", {})
    credential_detail = operator_credential_reason(provider_id, current, report)
    if credential_detail or archived_credential_provider(provider_id):
        return archive_operator_credential_provider(
            provider_id, current, report, credential_detail or "already_archived",
        )
    provider = next(
        (
            row for row in report.get("providers") or []
            if isinstance(row, dict) and norm_id(row.get("id")) == provider_id
        ),
        None,
    )
    clients = provider.get("clients") if isinstance(provider, dict) and isinstance(provider.get("clients"), dict) else {}
    requested = [str(value) for value in report.get("clients") or ["tv", "desktop", "mobile"]]
    all_playable = bool(requested) and all(
        str((clients.get(client) or {}).get("verdict") or "") == "playable"
        and int((clients.get(client) or {}).get("identity_match_count") or 0) > 0
        and int((clients.get(client) or {}).get("identity_contradiction_count") or 0) == 0
        for client in requested
    )
    safety_pass = bool((report.get("policy") or {}).get("safety_blocking_pass", True))
    active = all_playable and safety_pass

    scope = normalized_scope(current.get("scope") or "global")
    target_manifest_path = VF_MANIFEST if scope == "france" else MANIFEST
    manifest = load_json(target_manifest_path, {})
    row = next(
        (
            item for item in manifest.get("scrapers") or []
            if isinstance(item, dict) and norm_id(item.get("id")) == provider_id
        ),
        None,
    )
    if not isinstance(row, dict):
        raise ValueError(
            f"{provider_id}: missing staged {scope} manifest row during finalize"
        )
    row["enabled"] = active
    write_json(target_manifest_path, manifest)

    overrides = load_json(OVERRIDES, {})
    patch = (overrides.get("provider_patches") or {}).get(provider_id)
    if not isinstance(patch, dict):
        raise ValueError(f"{provider_id}: missing provider override row during finalize")
    manifest_overrides = patch.setdefault("manifest_overrides", {})
    if active:
        # The activated manifest/provider folder is authoritative. Do not leave
        # a second enabled=true override that can outlive a later lifecycle
        # decision; retain only non-activation projection metadata.
        manifest_overrides.pop("enabled", None)
    else:
        manifest_overrides["enabled"] = False
    if not manifest_overrides:
        patch.pop("manifest_overrides", None)
    capability = (overrides.get("provider_capabilities") or {}).get(provider_id)
    if isinstance(capability, dict):
        capability["validation"] = (
            "onboarding_quick_live_unverified" if active else "onboarding_pending_learning"
        )
    write_json(OVERRIDES, overrides)

    provenance = load_json(PROVENANCE, {})
    prov = (provenance.get("providers") or {}).get(provider_id)
    if not isinstance(prov, dict):
        raise ValueError(f"{provider_id}: missing provenance during finalize")
    prov["checked_at"] = iso_now()
    prov["check_mode"] = "onboarding_quick"
    prov["check_status"] = "live_unverified" if active else "pending_learning"
    # A bounded onboarding Lab may grant executable activation authority for
    # the exact tested bundle, but it is not FULL/native proof. Strict/runtime
    # evidence authority stays false until the canonical current-byte/native
    # validation stack promotes the provider.
    prov["activation_eligible"] = active
    prov["strict_activation_eligible"] = False
    prov["runtime_evidence_eligible"] = False
    prov["activation_mode"] = (
        "onboarding_quick_live_unverified" if active else "onboarding_pending_learning"
    )
    prov["activation_blockers"] = (
        ["live_native_validation_pending"]
        if active
        else ["onboarding_quick_lab_not_fully_playable"]
    )
    prov["onboarding_quick_lab"] = {
        "requested_clients": requested,
        "all_playable": all_playable,
        "safety_pass": safety_pass,
        "scope": scope,
        "full_ok_claimed": False,
        "strict_activation_eligible": False,
        "runtime_evidence_eligible": False,
        "client_verdicts": {
            client: str((clients.get(client) or {}).get("verdict") or "no_report")
            for client in requested
        },
    }
    write_json(PROVENANCE, provenance)

    print(
        "FIELD_PROVIDER_ONBOARDING_FINAL "
        f"id={provider_id} active={str(active).lower()} "
        f"scope={scope} authority={'live_unverified' if active else 'pending'} "
        f"safety={str(safety_pass).lower()} "
        f"clients={','.join(requested)}"
    )
    return active


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)

    stage_parser = sub.add_parser("stage")
    stage_parser.add_argument("--request", type=Path, required=True)

    refresh_parser = sub.add_parser("refresh")
    refresh_parser.add_argument("--provider", required=True)

    finalize_parser = sub.add_parser("finalize")
    finalize_parser.add_argument("--provider", required=True)
    finalize_parser.add_argument("--report", type=Path, required=True)

    args = parser.parse_args()
    if args.command == "stage":
        stage(args.request.resolve())
        return 0
    if args.command == "refresh":
        refresh(args.provider)
        return 0
    finalize(args.provider, args.report.resolve())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
