#!/usr/bin/env python3
"""Manage NiakVIO active -> disabled -> archived provider lifecycle.

State contract:

* providers/          : executable providers only
* provider-disabled/  : disabled providers still visible in manifest.json
* provider-old/       : terminal archive, absent from current manifests

A disabled provider is normally retained for 7 days before archival.
A historical automatic architecture-nonfunctional/regression verdict without
independently verified negative evidence is held in reversible disabled retention
instead: absence of an exact-byte FULL proof is not a safe archival authority.
Re-enabling a retained provider restores its bytes and clears lifecycle state.
"""
from __future__ import annotations

import argparse
import json
import sys
import re
import shutil
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from generate_language_manifests import france_only_catalog_rows
from current_provider_scope import pending_provider_ids
from provider_materialization_generation import materialization_generation
import provider_base_store as base_store

ROOT = Path(__file__).resolve().parents[1]
ACTIVE_DIR = ROOT / "providers"
DISABLED_DIR = ROOT / "provider-disabled"
ACTIVE_BASE_DIR = ROOT / "provider-bases"
DISABLED_BASE_DIR = DISABLED_DIR / "provider-bases"
ARCHIVE_DIR = ROOT / "provider-old"
ARCHIVE_PROVIDER_DIR = ARCHIVE_DIR / "providers"
ARCHIVE_BASE_DIR = ARCHIVE_DIR / "provider-bases"
STATE_PATH = ROOT / "automation/provider-disabled-lifecycle.json"
STATIC_KNOWLEDGE_PATH = ROOT / "automation/provider-v3-static-knowledge.json"
MATERIALIZATION_PATH = ROOT / "provider-v3-materialization.json"
PROVENANCE_PATH = ROOT / "PROVENANCE.json"
RETENTION_DAYS = 7

# Historical auto-off decisions could have been inferred solely from missing
# positive exact-byte freshness after Core rotation. They remain non-executable
# while separately verified, but may not be irrevocably archived by a timer.
PROOF_GAP_AUTO_OFF_REASONS = frozenset({
    "auto_off_current_architecture_nonfunctional",
    "auto_off_current_architecture_regression",
})

# A provider that needs an account, login or operator secrets is not usable.
# An operator-requested retirement of a nonfunctional provider is also terminal.
# Both are disabled and archived immediately; retention is only for providers
# that were usable without credentials.
IMMEDIATE_ARCHIVE_REASONS = frozenset({
    "disabled_requires_operator_credentials",
    "disabled_requires_login",
    "disabled_retained_nonfunctional_user_request",
})


def hold_archival_for_unverified_auto_off(reason: str) -> bool:
    return str(reason or "").strip() in PROOF_GAP_AUTO_OFF_REASONS


def immediate_archive_for_unusable_credentials(reason: str) -> bool:
    return str(reason or "").strip() in IMMEDIATE_ARCHIVE_REASONS

ROOT_MANIFEST = ROOT / "manifest.json"
PROJECTION_MANIFESTS = (
    ROOT / "vf/manifest.json",
    ROOT / "no-anime/manifest.json",
    ROOT / "vf-no-anime/manifest.json",
)


def cid(value: Any) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def load_json(path: Path, default: Any | None = None) -> Any:
    if not path.exists():
        if default is not None:
            return default
        raise FileNotFoundError(path)
    return json.loads(path.read_text(encoding="utf-8"))


def dump_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def parse_day(value: str) -> date:
    return date.fromisoformat(value[:10])


def today_utc() -> date:
    return datetime.now(timezone.utc).date()


def relative_filename(manifest_path: Path, target: Path) -> str:
    return target.relative_to(manifest_path.parent).as_posix() if target.is_relative_to(manifest_path.parent) else Path(
        __import__("os").path.relpath(target, manifest_path.parent)
    ).as_posix()


def move_file(source: Path, target: Path, *, apply: bool) -> None:
    if source.resolve() == target.resolve():
        return
    if target.exists():
        if source.exists() and source.read_bytes() != target.read_bytes():
            raise RuntimeError(f"lifecycle collision with different bytes: {source} -> {target}")
        if source.exists() and apply:
            source.unlink()
        return
    if not source.exists():
        return
    if apply:
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(source), str(target))


