#!/usr/bin/env python3
"""Real Brain cross-wave causal successor: executable planner, strict source proof.

Source-pinned synthetic network telemetry is NOT playback or a provider repair.
"""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import brain_repair_runtime as brain
import run_provider_brain_repair as repair

SOURCE = "search_contract_inference_v1"
SUCCESSOR = "external_player_script_request_bootstrap_v1"
PROVIDER = "controlled-family-representative"
HINT = {
    "profile": SUCCESSOR, "sourceProfile": SOURCE,
    "failureClass": "media_extraction_gap",
    "reason": "player_html_has_unfetched_same_origin_script_resources",
    "providerRequestCount": 336,
    "successfulProviderRequestCount": 308,
    "successfulPlayerResponseCount": 190,
    "providerRequestDelta": 288,
    "successfulProviderRequestDelta": 260,
    "successfulPlayerResponseDelta": 190,
    "fourXxCount": 28, "fourXxDelta": 28,
    "deepestStage": "player",
    "playerResponseKinds": ["html"],
    "playerScriptResourceCount": 256,
    "playerScriptResourceDelta": 256,
    "playerScriptResourceOrigins": ["same_origin", "cross_origin"],
    "externalScriptBootstrapRequestCount": 0,
    "proofAuthority": False, "publicationAuthority": False,
}
HISTORY = {
    "profile": SOURCE, "accepted": False, "explorationOnly": True,
    "parent_sha256": hashlib.sha256(b"// synthetic published parent\n").hexdigest(),
    "round": 1,
    "identity_contradictions_before": 0,
    "identity_contradictions_after": 0,
    "network_execution": {
        "deepestStage": "player",
        "successfulPlayerResponseCount": 190,
        "playerScriptResourceCount": 256,
        "playerScriptResourceLocations": ["src_attribute"],
        "playerScriptResourceOrigins": ["same_origin", "cross_origin"],
        "externalScriptBootstrapRequestCount": 0,
    },
    "network_execution_delta": {
        "successfulPlayerResponseDelta": 190,
        "playerScriptResourceDelta": 256,
    },
}
PARENT_BYTES = b"// synthetic published parent\n"
PARENT_DIGEST = hashlib.sha256(PARENT_BYTES).hexdigest()
PAYLOAD = b"// synthetic sandbox-only test parent\n"
DIGEST = hashlib.sha256(PAYLOAD).hexdigest()
DIAGNOSTICS = [
    {"provider": PROVIDER, "phase": "attempts", "status": "generated",
     "profile": SOURCE, "repairSha256": DIGEST, "parentSha256": PARENT_DIGEST, "round": 1},
    {"provider": PROVIDER, "phase": "exploration_progress",
     "profile": SOURCE, "repairSha256": DIGEST, "round": 1},
]

def seed(work: Path, *, history=HISTORY):
    stage = work / "wave1"
    relative = "providers/runtime-repairs/controlled.js"
    target = stage / relative
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(PAYLOAD)
    registry = stage / "candidates.json"
    repair.write(registry, {"candidates": [{
        "canonical_id": PROVIDER, "key": "published:" + PROVIDER,
        "metadata": {"baseUrl":"https://controlled-family-representative.example"},
        "local_path": relative, "sha256": DIGEST,
        "brain_exploration_parent": {"round": 1, "productionAccepted": False},
        "brain_exploration_history": [history],
    }]})
    captured = repair.capture_cross_wave_exploration_parents(
        stage, registry, {PROVIDER}, source_wave=1,
    )
    assert list(captured) == [PROVIDER]
    return captured

