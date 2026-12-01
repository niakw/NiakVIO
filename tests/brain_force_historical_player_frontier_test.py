#!/usr/bin/env python3
"""One-shot actual parent FORCE history -> newly installed response continuation."""
from __future__ import annotations
import copy
import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLANNER = ROOT / "engine_v2/scripts/plan-repairs.mjs"
REPORT = ROOT / "automation/provider-brain-repair-46319426944.json"
assert REPORT.is_file()
source = json.loads(REPORT.read_text(encoding="utf-8"))
assert source["acceptedRepairCount"] == 0
assert source["experienceMemory"]["sourceRunId"] == "46319426944-pre-repair"
expected_parent = "f36855c1a6122d9fe32511f3f6b6d5f18dae7f27c00c82e5ca53eafbd6335bac"
source_handoff = source["learningPreferredHandoffs"]["shuttletv"]
assert source_handoff["sourceProfile"] == "external_player_script_request_bootstrap_v1"
assert source_handoff["successfulPlayerResponseDelta"] > 0
assert source_handoff["proofAuthority"] is False

profile = "player_response_continuation_v1"
candidate = {
  "canonical_id": "shuttletv",
  "parentArtifactSha256": expected_parent,
  "parentAuthority": "published-exact-current-bytes",
  "censusPrior": {"status":"CHAIN REACHED","dominantIssue":"provider_network_zero_result",
                  "evidenceDepth":["movie=lookup_only"]},
  "metadata": {"supportedTypes":["movie"]},
}
result = {
  "status":"no_streams", "evidence":{"streams_playable":0,"streams_returned":0},
  "tests":[{
    "fixture":{"mediaType":"movie","category":"movie","title":"Synthetic","year":2020},
    "failure_class":"content_lookup_completed_no_streams",
    "status":"no_streams", "network_observations":[],
    "streams_playable":0,"stream_count":0
  }]
}
policy = {
 "production":{
  "negativeExperimentMemory":{"rotateExperimentAfterFailures":1,
    "maxVariantsPerSignature":5,"finalVariantGeneration":2,
    "maxLearningGenerationsPerSignature":5},
  "maxHypotheses":3,"maxMutationsPerProvider":2,
  "maxRepeatedSignature":2,"maxGeneratedBytesPerProvider":180000,
  "maxElapsedMsPerProvider":45000
 },
 "skillMaturity":{},
}
def plan(cand=candidate, negative=None, *, mode="repair", explore=True):
  payload={"mode":mode,"explorationChain":explore,
    "forcePreferredStrategy":profile,"policy":policy,"learnedSkills":{},
    "negativeMemory":list(negative or []),
    "items":[{"key":"published:"+cand["canonical_id"],
              "candidate":cand,"result":result,"state":{}}]}
  completed=subprocess.run(["node",str(PLANNER)],cwd=ROOT,
      input=json.dumps(payload),text=True,capture_output=True,
      timeout=25,check=True)
  plans=json.loads(completed.stdout)
  assert plans["plannerErrors"]==0, plans
  return next(iter(plans["plans"].values()))
selected=plan()
assert selected["derivedFailureClass"] != "media_extraction_gap", selected
assert selected["forcePlayerResponseContinuationBridge"] is True,selected
assert selected["forcePlayerResponseContinuationBridgeScope"]=="exact-parent",selected
assert selected["forcePreferredCausalBridge"] is True,selected
assert selected["forcePreferredCausalFailureClass"]=="media_extraction_gap",selected
assert selected["forcePreferredSelected"] is True, selected
assert selected["postExhaustionStrategyProfile"] == profile, selected
assert selected["allowedProfiles"] == [profile], selected
assert selected["repairScope"] == "learning", selected
assert selected["action"] == "probe-targeted-repair", selected
fingerprint=selected["strategyImplementationFingerprint"]
assert len(fingerprint)==64, selected
rejected=[{
  "providerId":"shuttletv","parentArtifactSha256":expected_parent,
  "failureClass":"media_extraction_gap","signature":"",
  "profile":profile,"strategyImplementationFingerprint":fingerprint,
  "experimentVariant":4,"experimentGeneration":5,
  "failures":1,"successes":0,"consecutiveFailures":1,
  "executionObserved":True,"lastOutcome":"rejected",
}]
blocked=plan(negative=rejected)
assert blocked["forcePreferredSelected"] is False, blocked
assert profile not in blocked["allowedProfiles"], blocked
rematerialized_parent={**candidate,"parentArtifactSha256":"a"*64}
rematerialized=plan(rematerialized_parent)
assert rematerialized["forcePlayerResponseContinuationBridge"] is True,rematerialized
assert rematerialized["forcePlayerResponseContinuationBridgeScope"]=="same-provider-rematerialized",rematerialized
assert rematerialized["forcePreferredSelected"] is True,rematerialized
assert rematerialized["postExhaustionStrategyProfile"]==profile,rematerialized
new_parent_rejected=[{
  **rejected[0],
  "parentArtifactSha256":"a"*64,
}]
blocked_new_parent=plan(rematerialized_parent,negative=new_parent_rejected)
assert blocked_new_parent["forcePreferredSelected"] is False,blocked_new_parent
assert profile not in blocked_new_parent["allowedProfiles"],blocked_new_parent
untrusted_parent=plan({**rematerialized_parent,"parentAuthority":"sandbox-derived"})
assert untrusted_parent["forcePlayerResponseContinuationBridge"] is False,untrusted_parent
assert untrusted_parent["forcePreferredSelected"] is False,untrusted_parent
wrong_provider=plan({**candidate,"canonical_id":"other"})
assert wrong_provider["forcePlayerResponseContinuationBridge"] is False,wrong_provider
assert wrong_provider["forcePreferredSelected"] is False,wrong_provider
assert profile not in wrong_provider["allowedProfiles"],wrong_provider
ordinary=plan(mode="repair", explore=False)
assert ordinary["forcePlayerResponseContinuationBridge"] is False,ordinary
assert ordinary["forcePreferredSelected"] is False,ordinary
learning=plan(mode="learning", explore=True)
assert learning["forcePlayerResponseContinuationBridge"] is False,learning
assert learning["forcePreferredSelected"] is False,learning
print("FIELD_BRAIN_FORCE_RESPONSE_HISTORY exact_parent=true rematerialized_parent_one_shot=true "
      "current_parent_negative_veto=true untrusted_parent_refused=true foreign_provider_refused=true "
      "no_playback_authority=true")
