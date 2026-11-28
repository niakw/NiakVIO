#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANNER = ROOT / "engine_v2" / "scripts" / "plan-repairs.mjs"

spec = importlib.util.spec_from_file_location(
    "brain_cross_phase_runtime",
    ROOT / "scripts" / "brain_repair_runtime.py",
)
assert spec and spec.loader
brain = importlib.util.module_from_spec(spec)
spec.loader.exec_module(brain)

candidate = {
    "canonical_id": "cross-phase-demo",
    "censusPrior": {
        "status": "CHAIN REACHED",
        "dominantIssue": "provider_network_zero_result",
        "evidenceDepth": ["anime=chain_reached"],
    },
    "metadata": {"supportedTypes": ["anime"]},
}
result = {
    "status": "no_streams",
    "evidence": {"streams_playable": 0, "streams_returned": 0},
    "tests": [{
        "fixture": {"mediaType": "anime", "category": "anime", "title": "Synthetic"},
        "failure_class": "content_lookup_completed_no_streams",
        "status": "no_streams",
        "network_observations": [],
        "streams_playable": 0,
        "stream_count": 0,
    }],
}
policy = {
    "production": {
        "negativeExperimentMemory": {
            "rotateExperimentAfterFailures": 1,
            "maxVariantsPerSignature": 5,
            "finalVariantGeneration": 2,
            "maxLearningGenerationsPerSignature": 5,
        },
        "maxHypotheses": 3,
        "maxMutationsPerProvider": 2,
        "maxRepeatedSignature": 2,
        "maxGeneratedBytesPerProvider": 180000,
        "maxElapsedMsPerProvider": 45000,
    },
    "skillMaturity": {},
}

SIGNATURE = ""


def row(variant: int, generation: int = 1) -> dict:
    profile = "adaptive_runtime_recovery"
    if variant == 4 and generation >= 2:
        profile = "chain_terminal_extractor_v1" if generation == 2 else f"chain_terminal_extractor_v1_g{generation}"
    return {
        "providerId": "cross-phase-demo",
        "providerVersion": "*",
        "failureClass": "chain_terminal_gap",
        "signature": SIGNATURE,
        "profile": profile,
        "experimentVariant": variant,
        "experimentGeneration": generation,
        "failures": 1,
        "consecutiveFailures": 1,
        "successes": 0,
        # A production negative represents a child actually executed and
        # rejected by the strict media/identity gate, not a mere retry count.
        "executionObserved": True,
        "lastOutcome": "rejected",
        "lastReason": "required_category_playable_proof:anime",
    }

def plan(
    memory: list[dict],
    mode: str,
    *,
    item_candidate: dict | None = None,
    item_result: dict | None = None,
    extra: dict | None = None,
) -> dict:
    payload = {
        "mode": mode,
        "policy": policy,
        "learnedSkills": {},
        "historicalSolutions": [],
        "negativeMemory": memory,
        "items": [{
            "key": "published:cross-phase-demo",
            "candidate": item_candidate or candidate,
            "result": item_result or result,
            "state": {},
        }],
    }
    payload.update(extra or {})
    completed = subprocess.run(
        ["node", str(PLANNER)],
        cwd=ROOT,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        check=True,
        timeout=20,
    )
    return next(iter((json.loads(completed.stdout).get("plans") or {}).values()))