def planner(candidate, negative_memory=None, *, mode="deep", learning_preferred=""):
    payload = {
        "mode": mode,
        "explorationChain": True,
        "learningPreferredStrategy": learning_preferred,
        "learningPreferredFailureClass": (
            "media_extraction_gap" if learning_preferred else ""
        ),
        "policy": {
            "production": {
                "maxHypotheses": 3, "maxMutationsPerProvider": 2,
                "maxRepeatedSignature": 2, "maxGeneratedBytesPerProvider": 180000,
                "maxElapsedMsPerProvider": 45000,
            },
            "skillMaturity": {
                "trustedSuccesses": 3, "trustedProviders": 2,
                "minimumConfidence": 0.8,
            },
        },
        "negativeMemory": negative_memory or [], "learnedSkills": {}, "llmGuidance": [],
        "items": [{
            "key": "published:" + PROVIDER, "candidate": candidate,
            "result": {
                "status": "no_streams", "evidence": {"streams_returned": 0},
                "tests": [{
                    "fixture": {"category": "movie"},
                    "failure_class": "content_lookup_completed_no_streams",
                    "network_observations": [
                        {"stage": "search", "status": 200, "infrastructure": False},
                    ],
                }],
            },
            "state": {},
        }],
    }
    out = subprocess.run(
        ["node", str(ROOT / "engine_v2/scripts/plan-repairs.mjs")],
        cwd=ROOT, input=json.dumps(payload), text=True, capture_output=True,
        timeout=30, check=False,
    )
    assert out.returncode == 0, (out.returncode, out.stderr[:1500])
    return json.loads(out.stdout)["plans"]["published:" + PROVIDER]

