#!/usr/bin/env python3
"""Write a non-learning observation-only disposition for historical assets.

This lane is used for archived historical disabled assets when the workflow
runs in explicit observation-only mode. It records measured health without
authorizing reconstruction, Brain LLM guidance, Learning repair, mutation or
publication. Transport-inconclusive health stays on the deterministic
transport lane and is refused here.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from disabled_recovery_integrity_rules import (
    canon,
    cross_fixture_duplicate_duration,
    declared_lanes,
    identity_verified_lanes,
    matching_health_rows,
    transport_inconclusive,
)

AUTHORITY_KEYS = {
    "proofauthority",
    "directmutationauthority",
    "mutationauthority",
    "publicationauthority",
    "executionauthority",
    "providermutationattempted",
    "productionexecutionallowed",
    "productionwritesallowed",
    "publicationallowed",
}


def load_health(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"{path}: invalid health JSON") from exc
    if not isinstance(value, dict):
        raise RuntimeError(f"{path}: health must be a JSON object")
    refuse_authority(value, "health-results.json")
    return value


def refuse_authority(value: Any, label: str) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = "".join(ch for ch in str(key).casefold() if ch.isalnum())
            if normalized in AUTHORITY_KEYS and item is True:
                raise RuntimeError(f"{label}: unsafe authority flag {key}=true")
            refuse_authority(item, label)
    elif isinstance(value, list):
        for item in value:
            refuse_authority(item, label)


def build_disposition(
    health: dict[str, Any],
    provider: str,
    *,
    residential_transport_active: bool = False,
) -> dict[str, Any]:
    refuse_authority(health, "health-results.json")
    provider = canon(provider)
    rows = matching_health_rows(health, provider)
    if not rows:
        raise RuntimeError(f"{provider}: disabled recovery health row missing")
    if transport_inconclusive(rows):
        raise RuntimeError(
            f"{provider}: transport-inconclusive health requires the transport gate"
        )
    statuses = {
        str(row.get("status") or "").strip().casefold()
        for row in rows
        if str(row.get("status") or "").strip()
    }
    declared = declared_lanes(rows)
    verified = identity_verified_lanes(rows)
    missing = sorted(declared - verified)
    aggregate_healthy = any(status == "healthy" for status in statuses)
    payload_conflict = cross_fixture_duplicate_duration(rows)
    terminal_identity_complete = bool(
        declared
        and aggregate_healthy
        and not missing
        and not payload_conflict
    )
    health_shas = sorted({
        str(row.get("sha256") or "").strip().casefold()
        for row in rows
        if str(row.get("sha256") or "").strip()
    })
    return {
        "schemaVersion": 2,
        "provider": provider,
        "brainGuidanceRows": 0,
        "brainAbstained": True,
        "aggregateHealthHealthy": aggregate_healthy,
        "currentDisabledHealthHealthy": terminal_identity_complete,
        "declaredLanes": sorted(declared),
        "identityVerifiedLanes": sorted(verified & declared),
        "missingIdentityVerifiedLanes": missing,
        "observedStatuses": sorted(statuses),
        "residentialTransportActive": bool(residential_transport_active),
        "transportInconclusive": False,
        "crossFixtureDuplicateDuration": payload_conflict,
        "baselineCandidateMismatch": False,
        "observedHealthSha256": health_shas[0] if health_shas else "",
        "learningCandidateSha256": "",
        "guidanceSuppressedByTransport": False,
        "guidanceSuppressedByPayloadConflict": False,
        "guidanceSuppressedByBaselineMismatch": False,
        "repairRequired": False,
        "publicationAuthority": False,
        "directMutationAuthority": False,
        "nextAction": "observation_only_historical_asset",
        "deterministicTransportLane": False,
        "brainLlmCalled": False,
        "repairSkipped": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", required=True)
    parser.add_argument("--health", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--residential-active", action="store_true")
    args = parser.parse_args()

    disposition = build_disposition(
        load_health(args.health),
        args.provider,
        residential_transport_active=args.residential_active,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(disposition, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(
        "FIELD_DISABLED_RECOVERY_OBSERVATION_ONLY",
        f"provider={disposition['provider']}",
        f"action={disposition['nextAction']}",
        f"aggregate_healthy={str(disposition['aggregateHealthHealthy']).lower()}",
        f"missing={','.join(disposition['missingIdentityVerifiedLanes']) or 'none'}",
        f"statuses={','.join(disposition['observedStatuses']) or 'none'}",
        "brain_llm_called=false",
        "repair_skipped=true",
        "provider_mutation_attempted=false proof_authority=false publication=false",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
