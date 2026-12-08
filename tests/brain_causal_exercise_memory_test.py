#!/usr/bin/env python3
"""Executable bytes do not become negative memory until their Bloc is exercised."""
from __future__ import annotations

import json
import sys
from tempfile import TemporaryDirectory
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import brain_repair_runtime as brain
import run_brain_learning_queue as queue

ZERO_NETWORK = {
    "schemaVersion": 1,
    "providerRequestCount": 0,
    "successfulProviderRequestCount": 0,
    "networkFailureCount": 0,
    "statusBuckets": {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0},
    "methods": [],
    "stages": [],
    "deepestStage": "none",
    "responseKinds": [],
    "proofAuthority": False,
    "publicationAuthority": False,
    "rawAddressRetained": False,
    "headersRetained": False,
    "bodyRetained": False,
}
ZERO_DELTA = {
    "schemaVersion": 1,
    "providerRequestDelta": 0,
    "successfulProviderRequestDelta": 0,
    "networkFailureDelta": 0,
    "statusBucketDelta": {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0},
    "newMethods": [],
    "newStages": [],
    "newResponseKinds": [],
    "parentDeepestStage": "none",
    "candidateDeepestStage": "none",
    "stageRankDelta": 0,
    "stageAdvanced": False,
    "proofAuthority": False,
    "publicationAuthority": False,
    "rawAddressRetained": False,
    "headersRetained": False,
    "bodyRetained": False,
}
REAL_DELTA = {
    **ZERO_DELTA,
    "providerRequestDelta": 6,
    "successfulProviderRequestDelta": 2,
    "networkFailureDelta": 0,
    "statusBucketDelta": {"2xx": 2, "3xx": 0, "4xx": 4, "5xx": 0, "network": 0},
    "newMethods": ["POST"],
    "newStages": ["episode"],
    "newResponseKinds": ["html"],
    "parentDeepestStage": "content_lookup",
    "candidateDeepestStage": "episode",
    "stageRankDelta": 1,
    "stageAdvanced": True,
}

REAL_NETWORK = {
    **ZERO_NETWORK,
    "providerRequestCount": 57,
    "successfulProviderRequestCount": 12,
    "networkFailureCount": 3,
    "statusBuckets": {"2xx": 12, "3xx": 0, "4xx": 42, "5xx": 0, "network": 3},
    "methods": ["GET", "POST"],
    "stages": ["content_lookup", "episode"],
    "deepestStage": "episode",
    "responseKinds": ["html"],
}

session = "provider_session_bootstrap_replay_v1"
v2 = "document_request_contract_mining_v2"
assert brain.strategy_causal_exercise_observed(session, ZERO_NETWORK, ZERO_DELTA) is False
assert brain.strategy_causal_exercise_observed(v2, REAL_NETWORK, ZERO_DELTA) is False
# An episode-level request delta did not reach the Fast-proven player.
assert brain.strategy_causal_exercise_observed(v2, REAL_NETWORK, REAL_DELTA) is False
PLAYER_NETWORK = {
    **REAL_NETWORK,
    "deepestStage": "player",
    "stages": ["content_lookup", "episode", "player"],
    "successfulPlayerResponseCount": 3,
    "playerResponseKinds": ["html"],
}
assert brain.strategy_causal_exercise_observed(v2, PLAYER_NETWORK, REAL_DELTA) is True
assert brain.strategy_causal_exercise_observed(v2, {
    **PLAYER_NETWORK, "successfulPlayerResponseCount": 0,
}, REAL_DELTA) is False
assert brain.strategy_causal_exercise_observed(v2, {
    **PLAYER_NETWORK, "successfulPlayerResponseCount": True,
}, REAL_DELTA) is None
assert brain.strategy_causal_exercise_observed(v2, {
    **PLAYER_NETWORK, "deepestStage": "invalid-stage",
}, REAL_DELTA) is None
assert brain.strategy_causal_exercise_observed(session, {}, {}) is None

