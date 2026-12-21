#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import os
import tempfile
import importlib.util
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PLANNER=ROOT/"engine_v2/scripts/plan-repairs.mjs"

planner_source=PLANNER.read_text(encoding="utf-8")
families_index=planner_source.index("const LLM_FAILURE_FAMILIES = Object.freeze({")
execution_index=planner_source.index("for (const rawItem of asArray(input.items))")
assert families_index < execution_index, (
    "LLM failure-family table must be initialized before top-level planner execution "
    "or every real item falls into planner_item_error via JavaScript TDZ"
)


candidate={
    "canonical_id":"synthetic-llm-advisor",
    "censusPrior":{
        "status":"ROUTE PROVEN",
        "dominantIssue":"provider_network_zero_result",
        "evidenceDepth":["movie=lookup_only"],
    },
    "metadata":{"supportedTypes":["movie"]},
}
result={
    "status":"no_streams",
    "evidence":{"streams_playable":0,"streams_returned":0},
    "tests":[{
        "fixture":{"mediaType":"movie","category":"movie","title":"Synthetic"},
        "failure_class":"content_lookup_completed_no_streams",
        "status":"no_streams",
        "network_observations":[],
        "streams_playable":0,
        "stream_count":0,
    }],
}
policy={
    "production":{
        "negativeExperimentMemory":{
            "rotateExperimentAfterFailures":1,
            "maxVariantsPerSignature":5,
            "finalVariantGeneration":2,
            "maxLearningGenerationsPerSignature":5,
        },
        "maxHypotheses":3,
        "maxMutationsPerProvider":2,
        "maxRepeatedSignature":2,
        "maxGeneratedBytesPerProvider":180000,
        "maxElapsedMsPerProvider":45000,
    },
    "skillMaturity":{},
}
guidance=[{
    "providerId":"synthetic-llm-advisor",
    "failureClass":"route_proven_gap",
    "targetLayer":"provider",
    "strategy":"search_detail_player_terminal_traversal",
    "profile":"proven_route_terminal_traversal_v1",
    "confidence":0.94,
    "priorOnly":True,
    "experiment":{"routePolicy":"owned_plus_peer_generic","recipePolicy":"current_plus_provider_peer","roleOrder":["search","detail","player","source","api"],"terminalOnly":False,"aliasSearch":True,"responseSalvage":False,"documentRequestMining":False,"sessionBootstrap":True,"maxDepth":5,"maxPages":24,"maxEmbeds":22,"maxRecipePasses":4},
    "experimentFingerprint":"a"*64,
}]

def plan(mode:str,memory:list[dict]|None=None,guidance_rows:list[dict]|None=None,exploration_chain:bool=False,causal_failure:str=""):
    payload={
        "mode":mode,
        "explorationChain":exploration_chain,
        "learningCausalFailureClass":causal_failure,
        "policy":policy,
        "learnedSkills":{},
        "historicalSolutions":[],
        "llmGuidance":guidance if guidance_rows is None else guidance_rows,
        "negativeMemory":memory or [],
        "items":[{
            "key":"published:synthetic-llm-advisor",
            "candidate":candidate,
            "result":result,
            "state":{},
        }],
    }
    completed=subprocess.run(
        ["node",str(PLANNER)],
        cwd=ROOT,input=json.dumps(payload),capture_output=True,text=True,check=True,timeout=20,
    )
    return next(iter((json.loads(completed.stdout).get("plans") or {}).values()))

learning=plan("learning")
assert learning["experimentVariant"]==0,learning
assert learning["llmAdvisorApplied"] is True,learning
assert learning["llmAdvisorStrategy"]=="search_detail_player_terminal_traversal",learning
assert learning["llmAdvisorProfile"]=="proven_route_terminal_traversal_v1",learning
assert learning["llmAdvisorConfidence"]==0.94,learning
assert learning["llmAdvisorFailureCompatibility"]=="exact",learning
assert learning["llmAdvisorSourceFailureClass"]=="route_proven_gap",learning
assert learning["llmAdvisorExperimentFingerprint"]=="a"*64,learning

# Exact deterministic meta-gap guidance must execute the exact experiment that
# Brain synthesized. Planner-side rebound/rotation is reserved for causal-class
# drift; otherwise the selected fingerprint would describe a different program
# from the one actually exercised.
import hashlib
exact_meta_experiment={
    "routePolicy":"owned_plus_peer_generic",
    "recipePolicy":"current_plus_provider_peer",
    "roleOrder":["search","detail","player","source","api"],
    "terminalOnly":False,
    "aliasSearch":True,
    "responseSalvage":False,
    "documentRequestMining":False,
    "sessionBootstrap":True,
    "maxDepth":5,
    "maxPages":24,
    "maxEmbeds":22,
    "maxRecipePasses":4,
}
exact_meta_fp=hashlib.sha256(
    json.dumps(exact_meta_experiment,ensure_ascii=True,sort_keys=True,separators=(",",":")).encode("ascii")
).hexdigest()
exact_meta_guidance=[{
    **guidance[0],
    "guidanceKind":"meta-gap-synthesis",
    "experiment":exact_meta_experiment,
    "experimentFingerprint":exact_meta_fp,
}]
# Meta-gap guidance is intentionally post-exhaustion authority. Exercise that
# boundary before asserting exact planner identity; never make synthesized
# guidance bypass the ordinary base-experiment budget.
exact_meta_exhausted_memory=[
    {
        "providerId":"synthetic-llm-advisor",
        "failureClass":"route_proven_gap",
        "experimentVariant":variant,
        "experimentGeneration":1,
        "profile":"adaptive_runtime_recovery",
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"executed_candidate_failed_validation",
    }
    for variant in range(4)
] + [
    {
        "providerId":"synthetic-llm-advisor",
        "failureClass":"route_proven_gap",
        "experimentVariant":4,
        "experimentGeneration":generation,
        "profile":(
            "proven_route_terminal_traversal_v1"
            if generation <= 2
            else f"proven_route_terminal_traversal_v1_g{generation}"
        ),
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"executed_candidate_failed_validation",
    }
    for generation in range(2, 6)
]
exact_meta=plan(
    "learning",
    memory=exact_meta_exhausted_memory,
    guidance_rows=exact_meta_guidance,
)
assert exact_meta["baseExperimentExhausted"] is True,exact_meta
assert exact_meta["llmAdvisorApplied"] is True,exact_meta
assert exact_meta["llmAdvisorFailureCompatibility"]=="exact",exact_meta
assert exact_meta["llmAdvisorExperiment"]==exact_meta_experiment,exact_meta
assert exact_meta["llmAdvisorExperimentFingerprint"]==exact_meta_fp,exact_meta
assert exact_meta["llmAdvisorMetaGapGeneration"]==0,exact_meta

assert learning["llmAdvisorExperiment"]["maxDepth"]==5,learning
assert learning["allowedProfiles"][0]=="proven_route_terminal_traversal_v1",learning

family_guidance=[{**guidance[0],"failureClass":"search_gap"}]
family=plan("repair",guidance_rows=family_guidance)
assert family["llmAdvisorApplied"] is True,family
assert family["llmAdvisorFailureCompatibility"]=="family",family
assert family["llmAdvisorSourceFailureClass"]=="search_gap",family
assert family["allowedProfiles"][0]=="proven_route_terminal_traversal_v1",family

incompatible_guidance=[{**guidance[0],"failureClass":"chain_terminal_gap"}]
incompatible=plan("repair",guidance_rows=incompatible_guidance)
assert incompatible["llmAdvisorApplied"] is False,incompatible
assert incompatible["llmAdvisorFailureCompatibility"]=="",incompatible

