#!/usr/bin/env python3
"""Reconcile explicit product-scope exclusions across NiakVIO's live authority.

This is NOT a provider Repair: cultural institutions/archives do not belong in
the movie/series provider catalogue. Preserve exact historical bytes under
provider-old/; never alter proof thresholds or fabricate functional FULL OK.
The policy, not one-off provider code, owns this terminal product decision.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from provider_materialization_generation import materialization_generation
from provider_base_store import provider_base_store_metadata

POLICY_PATH = ROOT / "provider-exclusion-policy.json"
MANIFESTS = ("manifest.json", "vf/manifest.json",
             "no-anime/manifest.json", "vf-no-anime/manifest.json")
changed: list[str] = []
moves: list[tuple[str, str]] = []


def cid(raw: object) -> str:
    return str(raw or "").strip().lower().replace("_", "-")


def load(path: str) -> dict[str, Any]:
    value = json.loads((ROOT / path).read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise RuntimeError(f"{path}: expected object")
    return value


def store(path: str, data: dict[str, Any], *, apply: bool) -> None:
    target = ROOT / path
    encoded = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if target.read_text(encoding="utf-8") != encoded:
        changed.append(path)
        if apply:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(encoded, encoding="utf-8")


def monotonic_exclusion_updated_at(previous: object, exclusion_date: str = "2026-12-02") -> str:
    """An old product-scope exclusion cannot roll back newer lifecycle state."""
    candidate = str(previous or "").strip()
    if not re.fullmatch(r"\\d{4}-\\d{2}-\\d{2}", candidate):
        return exclusion_date
    try:
        from datetime import date
        date.fromisoformat(candidate)
    except ValueError:
        return exclusion_date
    return max(candidate, exclusion_date)


def retire_policy() -> tuple[list[str], set[str]]:
    doc = load("provider-exclusion-policy.json")
    if doc.get("reentryAllowed") is not False:
        raise RuntimeError("retired cultural source could re-enter provider scope")
    rows = doc.get("providers")
    if not isinstance(rows, list) or not rows:
        raise RuntimeError("explicit non-provider retirement policy missing")
    ids = [cid(row.get("id")) for row in rows if isinstance(row, dict)]
    if not ids or len(ids) != len(rows) or len(set(ids)) != len(ids):
        raise RuntimeError("duplicate/empty excluded provider ID")
    for row in rows:
        if not str(row.get("reason") or "").strip():
            raise RuntimeError("excluded provider lacks durable cause")
    return ids, set(ids)


def archive_sources(ids: list[str], *, apply: bool) -> None:
    for source_dir, archive_dir in (
        ("providers", "provider-old/providers"),
        ("provider-bases", "provider-old/provider-bases"),
    ):
        for pid in ids:
            for src in sorted((ROOT / source_dir).glob(pid + "-*.js")):
                if not src.is_file():
                    continue
                dest = ROOT / archive_dir / src.name
                if dest.exists():
                    raise RuntimeError(f"archive collision: {dest.relative_to(ROOT)}")
                moves.append((src.relative_to(ROOT).as_posix(), dest.relative_to(ROOT).as_posix()))
                if apply:
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    src.rename(dest)


def reconcile(*, apply: bool) -> dict[str, Any]:
    ids, excluded = retire_policy()
    manifests: dict[str, dict[str, Any]] = {}
    for path in MANIFESTS:
        doc = load(path)
        old = [row for row in doc.get("scrapers") or [] if isinstance(row, dict)]
        doc["scrapers"] = [row for row in old if cid(row.get("id")) not in excluded]
        manifests[path] = doc
        store(path, doc, apply=apply)

    catalog = load("provider_catalog.json")
    current = catalog.get("providers") or []
    catalog["providers"] = [
        row for row in current if cid(row.get("canonicalId")) not in excluded
    ]
    for projection, order in (catalog.get("manifestOrder") or {}).items():
        catalog["manifestOrder"][projection] = [id_ for id_ in order if cid(id_) not in excluded]
    store("provider_catalog.json", catalog, apply=apply)

    if len(catalog["providers"]) != len({
        cid(row.get("canonicalId")) for row in catalog["providers"]
    }):
        raise RuntimeError("catalog identity collision")

    active: set[str] = set()
    for path in ("manifest.json", "vf/manifest.json"):
        active.update(cid(row.get("id")) for row in manifests[path]["scrapers"]
                      if row.get("enabled") is True)

    # All four published variants must continue to be exact Global / VF subsets.
    global_ids = {cid(x.get("id")) for x in manifests["manifest.json"]["scrapers"]}
    vf_ids = {cid(x.get("id")) for x in manifests["vf/manifest.json"]["scrapers"]}
    for sub, source in (
        ("no-anime/manifest.json", global_ids),
        ("vf-no-anime/manifest.json", vf_ids),
    ):
        if not {cid(x.get("id")) for x in manifests[sub]["scrapers"]}.issubset(source):
            raise RuntimeError(f"{sub}: subset drift after retirement")
    for path in MANIFESTS:
        if {cid(x.get("id")) for x in manifests[path]["scrapers"]} & excluded:
            raise RuntimeError(f"{path}: excluded institutional archive remains")

    for path in ("provider-hubs.json", "provider-type-policy.json", "provider-version-floors.json"):
        doc = load(path)
        providers = doc.get("providers")
        if not isinstance(providers, dict):
            raise RuntimeError(f"{path}: providers map missing")
        for pid in excluded:
            providers.pop(pid, None)
        store(path, doc, apply=apply)

    overrides = load("provider-overrides.json")
    for value in overrides.values():
        if isinstance(value, dict):
            for pid in excluded:
                value.pop(pid, None)
    store("provider-overrides.json", overrides, apply=apply)

    client = load("nuvio-client-id-state.json")
    for pid in excluded:
        client["providers"].pop(pid, None)
    client["active_count"] = sum(row.get("enabled") is True for row in manifests["manifest.json"]["scrapers"])
    client["vf_active_count"] = sum(row.get("enabled") is True for row in manifests["vf/manifest.json"]["scrapers"])
    client["visible_count"] = len(catalog["providers"])
    client["france_only_count"] = len(vf_ids - global_ids)
    store("nuvio-client-id-state.json", client, apply=apply)

    static = load("automation/provider-v3-static-knowledge.json")
    for pid in excluded:
        static["providers"].pop(pid, None)
    static["providerCount"] = len(static["providers"])
    store("automation/provider-v3-static-knowledge.json", static, apply=apply)

    material = load("provider-v3-materialization.json")
    material["providers"] = [row for row in material.get("providers") or []
                             if cid(row.get("provider")) not in excluded]
    actual = {cid(x.get("provider")) for x in material["providers"]}
    if actual != active:
        raise RuntimeError(
            f"materialization/live coverage drift missing={sorted(active-actual)} "
            f"extra={sorted(actual-active)}"
        )
    material["providerCount"] = len(actual)
    material["activeProviderIdentityCount"] = len(actual)
    if "expectedProviderCount" in material:
        material["expectedProviderCount"] = len(actual)
    material["staticKnowledgeProviderCount"] = static["providerCount"]
    material["generation"] = materialization_generation(material["providers"])
    material["lifecycleScopeReconciled"] = True
    material["lifecycleReconciledArchivedProviders"] = sorted(set(
        material.get("lifecycleReconciledArchivedProviders") or []
    ) | excluded)
    for field in ("targetedPublicationFixedPointProviders", "targetedPublicationReconciledProviders",
                  "targetedMaterializedProviders"):
        if isinstance(material.get(field), list):
            material[field] = [value for value in material[field] if cid(value) not in excluded]
    store("provider-v3-materialization.json", material, apply=apply)

    provenance = load("PROVENANCE.json")
    rows = provenance.get("providers") or {}
    missing = sorted(pid for pid in active if not isinstance(rows.get(pid), dict))
    if missing:
        raise RuntimeError("active ProviderBase provenance missing: " + ",".join(missing))
    bases = {str(rows[pid].get("base_filename") or "") for pid in active}
    if not all(name.startswith("provider-bases/") for name in bases):
        raise RuntimeError("active ProviderBase path must remain in provider-bases")
    state = provenance.get("provider_base_store")
    if not isinstance(state, dict):
        raise RuntimeError("PROVENANCE provider_base_store metadata is invalid")
    clean = sum(bool(rows[pid].get("clean_reconstruction_verified")) for pid in active)
    # Own one canonical ProviderBase metadata projection, including the
    # mutable initial_reconstruction_scope. The former handpicked 4-field
    # update left initial_reconstruction_scope=74 after retiring 2 sources,
    # even though active ProviderBase count had correctly fallen to 72.
    state.update(provider_base_store_metadata(
        provider_count=len(active),
        unique_base_count=len(bases),
        clean_reconstructed=clean,
        reconstruction_required=len(active) - clean,
        previous_store=state,
    ))
    provenance["provider_base_store"] = state
    # Provenance rows are immutable historical evidence. Lifecycle already
    # retains archived providers there; never delete their SHA lineage.
    store("PROVENANCE.json", provenance, apply=apply)

    lifecycle = load("automation/provider-disabled-lifecycle.json")
    lifecycle.setdefault("archived", {})
    for pid in ids:
        lifecycle.get("disabled", {}).pop(pid, None)
        lifecycle["archived"][pid] = {
            "archivedAt": "2026-12-02",
            "reason": "explicit_product_scope_exclusion_public_library_or_cinematheque",
            "state": "archived-provider-old",
            "permanentlyExcluded": True,
            "source": "user-request-2026-12-02",
        }
    lifecycle["updatedAt"] = monotonic_exclusion_updated_at(lifecycle.get("updatedAt"))
    store("automation/provider-disabled-lifecycle.json", lifecycle, apply=apply)

    for path, prefix in (
        ("providers/.generation-retention.json", "providers/"),
        ("provider-bases/.generation-retention.json", "provider-bases/"),
    ):
        retention = load(path)
        for pid in excluded:
            retention["order"].pop(pid, None)
        for filename in list(retention.get("referenced") or {}):
            if any(filename.startswith(prefix + pid + "-") for pid in excluded):
                del retention["referenced"][filename]
        store(path, retention, apply=apply)

    for path, field in (
        (".github/triggers/provider-retest.json", "targetProviders"),
        (".github/triggers/native-residential-transport-targeted.json", "targetProviders"),
        ("automation/provider-retest-targets-latest.json", "providers"),
    ):
        doc = load(path)
        if isinstance(doc.get(field), list):
            doc[field] = [x for x in doc[field] if cid(x) not in excluded]
        if "providerCount" in doc:
            doc["providerCount"] = len(doc.get(field) or [])
        store(path, doc, apply=apply)

    for path in ("README.fr.md", "docs/PROVIDER_REPAIR_DIFFICULTY.md"):
        target = ROOT / path
        before = target.read_text(encoding="utf-8")
        lines = before.splitlines(keepends=True)
        if path == "README.fr.md":
            lines = [line for line in lines if not any(
                "assets/providers/72x32/" + pid + ".webp" in line for pid in excluded
            )]
        else:
            lines = [line for line in lines if not any(
                re.match(r"\|\s*" + re.escape(pid) + r"\s*\|", line, re.I) for pid in excluded
            )]
        after = "".join(lines)
        if after != before:
            changed.append(path)
            if apply:
                target.write_text(after, encoding="utf-8")

    archive_sources(ids, apply=apply)

    # Persist the terminal product decision only after the reconciler actually
    # applies it. Historical native artifacts remain as negative Brain data.
    if apply:
        records = (
            ("MEMORY.md",
             "## 2026-12-02 — Retrait produit des bibliothèques et cinémathèques publiques",
             "- Décision explicite : Cinémathèque de Bretagne (VF) et Internet Archive (Global) ne sont pas des providers de streaming ciblé. Retrait de l'autorité catalogue, des quatre manifests, des hubs, du Retest/Learning courant et des statiques exécutables.\n"
             "- Bytes historiques JS / ProviderBase préservés sous provider-old; pas de suppression des expériences négatives natives antérieures. Exclusion explicite bloquante à l'onboarding et à la régénération du catalogue.\n"
             "- Le dernier FULL OK historique Internet Archive est désormais hors catalogue et ne doit plus contribuer aux comptes de production. Les compteurs de census devront être recalculés sur ce nouveau SHA. **0 nouvelle réparation fonctionnelle certifiée.**\n"),
            ("ARCHITECTURE.md",
             "## 2026-12-02 — Exclusion définitive des institutions patrimoniales",
             "Les bibliothèques publiques, cinémathèques, médiathèques et archives institutionnelles ne font pas partie des providers ciblés de films/séries/anime. provider-exclusion-policy.json est une autorité de périmètre produit explicite, distincte du Brain et des succès HTTP. Le réconciliateur retire les deux identités connues des quatre manifests, du catalogue, des hubs, du registre de langues et des données exécutables; il archive les versions JS et ProviderBase sous provider-old. Le validateur de catalogue et l'onboarding refusent toute réintégration de ces entités, identités ou domaines connus. La mémoire des essais historiques reste un oracle négatif, jamais un prétexte de publication.\n"),
        )
        for path, heading, body in records:
            dest = ROOT / path
            original = dest.read_text(encoding="utf-8")
            if heading not in original:
                dest.write_text(heading + "\n\n" + body + "\n" + original,
                                encoding="utf-8")
                changed.append(path)

    # A subsequent provider discovery run cannot use these archived bytes:
    # catalog, manifest, hub, lifecycle and schema guard all exclude the IDs.
    return {
        "excluded": ids,
        "activeProviders": len(active),
        "catalogueProviders": len(catalog["providers"]),
        "fourManifestCounts": {p: len(manifests[p]["scrapers"]) for p in MANIFESTS},
        "movedHistoricalFiles": len(moves),
        "changedFiles": sorted(set(changed)),
        "remainingDrift": len(changed) + len(moves),
        "mode": "apply" if apply else "check",
    }


def main() -> int:
    arg = argparse.ArgumentParser()
    arg.add_argument("--apply", action="store_true")
    arg.add_argument("--check", action="store_true", help="verify a fully reconciled product scope")
    args = arg.parse_args()
    if args.check and args.apply:
        arg.error("--check cannot be combined with --apply")
    report = reconcile(apply=args.apply)
    print("PROVIDER_PUBLIC_INSTITUTION_SCOPE " + json.dumps(report, sort_keys=True))
    if not args.apply and report["remainingDrift"]:
        raise SystemExit("public-library provider retirement is not reconciled")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
