#!/usr/bin/env python3
"""Build a bounded review decision for blocked Nuvio client contracts.

This script never advances verified_ref, contract_ref or accepted_ref. It
records an explicit "maintain blocked until native reader re-audit" decision
from a fresh read-only checker report and refuses reports that are no longer in
contract_review_required state, so a stale decision cannot be reused silently.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DECISION_ID = "nuvio-client-contract-block-2026-12-25"
SHA40 = re.compile(r"^[0-9a-f]{40}$")


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected JSON object")
    return value


def files_digest(values: object) -> tuple[int, str]:
    if not isinstance(values, list):
        raise ValueError("changed file list is missing")
    files = sorted({str(value).strip() for value in values if str(value).strip()})
    digest = hashlib.sha256("\n".join(files).encode("utf-8")).hexdigest()
    return len(files), digest


def full_sha(value: object, label: str) -> str:
    text = str(value or "").strip().casefold()
    if not SHA40.fullmatch(text):
        raise ValueError(f"{label}: expected 40-character SHA")
    return text


def build_decision(
    report: dict[str, Any],
    config: dict[str, Any],
    sources: dict[str, Any],
    *,
    decided_date: str,
    review_date: str,
) -> dict[str, Any]:
    decided = date.fromisoformat(decided_date)
    review = date.fromisoformat(review_date)
    if review <= decided:
        raise ValueError("review date must be after the decision date")
    report_clients = report.get("clients")
    if not isinstance(report_clients, dict) or not report_clients:
        raise ValueError("fresh Nuvio checker report has no clients")
    configured = config.get("clients")
    states = (sources.get("nuvio_client_compatibility") or {}).get("clients")
    if not isinstance(configured, dict) or not configured:
        raise ValueError("Nuvio client registry is empty")
    if not isinstance(states, dict):
        raise ValueError("sources Nuvio compatibility states are missing")

    clients: dict[str, dict[str, Any]] = {}
    for client_id, config_row in sorted(configured.items()):
        if not isinstance(config_row, dict):
            raise ValueError(f"{client_id}: invalid config row")
        state = states.get(client_id)
        result = report_clients.get(client_id)
        if not isinstance(state, dict) or not isinstance(result, dict):
            raise ValueError(f"{client_id}: missing sources state or checker row")
        status = str(result.get("status") or "").strip()
        if status != "contract_review_required":
            raise ValueError(
                f"{client_id}: expected contract_review_required, got {status!r}; manual review required"
            )
        if result.get("auto_advance_safe") is not False:
            raise ValueError(f"{client_id}: auto_advance_safe must remain false")
        if str(result.get("compare_status") or "").strip() != "ahead":
            raise ValueError(f"{client_id}: expected linear ahead history")
        verified_ref = full_sha(config_row.get("verified_ref"), f"{client_id}:verified_ref")
        contract_ref = full_sha(state.get("contract_ref"), f"{client_id}:sources.contract_ref")
        accepted_ref = full_sha(state.get("accepted_ref"), f"{client_id}:sources.accepted_ref")
        if verified_ref != contract_ref:
            raise ValueError(f"{client_id}: sources contract_ref differs from verified_ref")
        if full_sha(result.get("verified_ref"), f"{client_id}:report.verified_ref") != verified_ref:
            raise ValueError(f"{client_id}: report verified_ref drifted from registry")
        if full_sha(result.get("contract_ref"), f"{client_id}:report.contract_ref") != contract_ref:
            raise ValueError(f"{client_id}: report contract_ref drifted from sources")
        report_accepted = result.get("accepted_ref")
        if report_accepted is not None and full_sha(
            report_accepted, f"{client_id}:report.accepted_ref"
        ) != accepted_ref:
            raise ValueError(f"{client_id}: report accepted_ref drifted from sources")
        observed_head = full_sha(result.get("current_head"), f"{client_id}:current_head")
        if observed_head == accepted_ref:
            raise ValueError(f"{client_id}: current head did not advance beyond accepted_ref")
        hard_count, hard_digest = files_digest(result.get("contract_changed_files"))
        semantic_count, semantic_digest = files_digest(result.get("semantic_changed_files"))
        if hard_count == 0 or semantic_count == 0:
            raise ValueError(f"{client_id}: blocking hard/semantic file lists must be non-empty")
        clients[client_id] = {
            "repository": str(config_row.get("repository") or ""),
            "branch": str(config_row.get("branch") or ""),
            "status": status,
            "pinnedAuditRef": verified_ref,
            "contractRef": contract_ref,
            "acceptedRef": accepted_ref,
            "observedHead": observed_head,
            "compareStatus": "ahead",
            "autoAdvanceSafe": False,
            "hardContractChangedFileCount": hard_count,
            "hardContractChangedFilesDigest": hard_digest,
            "semanticSensitiveChangedFileCount": semantic_count,
            "semanticSensitiveChangedFilesDigest": semantic_digest,
            "blockingReasons": [
                "hard_contract_paths_changed",
                "semantic_reader_changes_require_native_reaudit",
            ],
            "nativeReaderReauditRequired": True,
        }

    generated_at = str(report.get("generated_at") or "").strip()
    return {
        "schemaVersion": 1,
        "decisionId": DECISION_ID,
        "decidedAt": decided_date,
        "reviewDate": review_date,
        "reviewDueAt": f"{review_date}T00:00:00Z",
        "decision": "maintain-blocked-until-native-reader-reaudit",
        "status": "blocked",
        "releaseGateAllowed": False,
        "autoAdvanceAllowed": False,
        "nativeReaderReauditCompleted": False,
        "auditAcceptance": "not-accepted",
        "rationale": (
            "The fresh read-only Nuvio checker report keeps every client in "
            "contract_review_required with auto_advance_safe=false. Hard runtime "
            "contract paths and reader-sensitive semantic files changed since the "
            "pinned audited refs, and no native reader re-audit was executed."
        ),
        "unlockConditions": [
            "Run the native Nuvio reader audit on the exact client runtime and head.",
            "Record the native result in the audited client registry and audit notes.",
            "Advance verified_ref/contract_ref only after that audit, then regenerate a verified report.",
        ],
        "forbiddenWhileBlocked": [
            "advance verified_ref without native audit",
            "advance contract_ref without native audit",
            "advance accepted_ref with auto_advance_safe",
            "run CORE - Finalize Accepted Release with contract_review_required",
        ],
        "reviewTrigger": f"Refresh the fresh checker report and this decision by {review_date}.",
        "sourceReport": {
            "tool": "scripts/check_nuvio_client_upstreams.py",
            "generatedAt": generated_at,
            "schemaVersion": report.get("schema_version"),
            "readOnly": True,
            "acceptance": False,
        },
        "clients": clients,
        "publicationAuthority": False,
        "mutationAuthority": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--config", type=Path, default=ROOT / "automation/nuvio-client-upstreams.json")
    parser.add_argument("--sources", type=Path, default=ROOT / "sources.json")
    parser.add_argument("--decided-date", default="2026-12-25")
    parser.add_argument("--review-date", default="2027-01-08")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    result = build_decision(
        load(args.report),
        load(args.config),
        load(args.sources),
        decided_date=args.decided_date,
        review_date=args.review_date,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(
        "FIELD_NUVIO_CLIENT_CONTRACT_BLOCK",
        f"decision={result['decision']}",
        f"clients={len(result['clients'])}",
        f"review_date={result['reviewDate']}",
        f"release_gate_allowed={str(result['releaseGateAllowed']).lower()}",
        f"auto_advance_allowed={str(result['autoAdvanceAllowed']).lower()}",
        f"native_reader_reaudit_completed={str(result['nativeReaderReauditCompleted']).lower()}",
        "publication_authority=false mutation_authority=false",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