def provider_artifacts(directory: Path, pid: str) -> list[Path]:
    if not directory.exists():
        return []
    # Provider ids can prefix another valid id (e.g. voiranime vs
    # voiranime-homes). Match only the two content-addressed Provider v3
    # filename shapes; a textual prefix is not ownership.
    pattern = re.compile(
        rf"^{re.escape(pid)}(?:-[0-9a-f]{{16}}|--[A-Za-z0-9._-]+--[0-9a-f]{{16}})\.js$",
        re.IGNORECASE,
    )
    return sorted(path for path in directory.glob("*.js") if pattern.fullmatch(path.name))


def provider_bases(directory: Path, pid: str) -> list[Path]:
    if not directory.exists():
        return []
    return sorted(directory.glob(f"{pid}--base--*.js"))


def relocate_family(pid: str, source_dir: Path, target_dir: Path, *, apply: bool) -> list[str]:
    moved: list[str] = []
    for source in provider_artifacts(source_dir, pid):
        target = target_dir / source.name
        move_file(source, target, apply=apply)
        moved.append(target.relative_to(ROOT).as_posix())
    return moved


def relocate_bases(pid: str, source_dir: Path, target_dir: Path, *, apply: bool) -> list[str]:
    moved: list[str] = []
    for source in provider_bases(source_dir, pid):
        target = target_dir / source.name
        move_file(source, target, apply=apply)
        moved.append(target.relative_to(ROOT).as_posix())
    return moved


