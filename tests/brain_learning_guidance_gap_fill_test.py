#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"fill_brain_learning_guidance_gaps.py"
spec=importlib.util.spec_from_file_location("fill_learning_guidance",SCRIPT)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

payload={
    "schemaVersion":2,
    "sourceSha":"1"*40,
    "brainLlmSha":"2"*40,
    "publicationAuthority":False,
    "directMutationAuthority":False,
    "proofAuthority":False,
    "rawMutationContentRetained":False,
    "minConfidence":0.8,
    "providerCount":0,
    "rows":[],
}
census={
    "repairQueue":["moviebox"],
    "providers":[{
        "provider":"moviebox",
        "status":"ROUTE PROVEN",
        "dominantIssue":"route_proven_gap",
        "evidenceDepth":["route_proven"],
    }],
}
memory={"entries":[]}
for index in range(3):
    memory["entries"].append({
        "providerId":"moviebox",
        "failureClass":"route_proven_gap",
        "profile":"proven_route_terminal_traversal_v1",
        "llmAdvisorExperimentFingerprint":f"{index+1:064x}",
        "experimentVariant":4,
        "experimentGeneration":2,
        "failures":1,
        "consecutiveFailures":1,
        "progresses":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"exploration_progress_nonpublishable",
        "lastReason":"required_category_playable_proof:movie",
    })

filled,added=mod.fill(
    payload,
    providers=["moviebox"],
    current_sha="3"*40,
    census=census,
    memory=memory,
)
assert added==["moviebox"],(filled,added)
assert filled["providerCount"]==1,filled
row=filled["rows"][0]
assert row["providerId"]=="moviebox",row
assert row["failureClass"]=="route_proven_gap",row
assert row["profile"]=="search_contract_inference_v1",row
assert row["strategy"]=="meta-gap-search-contract-fallback",row
assert row["priorOnly"] is True,row
assert len(row["experimentFingerprint"])==64,row
assert set(row)==mod.ROW_FIELDS,row
assert filled["sourceSha"]=="3"*40,filled

# Existing surviving guidance wins. Gap filling must not add a second advisor
# merely because another profile could be synthesized.
kept={**payload,"providerCount":1,"rows":[row]}
unchanged,added=mod.fill(
    kept,
    providers=["moviebox"],
    current_sha="3"*40,
    census=census,
    memory=memory,
)
assert added==[],(unchanged,added)
assert unchanged["rows"]==kept["rows"],(unchanged,kept)
assert unchanged["providerCount"]==kept["providerCount"],(unchanged,kept)
assert unchanged["sourceSha"]=="3"*40,unchanged

# Providers outside current Repair debt never receive synthetic guidance.
not_debt,added=mod.fill(
    payload,
    providers=["not-in-repair"],
    current_sha="3"*40,
    census=census,
    memory=memory,
)
assert added==[],(not_debt,added)
assert not_debt["providerCount"]==0,not_debt


# Cross-day Learning memory is causal input to the same synthesizer as canonical
# Repair memory. A fingerprint rejected only in previous Learning must not be
# presented again merely because automation/brain-repair-memory.json lags it.
cross_day={
    "experimentMemory":{"entries":[{
        "providerId":"moviebox",
        "failureClass":"route_proven_gap",
        "profile":"search_contract_inference_v1",
        "llmAdvisorExperimentFingerprint":"f"*64,
        "experimentVariant":4,
        "experimentGeneration":2,
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"inferior_to_selected_variant",
    }]}
}
repair={"entries":[{
    "providerId":"moviebox",
    "failureClass":"route_proven_gap",
    "profile":"proven_route_terminal_traversal_v1",
    "llmAdvisorExperimentFingerprint":"e"*64,
    "experimentVariant":4,
    "experimentGeneration":2,
    "failures":1,
    "consecutiveFailures":1,
    "successes":0,
    "executionObserved":True,
    "lastOutcome":"rejected",
    "lastReason":"required_category_playable_proof:movie",
}]}
merged=mod.merge_memory_payloads([cross_day,repair])
assert len(merged["entries"])==2,merged
assert {row["llmAdvisorExperimentFingerprint"] for row in merged["entries"]}=={"e"*64,"f"*64},merged

# Stronger regression: synthesize the actual first route-proven meta-gap,
# record exactly that fingerprint only in cross-day Learning memory, then
# require the same synthesizer to advance to a different experiment.
empty_first=mod.synthesize_rows(census=census,memory={"entries":[]},current_sha="3"*40,max_rows=128)
first_moviebox=next(row for row in empty_first if row["providerId"]=="moviebox")
cross_day_only={
    "experimentMemory":{"entries":[{
        "providerId":"moviebox",
        "failureClass":first_moviebox["failureClass"],
        "profile":first_moviebox["profile"],
        "llmAdvisorExperimentFingerprint":first_moviebox["experimentFingerprint"],
        "experimentVariant":4,
        "experimentGeneration":2,
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
        "executionObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"inferior_to_selected_variant",
    }]}
}
rotated_memory=mod.merge_memory_payloads([cross_day_only,{"entries":[]}])
rotated=mod.synthesize_rows(census=census,memory=rotated_memory,current_sha="3"*40,max_rows=128)
rotated_moviebox=next(row for row in rotated if row["providerId"]=="moviebox")
assert rotated_moviebox["experimentFingerprint"]!=first_moviebox["experimentFingerprint"],(
    first_moviebox,rotated_moviebox
)