SIGNATURE = plan([], "learning")["signature"]
assert SIGNATURE

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    base = td / "production-memory.json"
    learning = td / "learning-memory.json"

    # Production knows the four generic variants plus the old generation-1
    # terminal slot. It must still consider generation 2 fresh.
    base.write_text(json.dumps({
        "schemaVersion": 1,
        "entries": [row(0), row(1), row(2), row(3), row(4, 1)],
    }), encoding="utf-8")

    # This is a genuine generation-only failure, not an executed child.
    # Learning rotates away from a failed generation, while production uses
    # only the five executed baseline variants and never borrows this result.
    generation_only = {
        **row(4, 2),
        "lastOutcome": "not_generated",
        "lastReason": "candidate_generation_failed",
        "executionObserved": False,
    }
    learning.write_text(json.dumps({
        "schemaVersion": 1,
        "publicationAllowed": False,
        "productionWritesAllowed": False,
        "experimentMemory": {
            "schemaVersion": 1,
            "entries": [generation_only],
        },
    }), encoding="utf-8")

    old_base = brain.REPAIR_MEMORY_PATH
    old_learning = brain.LEARNING_MEMORY_PATH
    old_mode = os.environ.get("NUVIO_BRAIN_PLANNER_MODE")
    brain.REPAIR_MEMORY_PATH = base
    brain.LEARNING_MEMORY_PATH = learning
    try:
        os.environ["NUVIO_BRAIN_PLANNER_MODE"] = "learning"
        learning_memory = brain.planner_negative_memory("learning")
        assert any(
            x["experimentVariant"] == 4 and x["experimentGeneration"] == 2
            for x in learning_memory
        ), learning_memory
        next_learning = plan(learning_memory, "learning")
        assert next_learning["experimentVariant"] == 4, next_learning
        assert next_learning["experimentGeneration"] == 3, next_learning
        assert next_learning["experimentExhausted"] is False, next_learning
        assert next_learning["allowedProfiles"] == ["chain_terminal_extractor_v1_g3"], next_learning

        # Regression: pre-exact-ledger Learning could pre-fail an evolved strategy
        # by persisting profile_unavailable before the strategy ever executed.
        # Missing executionObserved on that legacy row must therefore not consume
        # a post-g5 strategy slot.
        stale_post_g5 = {
            **row(4, 5),
            "profile": "terminal_transition_graph_v1",
            "lastOutcome": "profile_unavailable",
            "lastReason": "planned_profile_not_applicable_to_current_bytes",
        }
        learning.write_text(json.dumps({
            "schemaVersion": 1,
            "publicationAllowed": False,
            "productionWritesAllowed": False,
            "experimentMemory": {
                "schemaVersion": 1,
                "entries": [generation_only, stale_post_g5],
            },
        }), encoding="utf-8")
        migrated_memory = brain.planner_negative_memory("learning")
        assert not any(
            x.get("profile") == "terminal_transition_graph_v1"
            for x in migrated_memory
        ), migrated_memory

        # A genuinely executed child has a tested outcome. A contradictory
        # legacy profile_unavailable row with executionObserved=True remains
        # non-executed regardless of the old boolean.
        misleading_unavailable = {
            **stale_post_g5,
            "strategyImplementationFingerprint": "b" * 64,
            "executionObserved": True,
        }
        learning.write_text(json.dumps({
            "schemaVersion": 1,
            "publicationAllowed": False,
            "productionWritesAllowed": False,
            "experimentMemory": {
                "schemaVersion": 1,
                "entries": [generation_only, misleading_unavailable],
            },
        }), encoding="utf-8")
        invalid_memory = brain.planner_negative_memory("learning")
        assert not any(
            x.get("profile") == "terminal_transition_graph_v1"
            and x.get("executionObserved") is True
            for x in invalid_memory
        ), invalid_memory

        executed_post_g5 = {
            **stale_post_g5,
            "strategyImplementationFingerprint": "b" * 64,
            "executionObserved": True,
            "lastOutcome": "rejected",
            "lastReason": "required_category_playable_proof:anime",
        }
        learning.write_text(json.dumps({
            "schemaVersion": 1,
            "publicationAllowed": False,
            "productionWritesAllowed": False,
            "experimentMemory": {
                "schemaVersion": 1,
                "entries": [generation_only, executed_post_g5],
            },
        }), encoding="utf-8")
        executed_memory = brain.planner_negative_memory("learning")
        assert any(
            x.get("profile") == "terminal_transition_graph_v1"
            and x.get("strategyImplementationFingerprint") == "b" * 64
            and x.get("executionObserved") is True
            for x in executed_memory
        ), executed_memory

        os.environ["NUVIO_BRAIN_PLANNER_MODE"] = "repair"
        production_memory = brain.planner_negative_memory("repair")
        assert not any(
            x["experimentVariant"] == 4 and x["experimentGeneration"] == 2
            for x in production_memory
        ), production_memory
        next_production = plan(production_memory, "repair")
        assert next_production["experimentGeneration"] == 2, next_production
        assert next_production["experimentExhausted"] is False, next_production
    finally:
        brain.REPAIR_MEMORY_PATH = old_base
        brain.LEARNING_MEMORY_PATH = old_learning
        if old_mode is None:
            os.environ.pop("NUVIO_BRAIN_PLANNER_MODE", None)
        else:
            os.environ["NUVIO_BRAIN_PLANNER_MODE"] = old_mode

