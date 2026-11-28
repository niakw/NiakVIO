#!/usr/bin/env python3
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from brain_layers.declarative_gap_strategy import synthesize_rows
from brain_llm_experiment import fingerprint as experiment_fingerprint

census={
    "repairQueue":["alpha","beta","gamma","delta","epsilon","zeta"],
    "providers":[
        {"provider":"alpha","status":"CHAIN REACHED","dominantIssue":"provider_network_zero_result","evidenceDepth":["movie=chain_reached"]},
        {"provider":"beta","status":"NO PROOF","dominantIssue":"provider_waf_challenge","evidenceDepth":["movie=none"]},
        {"provider":"gamma","status":"CANDIDATE OK","dominantIssue":"provider_network_zero_result","evidenceDepth":["anime=lookup_only"]},
        {"provider":"delta","status":"REGRESSION PROVIDER","dominantIssue":"provider_network_exception","evidenceDepth":["anime=none"]},
        {"provider":"epsilon","status":"REGRESSION PROVIDER","dominantIssue":"provider_network_http_error×2","evidenceDepth":["movie=none","tv=none"]},
        {"provider":"zeta","status":"REGRESSION PROVIDER","dominantIssue":"timeout","evidenceDepth":["anime=none"]},
    ],
}
first=synthesize_rows(census=census,memory={"entries":[]},current_sha="a"*40)
assert [r["providerId"] for r in first]==["alpha","beta","delta","epsilon","gamma","zeta"]
assert {r["failureClass"] for r in first}=={"chain_terminal_gap","provider_transport_gap","candidate_replay_gap"}
assert next(r for r in first if r["providerId"]=="delta")["failureClass"]=="provider_transport_gap"
assert next(r for r in first if r["providerId"]=="epsilon")["failureClass"]=="provider_transport_gap"
assert next(r for r in first if r["providerId"]=="zeta")["failureClass"]=="provider_transport_gap"
assert all(r["guidanceKind"]=="meta-gap-synthesis" for r in first)
assert all(len(r["experimentFingerprint"])==64 for r in first)
failed={"entries":[{
    "providerId":"alpha",
    "profile":first[0]["profile"],
    "llmAdvisorExperimentFingerprint":first[0]["experimentFingerprint"],
    "consecutiveFailures":1,
    "executionObserved":True,
    "lastOutcome":"rejected",
}]}
second=synthesize_rows(census=census,memory=failed,current_sha="a"*40)
alpha=next(r for r in second if r["providerId"]=="alpha")
assert alpha["experimentFingerprint"] != first[0]["experimentFingerprint"]

# Legacy no-child debt never exhausts an LLM experiment, even if a broken
# historical writer marked it executed. Do not convert counters into proof.
for outcome in ("profile_unavailable", "not_generated"):
    contradictory={"entries":[{
        **failed["entries"][0],
        "lastOutcome":outcome,
        "executionObserved":True,
        "consecutiveFailures":9,
    }]}
    fresh=synthesize_rows(census=census,memory=contradictory,current_sha="a"*40)
    target=next(row for row in fresh if row["providerId"]=="alpha")
    assert target["experimentFingerprint"]==first[0]["experimentFingerprint"],(outcome,target)



# Three distinct executed attempts of one executor are enough. Learning must
# rotate executor family instead of inventing a fourth parameter permutation
# of the same profile.
alpha_first=next(r for r in first if r["providerId"]=="alpha")
bounded_memory={"entries":[
    {
        "providerId":"alpha",
        "failureClass":alpha_first["failureClass"],
        "profile":alpha_first["profile"],
        "llmAdvisorExperimentFingerprint":str(i)*64,
        "consecutiveFailures":1,
        "failures":1,
        "successes":0,
        "executionObserved":True,
    }
    for i in (1,2,3)
]}
rotated=synthesize_rows(census=census,memory=bounded_memory,current_sha="a"*40)
alpha_rotated=next(r for r in rotated if r["providerId"]=="alpha")
assert alpha_rotated["profile"] != alpha_first["profile"], (alpha_first,alpha_rotated)
assert alpha_rotated["profile"]=="player_media_extractor_v1",alpha_rotated

# Causal-class drift must not reset an already-executed executor family. This is
# the representative Moviebox shape: census says route_proven_gap while current
# sandbox evidence says transport_blocked. Three executed proven-route attempts
# under the sibling class must make route_proven synthesis rotate to search
# contract inference instead of replaying proven-route again.
route_census={
    "repairQueue":["moviebox-like"],
    "providers":[{
        "provider":"moviebox-like",
        "status":"ROUTE PROVEN",
        "dominantIssue":"provider_network_zero_result",
        "evidenceDepth":["movie=route_proven","tv=route_proven"],
    }],
}
route_memory={"entries":[
    {
        "providerId":"moviebox-like",
        "failureClass":"transport_blocked",
        "profile":"proven_route_terminal_traversal_v1",
        "llmAdvisorExperimentFingerprint":str(i)*64,
        "executionObserved":True,
        "consecutiveFailures":1,
        "failures":1,
        "progresses":1,
        "successes":0,
    }
    for i in (1,2,3)
]}
route_rotated=synthesize_rows(census=route_census,memory=route_memory,current_sha="a"*40)
route_row=next(r for r in route_rotated if r["providerId"]=="moviebox-like")
assert route_row["failureClass"]=="route_proven_gap",route_row
assert route_row["profile"]=="search_contract_inference_v1",route_row