player_guidance=[{
    **guidance[0],
    "failureClass":"media_extraction_gap",
    "strategy":"extract_cross_origin_player_terminal_media",
    "profile":"player_media_extractor_v1",
    "experimentFingerprint":"c"*64,
    "experiment":{
        **guidance[0]["experiment"],
        "roleOrder":["player","source","api","episode","detail"],
        "terminalOnly":True,
        "maxDepth":4,
    },
}]
player_frontier=plan(
    "learning",
    guidance_rows=player_guidance,
    exploration_chain=True,
    causal_failure="media_extraction_gap",
)
assert player_frontier["derivedFailureClass"]=="route_proven_gap",player_frontier
assert player_frontier["learningCausalFailureRequested"]=="media_extraction_gap",player_frontier
assert player_frontier["learningCausalFailureApplied"] is True,player_frontier
assert player_frontier["failureClass"]=="media_extraction_gap",player_frontier
assert player_frontier["llmAdvisorApplied"] is True,player_frontier
assert player_frontier["llmAdvisorFailureCompatibility"]=="exact",player_frontier
assert player_frontier["llmAdvisorProfile"]=="player_media_extractor_v1",player_frontier
assert player_frontier["allowedProfiles"][0]=="player_media_extractor_v1",player_frontier

# Legacy profile-wide debt cannot suppress a new v2 experiment fingerprint.
legacy_debt=[{
    "providerId":"synthetic-llm-advisor",
    "failureClass":"route_proven_gap",
    "experimentVariant":4,
    "experimentGeneration":1,
    "profile":"proven_route_terminal_traversal_v1",
    "failures":1,
    "consecutiveFailures":1,
    "successes":0,
}]
legacy_fresh=plan("learning",legacy_debt)
assert legacy_fresh["llmAdvisorApplied"] is True,legacy_fresh
assert legacy_fresh["llmAdvisorExperimentFingerprint"]=="a"*64,legacy_fresh

# Only the exact executed experiment fingerprint blocks replay.
exact_debt=[{**legacy_debt[0],"llmAdvisorExperimentFingerprint":"a"*64}]
blocked=plan("learning",exact_debt)
assert blocked["llmAdvisorApplied"] is False,blocked
assert blocked["llmAdvisorProfile"]=="",blocked

# A different experiment in the same profile remains eligible.
different=[{**guidance[0],"experimentFingerprint":"b"*64,"experiment":{**guidance[0]["experiment"],"maxDepth":6}}]
fresh=plan("learning",exact_debt,different)
assert fresh["llmAdvisorApplied"] is True,fresh
assert fresh["llmAdvisorExperimentFingerprint"]=="b"*64,fresh

# Production Repair consumes the same sanitized advisor only as hypothesis
# ordering. Current-byte playback/identity gates remain the sole acceptance
# authority.
production=plan("repair")
assert production["llmAdvisorApplied"] is True,production
assert production["llmAdvisorRescue"] is False,production
assert production["llmAdvisorProfile"]=="proven_route_terminal_traversal_v1",production
assert production["allowedProfiles"][0]=="proven_route_terminal_traversal_v1",production

# If ordinary production variants are exhausted, a different advisor profile
# that has not itself failed gets one bounded rescue. Exact profile debt still
# blocks repetition on the next cycle.
exhausted_memory=[
    {
        "providerId":"synthetic-llm-advisor",
        "failureClass":"route_proven_gap",
        "experimentVariant":variant,
        # v4 is generation-aware; true exhaustion requires the configured
        # final generation, not only generation 1.
        "experimentGeneration":2 if variant==4 else 1,
        "profile":"proven_route_terminal_traversal_v1" if variant==4 else "adaptive_runtime_recovery",
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"executed_candidate_failed_validation",
    }
    for variant in range(5)
]
rescue_guidance=[{
    **guidance[0],
    "strategy":"discover-api-from-current-page-and-bundles",
    "profile":"search_contract_inference_v1",
}]
rescued=plan("repair",exhausted_memory,rescue_guidance)
assert rescued["baseExperimentExhausted"] is True,rescued
assert rescued["experimentExhausted"] is False,rescued
assert rescued["llmAdvisorApplied"] is True,rescued
assert rescued["llmAdvisorRescue"] is True,rescued
assert rescued["allowedProfiles"][0]=="search_contract_inference_v1",rescued
assert rescued["action"]=="probe-targeted-repair",rescued

rescue_failed=plan("repair",[
    *exhausted_memory,
    {
        "providerId":"synthetic-llm-advisor",
        "failureClass":"route_proven_gap",
        "experimentVariant":4,
        "experimentGeneration":2,
        "profile":"search_contract_inference_v1",
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"executed_candidate_failed_validation",
        "llmAdvisorExperimentFingerprint":"a"*64,
    },
],rescue_guidance)
assert rescue_failed["llmAdvisorApplied"] is False,rescue_failed
assert rescue_failed["experimentExhausted"] is True,rescue_failed

# Legacy executed negatives without trustworthy scoped provenance remain
# fail-closed. They block the historical profile IDs and move to the next Bloc.
legacy_runtime_negatives = [
    {
        "providerId": "synthetic-llm-advisor",
        "failureClass": "route_proven_gap",
        "experimentVariant": 4,
        "experimentGeneration": 2,
        "profile": profile,
        "strategyImplementationFingerprint": "",
        "failures": 1,
        "consecutiveFailures": 1,
        "successes": 0,
        "executionObserved": True,
        "lastOutcome": "rejected",
        "lastReason": "executed_candidate_failed_validation",
    }
    for profile in ("html_class_token_exact_v1", "route_transition_graph_v2")
]
legacy_blocked = plan("repair", [
    *exhausted_memory, *legacy_runtime_negatives,
], guidance_rows=[], exploration_chain=True)
assert legacy_blocked["postExhaustionStrategyProfile"] == "route_transition_graph_v3", legacy_blocked

# A valid different scoped fingerprint means the implementation itself changed.
# The older rejection remains historical evidence but cannot suppress the new
# route_transition_graph_v2 bytes.
scoped_old_impl = [
    {
        **row,
        "strategyImplementationFingerprint": "1" * 64,
    }
    for row in legacy_runtime_negatives
]
fresh_generated = plan("repair", [
    *exhausted_memory, *scoped_old_impl,
], guidance_rows=[], exploration_chain=True)
assert fresh_generated["postExhaustionStrategyProfile"] == "route_transition_graph_v2", fresh_generated
assert fresh_generated["strategyImplementationFingerprint"] != "1" * 64, fresh_generated

# After ordinary variants are exhausted, a fresh fingerprinted advisor
# experiment owns the next bounded attempt BEFORE generic coded post-exhaustion
# strategies. This is the causal Qwen -> execution bridge: a successful model
# call must not be silently replaced by another executor.
exploration_memory=list(exhausted_memory)
advisor_first=plan("repair",exploration_memory,rescue_guidance,True)
assert advisor_first["baseExperimentExhausted"] is True,advisor_first
assert advisor_first["strategyEscalated"] is False,advisor_first
assert advisor_first["postExhaustionStrategyProfile"]=="",advisor_first
assert advisor_first["llmAdvisorApplied"] is True,advisor_first
assert advisor_first["llmAdvisorRescue"] is False,advisor_first
assert advisor_first["llmAdvisorExplorationRescue"] is True,advisor_first
assert advisor_first["llmAdvisorProfile"]=="search_contract_inference_v1",advisor_first
assert advisor_first["llmAdvisorExperimentFingerprint"]=="a"*64,advisor_first
assert advisor_first["allowedProfiles"][0]=="search_contract_inference_v1",advisor_first
assert advisor_first["action"]=="probe-targeted-repair",advisor_first
assert advisor_first["exitReason"] is None,advisor_first
assert advisor_first["repairType"]=="synthesized_strategy",advisor_first
assert advisor_first["learningDisposition"]=="execute_learning_advisor_strategy",advisor_first