# Exact same-parent runtime evidence may refine the NEXT causal strategy without
# granting repair/publication authority.
identity_frontier = {
    "providerId": "cross-phase-demo",
    "providerVersion": "*",
    "failureClass": "transport_blocked",
    "signature": "historical-route-signature",
    "profile": "runtime_response_salvage_v1",
    "experimentVariant": 4,
    "experimentGeneration": 2,
    "failures": 1,
    "consecutiveFailures": 1,
    "successes": 0,
    "executionObserved": True,
    "lastOutcome": "rejected",
    "lastReason": "required_category_playable_proof:anime",
    "lastExecutionEvidence": {
        "streamsReturnedBefore": 0,
        "streamsReturnedAfter": 11,
        "streamsPlayableBefore": 0,
        "streamsPlayableAfter": 0,
        "identityContradictionsBefore": 0,
        "identityContradictionsAfter": 20,
        "explorationReason": "exploration_introduced_identity_contradiction",
    },
}
# Retention order is not chronological. A newer exact-implementation frontier
# must win even when an older/no-fingerprint row appears first.
older_identity_frontier = {
    **identity_frontier,
    "profile": "player_media_extractor_v1",
    "strategyImplementationFingerprint": "",
    "lastObservedRunId": 46180000000,
    "lastObservedAt": "2026-11-28T20:00:00+00:00",
    "lastExecutionEvidence": {
        **identity_frontier["lastExecutionEvidence"],
        "identityContradictionsAfter": 28,
    },
}
newer_identity_frontier = {
    **identity_frontier,
    "profile": "route_transition_graph_v2",
    "strategyImplementationFingerprint": "a" * 64,
    "lastObservedRunId": 46192936549,
    "lastObservedAt": "2026-11-28T21:50:32+00:00",
}
ranked_identity = plan([older_identity_frontier, newer_identity_frontier], "repair")
assert ranked_identity["executionOutcomeSourceProfile"] == "route_transition_graph_v2", ranked_identity
assert ranked_identity["executionOutcomeIdentityAfter"] == 20, ranked_identity

identity_plan = plan([identity_frontier], "repair")
assert identity_plan["derivedFailureClass"] == "chain_terminal_gap", identity_plan
assert identity_plan["failureClass"] == "content_identity_gap", identity_plan
assert identity_plan["executionOutcomeFailureApplied"] is True, identity_plan
assert identity_plan["executionOutcomeStreamsAfter"] == 11, identity_plan
assert identity_plan["executionOutcomeIdentityAfter"] == 20, identity_plan
assert identity_plan["executionOutcomePreferredSelected"] is True, identity_plan
assert identity_plan["postExhaustionStrategyProfile"] == "identity_alias_search_traversal_v1", identity_plan
assert identity_plan["allowedProfiles"][0] == "identity_alias_search_traversal_v1", identity_plan

# Once the preferred identity alias executor itself is executed-negative, retain
# the exact runtime identity frontier and rotate to the next causal identity
# strategy. Do not discard the selector's valid fallback and regress to generic
# adaptive runtime recovery.
identity_alias_failure = {
    "providerId": "cross-phase-demo",
    "providerVersion": "*",
    "failureClass": "content_identity_gap",
    "signature": identity_plan["signature"],
    "profile": "identity_alias_search_traversal_v1",
    "experimentVariant": 0,
    "experimentGeneration": 1,
    "failures": 1,
    "consecutiveFailures": 1,
    "successes": 0,
    "executionObserved": True,
    "lastOutcome": "rejected",
    "lastReason": "exploration_request_amplification_without_frontier",
}
identity_rotated = plan([identity_frontier, identity_alias_failure], "repair")
assert identity_rotated["executionOutcomeFailureApplied"] is True, identity_rotated
assert identity_rotated["executionOutcomePreferredSelected"] is False, identity_rotated
assert identity_rotated["executionOutcomeStrategySelected"] is True, identity_rotated
# runtime_response_salvage_v1 is the exact implementation that created the
# wrong-content streams in identity_frontier. Replaying it on the same parent
# would violate implementation-scoped negative memory. After the alias strategy
# also fails, rotate to a genuinely different content-identity mechanism.
assert identity_rotated["executionOutcomeStrategyProfile"] == "document_request_contract_mining_v1", identity_rotated
assert identity_rotated["postExhaustionStrategyProfile"] == "document_request_contract_mining_v1", identity_rotated
assert identity_rotated["allowedProfiles"][0] == "document_request_contract_mining_v1", identity_rotated

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    prod = td / "prod.json"
    learn = td / "learn.json"
    prod.write_text(json.dumps({"schemaVersion": 1, "entries": []}), encoding="utf-8")
    learn.write_text(json.dumps({
        "schemaVersion": 1,
        "publicationAllowed": False,
        "productionWritesAllowed": False,
        "experimentMemory": {"schemaVersion": 1, "entries": [identity_frontier]},
    }), encoding="utf-8")
    old_base = brain.REPAIR_MEMORY_PATH
    old_learning = brain.LEARNING_MEMORY_PATH
    old_mode = os.environ.get("NUVIO_BRAIN_PLANNER_MODE")
    brain.REPAIR_MEMORY_PATH = prod
    brain.LEARNING_MEMORY_PATH = learn
    try:
        os.environ["NUVIO_BRAIN_PLANNER_MODE"] = "learning"
        imported = brain.planner_negative_memory("learning")
        witness = next(x for x in imported if x.get("providerId") == "cross-phase-demo")
        assert witness["lastExecutionEvidence"]["streamsReturnedAfter"] == 11, witness
        assert witness["lastExecutionEvidence"]["identityContradictionsAfter"] == 20, witness
    finally:
        brain.REPAIR_MEMORY_PATH = old_base
        brain.LEARNING_MEMORY_PATH = old_learning
        if old_mode is None:
            os.environ.pop("NUVIO_BRAIN_PLANNER_MODE", None)
        else:
            os.environ["NUVIO_BRAIN_PLANNER_MODE"] = old_mode