# The same family semantics apply to terminal/media class drift.
terminal_census={
    "repairQueue":["terminal-like"],
    "providers":[{
        "provider":"terminal-like",
        "status":"CHAIN REACHED",
        "dominantIssue":"provider_network_zero_result",
        "evidenceDepth":["movie=chain_reached"],
    }],
}
terminal_memory={"entries":[
    {
        "providerId":"terminal-like",
        "failureClass":"media_extraction_gap",
        "profile":"chain_terminal_extractor_v1",
        "llmAdvisorExperimentFingerprint":str(i)*64,
        "executionObserved":True,
        "consecutiveFailures":1,
        "failures":1,
        "successes":0,
    }
    for i in (4,5,6)
]}
terminal_rotated=synthesize_rows(census=terminal_census,memory=terminal_memory,current_sha="a"*40)
terminal_row=next(r for r in terminal_rotated if r["providerId"]=="terminal-like")
assert terminal_row["failureClass"]=="chain_terminal_gap",terminal_row
assert terminal_row["profile"]=="player_media_extractor_v1",terminal_row

# Executed Repair diagnosis outranks a coarse census lifecycle floor. This
# models AnimeVost-FR: census still says ROUTE PROVEN while current Repair has
# repeatedly executed terminal-media variant coverage attempts.
repair_specific_census={
    "repairQueue":["omega"],
    "providers":[{
        "provider":"omega",
        "status":"ROUTE PROVEN",
        "dominantIssue":"provider_network_zero_result",
        "evidenceDepth":["anime=route_proven"],
    }],
}
repair_specific_memory={"entries":[
    {
        "providerId":"omega",
        "failureClass":"variant_coverage_gap",
        "profile":"player_media_extractor_v1",
        "llmAdvisorExperimentFingerprint":str(i)*64,
        "experimentVariant":4,
        "experimentGeneration":2,
        "failures":1,
        "consecutiveFailures":1,
        "progresses":1,
        "successes":0,
        "executionObserved":True,
    }
    for i in (1,2,3)
]}
repair_specific=synthesize_rows(
    census=repair_specific_census,
    memory=repair_specific_memory,
    current_sha="a"*40,
)
omega=next(r for r in repair_specific if r["providerId"]=="omega")
assert omega["failureClass"]=="variant_coverage_gap",omega
assert omega["profile"]=="chain_terminal_extractor_v1",omega

# A non-executed hypothesis cannot override the census floor.
repair_specific_memory["entries"][0]["executionObserved"]=False
repair_specific_memory["entries"]=repair_specific_memory["entries"][:1]
nonexecuted=synthesize_rows(
    census=repair_specific_census,
    memory=repair_specific_memory,
    current_sha="a"*40,
)
omega_nonexecuted=next(r for r in nonexecuted if r["providerId"]=="omega")
assert omega_nonexecuted["failureClass"]=="route_proven_gap",omega_nonexecuted


# Chronological executed-child evidence must beat arbitrary experiment generations.
from brain_layers.declarative_gap_strategy import _latest_failure_by_provider

old={"providerId":"alpha","failureClass":"chain_terminal_gap","executionObserved":True,"experimentGeneration":5,"lastOutcome":"rejected","lastObservedAt":"2026-11-28T08:00:00Z"}
new={**old,"failureClass":"content_identity_gap","experimentGeneration":1,"lastObservedAt":"2026-11-28T10:00:00+01:00"}
def choose(*rows):
    return _latest_failure_by_provider({"entries":list(rows)})

assert choose(old,new)==choose(new,old)=={"alpha":"content_identity_gap"}
assert choose({**old,"lastObservedAt":"invalid","experimentGeneration":99},new)=={"alpha":"content_identity_gap"}
assert choose(old,{**new,"lastOutcome":"not_generated"})=={"alpha":"chain_terminal_gap"}
assert choose(old,{**new,"causalExerciseObserved":False})=={"alpha":"chain_terminal_gap"}
assert choose(old,{**new,"harnessParentContradiction":True})=={"alpha":"chain_terminal_gap"}
assert choose(old,{**new,"lastOutcome":"executed_inconclusive"})=={"alpha":"chain_terminal_gap"}
assert choose(old,{**new,"lastOutcome":"accepted"})=={}
assert choose(old,{**new,"lastObservedAt":"2026-11-28T09:00:00+01:00"})=={}
assert choose(old,{**new,"lastObservedAt":"2026-11-28T09:00:00"})=={"alpha":"chain_terminal_gap"}
assert choose({**old,"lastObservedAt":""},{**new,"lastObservedAt":""})=={"alpha":"chain_terminal_gap"}
assert choose({**old,"lastObservedAt":""},{**new,"lastObservedAt":"","lastSeenAt":"2026-11-29T09:00:00Z"})=={"alpha":"chain_terminal_gap"}

