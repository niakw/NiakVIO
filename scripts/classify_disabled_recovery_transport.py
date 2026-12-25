#!/usr/bin/env python3
"""Classify transport-inconclusive disabled recovery before any Brain call.

This is a deterministic evidence lane. When the disabled-byte observation is
transport-inconclusive, no Brain LLM, reconstruction, Learning repair, or
candidate mutation may run. The workflow keeps only observation, deterministic
classification/replay disposition, non-publishing proof, and artifact upload.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from classify_disabled_recovery_disposition import classify
from disabled_recovery_integrity_rules import (
    canon,
    matching_health_rows,
    transport_inconclusive,
)


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected JSON object")
    return value


def write_json(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def classify_transport_gate(
    health: dict[str, Any],
    provider: str,
    *,
    residential_transport_active: bool = False,
) -> tuple[dict[str, Any], dict[str, Any] | None]:
    provider = canon(provider)
    rows = matching_health_rows(health, provider)
    if not rows:
        raise RuntimeError(f"{provider}: disabled recovery health row missing")
    transport_blocked = transport_inconclusive(rows)
    statuses = sorted({
        str(row.get("status") or "").strip().casefold()
        for row in rows
        if str(row.get("status") or "").strip()
    })
    failures: set[str] = set()
    for row in rows:
        evidence = row.get("evidence") if isinstance(row.get("evidence"), dict) else {}
        for value in evidence.get("failure_classes") or []:
            key = canon(value)
            if key:
                failures.add(key)
    gate: dict[str, Any] = {
        "schemaVersion": 1,
        "provider": provider,
        "transportInconclusive": transport_blocked,
        "observedStatuses": statuses,
        "failureClasses": sorted(failures),
        "brainRequired": not transport_blocked,
        "brainLlmCalled": False,
        "repairAllowed": not transport_blocked,
        "repairSkipped": transport_blocked,
        "nextAction": (
            "transport_inconclusive_replay"
            if transport_blocked
            else "brain_recovery_required"
        ),
        "deterministicTransportLane": transport_blocked,
        "providerMutationAttempted": False,
        "proofAuthority": False,
        "directMutationAuthority": False,
        "publicationAuthority": False,
    }
    disposition: dict[str, Any] | None = None
    if transport_blocked:
        empty_guidance = {
            "rows": [],
            "publicationAuthority": False,
            "directMutationAuthority": False,
        }
        disposition = classify(
            health,
            empty_guidance,
            provider,
            residential_transport_active=residential_transport_active,
            candidate_sha="",
        )
        if disposition.get("nextAction") != "transport_inconclusive_replay":
            raise RuntimeError(
                f"{provider}: transport gate disposition disagrees with transport classification"
            )
        disposition = {
            **disposition,
            "deterministicTransportLane": True,
            "brainLlmCalled": False,
            "repairSkipped": True,
        }
    return gate, disposition


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--health", type=Path, required=True)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--disposition-output", type=Path, default=None)
    parser.add_argument("--github-output", type=Path, default=None)
    args = parser.parse_args()

    residential = os.environ.get("NIAKVIO_DISABLED_RECOVERY_RESIDENTIAL", "0") == "1"
    health = load(args.health)
    gate, disposition = classify_transport_gate(
        health,
        args.provider,
        residential_transport_active=residential,
    )
    write_json(args.output, gate)
    if disposition is not None and args.disposition_output is not None:
        write_json(args.disposition_output, disposition)
    if args.github_output is not None:
        with args.github_output.open("a", encoding="utf-8") as handle:
            handle.write(
                f"transport_inconclusive={str(gate['transportInconclusive']).lower()}\n"
            )
            handle.write(f"brain_required={str(gate['brainRequired']).lower()}\n")
            handle.write(f"transport_statuses={','.join(gate['observedStatuses']) or 'none'}\n")
    print(
        "FIELD_DISABLED_RECOVERY_TRANSPORT_GATE",
        f"provider={gate['provider']}",
        f"transport_inconclusive={str(gate['transportInconclusive']).lower()}",
        f"brain_required={str(gate['brainRequired']).lower()}",
        f"brain_llm_called=false",
        f"repair_skipped={str(gate['repairSkipped']).lower()}",
        f"statuses={','.join(gate['observedStatuses']) or 'none'}",
        f"failures={','.join(gate['failureClasses']) or 'none'}",
        f"next_action={gate['nextAction']}",
        "provider_mutation_attempted=false proof_authority=false publication=false",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
