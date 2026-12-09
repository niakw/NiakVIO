#!/usr/bin/env python3
"""Import only new, executed negative experiments from an exact completed Fast run.

The caller must validate the GitHub source run/SHA, its ancestry, and unchanged
executable/provider bytes before calling this. This is negative memory only:
never provider code, a repaired state, or publication/playback authority.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from merge_stale_fast_repair_memory import NEGATIVE, key, merge_memory

SAFE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,95}$")
PRIVATE_MARKERS = ("http://", "https://", "authorization:", "cookie:", "token=")


def read(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected object")
    return value


def new_executed_negatives(
    baseline: dict[str, Any],
    artifact: dict[str, Any],
    selected: set[str],
) -> tuple[dict[str, Any], dict[str, int]]:
    if baseline.get("schemaVersion") != 1 or artifact.get("schemaVersion") != 1:
        raise ValueError("incompatible negative memory")
    old, latest = baseline.get("entries"), artifact.get("entries")
    if not isinstance(old, list) or not isinstance(latest, list):
        raise ValueError("memory entries must be arrays")
    previous = {key(row): row for row in old if isinstance(row, dict)}
    retained: dict[tuple[str, ...], dict[str, Any]] = {}
    counts = {"inspected": 0, "sourceNewExecuted": 0, "unsafeSkipped": 0}
    for row in latest:
        if not isinstance(row, dict):
            continue
        provider = str(row.get("providerId") or "").strip().casefold().replace("_", "-")
        if provider not in selected or not SAFE_ID.fullmatch(provider):
            continue
        counts["inspected"] += 1
        if (
            row.get("executionObserved") is not True
            or row.get("causalExerciseObserved") is False
            or row.get("lastOutcome") not in NEGATIVE
        ):
            continue
        original = previous.get(key(row))
        changed = original is None or any(
            int(row.get(field) or 0) > int(original.get(field) or 0)
            for field in ("failures", "consecutiveFailures", "progresses")
        ) or original.get("lastOutcome") != row.get("lastOutcome")
        if not changed:
            continue
        serialized = json.dumps(row, ensure_ascii=False).casefold()
        if any(marker in serialized for marker in PRIVATE_MARKERS):
            counts["unsafeSkipped"] += 1
            continue
        retained[key(row)] = row
    counts["sourceNewExecuted"] = len(retained)
    return {"schemaVersion": 1, "entries": list(retained.values())}, counts


def merge_completed_run(
    current: dict[str, Any],
    source_baseline: dict[str, Any],
    source_artifact: dict[str, Any],
    summary: dict[str, Any],
    census: dict[str, Any],
    *,
    run_id: str,
) -> tuple[dict[str, Any], dict[str, int]]:
    if str(summary.get("repairRunId") or "") != str(run_id):
        raise ValueError("run summary must match verified GitHub source run")
    selected = {
        str(provider).strip().casefold().replace("_", "-")
        for provider in summary.get("selectedProviders") or []
    }
    if not selected or len(selected) > 10 or any(not SAFE_ID.fullmatch(p) for p in selected):
        raise ValueError("invalid bounded Fast Repair source selection")
    eligible = {
        str(provider).strip().casefold().replace("_", "-")
        for provider in census.get("repairQueue") or []
    } & selected
    delta, observed = new_executed_negatives(source_baseline, source_artifact, eligible)
    merged, applied = merge_memory(current, delta, eligible)
    return merged, {**observed, **applied, "selected": len(selected), "eligible": len(eligible)}


def main() -> int:
    parser = argparse.ArgumentParser()
    for flag in ("current", "source-baseline", "source-artifact", "summary", "census"):
        parser.add_argument("--" + flag, type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    args = parser.parse_args()
    current = read(args.current)
    merged, counts = merge_completed_run(
        current, read(args.source_baseline), read(args.source_artifact),
        read(args.summary), read(args.census), run_id=args.run_id,
    )
    if merged != current:
        args.current.write_text(
            json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print(
        "FIELD_FAST_COMPLETED_EXPERIMENT_IMPORT "
        + " ".join(f"{name}={value}" for name, value in counts.items())
        + " publication_authority=false replay_authority=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