# Boolean, fractional and nonnumeric network counts must not claim that a
# candidate actually exercised its causal mechanism. Missing/malformed
# telemetry is inconclusive, not positive execution evidence.
proof_fields = (
    ("catalogue_inline_token_resolver_v2", "providerRequestCount", False),
    ("document_request_contract_mining_v2", "providerRequestDelta", True),
    ("external_player_script_request_bootstrap_v1", "externalScriptBootstrapRequestCount", False),
    ("player_response_continuation_v1", "playerContinuationRequestCount", False),
)
for profile, field, is_delta in proof_fields:
    for malformed in (True, False, 2.5, "1.5", float("inf"), {}, []):
        summary = {field: malformed} if not is_delta else {}
        delta = {field: malformed} if is_delta else {}
        assert brain.strategy_causal_exercise_observed(
            profile, summary, delta
        ) is None,(profile, malformed)
    summary = {field: 2} if not is_delta else (
        PLAYER_NETWORK if profile == v2 else {}
    )
    delta = {field: 2} if is_delta else {}
    assert brain.strategy_causal_exercise_observed(profile, summary, delta) is True
assert brain.strategy_causal_exercise_observed(
    "player_response_continuation_v1",
    {"playerContinuationRequestCount": True,
     "playerContinuationExternalRowExecutedCount": 2},
) is True
assert brain.strategy_causal_exercise_observed(
    "player_response_continuation_v1",
    {"playerContinuationRequestCount": True,
     "playerContinuationExternalRowExecutedCount": 0},
) is None


plan = {
    "failureClass": "media_extraction_gap",
    "signature": "player-bootstrap",
    "allowedProfiles": [session],
    "experimentVariant": 4,
    "experimentGeneration": 5,
    "strategyImplementationFingerprint": "b" * 64,
}
repair = {
    "attemptedProfiles": [session],
    "report": {"rounds": [{
        "attempts": [{"profile": session, "status": "generated", "brain_plan": plan}],
        "accepted": [],
        "exploration_progress": [],
        "rejected": [{
            "profile": session,
            "brain_plan": plan,
            "reason": "safety_gate:no_playable_proof",
            "network_execution": ZERO_NETWORK,
            "network_execution_delta": ZERO_DELTA,
        }],
    }]},
}
rows = queue.phase_experiment_entries(
    "family-representative", plan, repair, {"status": "unresolved"}
)
assert len(rows) == 1, rows
row = rows[0]
assert row["executionObserved"] is True, row
assert row["causalExerciseObserved"] is False, row
assert row["lastOutcome"] == "executed_inconclusive", row
assert row["failures"] == 0, row
assert row["consecutiveFailures"] == 0, row

print(
    "FIELD_BRAIN_CAUSAL_EXERCISE "
    "bytes_executed=true capability_exercised=false negative_memory=false"
)

# The planner-facing memory bridge must preserve an explicit inconclusive
# causal-exercise verdict. Legacy rows without the field remain unknown/fail-
# closed instead of being rewritten as false.
original_repair_memory = brain.repair_memory
try:
    brain.repair_memory = lambda: {
        "entries": [
            {
                "providerId": "family-representative",
                "providerVersion": "*",
                "failureClass": "media_extraction_gap",
                "signature": "sig",
                "profile": v2,
                "strategyImplementationFingerprint": "d" * 64,
                "experimentVariant": 4,
                "experimentGeneration": 5,
                "failures": 0,
                "consecutiveFailures": 0,
                "successes": 0,
                "lastOutcome": "executed_inconclusive",
                "executionObserved": True,
                "causalExerciseObserved": False,
            },
            {
                "providerId": "legacy-representative",
                "providerVersion": "*",
                "failureClass": "media_extraction_gap",
                "signature": "legacy",
                "profile": v2,
                "strategyImplementationFingerprint": "e" * 64,
                "experimentVariant": 4,
                "experimentGeneration": 5,
                "failures": 1,
                "consecutiveFailures": 1,
                "successes": 0,
                "lastOutcome": "rejected",
                "executionObserved": True,
            },
        ]
    }
    planner_rows = brain.planner_negative_memory("learning")
    by_provider = {row["providerId"]: row for row in planner_rows}
    assert by_provider["family-representative"]["causalExerciseObserved"] is False
    assert by_provider["legacy-representative"]["causalExerciseObserved"] is None
finally:
    brain.repair_memory = original_repair_memory