# Once the exact advisor fingerprint was genuinely executed/rejected, it is
# filtered and the deterministic post-exhaustion family becomes the fallback.
advisor_failed_memory=[
    *exploration_memory,
    {
        "providerId":"synthetic-llm-advisor",
        "failureClass":"route_proven_gap",
        "experimentVariant":4,
        "experimentGeneration":2,
        "profile":"search_contract_inference_v1",
        "llmAdvisorExperimentFingerprint":"a"*64,
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"executed_candidate_failed_validation",
    },
]
fallback_first=plan("repair",advisor_failed_memory,rescue_guidance,True)
assert fallback_first["llmAdvisorApplied"] is False,fallback_first
assert fallback_first["llmAdvisorExplorationRescue"] is False,fallback_first
assert fallback_first["strategyEscalated"] is True,fallback_first
assert fallback_first["postExhaustionStrategyProfile"],fallback_first

# The coded fallback family must still rotate deterministically and converge
# without replaying an exhausted implementation.
candidate_profiles=fallback_first["postExhaustionCandidateProfiles"]
assert isinstance(candidate_profiles,list) and 1<=len(candidate_profiles)<=64,candidate_profiles
assert len(set(candidate_profiles))==len(candidate_profiles),candidate_profiles
fallback_memory=list(advisor_failed_memory)
explored_profiles=set()
fallback_plan=fallback_first
for _attempt in range(len(candidate_profiles)+1):
    if not fallback_plan.get("strategyEscalated"):
        break
    profile=fallback_plan["postExhaustionStrategyProfile"]
    implementation_fp=fallback_plan["strategyImplementationFingerprint"]
    assert profile and implementation_fp,fallback_plan
    assert profile in candidate_profiles,("unexpected planner strategy",profile,candidate_profiles)
    assert profile not in explored_profiles,("replayed exhausted strategy",profile)
    explored_profiles.add(profile)
    fallback_memory.append({
        "providerId":"synthetic-llm-advisor",
        "failureClass":"route_proven_gap",
        "experimentVariant":4,
        "experimentGeneration":2,
        "profile":profile,
        "strategyImplementationFingerprint":implementation_fp,
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"synthetic_post_exhaustion_strategy_failed",
    })
    fallback_plan=plan("repair",fallback_memory,rescue_guidance,True)
else:
    raise AssertionError(("post-exhaustion strategies did not converge",fallback_plan))

assert len(explored_profiles)<=len(candidate_profiles)
assert fallback_plan["strategyEscalated"] is False,fallback_plan
assert fallback_plan["llmAdvisorApplied"] is False,fallback_plan
assert fallback_plan["llmAdvisorExplorationRescue"] is False,fallback_plan
assert fallback_plan["experimentExhausted"] is True,fallback_plan

brain=(ROOT/"scripts/brain_repair_runtime.py").read_text(encoding="utf-8")
overlay=(ROOT/"scripts/adaptive_runtime/brain_repair_runtime.py").read_text(encoding="utf-8")
assert '"llmGuidance": planner_llm_guidance()' in brain
# The Deep adapter must never maintain a second set of Brain context fields:
# its duplicated planner payload lost FORCE preference in actual run 42500072566.
assert overlay.count("_BASE._planner_base_payload(")==2,overlay
assert '"llmGuidance": _BASE.planner_llm_guidance()' not in overlay
assert '"historicalSolutions": _BASE.planner_historical_solutions()' not in overlay
assert 'def _planner_base_payload(' in brain
assert '"llmGuidance": planner_llm_guidance()' in brain
assert '"historicalSolutions": planner_historical_solutions()' in brain
assert "rawMutationContentRetained" in brain
assert "llmAdvisorExperimentFingerprint" in brain
assert "llmAdvisorExperiment" in brain

# Persistent Learning guidance is intentionally cross-run. When only neutral
# control/evidence files changed, Repair must re-scope it to the current SHA and
# treat it as meta-gap synthesis; provider-byte drift still suppresses that
# provider completely.
import importlib.util
runtime_spec=importlib.util.spec_from_file_location(
    "brain_runtime_persistent_guidance",
    ROOT/"scripts/brain_repair_runtime.py",
)
assert runtime_spec and runtime_spec.loader
runtime_mod=importlib.util.module_from_spec(runtime_spec)
runtime_spec.loader.exec_module(runtime_mod)
persistent_payload={
    "schemaVersion":2,
    "sourceSha":"1"*40,
    "brainLlmSha":"2"*40,
    "publicationAuthority":False,
    "directMutationAuthority":False,
    "proofAuthority":False,
    "rawMutationContentRetained":False,
    "minConfidence":0.8,
    "providerCount":1,
    "rows":guidance,
}
old_sha=os.environ.get("GITHUB_SHA")
old_chain=os.environ.get("NUVIO_BRAIN_EXPLORATION_CHAIN")
old_mode=os.environ.get("NUVIO_BRAIN_PLANNER_MODE")
try:
    os.environ["GITHUB_SHA"]="3"*40
    os.environ.pop("NUVIO_BRAIN_EXPLORATION_CHAIN",None)
    os.environ.pop("NUVIO_BRAIN_PLANNER_MODE",None)
    with tempfile.TemporaryDirectory(prefix="persistent-guidance-") as tmp:
        guidance_path=Path(tmp)/"guidance.json"
        guidance_path.write_text(json.dumps(persistent_payload),encoding="utf-8")
        runtime_mod.LLM_GUIDANCE_PATH=guidance_path
        runtime_mod._guidance_source_drift=lambda _root,_source,_current:(["MEMORY.md"],set())
        safe_rows=runtime_mod.planner_llm_guidance()
        safe=[row for row in safe_rows if row.get("providerId")=="synthetic-llm-advisor"]
        assert len(safe)==1,safe_rows
        assert safe[0]["guidanceKind"]=="persistent-learning",safe[0]
        runtime_mod._guidance_source_drift=lambda _root,_source,_current:([],{"synthetic-llm-advisor"})
        drifted_rows=runtime_mod.planner_llm_guidance()
        assert not any(row.get("providerId")=="synthetic-llm-advisor" for row in drifted_rows),drifted_rows
finally:
    if old_sha is None: os.environ.pop("GITHUB_SHA",None)
    else: os.environ["GITHUB_SHA"]=old_sha
    if old_chain is None: os.environ.pop("NUVIO_BRAIN_EXPLORATION_CHAIN",None)
    else: os.environ["NUVIO_BRAIN_EXPLORATION_CHAIN"]=old_chain
    if old_mode is None: os.environ.pop("NUVIO_BRAIN_PLANNER_MODE",None)
    else: os.environ["NUVIO_BRAIN_PLANNER_MODE"]=old_mode

# Persistent guidance intentionally stores a compact standard schema without
# guidanceKind. Deterministic Learning gap-fill strategies retain their
# semantics through their allowlisted meta-gap-* strategy name.
serialized_meta_payload={
    **persistent_payload,
    "sourceSha":"3"*40,
    "rows":[{
        **guidance[0],
        "strategy":"meta-gap-search-contract-fallback",
        "profile":"search_contract_inference_v1",
        "experimentFingerprint":"f"*64,
    }],
}
serialized_meta_rows=runtime_mod._validated_guidance_rows(
    serialized_meta_payload,
    current_sha="3"*40,
    require_exact_sha=True,
    guidance_kind="external-brain-llm",
)
assert len(serialized_meta_rows)==1,serialized_meta_rows
assert serialized_meta_rows[0]["guidanceKind"]=="meta-gap-synthesis",serialized_meta_rows
assert serialized_meta_rows[0]["profile"]=="search_contract_inference_v1",serialized_meta_rows

