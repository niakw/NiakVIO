#!/usr/bin/env python3
"""Executed player-stage successor survives the parallel Repair -> LEARN bridge."""
from __future__ import annotations

import copy
import sys
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from import_parallel_brain_followups import source_followup_summary, merge_parallel_followups

PARENT="a"*64
CHILD="b"*64
SHA="c"*40
RUN="50046709897"

def fixtures():
    generated={"phase":"attempts","status":"generated","provider":"hexa",
               "profile":"search_contract_inference_v1","round":1,
               "parentSha256":PARENT,"repairSha256":CHILD}
    retest={"phase":"exploration_progress","provider":"hexa",
            "profile":generated["profile"],"round":1,"parentSha256":PARENT,
            "repairSha256":CHILD,"reasonCode":"sandbox_diagnostic_progress","causalExerciseObserved":True}
    plan={"providerId":"hexa","parentAuthority":"published-exact-current-bytes",
          "parentArtifactSha256":PARENT,"signature":"d"*24,
          "allowedProfiles":["search_contract_inference_v1"],
          "failureClass":"search_gap","experimentVariant":0,"experimentGeneration":1}
    hint={"profile":"external_player_script_request_bootstrap_v1",
          "failureClass":"media_extraction_gap",
          "reason":"player_html_has_unfetched_same_origin_script_resources",
          "sourceProfile":"search_contract_inference_v1",
          "deepestStage":"player","providerRequestCount":11,
          "successfulPlayerResponseCount":3,
          "sourceParentSha256":PARENT,"sourceChildSha256":CHILD,
          "sourceChildRound":1,"sourceFailureClass":"search_gap",
          "sourceExperimentVariant":0,"sourceExperimentGeneration":1,
          "sourceTargetCategories":["movie"],"sourceNegativeMemoryMatches":0}
    audit={"schemaVersion":1,"executionModel":"family-batched-multi-wave-brain-repair",
           "selectedProviders":["hexa"],"processedProviders":["hexa"],
           "learningHandoffProviders":["hexa"],"learningPreferredHandoffs":{"hexa":hint},
           "acceptedRepairs":[],"waves":[{"batches":[{"brain":{
               "attemptDiagnostics":[generated,retest],
               "plans":{"published:hexa":plan},
           }}]}]}
    proof={"executionRunId":RUN,"executionSourceSha":SHA,"providers":[{"providerId":"hexa"}]}
    fast={"targetedProviders":["hexa"],"targetedProviderCount":1,
          "sourceCensusRunId":"50042328942","sourceCensusSha":SHA,
          "maxAttemptsPerTask":2}
    return audit,proof,fast

audit,proof,fast=fixtures()
summary=source_followup_summary(audit,proof,fast,run_id=RUN,source_sha=SHA,
                               current_digest_of=lambda _:PARENT)
assert summary["selectedProviders"]==["hexa"],summary
assert summary["brainLearningPreferredHandoffs"]["hexa"]["sourceChildSha256"]==CHILD
assert summary["brainObservedInitialParentSha256ByProvider"]["hexa"]==PARENT
assert summary["publicationAllowed"] is False
with patch("provider_repair_learn_handoff_v1.current_sha256",return_value=PARENT):
    initial={"schemaVersion":1,"providers":{}}
    merged,stats=merge_parallel_followups(initial,[(audit,proof,fast)],
                                         run_id=RUN,source_sha=SHA,
                                         current_digest_of=lambda _:PARENT)
    assert stats["sourceCurrentPreferred"]==1,stats
    hexa=merged["providers"]["hexa"]
    assert hexa["preferredProfile"]=="external_player_script_request_bootstrap_v1",hexa
    assert hexa["preferredSourceChildSha256"]==CHILD,hexa
    assert hexa["sourceProviderArtifactSha256"]==PARENT
    assert hexa["publicationAllowed"] is False
    again,_=merge_parallel_followups(merged,[(audit,proof,fast)],
                                    run_id=RUN,source_sha=SHA,
                                    current_digest_of=lambda _:PARENT)
    assert again==merged
assert source_followup_summary(audit,proof,fast,run_id=RUN,source_sha=SHA,
                               current_digest_of=lambda _:"e"*64)["selectedProviders"]==[]
unexecuted=copy.deepcopy(audit)
unexecuted["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][0]["status"]="not_generated"
assert source_followup_summary(unexecuted,proof,fast,run_id=RUN,source_sha=SHA,
                               current_digest_of=lambda _:PARENT)["selectedProviders"]==[]
unknown_causal=copy.deepcopy(audit)
unknown_causal["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][1].pop("causalExerciseObserved")
assert source_followup_summary(unknown_causal,proof,fast,run_id=RUN,source_sha=SHA,
                               current_digest_of=lambda _:PARENT)["selectedProviders"]==[]
already=copy.deepcopy(audit)
already_brain=already["waves"][0]["batches"][0]["brain"]
already_brain["plans"]["published:hexa"]["allowedProfiles"].append("external_player_script_request_bootstrap_v1")
already_brain["attemptDiagnostics"].extend([
    {"phase":"attempts","status":"generated","provider":"hexa",
     "profile":"external_player_script_request_bootstrap_v1","round":2,
     "parentSha256":PARENT,"repairSha256":"f"*64},
    {"phase":"rejected","status":"no_streams","provider":"hexa",
     "profile":"external_player_script_request_bootstrap_v1","round":2,
     "parentSha256":PARENT,"repairSha256":"f"*64,
     "reasonCode":"required_category_playable_proof","causalExerciseObserved":True}
])
# Never replay an already-executed successor.
assert source_followup_summary(already,proof,fast,run_id=RUN,source_sha=SHA,
                               current_digest_of=lambda _:PARENT)["selectedProviders"]==[]
fake_child=copy.deepcopy(audit)
fake_child["learningPreferredHandoffs"]["hexa"]["sourceChildSha256"]="e"*64
source=source_followup_summary(fake_child,proof,fast,run_id=RUN,source_sha=SHA,
                               current_digest_of=lambda _:PARENT)
assert source["selectedProviders"]==["hexa"]
assert "sourceChildSha256" not in source["brainLearningPreferredHandoffs"]["hexa"]
assert "sourceObservedRequestRecipes" not in source["brainLearningPreferredHandoffs"]["hexa"]
badproof=copy.deepcopy(proof)
badproof["executionRunId"]="another-run"
try:
    source_followup_summary(audit,badproof,fast,run_id=RUN,source_sha=SHA,
                            current_digest_of=lambda _:PARENT)
except ValueError: pass
else: raise AssertionError("cross-run followup accepted")
try:
    merge_parallel_followups({},[(audit,proof,fast),(audit,proof,fast)],
                             run_id=RUN,source_sha=SHA,current_digest_of=lambda _:PARENT)
except ValueError: pass
else: raise AssertionError("overlapping source followup cohorts accepted")
print("FIELD_TEST_PARALLEL_CAUSAL_HANDOFF executed_child=true exact_published_bytes=true source_guard=true idempotent=true wrong_child_inert=true publication=false")
