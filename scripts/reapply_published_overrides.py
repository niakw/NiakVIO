#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Reapply durable overrides to providers already published by this repository.

A new override must affect both newly discovered candidates and the exact JS
artifacts already referenced by manifests. Changed provider files are validated,
content-addressed again, and every manifest/provenance reference is updated
atomically.

Superseded bundles are deliberately not deleted here. The authoritative prune
step owns deletion after it has collected references from every published
manifest, LKG state and provenance record.
"""
from __future__ import annotations

import argparse
import ast
import base64
import hashlib
import importlib.util
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from apply_provider_overrides import (
    GLOBAL_DESKTOP_RUNTIME_COMPAT,
    GLOBAL_MEDIA_TYPE_RESOLUTION,
    GLOBAL_PROVIDER_BRANDING,
    GLOBAL_PROVIDER_RUNTIME_DISPATCH,
    GLOBAL_RUNTIME_COMPAT,
    GLOBAL_RUNTIME_MEDIA_SAFETY,
    GLOBAL_STREAM_FACTS,
    GLOBAL_STREAM_IDENTITY,
    GLOBAL_STREAM_PRESENTATION,
    GLOBAL_STREAM_SCORE,
    GLOBAL_STREAM_SANITIZER,
    apply_overrides,
    load_overrides,
)
from provider_byte_stability import BYTE_STABILITY_VERSION, verify_bytes
from provider_security_hardening import assert_hardened, harden_bytes
from provider_engine_normalizer import (
    _host,
    _host_belongs,
    _provider_api_hosts,
    sanitize_provider_hooks,
    strip_foreign_provider_wrappers,
)
from provider_base_store import (
    CLEAN_RECONSTRUCTION_EXCLUDED_PATCH_SCRIPTS,
    build_provider_data_model,
    canonical_id,
    compose_provider_bundle,
    is_clean_reconstructed,
    is_clean_reconstruction_candidate,
    resolve_base,
    resolve_runtime_base,
)
from materialize_provider_v3_all import provider_model as build_structured_provider_model
from quarantine_catalogue_audit_failures import scoped_quarantine_source
from provider_patches.quarantine_provider_v1 import apply as apply_terminal_quarantine

ROOT = Path(__file__).resolve().parents[1]
PRIMARY = ROOT / "manifest.json"
SECONDARY = ()
PROVENANCE = ROOT / "PROVENANCE.json"
PROVIDERS = ROOT / "providers"
OVERRIDES = ROOT / "provider-overrides.json"
STATIC_KNOWLEDGE = ROOT / "automation" / "provider-v3-static-knowledge.json"
VERSION_FLOORS = ROOT / "provider-version-floors.json"
ADAPTIVE_MARKER = "/* NUVIO_ADAPTIVE_RUNTIME_RECOVERY_V"
ADAPTIVE_MARKER_V5 = "/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5"
ADAPTIVE_CALL = '})(typeof globalThis!=="undefined"?globalThis:this,'
ADAPTIVE_SCRIPT_V5 = ROOT / "scripts" / "provider_patches" / "adaptive_runtime_recovery_v5.py"
ADAPTIVE_DOMAIN_BEGIN = "/* NUVIO_ADAPTIVE_DOMAIN_RECOVERY_V1:BEGIN */"
ADAPTIVE_DOMAIN_END = "/* NUVIO_ADAPTIVE_DOMAIN_RECOVERY_V1:END */"
ADAPTIVE_DOMAIN_SCRIPT = ROOT / "scripts" / "provider_patches" / "adaptive_domain_recovery.py"
AUDIT_QUARANTINE_MARKER = "NUVIO_PROVIDER_QUARANTINE_V1"
AUDIT_QUARANTINE_MODE = "catalogue_audit_safety_quarantine"
AUDIT_QUARANTINE_BLOCKER = "catalogue_audit_playable_identity_contradiction"

CLEAN_V2_CORE_BOUNDARY_MARKER = "/* NUVIO_GLOBAL_CORE_START_BOUNDARY_V1 */"
CLEAN_V2_DERIVED_CORE_MARKERS = (
    "NUVIO_STREAM_OUTPUT_SANITIZER_V",
    "NUVIO_GLOBAL_PROVIDER_BRANDING_V1",
    "NUVIO_DESKTOP_RUNTIME_COMPAT_V1",
    "NUVIO_TV_DIRECT_MEDIA_V2",
    "NUVIO_TV_PLAYABLE_FIRST_V1",
    "NUVIO_GLOBAL_CATALOGUE_ALIAS_RECOVERY_V2",
    "NUVIO_GLOBAL_MEDIA_ENRICHMENT_V1",
    "NUVIO_GLOBAL_RUNTIME_MEDIA_SAFETY_V1",
    "NUVIO_HLS_RUNTIME_INTEGRITY_V1",
    "NUVIO_HLS_MASTER_AUDIO_PRESERVER_V1",
    "NUVIO_GLOBAL_PROVIDER_SECURITY_HOOK_V1",
    "NUVIO_GLOBAL_STREAM_FACTS_V1",
    "NUVIO_GLOBAL_STREAM_IDENTITY_V1",
    "NUVIO_GLOBAL_STREAM_PRESENTATION_V1",
    "NUVIO_GLOBAL_STREAM_SCORE_V1",
    "NUVIO_GLOBAL_MEDIA_TYPE_RESOLUTION_V1",
)


def _canonicalize_clean_v2_core_boundary(data: bytes, provider_id: str) -> bytes:
    """Place one publisher-owned boundary between provider logic and whole Core Lego blocks."""
    # FINAL_CORE_BOUNDARY_OWNERSHIP_V1
    text = data.decode("utf-8", errors="strict").replace(CLEAN_V2_CORE_BOUNDARY_MARKER, "")

    # STARTFIX/CLOSEFIX defines the ownership rectangle. The historical
    # finalizer searched for an implementation marker inside the first Core
    # body, which inserted the global boundary *inside* that CORE.* rectangle.
    # Replacing that Core could then delete the boundary, and the static audit
    # correctly rejected the published order. Prefer the exact managed Lego
    # start; retain the legacy implementation-marker fallback only for older
    # non-managed clean bundles.
    managed_core_starts = [
        match.start()
        for match in re.finditer(r"/\* STARTFIX:CORE\.[A-Z0-9_.:-]+ \*/", text)
    ]
    if managed_core_starts:
        start = min(managed_core_starts)
    else:
        starts = [
            pos
            for marker in CLEAN_V2_DERIVED_CORE_MARKERS
            for pos in [text.find(f"/* {marker}")]
            if pos >= 0
        ]
        if not starts:
            raise ValueError(f"{provider_id}: clean v2 publication has no derived Core marker")
        start = min(starts)

    return (
        text[:start].rstrip()
        + "\n"
        + CLEAN_V2_CORE_BOUNDARY_MARKER
        + "\n"
        + text[start:].lstrip()
    ).encode("utf-8")



def safe_fragment(value: str) -> str:
    return re.sub(r"[^a-zA-Z0-9._-]+", "-", str(value).strip()).strip(".-")[:120] or "provider"


def _semver_tuple(value: str) -> tuple[int, int, int] | None:
    match = re.fullmatch(r"(\d+)\.(\d+)\.(\d+)", str(value or "").strip())
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def bump_provider_version(value: str, floor: str | None = None) -> str:
    """Return a strictly monotonic provider version.

    floor is the highest version already exposed to clients. A rollback may
    restore an older manifest, but rebuilt bytes must never reuse or regress
    below a version a client may already have cached.
    """
    current = _semver_tuple(value) or (1, 0, 0)
    exposed = _semver_tuple(floor or "")
    base = max(current, exposed) if exposed is not None else current
    return f"{base[0]}.{base[1]}.{base[2] + 1}"


def load_provider_version_floors() -> dict[str, str]:
    if not VERSION_FLOORS.is_file():
        return {}
    payload = json.loads(VERSION_FLOORS.read_text(encoding="utf-8"))
    if not isinstance(payload, dict) or int(payload.get("schema_version") or 0) != 1:
        raise ValueError("invalid provider-version-floors.json")
    providers = payload.get("providers")
    if not isinstance(providers, dict):
        raise ValueError("provider-version-floors.json providers must be an object")
    result: dict[str, str] = {}
    for provider_id, version in providers.items():
        key = str(provider_id or "").strip().casefold()
        value = str(version or "").strip()
        if not key or _semver_tuple(value) is None:
            raise ValueError(f"invalid provider version floor: {provider_id}={version}")
        result[key] = value
    return result


def version_is_strictly_above_floor(value: str, floor: str | None) -> bool:
    if not floor:
        return True
    current = _semver_tuple(value)
    exposed = _semver_tuple(floor)
    return current is not None and exposed is not None and current > exposed


def runtime_base_is_clean_v2(
    provider_id: str,
    provenance_row: dict[str, Any],
    runtime_path: Path,
) -> bool:
    """Classify the actual runtime seed, not merely the provenance candidate state."""
    if is_clean_reconstructed(provenance_row):
        return True
    if not is_clean_reconstruction_candidate(provenance_row):
        return False
    canonical_path, _canonical_sha = resolve_base(provider_id, provenance_row, require=True)
    return canonical_path is not None and canonical_path.resolve() == runtime_path.resolve()


def configured_authoritative_types(config: dict[str, Any], provider_id: str) -> list[str]:
    provider_key = str(provider_id or "").strip().casefold()
    patches = config.get("provider_patches") if isinstance(config, dict) else {}
    patch_row = (patches or {}).get(provider_key, {})
    published = [
        str(value)
        for value in ((patch_row.get("published_types") or []) if isinstance(patch_row, dict) else [])
        if str(value) in {"movie", "tv", "anime"}
    ]
    if published:
        return published
    capabilities = config.get("provider_capabilities") if isinstance(config, dict) else {}
    capability_row = (capabilities or {}).get(provider_key, {})
    return [
        str(value)
        for value in ((capability_row.get("catalogue_types") or []) if isinstance(capability_row, dict) else [])
        if str(value) in {"movie", "tv", "anime"}
    ]


def _normalized_media_types(values: object) -> list[str]:
    result: list[str] = []
    for value in values if isinstance(values, list) else []:
        item = str(value).strip().casefold()
        if item in {"movie", "tv", "anime"} and item not in result:
            result.append(item)
    return result


def _normalized_transport_types(values: object) -> list[str]:
    """Normalize client transport aliases without promoting them to semantic types."""
    result: list[str] = []
    for value in values if isinstance(values, list) else []:
        item = str(value).strip().casefold()
        if item in {"movie", "tv", "anime"} and item not in result:
            result.append(item)
    return result


def projected_transport_types(semantic_types: object) -> list[str]:
    """Project semantic provider capabilities onto Nuvio's transport filter."""
    semantic = _normalized_media_types(semantic_types)
    transport = list(semantic)
    if "anime" in semantic and "tv" not in transport:
        # supportedTypes is a client selection/launch surface. Anime-only
        # providers expose TV as a compatibility launch alias, but Core preserves
        # canonical anime as the provider runtime media type unless DATA
        # explicitly declares a requestTypeAlias.
        transport.append("tv")
    return transport