# Real-family causal boundary: the 48030944265 Primewire document-v2
# mutation performed three additional requests but did NOT reacquire the
# player reached by the earlier exact generated Fast child. No failed
# document-extraction hypothesis may be recorded from this pre-player trial.
document_plan = {
    **plan,
    "allowedProfiles": [v2],
    "signature": "document-requests-after-player",
}
document_repair = {
    "attemptedProfiles": [v2],
    "report": {"rounds": [{
        "attempts": [{"profile": v2, "status": "generated",
                      "brain_plan": document_plan}],
        "accepted": [],
        "exploration_progress": [],
        "rejected": [{
            "profile": v2,
            "brain_plan": document_plan,
            "reason": "safety_gate:no_playable_proof",
            "network_execution": {
                **REAL_NETWORK, "providerRequestCount": 12,
                "successfulProviderRequestCount": 12,
                "successfulPlayerResponseCount": 0,
            },
            "network_execution_delta": {
                **REAL_DELTA, "providerRequestDelta": 3,
                "successfulProviderRequestDelta": 3,
            },
        }],
    }]},
}
missing_prerequisite = queue.phase_experiment_entries(
    "family-prime-representative", document_plan,
    document_repair, {"status": "unresolved"},
)
assert len(missing_prerequisite) == 1, missing_prerequisite
assert missing_prerequisite[0]["executionObserved"] is True
assert missing_prerequisite[0]["causalExerciseObserved"] is False
assert missing_prerequisite[0]["lastOutcome"] == "executed_inconclusive"
assert missing_prerequisite[0]["lastReason"] == "causal_capability_not_exercised"
assert missing_prerequisite[0]["failures"] == 0
assert missing_prerequisite[0]["consecutiveFailures"] == 0

# Only a newly executed miner that actually reaches a successful player
# response can accrue a genuine negative no-playable-proof experiment.
at_player = json.loads(json.dumps(document_repair))
at_player["report"]["rounds"][0]["rejected"][0]["network_execution"] = PLAYER_NETWORK
player_reached = queue.phase_experiment_entries(
    "family-prime-representative", document_plan,
    at_player, {"status": "unresolved"},
)
assert player_reached[0]["causalExerciseObserved"] is True
assert player_reached[0]["lastOutcome"] == "rejected"
assert player_reached[0]["failures"] == 1
# The real 2026-12-08 Corsflix and Primewire Learning memory also
# contained V1 media-extraction failures at content_lookup/episode only.
# V1 remains valid for generic search/chain discovery: the stricter player
# prerequisite applies ONLY to its media_extraction_gap invocation.
v1 = "document_request_contract_mining_v1"
assert brain.strategy_causal_exercise_observed(
    v1, REAL_NETWORK, REAL_DELTA, failure_class="media_extraction_gap"
) is False
assert brain.strategy_causal_exercise_observed(
    v1, PLAYER_NETWORK, REAL_DELTA, failure_class="media_extraction_gap"
) is True
assert brain.strategy_causal_exercise_observed(
    v1, REAL_NETWORK, REAL_DELTA, failure_class="search_gap"
) is True
assert brain.strategy_causal_exercise_observed(
    v1, REAL_NETWORK, REAL_DELTA, failure_class="chain_terminal_gap"
) is True
assert brain.strategy_causal_exercise_observed(
    v1, PLAYER_NETWORK, {**REAL_DELTA, "providerRequestDelta": True},
    failure_class="media_extraction_gap",
) is None

v1_plan = {**document_plan, "allowedProfiles": [v1]}
v1_repair = json.loads(json.dumps(document_repair))
v1_repair["attemptedProfiles"] = [v1]
v1_events = v1_repair["report"]["rounds"][0]
v1_events["attempts"][0]["profile"] = v1
v1_events["attempts"][0]["brain_plan"] = v1_plan
v1_events["rejected"][0]["profile"] = v1
v1_events["rejected"][0]["brain_plan"] = v1_plan
not_reached = queue.phase_experiment_entries(
    "family-prime-representative", v1_plan,
    v1_repair, {"status": "unresolved"},
)
assert len(not_reached) == 1, not_reached
assert not_reached[0]["executionObserved"] is True
assert not_reached[0]["causalExerciseObserved"] is False
assert not_reached[0]["lastOutcome"] == "executed_inconclusive"
assert not_reached[0]["failures"] == 0
v1_repair_at_player = json.loads(json.dumps(v1_repair))
v1_repair_at_player["report"]["rounds"][0]["rejected"][0][
    "network_execution"
] = PLAYER_NETWORK
genuine_failure = queue.phase_experiment_entries(
    "family-prime-representative", v1_plan,
    v1_repair_at_player, {"status": "unresolved"},
)
assert genuine_failure[0]["causalExerciseObserved"] is True
assert genuine_failure[0]["lastOutcome"] == "rejected"
assert genuine_failure[0]["failures"] == 1