# Real targeted #49512147098: Qwen covered two of four Learning-only
# providers, then negative-memory filtering dropped one. The deterministic
# gap filler was limited to repairQueue and emitted advanced=0 although all
# four were current, explicitly selected, executable CHAIN/LOOKUP debt.
learning_ids=["vidlink","frembed","reanime-to","documentary-area"]
learning_census={
    "repairQueue":[],
    "providers":[
        {
            "provider":provider,
            "status":"NO PROOF" if provider=="documentary-area" else "CHAIN REACHED",
            "dominantIssue":"provider_network_http_error" if provider=="documentary-area" else "provider_network_zero_result",
            "evidenceDepth":["movie=lookup_only"] if provider=="documentary-area" else ["movie=chain_reached"],
            "brainCheckRequired":True,
            "authorityAction":"REDISCOVER_SEARCH",
        } for provider in learning_ids
    ]+[
        {"provider":"disabled-example","status":"DISABLED","dominantIssue":"provider_network_zero_result",
         "evidenceDepth":["movie=chain_reached"],"brainCheckRequired":True,"authorityAction":"KEEP_DISABLED"},
        {"provider":"healthy-example","status":"FULL OK","dominantIssue":"none",
         "evidenceDepth":["movie=chain_reached"],"brainCheckRequired":True,"authorityAction":"KEEP_BACKEND"},
        {"provider":"waf-example","status":"NO PROOF","dominantIssue":"provider_waf_challenge",
         "evidenceDepth":["movie=chain_reached"],"brainCheckRequired":True,"authorityAction":"REDISCOVER_SEARCH"},
        {"provider":"harness-example","status":"HARNESS MISMATCH","dominantIssue":"provider_network_zero_result",
         "evidenceDepth":["movie=chain_reached"],"brainCheckRequired":True,"authorityAction":"REDISCOVER_SEARCH"},
        {"provider":"unowned-example","status":"CHAIN REACHED","dominantIssue":"provider_network_zero_result",
         "evidenceDepth":["movie=chain_reached"],"brainCheckRequired":False,"authorityAction":"REDISCOVER_SEARCH"},
    ],
}
blocked=["disabled-example","healthy-example","waf-example","harness-example","unowned-example"]
scope=mod.targeted_learning_synthesis_census(learning_census,learning_ids+blocked+["not-in-census"])
assert set(scope["repairQueue"])==set(learning_ids),scope["repairQueue"]
assert learning_census["repairQueue"]==[], "Learning may not alter durable Repair ownership"
# Even with a 1000-provider durable portfolio, exact explicit Learning
# selection is independent of alphabetical order and the 128-row synth cap.
wide_census={
    **learning_census,
    "repairQueue":[*(f"unrelated-{i:04d}" for i in range(1000)),"vidlink"],
}
wide_scope=mod.targeted_learning_synthesis_census(wide_census,["documentary-area","vidlink"])
assert wide_scope["repairQueue"]==["documentary-area","vidlink"],wide_scope["repairQueue"]
assert len(wide_census["repairQueue"])==1001,"no persisted queue mutation"
learning_filled,learning_added=mod.fill(
    payload,providers=learning_ids+blocked+["not-in-census"],
    current_sha="4"*40,census=learning_census,memory={"entries":[]},
)
assert set(learning_added)==set(learning_ids),(learning_added,learning_filled)
assert set(row["providerId"] for row in learning_filled["rows"])==set(learning_ids)
assert learning_filled["providerCount"]==4
assert learning_filled["publicationAuthority"] is False
assert learning_filled["directMutationAuthority"] is False
assert learning_filled["proofAuthority"] is False
report=mod.exhaustion_report(
    providers=learning_ids+blocked,current_sha="4"*40,
    census=learning_census,memory={"entries":[]},
)
assert report["exhaustedProviders"]==[],report
# Surviving, negative-memory-filtered Qwen guidance is the selected
# hypothesis. Deterministic synthesis supplies the other three only; do not
# stack redundant hypotheses for a covered provider and waste a Learning slot.
qwen_row=next(row for row in learning_filled["rows"] if row["providerId"]=="vidlink")
qwen_row={**qwen_row,
          "strategy":"discover-api-from-current-page-and-bundles",
          "profile":"search_contract_inference_v1",
          "experimentFingerprint":"a"*64}
kept_qwen={**payload,"providerCount":1,"rows":[qwen_row]}
mixed,mixed_added=mod.fill(
    kept_qwen,providers=learning_ids,current_sha="4"*40,
    census=learning_census,memory={"entries":[]},
)
assert set(mixed_added)==set(learning_ids)-{"vidlink"},mixed_added
assert mixed["providerCount"]==4,mixed
assert len([r for r in mixed["rows"] if r["providerId"]=="vidlink"])==1,mixed
assert mixed["rows"][0]==qwen_row,mixed

# A failed generated-executed candidate must advance the same Learning-only
# provider's next fingerprint, not replay the disallowed Qwen recipe.
first_vidlink=next(row for row in learning_filled["rows"] if row["providerId"]=="vidlink")
negative={
    "entries":[{
        "providerId":"vidlink","failureClass":first_vidlink["failureClass"],
        "profile":first_vidlink["profile"],
        "llmAdvisorExperimentFingerprint":first_vidlink["experimentFingerprint"],
        "experimentVariant":4,"experimentGeneration":2,
        "executionObserved":True,"failures":1,"consecutiveFailures":1,
        "successes":0,"lastOutcome":"rejected",
        "lastReason":"required_category_playable_proof:movie",
    }]
}
advanced,advanced_ids=mod.fill(
    payload,providers=["vidlink"],current_sha="4"*40,
    census=learning_census,memory=negative,
)
assert advanced_ids==["vidlink"],advanced_ids
assert advanced["rows"][0]["experimentFingerprint"]!=first_vidlink["experimentFingerprint"],(
    first_vidlink,advanced,
)

print("Brain Learning post-eviction gap-fill contract passed")