print("Brain LLM advisor execution contract passed")

# Meta-gap synthesis is the final bounded escape hatch in Learning after the
# ordinary experiment generations are exhausted and no coded post-exhaustion
# profile exists. It remains a prior: current-byte validation still decides.
meta_candidate={
    "canonical_id":"synthetic-meta-gap",
    "metadata":{"supportedTypes":["movie"]},
}
meta_result={
    "status":"runtime_error",
    "evidence":{"streams_playable":0,"streams_returned":0},
    "tests":[{
        "fixture":{"mediaType":"movie","category":"movie","title":"Synthetic"},
        "failure_class":"synthetic_novel_gap",
        "status":"runtime_error",
        "runtime_errors":["synthetic"],
        "network_observations":[],
        "streams_playable":0,
        "stream_count":0,
    }],
}
def meta_plan(memory):
    payload={
        "mode":"learning",
        "policy":policy,
        "learnedSkills":{},
        "historicalSolutions":[],
        "llmGuidance":[],
        "negativeMemory":memory,
        "items":[{
            "key":"published:synthetic-meta-gap",
            "candidate":meta_candidate,
            "result":meta_result,
            "state":{},
        }],
    }
    completed=subprocess.run(
        ["node",str(PLANNER)],
        cwd=ROOT,input=json.dumps(payload),capture_output=True,text=True,check=True,timeout=20,
    )
    return next(iter((json.loads(completed.stdout).get("plans") or {}).values()))

initial_meta=meta_plan([])
meta_signature=initial_meta["signature"]
meta_failure=initial_meta["failureClass"]
meta_guidance=[{
    "providerId":"synthetic-meta-gap",
    "failureClass":meta_failure,
    "targetLayer":"provider",
    "strategy":"meta-gap-runtime-composition",
    "profile":"search_contract_inference_v1",
    "confidence":0.86,
    "priorOnly":True,
    "experiment":{
        "routePolicy":"owned_plus_peer_generic",
        "recipePolicy":"current_plus_provider_peer",
        "roleOrder":["api","search","detail","player","source"],
        "terminalOnly":False,
        "aliasSearch":True,
        "responseSalvage":True,
        "documentRequestMining":True,
        "sessionBootstrap":False,
        "maxDepth":5,
        "maxPages":28,
        "maxEmbeds":20,
        "maxRecipePasses":5,
    },
    "experimentFingerprint":"c"*64,
    "guidanceKind":"meta-gap-synthesis",
}]
meta_memory=[
    {
        "providerId":"synthetic-meta-gap",
        "failureClass":meta_failure,
        "signature":meta_signature,
        "experimentVariant":variant,
        "experimentGeneration":1,
        "profile":"adaptive_runtime_recovery",
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"synthetic_exhaustion",
    }
    for variant in range(4)
]
meta_memory.extend([
    {
        "providerId":"synthetic-meta-gap",
        "failureClass":meta_failure,
        "signature":meta_signature,
        "experimentVariant":4,
        "experimentGeneration":generation,
        "profile":"adaptive_runtime_recovery",
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"synthetic_generation_exhaustion",
    }
    for generation in range(2,6)
])
meta_payload={
    "mode":"learning",
    "policy":policy,
    "learnedSkills":{},
    "historicalSolutions":[],
    "llmGuidance":meta_guidance,
    "negativeMemory":meta_memory,
    "items":[{
        "key":"published:synthetic-meta-gap",
        "candidate":meta_candidate,
        "result":meta_result,
        "state":{},
    }],
}
meta_completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,input=json.dumps(meta_payload),capture_output=True,text=True,check=True,timeout=20,
)
meta_final=next(iter((json.loads(meta_completed.stdout).get("plans") or {}).values()))
assert meta_final["baseExperimentExhausted"] is True,meta_final
assert meta_final["metaGapEscalated"] is True,meta_final
assert meta_final["repairType"]=="synthesized_strategy",meta_final
assert meta_final["learningDisposition"]=="execute_meta_gap_synthesized_strategy",meta_final
assert meta_final["action"]=="probe-targeted-repair",meta_final
assert meta_final["llmAdvisorApplied"] is True,meta_final
assert meta_final["llmAdvisorGuidanceKind"]=="meta-gap-synthesis",meta_final
assert meta_final["allowedProfiles"][0]=="search_contract_inference_v1",meta_final
assert meta_final["llmAdvisorProfile"]=="search_contract_inference_v1",meta_final
assert meta_final["llmAdvisorFailureCompatibility"]=="exact",meta_final
assert meta_final["llmAdvisorSourceFailureClass"]=="unknown_failure",meta_final


# Brain Repair exploration uses mode=repair plus explorationChain=true. It must
# receive the same post-exhaustion meta-gap escape hatch without turning the
# whole planner into Learning mode.
repair_explore_payload={**meta_payload,"mode":"repair","explorationChain":True}
repair_explore_completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,input=json.dumps(repair_explore_payload),capture_output=True,text=True,check=True,timeout=20,
)
repair_explore=next(iter((json.loads(repair_explore_completed.stdout).get("plans") or {}).values()))
assert repair_explore["baseExperimentExhausted"] is True,repair_explore
assert repair_explore["metaGapEscalated"] is True,repair_explore
assert repair_explore["repairType"]=="synthesized_strategy",repair_explore
assert repair_explore["action"]=="probe-targeted-repair",repair_explore
assert repair_explore["llmAdvisorGuidanceKind"]=="meta-gap-synthesis",repair_explore
assert repair_explore["allowedProfiles"][0]=="search_contract_inference_v1",repair_explore
assert repair_explore["llmAdvisorProfile"]=="search_contract_inference_v1",repair_explore
assert repair_explore["llmAdvisorFailureCompatibility"]=="exact",repair_explore

# Meta-gap guidance is also available to Brain Repair exploration, but it must
# never preempt ordinary variants. It becomes eligible only after exhaustion.
meta_prod_guidance=[{
    **guidance[0],
    "strategy":"meta-gap-route-transition-composition",
    "profile":"search_contract_inference_v1",
    "confidence":0.99,
    "guidanceKind":"meta-gap-synthesis",
    "experimentFingerprint":"d"*64,
}]
meta_prod_early=plan("repair",[],meta_prod_guidance)
assert meta_prod_early["llmAdvisorApplied"] is False,meta_prod_early
meta_prod_rescue=plan("repair",exhausted_memory,meta_prod_guidance)
assert meta_prod_rescue["baseExperimentExhausted"] is True,meta_prod_rescue
assert meta_prod_rescue["llmAdvisorApplied"] is True,meta_prod_rescue
assert meta_prod_rescue["llmAdvisorRescue"] is True,meta_prod_rescue
assert meta_prod_rescue["llmAdvisorGuidanceKind"]=="meta-gap-synthesis",meta_prod_rescue
assert meta_prod_rescue["allowedProfiles"][0]=="search_contract_inference_v1",meta_prod_rescue
assert meta_prod_rescue["llmAdvisorProfile"]=="search_contract_inference_v1",meta_prod_rescue
assert meta_prod_rescue["llmAdvisorFailureCompatibility"]=="exact",meta_prod_rescue


