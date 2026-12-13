#!/usr/bin/env python3
"""Learning suppression must be scoped to the executable implementation."""
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_brain_learning_sandbox.py"
spec = importlib.util.spec_from_file_location("brain_learning_sandbox_fp", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

base = {
    "providerId": "representative",
    "providerVersion": "*",
    "signature": "media_extraction_gap",
    "profile": "document_request_contract_mining_v2",
    "successes": 0,
    "failures": 3,
    "consecutiveFailures": 3,
    "executionObserved": True,
    "lastOutcome": "rejected",
}
current = "b" * 64
legacy_candidate = {}

old_impl = {**base, "strategyImplementationFingerprint": "a" * 64}
assert mod._negative_failure_count(
    [old_impl],
    candidate=legacy_candidate,
    provider_id="representative",
    provider_version="*",
    signature="media_extraction_gap",
    profile=base["profile"],
    current_profile=base["profile"],
    current_fingerprint=current,
) == 0

same_impl = {**base, "strategyImplementationFingerprint": current}
assert mod._negative_failure_count(
    [same_impl],
    candidate=legacy_candidate,
    provider_id="representative",
    provider_version="*",
    signature="media_extraction_gap",
    profile=base["profile"],
    current_profile=base["profile"],
    current_fingerprint=current,
) == 3

legacy = {**base, "strategyImplementationFingerprint": ""}
assert mod._negative_failure_count(
    [legacy],
    candidate=legacy_candidate,
    provider_id="representative",
    provider_version="*",
    signature="media_extraction_gap",
    profile=base["profile"],
    current_profile=base["profile"],
    current_fingerprint=current,
) == 3

# Fingerprint freshness only relaxes the exact planner-selected Bloc. It must
# not erase negative memory for unrelated exploratory profiles.
other = {
    **base,
    "profile": "runtime_response_salvage_v1",
    "strategyImplementationFingerprint": "a" * 64,
}
assert mod._negative_failure_count(
    [other],
    candidate=legacy_candidate,
    provider_id="representative",
    provider_version="*",
    signature="media_extraction_gap",
    profile="runtime_response_salvage_v1",
    current_profile=base["profile"],
    current_fingerprint=current,
) == 3

exact_parent = {
    "learning_parent_authority": "published-exact-current-bytes",
    "learning_parent_published_sha256": "c" * 64,
    "sha256": "c" * 64,
}
# A legacy negative without parent-byte provenance cannot veto an exact current
# published parent. Same-parent evidence still suppresses normally.
assert mod._negative_failure_count(
    [same_impl],
    candidate=exact_parent,
    provider_id="representative",
    provider_version="*",
    signature="media_extraction_gap",
    profile=base["profile"],
    current_profile=base["profile"],
    current_fingerprint=current,
) == 0

wrong_parent = {
    **same_impl,
    "parentArtifactSha256": "d" * 64,
    "parentAuthority": "published-exact-current-bytes",
}
assert mod._negative_failure_count(
    [wrong_parent],
    candidate=exact_parent,
    provider_id="representative",
    provider_version="*",
    signature="media_extraction_gap",
    profile=base["profile"],
    current_profile=base["profile"],
    current_fingerprint=current,
) == 0

same_parent = {
    **same_impl,
    "parentArtifactSha256": "c" * 64,
    "parentAuthority": "published-exact-current-bytes",
}
assert mod._negative_failure_count(
    [same_parent],
    candidate=exact_parent,
    provider_id="representative",
    provider_version="*",
    signature="media_extraction_gap",
    profile=base["profile"],
    current_profile=base["profile"],
    current_fingerprint=current,
) == 3

# A sandbox with an executed but non-causal candidate must avoid another
# identical no-op on exactly the same published parent. This is NOT a
# strategy-negative or a suppression of a changed generated implementation.
noop = {
    **same_parent,
    "failures": 0,
    "consecutiveFailures": 0,
    "causalExerciseObserved": False,
    "lastOutcome": "executed_inconclusive",
    "lastExecutionEvidence": {"explorationReason": "exploration_request_amplification_without_frontier"},
    "networkExecutionSummary": {
        "deepestStage": "player",
        "successfulPlayerResponseCount": 7,
        "playerContinuationExternalUrlValueUnresolvedCount": 66,
        "playerContinuationExternalRowExecutedCount": 0,
        "playerContinuationRequestCount": 0,
    },
}
guard = mod._executed_noop_same_implementation
params = dict(
    candidate=exact_parent,
    provider_id="representative",
    provider_version="*",
    signature="media_extraction_gap",
    profile=base["profile"],
    current_profile=base["profile"],
    current_fingerprint=current,
)
assert guard([noop], **params) is True
assert guard([{**noop, "strategyImplementationFingerprint": "a" * 64}], **params) is False
assert guard([{**noop, "parentArtifactSha256": "d" * 64}], **params) is False
assert guard([{**noop, "causalExerciseObserved": True}], **params) is False
assert guard([{**noop, "executionObserved": False}], **params) is False
assert guard([{**noop, "lastOutcome": "profile_unavailable"}], **params) is False
assert guard([{**noop, "lastExecutionEvidence": {}}], **params) is False
assert guard([{**noop, "networkExecutionSummary": {"playerContinuationRequestCount": 1}}], **params) is False
assert guard([noop], **{**params, "current_fingerprint": "d" * 64}) is False
assert guard([noop], **{**params, "candidate": legacy_candidate}) is False
assert guard([noop], **{**params, "signature": "different-failure-family"}) is False


# Real 13 December Primewire Learning #49176667953: the Brain authorized
# retained_candidate_replay_v1 / player_media_extractor_v1, but the broad
# matcher proposed adaptive_runtime_recovery three times. The lower-level
# generator correctly failed brain_profile_contract_mismatch each time.
# An exploratory method must never be treated as authorized merely because
# its generic runtime pattern matches.
primewire_plan = {
    "action": "probe-targeted-repair",
    "providerId": "primewire",
    "allowedProfiles": [
        "player_media_extractor_v1",
        "retained_candidate_replay_v1",
    ],
}
routine, exploratory, refused = mod.planner_authorized_learning_profiles(
    primewire_plan,
    ["player_media_extractor_v1"],
    ["adaptive_runtime_recovery", "retained_candidate_replay_v1"],
)
assert routine == ["player_media_extractor_v1"], routine
assert exploratory == ["retained_candidate_replay_v1"], exploratory
assert refused == ["adaptive_runtime_recovery"], refused
assert "adaptive_runtime_recovery" not in set(routine + exploratory)

# Genuine sibling exploration is still possible when explicitly selected by
# the Brain; profile ordering, negative-memory suppression and the downstream
# generator's strict allowedProfiles contract are not bypassed.
for action in ("none", "collect-more-evidence", "deferred_retry", ""):
    r, b, rejected = mod.planner_authorized_learning_profiles(
        {**primewire_plan, "action": action},
        ["player_media_extractor_v1"],
        ["retained_candidate_replay_v1", "adaptive_runtime_recovery"],
    )
    assert r == b == [], (action, r, b)
    assert len(rejected) == 3, (action, rejected)
assert mod.planner_authorized_learning_profiles(
    {}, ["player_media_extractor_v1"], ["adaptive_runtime_recovery"]
) == ([], [], ["adaptive_runtime_recovery", "player_media_extractor_v1"])
assert mod.planner_authorized_learning_profiles(
    {**primewire_plan, "allowedProfiles": []},
    ["player_media_extractor_v1"], ["adaptive_runtime_recovery"]
) == ([], [], ["adaptive_runtime_recovery", "player_media_extractor_v1"])
for malformed in ("all", 4, True, None, {"adaptive_runtime_recovery": True}):
    r, b, _ = mod.planner_authorized_learning_profiles(
        {**primewire_plan, "allowedProfiles": malformed},
        ["player_media_extractor_v1"], ["adaptive_runtime_recovery"],
    )
    assert r == b == [], malformed
assert mod.planner_authorized_learning_profiles(
    {**primewire_plan, "allowedProfiles": ["adaptive_runtime_recovery"]},
    [], ["adaptive_runtime_recovery"],
) == ([], ["adaptive_runtime_recovery"], [])
assert mod.planner_authorized_learning_profiles(
    {**primewire_plan, "allowedProfiles": [
        "retained_candidate_replay_v1", "player_media_extractor_v1",
    ]},
    ["player_media_extractor_v1"],
    ["retained_candidate_replay_v1", "player_media_extractor_v1"],
) == (
    ["player_media_extractor_v1"],
    ["retained_candidate_replay_v1", "player_media_extractor_v1"],
    [],
)

print(
    "FIELD_BRAIN_LEARNING_IMPLEMENTATION_SUPPRESSION "
    "changed_impl_replay=true same_impl_blocked=true legacy_fail_closed=true"
)
