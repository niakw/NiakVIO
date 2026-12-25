#!/usr/bin/env python3
"""Verify a repaired disabled-recovery candidate proof on its exact bytes.

This gate is evidence-only. It never mutates a provider, promotes a candidate,
reactivates a provider, or grants publication authority. It rejects a candidate
whose health was measured on other bytes, whose bytes are the disabled baseline
reused as executable input, or whose playable proof is not identity-bound per
declared lane with distinct payload durations across fixtures.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from disabled_recovery_integrity_rules import (
    canon,
    cross_fixture_duplicate_duration,
    declared_lanes,
    identity_verified_lanes,
    transport_inconclusive,
)


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected JSON object")
    return value


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def stage_candidate(stage: Path, provider: str) -> dict[str, Any] | None:
    path = stage / "candidates.json"
    if not path.is_file():
        return None
    data = load(path)
    rows = [
        row
        for row in data.get("candidates") or []
        if isinstance(row, dict)
        and canon(row.get("canonical_id") or row.get("upstream_id") or row.get("id"))
        == provider
    ]
    if len(rows) != 1:
        return None
    return rows[0]


def staged_path(stage: Path, candidate: dict[str, Any]) -> Path | None:
    raw = str(candidate.get("local_path") or "").strip().replace("\\", "/")
    if not raw:
        return None
    path = (stage / raw).resolve()
    try:
        path.relative_to(stage.resolve())
    except ValueError:
        return None
    return path if path.is_file() else None


def health_rows(output_dir: Path) -> list[tuple[Path, dict[str, Any]]]:
    if not output_dir.is_dir():
        return []
    paths = sorted(
        output_dir.rglob("health-results.json"),
        key=lambda path: [
            int(part) if part.isdigit() else part
            for part in re.split(r"(\d+)", str(path))
        ],
    )
    rows: list[tuple[Path, dict[str, Any]]] = []
    for path in paths:
        try:
            payload = load(path)
        except (OSError, json.JSONDecodeError, ValueError):
            continue
        for row in payload.get("results") or []:
            if isinstance(row, dict):
                rows.append((path, row))
    return rows


def row_provider(row: dict[str, Any]) -> str:
    return canon(
        row.get("canonical_id")
        or row.get("upstream_id")
        or row.get("provider")
        or row.get("provider_id")
        or row.get("id")
    )


def accepted_repair_matches(
    report: dict[str, Any],
    provider: str,
    candidate_sha: str,
) -> tuple[int, int]:
    rounds = [row for row in report.get("rounds") or [] if isinstance(row, dict)]
    provider_rounds = [
        row
        for row in rounds
        if canon(row.get("providerId") or row.get("provider") or row.get("canonical_id"))
        == provider
    ]
    selected_rounds = provider_rounds or rounds
    accepted = 0
    matching = 0
    for round_row in selected_rounds:
        for event in round_row.get("accepted") or []:
            if not isinstance(event, dict):
                continue
            accepted += 1
            if str(event.get("sha256") or "").strip().casefold() == candidate_sha:
                matching += 1
    if not provider_rounds and not accepted:
        accepted = max(0, int(report.get("accepted_repairs") or 0))
    return accepted, matching


def verify_candidate_proof(
    *,
    stage: Path,
    disabled_stage: Path,
    output_dir: Path,
    repair_report_path: Path,
    provider: str,
) -> dict[str, Any]:
    provider = canon(provider)
    reasons: list[str] = []
    candidate = stage_candidate(stage, provider)
    candidate = candidate if isinstance(candidate, dict) else {}
    if not candidate:
        reasons.append("reconstruction_candidate_missing")
    disabled_candidate = stage_candidate(disabled_stage, provider)
    disabled_candidate = disabled_candidate if isinstance(disabled_candidate, dict) else {}
    if not disabled_candidate:
        reasons.append("disabled_baseline_missing")

    candidate_path = staged_path(stage, candidate) if candidate else None
    candidate_sha = ""
    if candidate and candidate_path is None:
        reasons.append("candidate_bytes_missing")
    elif candidate_path is not None:
        candidate_sha = sha256_file(candidate_path)
        declared_sha = str(candidate.get("sha256") or "").strip().casefold()
        if not re.fullmatch(r"[0-9a-f]{64}", declared_sha) or declared_sha != candidate_sha:
            reasons.append("candidate_sha_mismatch")

    disabled_path = staged_path(disabled_stage, disabled_candidate) if disabled_candidate else None
    disabled_sha = ""
    if disabled_candidate and disabled_path is None:
        reasons.append("disabled_baseline_bytes_missing")
    elif disabled_path is not None:
        disabled_sha = sha256_file(disabled_path)
        declared_disabled_sha = str(disabled_candidate.get("sha256") or "").strip().casefold()
        if not re.fullmatch(r"[0-9a-f]{64}", declared_disabled_sha) or declared_disabled_sha != disabled_sha:
            reasons.append("disabled_baseline_sha_mismatch")

    source_sha = str(candidate.get("disabled_recovery_source_sha256") or "").strip().casefold()
    origin = str(candidate.get("candidate_code_origin") or "").strip().casefold()
    # An upstream manifest clean seed is rebuilt from static knowledge only; it
    # has no disabled-recovery source field. The disabled baseline is still
    # verified separately and the candidate bytes must differ from it.
    upstream_clean = bool(
        candidate
        and not source_sha
        and origin == "new-niakvio-clean-seed"
        and str(candidate.get("upstream_code_role") or "").strip().casefold() == "knowledge-only"
        and candidate.get("upstream_code_executed") is False
        and str(candidate.get("source") or "").strip().casefold() != "disabled-recovery-v1"
    )
    if disabled_sha and source_sha != disabled_sha and not upstream_clean:
        reasons.append("disabled_source_sha_mismatch")
    if candidate_sha and disabled_sha and candidate_sha == disabled_sha:
        reasons.append("candidate_reuses_disabled_bytes")
    if candidate and candidate.get("upstream_code_executed") is not False:
        reasons.append("upstream_code_executed_not_false")
    if candidate and origin not in {
        "new-niakvio-clean-seed",
        "pending-niakvio-clean-reconstruction-v2",
    }:
        reasons.append("candidate_not_clean_reconstruction")
    if candidate and candidate.get("publication_allowed") is True:
        reasons.append("candidate_unexpected_publication_authority")

    repair_report: dict[str, Any] = {}
    if repair_report_path.is_file():
        try:
            repair_report = load(repair_report_path)
        except (OSError, json.JSONDecodeError, ValueError):
            reasons.append("repair_report_invalid")
    else:
        reasons.append("repair_report_missing")
    accepted_events, accepted_matches = accepted_repair_matches(
        repair_report, provider, candidate_sha
    )
    if accepted_events <= 0:
        reasons.append("accepted_repair_missing")
    elif candidate_sha and accepted_matches <= 0:
        reasons.append("candidate_not_from_accepted_repair")

    provider_health = [
        (path, row)
        for path, row in health_rows(output_dir)
        if row_provider(row) == provider
    ]
    matching_health = [
        (path, row)
        for path, row in provider_health
        if candidate_sha and str(row.get("sha256") or "").strip().casefold() == candidate_sha
    ]
    selected_health_path: Path | None = None
    health_row: dict[str, Any] = {}
    if matching_health:
        selected_health_path, health_row = matching_health[-1]
    elif provider_health:
        selected_health_path, health_row = provider_health[-1]
        reasons.append("health_sha_does_not_match_candidate")
    else:
        reasons.append("candidate_health_missing")

    rows = [health_row] if health_row else []
    declared = declared_lanes(rows)
    if not declared and candidate:
        metadata = candidate.get("metadata") if isinstance(candidate.get("metadata"), dict) else {}
        raw_lanes = (
            metadata.get("canonicalSupportedTypes")
            or metadata.get("supportedTypes")
            or candidate.get("canonicalSupportedTypes")
            or candidate.get("supportedTypes")
            or []
        )
        declared = {canon(value) for value in raw_lanes if canon(value)}
    verified = (identity_verified_lanes(rows) & declared) if rows else set()
    missing_lanes = sorted(declared - verified)
    duplicate = cross_fixture_duplicate_duration(rows) if rows else False
    transport = transport_inconclusive(rows) if rows else True
    evidence = health_row.get("evidence") if isinstance(health_row.get("evidence"), dict) else {}
    health_sha = str(health_row.get("sha256") or "").strip().casefold()

    if health_row:
        if str(health_row.get("status") or "").strip().casefold() != "healthy":
            reasons.append("health_not_healthy")
        if str(health_row.get("ci_classification") or "").strip().casefold() != "conclusive_success":
            reasons.append("health_not_conclusive")
        if health_sha != candidate_sha:
            reasons.append("health_sha_mismatch")
        if transport:
            reasons.append("health_transport_inconclusive")
        if duplicate:
            reasons.append("cross_fixture_duplicate_duration")
        if not declared:
            reasons.append("declared_lanes_missing")
        if missing_lanes:
            reasons.append("missing_identity_verified_lanes")
        if int(evidence.get("streams_playable") or 0) < len(declared):
            reasons.append("insufficient_playable_streams")
        if int(evidence.get("payload_verified_streams") or 0) < len(declared):
            reasons.append("insufficient_payload_verified_streams")
        if int(evidence.get("identity_verified_streams") or 0) < len(declared):
            reasons.append("insufficient_identity_verified_streams")
        for key in (
            "identity_contradiction_count",
            "duration_identity_mismatch_count",
            "playable_identity_contradiction_count",
            "playable_duration_identity_mismatch_count",
            "streams_rejected_identity",
            "streams_rejected_duration",
        ):
            if int(evidence.get(key) or 0) != 0:
                reasons.append(f"evidence_contains_{key}")
        if evidence.get("provider_server_accessible") is not True:
            reasons.append("provider_server_not_accessible")
        if evidence.get("provider_server_successful_response") is not True:
            reasons.append("provider_server_no_successful_response")

    unique_reasons = sorted(dict.fromkeys(reasons))
    verified_ok = not unique_reasons
    result: dict[str, Any] = {
        "schemaVersion": 1,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "provider": provider,
        "proofVerified": verified_ok,
        "status": "candidate_proof_verified" if verified_ok else "candidate_proof_rejected",
        "reasons": unique_reasons,
        "candidateKey": str(candidate.get("key") or ""),
        "candidateSha256": candidate_sha,
        "disabledBaselineSha256": disabled_sha,
        "disabledSourceSha256": source_sha,
        "upstreamStaticKnowledge": upstream_clean,
        "healthSha256": health_sha,
        "healthFile": str(selected_health_path or ""),
        "healthStatus": str(health_row.get("status") or ""),
        "healthCiClassification": str(health_row.get("ci_classification") or ""),
        "declaredLanes": sorted(declared),
        "identityVerifiedLanes": sorted(verified),
        "missingIdentityVerifiedLanes": missing_lanes,
        "crossFixtureDuplicateDuration": duplicate,
        "transportInconclusive": transport,
        "acceptedRepairEvents": accepted_events,
        "acceptedRepairMatches": accepted_matches,
        "streamsPlayable": int(evidence.get("streams_playable") or 0),
        "payloadVerifiedStreams": int(evidence.get("payload_verified_streams") or 0),
        "identityVerifiedStreams": int(evidence.get("identity_verified_streams") or 0),
        "proofAuthority": False,
        "mutationAuthority": False,
        "publicationAuthority": False,
        "productionExecutionAllowed": False,
    }
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", required=True)
    parser.add_argument("--stage", type=Path, required=True)
    parser.add_argument("--disabled-stage", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--repair-report", type=Path, default=None)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    repair_report = args.repair_report or (args.output_dir / "repair-report.json")
    result = verify_candidate_proof(
        stage=args.stage,
        disabled_stage=args.disabled_stage,
        output_dir=args.output_dir,
        repair_report_path=repair_report,
        provider=args.provider,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print(
        "FIELD_DISABLED_RECOVERY_CANDIDATE_PROOF",
        f"provider={result['provider']}",
        f"verified={str(result['proofVerified']).lower()}",
        f"status={result['status']}",
        f"candidate_sha={result['candidateSha256'][:12] or 'none'}",
        f"health_sha={result['healthSha256'][:12] or 'none'}",
        f"duplicate_payload={str(result['crossFixtureDuplicateDuration']).lower()}",
        f"identity_missing={','.join(result['missingIdentityVerifiedLanes']) or 'none'}",
        f"reasons={','.join(result['reasons']) or 'none'}",
        "proof_authority=false mutation=false publication=false",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