# A real debt pattern seen on 4khdhub changes class during Repair from
# route/search to playback_context_gap. Stale meta-gap guidance must be rebound
# to the CURRENT class instead of being discarded.
playback_candidate={
    "canonical_id":"synthetic-playback-rebind",
    "metadata":{"supportedTypes":["movie"]},
}
playback_result={
    "status":"blocked",
    "evidence":{"streams_returned":2,"streams_playable":0},
    "tests":[{
        "fixture":{"category":"movie"},
        "stream_count":2,
        "streams_playable":0,
        "failure_class":"stream_http_forbidden",
        "network_observations":[{"status":200},{"status":403}],
    }],
}
def playback_plan(memory,guidance_rows):
    payload={
        "mode":"repair",
        "explorationChain":True,
        "policy":policy,
        "learnedSkills":{},
        "historicalSolutions":[],
        "llmGuidance":guidance_rows,
        "negativeMemory":memory,
        "items":[{
            "key":"published:synthetic-playback-rebind",
            "candidate":playback_candidate,
            "result":playback_result,
            "state":{},
        }],
    }
    completed=subprocess.run(
        ["node",str(PLANNER)],
        cwd=ROOT,input=json.dumps(payload),capture_output=True,text=True,check=True,timeout=20,
    )
    return next(iter((json.loads(completed.stdout).get("plans") or {}).values()))

playback_initial=playback_plan([],[])
assert playback_initial["failureClass"]=="playback_context_gap",playback_initial
playback_signature=playback_initial["signature"]
playback_memory=[
    {
        "providerId":"synthetic-playback-rebind",
        "failureClass":"playback_context_gap",
        "signature":playback_signature,
        "experimentVariant":variant,
        "experimentGeneration":2 if variant==4 else 1,
        "profile":"adaptive_runtime_recovery",
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"synthetic_exhaustion",
    }
    for variant in range(5)
]
stale_route_guidance=[{
    "providerId":"synthetic-playback-rebind",
    "failureClass":"route_proven_gap",
    "targetLayer":"provider",
    "strategy":"meta-gap-route-transition-composition",
    "profile":"proven_route_terminal_traversal_v1",
    "confidence":0.86,
    "priorOnly":True,
    "experiment":{
        "routePolicy":"owned_plus_peer_generic",
        "recipePolicy":"current_plus_provider_peer",
        "roleOrder":["search","detail","api","episode","player","source","other"],
        "terminalOnly":False,
        "aliasSearch":True,
        "responseSalvage":True,
        "documentRequestMining":True,
        "sessionBootstrap":False,
        "maxDepth":5,
        "maxPages":30,
        "maxEmbeds":24,
        "maxRecipePasses":5,
    },
    "experimentFingerprint":"e"*64,
    "guidanceKind":"meta-gap-synthesis",
}]
playback_rebound=None
# Same-family deterministic evolved strategies have higher priority than stale
# cross-family meta-gap guidance. Exhaust their exact implementation
# fingerprints first; only then should the planner rebind the advisor.
for _attempt in range(20):
    playback_rebound=playback_plan(playback_memory,stale_route_guidance)
    assert playback_rebound["baseExperimentExhausted"] is True,playback_rebound
    if not playback_rebound.get("strategyEscalated"):
        break
    profile=playback_rebound.get("postExhaustionStrategyProfile") or ""
    implementation_fp=playback_rebound.get("strategyImplementationFingerprint") or ""
    source_failure=playback_rebound.get("postExhaustionSourceFailureClass") or "playback_context_gap"
    assert profile and implementation_fp,playback_rebound
    playback_memory.append({
        "providerId":"synthetic-playback-rebind",
        "failureClass":source_failure,
        "signature":playback_signature,
        "experimentVariant":4,
        "experimentGeneration":2,
        "profile":profile,
        "strategyImplementationFingerprint":implementation_fp,
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"synthetic_same_family_evolved_strategy_failed",
    })
else:
    raise AssertionError(("playback same-family strategies did not converge",playback_rebound))
assert playback_rebound is not None
assert playback_rebound["metaGapEscalated"] is True,playback_rebound
assert playback_rebound["repairType"]=="synthesized_strategy",playback_rebound
assert playback_rebound["llmAdvisorFailureCompatibility"]=="exact-rebound",playback_rebound
assert playback_rebound["llmAdvisorSourceFailureClass"]=="playback_context_gap",playback_rebound
assert playback_rebound["llmAdvisorProfile"]=="player_media_extractor_v1",playback_rebound
assert playback_rebound["allowedProfiles"][0]=="player_media_extractor_v1",playback_rebound
assert playback_rebound["llmAdvisorExperiment"]["terminalOnly"] is True,playback_rebound
assert playback_rebound["llmAdvisorExperiment"]["roleOrder"][0]=="player",playback_rebound
assert playback_rebound["action"]=="probe-targeted-repair",playback_rebound

# Exact-class meta-gap guidance keeps Learning's safe executor choice, while
# stale/mismatched guidance above still rebinds to the current failure class.
transport_candidate={
    "canonical_id":"synthetic-transport-executor-choice",
    "metadata":{"supportedTypes":["movie","tv"]},
}
transport_result={
    "status":"blocked",
    "evidence":{"streams_returned":0,"streams_playable":0},
    "tests":[{
        "fixture":{"category":"movie"},
        "failure_class":"provider_http_blocked",
        "status":"blocked",
        "stream_count":0,
        "streams_playable":0,
        "network_observations":[{"status":403,"infrastructure":False,"stage":"search"}],
    }],
}
transport_guidance=[{
    "providerId":"synthetic-transport-executor-choice",
    "failureClass":"transport_blocked",
    "targetLayer":"provider",
    "strategy":"meta-gap-search-contract-fallback",
    "profile":"search_contract_inference_v1",
    "confidence":0.86,
    "priorOnly":True,
    "experiment":{
        "routePolicy":"owned_plus_peer",
        "recipePolicy":"current_plus_provider",
        "roleOrder":["search","api","detail","player","source","episode","other"],
        "terminalOnly":False,
        "aliasSearch":True,
        "responseSalvage":True,
        "documentRequestMining":True,
        "sessionBootstrap":True,
        "maxDepth":5,
        "maxPages":24,
        "maxEmbeds":20,
        "maxRecipePasses":5,
    },
    "experimentFingerprint":"9"*64,
    "guidanceKind":"meta-gap-synthesis",
}]
transport_base_payload={
    "mode":"repair",
    "explorationChain":True,
    "policy":policy,
    "learnedSkills":{},
    "historicalSolutions":[],
    "llmGuidance":[],
    "negativeMemory":[],
    "items":[{
        "key":"published:synthetic-transport-executor-choice",
        "candidate":transport_candidate,
        "result":transport_result,
        "state":{},
    }],
}
transport_initial_completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,input=json.dumps(transport_base_payload),capture_output=True,text=True,check=True,timeout=20,
)
transport_initial=next(iter((json.loads(transport_initial_completed.stdout).get("plans") or {}).values()))
assert transport_initial["failureClass"]=="transport_blocked",transport_initial
transport_signature=transport_initial["signature"]
transport_exhausted_memory=[
    {
        "providerId":"synthetic-transport-executor-choice",
        "failureClass":"transport_blocked",
        "signature":transport_signature,
        "experimentVariant":variant,
        "experimentGeneration":2 if variant==4 else 1,
        "profile":"provider_origin_failover_v1" if variant==4 else "adaptive_runtime_recovery",
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"synthetic_transport_variant_exhausted",
    }
    for variant in range(5)
]
transport_memory=list(transport_exhausted_memory)

