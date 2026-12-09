#!/usr/bin/env python3
"""A completed ten-provider Fast run must persist only its new executed negatives."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from merge_completed_fast_repair_experiments import merge_completed_run, new_executed_negatives


def row(provider: str, *, failures=1, outcome="rejected", execution=True,
        causal=True, reason="required_category_playable_proof:tv"):
    return {
        "providerId": provider, "signature": "fixed-signature",
        "profile": "terminal_request_program_inference_v1",
        "experimentVariant": 4, "experimentGeneration": 2,
        "failureClass": "chain_terminal_gap", "lastOutcome": outcome,
        "lastReason": reason, "executionObserved": execution,
        "causalExerciseObserved": causal,
        "failures": failures, "consecutiveFailures": failures, "successes": 0,
    }


old = {"schemaVersion": 1, "entries": [row("alpha", failures=1), row("unchanged", failures=2)]}
actual = {"schemaVersion": 1, "entries": [
    row("alpha", failures=2), row("beta", failures=1),
    row("unchanged", failures=2),
    row("not-executed", execution=False),
    row("no-causal", causal=False),
    row("unsafe", reason="https://private.invalid/?token=hidden"),
    row("outside"), row("alpha", failures=1, outcome="accepted"),
]}
selection = {"alpha", "beta", "unchanged", "not-executed", "no-causal", "unsafe"}
delta, observed = new_executed_negatives(old, actual, selection)
assert {r["providerId"] for r in delta["entries"]} == {"alpha", "beta"}, observed
assert observed["unsafeSkipped"] == 1, observed

# A current positive must NEVER be downgraded by a historical rejection.
current_positive = row("alpha", failures=1, outcome="accepted")
current_positive["successes"] = 2
current_positive["consecutiveFailures"] = 0
current = {"schemaVersion": 1, "entries": [current_positive]}
summary = {
    "repairRunId": "48298024623",
    "selectedProviders": sorted(selection | {"not-on-census"}),
    "validatedProviders": [], "publicationAllowed": False,
}
census = {"repairQueue": sorted(selection | {"outside"})}
merged, counts = merge_completed_run(
    current, old, actual, summary, census, run_id="48298024623"
)
by_provider = {r["providerId"]: r for r in merged["entries"]}
assert set(by_provider) == {"alpha", "beta"}, (counts, by_provider)
assert by_provider["alpha"]["lastOutcome"] == "accepted", by_provider
assert by_provider["alpha"]["successes"] == 2, by_provider
assert by_provider["alpha"]["consecutiveFailures"] == 0, by_provider
assert by_provider["beta"]["lastOutcome"] == "rejected", by_provider
assert counts["accepted"] == 2 and counts["sourceNewExecuted"] == 2, counts
assert counts["selected"] == 7 and counts["eligible"] == 6, counts
assert not any("private.invalid" in json.dumps(r) for r in merged["entries"])
assert merged["schemaVersion"] == 1

# Only exact-run artifacts qualify; neither another run nor an unbounded
# provider list can become executable negative-memory authority.
try:
    merge_completed_run(current, old, actual, summary, census, run_id="another")
except ValueError:
    pass
else:
    raise AssertionError("wrong source run accepted")
try:
    merge_completed_run(
        current, old, actual, {**summary, "selectedProviders": [f"provider-{i}" for i in range(11)]},
        census, run_id="48298024623",
    )
except ValueError:
    pass
else:
    raise AssertionError("unbounded source selection accepted")

# Reimport is idempotent on membership/counters.
again, _counts = merge_completed_run(
    merged, old, actual, summary, census, run_id="48298024623"
)
assert again == merged, "identical source must not amplify memory"
print("FIELD_TEST_FAST_COMPLETED_MEMORY_PROOF selected=7 newly_executed=2 "
      "unexecuted_excluded=true noncausal_excluded=true unsafe_excluded=true "
      "current_positive_preserved=true idempotent=true publication=false")
