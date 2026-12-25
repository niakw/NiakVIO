#!/usr/bin/env python3
"""Current NiakVIO provider scope.

Provider cardinality is data, never policy.

* ``providers/`` contains executable/active Provider v3 artifacts only.
* ``provider-disabled/`` contains disabled artifacts still visible in manifest.json.
* ``provider-old/`` is terminal archive and is not part of the current catalogue.

The physical current folder is activation authority. ``manifest.json`` must agree
with that authority; it never invents the active count. Historical duplicate files
outside the manifest-referenced current paths do not inflate cardinality.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ACTIVE_DIR = (ROOT / "providers").resolve()
assert ACTIVE_DIR.name == "providers"
DISABLED_DIR = (ROOT / "provider-disabled").resolve()
OLD_DIR = (ROOT / "provider-old").resolve()
MANIFEST = ROOT / "manifest.json"
VF_MANIFEST = ROOT / "vf" / "manifest.json"
PROVENANCE = ROOT / "PROVENANCE.json"


def cid(value: Any) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def _manifest_rows() -> list[dict[str, Any]]:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    rows = [row for row in data.get("scrapers") or [] if isinstance(row, dict)]
    ids = [cid(row.get("id")) for row in rows]
    if any(not value for value in ids):
        raise RuntimeError("current manifest contains provider row without id")
    if len(ids) != len(set(ids)):
        raise RuntimeError("current manifest contains duplicate provider ids")
    return rows


def _resolved_asset(row: dict[str, Any]) -> Path:
    filename = str(row.get("filename") or "").strip()
    if not filename:
        raise RuntimeError(f"{cid(row.get('id'))}: missing current provider filename")
    path = (ROOT / filename).resolve()
    if not path.is_file():
        raise RuntimeError(f"{cid(row.get('id'))}: current provider asset missing: {filename}")
    return path


def _state_for_path(path: Path) -> str:
    if ACTIVE_DIR in path.parents:
        return "active"
    if DISABLED_DIR in path.parents:
        return "disabled"
    if OLD_DIR in path.parents:
        return "old"
    return "invalid"


def _classified_rows() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    active: list[dict[str, Any]] = []
    disabled: list[dict[str, Any]] = []
    for row in _manifest_rows():
        provider = cid(row.get("id"))
        path = _resolved_asset(row)
        state = _state_for_path(path)
        enabled = row.get("enabled") is not False
        if state == "active":
            if not enabled:
                raise RuntimeError(f"{provider}: providers/ artifact cannot be enabled=false")
            active.append(row)
            continue
        if state == "disabled":
            if enabled:
                raise RuntimeError(f"{provider}: provider-disabled/ artifact must be enabled=false")
            disabled.append(row)
            continue
        if state == "old":
            raise RuntimeError(f"{provider}: provider-old/ artifact must not remain in current manifest")
        raise RuntimeError(f"{provider}: current provider artifact is outside managed folders: {path.relative_to(ROOT)}")
    return active, disabled


def active_provider_rows() -> list[dict[str, Any]]:
    active, _ = _classified_rows()
    return active


def disabled_provider_rows() -> list[dict[str, Any]]:
    _, disabled = _classified_rows()
    return disabled


def visible_provider_rows() -> list[dict[str, Any]]:
    active, disabled = _classified_rows()
    return active + disabled


def active_provider_ids() -> set[str]:
    return {cid(row.get("id")) for row in active_provider_rows()}


def disabled_provider_ids() -> set[str]:
    return {cid(row.get("id")) for row in disabled_provider_rows()}


def visible_provider_ids() -> set[str]:
    ids = active_provider_ids() | disabled_provider_ids()
    if len(ids) != len(visible_provider_rows()):
        raise RuntimeError("visible provider identity collision")
    return ids


PENDING_ONBOARDING_MODES = frozenset(
    {"bulk_onboarding_pending", "onboarding_pending_learning"}
)


def pending_provider_ids() -> set[str]:
    """Pending onboarding candidates are catalogue-visible but not runtime authority.

    Single-provider and bulk onboarding artifacts deliberately live under
    provider-disabled/ until a separate proof-driven activation transaction moves
    their exact bytes into providers/. They therefore must not enlarge
    execution/static/materialization authority or enter disabled-retention simply
    because they are visible in a projection.
    """
    if not PROVENANCE.is_file():
        return set()
    raw = json.loads(PROVENANCE.read_text(encoding="utf-8"))
    providers = raw.get("providers") if isinstance(raw, dict) else {}
    if not isinstance(providers, dict):
        raise RuntimeError("PROVENANCE providers map is invalid")
    return {
        cid(provider)
        for provider, row in providers.items()
        if cid(provider)
        and isinstance(row, dict)
        and str(row.get("activation_mode") or "").strip() in PENDING_ONBOARDING_MODES
        and row.get("activation_eligible") is not True
    }


def runtime_visible_provider_ids() -> set[str]:
    """Global visible identities that are legitimate current runtime/ledger scope."""
    return visible_provider_ids() - pending_provider_ids()


def runtime_visible_provider_count() -> int:
    return len(runtime_visible_provider_ids())


def active_provider_count() -> int:
    return len(active_provider_ids())


def disabled_provider_count() -> int:
    return len(disabled_provider_ids())


def visible_provider_count() -> int:
    return len(visible_provider_ids())


def assert_directory_contract() -> None:
    """Prove folder/manifest identity without using a magic provider count."""
    active, disabled = _classified_rows()
    active_paths = {_resolved_asset(row) for row in active}
    disabled_paths = {_resolved_asset(row) for row in disabled}
    if active_paths & disabled_paths:
        raise RuntimeError("active/disabled provider asset collision")
    active_ids = {cid(row.get("id")) for row in active}
    disabled_ids = {cid(row.get("id")) for row in disabled}
    if active_ids & disabled_ids:
        raise RuntimeError("active/disabled provider identity collision")


def audit_projection_scope(root: Path = ROOT) -> dict[str, int]:
    """Read-only filesystem integrity/accounting for the union of both manifests.

    This is deliberately independent of the legacy Global execution scope.
    A shared ID is counted once only if both projections agree on the asset
    and enabled state. The audit never adds, enables, or executes providers.
    """
    root = root.resolve()
    def read_projection(relative: str, prefix: str) -> dict[str, tuple[str, bool]]:
        raw = json.loads((root / relative).read_text(encoding="utf-8"))
        rows = raw.get("scrapers")
        if not isinstance(rows, list):
            raise RuntimeError(f"{relative}: missing scraper list")
        found: dict[str, tuple[str, bool]] = {}
        for row in rows:
            if not isinstance(row, dict):
                raise RuntimeError(f"{relative}: invalid row")
            provider = cid(row.get("id"))
            if not provider or provider in found:
                raise RuntimeError(f"{relative}: empty or duplicate provider id: {provider}")
            filename = row.get("filename")
            enabled = row.get("enabled")
            if not isinstance(filename, str) or not isinstance(enabled, bool):
                raise RuntimeError(f"{relative}: invalid asset or enabled state: {provider}")
            if prefix and not filename.startswith(prefix):
                raise RuntimeError(f"{relative}: incorrect projection path: {provider}")
            asset = filename[len(prefix):]
            parts = asset.split("/")
            folder = "providers" if enabled else "provider-disabled"
            if (len(parts) != 2 or parts[0] != folder or
                    not parts[1].endswith(".js") or "\\" in asset or
                    "/" in parts[1] or parts[1] in {".", ".."}):
                raise RuntimeError(f"{relative}: invalid managed asset path: {provider}")
            managed = root / folder
            path = root / asset
            if (managed.is_symlink() or path.is_symlink() or
                    path.resolve().parent != managed or not path.is_file()):
                raise RuntimeError(f"{relative}: missing or escaped managed asset: {provider}")
            found[provider] = (asset, enabled)
        return found

    general = read_projection("manifest.json", "")
    france = read_projection("vf/manifest.json", "../")
    shared = general.keys() & france.keys()
    for provider in shared:
        if general[provider] != france[provider]:
            raise RuntimeError(f"projection asset or enabled state mismatch: {provider}")
    union = {**general, **france}
    if len({asset for asset, _ in union.values()}) != len(union):
        raise RuntimeError("distinct provider IDs share a managed asset")
    return {
        "global_visible": len(general),
        "global_active": sum(enabled for _, enabled in general.values()),
        "france_visible": len(france),
        "france_active": sum(enabled for _, enabled in france.values()),
        "shared": len(shared),
        "global_only": len(general.keys() - france.keys()),
        "france_only": len(france.keys() - general.keys()),
        "union_visible": len(union),
        "union_active": sum(enabled for _, enabled in union.values()),
    }

def projection_visible_provider_rows(root: Path = ROOT) -> list[dict[str, Any]]:
    """Canonical rows for the Global+France visible union.

    Shared identities use the Global row. France-only rows use the VF projection
    with its "../" transport path normalized back to repository-relative form.
    This is a read-only execution view; it never copies France-only identities
    into manifest.json.
    """
    root = root.resolve()
    audit_projection_scope(root)
    by_id: dict[str, dict[str, Any]] = {}
    for relative, prefix in (("manifest.json", ""), ("vf/manifest.json", "../")):
        payload = json.loads((root / relative).read_text(encoding="utf-8"))
        rows = payload.get("scrapers")
        if not isinstance(rows, list):
            raise RuntimeError(f"{relative}: missing scraper list")
        for row in rows:
            if not isinstance(row, dict):
                raise RuntimeError(f"{relative}: invalid provider row")
            provider = cid(row.get("id"))
            if not provider:
                raise RuntimeError(f"{relative}: empty provider id")
            if provider in by_id:
                continue
            normalized = dict(row)
            filename = str(normalized.get("filename") or "")
            if prefix:
                if not filename.startswith(prefix):
                    raise RuntimeError(f"{relative}: incorrect projection path: {provider}")
                normalized["filename"] = filename[len(prefix):]
            by_id[provider] = normalized
    return [by_id[provider] for provider in sorted(by_id)]


def projection_active_provider_rows(root: Path = ROOT) -> list[dict[str, Any]]:
    """Canonical active rows across Global+France."""
    rows = [
        row for row in projection_visible_provider_rows(root)
        if row.get("enabled") is not False
    ]
    if not rows:
        raise RuntimeError("Global+France active projection union is empty")
    return rows


def projection_disabled_provider_rows(root: Path = ROOT) -> list[dict[str, Any]]:
    """Disabled rows across Global+France, including lifecycle-retained catalogue rows."""
    return [
        row for row in projection_visible_provider_rows(root)
        if row.get("enabled") is False
    ]


def projection_runtime_visible_provider_rows(root: Path = ROOT) -> list[dict[str, Any]]:
    """Canonical runtime-visible rows across Global+France, excluding pending."""
    if root.resolve() != ROOT.resolve():
        raise RuntimeError("projection runtime scope currently requires repository root authority")
    pending = pending_provider_ids()
    return [
        row for row in projection_visible_provider_rows(root)
        if cid(row.get("id")) not in pending
    ]


def projection_visible_provider_ids(root: Path = ROOT) -> set[str]:
    """Union of Global and France projection identities after integrity validation."""
    return {cid(row.get("id")) for row in projection_visible_provider_rows(root)}


def projection_active_provider_ids(root: Path = ROOT) -> set[str]:
    """Active identity union across the Global and France projections."""
    return {cid(row.get("id")) for row in projection_active_provider_rows(root)}


def projection_runtime_visible_provider_ids(root: Path = ROOT) -> set[str]:
    """Current Global+France identities excluding onboarding-pending rows."""
    return {cid(row.get("id")) for row in projection_runtime_visible_provider_rows(root)}


def projection_runtime_visible_provider_count(root: Path = ROOT) -> int:
    """Count canonical Global+France static/runtime-visible identities."""
    return len(projection_runtime_visible_provider_ids(root))


def projection_active_provider_count(root: Path = ROOT) -> int:
    """Count exact executable active identities across Global+France projections."""
    return len(projection_active_provider_ids(root))


def projection_disabled_provider_count(root: Path = ROOT) -> int:
    """Count disabled visible identities across Global+France projections."""
    return len(projection_disabled_provider_rows(root))