# An exactly compatible meta-gap row is one synthesized hypothesis with one
# exact fingerprint. It gets one bounded execution; planner-side multi-generation
# rotation is reserved for causal-class drift, not an exact current failure.
transport_payload={
    **transport_base_payload,
    "llmGuidance":transport_guidance,
    "negativeMemory":transport_memory,
}
transport_completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,input=json.dumps(transport_payload),capture_output=True,text=True,check=True,timeout=20,
)
transport_plan=next(iter((json.loads(transport_completed.stdout).get("plans") or {}).values()))
assert transport_plan["baseExperimentExhausted"] is True,transport_plan
assert transport_plan["strategyEscalated"] is False,transport_plan
assert transport_plan["metaGapEscalated"] is True,transport_plan
assert transport_plan["llmAdvisorApplied"] is True,transport_plan
assert transport_plan["llmAdvisorProfile"]=="search_contract_inference_v1",transport_plan
assert transport_plan["postExhaustionStrategyProfile"]=="",transport_plan
assert transport_plan["llmAdvisorExperimentFingerprint"]=="9"*64,transport_plan
assert transport_plan["llmAdvisorMetaGapGeneration"]==0,transport_plan
transport_memory.append({
    "providerId":"synthetic-transport-executor-choice",
    "failureClass":"transport_blocked",
    "signature":transport_signature,
    "experimentVariant":4,
    "experimentGeneration":2,
    "profile":"search_contract_inference_v1",
    "llmAdvisorExperimentFingerprint":"9"*64,
    "failures":1,
    "consecutiveFailures":1,
    "successes":0,
    "executionObserved":True,
    "lastOutcome":"rejected",
    "lastReason":"synthetic_exact_advisor_experiment_failed",
})

# The next plan can no longer reopen the exact rejected advisor fingerprint. It must
# fall back to a coded post-exhaustion strategy and preserve exact
# implementation-fingerprint rotation across same-family failure labels.
transport_fallback_payload={
    **transport_base_payload,
    "llmGuidance":transport_guidance,
    "negativeMemory":transport_memory,
}
transport_fallback_completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,input=json.dumps(transport_fallback_payload),capture_output=True,text=True,check=True,timeout=20,
)
transport_first_fallback=next(iter((json.loads(transport_fallback_completed.stdout).get("plans") or {}).values()))
assert transport_first_fallback["llmAdvisorApplied"] is False,transport_first_fallback
assert transport_first_fallback["metaGapEscalated"] is False,transport_first_fallback
assert transport_first_fallback["strategyEscalated"] is True,transport_first_fallback

transport_inventory=transport_first_fallback.get("postExhaustionCandidateProfiles") or []
assert isinstance(transport_inventory,list) and 1<=len(transport_inventory)<=64,transport_inventory
assert len(set(transport_inventory))==len(transport_inventory),transport_inventory
transport_visited=set()
saw_same_family_evolved_strategy=False
transport_plan=transport_first_fallback
for _attempt in range(len(transport_inventory)+1):
    assert transport_plan["baseExperimentExhausted"] is True,transport_plan
    if not transport_plan.get("strategyEscalated"):
        break
    profile=transport_plan["postExhaustionStrategyProfile"]
    implementation_fp=transport_plan["strategyImplementationFingerprint"]
    source_failure=transport_plan.get("postExhaustionSourceFailureClass") or ""
    assert profile in transport_inventory,("unregistered transport executor",profile,transport_inventory)
    assert profile not in transport_visited,("replayed transport executor",profile)
    transport_visited.add(profile)
    assert profile,transport_plan
    assert implementation_fp,transport_plan
    if source_failure and source_failure!="transport_blocked":
        saw_same_family_evolved_strategy=True
    transport_memory.append({
        "providerId":"synthetic-transport-executor-choice",
        "failureClass":"transport_blocked",
        "signature":transport_signature,
        "experimentVariant":4,
        "experimentGeneration":2,
        "profile":profile,
        "strategyImplementationFingerprint":implementation_fp,
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"synthetic_post_exhaustion_strategy_failed",
    })
    transport_payload={
        **transport_base_payload,
        "llmGuidance":transport_guidance,
        "negativeMemory":transport_memory,
    }
    transport_completed=subprocess.run(
        ["node",str(PLANNER)],
        cwd=ROOT,input=json.dumps(transport_payload),capture_output=True,text=True,check=True,timeout=20,
    )
    transport_plan=next(iter((json.loads(transport_completed.stdout).get("plans") or {}).values()))
else:
    raise AssertionError(("transport post-exhaustion strategies did not converge",transport_plan))

assert transport_plan is not None
assert saw_same_family_evolved_strategy is True,transport_memory
assert transport_plan["strategyEscalated"] is False,transport_plan
assert transport_plan["metaGapEscalated"] is False,transport_plan
assert transport_plan["llmAdvisorApplied"] is False,transport_plan
assert transport_plan["experimentExhausted"] is True,transport_plan

# An evolved strategy failed under route_proven_gap must stay failed after the
# current observation drifts to transport_blocked. Strategy implementation
# identity is provider+causal-family scoped, not failure-label scoped.
route_transition_fp=None
for memory_row in transport_memory:
    if memory_row.get("profile")=="route_transition_graph_v1":
        route_transition_fp=memory_row.get("strategyImplementationFingerprint")
        memory_row["failureClass"]="route_proven_gap"
        break
assert route_transition_fp,transport_memory
cross_label_payload={
    **transport_base_payload,
    "llmGuidance":transport_guidance,
    "negativeMemory":transport_memory,
}
cross_label_completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,input=json.dumps(cross_label_payload),capture_output=True,text=True,check=True,timeout=20,
)
cross_label_plan=next(iter((json.loads(cross_label_completed.stdout).get("plans") or {}).values()))
assert not (
    cross_label_plan.get("postExhaustionStrategyProfile")=="route_transition_graph_v1"
    and cross_label_plan.get("strategyImplementationFingerprint")==route_transition_fp
),cross_label_plan

# A Learning meta-gap executor selected from a sibling failure class in the
# same causal family must survive current-class drift. This is the Moviebox
# shape: persisted/census evidence can say route_proven_gap while the current
# sandbox classifies transport_blocked. Rebinding the executor back to origin
# failover would erase Learning's bounded strategy rotation.
transport_family_guidance=[{
    **transport_guidance[0],
    "failureClass":"route_proven_gap",
    "profile":"search_contract_inference_v1",
    "strategy":"meta-gap-search-contract-fallback",
    "confidence":0.86,
    "experimentFingerprint":"8"*64,
}]
# Isolate the family-drift test from the three search-contract fingerprints
# consumed by the advisor-first test above. Coded strategy negatives remain:
# only the advisor executor budget is reset for this independent scenario.
transport_coded_memory=[
    row for row in transport_memory
    if row.get("profile")!="search_contract_inference_v1"
]
transport_family_payload={
    **transport_base_payload,
    "llmGuidance":transport_family_guidance,
    "negativeMemory":transport_coded_memory,
}
transport_family_completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,input=json.dumps(transport_family_payload),capture_output=True,text=True,check=True,timeout=20,
)
transport_family_plan=next(iter((json.loads(transport_family_completed.stdout).get("plans") or {}).values()))
assert transport_family_plan["baseExperimentExhausted"] is True,transport_family_plan
assert transport_family_plan["strategyEscalated"] is False,transport_family_plan
assert transport_family_plan["metaGapEscalated"] is True,transport_family_plan
assert transport_family_plan["llmAdvisorApplied"] is True,transport_family_plan
assert transport_family_plan["llmAdvisorProfile"]=="search_contract_inference_v1",transport_family_plan
assert transport_family_plan["allowedProfiles"][0]=="search_contract_inference_v1",transport_family_plan
assert transport_family_plan["llmAdvisorFailureCompatibility"]=="exact-rebound",transport_family_plan
assert transport_family_plan["llmAdvisorSourceFailureClass"]=="transport_blocked",transport_family_plan

