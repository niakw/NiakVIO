#!/usr/bin/env python3
"""A changed negative-memory file is not itself causal repair progress."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location(
    "family_frontier_guard", ROOT / "scripts/run_provider_brain_repair.py"
)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)
guard = module.repeated_wave_no_frontier

base = {
    "remaining_count": 5,
    "accepted_count": 0,
    "exploration_progress_count": 0,
    "advisor_rotation_pending": False,
    "observation_complete": True,
}
assert not guard(wave=1, **base), "first negative wave may motivate a new hypothesis"
assert guard(wave=2, **base), "second no-gain wave must stop profile replay"
assert guard(wave=3, **base)
assert not guard(
    wave=2, unvisited_provider_count=2, **base
), "a silent representative must not starve two untested siblings"
for variation in (
    {"remaining_count": 0},
    {"accepted_count": 1},
    {"exploration_progress_count": 1},
    {"advisor_rotation_pending": True},
    {"observation_complete": False},
):
    current = {**base, **variation}
    assert not guard(wave=2, **current), current

# The ordinary planner may still rotate a genuinely new executed hypothesis.
assert module.experiment_rotation_decision(
    accepted_count=0, remaining_count=5, wave=2,
    max_waves=6, memory_advanced=True,
) == "rotate"
print("Brain causal frontier no-gain rotation guard passed")

# No mutation, progress or counter change on one representative is NOT a
# verdict on sibling providers. Continue across the independent family frontier
# within the caller's strict wave cap; do not loop an exhausted single provider.
for wave in (1, 2):
    assert module.experiment_rotation_decision(
        accepted_count=0, remaining_count=3, wave=wave,
        max_waves=3, memory_advanced=False, unvisited_provider_count=2,
    ) == "rotate"
assert module.experiment_rotation_decision(
    accepted_count=0, remaining_count=3, wave=3,
    max_waves=3, memory_advanced=False, unvisited_provider_count=2,
) == "stalled"
assert module.experiment_rotation_decision(
    accepted_count=0, remaining_count=3, wave=1,
    max_waves=3, memory_advanced=False, unvisited_provider_count=0,
) == "stalled"
assert module.experiment_rotation_decision(
    accepted_count=1, remaining_count=2, wave=1,
    max_waves=3, memory_advanced=False, unvisited_provider_count=2,
) == "materialize"


# Real Fast #48353608684 completed ten provider executions but exhausted its
# wall-clock budget with six *processed* providers still in remainingProviders.
# The old orchestrator left those six Fast-owned and silently carried stale
# Learning receipts. A budget exit must preserve the causal handoff and
# distinguish genuinely unvisited providers from previously executed ones.
processed = {f"provider-{i}" for i in range(10)}
remaining = [f"provider-{i}" for i in (0, 2, 4, 6, 8, 9)]
pending, learning = module.budget_exhausted_learning_disposition(
    remaining, processed, set(), time_budget_exhausted=True,
)
assert pending == [], pending
assert learning == set(remaining), learning
assert len(processed) == 10 and len(learning) == 6

# A timeout in the middle of a different family never fabricates negative
# execution evidence against the unvisited siblings.
mixed = ["provider-0", "provider-1", "provider-11", "provider-12"]
pending, learning = module.budget_exhausted_learning_disposition(
    mixed, processed, {"provider-1"}, time_budget_exhausted=True,
)
assert pending == ["provider-1", "provider-11", "provider-12"], pending
assert learning == {"provider-0"}, learning
assert {"provider-11", "provider-12"}.isdisjoint(learning)
assert "provider-1" not in learning, "harness failures are not Learning mutations"

# No budget exit: ordinary waves keep their existing bounded rotation.
assert module.budget_exhausted_learning_disposition(
    remaining, processed, set(), time_budget_exhausted=False,
) == (remaining, set())

# Integrate the policy into the real final payload, not a dead helper.
orchestrator_source = (ROOT / "scripts/run_provider_brain_repair.py").read_text(
    encoding="utf-8"
)
assert orchestrator_source.count(
    "remaining, budget_learning_handoff = budget_exhausted_learning_disposition("
) == 1
assert '"budgetLearningHandoffProviders": sorted(budget_learning_handoff)' in orchestrator_source
assert "all_deferred.update(budget_learning_handoff)" in orchestrator_source
print("FIELD_BRAIN_BUDGET_LEARNING_HANDOFF processed_10=true "
      "unresolved_6_to_learning=true unvisited_never_falsely_failed=true "
      "harness_not_mutation=true no_unnecessary_fast_replay=true "
      "publication=false native_playback=false newly_certified_repairs=0")