legacy = {
    "providerId": "corsflix",
    "profile": v1,
    "failureClass": "media_extraction_gap",
    "lastOutcome": "rejected",
    "executionObserved": True,
    "causalExerciseObserved": True,
    "successes": 0,
    "failures": 1,
    "consecutiveFailures": 1,
    "networkExecutionSummary": {
        **REAL_NETWORK, "deepestStage": "content_lookup",
        "successfulPlayerResponseCount": 0,
    },
    "networkExecutionDelta": {**REAL_DELTA, "providerRequestDelta": 8},
}
projected = brain.reproject_legacy_document_player_evidence(legacy)
assert projected["historicalCausalReprojection"] is True
assert projected["causalExerciseObserved"] is False
assert projected["lastOutcome"] == "executed_inconclusive"
assert projected["failures"] == projected["consecutiveFailures"] == 0
assert legacy["lastOutcome"] == "rejected" and legacy["failures"] == 1
assert brain.reproject_legacy_document_player_evidence({
    **legacy, "failureClass": "search_gap",
}) == {**legacy, "failureClass": "search_gap"}
assert brain.reproject_legacy_document_player_evidence({
    **legacy, "networkExecutionSummary": PLAYER_NETWORK,
}) == {**legacy, "networkExecutionSummary": PLAYER_NETWORK}

print(
    "FIELD_BRAIN_DOCUMENT_V1_PLAYER_PREREQUISITE "
    "pre_player_debited=false actual_player_rejection_preserved=true "
    "search_chain_v1_unchanged=true historical_memory_unchanged=true"
)

print(
    "FIELD_BRAIN_DOCUMENT_MINER_CAUSAL_STAGE "
    "pre_player_extra_requests=3 debited_failures=0 "
    "player_reached_extra_requests=6 debited_failures=1 "
    "native_playback=false production_repairs=0"
)


# The published Learning archive retained several true/rejected document V2
# rows from real Primewire, but all showed episode stage, 0 player responses
# and +3 requests. Reproject those exact *causal facts* at the shared memory
# ingress, not by deleting or overwriting historical experiments.
old_bad = {
    "providerId": "primewire",
    "providerVersion": "*",
    "parentArtifactSha256": "a" * 64,
    "parentAuthority": "published-current",
    "failureClass": "media_extraction_gap",
    "signature": "source-player-document",
    "profile": v2,
    "experimentVariant": 4,
    "experimentGeneration": 2,
    "attempts": 1,
    "failures": 1,
    "consecutiveFailures": 1,
    "successes": 0,
    "progresses": 0,
    "executionObserved": True,
    "causalExerciseObserved": True,
    "lastOutcome": "rejected",
    "lastReason": "safety_gate:no_playable_proof",
    "lastObservedAt": "2026-12-08T10:11:41Z",
    "networkExecutionSummary": {
        "deepestStage": "episode",
        "successfulPlayerResponseCount": 0,
        "providerRequestCount": 12,
        "successfulProviderRequestCount": 12,
    },
    "networkExecutionDelta": {
        "providerRequestDelta": 3,
        "successfulProviderRequestDelta": 3,
    },
}
real_reprojected = brain.reproject_legacy_document_player_evidence(old_bad)
assert real_reprojected["historicalCausalReprojection"] is True
assert real_reprojected["lastOutcome"] == "executed_inconclusive"
assert real_reprojected["lastReason"] == "player_prerequisite_not_reacquired"
assert real_reprojected["executionObserved"] is True
assert real_reprojected["causalExerciseObserved"] is False
assert real_reprojected["failures"] == real_reprojected["consecutiveFailures"] == 0
assert old_bad["causalExerciseObserved"] is True
assert old_bad["failures"] == 1
for different in (
    {**old_bad, "profile": session},
    {**old_bad, "successes": 1},
    {**old_bad, "networkExecutionSummary": {
        **old_bad["networkExecutionSummary"], "deepestStage": "player",
        "successfulPlayerResponseCount": 1,
    }},
    {**old_bad, "networkExecutionSummary": {
        **old_bad["networkExecutionSummary"], "successfulPlayerResponseCount": True,
    }},
    {**old_bad, "networkExecutionDelta": {
        **old_bad["networkExecutionDelta"], "providerRequestDelta": True,
    }},
    {**old_bad, "networkExecutionSummary": {}},
    {**old_bad, "networkExecutionDelta": {}},
    {**old_bad, "lastOutcome": "accepted"},
    {**old_bad, "executionObserved": False},
):
    assert brain.reproject_legacy_document_player_evidence(different) == different