# Fresh LLM/persistent fingerprints must not reopen an advisor executor that
# already consumed the same bounded causal-family budget. This is the Moviebox
# loop: route_proven/search/transport labels drift, but three real
# search_contract advisor executions exhaust that executor for route-terminal.
transport_profile_exhausted_memory=list(transport_coded_memory)
for index,(failure,fp) in enumerate((
    ("route_proven_gap","a"*64),
    ("search_gap","b"*64),
    ("transport_blocked","c"*64),
),start=1):
    transport_profile_exhausted_memory.append({
        "providerId":"synthetic-transport-executor-choice",
        "failureClass":failure,
        "signature":transport_signature,
        "experimentVariant":4,
        "experimentGeneration":2,
        "profile":"search_contract_inference_v1",
        "llmAdvisorExperimentFingerprint":fp,
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "progresses":1 if index==2 else 0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"synthetic_causal_family_advisor_budget",
    })
transport_profile_rotation_guidance=[
    {
        **transport_guidance[0],
        "failureClass":"route_proven_gap",
        "profile":"search_contract_inference_v1",
        "strategy":"meta-gap-search-contract-fallback",
        "confidence":0.99,
        "experimentFingerprint":"d"*64,
    },
    {
        **transport_guidance[0],
        "failureClass":"route_proven_gap",
        "profile":"adaptive_runtime_recovery",
        "strategy":"meta-gap-adaptive-runtime-fallback",
        "confidence":0.86,
        "experimentFingerprint":"e"*64,
    },
]
transport_profile_rotation_payload={
    **transport_base_payload,
    "llmGuidance":transport_profile_rotation_guidance,
    "negativeMemory":transport_profile_exhausted_memory,
}
transport_profile_rotation_completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,input=json.dumps(transport_profile_rotation_payload),
    capture_output=True,text=True,check=True,timeout=20,
)
transport_profile_rotation=next(iter((json.loads(transport_profile_rotation_completed.stdout).get("plans") or {}).values()))
assert transport_profile_rotation["baseExperimentExhausted"] is True,transport_profile_rotation
assert transport_profile_rotation["strategyEscalated"] is False,transport_profile_rotation
assert transport_profile_rotation["metaGapEscalated"] is True,transport_profile_rotation
assert transport_profile_rotation["llmAdvisorApplied"] is True,transport_profile_rotation
assert transport_profile_rotation["llmAdvisorProfile"]=="adaptive_runtime_recovery",transport_profile_rotation
assert transport_profile_rotation["allowedProfiles"][0]=="adaptive_runtime_recovery",transport_profile_rotation
assert transport_profile_rotation["llmAdvisorProfile"]!="search_contract_inference_v1",transport_profile_rotation


# If the current plan is already a confirmed architecture_gap, Repair
# exploration must not wait for synthetic experiment exhaustion that cannot
# exist. Rebind the provider's stale meta-gap guidance immediately.
direct_arch_payload={
    "mode":"repair",
    "explorationChain":True,
    "policy":policy,
    "learnedSkills":{},
    "historicalSolutions":[],
    "llmGuidance":[{
        **meta_guidance[0],
        "providerId":"synthetic-direct-arch-gap",
        "failureClass":"chain_terminal_gap",
        "profile":"chain_terminal_extractor_v1",
        "experimentFingerprint":"f"*64,
    }],
    "negativeMemory":[],
    "items":[{
        "key":"published:synthetic-direct-arch-gap",
        "candidate":{
            "canonical_id":"synthetic-direct-arch-gap",
            "metadata":{"supportedTypes":["movie"]},
        },
        "result":meta_result,
        "state":{},
    }],
}
direct_arch_completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,input=json.dumps(direct_arch_payload),capture_output=True,text=True,check=True,timeout=20,
)
direct_arch=next(iter((json.loads(direct_arch_completed.stdout).get("plans") or {}).values()))
assert direct_arch["failureClass"]=="unknown_failure",direct_arch
assert direct_arch["architectureGapEscalation"] is True,direct_arch
assert direct_arch["metaGapEscalated"] is True,direct_arch
assert direct_arch["repairType"]=="synthesized_strategy",direct_arch
assert direct_arch["llmAdvisorFailureCompatibility"]=="exact-rebound",direct_arch
assert direct_arch["llmAdvisorSourceFailureClass"]=="unknown_failure",direct_arch
assert direct_arch["llmAdvisorProfile"]=="adaptive_runtime_recovery",direct_arch
assert direct_arch["allowedProfiles"][0]=="adaptive_runtime_recovery",direct_arch
assert direct_arch["action"]=="probe-targeted-repair",direct_arch


# A Python-synthesized and Node-rebound public experiment is one exact
# executable strategy regardless of object insertion order. Cross-language
# fingerprint disagreement would disable exact negative-memory replay.
from brain_llm_experiment import fingerprint as public_experiment_fingerprint
assert direct_arch["llmAdvisorExperimentFingerprint"] == public_experiment_fingerprint(
    direct_arch["llmAdvisorExperiment"]
), direct_arch
direct_first_fp=direct_arch["llmAdvisorExperimentFingerprint"]
direct_retry_memory=[{
    "providerId":"synthetic-direct-arch-gap",
    "failureClass":"unknown_failure",
    "signature":direct_arch["signature"],
    "experimentVariant":0,
    "experimentGeneration":1,
    "profile":"adaptive_runtime_recovery",
    "failures":1,
    "consecutiveFailures":1,
    "successes":0,
    "executionObserved":True,
    "lastOutcome":"rejected",
    "lastReason":"synthetic_meta_gap_v1_failed",
    "llmAdvisorExperimentFingerprint":direct_first_fp,
}]
direct_retry_payload={**direct_arch_payload,"negativeMemory":direct_retry_memory}
direct_retry_completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,input=json.dumps(direct_retry_payload),capture_output=True,text=True,check=True,timeout=20,
)
direct_retry=next(iter((json.loads(direct_retry_completed.stdout).get("plans") or {}).values()))
assert direct_retry["metaGapEscalated"] is True,direct_retry
assert direct_retry["llmAdvisorProfile"]=="adaptive_runtime_recovery",direct_retry
assert direct_retry["llmAdvisorExperimentFingerprint"] != direct_first_fp,direct_retry
assert direct_retry["llmAdvisorMetaGapGeneration"]==1,direct_retry
assert direct_retry["llmAdvisorExperimentFingerprint"] == public_experiment_fingerprint(
    direct_retry["llmAdvisorExperiment"]
), direct_retry
assert direct_retry["repairType"]=="synthesized_strategy",direct_retry

# Representative route/search exhaustion contract: after the exact HTML parser
# gets its one bounded current-implementation attempt, a legacy failure row must
# remain negative even without an old fingerprint and Brain must advance directly
# to the new route_transition_graph_v2 executor instead of replaying v1 debt.
route_v2_provider="synthetic-route-v2-priority"
route_v2_candidate={
    "canonical_id":route_v2_provider,
    "metadata":{"supportedTypes":["movie"]},
}
route_v2_result={
    "status":"no_streams",
    "evidence":{"streams_playable":0,"streams_returned":0},
    "tests":[{
        "fixture":{"mediaType":"movie","category":"movie","title":"Synthetic"},
        "failure_class":"content_lookup_completed_no_streams",
        "status":"no_streams",
        "network_observations":[{"status":200,"stage":"search","infrastructure":False}],
        "streams_playable":0,
        "stream_count":0,
    }],
}
route_v2_base_memory=[
    {
        "providerId":route_v2_provider,
        "failureClass":"search_gap",
        "experimentVariant":variant,
        "experimentGeneration":2 if variant==4 else 1,
        "profile":"search_contract_inference_v1" if variant==4 else "adaptive_runtime_recovery",
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"synthetic_base_exhausted",
    }
    for variant in range(5)
]

