#!/usr/bin/env python3
"""Build a read-only retirement review dossier for historical disabled assets."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
CLOSURE = Path("automation/disabled-recovery-historical-closure.json")
QUEUE = Path("automation/provider-disabled-recovery-queue.json")
LIFECYCLE = Path("automation/provider-disabled-lifecycle.json")
JSON_OUTPUT = Path("automation/disabled-recovery-retirement-dossier.json")
MD_OUTPUT = Path("docs/DISABLED_RECOVERY_RETIREMENT_DOSSIER_2026-12-25.md")


def load(root: Path, relative: Path) -> dict[str, Any]:
    return json.loads((root / relative).read_text(encoding="utf-8"))


def build(root: Path = ROOT) -> dict[str, Any]:
    closure = load(root, CLOSURE)
    queue = load(root, QUEUE)
    lifecycle = load(root, LIFECYCLE)
    queue_rows = {
        str(row.get("provider") or "").casefold(): row
        for row in queue.get("providers") or []
        if isinstance(row, dict)
    }
    archived = lifecycle.get("archived") if isinstance(lifecycle.get("archived"), dict) else {}
    entries: list[dict[str, Any]] = []
    for row in closure.get("providers") or []:
        if not isinstance(row, dict):
            continue
        if str(row.get("decision") or "") != "retire_historical_asset":
            continue
        provider = str(row.get("provider") or "").casefold()
        queue_row = queue_rows.get(provider) or {}
        archive_row = archived.get(provider) if isinstance(archived.get(provider), dict) else {}
        entries.append({
            "provider": provider,
            "decision": row.get("decision"),
            "reason": row.get("reason"),
            "nextAction": row.get("nextAction"),
            "latestRunId": row.get("latestRunId"),
            "latestDisposition": row.get("latestDisposition"),
            "healthStatus": row.get("healthStatus"),
            "lastCensusIssue": row.get("lastCensusIssue"),
            "purgeAfter": row.get("purgeAfter"),
            "asset": queue_row.get("asset"),
            "assetSha256": queue_row.get("assetSha256"),
            "archiveState": archive_row.get("state"),
            "archiveReason": archive_row.get("reason"),
            "archivedAt": archive_row.get("archivedAt"),
            "reversible": True,
            "requiresOperatorApproval": True,
            "deletionPerformed": False,
            "productionMutationAllowed": False,
            "reactivationAllowed": False,
        })
    entries.sort(key=lambda item: item["provider"])
    excluded = sorted(
        str(row.get("provider") or "").casefold()
        for row in closure.get("providers") or []
        if isinstance(row, dict) and str(row.get("decision") or "") != "retire_historical_asset"
    )
    return {
        "schemaVersion": 1,
        "authority": "disabled-recovery-retirement-review-dossier-v1",
        "readOnly": True,
        "proofAuthority": False,
        "executionAuthority": False,
        "mutationAuthority": False,
        "publicationAuthority": False,
        "deletionPerformed": False,
        "requiresOperatorApproval": True,
        "summary": {
            "retirementCandidates": len(entries),
            "keptOut": excluded,
            "deletionPerformed": False,
            "reversibleArchiveRequired": True,
        },
        "sources": {
            "closure": CLOSURE.as_posix(),
            "queue": QUEUE.as_posix(),
            "lifecycle": LIFECYCLE.as_posix(),
        },
        "providers": entries,
    }


def render_markdown(payload: dict[str, Any]) -> str:
    lines = [
        "# Dossier de revue — retrait proposé de 23 actifs historiques",
        "",
        "Vue en lecture seule générée par `scripts/build_disabled_recovery_retirement_dossier.py`.",
        "Aucune suppression n'est effectuée. Chaque retrait reste une proposition à valider par l'opérateur.",
        "Les octets archivés restent conservés pour une restauration réversible.",
        "",
        "## Résumé",
        "",
        f"- Candidats au retrait proposé : {payload['summary']['retirementCandidates']}.",
        "- Exclu de ce lot : " + (", ".join(f"`{x}`" for x in payload["summary"]["keptOut"]) or "aucun") + ".",
        "- Suppression effectuée : non.",
        "- Réversible : oui, conservation des octets dans l'archive.",
        "",
        "## Décision par provider",
        "",
        "| Provider | Dernière observation | Santé | Cause census | Purge après | Asset | Archive |",
        "|---|---|---|---|---|---|---|",
    ]
    for item in payload["providers"]:
        observation = (
            f"run {item['latestRunId']} : {item['latestDisposition']}"
            if item.get("latestRunId")
            else "aucune"
        )
        asset = item.get("asset") or "—"
        lines.append(
            "| "
            + " | ".join([
                f"`{item['provider']}`",
                observation.replace("|", "/"),
                str(item.get("healthStatus") or "inconnue"),
                str(item.get("lastCensusIssue") or "—"),
                str(item.get("purgeAfter") or "—"),
                f"`{asset}`" if asset != "—" else "—",
                str(item.get("archiveState") or item.get("archiveReason") or "—"),
            ])
            + " |"
        )
    lines.extend([
        "",
        "## Procédure de retrait réversible (après validation opérateur)",
        "",
        "1. Relire la décision, la preuve d'observation et la cause du census pour chaque entrée.",
        "2. Conserver les octets et leur SHA-256 dans l'archive historique ; ne supprimer aucun fichier.",
        "3. Mettre à jour le registre de cycle de vie avec la décision signée, sans réactivation ni publication.",
        "4. Rejouer les contrôles de lecture seule (`audit_disabled_recovery_queue.py`, tests de cycle de vie).",
        "",
        "## Sources",
        "",
        "- Plan de clôture : `automation/disabled-recovery-historical-closure.json`.",
        "- File : `automation/provider-disabled-recovery-queue.json`.",
        "- Cycle de vie : `automation/provider-disabled-lifecycle.json`.",
        "",
    ])
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    root = args.root.resolve()
    payload = build(root)
    (root / JSON_OUTPUT).parent.mkdir(parents=True, exist_ok=True)
    (root / JSON_OUTPUT).write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    (root / MD_OUTPUT).write_text(render_markdown(payload), encoding="utf-8")
    print(
        "FIELD_DISABLED_RECOVERY_RETIREMENT_DOSSIER",
        f"candidates={payload['summary']['retirementCandidates']}",
        "deletion=false",
        "operator_approval_required=true",
        "publication_authority=false",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