# Exact causal Learning evidence from successful player-depth requests must not
# be reset to a fresh transport family merely because one later local probe is
# labelled blocked. This reproduces the Shuttletv 54/54 successful-request
# frontier: keep media-extraction ownership, but grant no proof/publication.
transport_candidate = {
    **candidate,
    "censusPrior": {},
}
transport_result = {
    "status": "blocked",
    "evidence": {"streams_playable": 0, "streams_returned": 0},
    "tests": [{
        "fixture": {"mediaType": "anime", "category": "anime", "title": "Synthetic"},
        "failure_class": "provider_http_blocked",
        "status": "blocked",
        "network_observations": [{"status": 403, "infrastructure": False}],
        "streams_playable": 0,
        "stream_count": 0,
    }],
}
causal_transport_plan = plan(
    [],
    "learning",
    item_candidate=transport_candidate,
    item_result=transport_result,
    extra={
        "learningCausalFailureClass": "media_extraction_gap",
        "learningPreferredStrategy": "media_response_shape_inference_v1",
        "learningPreferredFailureClass": "media_extraction_gap",
    },
)
assert causal_transport_plan["derivedFailureClass"] in {
    "provider_transport_gap", "transport_blocked"
}, causal_transport_plan
assert causal_transport_plan["learningCausalFailureApplied"] is True, causal_transport_plan
assert causal_transport_plan["failureClass"] == "media_extraction_gap", causal_transport_plan
assert causal_transport_plan["learningPreferredFailureClass"] == "media_extraction_gap", causal_transport_plan
assert causal_transport_plan["allowedProfiles"][0] == "media_response_shape_inference_v1", causal_transport_plan

deep_source = (ROOT / "scripts" / "deep_repair_loop.py").read_text(encoding="utf-8")
runtime_source = (ROOT / "scripts" / "brain_repair_runtime.py").read_text(encoding="utf-8")
planner_source = PLANNER.read_text(encoding="utf-8")
assert '"identity_contradictions_before": identity_contradiction_count(parent_result)' in deep_source
assert '"identity_contradictions_after": identity_contradiction_count(result_variant)' in deep_source
assert "persist_execution_frontier(mem, rejected)" in runtime_source
assert "executionOutcomeIdentityFrontier" in planner_source
assert 'evidence.forcedFailureClass = "content_identity_gap"' in planner_source

queue_source = (ROOT / "scripts" / "run_brain_learning_queue.py").read_text(encoding="utf-8")
lab_source = (ROOT / "engine_v2" / "scripts" / "learning-lab.mjs").read_text(encoding="utf-8")
assert 'env["NIAKVIO_BRAIN_LEARNING_MEMORY"] = str(previous_state_path)' in queue_source
assert "experimentVariant: nonNegative(raw.experimentVariant)" in lab_source
assert "experimentGeneration: Math.max(1, nonNegative(raw.experimentGeneration) || 1)" in lab_source
assert "`g${Math.max(1, nonNegative(row.experimentGeneration) || 1)}`" in lab_source
assert "`v${nonNegative(row.experimentVariant)}`" in lab_source

print("Brain cross-phase experiment-memory progression contract passed")