def verified_html_parser_signal():
    """Use real retained provider renderer bytes; never invent a signature."""
    scripts = ROOT / "scripts"
    if str(scripts) not in sys.path:
        sys.path.insert(0, str(scripts))
    spec = importlib.util.spec_from_file_location(
        "historical_html_renderer_oracle", scripts / "provider_patches/4khdhub_runtime_v1.py")
    assert spec and spec.loader
    oracle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oracle)
    import brain_repair_runtime as runtime
    with tempfile.TemporaryDirectory(prefix="brain-post-exhaustion-html-") as folder:
        stage = Path(folder)
        path = stage / "providers" / "historical-html-renderer.js"
        path.parent.mkdir(parents=True)
        path.write_text(oracle.WRAPPER.replace(
            "CONFIG_PLACEHOLDER",
            json.dumps({"base":"https://provider.example","maxStreams":8,"ua":"test"})),
            encoding="utf-8")
        signal = runtime._current_source_structural_repair_evidence(
            stage, {"local_path": "providers/historical-html-renderer.js"}, route_v2_result)
    assert signal["profile"] == "html_class_token_exact_v1" and signal["diagnosticOnly"]
    assert signal["proofAuthority"] is False and len(signal["sourceSha256"]) == 64
    return signal


def route_v2_plan(memory_rows, source_evidence=None):
    current_candidate = {
        **route_v2_candidate,
        **({"structuralRepairEvidence": source_evidence} if source_evidence else {}),
    }
    payload={
        "mode":"repair",
        "explorationChain":True,
        "policy":policy,
        "learnedSkills":{},
        "historicalSolutions":[],
        "llmGuidance":[],
        "negativeMemory":memory_rows,
        "items":[{
            "key":f"published:{route_v2_provider}",
            "candidate":current_candidate,
            "result":route_v2_result,
            "state":{},
        }],
    }
    completed=subprocess.run(
        ["node",str(PLANNER)],
        cwd=ROOT,input=json.dumps(payload),capture_output=True,text=True,check=True,timeout=20,
    )
    return next(iter((json.loads(completed.stdout).get("plans") or {}).values()))

# Without proven current source applicability the generic Brain must NOT
# select a non-generating HTML Lego (production regression 42802317399).
unproven_html=route_v2_plan(route_v2_base_memory)
assert unproven_html["postExhaustionStrategyProfile"]=="route_transition_graph_v2",unproven_html
assert "html_class_token_exact_v1" not in unproven_html["postExhaustionCandidateProfiles"],unproven_html
source_evidence=verified_html_parser_signal()
route_v2_first=route_v2_plan(route_v2_base_memory, source_evidence)
assert route_v2_first["failureClass"]=="search_gap",route_v2_first
assert route_v2_first["baseExperimentExhausted"] is True,route_v2_first
assert route_v2_first["postExhaustionStrategyProfile"]=="html_class_token_exact_v1",route_v2_first
assert route_v2_first["strategyEscalated"] is True,route_v2_first
html_fp=route_v2_first["strategyImplementationFingerprint"]
assert html_fp,route_v2_first

route_v2_second=route_v2_plan([
    *route_v2_base_memory,
    {
        "providerId":route_v2_provider,
        "failureClass":"search_gap",
        "experimentVariant":4,
        "experimentGeneration":2,
        "profile":"html_class_token_exact_v1",
        "strategyImplementationFingerprint":html_fp,
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"synthetic_html_current_impl_failed",
    },
    {
        "providerId":route_v2_provider,
        "failureClass":"search_gap",
        "experimentVariant":4,
        "experimentGeneration":2,
        "profile":"search_contract_inference_v1",
        # Legacy memory intentionally has no implementation fingerprint.
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"synthetic_legacy_search_contract_failed",
    },
], source_evidence)
assert route_v2_second["explorationChainEnabled"] is True,route_v2_second
assert route_v2_second["strategyEscalated"] is True,route_v2_second
assert route_v2_second["postExhaustionStrategyProfile"]=="route_transition_graph_v2",route_v2_second
assert route_v2_second["allowedProfiles"]==["route_transition_graph_v2"],route_v2_second
assert route_v2_second["postExhaustionStrategyMethod"]=="same-provider-observed-transition-salvage",route_v2_second

# Identity counters outrank a secondary terminal 404 from an unrelated
# wrong-content link. One playable but identity-unverified lane plus one
# missing lane is a content-identity gap, so the Brain's identity guidance
# must be applied exactly instead of drifting to playback_context_gap.
identity_gap_candidate={
    "canonical_id":"synthetic-identity-gap",
    "metadata":{"supportedTypes":["movie","tv"]},
}
identity_gap_result={
    "status":"healthy",
    "evidence":{
        "required_fixture_categories":["movie","tv"],
        "healthy_fixture_categories":["movie"],
        "streams_playable":1,
        "identity_verified_streams":0,
        "identity_unverified_streams":1,
        "identity_contradiction_count":0,
    },
    "tests":[
        {
            "fixture":{"category":"movie","title":"Inception"},
            "status":"healthy",
            "streams_playable":1,
            "stream_count":1,
            "identity_verified_streams":0,
            "identity_unverified_streams":1,
            "network_observations":[{"stage":"player","status":200}],
        },
        {
            "fixture":{"category":"tv","title":"Breaking Bad"},
            "status":"no_streams",
            "failure_class":"content_lookup_completed_no_streams",
            "streams_playable":0,
            "stream_count":0,
            "network_observations":[
                {"stage":"player","status":200,"infrastructure":False},
                {"stage":"content_lookup","status":404,"infrastructure":False,
                 "path_pattern":"/2Eaiz/After_-_Chapitre_1_(2).mp4"},
            ],
        },
    ],
}
identity_gap_guidance=[{
    "providerId":"synthetic-identity-gap",
    "failureClass":"content-identity-gap",
    "targetLayer":"provider",
    "strategy":"bind-catalogue-result-to-requested-identity",
    "profile":"identity_alias_search_traversal_v1",
    "confidence":0.99,
    "priorOnly":True,
    "experiment":{"aliasSearch":True,"documentRequestMining":True,"roleOrder":["search","detail","api","episode","player","source","other"]},
    "experimentFingerprint":"f"*64,
}]
identity_gap_payload={
    "mode":"learning",
    "policy":policy,
    "learnedSkills":{},
    "historicalSolutions":[],
    "llmGuidance":identity_gap_guidance,
    "negativeMemory":[],
    "items":[{
        "key":"published:synthetic-identity-gap",
        "candidate":identity_gap_candidate,
        "result":identity_gap_result,
        "state":{},
    }],
}
identity_gap_completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,input=json.dumps(identity_gap_payload),capture_output=True,text=True,check=True,timeout=20,
)
identity_gap_plan=next(iter((json.loads(identity_gap_completed.stdout).get("plans") or {}).values()))
assert identity_gap_plan["failureClass"]=="content_identity_gap",identity_gap_plan
assert identity_gap_plan["llmAdvisorApplied"] is True,identity_gap_plan
assert identity_gap_plan["llmAdvisorProfile"]=="identity_alias_search_traversal_v1",identity_gap_plan
assert identity_gap_plan["llmAdvisorFailureCompatibility"]=="exact",identity_gap_plan
assert identity_gap_plan["allowedProfiles"][0]=="identity_alias_search_traversal_v1",identity_gap_plan
assert identity_gap_plan["action"]=="probe-targeted-repair",identity_gap_plan
# The playable movie lane is healthy only by coarse status; its identity is
# unverified, so an identity executor must not be scoped to the missing TV
# lane alone (that would return no movie stream without any request).
assert identity_gap_plan["targetCategories"]==["movie","tv"],identity_gap_plan
