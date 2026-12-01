#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PLANNER=ROOT/"engine_v2/scripts/plan-repairs.mjs"

candidate={
    "canonical_id":"synthetic-generation",
    "censusPrior":{
        "status":"CHAIN REACHED",
        "dominantIssue":"provider_network_zero_result",
        "evidenceDepth":["anime=chain_reached"],
    },
    "metadata":{"supportedTypes":["anime"]},
}
result={
    "status":"no_streams",
    "evidence":{"streams_playable":0,"streams_returned":0},
    "tests":[{
        "fixture":{"mediaType":"anime","category":"anime","title":"Synthetic"},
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

def row(variant:int,generation:int=1):
    profile="adaptive_runtime_recovery"
    if variant==4 and generation>=2:
        profile="chain_terminal_extractor_v1" if generation==2 else f"chain_terminal_extractor_v1_g{generation}"
    return {
        "providerId":"synthetic-generation",
        "failureClass":"chain_terminal_gap",
        "experimentVariant":variant,
        "experimentGeneration":generation,
        "profile":profile,
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        # Base experiment debt is a REAL executed/retested failure, not a
        # profile selection or generation attempt without candidate bytes.
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"required_category_playable_proof:anime",
    }

def plan(
    memory,
    mode="repair",
    preferred_profile="",
    exploration_chain=False,
    *,
    candidate_override=None,
    result_override=None,
    llm_guidance=None,
):
    payload={
        "mode":mode,
        "explorationChain":exploration_chain,
        "forcePreferredStrategy":preferred_profile,
        "policy":policy,
        "learnedSkills":{},
        "llmGuidance":list(llm_guidance or []),
        "negativeMemory":memory,
        "items":[{"key":"published:synthetic-generation","candidate":candidate_override or candidate,"result":result_override or result,"state":{}}],
    }
    completed=subprocess.run(
        ["node",str(PLANNER)],cwd=ROOT,input=json.dumps(payload),
        capture_output=True,text=True,check=True,timeout=20,
    )
    parsed=json.loads(completed.stdout)
    return next(iter((parsed.get("plans") or {}).values()))

# A route traversal that issued MORE provider requests without reaching a
# deeper frontier is causal evidence that more traversal is the wrong next
# method. Preserve ordinary ordering without that signal, but jump directly to
# response/contract analysis when the executed negative carries the stall.
route_candidate = {
    **candidate,
    "censusPrior": {
        "status": "ROUTE PROVEN",
        "dominantIssue": "provider_network_zero_result",
        "evidenceDepth": ["anime=lookup_only"],
    },
}
def route_row(variant:int, generation:int=1, reason:str="required_category_playable_proof:anime"):
    profile="adaptive_runtime_recovery"
    if variant==4 and generation>=2:
        profile="proven_route_terminal_traversal_v1" if generation==2 else f"proven_route_terminal_traversal_v1_g{generation}"
    return {
        "providerId":"synthetic-generation",
        "failureClass":"route_proven_gap",
        "experimentVariant":variant,
        "experimentGeneration":generation,
        "profile":profile,
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":reason,
    }

route_base=[
    route_row(0), route_row(1), route_row(2), route_row(3), route_row(4,1),
    route_row(4,2), route_row(4,3), route_row(4,4), route_row(4,5),
]
ordinary_route=plan(route_base, "learning", candidate_override=route_candidate)
assert ordinary_route["baseExperimentExhausted"] is True, ordinary_route
assert ordinary_route["postExhaustionStrategyProfile"]=="route_transition_graph_v2", ordinary_route

# The same causal signal must switch methods immediately, before the remaining
# base variants are spent. This is the production path observed on
# Documentary-Area/Youtitou: one executed traversal amplified requests without
# advancing the frontier.
early_stall=plan([
    route_row(0,1,"exploration_request_amplification_without_frontier"),
], "learning", candidate_override=route_candidate)
assert early_stall["baseExperimentExhausted"] is False, early_stall
assert early_stall["strategyEscalated"] is True, early_stall
assert early_stall["postExhaustionStrategyProfile"]=="runtime_response_salvage_v1", early_stall
assert early_stall["postExhaustionStrategyMethod"]=="successful-runtime-response-salvage", early_stall
assert early_stall["allowedProfiles"]==["runtime_response_salvage_v1"], early_stall

# The real six-provider Fast batch 46672022956 generated more adaptive
# requests without causal frontier progress. The next exact-parent attempt
# must try a distinct installed causal Bloc BEFORE exhausting five copies
# of the generic fallback; one stalled profile is not one repaired provider.
no_gain_generic = route_row(0, 1, "exploration_no_causal_evidence_gain")
no_gain_plan = plan(
    [no_gain_generic], "repair", exploration_chain=True,
    candidate_override=route_candidate,
)
assert no_gain_plan["baseExperimentExhausted"] is False, no_gain_plan
assert no_gain_plan["strategyEscalated"] is True, no_gain_plan
assert no_gain_plan["postExhaustionStrategyProfile"] == "runtime_response_salvage_v1", no_gain_plan
assert no_gain_plan["allowedProfiles"] == ["runtime_response_salvage_v1"], no_gain_plan

# Selection is diagnosis only: no candidate is approved, no playback proof is
# minted, and a negative which did not execute cannot change the planner.
nonexecuted_generic = {**no_gain_generic, "executionObserved": False}
nonexecuted_plan = plan(
    [nonexecuted_generic], "repair", exploration_chain=True,
    candidate_override=route_candidate,
)
assert nonexecuted_plan["baseExperimentExhausted"] is False, nonexecuted_plan
assert nonexecuted_plan["strategyEscalated"] is False, nonexecuted_plan
assert "adaptive_runtime_recovery" in nonexecuted_plan["allowedProfiles"], nonexecuted_plan

# A successful or sibling negative cannot suppress current-byte base
# exploration; only an executed, current-parent negative is causal.
formerly_successful = {
    **no_gain_generic, "consecutiveFailures": 0,
    "failures": 1, "successes": 1,
}
positive_plan = plan(
    [formerly_successful], "repair", exploration_chain=True,
    candidate_override=route_candidate,
)
assert positive_plan["strategyEscalated"] is False, positive_plan

# The same observed stall now occurs on real media-extraction families
# (Frembed/Youtitou). Once a player request path is already observed, issuing
# more player/traversal requests without deeper frontier must pivot directly to
# scripted request-contract mining instead of spending the remaining base
# variants on chain/player/adaptive executors.
media_candidate={
    **candidate,
    "censusPrior":{},
}
media_result={
    "status":"no_streams",
    "evidence":{"streams_playable":0,"streams_returned":0},
    "tests":[{
        "fixture":{"mediaType":"anime","category":"anime","title":"Synthetic"},
        "failure_class":"player_media_missing",
        "status":"no_streams",
        "network_observations":[{"stage":"player","status":200,"infrastructure":False}],
        "streams_playable":0,
        "stream_count":0,
    }],
}
media_stall_row={
    "providerId":"synthetic-generation",
    "failureClass":"media_extraction_gap",
    "experimentVariant":0,
    "experimentGeneration":1,
    "profile":"player_media_extractor_v1",
    "failures":1,
    "consecutiveFailures":1,
    "successes":0,
    "executionObserved":True,
    "lastOutcome":"rejected",
    "lastReason":"safety_gate:no_playable_proof",
    "lastExecutionEvidence":{
        "explorationReason":"exploration_request_amplification_without_frontier",
    },
}
media_stall=plan(
    [media_stall_row],
    "learning",
    candidate_override=media_candidate,
    result_override=media_result,
)
assert media_stall["failureClass"]=="media_extraction_gap",media_stall
assert media_stall["baseExperimentExhausted"] is False,media_stall
assert media_stall["strategyEscalated"] is True,media_stall
assert media_stall["postExhaustionStrategyProfile"]=="document_request_contract_mining_v2",media_stall
assert media_stall["postExhaustionStrategyMethod"]=="scripted-player-request-contract-mining",media_stall
assert media_stall["allowedProfiles"]==["document_request_contract_mining_v2"],media_stall

# Cross-provider no-causal-exercise memory is advisory family context only.
# It must not veto a strategy never executed on this exact provider/parent.
foreign_doc_no_exercise={
    "providerId":"anime-sama",
    "failureClass":"media_extraction_gap",
    "experimentVariant":4,
    "experimentGeneration":3,
    "profile":"document_request_contract_mining_v2",
    "failures":1,
    "consecutiveFailures":1,
    "successes":0,
    "executionObserved":True,
    "causalExerciseObserved":False,
    "lastOutcome":"rejected",
    "lastReason":"safety_gate:no_playable_proof",
    "strategyImplementationFingerprint":media_stall["strategyImplementationFingerprint"],
}
media_stall_with_foreign_negative=plan(
    [foreign_doc_no_exercise,media_stall_row],
    "learning",
    candidate_override=media_candidate,
    result_override=media_result,
)
assert media_stall_with_foreign_negative["postExhaustionStrategyProfile"]=="document_request_contract_mining_v2",media_stall_with_foreign_negative
assert media_stall_with_foreign_negative["allowedProfiles"]==["document_request_contract_mining_v2"],media_stall_with_foreign_negative


# Fast Repair must not turn a rejected child-only identity regression into the
# parent failure class. The wrong streams disappear with the discarded child;
# the unchanged parent remains on its current terminal-media cause.
identity_frontier={
    "providerId":"synthetic-generation",
    "failureClass":"transport_blocked",
    "experimentVariant":4,
    "experimentGeneration":2,
    "profile":"player_media_extractor_v1",
    "failures":1,
    "consecutiveFailures":1,
    "successes":0,
    "executionObserved":True,
    "lastOutcome":"rejected",
    "lastReason":"required_category_playable_proof:anime",
    "lastExecutionEvidence":{
        "streamsReturnedBefore":0,
        "streamsReturnedAfter":11,
        "streamsPlayableBefore":0,
        "streamsPlayableAfter":0,
        "identityContradictionsBefore":0,
        "identityContradictionsAfter":30,
        "explorationReason":"exploration_introduced_identity_contradiction",
    },
}
identity_stall={
    "providerId":"synthetic-generation",
    "failureClass":"content_identity_gap",
    "experimentVariant":0,
    "experimentGeneration":1,
    "profile":"identity_alias_search_traversal_v1",
    "failures":1,
    "consecutiveFailures":1,
    "successes":0,
    "executionObserved":True,
    "lastOutcome":"rejected",
    "lastReason":"safety_gate:no_playable_proof",
    "lastExecutionEvidence":{
        "explorationReason":"exploration_request_amplification_without_frontier",
    },
}
identity_fast=plan(
    [identity_frontier,identity_stall],
    "repair",
    exploration_chain=True,
)
assert identity_fast["derivedFailureClass"]=="chain_terminal_gap",identity_fast
assert identity_fast["failureClass"]=="chain_terminal_gap",identity_fast
assert identity_fast["executionOutcomeFailureApplied"] is False,identity_fast
assert identity_fast["executionOutcomeSourceProfile"]=="player_media_extractor_v1",identity_fast
assert identity_fast["executionOutcomePreferredSelected"] is False,identity_fast
assert "identity_alias_search_traversal_v1" not in identity_fast["allowedProfiles"],identity_fast

stalled_route=[
    *route_base[:-1],
    route_row(4,5,"exploration_request_amplification_without_frontier"),
]
stalled_route_plan=plan(stalled_route, "learning", candidate_override=route_candidate)
assert stalled_route_plan["baseExperimentExhausted"] is True, stalled_route_plan
assert stalled_route_plan["postExhaustionStrategyProfile"]=="runtime_response_salvage_v1", stalled_route_plan
assert stalled_route_plan["postExhaustionStrategyMethod"]=="successful-runtime-response-salvage", stalled_route_plan
assert stalled_route_plan["allowedProfiles"]==["runtime_response_salvage_v1"], stalled_route_plan

# Reproduce the planner contract against retained, *real* executed-negative
# run metadata (not a made-up playback fixture). Its plan executed the base
# runtime, despite the promoter requesting terminal_transition_graph_v9.
# This archive is a diagnosis, never a terminal media or success oracle.
retained=json.loads(
    (ROOT/"automation/provider-brain-repair-42414140056.json").read_text(encoding="utf-8")
)
assert retained["processedProviders"]==["allanime"] and retained["acceptedRepairCount"]==0
prior_plans=[
    plan for wave in retained.get("waves", [])
    for batch in wave.get("batches", [])
    for plan in (batch.get("brain", {}).get("plans", {}) or {}).values()
]
assert len(prior_plans)==1, prior_plans
prior=prior_plans[0]
assert prior["failureClass"]=="chain_terminal_gap", prior
assert prior["baseExperimentExhausted"] is False, prior
assert prior["postExhaustionStrategyProfile"]=="", prior
assert prior["allowedProfiles"]==["adaptive_runtime_recovery"], prior

# Real FORCE run 42414140056 was dispatched with terminal_transition_graph_v9
# but used adaptive_runtime_recovery because the production base variants were
# not exhausted. The representative must exercise the newly promoted executor
# itself, without granting any playback/publication authority.
early_force=plan([], "repair", "terminal_transition_graph_v9", exploration_chain=True)
assert early_force["baseExperimentExhausted"] is False, early_force
assert early_force["forcePreferredSelected"] is True, early_force
assert early_force["postExhaustionStrategyProfile"]=="terminal_transition_graph_v9", early_force
assert early_force["allowedProfiles"]==["terminal_transition_graph_v9"], early_force
assert early_force["repairScope"]=="learning", early_force
assert early_force["repairType"]=="evolved_strategy", early_force
assert early_force["action"]=="probe-targeted-repair", early_force
assert early_force["learningDisposition"]=="execute_bounded_evolved_strategy", early_force

# A normal Repair run, an unknown invented profile, or a non-exploratory call
# must not receive the FORCE override. A previously executed and rejected
# v9 must not silently fall back to another post-exhaustion vN before the
# ordinary base family is exhausted.
for nonforce in (
    plan([], "repair", "terminal_transition_graph_v9"),
    plan([], "repair", "invented_untrusted_v500", exploration_chain=True),
    plan([], "repair", "", exploration_chain=True),
    plan([], "learning", "terminal_transition_graph_v9", exploration_chain=True),
):
    assert nonforce["forcePreferredSelected"] is False, nonforce
    assert nonforce["postExhaustionStrategyProfile"]=="", nonforce
    assert "terminal_transition_graph_v9" not in nonforce["allowedProfiles"], nonforce

executed_force_failure = {
    **row(0), "profile":"terminal_transition_graph_v9",
    "failureClass":"chain_terminal_gap", "lastOutcome":"rejected",
    "executionObserved":True, "consecutiveFailures":1,
}
blocked_force=plan(
    [executed_force_failure], "repair", "terminal_transition_graph_v9",
    exploration_chain=True,
)
assert blocked_force["forcePreferredSelected"] is False, blocked_force
assert blocked_force["postExhaustionStrategyProfile"]=="", blocked_force
assert "terminal_transition_graph_v9" not in blocked_force["allowedProfiles"], blocked_force

# v0-v3 historical failures remain authoritative. Old v4 belongs to generation 1
# and must not exhaust materially new generation 2 semantics.
old=[row(0),row(1),row(2),row(3),row(4,1)]
fresh=plan(old)
assert fresh["experimentVariant"]==4,fresh
assert fresh["experimentGeneration"]==2,fresh
assert fresh["experimentExhausted"] is False,fresh
assert fresh["action"]=="probe-targeted-repair",fresh
assert fresh["allowedProfiles"]==["chain_terminal_extractor_v1"],fresh
assert fresh["negativeMemoryMatches"]==5,fresh

# Once the current generation itself fails, all five variants are exhausted again.
exhausted=plan([*old,row(4,2)])
assert exhausted["experimentExhausted"] is True,exhausted
assert exhausted["experimentGeneration"]==2,exhausted
assert exhausted["repairScope"]=="deferred",exhausted
assert exhausted["action"]=="deferred_retry",exhausted
assert exhausted["experimentGenerationLimit"]==2,exhausted


# A newly promoted FORCE executor must be reported selected even after base
# generations exhaust; the real 42416717760 silently chose v8 instead of v9.
exhausted_preferred=plan(
    [*old,row(4,2)], "repair", "terminal_transition_graph_v9",
    exploration_chain=True,
)
assert exhausted_preferred["baseExperimentExhausted"] is True, exhausted_preferred
assert exhausted_preferred["forcePreferredRequested"]=="terminal_transition_graph_v9", exhausted_preferred
assert exhausted_preferred["forcePreferredSelected"] is True, exhausted_preferred
assert exhausted_preferred["postExhaustionStrategyProfile"]=="terminal_transition_graph_v9", exhausted_preferred
assert exhausted_preferred["allowedProfiles"]==["terminal_transition_graph_v9"], exhausted_preferred

# Learning owns bounded strategy evolution after production g2 is exhausted.
# Each failed final generation advances to a genuinely new generation until the
# configured limit, then turns into explicit architecture debt.
learning_g3=plan([*old,row(4,2)],"learning")
assert learning_g3["experimentVariant"]==4,learning_g3
assert learning_g3["experimentGeneration"]==3,learning_g3
assert learning_g3["experimentExhausted"] is False,learning_g3
assert learning_g3["action"]=="probe-targeted-repair",learning_g3
assert learning_g3["experimentGenerationLimit"]==5,learning_g3

learning_g4=plan([*old,row(4,2),row(4,3)],"learning")
assert learning_g4["experimentGeneration"]==4,learning_g4
assert learning_g4["experimentExhausted"] is False,learning_g4

learning_g5=plan([*old,row(4,2),row(4,3),row(4,4)],"learning")
assert learning_g5["experimentGeneration"]==5,learning_g5
assert learning_g5["experimentExhausted"] is False,learning_g5

# After the bounded g2..g5 family is exhausted, Learning must not stop at a
# label-only architecture gap. It enters a finite second-order strategy family
# with its own profile identity and method.
base_exhausted=[*old,row(4,2),row(4,3),row(4,4),row(4,5)]
learning_escalated=plan(base_exhausted,"learning")
assert learning_escalated["experimentGeneration"]==5,learning_escalated
assert learning_escalated["baseExperimentExhausted"] is True,learning_escalated
assert learning_escalated["experimentExhausted"] is False,learning_escalated
assert learning_escalated["strategyEscalated"] is True,learning_escalated
assert learning_escalated["postExhaustionStrategyProfile"]=="terminal_transition_graph_v1",learning_escalated
assert learning_escalated["postExhaustionStrategyMethod"]=="terminal-response-transition-graph",learning_escalated
assert learning_escalated["repairType"]=="evolved_strategy",learning_escalated
assert learning_escalated["action"]=="probe-targeted-repair",learning_escalated
assert learning_escalated["allowedProfiles"]==["terminal_transition_graph_v1"],learning_escalated
assert learning_escalated["learningDisposition"]=="execute_bounded_evolved_strategy",learning_escalated

# When a new Brain architecture is explicitly promoted, its exact strategy
# must be replayed first on the representative, not buried after many older
# strategies. It is still subject to both causal membership and executed
# negative memory; an unavailable profile cannot be forced.
preferred=plan(base_exhausted,"learning","terminal_request_program_inference_v1")
assert preferred["postExhaustionStrategyProfile"]=="terminal_request_program_inference_v1",preferred
unknown=plan(base_exhausted,"learning","invented_unsafe_provider_v9")
assert unknown["postExhaustionStrategyProfile"]=="terminal_transition_graph_v1",unknown

terminal_fp=learning_escalated["strategyImplementationFingerprint"]
assert len(terminal_fp)==64 and all(ch in "0123456789abcdef" for ch in terminal_fp),learning_escalated

# Legacy negative memory without an implementation fingerprint is fail-closed:
# the profile id already failed. Materially new behavior must use a new profile
# generation/id rather than silently resurrecting the same v1 implementation.
stale_first_escalation_failed={
    **row(4,5),
    "profile":"terminal_transition_graph_v1",
    # Only executed negative evidence can exhaust a strategy. Without this
    # field the planner correctly treats the row as an unexecuted proposal.
    "executionObserved":True,
}
stale_retry=plan([*base_exhausted,stale_first_escalation_failed],"learning")
# terminal_transition_graph_v2 is now a genuinely installed executable
# successor. It must be replayed with actual evidence BEFORE progressing to
# terminal_request_program_inference_v1.
assert stale_retry["postExhaustionStrategyProfile"]=="terminal_transition_graph_v2",stale_retry
assert stale_retry["allowedProfiles"]==["terminal_transition_graph_v2"],stale_retry
assert stale_retry["strategyImplementationFingerprint"]
assert stale_retry["postExhaustionStrategyProfile"]!="terminal_transition_graph_v1",stale_retry

unobserved_retry=plan([*base_exhausted,{**stale_first_escalation_failed,"executionObserved":False}],"learning")
assert unobserved_retry["postExhaustionStrategyProfile"]=="terminal_transition_graph_v1",unobserved_retry

first_escalation_failed={
    **stale_first_escalation_failed,
    "strategyImplementationFingerprint":terminal_fp,
}
# An evolving Brain may install materially different siblings, but a sequence
# of vN labels is not an unlimited causal search. Three executed implementations
# of the generic evolved-transition method must rotate to another method.
installed_v2_failed={
    **row(4,5),
    "profile":"terminal_transition_graph_v2",
    "executionObserved":True,
    "strategyImplementationFingerprint":stale_retry["strategyImplementationFingerprint"],
}
v3=plan([*base_exhausted,first_escalation_failed,installed_v2_failed],"learning")
assert v3["postExhaustionStrategyProfile"]=="terminal_transition_graph_v3",v3
v3_failed={
    **row(4,5),
    "failureClass":str(v3.get("postExhaustionSourceFailureClass") or "chain_terminal_gap"),
    "profile":"terminal_transition_graph_v3",
    "executionObserved":True,
    "strategyImplementationFingerprint":v3["strategyImplementationFingerprint"],
}
v4=plan([*base_exhausted,first_escalation_failed,installed_v2_failed,v3_failed],"learning")
assert v4["postExhaustionStrategyProfile"]=="terminal_transition_graph_v4",v4
v4_failed={
    **row(4,5),
    "failureClass":str(v4.get("postExhaustionSourceFailureClass") or "chain_terminal_gap"),
    "profile":"terminal_transition_graph_v4",
    "executionObserved":True,
    "strategyImplementationFingerprint":v4["strategyImplementationFingerprint"],
}
terminal_graph_failures=[installed_v2_failed,v3_failed,v4_failed]
seen_graph_profiles={
    "terminal_transition_graph_v1","terminal_transition_graph_v2",
    "terminal_transition_graph_v3","terminal_transition_graph_v4",
}
# Normal Learning must now switch tools instead of burning v5..v14.
learning_escalated_2=plan([*base_exhausted,first_escalation_failed,*terminal_graph_failures],"learning")
assert learning_escalated_2["experimentExhausted"] is False,learning_escalated_2
assert learning_escalated_2["postExhaustionStrategyProfile"]=="terminal_request_program_inference_v1",learning_escalated_2
# A newly promoted exact FORCE profile remains entitled to one representative
# replay even when its broad method family already consumed the normal budget.
forced_v5=plan(
    [*base_exhausted,first_escalation_failed,*terminal_graph_failures],
    "learning","terminal_transition_graph_v5",
)
assert forced_v5["postExhaustionStrategyProfile"]=="terminal_transition_graph_v5",forced_v5
assert forced_v5["forcePreferredRequested"]=="terminal_transition_graph_v5",forced_v5
assert learning_escalated_2["allowedProfiles"]==["terminal_request_program_inference_v1"],learning_escalated_2
request_fp=learning_escalated_2["strategyImplementationFingerprint"]
assert len(request_fp)==64 and request_fp!=terminal_fp,learning_escalated_2

second_escalation_failed={
    **row(4,5),
    "profile":"terminal_request_program_inference_v1",
    "executionObserved":True,
    "strategyImplementationFingerprint":request_fp,
}
already_failed_preference=plan(
    [*base_exhausted,first_escalation_failed,*terminal_graph_failures,second_escalation_failed],
    "learning","terminal_request_program_inference_v1",
)
assert already_failed_preference["postExhaustionStrategyProfile"]!="terminal_request_program_inference_v1",already_failed_preference
after_second=plan([*base_exhausted,first_escalation_failed,*terminal_graph_failures,second_escalation_failed],"learning")
assert after_second["experimentExhausted"] is False,after_second
assert after_second["postExhaustionStrategyProfile"]=="runtime_response_salvage_v1",after_second
assert after_second["allowedProfiles"]==["runtime_response_salvage_v1"],after_second
salvage_fp=after_second["strategyImplementationFingerprint"]
assert len(salvage_fp)==64 and salvage_fp not in {terminal_fp,request_fp},after_second

third_escalation_failed={
    **row(4,5),
    "profile":"runtime_response_salvage_v1",
    "executionObserved":True,
    "strategyImplementationFingerprint":salvage_fp,
}
after_third=plan(
    [*base_exhausted,first_escalation_failed,*terminal_graph_failures,second_escalation_failed,third_escalation_failed],
    "learning",
)
assert after_third["experimentExhausted"] is False,after_third
assert after_third["postExhaustionStrategyProfile"]=="document_request_contract_mining_v1",after_third
assert after_third["allowedProfiles"]==["document_request_contract_mining_v1"],after_third
document_fp=after_third["strategyImplementationFingerprint"]
assert len(document_fp)==64 and document_fp not in {terminal_fp,request_fp,salvage_fp},after_third

fourth_escalation_failed={
    **row(4,5),
    "profile":"document_request_contract_mining_v1",
    "executionObserved":True,
    "strategyImplementationFingerprint":document_fp,
}
# Causal-family evolution may legitimately discover additional terminal-media
# executors owned by sibling failure labels (for example media_extraction_gap).
# Exhaust every distinct implementation before declaring architecture debt.
evolved_memory=[
    *base_exhausted,
    first_escalation_failed,
    *terminal_graph_failures,
    second_escalation_failed,
    third_escalation_failed,
    fourth_escalation_failed,
]
seen_evolved_profiles={
    *seen_graph_profiles,
    "terminal_request_program_inference_v1",
    "runtime_response_salvage_v1",
    "document_request_contract_mining_v1",
}
learning_exhausted=None
for _attempt in range(24):
    learning_exhausted=plan(evolved_memory,"learning")
    assert learning_exhausted["experimentGeneration"]==5,learning_exhausted
    assert learning_exhausted["baseExperimentExhausted"] is True,learning_exhausted
    if not learning_exhausted.get("strategyEscalated"):
        break
    profile=learning_exhausted.get("postExhaustionStrategyProfile") or ""
    implementation_fp=learning_exhausted.get("strategyImplementationFingerprint") or ""
    source_failure=learning_exhausted.get("postExhaustionSourceFailureClass") or "chain_terminal_gap"
    assert profile and implementation_fp,learning_exhausted
    seen_evolved_profiles.add(profile)
    failed_row={
        **row(4,5),
        "failureClass":source_failure,
        "profile":profile,
        "executionObserved":True,
        "strategyImplementationFingerprint":implementation_fp,
    }
    evolved_memory.append(failed_row)
else:
    raise AssertionError(("causal-family evolved strategies did not exhaust",learning_exhausted))
assert learning_exhausted is not None
assert "player_protocol_family_replay_v1" in seen_evolved_profiles,seen_evolved_profiles
assert learning_exhausted["experimentExhausted"] is True,learning_exhausted
assert learning_exhausted["strategyEscalated"] is False,learning_exhausted
assert learning_exhausted["repairScope"]=="learning",learning_exhausted
assert learning_exhausted["repairType"]=="architecture_gap",learning_exhausted
assert learning_exhausted["action"]=="collect-more-evidence",learning_exhausted
assert learning_exhausted["exitReason"]=="learning_generations_exhausted",learning_exhausted
assert learning_exhausted["learningDisposition"]=="propose_new_or_evolved_core_type",learning_exhausted

# Python memory plumbing must preserve old rows as generation 1 and explicit new rows as 2.
spec=importlib.util.spec_from_file_location("brain_runtime",ROOT/"scripts/brain_repair_runtime.py")
assert spec and spec.loader
brain=importlib.util.module_from_spec(spec)
spec.loader.exec_module(brain)
with tempfile.TemporaryDirectory() as td:
    path=Path(td)/"memory.json"
    path.write_text(json.dumps({"schemaVersion":1,"entries":[row(4,1),row(4,2)]}),encoding="utf-8")
    prior=brain.REPAIR_MEMORY_PATH
    brain.REPAIR_MEMORY_PATH=path
    try:
        sent=brain.planner_negative_memory("repair")
    finally:
        brain.REPAIR_MEMORY_PATH=prior
    assert [x["experimentGeneration"] for x in sent]==[1,2],sent
    # The same final generation failed BEFORE creating executable bytes:
    # production must not debit it as a rejected playable-media experiment.
    path.write_text(json.dumps({
        "schemaVersion":1,
        "entries":[row(4,1),{
            **row(4,2), "lastOutcome":"not_generated",
            "lastReason":"candidate_generation_failed",
            "executionObserved":False,
        }],
    }),encoding="utf-8")
    prior=brain.REPAIR_MEMORY_PATH
    brain.REPAIR_MEMORY_PATH=path
    try:
        unexecuted_filtered=brain.planner_negative_memory("repair")
        generation_learning=brain.planner_negative_memory("learning")
    finally:
        brain.REPAIR_MEMORY_PATH=prior
    assert [x["experimentGeneration"] for x in unexecuted_filtered]==[1],unexecuted_filtered
    assert [x["experimentGeneration"] for x in generation_learning]==[1,2],generation_learning
    assert generation_learning[1]["generationAttemptObserved"] is True,generation_learning

# Provider experience may expose only bounded causal shape to the planner.
# A proven executable JSON search recipe with no terminal recipe/value plan
# must exercise the installed request-program inference Bloc before a fresh LLM
# hypothesis. Once that exact implementation is executed-negative, the advisor
# may take ownership; the deterministic Bloc must not loop.
with tempfile.TemporaryDirectory() as td:
    td=Path(td)
    experience=td/"experience.json"
    experience.write_text(json.dumps({
        "providers":{
            "synthetic-generation":{
                "requestRecipes":[{
                    "executable":True,
                    "role":"search",
                    "response":"json",
                    "origin":"https://secret.example",
                    "route":"/api/search?token=secret",
                    "headerNames":["authorization","cookie"],
                    "body":{"token":"secret"},
                    "streamProof":False,
                }],
                "hasProviderValuePlan":False,
                "hasApiRecipe":False,
                "hasSearchRequestPlan":False,
            }
        }
    }),encoding="utf-8")
    original_experience=brain.EXPERIENCE_PATH
    brain.EXPERIENCE_PATH=experience
    try:
        experience_prior=brain._provider_experience_prior("synthetic-generation")
        planner_candidate=brain._planner_candidate({
            "canonical_id":"synthetic-generation",
            "metadata":{"supportedTypes":["anime"]},
            "clean_provider_model":{},
        })
    finally:
        brain.EXPERIENCE_PATH=original_experience

assert experience_prior=={
    "role":"provider-repair-experience-prior",
    "proofAuthority":False,
    "executionAuthority":False,
    "structuredSearchRecipePresent":True,
    "terminalRecipePresent":False,
    "providerValuePlanPresent":False,
    "apiRecipePresent":False,
    "searchRequestPlanPresent":False,
    "requestRecipeRoles":["search"],
    "requestRecipeResponses":["json"],
},experience_prior
assert planner_candidate["experiencePrior"]==experience_prior,planner_candidate
serialized_prior=json.dumps(experience_prior,sort_keys=True).lower()
assert "https://" not in serialized_prior and "/api/" not in serialized_prior
assert "authorization" not in serialized_prior and "cookie" not in serialized_prior
assert "secret" not in serialized_prior

advisor=[{
    "providerId":"synthetic-generation",
    "failureClass":"chain_terminal_gap",
    "targetLayer":"provider",
    "strategy":"fresh-terminal-advisor",
    "profile":"chain_terminal_extractor_v1",
    "confidence":0.97,
    "priorOnly":True,
    "experiment":{"routePolicy":"owned_only"},
    "experimentFingerprint":"a"*64,
    "guidanceKind":"persistent-learning",
}]
structured_candidate={**candidate,"experiencePrior":experience_prior}
structured_first=plan(
    base_exhausted,
    "learning",
    candidate_override=structured_candidate,
    llm_guidance=advisor,
)
assert structured_first["structuredExperiencePriorPresent"] is True,structured_first
assert structured_first["structuredSearchTransitionGapEligible"] is True,structured_first
assert structured_first["structuredExperiencePreferredSelected"] is True,structured_first
assert structured_first["postExhaustionStrategyProfile"]=="search_response_route_binding_v1",structured_first
assert structured_first["allowedProfiles"]==["search_response_route_binding_v1"],structured_first
assert structured_first["llmAdvisorApplied"] is False,structured_first
binding_fp=structured_first["strategyImplementationFingerprint"]
assert len(binding_fp)==64,structured_first

without_prior=plan(
    base_exhausted,
    "learning",
    candidate_override=candidate,
    llm_guidance=advisor,
)
assert without_prior["structuredExperiencePreferredSelected"] is False,without_prior
assert without_prior["llmAdvisorApplied"] is True,without_prior
assert without_prior["allowedProfiles"]==["chain_terminal_extractor_v1"],without_prior

binding_negative={
    **row(4,5),
    "profile":"search_response_route_binding_v1",
    "executionObserved":True,
    "causalExerciseObserved":True,
    "strategyImplementationFingerprint":binding_fp,
    "lastOutcome":"rejected",
}
after_binding_negative=plan(
    [*base_exhausted,binding_negative],
    "learning",
    candidate_override=structured_candidate,
    llm_guidance=advisor,
)
assert after_binding_negative["structuredExperiencePreferredSelected"] is True,after_binding_negative
assert after_binding_negative["postExhaustionStrategyProfile"]=="terminal_request_program_inference_v1",after_binding_negative
assert after_binding_negative["allowedProfiles"]==["terminal_request_program_inference_v1"],after_binding_negative
assert after_binding_negative["llmAdvisorApplied"] is False,after_binding_negative
request_fp=after_binding_negative["strategyImplementationFingerprint"]
assert len(request_fp)==64 and request_fp!=binding_fp,after_binding_negative

request_negative={
    **row(4,5),
    "profile":"terminal_request_program_inference_v1",
    "executionObserved":True,
    "causalExerciseObserved":True,
    "strategyImplementationFingerprint":request_fp,
    "lastOutcome":"rejected",
}
after_structured_negatives=plan(
    [*base_exhausted,binding_negative,request_negative],
    "learning",
    candidate_override=structured_candidate,
    llm_guidance=advisor,
)
assert after_structured_negatives["structuredExperiencePreferredSelected"] is False,after_structured_negatives
assert after_structured_negatives["postExhaustionStrategyProfile"]!="terminal_request_program_inference_v1",after_structured_negatives
assert after_structured_negatives["postExhaustionStrategyProfile"]!="search_response_route_binding_v1",after_structured_negatives
assert after_structured_negatives["llmAdvisorApplied"] is True,after_structured_negatives
assert after_structured_negatives["allowedProfiles"]==["chain_terminal_extractor_v1"],after_structured_negatives

# Orchestrator exhaustion must use the same generation rule.
spec2=importlib.util.spec_from_file_location("brain_orchestrator",ROOT/"scripts/run_provider_brain_repair.py")
assert spec2 and spec2.loader
orch=importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(orch)
with tempfile.TemporaryDirectory() as td:
    td=Path(td)
    mem=td/"memory.json"
    pol=td/"policy.json"
    pol.write_text(json.dumps(policy),encoding="utf-8")
    original_mem,original_policy=orch.REPAIR_MEMORY,orch.BRAIN_POLICY
    orch.REPAIR_MEMORY,orch.BRAIN_POLICY=mem,pol
    summary={"plans":{"published:synthetic-generation":{
        "providerId":"synthetic-generation",
        "failureClass":"chain_terminal_gap",
        "signature":"sig",
        "allowedProfiles":["chain_terminal_extractor_v1"],
        "experimentVariant":4,
        "experimentGeneration":2,
        "experimentVariantCount":5,
    }}}
    memory_rows=[]
    for v in range(5):
        memory_rows.append({
            **row(v,1),
            "signature":"sig",
            "profile":"chain_terminal_extractor_v1" if v == 4 else "adaptive_runtime_recovery",
        })
    mem.write_text(json.dumps({"schemaVersion":1,"entries":memory_rows}),encoding="utf-8")
    try:
        assert "synthetic-generation" not in orch.exhausted_from_negative_memory(summary)
        memory_rows.append({
            **row(4,2),
            "signature":"sig",
            "profile":"chain_terminal_extractor_v1",
        })
        mem.write_text(json.dumps({"schemaVersion":1,"entries":memory_rows}),encoding="utf-8")
        assert "synthetic-generation" in orch.exhausted_from_negative_memory(summary)
    finally:
        orch.REPAIR_MEMORY,orch.BRAIN_POLICY=original_mem,original_policy

print("Brain final experiment generation contract passed")

# FORCE never turns a search-only census into a permanent search-only
# executor when the exact SAME parent already proved a safe player/script
# frontier. This is executable choice only, not media/proof authority.
force_parent = "a" * 64
force_profile = "external_player_script_request_bootstrap_v1"
force_candidate = {
    **candidate,
    "parentArtifactSha256": force_parent,
    "parentAuthority": "published-exact-current-bytes",
    "censusPrior": {
        "status": "NO PROOF", "dominantIssue": "provider_network_zero_result",
        "evidenceDepth": ["anime=lookup_only"],
    },
}
force_result = {
    "status": "no_streams",
    "evidence": {"streams_playable": 0, "streams_returned": 0},
    "tests": [{
        "fixture": {"mediaType": "anime", "category": "anime", "title": "Synthetic"},
        "failure_class": "content_lookup_completed_no_streams",
        "status": "no_streams",
        "network_observations": [{"stage": "search", "status": 200, "infrastructure": False}],
        "streams_playable": 0,
        "stream_count": 0,
    }],
}
safe_player_prior = {
    "providerId": "synthetic-generation",
    "parentArtifactSha256": force_parent,
    "parentAuthority": "published-exact-current-bytes",
    "failureClass": "media_extraction_gap",
    "profile": "player_media_extractor_v1",
    "lastObservedAt": "2026-11-29T20:00:00+00:00",
    "lastOutcome": "exploration_progress_nonpublishable",
    "failures": 1, "consecutiveFailures": 1, "successes": 0,
    "executionObserved": True, "causalExerciseObserved": True,
    "lastExecutionEvidence": {
        "identityContradictionsBefore": 0,
        "identityContradictionsAfter": 0,
    },
    "networkExecutionSummary": {
        "deepestStage": "player", "successfulPlayerResponseCount": 7,
        "playerScriptResourceCount": 14,
        "playerScriptResourceOrigins": ["same_origin", "cross_origin"],
        "playerScriptResourceLocations": ["src_attribute"],
    },
}
# Validate the real Python Learning→JS memory boundary, including privacy.
import sys as _force_sys
from unittest.mock import patch as _force_patch
_force_sys.path.insert(0, str(ROOT / "scripts"))
import brain_repair_runtime as _force_brain
with _force_patch.object(_force_brain, "repair_memory", return_value={
    "entries": [{**safe_player_prior, "networkExecutionSummary": {
        **safe_player_prior["networkExecutionSummary"],
        "privateScriptUrl": "https://private.invalid/script?token=private",
    }}],
}):
    bridged_memory = _force_brain.planner_negative_memory("deep")
assert len(bridged_memory) == 1, bridged_memory
assert "privateScriptUrl" not in json.dumps(bridged_memory), bridged_memory
assert bridged_memory[0]["networkExecutionSummary"]["successfulPlayerResponseCount"] == 7

def force_replay(rows, *, mode="deep", explore=True):
    return plan(rows, mode, preferred_profile=force_profile,
                exploration_chain=explore, candidate_override=force_candidate,
                result_override=force_result)

selected_force = force_replay(bridged_memory)
assert selected_force["forcePreferredRequested"] == force_profile, selected_force
assert selected_force["forcePreferredCausalBridge"] is True, selected_force
assert selected_force["forcePreferredSelected"] is True, selected_force
assert selected_force["postExhaustionStrategyProfile"] == force_profile, selected_force
assert selected_force["allowedProfiles"] == [force_profile], selected_force
assert selected_force["postExhaustionSourceFailureClass"] == "media_extraction_gap", selected_force

for invalid in [
    {**safe_player_prior, "parentArtifactSha256": "b" * 64},
    {**safe_player_prior, "executionObserved": False},
    {**safe_player_prior, "lastObservedAt": ""},
    {**safe_player_prior, "networkExecutionSummary": {
        **safe_player_prior["networkExecutionSummary"],
        "playerScriptResourceOrigins": ["cross_origin"],
    }},
    {**safe_player_prior, "networkExecutionSummary": {
        **safe_player_prior["networkExecutionSummary"],
        "successfulPlayerResponseCount": 0,
    }},
    {**safe_player_prior, "lastExecutionEvidence": {
        "identityContradictionsBefore": 0,
        "identityContradictionsAfter": 2,
    }},
]:
    refused = force_replay([invalid])
    assert refused["forcePreferredCausalBridge"] is False, refused
    assert refused["forcePreferredSelected"] is False, refused
    assert force_profile not in refused["allowedProfiles"], refused
normal = force_replay(bridged_memory, mode="repair", explore=False)
assert normal["forcePreferredSelected"] is False, normal
assert force_profile not in normal["allowedProfiles"], normal
# An executed negative with the SAME implementation remains blocked.
negative_same_impl = {
    **safe_player_prior,
    "profile": force_profile, "lastOutcome": "rejected",
    "strategyImplementationFingerprint": selected_force["strategyImplementationFingerprint"],
}
blocked_force = force_replay([*bridged_memory, negative_same_impl])
assert blocked_force["forcePreferredSelected"] is False, blocked_force
assert force_profile not in blocked_force["allowedProfiles"], blocked_force
print("FIELD_BRAIN_FORCE_PLAYER_FRONTIER_BRIDGE exact_parent=true same_origin=true "
      "identity_safe=true prefer_executable=true negative_memory_veto=true "
      "normal_repair_unchanged=true playback_authority=false")