def rows_by_id(doc: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {
        cid(row.get("id")): row
        for row in doc.get("scrapers") or []
        if isinstance(row, dict) and cid(row.get("id"))
    }


def lifecycle_catalog_rows(
    root_rows: dict[str, dict[str, Any]],
    *,
    root: Path = ROOT,
) -> dict[str, dict[str, Any]]:
    """Return current lifecycle authority without leaking France-only into Global."""
    merged = dict(root_rows)
    for row in france_only_catalog_rows(root=root):
        pid = cid(row.get("id"))
        if not pid:
            raise RuntimeError("France-only lifecycle row has no canonical id")
        if pid in merged:
            raise RuntimeError(f"{pid}: France-only lifecycle identity collides with Global")
        merged[pid] = row
    return merged


def current_asset(row: dict[str, Any]) -> Path:
    filename = str(row.get("filename") or "").strip()
    if not filename:
        raise RuntimeError(f"{cid(row.get('id'))}: provider filename missing")
    return (ROOT / filename).resolve()


def state_doc() -> dict[str, Any]:
    doc = load_json(
        STATE_PATH,
        {
            "schemaVersion": 1,
            "authority": "provider-disabled-lifecycle-v1",
            "retentionDays": RETENTION_DAYS,
            "disabled": {},
            "archived": {},
        },
    )
    if not isinstance(doc, dict):
        raise RuntimeError("invalid provider disabled lifecycle state")
    doc["schemaVersion"] = 1
    doc["authority"] = "provider-disabled-lifecycle-v1"
    doc["retentionDays"] = RETENTION_DAYS
    doc.setdefault("disabled", {})
    doc.setdefault("archived", {})
    return doc


def update_projection(path: Path, root_rows: dict[str, dict[str, Any]], archived: set[str]) -> None:
    if not path.exists():
        return
    doc = load_json(path)
    rows = [row for row in doc.get("scrapers") or [] if isinstance(row, dict)]
    out: list[dict[str, Any]] = []
    for row in rows:
        pid = cid(row.get("id"))
        if pid in archived:
            continue
        canonical = root_rows.get(pid)
        if canonical is not None:
            # A derived row is a projection, not an independent metadata authority.
            # Copy the whole row so versions, disable reasons and cleared fields
            # cannot drift from the published source.
            row = dict(canonical)
            row["filename"] = relative_filename(path, current_asset(canonical))
        out.append(row)
    doc["scrapers"] = out
    dump_json(path, doc)


def update_provider_catalog(root_rows: dict[str, dict[str, Any]], archived: set[str]) -> None:
    path = ROOT / "provider_catalog.json"
    if not path.exists():
        return
    doc = load_json(path)
    providers = []
    for entry in doc.get("providers") or []:
        if not isinstance(entry, dict):
            continue
        scraper = entry.get("scraper") if isinstance(entry.get("scraper"), dict) else {}
        pid = cid(entry.get("canonicalId") or scraper.get("id"))
        if pid in archived:
            continue
        canonical = root_rows.get(pid)
        if canonical is not None:
            # Match engine_v2's canonicalizePublishedScraper: the catalog keeps
            # semantic types, not transport aliases, and exact published DATA.
            scraper = dict(canonical)
            scraper["disabledPlatforms"] = []
            semantic = scraper.pop("canonicalSupportedTypes", None)
            if isinstance(semantic, list) and semantic:
                scraper["supportedTypes"] = list(semantic)
            entry["scraper"] = scraper
            entry.pop("lifecycle", None)  # canonical row + lifecycle ledger own this state
        providers.append(entry)
    doc["providers"] = providers

    # Keep projection order in the same current-catalogue authority boundary.
    # Archived provider-old identities may remain in lifecycle history, but must
    # not remain executable/projected Brain coverage targets.
    # PROVIDER_LIFECYCLE_CATALOG_ORDER_V1
    manifest_order = doc.get("manifestOrder")
    if isinstance(manifest_order, dict):
        provider_ids = [
            cid(entry.get("canonicalId") or ((entry.get("scraper") or {}).get("id") if isinstance(entry.get("scraper"), dict) else ""))
            for entry in providers
        ]
        provider_ids = [value for value in provider_ids if value]
        by_projection: dict[str, set[str]] = {"general": set(), "vf": set()}
        for entry in providers:
            if not isinstance(entry, dict):
                continue
            pid = cid(entry.get("canonicalId") or ((entry.get("scraper") or {}).get("id") if isinstance(entry.get("scraper"), dict) else ""))
            projections = entry.get("projections") if isinstance(entry.get("projections"), dict) else {}
            if not pid:
                continue
            for projection in by_projection:
                if projections.get(projection) is True:
                    by_projection[projection].add(pid)
        for projection, allowed in by_projection.items():
            prior = [
                cid(value)
                for value in manifest_order.get(projection) or []
                if cid(value) in allowed
            ]
            seen = set(prior)
            prior.extend(pid for pid in provider_ids if pid in allowed and pid not in seen)
            manifest_order[projection] = prior
        doc["manifestOrder"] = manifest_order

    policy = doc.get("policy")
    if isinstance(policy, dict):
        if "committedProviderNameCount" in policy:
            policy["committedProviderNameCount"] = len(providers)
        if "committedProviderLogoCount" in policy:
            logo_doc = load_json(ROOT / "assets/providers/index.json", {})
            logo_rows = logo_doc.get("providers") if isinstance(logo_doc.get("providers"), dict) else {}
            visible_ids = {
                cid(entry.get("canonicalId") or ((entry.get("scraper") or {}).get("id") if isinstance(entry.get("scraper"), dict) else ""))
                for entry in providers
                if isinstance(entry, dict)
            }
            policy["committedProviderLogoCount"] = sum(
                1
                for key, row in logo_rows.items()
                if cid(key) in visible_ids
                and isinstance(row, dict)
                and isinstance(row.get("urls"), dict)
                and isinstance(row["urls"].get("96x96"), str)
                and row["urls"]["96x96"]
            )
    dump_json(path, doc)


def reconcile_static_knowledge(visible_ids: set[str], *, apply: bool) -> dict[str, Any]:
    """Keep durable current-provider DATA aligned with the visible catalogue.

    provider-old/ is terminal archive and must not remain executable/current
    reconstruction authority. Historical archive bytes remain under provider-old;
    this function only removes archived identities from the current structured
    knowledge map and updates its explicit provider cardinality fields.
    """
    # PROVIDER_LIFECYCLE_STATIC_KNOWLEDGE_V1
    doc = load_json(STATIC_KNOWLEDGE_PATH)
    providers = doc.get("providers")
    if not isinstance(providers, dict):
        raise RuntimeError("provider-v3 static knowledge must contain providers map")

    keyed = {cid(key): key for key in providers if cid(key)}
    missing = sorted(visible_ids - set(keyed))
    if missing:
        raise RuntimeError(
            "current visible providers missing from static knowledge: " + ",".join(missing)
        )

    kept = {
        original: value
        for original, value in providers.items()
        if cid(original) in visible_ids
    }
    kept_ids = {cid(key) for key in kept}
    if kept_ids != visible_ids:
        raise RuntimeError(
            "static knowledge/current catalogue identity mismatch after lifecycle reconcile"
        )

    removed = sorted(set(keyed) - visible_ids)
    doc["providers"] = kept
    count = len(kept)
    doc["providerCount"] = count
    for section in ("contractRecognition", "routeReconstruction", "routeRecovery"):
        row = doc.get(section)
        if isinstance(row, dict) and "providerCount" in row:
            row["providerCount"] = count

    if apply:
        dump_json(STATIC_KNOWLEDGE_PATH, doc)
    return {
        "providerCount": count,
        "removed": removed,
    }


def reconcile_materialization_report(
    active_ids: set[str],
    *,
    static_provider_count: int,
    apply: bool,
) -> dict[str, Any]:
    """Project executable byte authority onto the current active catalogue only.

    Static knowledge intentionally spans retained disabled providers so Brain can
    learn/recover them, but provider-v3-materialization.json is executable
    authority and must never retain disabled rows.
    """
    doc = load_json(MATERIALIZATION_PATH)
    raw_rows = [row for row in doc.get("providers") or [] if isinstance(row, dict)]
    by_id = {cid(row.get("provider")): row for row in raw_rows if cid(row.get("provider"))}
    missing = sorted(active_ids - set(by_id))
    if missing and apply:
        # A lifecycle reactivation restores exact retained provider bytes before
        # executable materialization authority is rebuilt. Reuse the canonical
        # Global+France reconciler instead of inventing partial ledger rows here.
        from reconcile_provider_static_authority import reconcile_materialization_from_active_bundles
        reconcile_materialization_from_active_bundles(apply=True)
        doc = load_json(MATERIALIZATION_PATH)
        raw_rows = [row for row in doc.get("providers") or [] if isinstance(row, dict)]
        by_id = {cid(row.get("provider")): row for row in raw_rows if cid(row.get("provider"))}
        missing = sorted(active_ids - set(by_id))
    if missing:
        raise RuntimeError("active providers missing from materialization ledger: " + ",".join(missing))

    rows = [row for row in raw_rows if cid(row.get("provider")) in active_ids]
    row_ids = {cid(row.get("provider")) for row in rows}
    if row_ids != active_ids:
        raise RuntimeError("materialization/active catalogue identity mismatch after lifecycle reconcile")

    try:
        generation = materialization_generation(rows)
    except ValueError as exc:
        raise RuntimeError(f"invalid materialization generation during lifecycle reconcile: {exc}") from exc

    removed = sorted(set(by_id) - active_ids)
    doc["providers"] = rows
    doc["providerCount"] = len(rows)
    if "expectedProviderCount" in doc:
        doc["expectedProviderCount"] = len(rows)
    doc["activeProviderIdentityCount"] = len(active_ids)
    doc["staticKnowledgeProviderCount"] = int(static_provider_count)
    doc["generation"] = generation
    doc["lifecycleScopeReconciled"] = True
    # This field is a cumulative terminal archive ledger. Exclusion Policy
    # already retained institutions here; clearing it on a later no-op
    # Lifecycle run caused a write/reconcile oscillation on main.
    previous_archived = {
        cid(value) for value in (doc.get("lifecycleReconciledArchivedProviders") or [])
        if cid(value)
    }
    doc["lifecycleReconciledArchivedProviders"] = sorted(previous_archived | set(removed))
    if apply:
        dump_json(MATERIALIZATION_PATH, doc)
    return {"providerCount": len(rows), "removed": removed, "generation": doc["generation"]}


def reconcile_verified_common_provider_base(
    provider_id: str,
    row: dict[str, Any],
    canonical_seed: bytes,
    *,
    apply: bool,
) -> bool:
    """Heal a verified-but-stale common ProviderBase from owned source.

    This never executes or recovers published JavaScript, mutates provider DATA,
    or changes publication authority. The prior version remains on disk. Only
    a verified clean reconstruction may be rebound to the exact shared seed;
    unverified candidates still require their independent Learning proof.
    """
    if not base_store.is_clean_reconstructed(row):
        return False
    old_path, _ = base_store.resolve_base(provider_id, row, require=True)
    if old_path is None:
        raise RuntimeError(f"{provider_id}: verified ProviderBase unavailable")
    if old_path.read_bytes() == canonical_seed:
        return False
    if not apply:
        return True
    relative, digest = base_store.write_base(provider_id, canonical_seed)
    if (
        not relative.startswith(f"provider-bases/{provider_id}--base--")
        or digest != base_store.sha256(canonical_seed)
    ):
        raise RuntimeError(f"{provider_id}: common ProviderBase materialization mismatch")
    # Only update the canonical source pointer; historical generated versions
    # are retained by write_base and the established retention policy.
    old_digest = str(row.get("base_sha256") or "")
    row["base_filename"] = relative
    row["base_sha256"] = digest
    print(
        f"FIELD_PROVIDER_BASE_COMMON_REBOUND provider={provider_id} "
        f"previous_sha256={old_digest} canonical_sha256={digest} "
        "published_provider_unchanged=true"
    )
    return True


def reconcile_provider_base_store_metadata(
    active_ids: set[str],
    *,
    apply: bool,
) -> dict[str, int]:
    """Keep PROVENANCE ProviderBase-store cardinality bound to active authority.

    Lifecycle can move an exact provider/base family between active and disabled
    storage without rebuilding ProviderBase bytes. The ProviderBase metadata is
    still release authority, so its counts must follow the post-lifecycle
    Global+France active projection in the same atomic transaction.
    """
    provenance = load_json(PROVENANCE_PATH)
    rows = provenance.get("providers")
    if not isinstance(rows, dict):
        raise RuntimeError("PROVENANCE providers map is invalid")

    clean = 0
    bases: set[str] = set()
    rebound: list[str] = []
    # ProviderBase v3 is one immutable common skeleton for all active ids.
    # Lifecycle may restore historical clean bytes on reactivation; close that
    # drift generically instead of leaving a stale verified SHA in PROVENANCE.
    canonical_seed = base_store.build_clean_provider_seed("common-provider-base-v3")
    for pid in sorted(active_ids):
        row = rows.get(pid)
        if not isinstance(row, dict):
            raise RuntimeError(f"{pid}: active provider missing provenance row")
        relative = str(row.get("base_filename") or "").strip()
        if not relative.startswith("provider-bases/"):
            raise RuntimeError(f"{pid}: active ProviderBase is outside provider-bases/: {relative}")
        if apply:
            path, _digest = base_store.resolve_base(pid, row, require=True)
            assert path is not None
            if path.parent.resolve() != ACTIVE_BASE_DIR.resolve():
                raise RuntimeError(f"{pid}: active ProviderBase resolved outside active store: {path}")
            if reconcile_verified_common_provider_base(pid, row, canonical_seed, apply=True):
                rebound.append(pid)
                relative = str(row["base_filename"])
        bases.add(relative)
        if base_store.is_clean_reconstructed(row):
            clean += 1

    previous = provenance.get("provider_base_store")
    store = previous if isinstance(previous, dict) else {}
    metadata = base_store.provider_base_store_metadata(
        provider_count=len(active_ids),
        unique_base_count=len(bases),
        clean_reconstructed=clean,
        reconstruction_required=len(active_ids) - clean,
        previous_store=store,
    )
    if apply:
        if not isinstance(previous, dict):
            provenance["provider_base_store"] = store
        store.update(metadata)
        dump_json(PROVENANCE_PATH, provenance)
    return {
        "providerCount": len(active_ids),
        "uniqueBaseCount": len(bases),
        "cleanReconstructed": clean,
        "reconstructionRequired": len(active_ids) - clean,
        "commonBaseReboundCount": len(rebound),
        "commonBaseReboundProviders": rebound,
    }


def archive_onboarding_credential_provider(
    provider_id: str,
    *,
    day: date | None = None,
) -> dict[str, Any]:
    """Archive one onboarding provider whose Lab revealed a login requirement.

    This is a targeted transaction for provider onboarding: unlike the global
    lifecycle sweep, it never settles unrelated providers. The manifest row must
    already be disabled with a credential/login lifecycle reason; provenance
    must already be non-pending so the provider cannot stay in the pending queue.
    """
    pid = cid(provider_id)
    if not pid:
        raise RuntimeError("credential archive requires a provider id")
    day = day or today_utc()
    state = state_doc()
    manifest = load_json(ROOT_MANIFEST)
    rows = [row for row in manifest.get("scrapers") or [] if isinstance(row, dict)]
    root_by_id = {cid(row.get("id")): row for row in rows if cid(row.get("id"))}
    by_id = lifecycle_catalog_rows(root_by_id, root=ROOT)
    row = by_id.get(pid)
    if row is None:
        archived = state.get("archived", {}).get(pid)
        if isinstance(archived, dict) and archived.get("reason") in IMMEDIATE_ARCHIVE_REASONS:
            return {
                "provider": pid,
                "archived": True,
                "idempotent": True,
                "archivedAt": archived.get("archivedAt"),
                "reason": archived.get("reason"),
            }
        raise RuntimeError(f"{pid}: provider missing during credential archive")
    if row.get("enabled") is not False:
        raise RuntimeError(f"{pid}: credential archive requires a disabled provider row")
    reason = str(row.get("disabledReason") or "").strip()
    if reason not in IMMEDIATE_ARCHIVE_REASONS:
        raise RuntimeError(
            f"{pid}: credential archive requires a login/credential lifecycle reason, "
            f"got {reason or 'missing'}"
        )
    if pid in pending_provider_ids():
        raise RuntimeError(f"{pid}: pending onboarding provider cannot be archived as credentials")
    disabled_at = str(row.get("disabledAt") or day.isoformat()).strip()
    disabled_day = parse_day(disabled_at)
    if disabled_day > day:
        raise RuntimeError(f"{pid}: disabledAt is later than archive day")
    purge_day = disabled_day + timedelta(days=RETENTION_DAYS)

    relocate_family(pid, DISABLED_DIR, ARCHIVE_PROVIDER_DIR, apply=True)
    relocate_family(pid, ACTIVE_DIR, ARCHIVE_PROVIDER_DIR, apply=True)
    relocate_bases(pid, DISABLED_BASE_DIR, ARCHIVE_BASE_DIR, apply=True)
    relocate_bases(pid, ACTIVE_BASE_DIR, ARCHIVE_BASE_DIR, apply=True)
    state["archived"][pid] = {
        "disabledAt": disabled_at,
        "purgeAfter": purge_day.isoformat(),
        "archivedAt": day.isoformat(),
        "reason": reason,
        "state": "archived-provider-old",
    }
    state["disabled"].pop(pid, None)

    rows = [row for row in rows if cid(row.get("id")) != pid]
    manifest["scrapers"] = rows
    root_by_id = {cid(row.get("id")): row for row in rows if cid(row.get("id"))}
    # Reload the canonical lifecycle catalogue so France-only rows and the
    # Global projection stay exact after the removal.
    by_id = {
        key: value
        for key, value in lifecycle_catalog_rows(root_by_id, root=ROOT).items()
        if key != pid
    }
    active_ids = {key for key, value in by_id.items() if value.get("enabled") is not False}
    disabled_ids = {key for key, value in by_id.items() if value.get("enabled") is False}
    pending_ids = pending_provider_ids() & set(by_id)
    runtime_visible_ids = active_ids | (disabled_ids - pending_ids)

    dump_json(ROOT_MANIFEST, manifest)
    for path in PROJECTION_MANIFESTS:
        update_projection(path, by_id, {pid})
    update_provider_catalog(by_id, {pid})
    static_result = reconcile_static_knowledge(runtime_visible_ids, apply=True)
    materialization_result = reconcile_materialization_report(
        active_ids,
        static_provider_count=int(static_result["providerCount"]),
        apply=True,
    )
    provider_base_store_result = reconcile_provider_base_store_metadata(
        active_ids,
        apply=True,
    )
    state["updatedAt"] = day.isoformat()
    dump_json(STATE_PATH, state)
    return {
        "provider": pid,
        "archived": True,
        "idempotent": False,
        "archivedAt": day.isoformat(),
        "reason": reason,
        "activeCount": len(active_ids),
        "runtimeVisibleCount": len(runtime_visible_ids),
        "staticKnowledgeProviderCount": int(static_result["providerCount"]),
        "materializationProviderCount": int(materialization_result["providerCount"]),
        "providerBaseStoreProviderCount": int(provider_base_store_result["providerCount"]),
    }


def apply_lifecycle(root: Path = ROOT, *, day: date, apply: bool = False) -> dict[str, Any]:
    if root.resolve() != ROOT.resolve():
        raise RuntimeError("alternate root is not supported by repository lifecycle apply")

    DISABLED_DIR.mkdir(parents=True, exist_ok=True) if apply else None
    state = state_doc()
    manifest = load_json(ROOT_MANIFEST)
    rows = [row for row in manifest.get("scrapers") or [] if isinstance(row, dict)]
    root_by_id = {cid(row.get("id")): row for row in rows if cid(row.get("id"))}
    if len(root_by_id) != len(rows):
        raise RuntimeError("manifest provider ids must be unique and non-empty")
    by_id = lifecycle_catalog_rows(root_by_id, root=ROOT)
    pending_ids = pending_provider_ids() & set(by_id)

    disabled_state = state["disabled"]
    archived_state = state["archived"]
    archived_now: set[str] = set()
    newly_disabled: set[str] = set()
    reenabled: set[str] = set()

    for pid, row in list(by_id.items()):
        enabled = row.get("enabled") is not False
        record = disabled_state.get(pid) if isinstance(disabled_state.get(pid), dict) else None

        if pid in pending_ids:
            if enabled:
                raise RuntimeError(f"{pid}: bulk pending provider cannot be enabled before activation")
            asset = current_asset(row)
            if DISABLED_DIR.resolve() not in asset.parents:
                raise RuntimeError(f"{pid}: bulk pending provider must remain under provider-disabled/")
            # Pending onboarding is not a failed-provider retention state. If an
            # older lifecycle pass temporarily classified it as disabled, remove
            # only those lifecycle fields while preserving the exact pending bytes.
            for key in ("disabledReason", "disabledAt", "purgeAfter", "lifecycleState"):
                row.pop(key, None)
            disabled_state.pop(pid, None)
            continue

        if enabled:
            if record is not None or str(row.get("filename") or "").startswith("provider-disabled/"):
                # A disabled-provider reactivation requires a declared hub.
                # Checking the canonical registry here closes every lifecycle path,
                # including manual manifest edits and rollback helpers.
                scripts_dir = root / "scripts"
                if str(scripts_dir) not in sys.path:
                    sys.path.insert(0, str(scripts_dir))
                from provider_hub_gate import require_provider_hub
                hub_doc = load_json(root / "provider-hubs.json")
                hub_map = hub_doc.get("providers") if isinstance(hub_doc, dict) else {}
                require_provider_hub(hub_map if isinstance(hub_map, dict) else {}, pid)
                relocate_family(pid, DISABLED_DIR, ACTIVE_DIR, apply=apply)
                relocate_bases(pid, DISABLED_BASE_DIR, ACTIVE_BASE_DIR, apply=apply)
                asset = current_asset(row)
                if DISABLED_DIR.resolve() in asset.parents:
                    row["filename"] = (ACTIVE_DIR / asset.name).relative_to(ROOT).as_posix()
                row.pop("disabledReason", None)
                row.pop("disabledAt", None)
                row.pop("purgeAfter", None)
                row.pop("lifecycleState", None)
                disabled_state.pop(pid, None)
                reenabled.add(pid)
            continue

        disabled_at = (
            str(row.get("disabledAt") or "").strip()
            or (str(record.get("disabledAt") or "").strip() if record else "")
            or day.isoformat()
        )
        disabled_day = parse_day(disabled_at)
        purge_day = disabled_day + timedelta(days=RETENTION_DAYS)
        reason = str(row.get("disabledReason") or (record or {}).get("reason") or "disabled").strip()

        if (
            day >= purge_day or immediate_archive_for_unusable_credentials(reason)
        ) and not hold_archival_for_unverified_auto_off(reason):
            relocate_family(pid, DISABLED_DIR, ARCHIVE_PROVIDER_DIR, apply=apply)
            relocate_family(pid, ACTIVE_DIR, ARCHIVE_PROVIDER_DIR, apply=apply)
            relocate_bases(pid, DISABLED_BASE_DIR, ARCHIVE_BASE_DIR, apply=apply)
            relocate_bases(pid, ACTIVE_BASE_DIR, ARCHIVE_BASE_DIR, apply=apply)
            archived_state[pid] = {
                "disabledAt": disabled_at,
                "purgeAfter": purge_day.isoformat(),
                "archivedAt": day.isoformat(),
                "reason": reason,
                "state": "archived-provider-old",
            }
            disabled_state.pop(pid, None)
            archived_now.add(pid)
            continue

        source = current_asset(row)
        relocate_family(pid, ACTIVE_DIR, DISABLED_DIR, apply=apply)
        relocate_bases(pid, ACTIVE_BASE_DIR, DISABLED_BASE_DIR, apply=apply)
        disabled_asset = DISABLED_DIR / source.name
        if source.parent == ACTIVE_DIR.resolve() or source.parent == DISABLED_DIR.resolve():
            row["filename"] = disabled_asset.relative_to(ROOT).as_posix()
        row["disabledReason"] = reason
        row["disabledAt"] = disabled_at
        row["purgeAfter"] = purge_day.isoformat()
        row["lifecycleState"] = "disabled-retained"
        disabled_state[pid] = {
            "disabledAt": disabled_at,
            "purgeAfter": purge_day.isoformat(),
            "reason": reason,
            "state": "disabled-retained",
            "manifestVisible": True,
            **(
                {"archiveHoldReason": "independent_negative_proof_pending"}
                if hold_archival_for_unverified_auto_off(reason)
                else {}
            ),
        }
        if record is None:
            newly_disabled.add(pid)

    if archived_now:
        rows = [row for row in rows if cid(row.get("id")) not in archived_now]
        manifest["scrapers"] = rows
        root_by_id = {cid(row.get("id")): row for row in rows if cid(row.get("id"))}
        by_id = {
            pid: row
            for pid, row in by_id.items()
            if pid not in archived_now
        }

    active_ids = {pid for pid, row in by_id.items() if row.get("enabled") is not False}
    disabled_ids = {pid for pid, row in by_id.items() if row.get("enabled") is False}
    lifecycle_disabled_ids = disabled_ids - pending_ids
    runtime_visible_ids = active_ids | lifecycle_disabled_ids

    if apply:
        # Global remains Global-only. France-only rows live in catalog/projections.
        dump_json(ROOT_MANIFEST, manifest)
        for path in PROJECTION_MANIFESTS:
            update_projection(path, by_id, archived_now)
        update_provider_catalog(by_id, archived_now)
        static_result = reconcile_static_knowledge(runtime_visible_ids, apply=True)
        materialization_result = reconcile_materialization_report(
            active_ids,
            static_provider_count=int(static_result["providerCount"]),
            apply=True,
        )
        provider_base_store_result = reconcile_provider_base_store_metadata(
            active_ids,
            apply=True,
        )
        state["updatedAt"] = day.isoformat()
        dump_json(STATE_PATH, state)

    if not apply:
        static_result = reconcile_static_knowledge(runtime_visible_ids, apply=False)
        materialization_result = reconcile_materialization_report(
            active_ids,
            static_provider_count=int(static_result["providerCount"]),
            apply=False,
        )
        provider_base_store_result = reconcile_provider_base_store_metadata(
            active_ids,
            apply=False,
        )

    return {
        "day": day.isoformat(),
        "retentionDays": RETENTION_DAYS,
        "active": sorted(active_ids),
        "disabled": sorted(lifecycle_disabled_ids),
        "pending": sorted(pending_ids),
        "newlyDisabled": sorted(newly_disabled),
        "reenabled": sorted(reenabled),
        "archivedNow": sorted(archived_now),
        "activeCount": len(active_ids),
        "disabledCount": len(lifecycle_disabled_ids),
        "pendingCount": len(pending_ids),
        "visibleCount": len(active_ids | disabled_ids),
        "runtimeVisibleCount": len(runtime_visible_ids),
        "staticKnowledgeProviderCount": int(static_result["providerCount"]),
        "staticKnowledgeRemoved": list(static_result["removed"]),
        "materializationProviderCount": int(materialization_result["providerCount"]),
        "materializationRemoved": list(materialization_result["removed"]),
        "materializationGeneration": str(materialization_result["generation"]),
        "providerBaseStoreProviderCount": int(provider_base_store_result["providerCount"]),
        "providerBaseStoreCleanReconstructed": int(provider_base_store_result["cleanReconstructed"]),
        "providerBaseStoreReconstructionRequired": int(provider_base_store_result["reconstructionRequired"]),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--apply", action="store_true", help="write lifecycle changes")
    parser.add_argument("--today", help="override UTC date (YYYY-MM-DD) for deterministic validation")
    args = parser.parse_args()
    day = parse_day(args.today) if args.today else today_utc()
    report = apply_lifecycle(day=day, apply=args.apply)
    print(
        "PROVIDER_LIFECYCLE_OK",
        f"active={report['activeCount']}",
        f"disabled={report['disabledCount']}",
        f"pending={report['pendingCount']}",
        f"visible={report['visibleCount']}",
        f"runtime_visible={report['runtimeVisibleCount']}",
        f"archived_now={len(report['archivedNow'])}",
        f"static_removed={len(report['staticKnowledgeRemoved'])}",
        f"materialization_removed={len(report['materializationRemoved'])}",
        f"retention_days={RETENTION_DAYS}",
        "mode=apply" if args.apply else "mode=dry-run",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
