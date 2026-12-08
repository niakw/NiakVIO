#!/usr/bin/env python3
"""Executable bytes do not become negative memory until their Bloc is exercised."""
from __future__ import annotations

import json
import sys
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
print(
    "FIELD_BRAIN_DOCUMENT_MINER_CAUSAL_STAGE "
    "pre_player_extra_requests=3 debited_failures=0 "
    "player_reached_extra_requests=6 debited_failures=1 "
    "native_playback=false production_repairs=0"
)

print("planner_negative_memory_causal_bridge=true")