# Exercise the actual meta-gap synthesis caller as well as the selector.
for order in ([old,new],[new,old]):
    chronological=synthesize_rows(census=census,memory={"entries":order},current_sha="a"*40)
    assert next(r for r in chronological if r["providerId"]=="alpha")["failureClass"]=="content_identity_gap"
ambiguous=synthesize_rows(census=census,memory={"entries":[old,{**new,"lastObservedAt":"2026-11-28T08:00:00Z"}]},current_sha="a"*40)
assert next(r for r in ambiguous if r["providerId"]=="alpha")["failureClass"]=="chain_terminal_gap"


# A measured frontier gain on the exact current provider bytes becomes the
# next composition seed. The next hypothesis changes one coordinate only and
# retains unrelated beneficial settings.
alpha_initial=next(
    row for row in synthesize_rows(
        census=census, memory={"entries":[]}, current_sha="a"*40,
        provider_artifact_sha256={"alpha":"a"*64},
    )
    if row["providerId"]=="alpha"
)
progress_experiment={
    **alpha_initial["experiment"],
    "routePolicy":"owned_only",
    "documentRequestMining":False,
    "maxPages":31,
}
progress_fp=experiment_fingerprint(progress_experiment)
progress_row={
    "providerId":"alpha",
    "parentArtifactSha256":"a"*64,
    "failureClass":"chain_terminal_gap",
    "profile":"chain_terminal_extractor_v1",
    "llmAdvisorExperimentFingerprint":progress_fp,
    "llmAdvisorExperiment":progress_experiment,
    "executionObserved":True,
    "causalExerciseObserved":True,
    "progresses":1,
    "failures":1,
    "consecutiveFailures":1,
    "lastOutcome":"exploration_progress_nonpublishable",
    "lastObservedAt":"2026-11-29T00:10:00+00:00",
    "lastExecutionEvidence":{
        "streamsReturnedBefore":0,"streamsReturnedAfter":4,
        "streamsPlayableBefore":0,"streamsPlayableAfter":0,
        "identityContradictionsBefore":0,"identityContradictionsAfter":0,
        "explorationReason":"sandbox_diagnostic_progress",
    },
}
composed=next(
    row for row in synthesize_rows(
        census=census, memory={"entries":[progress_row]}, current_sha="a"*40,
        provider_artifact_sha256={"alpha":"a"*64},
    )
    if row["providerId"]=="alpha"
)
assert composed["experimentFingerprint"] != progress_fp, composed
assert composed["experiment"]["routePolicy"] != progress_experiment["routePolicy"], composed
assert composed["experiment"]["documentRequestMining"] is False, composed
assert composed["experiment"]["maxPages"] == 31, composed

# A stale parent digest cannot seed current-byte composition.
stale=next(
    row for row in synthesize_rows(
        census=census, memory={"entries":[progress_row]}, current_sha="a"*40,
        provider_artifact_sha256={"alpha":"b"*64},
    )
    if row["providerId"]=="alpha"
)
assert stale["experiment"]["documentRequestMining"] is True, stale
assert stale["experiment"]["maxPages"] == 24, stale

# More streams with new identity contradictions is not a reusable frontier.
wrong_content={**progress_row,
    "lastObservedAt":"2026-11-29T00:11:00+00:00",
    "lastExecutionEvidence":{
        **progress_row["lastExecutionEvidence"],
        "identityContradictionsAfter":2,
        "explorationReason":"exploration_introduced_identity_contradiction",
    },
}
wrong_content_result=next(
    row for row in synthesize_rows(
        census=census, memory={"entries":[wrong_content]}, current_sha="a"*40,
        provider_artifact_sha256={"alpha":"a"*64},
    )
    if row["providerId"]=="alpha"
)
assert wrong_content_result["experiment"]["documentRequestMining"] is True, wrong_content_result

# Identity contradiction reduction that loses all streams (Moiflix-like shape)
# also cannot become a composition seed.
identity_but_lost_streams={**progress_row,
    "lastObservedAt":"2026-11-29T00:12:00+00:00",
    "lastExecutionEvidence":{
        "streamsReturnedBefore":11,"streamsReturnedAfter":0,
        "streamsPlayableBefore":0,"streamsPlayableAfter":0,
        "identityContradictionsBefore":20,"identityContradictionsAfter":0,
        "explorationReason":"identity_alias_search_completed",
    },
}
lost_result=next(
    row for row in synthesize_rows(
        census=census, memory={"entries":[identity_but_lost_streams]}, current_sha="a"*40,
        provider_artifact_sha256={"alpha":"a"*64},
    )
    if row["providerId"]=="alpha"
)
assert lost_result["experiment"]["documentRequestMining"] is True, lost_result


print("Brain declarative meta-gap strategy tests passed")

# Runtime integration is covered separately; this generator remains pure.