def semantic_manifest_types(entry: dict[str, Any]) -> list[str]:
    """Read semantic capability without confusing Nuvio transport aliases."""
    canonical = _normalized_media_types(entry.get("canonicalSupportedTypes"))
    if canonical:
        return canonical
    return _normalized_media_types(entry.get("supportedTypes"))


def manifest_type_projection_matches(entry: dict[str, Any], semantic_types: object) -> bool:
    semantic = _normalized_media_types(semantic_types)
    transport = projected_transport_types(semantic)
    if semantic_manifest_types(entry) != semantic:
        return False
    if _normalized_transport_types(entry.get("supportedTypes")) != transport:
        return False
    canonical = _normalized_media_types(entry.get("canonicalSupportedTypes"))
    if transport != semantic:
        return canonical == semantic
    return not canonical


def apply_manifest_type_projection(entry: dict[str, Any], semantic_types: object) -> bool:
    """Materialize semantic + transport media types and return whether the row changed."""
    semantic = _normalized_media_types(semantic_types)
    transport = projected_transport_types(semantic)
    before_supported = entry.get("supportedTypes")
    before_canonical = entry.get("canonicalSupportedTypes", None)

    entry["supportedTypes"] = transport
    if transport != semantic:
        entry["canonicalSupportedTypes"] = semantic
    else:
        entry.pop("canonicalSupportedTypes", None)

    return (
        before_supported != entry.get("supportedTypes")
        or before_canonical != entry.get("canonicalSupportedTypes", None)
    )


def configured_manifest_overrides(config: dict[str, Any], provider_id: str) -> dict[str, Any]:
    patches = config.get("provider_patches") if isinstance(config, dict) else {}
    patch_row = (patches or {}).get(str(provider_id or "").strip().casefold(), {})
    if not isinstance(patch_row, dict):
        return {}

    result: dict[str, Any] = {}
    overrides = patch_row.get("manifest_overrides")
    if isinstance(overrides, dict) and overrides.get("enabled") is False:
        result["enabled"] = False

    published_formats = patch_row.get("published_formats")
    if isinstance(published_formats, list):
        normalized: list[str] = []
        for value in published_formats:
            item = str(value or "").strip().casefold()
            if item and item not in normalized:
                normalized.append(item)
        if normalized:
            result["formats"] = normalized
    return result


def strip_unproven_adaptive_language(data: bytes) -> tuple[bytes, int]:
    text = data.decode("utf-8", errors="strict")
    cursor = 0
    changed = 0
    parts: list[str] = []
    while True:
        start = text.find(ADAPTIVE_MARKER, cursor)
        if start < 0:
            parts.append(text[cursor:])
            break
        parts.append(text[cursor:start])
        call = text.find(ADAPTIVE_CALL, start)
        end = text.find(");", call) if call >= 0 else -1
        if call < 0 or end < 0:
            raise ValueError("unterminated adaptive runtime recovery wrapper")
        segment = text[start : end + 2]
        cleaned = segment.replace('language:"fr",headers:', 'headers:')
        if cleaned != segment:
            changed += 1
        parts.append(cleaned)
        cursor = end + 2
    if not changed:
        return data, 0
    return "".join(parts).encode("utf-8"), changed