# Both production persisted rows and imported Learning rows undergo the
# projection after merge, so no old negative count can be reintroduced by
# max(failures) aggregation. The original source files are never mutated.
original_memory_path = brain.REPAIR_MEMORY_PATH
original_learning_path = brain.LEARNING_MEMORY_PATH
try:
    with TemporaryDirectory(prefix="brain-preplayer-reprojection-") as tmpdir:
        memory_path = Path(tmpdir) / "repair.json"
        learning_path = Path(tmpdir) / "learning.json"
        second = {**old_bad, "providerId": "family-learning-sibling"}
        valid_player = {
            **old_bad, "providerId": "document-reader-with-player",
            "networkExecutionSummary": {
                **old_bad["networkExecutionSummary"], "deepestStage": "player",
                "successfulPlayerResponseCount": 1,
            },
        }
        memory_path.write_text(json.dumps({
            "schemaVersion": 5, "entries": [old_bad, valid_player],
        }), encoding="utf-8")
        learning_path.write_text(json.dumps({
            "publicationAllowed": False,
            "productionWritesAllowed": False,
            "experimentMemory": {"entries": [second]},
        }), encoding="utf-8")
        original_source = memory_path.read_bytes()
        original_learning = learning_path.read_bytes()
        brain.REPAIR_MEMORY_PATH = memory_path
        brain.LEARNING_MEMORY_PATH = learning_path
        imported = brain.repair_memory()
        by_provider = {
            row["providerId"]: row for row in imported["entries"]
        }
        assert set(by_provider) == {
            "primewire", "family-learning-sibling",
            "document-reader-with-player",
        }, by_provider
        for provider in ("primewire", "family-learning-sibling"):
            row = by_provider[provider]
            assert row["historicalCausalReprojection"] is True, row
            assert row["causalExerciseObserved"] is False, row
            assert row["executionObserved"] is True, row
            assert row["lastOutcome"] == "executed_inconclusive", row
            assert row["failures"] == row["consecutiveFailures"] == 0, row
        retained = by_provider["document-reader-with-player"]
        assert retained["lastOutcome"] == "rejected", retained
        assert retained["failures"] == 1, retained
        projected_planner = brain.planner_negative_memory("learning")
        planner_lookup = {row["providerId"]: row for row in projected_planner}
        assert planner_lookup["primewire"]["causalExerciseObserved"] is False
        assert planner_lookup["primewire"]["lastOutcome"] == "executed_inconclusive"
        assert planner_lookup["primewire"]["failures"] == 0
        assert planner_lookup["family-learning-sibling"]["failures"] == 0
        assert planner_lookup["document-reader-with-player"]["failures"] == 1
        assert memory_path.read_bytes() == original_source
        assert learning_path.read_bytes() == original_learning
finally:
    brain.REPAIR_MEMORY_PATH = original_memory_path
    brain.LEARNING_MEMORY_PATH = original_learning_path
print(
    "FIELD_BRAIN_DOCUMENT_HISTORICAL_MEMORY_PROJECTION "
    "imported_pre_player=2 preserved_real_player_rejection=1 "
    "raw_history_unchanged=true native_playback=false production_repairs=0"
)

print("planner_negative_memory_causal_bridge=true")
