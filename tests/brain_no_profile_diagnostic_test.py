#!/usr/bin/env python3
"""Zero-generation rounds must expose their real reason.

Covers the identity-lane gap where a healthy provider has at least one
unverified playable stream next to a verified one, and the diagnostic row
written when no runtime profile matches.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(1, str(ROOT / "scripts" / "adaptive_runtime"))

import adaptive_runtime.runtime_repair as adaptive  # noqa: E402
import deep_repair_loop as deep_loop  # noqa: E402


def load_queue():
    spec = importlib.util.spec_from_file_location(
        "brain_no_profile_queue", ROOT / "scripts" / "run_brain_learning_queue.py"
    )
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


identity_gap = {
    "status": "healthy",
    "evidence": {
        "streams_returned": 2,
        "streams_playable": 2,
        "identity_verified_streams": 1,
        "identity_unverified_streams": 1,
        "identity_contradiction_count": 0,
        "duration_identity_mismatch_count": 0,
    },
}
assert adaptive._adaptive_failure(identity_gap) is True
assert adaptive._adaptive_failure({
    **identity_gap,
    "evidence": {
        **identity_gap["evidence"],
        "identity_contradiction_count": 1,
    },
}) is False
assert adaptive._adaptive_failure({
    "status": "healthy",
    "evidence": {"streams_returned": 1, "streams_playable": 1},
}) is False

candidate = {
    "key": "published:wookafr",
    "sha256": "a" * 64,
    "brain_repair_plan": {
        "providerId": "wookafr",
        "failureClass": "playback_context_gap",
        "action": "probe-targeted-repair",
        "allowedProfiles": ["adaptive_runtime_recovery"],
    },
    "brain_runtime_layer_exhaustion": {
        "reason": "adaptive_successor_layer_budget_exhausted",
    },
}
diagnostic = deep_loop.no_matching_profile_diagnostic(
    "published:wookafr", candidate, identity_gap, []
)
assert diagnostic["parent_key"] == "published:wookafr"
assert diagnostic["status"] == "no_matching_profile", diagnostic
assert diagnostic["reason"] == "no_matching_runtime_profiles", diagnostic
assert diagnostic["matching_profile_count"] == 0
assert diagnostic["baseline_streams_playable"] == 2
assert diagnostic["brain_plan"]["failureClass"] == "playback_context_gap"
assert diagnostic["runtime_layer_exhaustion"]["reason"] == (
    "adaptive_successor_layer_budget_exhausted"
)

queue = load_queue()
plan = {
    "providerId": "wookafr",
    "failureClass": "playback_context_gap",
    "signature": "signature",
    "experimentVariant": 1,
    "experimentGeneration": 1,
    "allowedProfiles": ["adaptive_runtime_recovery"],
}
repair = {
    "report": {"rounds": [{"attempts": [diagnostic], "accepted": [], "rejected": []}]},
    "attemptedProfiles": [],
    "attemptedMethods": [],
}
entries = queue.phase_experiment_entries(
    "wookafr", plan, repair, {"status": "not_executed_no_mutation"}
)
assert entries, entries
assert entries[0]["lastOutcome"] == "profile_unavailable", entries[0]
assert entries[0]["lastReason"] == "no_matching_runtime_profiles", entries[0]

legacy_repair = {
    "report": {"rounds": [{"attempts": [], "accepted": [], "rejected": []}]},
    "attemptedProfiles": [],
    "attemptedMethods": [],
}
legacy_entries = queue.phase_experiment_entries(
    "wookafr", plan, legacy_repair, {"status": "not_executed_no_mutation"}
)
assert legacy_entries[0]["lastReason"] == "planned_profile_not_applicable_to_current_bytes"

loop_source = (ROOT / "scripts" / "deep_repair_loop.py").read_text(encoding="utf-8")
profiles_line = loop_source.index("profiles = matching_profiles(candidate, result, source_text, config)")
no_profiles_line = loop_source.index("if not profiles:", profiles_line)
for_profile_line = loop_source.index("for profile_name in profiles:", profiles_line)
assert no_profiles_line < for_profile_line, "empty-profile diagnostic must run before generation"

print("Brain no-profile diagnostic contract passed")
