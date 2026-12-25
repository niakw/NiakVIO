#!/usr/bin/env python3
"""Build a uniform, non-authoritative outcome proof for one disabled-recovery run."""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

AUTHORITY_KEYS = (
    "proofAuthority",
    "executionAuthority",
    "mutationAuthority",
    "publicationAuthority",
    "productionExecutionAllowed",
    "productionWritesAllowed",
    "publicationAllowed",
)


def load(path: Path | None) -> dict:
    if path is None or not path.is_file():
        return {}
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise SystemExit(f"{path}: expected JSON object")
    for key in AUTHORITY_KEYS:
        if value.get(key) is True:
            raise SystemExit(f"{path}: unsafe authority flag {key}=true")
    return value


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", required=True)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--transport-gate", type=Path, default=None)
    parser.add_argument("--disposition", type=Path, default=None)
    parser.add_argument("--candidate-proof", type=Path, default=None)
    parser.add_argument("--health", type=Path, default=None)
    parser.add_argument("--candidate-health", type=Path, default=None)
    parser.add_argument("--repair-report", type=Path, default=None)
    parser.add_argument("--brain-llm-called", choices=("auto", "true", "false"), default="auto")
    parser.add_argument("--run-id", default=os.environ.get("GITHUB_RUN_ID", ""))
    parser.add_argument("--source-sha", default=os.environ.get("GITHUB_SHA", ""))
    args = parser.parse_args()

    gate = load(args.transport_gate)
    disposition = load(args.disposition)
    candidate_proof = load(args.candidate_proof)
    health = load(args.health)
    candidate_health = load(args.candidate_health)
    repair_report = load(args.repair_report)

    transport = gate.get("transportInconclusive") is True
    rows = health.get("results") if isinstance(health.get("results"), list) else []
    row = rows[0] if rows and isinstance(rows[0], dict) else {}
    health_status = str(row.get("status") or "")
    evidence = row.get("evidence") if isinstance(row.get("evidence"), dict) else {}
    candidate_rows = (
        candidate_health.get("results")
        if isinstance(candidate_health.get("results"), list)
        else []
    )
    candidate_row = (
        candidate_rows[0]
        if candidate_rows and isinstance(candidate_rows[0], dict)
        else {}
    )
    candidate_observed = bool(candidate_row)
    candidate_health_status = str(candidate_row.get("status") or "") if candidate_observed else ""
    candidate_evidence = (
        candidate_row.get("evidence")
        if isinstance(candidate_row.get("evidence"), dict)
        else {}
    )
    candidate_streams_playable = (
        candidate_evidence.get("streams_playable") if candidate_observed else None
    )
    candidate_identity_verified = (
        candidate_evidence.get("identity_verified_streams") if candidate_observed else None
    )
    candidate_health_failures = (
        [str(item) for item in candidate_evidence.get("failure_classes") or []]
        if candidate_observed
        else []
    )
    candidate_row_sha = (
        str(candidate_row.get("sha256") or "").strip().casefold() if candidate_observed else ""
    )
    observation_only = (
        str(disposition.get("nextAction") or "").strip() == "observation_only_historical_asset"
    )

    if args.brain_llm_called == "true":
        brain_called = True
    elif args.brain_llm_called == "false":
        brain_called = False
    elif gate:
        brain_called = bool(gate.get("brainLlmCalled"))
    else:
        brain_called = bool(disposition) and (
            disposition.get("brainLlmCalled") is True or int(disposition.get("brainGuidanceRows") or 0) > 0
        )

    proof_verified = candidate_proof.get("proofVerified") is True
    proof_reasons = [str(item) for item in candidate_proof.get("reasons") or []]
    if candidate_proof:
        proof_status = str(candidate_proof.get("status") or ("verified" if proof_verified else "not_verified"))
        proof_sha = str(candidate_proof.get("candidateSha256") or "")
        baseline_sha = str(candidate_proof.get("disabledBaselineSha256") or "")
    else:
        proof_status = (
            "not_applicable_transport"
            if transport
            else ("not_applicable_observation_only" if observation_only else "not_verified")
        )
        proof_sha = ""
        baseline_sha = ""
        if not transport and not observation_only:
            proof_reasons = ["candidate_proof_not_present"]

    candidate_sha = proof_sha or candidate_row_sha
    accepted = max(0, int(repair_report.get("accepted_repairs") or 0)) if repair_report else 0
    reasons: list[str] = []
    if transport:
        reasons.append("transport_inconclusive_deterministic_lane")
    elif observation_only:
        pass
    elif not candidate_proof:
        reasons.extend(proof_reasons)
    elif not proof_verified:
        reasons.extend(proof_reasons or ["candidate_proof_not_verified"])
    if not transport and not observation_only and candidate_observed:
        if candidate_health_status and candidate_health_status.casefold() != "healthy":
            reasons.append(f"candidate_health_{candidate_health_status.casefold()}")
        if candidate_streams_playable == 0:
            reasons.append("candidate_zero_playable_streams")
    reasons = list(dict.fromkeys(reasons))

    if transport:
        outcome = "transport_inconclusive"
    elif observation_only:
        outcome = "observation_only_historical_asset"
    elif proof_verified:
        outcome = "repaired_candidate_proof_verified"
    elif accepted > 0:
        outcome = "repair_accepted_proof_not_verified"
    elif brain_called:
        outcome = "brain_observed_no_accepted_repair"
    else:
        outcome = "observed_no_accepted_repair"

    payload = {
        "schemaVersion": 1,
        "authority": "disabled-recovery-outcome-proof-v1",
        "provider": str(args.provider).strip().lower().replace("_", "-"),
        "runId": str(args.run_id or ""),
        "sourceSha": str(args.source_sha or ""),
        "outcome": outcome,
        "transportInconclusive": transport,
        "observationOnly": observation_only,
        "brainLlmCalled": brain_called,
        "brainRequired": gate.get("brainRequired") if "brainRequired" in gate else (not transport),
        "nextAction": str(disposition.get("nextAction") or gate.get("nextAction") or ""),
        "repairRequired": disposition.get("repairRequired") if "repairRequired" in disposition else None,
        "acceptedRepairs": accepted,
        "healthObserved": bool(row),
        "healthStatus": health_status,
        "streamsPlayable": evidence.get("streams_playable"),
        "identityVerifiedStreams": evidence.get("identity_verified_streams"),
        "crossFixtureDuplicateDuration": disposition.get("crossFixtureDuplicateDuration"),
        "candidateHealthObserved": candidate_observed,
        "candidateHealthStatus": candidate_health_status,
        "candidateStreamsPlayable": candidate_streams_playable,
        "candidateIdentityVerifiedStreams": candidate_identity_verified,
        "candidateHealthFailures": candidate_health_failures,
        "candidateProofVerified": proof_verified,
        "candidateProofStatus": proof_status,
        "candidateProofReasons": proof_reasons,
        "candidateSha256": candidate_sha,
        "disabledBaselineSha256": baseline_sha,
        "reasons": reasons,
        "proofAuthority": False,
        "executionAuthority": False,
        "mutationAuthority": False,
        "publicationAuthority": False,
        "productionExecutionAllowed": False,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        "FIELD_DISABLED_RECOVERY_OUTCOME_PROOF "
        f"provider={payload['provider']} outcome={outcome} "
        f"candidate_health={candidate_health_status or 'unobserved'} "
        f"candidate_streams={candidate_streams_playable} "
        f"candidate_proof={str(proof_verified).lower()} "
        f"accepted_repairs={accepted} proof_authority=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
