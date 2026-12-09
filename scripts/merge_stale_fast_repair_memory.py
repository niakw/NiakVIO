#!/usr/bin/env python3
"""Bridge executed negative Fast Brain experiments across safe stale SHA retries.

The previous run's GitHub artifact is a *prior*, never provider publication
authority. Workflow verifies same repository, run type, ancestry and identical
executable/provider bytes before invoking this script. Only negative,
execution-observed profiles are imported. No provider sources are touched.
"""
from __future__ import annotations

import argparse
import copy
import json
import sys
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))
from brain_negative_memory_retention import select_bounded_negative_memory

# Only retested child outcomes can cross a stale-SHA boundary. A non-publishable
# exploration progression is still an executed experiment below the strict
# playable gate, so carrying it forward prevents an exact causal strategy from
# being replayed after a safe requeue. It never grants success/publication.
# A profile unavailable before generation, or a not_generated attempt, did not
# cross the execution boundary and therefore stays excluded here.
NEGATIVE = {
    "rejected",
    "failed",
    "no_progress",
    "exploration_progress_nonpublishable",
}
POLICY_PATH = SCRIPTS.parent / "engine_v2" / "config" / "brain-policy.json"


def configured_memory_capacity() -> int:
    """Use the same bounded policy as production Brain negative-memory retention."""
    policy = json.loads(POLICY_PATH.read_text(encoding="utf-8"))
    production = policy.get("production") or {}
    memory_policy = production.get("negativeExperimentMemory") or {}
    capacity = int(memory_policy.get("maxEntries") or 1000)
    if not 1 <= capacity <= 20000:
        raise ValueError("invalid configured Fast Brain negative-memory capacity")
    return capacity


def key(row: dict[str, Any]) -> tuple[str, ...]:
    return (
        str(row.get("providerId") or "").strip().casefold().replace("_", "-"),
        str(row.get("signature") or ""),
        str(row.get("profile") or ""),
        str(row.get("positiveProgramFingerprint") or "").casefold(),
        str(row.get("strategyImplementationFingerprint") or "").casefold(),
        str(row.get("llmAdvisorExperimentFingerprint") or "").casefold(),
        str(max(0, int(row.get("experimentVariant") or 0))),
        str(max(1, int(row.get("experimentGeneration") or 1))),
    )


def merge_memory(
    baseline: dict[str, Any],
    imported: dict[str, Any],
    eligible_providers: set[str],
    *,
    max_rows: int | None = None,
) -> tuple[dict[str, Any], dict[str, int]]:
    if baseline.get("schemaVersion") != 1 or imported.get("schemaVersion") != 1:
        raise ValueError("incompatible Fast Brain memory schema")
    original = baseline.get("entries")
    candidates = imported.get("entries")
    if not isinstance(original, list) or not isinstance(candidates, list):
        raise ValueError("Fast Brain memory entries must be lists")
    capacity = configured_memory_capacity() if max_rows is None else int(max_rows)
    if not 1 <= capacity <= 20000:
        raise ValueError("invalid Fast Brain negative-memory capacity")
    if len(original) > capacity or len(candidates) > capacity:
        raise ValueError("Fast Brain memory exceeds configured bounded schema")
    rows: dict[tuple[str, ...], dict[str, Any]] = {}
    for item in original:
        if isinstance(item, dict):
            identity = key(item)
            if all(identity[:3]):
                rows[identity] = copy.deepcopy(item)
    inspected = accepted = inserted = 0
    for item in candidates:
        if not isinstance(item, dict):
            continue
        inspected += 1
        identity = key(item)
        if (
            not all(identity[:3])
            or identity[0] not in eligible_providers
            or item.get("executionObserved") is not True
            or str(item.get("lastOutcome") or "") not in NEGATIVE
        ):
            continue
        before = rows.get(identity)
        if before is None:
            rows[identity] = copy.deepcopy(item)
            inserted += 1
        else:
            # Never override a current positive outcome with a stale negative.
            merged = copy.deepcopy(before)
            for counter in ("failures", "consecutiveFailures", "successes", "progresses"):
                # Missing optional counters are not evidence of a zero-valued
                # field. Adding progresses:0 on every reimport broke the
                # idempotent continuity contract for executed negatives.
                if counter not in before and counter not in item:
                    continue
                merged[counter] = max(
                    0, int(before.get(counter) or 0), int(item.get(counter) or 0)
                )
            # Current accepted provenance must not inherit stale consecutive
            # failures: the Brain treats any positive consecutiveFailures as
            # an active negative veto even when lastOutcome stays accepted.
            if str(before.get("lastOutcome") or "") in {"accepted", "validated", "success"}:
                merged["consecutiveFailures"] = 0
            if str(before.get("lastOutcome") or "") in NEGATIVE:
                if int(item.get("failures") or 0) >= int(before.get("failures") or 0):
                    merged["lastOutcome"] = item.get("lastOutcome")
                    merged["lastReason"] = item.get("lastReason")
                    merged["executionObserved"] = True
            rows[identity] = merged
        accepted += 1
    # Match production's fair per-provider retention; a hot provider must not
    # evict the only current negative evidence for an underrepresented one.
    out = {
        "schemaVersion": 1,
        "entries": select_bounded_negative_memory(
            list(rows.values()), limit=capacity, minimum_per_provider=12
        ),
    }
    return out, {"inspected": inspected, "accepted": accepted, "inserted": inserted}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--current", type=Path, required=True)
    ap.add_argument("--prior", type=Path, required=True)
    ap.add_argument("--census", type=Path, required=True)
    args = ap.parse_args()
    current = json.loads(args.current.read_text(encoding="utf-8"))
    prior = json.loads(args.prior.read_text(encoding="utf-8"))
    census = json.loads(args.census.read_text(encoding="utf-8"))
    queue = {
        str(p).strip().casefold().replace("_", "-")
        for p in (census.get("repairQueue") or [])
    }
    if not queue:
        raise ValueError("cannot replay stale experience without current repairQueue")
    merged, report = merge_memory(current, prior, queue)
    args.current.write_text(
        json.dumps(merged, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(
        "FIELD_BRAIN_FAST_STALE_NEGATIVE_PRIORS "
        f"inspected={report['inspected']} accepted={report['accepted']} "
        f"inserted={report['inserted']} rows={len(merged['entries'])} "
        "publicationAuthority=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