def reapply_adaptive_runtime_revision(data: bytes, provenance_row: dict[str, Any] | None) -> tuple[bytes, list[dict[str, Any]]]:
    if not isinstance(provenance_row, dict):
        return data, []
    accepted = [
        record for record in (provenance_row.get("local_patches") or [])
        if isinstance(record, dict)
        and record.get("type") == "patch_profile"
        and record.get("profile") == "adaptive_runtime_recovery"
        and record.get("phase") == "runtime"
        and isinstance(record.get("options"), dict)
    ]
    if not accepted:
        return data, []

    current = accepted[-1]
    revision = int(current.get("revision") or 0)
    # A published V5 bundle must never be downgraded through the historical V4
    # migrator just because older provenance has no explicit revision field.
    if ADAPTIVE_MARKER_V5.encode("utf-8") in data:
        return data, []

    # V4 is historical input only. Any legacy adaptive provenance now migrates
    # straight to the sole current V5 implementation.
    marker_present = (
        ADAPTIVE_MARKER_V5.encode("utf-8") in data
        or ADAPTIVE_MARKER.encode("utf-8") in data
    )
    preserved_ci_uncertain = (
        str(provenance_row.get("activation_mode") or "") == "preserved_current_ci_uncertain"
        and str(provenance_row.get("preserved_reason") or "")
        == "ci_uncertain_kept_last_published_artifact"
    )
    if not marker_present and preserved_ci_uncertain:
        return data, []

    options = dict(current["options"])
    script = ADAPTIVE_SCRIPT_V5
    module_name = "nuvio_reapply_adaptive_runtime_v5"
    spec = importlib.util.spec_from_file_location(module_name, script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load adaptive runtime patcher: {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    patched = module.apply(data.decode("utf-8", errors="strict"), options=options).encode("utf-8")
    if patched == data:
        return data, []
    return patched, [{
        "type": "migration",
        "name": "adaptive_runtime_implementation_revision",
        "phase": "runtime",
        "profile": "adaptive_runtime_recovery",
        "runtime_revision": "generic-core-v3",
        "migrated_from_revision": revision,
    }]


def reapply_adaptive_domain_revision(data: bytes) -> tuple[bytes, list[dict[str, Any]]]:
    text = data.decode("utf-8", errors="strict")
    start = text.find(ADAPTIVE_DOMAIN_BEGIN)
    if start < 0:
        return data, []
    end = text.find(ADAPTIVE_DOMAIN_END, start)
    if end < 0:
        raise ValueError("unterminated adaptive domain recovery wrapper")
    segment = text[start : end + len(ADAPTIVE_DOMAIN_END)]
    groups = None
    for encoded in re.findall(r'"([A-Za-z0-9+/=]{16,})"', segment):
        try:
            decoded = json.loads(base64.b64decode(encoded).decode("utf-8"))
        except Exception:
            continue
        if isinstance(decoded, list):
            candidate = decoded
        elif isinstance(decoded, dict):
            candidate = decoded.get("groups")
        else:
            candidate = None
        if isinstance(candidate, list) and all(isinstance(row, dict) for row in candidate):
            groups = candidate
    if not groups:
        return data, []
    spec = importlib.util.spec_from_file_location("nuvio_reapply_adaptive_domain", ADAPTIVE_DOMAIN_SCRIPT)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load adaptive domain patcher: {ADAPTIVE_DOMAIN_SCRIPT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    patched = module.apply(text, options={"groups": groups}).encode("utf-8")
    if patched == data:
        return data, []
    return patched, [{
        "type": "migration",
        "name": "adaptive_domain_implementation_revision",
        "phase": "runtime",
        "profile": "adaptive_domain_recovery",
        "runtime_revision": str(getattr(module, "IMPLEMENTATION_REVISION", "current")),
    }]


def load_manifest(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict) or not isinstance(value.get("scrapers"), list):
        raise ValueError(f"invalid manifest structure: {path.relative_to(ROOT)}")
    return value


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_manifest(path: Path, value: dict[str, Any]) -> None:
    write_json(path, value)


def _origin_belongs_to_other_provider(
    provider_id: str,
    origin_host: str,
    api_hosts: dict[str, set[str]],
) -> bool:
    provider_key = str(provider_id).casefold()
    return any(
        owner != provider_key
        and any(_host_belongs(origin_host, owner_host) for owner_host in hosts)
        for owner, hosts in api_hosts.items()
    )


def sanitize_capability_origins(config: dict[str, Any]) -> tuple[dict[str, Any], int]:
    """Drop API origins owned by another provider from generated capability metadata."""
    patches = config.get("provider_patches") if isinstance(config.get("provider_patches"), dict) else {}
    api_hosts = _provider_api_hosts(patches)
    capabilities = config.get("provider_capabilities") if isinstance(config.get("provider_capabilities"), dict) else {}
    removed = 0
    for provider_id, row in capabilities.items():
        if not isinstance(row, dict) or not isinstance(row.get("observed_origins"), list):
            continue
        kept: list[Any] = []
        for value in row["observed_origins"]:
            origin_host = _host(value)
            if origin_host and _origin_belongs_to_other_provider(provider_id, origin_host, api_hosts):
                removed += 1
                continue
            kept.append(value)
        row["observed_origins"] = kept
    meta = config.setdefault("provider_engine_normalization", {})
    if isinstance(meta, dict):
        meta["removed_cross_provider_capability_origins"] = removed
    return config, removed


def publication_configured_safety_quarantine(
    data: bytes,
    provider_id: str,
    config: dict[str, Any],
) -> tuple[bytes, str | None]:
    """Replay configured safety quarantine as derived publication state.

    ProviderBase v2 deliberately excludes terminal quarantine wrappers. A
    configured safety quarantine must therefore be re-materialized only on the
    published bundle, from durable configuration, after provider/Core assembly.
    """
    patches = config.get("provider_patches") if isinstance(config, dict) else {}
    patch = (patches or {}).get(provider_id.casefold(), {})
    if not isinstance(patch, dict):
        return data, None
    overrides = patch.get("manifest_overrides") or {}
    scripts = [str(value) for value in patch.get("patch_scripts") or []]
    if (
        patch.get("capability") != "quarantined"
        or not isinstance(overrides, dict)
        or overrides.get("enabled") is not False
        or "scripts/provider_patches/quarantine_provider_v1.py" not in scripts
    ):
        return data, None
    options_by_script = patch.get("patch_script_options") or {}
    if not isinstance(options_by_script, dict):
        raise ValueError(f"{provider_id}: invalid quarantine patch_script_options")
    options = options_by_script.get("scripts/provider_patches/quarantine_provider_v1.py") or {}
    if not isinstance(options, dict):
        raise ValueError(f"{provider_id}: invalid quarantine options")
    reason = str(options.get("reason") or "").strip()
    if not reason:
        raise ValueError(f"{provider_id}: configured safety quarantine has no reason")
    text = apply_terminal_quarantine(
        data.decode("utf-8", errors="strict"),
        options={"reason": reason},
        context={"provider_id": provider_id},
    )
    return text.encode("utf-8"), reason


def _audit_terminal_evidence_state(provenance_row: dict[str, Any]) -> str:
    """Classify current terminal-audit evidence as contradiction, clean, or inconclusive.

    A published safety quarantine may be released only by fresh playable clean
    evidence. Missing/partial/network-inconclusive evidence must preserve the
    existing quarantine LKG rather than silently materializing active ProviderBase
    bytes behind a disabled manifest row.
    """
    gates = provenance_row.get("activation_gates")
    if not isinstance(gates, dict):
        return "inconclusive"
    identity = gates.get("10_content_identity_integrity")
    playable = gates.get("00_current_playable_stream")
    if not isinstance(identity, dict) or not isinstance(playable, dict):
        return "inconclusive"
    identity_evidence = identity.get("evidence")
    playable_evidence = playable.get("evidence")
    if not isinstance(identity_evidence, dict) or not isinstance(playable_evidence, dict):
        return "inconclusive"
    contradictions = int(identity_evidence.get("identity_contradiction_count") or 0)
    duration_mismatches = int(identity_evidence.get("duration_identity_mismatch_count") or 0)
    playable_streams = int(playable_evidence.get("streams_playable") or 0)
    if playable_streams <= 0:
        return "inconclusive"
    if contradictions > 0 or duration_mismatches > 0:
        return "contradiction"
    return "clean"


def _audit_terminal_contradiction_is_current(provenance_row: dict[str, Any]) -> bool:
    return _audit_terminal_evidence_state(provenance_row) == "contradiction"


def stale_terminal_audit_quarantine(relative: str, provenance_row: dict[str, Any]) -> bool:
    """Return true only for an old terminal audit quarantine disproved by current evidence."""
    if "--nuvio-audit-quarantine--" not in relative:
        return False
    scopes = provenance_row.get("catalogue_audit_quarantine_scopes")
    if isinstance(scopes, list) and scopes:
        return False
    mode = str(provenance_row.get("activation_mode") or "").strip().casefold()
    blockers = {str(value) for value in (provenance_row.get("activation_blockers") or []) if str(value)}
    marked = mode.startswith("catalogue_audit_") or AUDIT_QUARANTINE_BLOCKER in blockers
    if not marked:
        return False
    return _audit_terminal_evidence_state(provenance_row) == "clean"


def publication_audit_quarantine(
    data: bytes,
    provider_id: str,
    relative: str,
    provenance_row: dict[str, Any],
) -> tuple[bytes, str | None]:
    """Replay only a currently evidenced publication-scoped audit quarantine.

    Scoped quarantine carries its own durable affected scope. Terminal quarantine
    is more destructive and therefore requires current playable wrong-content
    evidence; a historical filename/blocker alone can never keep a recovered
    provider inert forever.
    """
    mode = str(provenance_row.get("activation_mode") or "").strip().casefold()
    blockers = {str(value) for value in (provenance_row.get("activation_blockers") or []) if str(value)}
    scopes = provenance_row.get("catalogue_audit_quarantine_scopes")
    marked = (
        "--nuvio-audit-quarantine--" in relative
        and (
            mode.startswith("catalogue_audit_")
            or AUDIT_QUARANTINE_BLOCKER in blockers
            or (isinstance(scopes, list) and bool(scopes))
        )
    )
    if not marked:
        return data, None

    if isinstance(scopes, list) and scopes:
        text = scoped_quarantine_source(
            data.decode("utf-8", errors="strict"),
            provider_id,
            scopes,
        )
        return text.encode("utf-8"), "scoped"

    evidence_state = _audit_terminal_evidence_state(provenance_row)
    if evidence_state == "clean":
        return data, None

    # Contradictory evidence keeps the quarantine for the obvious reason.
    # Inconclusive evidence keeps it as LKG: only fresh playable clean proof may
    # release an already-published terminal safety quarantine.
    text = apply_terminal_quarantine(
        data.decode("utf-8", errors="strict"),
        options={"reason": AUDIT_QUARANTINE_BLOCKER},
        context={"provider_id": provider_id},
    )
    return text.encode("utf-8"), "terminal"


def assert_final_provider_config(data: bytes, provider_id: str) -> None:
    # FINAL_PROVIDER_CONFIG_INVARIANT_V1
    text = data.decode("utf-8", errors="strict")
    if "NIAKVIO_PROVIDER_BASE_OWNED_V3" not in text:
        return
    canonical = canonical_id(provider_id)
    fix_id = f"PROVIDER.{canonical.upper()}.CONFIG.V1"
    start = f"/* STARTFIX:{fix_id} */"
    close = f"/* CLOSEFIX:{fix_id} */"
    declaration = "const NIAKVIO_PROVIDER_MODEL = Object.freeze("
    if text.count(start) != 1 or text.count(close) != 1:
        raise ValueError(
            f"{provider_id}: final published Provider CONFIG cardinality invalid "
            f"start={text.count(start)} close={text.count(close)}"
        )
    if text.count(declaration) != 1:
        raise ValueError(
            f"{provider_id}: final published NIAKVIO_PROVIDER_MODEL declaration "
            f"count={text.count(declaration)} expected=1"
        )
    if not (text.index(start) < text.index(declaration) < text.index(close)):
        raise ValueError(f"{provider_id}: Provider model declaration escaped CONFIG Lego")
    if text.count("/* BEGIN NIAKVIO_PROVIDER */") != 1 or text.count("/* END NIAKVIO_PROVIDER */") != 1:
        raise ValueError(f"{provider_id}: final Provider envelope cardinality invalid")


def _compact_validation_detail(raw: str, *, max_line: int = 1600) -> str:
    lines = str(raw or "").splitlines()
    compact: list[str] = []
    for line in lines:
        if len(line) > max_line:
            compact.append(f"<provider source omitted chars={len(line)}>")
        else:
            compact.append(line)
    return "\n".join(compact).strip()


def validate_artifact(data: bytes, provider_id: str) -> None:
    assert_final_provider_config(data, provider_id)
    with tempfile.NamedTemporaryFile(suffix=".js", delete=False, dir=ROOT) as handle:
        handle.write(data)
        temporary = Path(handle.name)
    try:
        result = subprocess.run(
            ["node", str(ROOT / "scripts" / "validate_provider_artifact.cjs"), str(temporary)],
            capture_output=True,
            text=True,
            check=False,
        )
        if result.returncode:
            raw_detail = "\n".join(v.strip() for v in (result.stdout, result.stderr) if v.strip())
            detail = _compact_validation_detail(raw_detail)
            raise ValueError(f"patched published provider rejected provider={provider_id}:\n{detail or 'no diagnostic'}")
    finally:
        temporary.unlink(missing_ok=True)


def published_name(
    provider_id: str,
    old_path: Path,
    digest: str,
    *,
    audit_quarantined: bool = False,
) -> str:
    parts = old_path.stem.split("--")
    source = parts[-2] if len(parts) >= 3 else "nuvio"
    if not audit_quarantined and source.endswith("-audit-quarantine"):
        source = source[: -len("-audit-quarantine")] or "nuvio"
    return f"{safe_fragment(provider_id.casefold())}--{safe_fragment(source)}--{digest[:16]}.js"


def merge_patch_records(existing: Any, records: list[dict[str, Any]]) -> list[Any]:
    merged = list(existing) if isinstance(existing, list) else []
    for record in records:
        if record not in merged:
            merged.append(record)
    return merged


PUBLICATION_CONTRACT_SCHEMA = 4
LEGACY_PUBLICATION_CONTRACT_SCHEMA = 2
PUBLICATION_CONTRACT_FILES = (
    "scripts/reapply_published_overrides.py",
    "scripts/apply_provider_overrides.py",
    "scripts/adaptive_runtime/html_class_token_exact_v1.py",
    "scripts/provider_base_store.py",
    "scripts/materialize_provider_v3_all.py",
    "scripts/override_text_utils.py",
    "scripts/provider_engine_normalizer.py",
    "scripts/provider_security_hardening.py",
    "scripts/provider_byte_stability.py",
    "scripts/validate_provider_artifact.cjs",
    "package-lock.json",
    # provider-version-floors.json is post-publication downgrade guard metadata,
    # not a provider build input. Keeping it out of the shared contract hash
    # prevents one provider's floor update from invalidating every published
    # provider's build fingerprint.
)

SHARED_CORE_PUBLICATION_FILES = (
    GLOBAL_DESKTOP_RUNTIME_COMPAT,
    GLOBAL_RUNTIME_COMPAT,
    GLOBAL_PROVIDER_RUNTIME_DISPATCH,
    GLOBAL_STREAM_FACTS,
    GLOBAL_STREAM_IDENTITY,
    GLOBAL_MEDIA_TYPE_RESOLUTION,
    GLOBAL_STREAM_PRESENTATION,
    GLOBAL_STREAM_SCORE,
    GLOBAL_STREAM_SANITIZER,
    GLOBAL_RUNTIME_MEDIA_SAFETY,
    GLOBAL_PROVIDER_BRANDING,
)


def _global_patch_script_paths(value: Any) -> set[str]:
    """Collect globally referenced Provider/Core Lego source files.

    Provider-local rows are excluded by publication_contract_sha before this
    helper runs. Any scripts/provider_patches/*.py reference left in the global
    configuration is therefore a shared build input and must invalidate every
    published provider when its source changes.
    """
    paths: set[str] = set()
    if isinstance(value, dict):
        for nested in value.values():
            paths.update(_global_patch_script_paths(nested))
    elif isinstance(value, (list, tuple, set)):
        for nested in value:
            paths.update(_global_patch_script_paths(nested))
    elif isinstance(value, str):
        relative = value.strip()
        if relative.startswith("scripts/provider_patches/") and relative.endswith(".py"):
            paths.add(relative)
    return paths



def _canonical_sha(value: Any) -> str:
    return hashlib.sha256(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()


def _publication_file_sha(relative: str, path: Path) -> str:
    """Hash build inputs while excluding release-only metadata.

    package-lock.json participates because dependency/integrity drift can change
    the build environment. Its root package version is synchronized to the Nuvio
    release *after* provider reconstruction, however, and cannot affect provider
    bytes. Excluding only those two release fields prevents a self-invalidating
    publication fingerprint while keeping the entire dependency graph locked.
    """
    if relative != "package-lock.json":
        return hashlib.sha256(path.read_bytes()).hexdigest()
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ValueError("package-lock.json must be an object")
    normalized = json.loads(json.dumps(payload))
    normalized.pop("version", None)
    packages = normalized.get("packages")
    if isinstance(packages, dict) and isinstance(packages.get(""), dict):
        packages[""].pop("version", None)
    return _canonical_sha(normalized)


def _contract_file_hashes(relatives: set[str]) -> dict[str, str]:
    files: dict[str, str] = {}
    for relative in sorted(relatives):
        path = (ROOT / relative).resolve()
        try:
            path.relative_to(ROOT.resolve())
        except ValueError as exc:
            raise ValueError(f"unsafe publication contract input: {relative}") from exc
        if not path.is_file():
            raise ValueError(f"missing publication contract input: {relative}")
        files[relative] = _publication_file_sha(relative, path)
    return files


def _local_provider_python_imports(relative: str) -> set[str]:
    """Static local imports that change the bytes emitted by one authored Lego.

    Hash the family renderer source, not just its direct registered adapter.
    Resolve literal local Python AST imports only, never execute a module.
    """
    if not relative.startswith("scripts/") or not relative.endswith(".py"):
        return set()
    root = ROOT.resolve()
    source = (root / relative).resolve()
    if not source.is_relative_to(root / "scripts") or not source.is_file():
        return set()
    try:
        tree = ast.parse(source.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, SyntaxError):
        return set()
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(item.name for item in node.names)
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                names.add(node.module)
                for item in node.names:
                    names.add(node.module + "." + item.name)
    imports: set[str] = set()
    for name in sorted(names):
        if not name or not all(part.isidentifier() for part in name.split(".")):
            continue
        relpath = name.replace(".", "/") + ".py"
        for candidate in (root / "scripts" / relpath, root / "scripts/provider_patches" / relpath):
            resolved = candidate.resolve()
            if resolved.is_relative_to(root / "scripts") and resolved.is_file():
                imports.add(resolved.relative_to(root).as_posix())
                break
    return imports


def _provider_script_paths(config: dict[str, Any], provider_id: str) -> set[str]:
    patches = config.get("provider_patches")
    row = patches.get(provider_id) if isinstance(patches, dict) else None
    if not isinstance(row, dict):
        return set()
    paths: set[str] = set()
    for key in ("provider_lego_scripts", "patch_scripts"):
        raw = row.get(key)
        values = [raw] if isinstance(raw, str) else list(raw or []) if isinstance(raw, list) else []
        for value in values:
            relative = str(value or "").strip()
            if relative:
                paths.add(relative)
    pending = sorted(paths)
    while pending:
        if len(paths) > 96:
            raise ValueError(f"{provider_id}: provider-local authoring dependency fanout >96")
        for dep in sorted(_local_provider_python_imports(pending.pop())):
            if dep not in paths:
                paths.add(dep)
                pending.append(dep)
    return paths


def _static_knowledge_contract(
    static_knowledge: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    if static_knowledge is None:
        loaded = json.loads(STATIC_KNOWLEDGE.read_text(encoding="utf-8"))
    else:
        loaded = static_knowledge
    if not isinstance(loaded, dict):
        raise ValueError("Provider v3 static knowledge must be an object")
    providers = loaded.get("providers")
    if not isinstance(providers, dict):
        raise ValueError("Provider v3 static knowledge providers map required")
    global_static = {
        key: value
        for key, value in loaded.items()
        if key != "providers"
    }
    return global_static, providers


def legacy_publication_contract_sha(config: dict[str, Any]) -> str:
    """Schema-v2 fingerprint retained only to verify pre-migration provenance."""
    relatives = set(PUBLICATION_CONTRACT_FILES)
    relatives.add("automation/provider-v3-static-knowledge.json")
    patch_dir = ROOT / "scripts" / "provider_patches"
    if patch_dir.is_dir():
        relatives.update(
            path.relative_to(ROOT).as_posix()
            for path in patch_dir.rglob("*.py")
            if path.is_file()
        )
    return _canonical_sha({
        "schema_version": LEGACY_PUBLICATION_CONTRACT_SCHEMA,
        "config": config,
        "files": _contract_file_hashes(relatives),
    })


def publication_contract_sha(
    config: dict[str, Any],
    static_knowledge: dict[str, Any] | None = None,
) -> str:
    """Hash only build inputs shared by every provider.

    Provider-local DATA, static knowledge and provider-owned Lego source are
    deliberately excluded here and fingerprinted by :func:`provider_policy_sha`.
    This prevents one provider's hub/route/runtime/static change from invalidating
    every other provider while retaining top-level static policy as a global input.
    """
    global_config = {
        key: value
        for key, value in config.items()
        if key not in {"provider_patches", "provider_capabilities"}
    }
    global_static, _providers = _static_knowledge_contract(static_knowledge)
    shared_files = (
        set(PUBLICATION_CONTRACT_FILES)
        | set(SHARED_CORE_PUBLICATION_FILES)
        | _global_patch_script_paths(global_config)
    )
    return _canonical_sha({
        "schema_version": PUBLICATION_CONTRACT_SCHEMA,
        "config": global_config,
        "static": global_static,
        "files": _contract_file_hashes(shared_files),
    })


def provider_policy_sha(
    config: dict[str, Any],
    provider_id: str,
    static_knowledge: dict[str, Any] | None = None,
) -> str:
    provider_id = str(provider_id or "").strip().casefold()
    patches = config.get("provider_patches")
    capabilities = config.get("provider_capabilities")
    patch = patches.get(provider_id) if isinstance(patches, dict) else None
    capability = capabilities.get(provider_id) if isinstance(capabilities, dict) else None
    _global_static, static_rows = _static_knowledge_contract(static_knowledge)
    static_row = static_rows.get(provider_id)
    script_paths = _provider_script_paths(config, provider_id)
    return _canonical_sha({
        "schema_version": PUBLICATION_CONTRACT_SCHEMA,
        "provider_id": provider_id,
        "patch": patch if isinstance(patch, dict) else None,
        "capability": capability if isinstance(capability, dict) else None,
        "static": static_row if isinstance(static_row, dict) else None,
        "provider_files": _contract_file_hashes(script_paths),
    })


def _adaptive_runtime_contract(row: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "profile": record.get("profile"),
            "phase": record.get("phase"),
            "revision": record.get("revision"),
            "options": record.get("options"),
        }
        for record in (row.get("local_patches") or [])
        if isinstance(record, dict)
        and record.get("type") == "patch_profile"
        and record.get("profile") == "adaptive_runtime_recovery"
        and record.get("phase") == "runtime"
    ]


def legacy_provider_build_input_sha(
    provider_id: str,
    base_sha256: str,
    contract_sha256: str,
    provenance_row: dict[str, Any],
) -> str:
    return _canonical_sha({
        "schema_version": LEGACY_PUBLICATION_CONTRACT_SCHEMA,
        "provider_id": str(provider_id).casefold(),
        "base_sha256": str(base_sha256).casefold(),
        "publication_contract_sha256": str(contract_sha256).casefold(),
        "adaptive_runtime": _adaptive_runtime_contract(provenance_row),
        "preservation": {
            "activation_mode": provenance_row.get("activation_mode"),
            "preserved_reason": provenance_row.get("preserved_reason"),
            "catalogue_audit_quarantine_scopes": provenance_row.get("catalogue_audit_quarantine_scopes"),
        },
    })


def provider_build_input_sha(
    provider_id: str,
    base_sha256: str,
    contract_sha256: str,
    provider_policy_sha256: str,
    provenance_row: dict[str, Any],
) -> str:
    return _canonical_sha({
        "schema_version": PUBLICATION_CONTRACT_SCHEMA,
        "provider_id": str(provider_id).casefold(),
        "base_sha256": str(base_sha256).casefold(),
        "publication_contract_sha256": str(contract_sha256).casefold(),
        "provider_policy_sha256": str(provider_policy_sha256).casefold(),
        "adaptive_runtime": _adaptive_runtime_contract(provenance_row),
        "preservation": {
            "activation_mode": provenance_row.get("activation_mode"),
            "preserved_reason": provenance_row.get("preserved_reason"),
            "catalogue_audit_quarantine_scopes": provenance_row.get("catalogue_audit_quarantine_scopes"),
        },
    })


def fast_fixed_point_check(
    primary: dict[str, Any],
    primary_path: Path,
    secondary_paths: tuple[Path, ...],
    config: dict[str, Any],
    provenance: dict[str, Any] | None,
    *,
    removed_hooks: list[Any],
    removed_origins: int,
) -> tuple[bool, str]:
    """Verify immutable inputs/references without rebuilding provider JavaScript."""
    if provenance is None or not isinstance(provenance.get("providers"), dict):
        return False, "missing-provenance"
    if removed_hooks or removed_origins:
        return False, "sanitized-config-stale"

    rows = provenance["providers"]
    version_floors = load_provider_version_floors()
    contract_meta = provenance.get("provider_publication_contract")
    if not isinstance(contract_meta, dict):
        return False, "missing-publication-contract"
    contract_schema = int(contract_meta.get("schema_version") or 0)
    if contract_schema == LEGACY_PUBLICATION_CONTRACT_SCHEMA:
        contract_sha = legacy_publication_contract_sha(config)
    elif contract_schema == PUBLICATION_CONTRACT_SCHEMA:
        contract_sha = publication_contract_sha(config)
    else:
        return False, "publication-contract-schema-changed"
    if str(contract_meta.get("sha256") or "").casefold() != contract_sha:
        return False, "publication-contract-changed"

    primary_by_id: dict[str, dict[str, Any]] = {}
    for entry in primary.get("scrapers") or []:
        if not isinstance(entry, dict):
            continue
        provider_id = str(entry.get("id") or "").strip().casefold()
        relative = str(entry.get("filename") or "").strip()
        if not provider_id:
            return False, "invalid-primary-row:missing-id"
        if relative.startswith("provider-disabled/"):
            if entry.get("enabled") is not False:
                return False, f"disabled-row-enabled:{provider_id}"
            disabled_path = (ROOT / relative).resolve()
            disabled_root = (ROOT / "provider-disabled").resolve()
            if disabled_root not in disabled_path.parents or not disabled_path.is_file():
                return False, f"missing-disabled-bundle:{provider_id}"
            continue
        if not relative.startswith("providers/"):
            return False, f"invalid-primary-row:{provider_id}"
        primary_by_id[provider_id] = entry
        floor = version_floors.get(provider_id)
        if floor and not version_is_strictly_above_floor(str(entry.get("version") or ""), floor):
            return False, f"provider-version-floor:{provider_id}:{entry.get('version')}<={floor}"
        row = rows.get(provider_id)
        if not isinstance(row, dict):
            return False, f"missing-provenance:{provider_id}"
        base_path, base_sha = resolve_runtime_base(provider_id, row, require=True)
        assert base_path is not None and base_sha is not None
        if contract_schema == LEGACY_PUBLICATION_CONTRACT_SCHEMA:
            expected_input = legacy_provider_build_input_sha(provider_id, base_sha, contract_sha, row)
        else:
            policy_sha = provider_policy_sha(config, provider_id)
            if str(row.get("provider_policy_sha256") or "").casefold() != policy_sha:
                return False, f"provider-policy-changed:{provider_id}"
            expected_input = provider_build_input_sha(
                provider_id,
                base_sha,
                contract_sha,
                policy_sha,
                row,
            )
        if str(row.get("build_input_sha256") or "").casefold() != expected_input:
            return False, f"provider-input-changed:{provider_id}"
        if str(row.get("published_filename") or "") != relative:
            return False, f"published-reference-drift:{provider_id}"
        public_path = (ROOT / relative).resolve()
        try:
            public_path.relative_to(PROVIDERS.resolve())
        except ValueError:
            return False, f"unsafe-public-path:{provider_id}"
        if not public_path.is_file():
            return False, f"missing-public-bundle:{provider_id}"
        try:
            assert_final_provider_config(public_path.read_bytes(), provider_id)
        except ValueError as exc:
            return False, f"final-provider-config:{provider_id}:{exc}"
        actual_public_sha = hashlib.sha256(public_path.read_bytes()).hexdigest()
        if actual_public_sha != str(row.get("sha256") or "").casefold():
            return False, f"public-sha-drift:{provider_id}"
        proof = row.get("final_fixed_point")
        if not isinstance(proof, dict):
            return False, f"missing-fixed-point-proof:{provider_id}"
        if proof.get("verified") is not True or proof.get("mangle") is not False:
            return False, f"invalid-fixed-point-proof:{provider_id}"
        if str(proof.get("tool") or "") != "raw-bytes":
            return False, f"fixed-point-tool-changed:{provider_id}"
        if str(proof.get("tool_version") or "") != BYTE_STABILITY_VERSION:
            return False, f"fixed-point-tool-version-changed:{provider_id}"
        if str(proof.get("sha256") or "").casefold() != actual_public_sha:
            return False, f"fixed-point-proof-sha-drift:{provider_id}"

        authoritative_types = configured_authoritative_types(config, provider_id) or semantic_manifest_types(entry)
        if authoritative_types and not manifest_type_projection_matches(entry, authoritative_types):
            return False, f"supported-types-drift:{provider_id}"
        for key, value in configured_manifest_overrides(config, provider_id).items():
            if entry.get(key) != value:
                return False, f"manifest-override-drift:{provider_id}"

    # PROVENANCE may retain archived provider rows beside the current dynamic
    # Global+France publication set. The loop above is authoritative for the
    # current release: every current provider must exist in provenance and
    # satisfy its input/reference/fixed-point contracts. Historical rows are
    # knowledge only and must never impose a frozen catalogue cardinality.

    for path in secondary_paths:
        payload = load_manifest(path)
        if payload is None:
            continue
        for entry in payload.get("scrapers") or []:
            if not isinstance(entry, dict):
                continue
            provider_id = str(entry.get("id") or "").strip().casefold()
            primary_entry = primary_by_id.get(provider_id)
            if primary_entry is None:
                continue
            if entry.get("filename") != "../" + str(primary_entry.get("filename") or ""):
                return False, f"secondary-reference-drift:{path.name}:{provider_id}"
            if primary_entry.get("version") and entry.get("version") != primary_entry.get("version"):
                return False, f"secondary-version-drift:{path.name}:{provider_id}"
            if isinstance(primary_entry.get("supportedTypes"), list):
                if entry.get("supportedTypes") != primary_entry.get("supportedTypes"):
                    return False, f"secondary-types-drift:{path.name}:{provider_id}"
            if entry.get("canonicalSupportedTypes") != primary_entry.get("canonicalSupportedTypes"):
                return False, f"secondary-canonical-types-drift:{path.name}:{provider_id}"
            for key, value in configured_manifest_overrides(config, provider_id).items():
                if entry.get(key) != value:
                    return False, f"secondary-override-drift:{path.name}:{provider_id}"

    return True, (
        f"fixed-point inputs={len(primary_by_id)} contract={contract_sha[:16]} "
        f"primary={primary_path.relative_to(ROOT).as_posix()}"
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    parser.add_argument(
        "--primary",
        default=None,
        help="Repository-relative manifest transaction to update (default: pending manifest.next.json when present, otherwise manifest.json)",
    )
    parser.add_argument(
        "--skip-secondary",
        action="store_true",
        help="Do not rewrite language projection manifests for a pending transaction",
    )
    args = parser.parse_args()

    primary_arg = (
        Path(args.primary)
        if args.primary
        else Path("manifest.next.json" if (ROOT / "manifest.next.json").is_file() else "manifest.json")
    )
    if primary_arg.is_absolute():
        raise ValueError("--primary must be repository-relative")
    primary_path = (ROOT / primary_arg).resolve()
    try:
        primary_path.relative_to(ROOT.resolve())
    except ValueError as exc:
        raise ValueError("--primary escapes repository root") from exc
    pending_transaction = primary_arg.as_posix() == "manifest.next.json"
    secondary_paths = () if args.skip_secondary or pending_transaction else SECONDARY

    primary = load_manifest(primary_path)
    if primary is None:
        raise ValueError(f"{primary_arg.as_posix()} is missing")

    provenance: dict[str, Any] | None = None
    provenance_rows: dict[str, Any] = {}
    if PROVENANCE.exists():
        loaded = json.loads(PROVENANCE.read_text(encoding="utf-8"))
        if not isinstance(loaded, dict) or not isinstance(loaded.get("providers"), dict):
            raise ValueError("invalid PROVENANCE.json structure")
        provenance = loaded
        provenance_rows = loaded["providers"]

    updates: dict[str, tuple[str, str]] = {}
    outputs: dict[str, bytes] = {}
    old_paths: set[str] = set()
    provenance_updates: dict[str, dict[str, Any]] = {}
    applied_count = 0

    override_config, removed_hooks = sanitize_provider_hooks(load_overrides(), ROOT)
    override_config, removed_origins = sanitize_capability_origins(override_config)
    static_knowledge = json.loads(STATIC_KNOWLEDGE.read_text(encoding="utf-8"))
    static_rows = static_knowledge.get("providers")
    if not isinstance(static_rows, dict):
        raise ValueError("Provider v3 static knowledge providers map required")
    structured_patches = override_config.get("provider_patches")
    structured_capabilities = override_config.get("provider_capabilities")
    if not isinstance(structured_patches, dict) or not isinstance(structured_capabilities, dict):
        raise ValueError("structured Provider DATA maps required for publication")
    if not args.check:
        write_json(OVERRIDES, override_config)

    if args.check:
        fast_ok, fast_reason = fast_fixed_point_check(
            primary,
            primary_path,
            secondary_paths,
            override_config,
            provenance,
            removed_hooks=removed_hooks,
            removed_origins=removed_origins,
        )
        if fast_ok:
            print(f"FIELD_PROVIDER_FAST_FIXED_POINT status=hit {fast_reason}")
            print("published provider overrides are current")
            return 0
        print(f"FIELD_PROVIDER_FAST_FIXED_POINT status=miss reason={fast_reason}")

    version_floors = load_provider_version_floors()
    publication_contract = publication_contract_sha(override_config)
    removed_wrappers_total = 0
    for entry in primary["scrapers"]:
        if not isinstance(entry, dict):
            continue
        provider_id = str(entry.get("id") or "").strip().casefold()
        relative = str(entry.get("filename") or "").strip()
        if not provider_id or not relative.startswith("providers/"):
            continue
        path = (ROOT / relative).resolve()
        if PROVIDERS.resolve() not in path.parents or not path.is_file():
            raise ValueError(f"missing or unsafe published provider: {relative}")

        authoritative_types = configured_authoritative_types(override_config, provider_id) or semantic_manifest_types(entry)
        types_changed = bool(authoritative_types and apply_manifest_type_projection(entry, authoritative_types))
        manifest_overrides = configured_manifest_overrides(override_config, provider_id)
        manifest_changed = any(entry.get(key) != value for key, value in manifest_overrides.items())
        if manifest_overrides:
            entry.update(manifest_overrides)

        # The published bundle is only a derived artifact. Provider logic always
        # starts from the durable ProviderBase captured by the provider pipeline.
        original = path.read_bytes()
        provider_provenance = provenance_rows.get(provider_id) if provenance_rows else None
        if not isinstance(provider_provenance, dict):
            raise ValueError(f"{provider_id}: missing provenance required for durable ProviderBase")
        provider_base_path, provider_base_sha = resolve_runtime_base(
            provider_id,
            provider_provenance,
            require=True,
        )
        assert provider_base_path is not None and provider_base_sha is not None
        provider_base = provider_base_path.read_bytes()
        isolated_text, removed_wrappers = strip_foreign_provider_wrappers(
            provider_base.decode("utf-8", errors="strict"), provider_id, override_config
        )
        removed_wrappers_total += len(removed_wrappers)
        isolated = isolated_text.encode("utf-8")
        migrated, adaptive_language_repairs = strip_unproven_adaptive_language(isolated)
        clean_v2_base = runtime_base_is_clean_v2(
            provider_id,
            provider_provenance,
            provider_base_path,
        )
        if clean_v2_base:
            patch_row = structured_patches.get(provider_id)
            capability_row = structured_capabilities.get(provider_id)
            static_row = static_rows.get(provider_id)
            if not isinstance(patch_row, dict) or not isinstance(capability_row, dict) or not isinstance(static_row, dict):
                raise ValueError(f"{provider_id}: structured DATA incomplete during final publication")
            structured_model = build_structured_provider_model(
                provider_id, patch_row, capability_row, static_row
            )
            provider_data = build_provider_data_model(
                provider_id,
                entry,
                known_site=structured_model.get("knownSite"),
                provider_model=structured_model,
            )
            # Recreate the same Base + DATA envelope used by the authoritative
            # materializer before Provider/Core Lego are replayed. Publication
            # must never execute a clean ProviderBase without its CONFIG model.
            migrated = compose_provider_bundle(provider_id, migrated, provider_data)
            # Clean ProviderBase v3 deliberately excludes historical adaptive source
            # patches. Never replay intentionally absent legacy migrators here.
            domain_revision_records = []
        else:
            migrated, domain_revision_records = reapply_adaptive_domain_revision(migrated)
        patched, records = apply_overrides(
            provider_id,
            migrated,
            phase="discovery",
            excluded_patch_scripts=(
                CLEAN_RECONSTRUCTION_EXCLUDED_PATCH_SCRIPTS
                if clean_v2_base
                else None
            ),
        )
        # The publication finalizer knows exactly where deterministic Core begins.
        # Materialize one trusted boundary for every bundle so legacy/obfuscated
        # provider glue never has to be guessed by downstream validators.
        patched = _canonicalize_clean_v2_core_boundary(patched, provider_id)
        if removed_wrappers:
            records = [{
                "type": "migration",
                "name": "cross_provider_wrapper_isolation",
                "count": len(removed_wrappers),
                "phase": "discovery",
                "scope": "provider_isolation",
            }] + list(records)
        if domain_revision_records:
            records = list(records) + domain_revision_records
        if clean_v2_base:
            runtime_revision_records = []
        else:
            patched, runtime_revision_records = reapply_adaptive_runtime_revision(patched, provider_provenance)
        if runtime_revision_records:
            records = list(records) + runtime_revision_records
        if adaptive_language_repairs:
            records = [{
                "type": "migration",
                "name": "adaptive_language_integrity_v1",
                "count": adaptive_language_repairs,
                "phase": "discovery",
                "scope": "language_integrity",
            }] + list(records)

        patched, configured_quarantine_reason = publication_configured_safety_quarantine(
            patched,
            provider_id,
            override_config,
        )
        if configured_quarantine_reason:
            records = list(records) + [{
                "type": "publication_quarantine_replay",
                "phase": "final-pre-security",
                "source": "provider-overrides",
                "scope": "configured-safety",
                "reason": configured_quarantine_reason,
            }]

        released_stale_audit_quarantine = bool(
            not configured_quarantine_reason
            and stale_terminal_audit_quarantine(relative, provider_provenance)
        )
        if released_stale_audit_quarantine and entry.get("enabled") is not True:
            entry["enabled"] = True
            manifest_changed = True

        patched, audit_quarantine_kind = publication_audit_quarantine(
            patched,
            provider_id,
            relative,
            provider_provenance,
        )
        if audit_quarantine_kind:
            records = list(records) + [{
                "type": "publication_quarantine_replay",
                "phase": "final-pre-security",
                "source": "provenance",
                "scope": audit_quarantine_kind,
                "reason": AUDIT_QUARANTINE_BLOCKER,
            }]
        terminal_quarantine = AUDIT_QUARANTINE_MARKER.encode("utf-8") in patched
        audit_terminal_quarantine = audit_quarantine_kind == "terminal"
        # all-published-provider-security-finalization-v1
        # Security is independent from activation/quarantine state. Run this after
        # either branch above so disabled and terminal-quarantined bundles receive
        # the same mandatory global hardening as active providers.
        security_hardened, security_report = harden_bytes(patched)
        if security_hardened != patched:
            records = list(records) + [{
                "type": "provider_security_hardening",
                "phase": "final-post-transform",
                "revision": 1,
                "scope": "all-published-providers",
                "structured_parse_changes": int(security_report.get("structuredParseChanges") or 0),
                "literal_decode_changes": int(security_report.get("literalDecodeChanges") or 0),
                "hostname_changes": int(security_report.get("hostnameChanges") or 0),
                "percent_decode_changes": int(security_report.get("percentDecodeChanges") or 0),
                "html_entity_decode_reorders": int(security_report.get("htmlEntityDecodeReorders") or 0),
                "console_sink_changes": int(security_report.get("consoleSinkChanges") or 0),
                "console_shadow": bool(security_report.get("consoleShadow")),
            }]
        patched = security_hardened
        assert_hardened(patched.decode("utf-8", errors="strict"))
        # No JS optimizer/minifier is allowed while runtime behavior is being
        # stabilized. Validate the exact post-Core bytes and preserve them verbatim.
        try:
            verified_bytes, byte_stability = verify_bytes(patched)
        except Exception as exc:
            raise RuntimeError(
                f"{provider_id}: provider byte stability validation failed: {exc}"
            ) from exc
        if verified_bytes != patched:
            raise AssertionError(f"{provider_id}: raw-byte verifier rewrote provider bytes")
        patched = verified_bytes
        assert_hardened(patched.decode("utf-8", errors="strict"))
        changed = patched != original
        # Validate every final published artifact, not only bundles whose bytes changed.
        # This makes new publication/security policies retroactive across the full catalogue.
        validate_artifact(patched, provider_id)
        if changed:
            applied_count += 1
        digest = hashlib.sha256(patched).hexdigest()
        new_relative = f"providers/{published_name(provider_id, path, digest, audit_quarantined=bool(audit_quarantine_kind))}"
        updates[provider_id] = (relative, new_relative)
        outputs[new_relative] = patched
        old_paths.add(relative)
        entry["filename"] = new_relative
        if relative != new_relative or types_changed or manifest_changed:
            entry["version"] = bump_provider_version(
                str(entry.get("version") or "1.0.0"),
                version_floors.get(provider_id),
            )
        provenance_updates[provider_id] = {
            "old": relative,
            "new": new_relative,
            "sha256": digest,
            "base_filename": provider_base_path.relative_to(ROOT).as_posix(),
            "base_sha256": provider_base_sha,
            "final_fixed_point": {
                "schema_version": 1,
                "verified": bool(byte_stability.get("fixedPointVerified", True)),
                "tool": "raw-bytes",
                "tool_version": str(byte_stability.get("toolVersion") or BYTE_STABILITY_VERSION),
                "mangle": False,
                "sha256": digest,
            },
            "records": records,
            "terminal_quarantine": terminal_quarantine,
            "audit_terminal_quarantine": audit_terminal_quarantine,
            "released_stale_audit_quarantine": released_stale_audit_quarantine,
        }

    secondary_payloads: list[tuple[Path, dict[str, Any]]] = []
    for path in secondary_paths:
        payload = load_manifest(path)
        if payload is None:
            continue
        for entry in payload["scrapers"]:
            if not isinstance(entry, dict):
                continue
            provider_id = str(entry.get("id") or "").strip().casefold()
            if provider_id not in updates:
                continue
            _old, new = updates[provider_id]
            entry["filename"] = "../" + new
            primary_entry = next((row for row in primary["scrapers"] if isinstance(row, dict) and str(row.get("id") or "").strip().casefold() == provider_id), None)
            if isinstance(primary_entry, dict) and primary_entry.get("version"):
                entry["version"] = primary_entry["version"]
                if isinstance(primary_entry.get("supportedTypes"), list):
                    entry["supportedTypes"] = list(primary_entry["supportedTypes"])
                if isinstance(primary_entry.get("canonicalSupportedTypes"), list):
                    entry["canonicalSupportedTypes"] = list(primary_entry["canonicalSupportedTypes"])
                else:
                    entry.pop("canonicalSupportedTypes", None)
                for key, value in configured_manifest_overrides(override_config, provider_id).items():
                    entry[key] = value
        secondary_payloads.append((path, payload))

    if provenance is not None:
        for provider_id, update in provenance_updates.items():
            row = provenance_rows.get(provider_id)
            if not isinstance(row, dict):
                continue
            row["published_filename"] = update["new"]
            row["sha256"] = update["sha256"]

            runtime_base_filename = str(update.get("base_filename") or "").strip()
            runtime_base_sha = str(update.get("base_sha256") or "").strip().casefold()
            canonical_base_filename = str(row.get("base_filename") or "").strip()
            legacy_base_filename = str(
                row.get("legacy_base_filename_before_clean_candidate") or ""
            ).strip()
            if runtime_base_filename == canonical_base_filename:
                expected_runtime_base_sha = str(row.get("base_sha256") or "").strip().casefold()
                runtime_base_source = "canonical-providerbase"
            elif runtime_base_filename and runtime_base_filename == legacy_base_filename:
                expected_runtime_base_sha = str(
                    row.get("legacy_base_sha256_before_clean_candidate") or ""
                ).strip().casefold()
                runtime_base_source = "preserved-lkg-pending-clean-candidate"
            else:
                raise ValueError(
                    f"{provider_id}: runtime ProviderBase is not recorded in provenance "
                    f"path={runtime_base_filename or 'missing'}"
                )
            if not expected_runtime_base_sha or expected_runtime_base_sha != runtime_base_sha:
                raise ValueError(
                    f"{provider_id}: runtime ProviderBase changed outside provider pipeline "
                    f"source={runtime_base_source}"
                )
            row["published_runtime_base_filename"] = runtime_base_filename
            row["published_runtime_base_sha256"] = runtime_base_sha
            row["published_runtime_base_source"] = runtime_base_source
            if update.get("terminal_quarantine") or "patched_sha256" in row or update["records"]:
                row["patched_sha256"] = update["sha256"]
            if update["records"]:
                row["local_patches"] = merge_patch_records(row.get("local_patches"), update["records"])
            row["final_fixed_point"] = dict(update["final_fixed_point"])
            row["build_contract_schema"] = PUBLICATION_CONTRACT_SCHEMA
            manifest_overrides = configured_manifest_overrides(override_config, provider_id)
            if update.get("released_stale_audit_quarantine"):
                row["activation_eligible"] = True
                row["strict_activation_eligible"] = True
                row["strict_grace_eligible"] = False
                row["historical_quality_grace_eligible"] = False
                row["runtime_evidence_eligible"] = False
                row["activation_mode"] = "strict_current"
                row["activation_blockers"] = [
                    str(value)
                    for value in (row.get("activation_blockers") or [])
                    if str(value) not in {AUDIT_QUARANTINE_BLOCKER, "configured_safety_quarantine"}
                ]
                row.pop("catalogue_audit_quarantine_scopes", None)
                row["local_patches"] = [
                    record
                    for record in (row.get("local_patches") or [])
                    if not (
                        isinstance(record, dict)
                        and record.get("type") == "publication_quarantine_replay"
                        and record.get("source") == "provenance"
                        and record.get("reason") == AUDIT_QUARANTINE_BLOCKER
                    )
                ]
            elif update.get("audit_terminal_quarantine"):
                row["activation_eligible"] = False
                row["strict_activation_eligible"] = False
                row["strict_grace_eligible"] = False
                row["historical_quality_grace_eligible"] = False
                row["runtime_evidence_eligible"] = False
                row["activation_mode"] = AUDIT_QUARANTINE_MODE
                blockers = [
                    str(value) for value in (row.get("activation_blockers") or [])
                    if str(value) and str(value) not in {AUDIT_QUARANTINE_BLOCKER, "configured_safety_quarantine"}
                ]
                row["activation_blockers"] = blockers + [AUDIT_QUARANTINE_BLOCKER]
            elif manifest_overrides.get("enabled") is False:
                row["activation_eligible"] = False
                row["strict_activation_eligible"] = False
                row["strict_grace_eligible"] = False
                row["historical_quality_grace_eligible"] = False
                row["runtime_evidence_eligible"] = False
                row["activation_mode"] = "configured_safety_quarantine"
                blockers = [
                    str(value) for value in (row.get("activation_blockers") or [])
                    if str(value) and str(value) not in {"configured_safety_quarantine", AUDIT_QUARANTINE_BLOCKER}
                ]
                row["activation_blockers"] = blockers + ["configured_safety_quarantine"]

            # Fingerprint the final durable build inputs only after every
            # provenance mutation for this publication row. Computing this
            # earlier makes the immediate --check compare against a newer
            # activation/preservation state and report a false
            # provider-input-changed miss.
            policy_sha = provider_policy_sha(override_config, provider_id)
            row["provider_policy_sha256"] = policy_sha
            row["build_input_sha256"] = provider_build_input_sha(
                provider_id,
                str(update["base_sha256"]),
                publication_contract,
                policy_sha,
                row,
            )

    if provenance is not None:
        provenance["provider_publication_contract"] = {
            "schema_version": PUBLICATION_CONTRACT_SCHEMA,
            "sha256": publication_contract,
            "provider_count": len(provenance_updates),
            "mode": "provider_base_plus_deterministic_core",
        }

    stale = False
    for new_relative, data in outputs.items():
        destination = ROOT / new_relative
        if not destination.exists() or destination.read_bytes() != data:
            stale = True
    for entry in primary["scrapers"]:
        if isinstance(entry, dict):
            provider_id = str(entry.get("id") or "").strip().casefold()
            if provider_id in updates and entry.get("filename") != updates[provider_id][1]:
                stale = True

    if args.check:
        if json.loads(primary_path.read_text(encoding="utf-8")) != primary:
            stale = True
        for path, payload in secondary_payloads:
            if json.loads(path.read_text(encoding="utf-8")) != payload:
                stale = True
        if provenance is not None and json.loads(PROVENANCE.read_text(encoding="utf-8")) != provenance:
            stale = True
        if stale or removed_hooks or removed_origins or removed_wrappers_total:
            print("published provider overrides or manifest/provenance references are stale")
            return 1
        print("published provider overrides are current")
        return 0

    for new_relative, data in outputs.items():
        destination = ROOT / new_relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        if not destination.exists() or destination.read_bytes() != data:
            destination.write_bytes(data)
    write_manifest(primary_path, primary)
    for path, payload in secondary_payloads:
        write_manifest(path, payload)
    if provenance is not None:
        write_json(PROVENANCE, provenance)

    referenced = {new for _old, new in updates.values()}
    deferred = sum(
        1
        for old_relative in old_paths
        if old_relative not in referenced and (ROOT / old_relative).is_file()
    )

    changed_refs = sum(1 for old, new in updates.values() if old != new)
    provenance_refs = sum(
        1 for update in provenance_updates.values() if update["old"] != update["new"]
    ) if provenance is not None else 0
    changed_provider_rows = sorted(
        (provider_id, old, new)
        for provider_id, (old, new) in updates.items()
        if old != new
    )
    if changed_provider_rows and len(changed_provider_rows) <= 20:
        from apply_provider_overrides import _provider_export_floor, _strip_generated_core_tail

        def _fixed_point_diff(left: str, right: str) -> tuple[int, int]:
            prefix = 0
            limit = min(len(left), len(right))
            while prefix < limit and left[prefix] == right[prefix]:
                prefix += 1
            suffix = 0
            remaining = limit - prefix
            while suffix < remaining and left[len(left) - 1 - suffix] == right[len(right) - 1 - suffix]:
                suffix += 1
            return prefix, suffix

        for provider_id, old_relative, new_relative in changed_provider_rows:
            old_path = ROOT / old_relative
            new_path = ROOT / new_relative
            if not old_path.is_file() or not new_path.is_file():
                continue
            before_text = old_path.read_text(encoding="utf-8", errors="replace")
            after_text = new_path.read_text(encoding="utf-8", errors="replace")
            before_base, before_stripped = _strip_generated_core_tail(before_text)
            after_base, after_stripped = _strip_generated_core_tail(after_text)
            prefix, suffix = _fixed_point_diff(before_text, after_text)
            base_prefix, base_suffix = _fixed_point_diff(before_base, after_base)
            markers = (
                "NUVIO_GLOBAL_CORE_START_BOUNDARY_V1",
                "NUVIO_GLOBAL_CATALOGUE_ALIAS_RECOVERY_V2",
                "NUVIO_GLOBAL_MEDIA_ENRICHMENT_V1",
                "NUVIO_GLOBAL_RUNTIME_MEDIA_SAFETY_V1",
                "NUVIO_HLS_RUNTIME_INTEGRITY_V1",
                "NUVIO_GLOBAL_STREAM_FACTS_V1",
                "NUVIO_GLOBAL_STREAM_IDENTITY_V1",
                "NUVIO_GLOBAL_STREAM_PRESENTATION_V1",
                "NUVIO_GLOBAL_STREAM_SCORE_V1",
                "NUVIO_GLOBAL_PROVIDER_BRANDING_V1",
                "NUVIO_GLOBAL_PROVIDER_SECURITY_HOOK_V1",
            )
            marker_state = ";".join(
                f"{marker.replace('NUVIO_', '')}:{before_text.find(marker)}>{after_text.find(marker)}"
                for marker in markers
            )
            print(
                "FIELD_PROVIDER_FIXED_POINT_ROOT "
                f"provider={provider_id} "
                f"len={len(before_text)}>{len(after_text)} first_diff={prefix} common_suffix={suffix} "
                f"floor={_provider_export_floor(before_text)}>{_provider_export_floor(after_text)} "
                f"stripped={str(before_stripped).lower()}>{str(after_stripped).lower()} "
                f"base_len={len(before_base)}>{len(after_base)} "
                f"base_sha={hashlib.sha256(before_base.encode('utf-8')).hexdigest()[:16]}>"
                f"{hashlib.sha256(after_base.encode('utf-8')).hexdigest()[:16]} "
                f"base_equal={str(before_base == after_base).lower()} "
                f"base_first_diff={base_prefix} base_common_suffix={base_suffix} markers={marker_state}"
            )
            if before_base != after_base:
                left = before_base[max(0, base_prefix - 100): base_prefix + 220]
                right = after_base[max(0, base_prefix - 100): base_prefix + 220]
                print(
                    "FIELD_PROVIDER_FIXED_POINT_BASE_DIFF "
                    f"provider={provider_id} before={json.dumps(left, ensure_ascii=True)} "
                    f"after={json.dumps(right, ensure_ascii=True)}"
                )

    if changed_provider_rows:
        print(
            "FIELD_PROVIDER_REF_CHANGES "
            f"count={len(changed_provider_rows)} ids={','.join(row[0] for row in changed_provider_rows)}"
        )
        print(
            "FIELD_PROVIDER_REF_TRANSITIONS values="
            + ",".join(
                f"{provider_id}:{Path(old).stem.rsplit('--', 1)[-1][:16]}>"
                f"{Path(new).stem.rsplit('--', 1)[-1][:16]}"
                for provider_id, old, new in changed_provider_rows
            )
        )
    print(
        f"published overrides reapplied: patched={applied_count}, "
        f"manifest_refs={changed_refs}, provenance_refs={provenance_refs}, "
        f"superseded_deferred_to_prune={deferred}, isolated_hooks={len(removed_hooks)}, "
        f"isolated_wrappers={removed_wrappers_total}, isolated_origins={removed_origins}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