with tempfile.TemporaryDirectory() as tmp:
    captured = seed(Path(tmp))
    from fast_child_observation_context import safe_observation_recipes
    source_template = {
        "route": "/search?q={query}", "role": "search", "method": "GET",
        "bodyKind": "none", "body": {}, "headerNames": [], "response": "html-or-text",
        "semanticType": "movie", "streamProof": False, "requiredBindings": [],
        "executable": True, "source": "current-observation",
        "origin": "https://controlled-family-representative.example",
    }
    from fast_child_observation_context import safe_source_generation_plan
    assert safe_observation_recipes([source_template]) == [source_template]
    original_plan = {
        "providerId": PROVIDER, "parentArtifactSha256": PARENT_DIGEST,
        "action": "probe-targeted-repair", "allowedProfiles": [SOURCE],
        "failureClass": "chain_terminal_gap", "experimentVariant": 2,
        "experimentGeneration": 3, "targetCategories": ["movie"],
        "negativeMemoryMatches": 1, "llmAdvisorApplied": False,
        "postExhaustionStrategyProfile": SOURCE, "historicalStrategyProfile": "",
    }
    frozen_plan = safe_source_generation_plan(
        original_plan, provider=PROVIDER, parent_sha=PARENT_DIGEST, profile=SOURCE,
    )
    assert frozen_plan and frozen_plan["experimentVariant"] == 2, frozen_plan
    assert frozen_plan["postExhaustionStrategyProfile"] == SOURCE
    event = captured[PROVIDER]["candidate"]["brain_exploration_history"][0]
    event["source_generation_plan"] = frozen_plan
    event["source_observed_request_recipes"] = [source_template]
    # Deep round 2 changes the live plan/recipes, even when its generated
    # variant is rejected. The executed event is the single source authority.
    captured[PROVIDER]["candidate"]["brain_repair_plan"] = {
        **original_plan, "parentArtifactSha256": DIGEST,
        "experimentVariant": 4, "experimentGeneration": 8,
    }
    captured[PROVIDER]["candidate"]["brain_observed_request_recipes"] = [
        {**source_template, "route": "/different?q={query}"}
    ]
    assert safe_source_generation_plan(
        captured[PROVIDER]["candidate"]["brain_repair_plan"],
        provider=PROVIDER, parent_sha=PARENT_DIGEST, profile=SOURCE,
    ) == {}
    assert safe_source_generation_plan(
        {**original_plan, "targetCategories": ["movie", "movie"]},
        provider=PROVIDER, parent_sha=PARENT_DIGEST, profile=SOURCE,
    ) == {}
    assert safe_source_generation_plan(
        {**original_plan, "llmAdvisorApplied": True},
        provider=PROVIDER, parent_sha=PARENT_DIGEST, profile=SOURCE,
    ) == {}
    # A generated and executed script successor which fails without causal
    # progression must not be reattached in wave 4 of the same campaign.
    script_attempts = [
        {"provider": PROVIDER, "profile": SUCCESSOR, "phase": "attempts",
         "status": "generated", "repairSha256": DIGEST, "round": 1},
        {"provider": PROVIDER, "profile": SUCCESSOR, "phase": "rejected",
         "status": "no_streams", "repairSha256": DIGEST, "round": 1},
    ]
    failed = repair.executed_nonprogress_script_followups(
        {"attemptDiagnostics": script_attempts}
    )
    assert failed == {PROVIDER}
    assert repair.executed_nonprogress_script_followups(
        {"attemptDiagnostics": script_attempts[1:]}
    ) == set(), "unexecuted hints cannot exhaust"
    assert repair.executed_nonprogress_script_followups(
        {"attemptDiagnostics": script_attempts + [
            {**script_attempts[1], "phase": "exploration_progress"}
        ]}
    ) == set(), "novel causal evidence must permit replanning"
    assert repair.executed_nonprogress_script_followups(
        {"attemptDiagnostics": [
            {**script_attempts[0], "repairSha256": "bad"},
            script_attempts[1],
        ]}
    ) == set(), "missing exact bytes cannot exhaust"
    blocked_hint = copy.deepcopy(HINT)
    assert repair.attach_cross_wave_player_script_followups(
        captured, DIAGNOSTICS, {PROVIDER: blocked_hint},
        previously_failed_script_followups=failed,
    ) == [], "duplicate same-run no-gain script successor"
    assert blocked_hint == HINT, "suppression must not transfer authority"
    attached = repair.attach_cross_wave_player_script_followups(
        captured, DIAGNOSTICS, {PROVIDER: HINT},
    )
    assert attached == [PROVIDER], attached
    assert HINT.get("sourceObservedRequestRecipes") == [source_template]
    assert HINT["sourceParentSha256"] == PARENT_DIGEST
    assert HINT["sourceChildSha256"] == DIGEST
    assert HINT["sourceFailureClass"] == "chain_terminal_gap"
    assert HINT["sourceExperimentVariant"] == 2
    assert HINT["sourceExperimentGeneration"] == 3
    assert HINT["sourceTargetCategories"] == ["movie"]
    assert HINT["sourceNegativeMemoryMatches"] == 1
    assert HINT["sourcePostExhaustionStrategyProfile"] == SOURCE
    from brain_causal_followup import sanitize_followup_metadata
    assert sanitize_followup_metadata(HINT)["sourcePostExhaustionStrategyProfile"] == SOURCE
    # Inline-only exact child: generated/executed parent provenance is mandatory.
    inline_captured = seed(Path(tmp) / "inline-import")
    inline_event=inline_captured[PROVIDER]["candidate"]["brain_exploration_history"][0]
    inline_event["network_execution"]["playerScriptResourceLocations"]=["inline_import"]
    inline_event["source_generation_plan"]=frozen_plan
    inline_event["source_observed_request_recipes"]=[source_template]
    inline_hint=copy.deepcopy(HINT)
    imported=repair.attach_cross_wave_player_script_followups(
        inline_captured, DIAGNOSTICS, {PROVIDER:inline_hint},
    )
    assert imported == [PROVIDER], imported
    assert inline_hint["sourceChildSha256"]==DIGEST
    assert inline_hint["proofAuthority"] is False and inline_hint["publicationAuthority"] is False
    stage2 = Path(tmp) / "wave2"
    published = b"// published, not playable\n"
    relative = "providers/controlled.js"
    path = stage2 / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(published)
    registry = stage2 / "candidates.json"
    repair.write(registry, {"candidates": [{
        "canonical_id": PROVIDER, "key": "published:" + PROVIDER,
        "local_path": relative, "sha256": hashlib.sha256(published).hexdigest(),
    }]})
    applied = repair.apply_cross_wave_exploration_parents(
        stage2, registry, captured, [PROVIDER], target_wave=2,
    )
    assert applied == [PROVIDER]
    staged = repair.load(registry, {})["candidates"][0]
    from_brain = brain._planner_candidate(staged)
    causal = from_brain.get("crossWaveCausalSuccessor")
    assert causal is not None, from_brain
    assert causal["sourceChildSha256"] == DIGEST
    assert causal["proofAuthority"] is False
    assert causal["publicationAuthority"] is False
    assert "http" not in repr(causal).lower()
    plan = planner(from_brain)
    assert plan["crossWaveCausalReady"] is True, plan
    assert plan["crossWaveCausalSelected"] is True, plan
    assert plan["postExhaustionStrategyProfile"] == SUCCESSOR, plan
    assert plan["postExhaustionSourceFailureClass"] == "media_extraction_gap", plan
    assert SUCCESSOR in plan["allowedProfiles"], plan
    assert plan["action"] == "probe-targeted-repair"
    assert plan["parentAuthority"] == "sandbox-cross-wave-nonpublishable"
    assert plan["experimentVariant"] < 4, "must run before base exhaustion"
    snapshot = brain._plan_snapshot(plan)
    assert snapshot["crossWaveCausalSelected"] is True, snapshot
    assert snapshot["crossWaveCausalProfile"] == SUCCESSOR, snapshot
    assert snapshot["postExhaustionSourceFailureClass"] == "media_extraction_gap", snapshot
    assert snapshot["postExhaustionStrategyProfile"] == SUCCESSOR, snapshot
    # The runtime generator must retain the actual player-owning resolver,
    # rather than returning a script extractor that never reaches the player.
    generator_source = (ROOT / "scripts/adaptive_runtime/runtime_repair.py").read_text(
        encoding="utf-8"
    )
    assert 'brain_plan.get("crossWaveCausalSelected") is True' in generator_source
    assert 'brain_plan.get("crossWaveCausalProfile") or ""' in generator_source
    assert "external_player_followup" in generator_source
    from adaptive_runtime import runtime_repair as runtime
    controlled_origin = "https://controlled-family-representative.example"
    runtime_candidate = {
        "canonical_id": PROVIDER,
        "metadata": {
            "name": "Controlled",
            "url": controlled_origin,
            "supportedTypes": ["movie"],
        },
        "brain_repair_plan": snapshot,
        "brain_current_structure_evidence": {
            "proofAuthority": False,
            "executionAuthority": False,
            "originHost": controlled_origin,
            "routes": [
                {"path": "/search", "role": "search"},
                {"path": "/episode/{id}", "role": "episode"},
                {"path": "/detail/{id}", "role": "detail"},
                {"path": "/source/{id}", "role": "source"},
                {"path": "/player/{id}", "role": "player"},
            ],
        },
    }
    options = runtime._adaptive_runtime_options(runtime_candidate, {})
    assert isinstance(options, dict), options
    assert options["new_strategy_id"] == SUCCESSOR, options
    assert options["base_url"] == controlled_origin, options
    assert options["route_prior_counts"]["currentStructureRoutes"] >= 5, options
    assert len(options["search_paths"]) > 0, options
    assert len(options["direct_paths"]) > 0, options
    assert plan.get("publicationAllowed") is not True

    # A truly executed negative of the exact script implementation may
    # select a different installed executor. The generic fallback must not be
    # mislabeled as the script successor (or given script-specific provenance).
    script_executed_negative = {
        "providerId": PROVIDER, "parentArtifactSha256": DIGEST,
        "failureClass": "media_extraction_gap",
        "profile": SUCCESSOR, "executionObserved": True,
        "causalExerciseObserved": True, "lastOutcome": "rejected",
        "consecutiveFailures": 3, "failures": 3, "successes": 0,
    }
    negative_plan = planner(from_brain, [script_executed_negative])
    assert negative_plan["crossWaveCausalReady"] is True, negative_plan
    assert negative_plan["crossWaveCausalSelected"] is False, negative_plan
    assert negative_plan["crossWaveCausalProfile"] == "", negative_plan
    assert negative_plan["crossWaveCausalFallbackSelected"] is True, negative_plan
    assert negative_plan["crossWaveCausalFallbackProfile"] == "document_request_contract_mining_v2", negative_plan
    assert negative_plan["postExhaustionStrategyProfile"] == "document_request_contract_mining_v2", negative_plan
    # Current census/search family must not erase a true executed media
    # negative when Learning follows the exact same provider/parent bytes.
    negative_learning = planner(
        from_brain, [script_executed_negative],
        mode="learning", learning_preferred=SUCCESSOR,
    )
    assert negative_learning["learningPreferredSelected"] is False, negative_learning
    assert negative_learning["learningPreferredFallbackSelected"] is True, negative_learning
    assert negative_learning["learningPreferredFallbackProfile"] == "document_request_contract_mining_v2", negative_learning
    assert negative_learning["postExhaustionStrategyProfile"] == "document_request_contract_mining_v2", negative_learning

    # A different real handoff starts BEFORE fetching external player scripts.
    # After an exact executed bootstrap negative, the next fallback MUST NOT
    # jump to response continuation without a source-executed script fetch.
    # This reproduces the Cinemabz/Kidraz misselection seen in real Learning.
    document_negative = {
        **script_executed_negative,
        "profile": "document_request_contract_mining_v2",
    }
    missing_script_plan = planner(
        from_brain, [script_executed_negative, document_negative],
        mode="learning", learning_preferred=SUCCESSOR,
    )
    assert missing_script_plan["learningPreferredSelected"] is False, missing_script_plan
    assert missing_script_plan["postExhaustionStrategyProfile"] != "player_response_continuation_v1", missing_script_plan
    assert missing_script_plan["learningPreferredFallbackProfile"] != "player_response_continuation_v1", missing_script_plan
    # The explicitly chosen continuation after genuine bootstrap evidence is
    # a distinct handoff and remains selectable; do not globally ban the tool.
    continuation_plan = planner(
        from_brain, [], mode="learning",
        learning_preferred="player_response_continuation_v1",
    )
    assert continuation_plan["postExhaustionStrategyProfile"] == "player_response_continuation_v1", continuation_plan

    # A missing/tampered proof must fall back to ordinary Brain selection.
    invalid = copy.deepcopy(from_brain)
    invalid["crossWaveCausalSuccessor"]["sourceChildSha256"] = "0" * 64
    blocked = planner(invalid)
    assert blocked["crossWaveCausalReady"] is False, blocked
    assert blocked["crossWaveCausalSelected"] is False, blocked
    assert blocked["postExhaustionStrategyProfile"] != SUCCESSOR, blocked

    for altered_diagnostics, altered_hint, altered_history in [
        ([{**DIAGNOSTICS[0], "repairSha256": "0" * 64}, DIAGNOSTICS[1]], HINT, HISTORY),
        (DIAGNOSTICS, {**HINT, "playerScriptResourceCount": True}, HISTORY),
        (DIAGNOSTICS, {**HINT, "proofAuthority": True}, HISTORY),
        (DIAGNOSTICS, {**HINT, "publicationAuthority": True}, HISTORY),
        (DIAGNOSTICS, HINT, {**HISTORY, "identity_contradictions_after": 1}),
        # A stable nonzero contradiction is NOT safe merely because it did not increase.
        (DIAGNOSTICS, HINT, {**HISTORY, "identity_contradictions_before": 3, "identity_contradictions_after": 3}),
        # Even reduced-but-unresolved contradictions cannot certify identity safety.
        (DIAGNOSTICS, HINT, {**HISTORY, "identity_contradictions_before": 3, "identity_contradictions_after": 1}),
        # Parent authority comes from the executed exploration event,
        # not a stale or fabricated runtime_repair object on the child.
        (DIAGNOSTICS, HINT, {**HISTORY, "parent_sha256": "0" * 64}),
        (DIAGNOSTICS, HINT, {**HISTORY, "round": 2}),
        ([{**DIAGNOSTICS[0], "parentSha256": "0" * 64}, DIAGNOSTICS[1]], HINT, HISTORY),
    ]:
        other = seed(Path(tmp) / ("negative-" + str(len(str(altered_diagnostics)) + len(str(altered_hint)) + len(str(altered_history)))))
        other[PROVIDER]["candidate"]["brain_exploration_history"] = [altered_history]
        assert repair.attach_cross_wave_player_script_followups(
            other, altered_diagnostics, {PROVIDER: altered_hint},
        ) == [], "forged evidence must not authorize successor"

print(
    "FIELD_BRAIN_CROSS_WAVE_CAUSAL_EXECUTOR "
    "exact_generated_explored_child=true script_successor_selected_before_exhaustion=true "
    "wrong_child_and_unsafe_identity_rejected=true "
    "same_run_executed_no_gain_successor_suppressed=true "
    "publication_authority=false native_playback=false production_repairs=0"
)
