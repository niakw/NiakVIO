#!/usr/bin/env python3
from __future__ import annotations

import copy
import json
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PLANNER=ROOT/"engine_v2/scripts/plan-repairs.mjs"

candidate={
    "canonical_id":"synthetic-history",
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
def mem(variant:int):
    return {
        "providerId":"synthetic-history",
        "failureClass":"route_proven_gap",
        "experimentVariant":variant,
        "experimentGeneration":1,
        "profile":"adaptive_runtime_recovery",
        "failures":1,
        "consecutiveFailures":1,
        "successes":0,
    }

payload={
    "mode":"learning",
    "policy":policy,
    "learnedSkills":{},
    "historicalSolutions":[{
        "id":"hist-current-route-proven-gap",
        "failureClass":"route_proven_gap",
        "solutionClass":"search_detail_player_terminal_traversal",
        "providers":["global"],
        "priorOnly":True,
    }],
    # v0-v2 have failed. Without executable historical transfer the next step
    # would be generic expanded-discovery v3.
    "negativeMemory":[mem(0),mem(1),mem(2)],
    "items":[{
        "key":"published:synthetic-history",
        "candidate":candidate,
        "result":result,
        "state":{},
    }],
}
completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,
    input=json.dumps(payload),
    capture_output=True,
    text=True,
    check=True,
    timeout=20,
)
parsed=json.loads(completed.stdout)
plan=next(iter((parsed.get("plans") or {}).values()))
assert plan["experimentVariant"]==3,plan
assert plan["experimentExhausted"] is False,plan
assert plan["action"]=="probe-targeted-repair",plan
assert plan["historicalStrategyProfile"]=="proven_route_terminal_traversal_v1",plan
assert plan["historicalStrategyCase"]=="hist-current-route-proven-gap",plan
assert plan["historicalSolutionClass"]=="search_detail_player_terminal_traversal",plan
assert plan["allowedProfiles"][0]=="proven_route_terminal_traversal_v1",plan

# Production must not shortcut its normal bounded variant order from a prior.
payload["mode"]="repair"
completed=subprocess.run(
    ["node",str(PLANNER)],
    cwd=ROOT,
    input=json.dumps(payload),
    capture_output=True,
    text=True,
    check=True,
    timeout=20,
)
production=next(iter((json.loads(completed.stdout).get("plans") or {}).values()))
assert production["experimentVariant"]==3,production
assert production.get("historicalStrategyProfile") in {"",None},production
assert production["allowedProfiles"]==["adaptive_runtime_recovery"],production

# A real November 14 upstream-vs-local 403 contrast must be usable by
# Brain learning, not merely stored as an unexecutable historical chat lesson.
# Use the same causal boundary as the real Movix oracle: upstream HLS positive,
# local 403 before media, and NO authority to publish the upstream bytes.
transport_payload=copy.deepcopy(payload)
transport_payload["mode"]="learning"
# The prior becomes eligible only after the matching causal family has exhausted
# three actually attempted variants; route-gap memory is not transport memory.
for entry in transport_payload["negativeMemory"]:
    entry["failureClass"] = "provider_transport_gap"
transport_payload["historicalSolutions"]=[{
    "id":"hist-2026-11-14-upstream-positive-provider-old-api-403",
    "failureClass":"provider_transport_gap",
    "solutionClass":"provider_owned_api_request_differential",
    "providers":["global"],
    "priorOnly":True,
}]
transport_candidate=transport_payload["items"][0]["candidate"]
transport_candidate["censusPrior"]={
    "status":"PROVIDER NETWORK BLOCKED",
    "dominantIssue":"provider_network_http_error",
}
transport_test=transport_payload["items"][0]["result"]["tests"][0]
transport_test["failure_class"]="provider_network_http_error"
transport_test["status"]="blocked"
transport_test["network_observations"]=[{
    "host":"api.synthetic-provider.example", "status":403,
    "stage":"provider", "infrastructure":False,
}]
transport_payload["items"][0]["result"]["status"]="blocked"
transport_run=subprocess.run(
    ["node",str(PLANNER)],cwd=ROOT,input=json.dumps(transport_payload),
    capture_output=True,text=True,check=True,timeout=20,
)
transport_plan=next(iter(json.loads(transport_run.stdout)["plans"].values()))
assert transport_plan["historicalStrategyProfile"]=="transport_request_differential_v1",transport_plan
assert transport_plan["historicalStrategyCase"]=="hist-2026-11-14-upstream-positive-provider-old-api-403",transport_plan
assert transport_plan["historicalSolutionClass"]=="provider_owned_api_request_differential",transport_plan
assert transport_plan["allowedProfiles"][0]=="transport_request_differential_v1",transport_plan

# The same prior must remain non-binding in production: no private/source
# mutation or fast-forward to unverified bytes from a learning oracle.
transport_payload["mode"]="repair"
transport_prod=subprocess.run(
    ["node",str(PLANNER)],cwd=ROOT,input=json.dumps(transport_payload),
    capture_output=True,text=True,check=True,timeout=20,
)
transport_prod_plan=next(iter(json.loads(transport_prod.stdout)["plans"].values()))
assert transport_prod_plan.get("historicalStrategyProfile") in ("",None),transport_prod_plan


# Independent Retest positivity with UNKNOWN source identity is not healthy.
# Historical identity prior can select an executable Learning profile only.
identity_payload = copy.deepcopy(payload)
identity_payload["mode"] = "learning"
identity_payload["items"][0]["candidate"]["censusPrior"] = {
    "status": "CHAIN REACHED", "evidenceDepth": ["anime=chain_reached"],
}
identity_payload["items"][0]["candidate"]["metadata"] = {"supportedTypes": ["anime"]}
identity_payload["items"][0]["result"] = {
    "status": "playable_unverified",
    "evidence": {"streams_playable": 2, "streams_returned": 2,
                 "identity_contradiction_count": 0},
    "tests": [{
        "fixture": {"mediaType": "anime", "category": "anime",
                    "title": "Synthetic", "season": 1, "episode": 1},
        "status": "playable_unverified",
        "failure_class": "insufficient_identity_metadata",
        "streams_playable": 2, "stream_count": 2,
        "identity_match_count": 0, "identity_contradiction_count": 0,
        "network_observations": [],
    }],
}
identity_payload["historicalSolutions"] = [{
    "id": "hist-2026-12-02-current-positive-media-no-source-identity",
    "failureClass": "content_identity_gap",
    "solutionClass": "source_owned_identity_provenance_replay",
    "providers": ["global"],
    "priorOnly": True,
}]
identity_payload["negativeMemory"] = [
    {**mem(i), "failureClass": "content_identity_gap"} for i in range(3)
]
def identity_plan(pl):
    process = subprocess.run(
        ["node", str(PLANNER)], cwd=ROOT, input=json.dumps(pl),
        capture_output=True, text=True, timeout=20, check=True,
    )
    out = json.loads(process.stdout)
    assert out.get("plannerErrors") == 0, out
    return next(iter(out["plans"].values()))

source_unknown = identity_plan(identity_payload)
assert source_unknown["failureClass"] == "content_identity_gap", source_unknown
assert source_unknown["action"] == "probe-targeted-repair", source_unknown
assert source_unknown["historicalStrategyProfile"] == "identity_alias_search_traversal_v1", source_unknown
assert source_unknown["historicalStrategyCase"] == "hist-2026-12-02-current-positive-media-no-source-identity", source_unknown
assert source_unknown["allowedProfiles"][0] == "identity_alias_search_traversal_v1", source_unknown

# Verified identity, known wrong episode and URL-only countercases cannot be
# reinterpreted as a successful provider or native playback proof.
verified_identity = copy.deepcopy(identity_payload)
verified_identity["items"][0]["result"]["status"] = "healthy"
verified_identity["items"][0]["result"]["tests"][0]["status"] = "playable_verified"
assert identity_plan(verified_identity)["failureClass"] == "healthy"

wrong_identity = copy.deepcopy(identity_payload)
wrong_identity["items"][0]["result"]["evidence"]["identity_contradiction_count"] = 1
assert identity_plan(wrong_identity)["failureClass"] == "identity_mismatch"

only_url = copy.deepcopy(identity_payload)
only_url["items"][0]["result"]["evidence"]["streams_playable"] = 0
only_url["items"][0]["result"]["tests"][0]["streams_playable"] = 0
assert identity_plan(only_url)["failureClass"] != "content_identity_gap"

identity_production = copy.deepcopy(identity_payload)
identity_production["mode"] = "repair"
assert identity_plan(identity_production).get("historicalStrategyProfile") in ("", None)

runtime=(ROOT/"scripts/adaptive_runtime/runtime_repair.py").read_text(encoding="utf-8")
brain=(ROOT/"scripts/brain_repair_runtime.py").read_text(encoding="utf-8")
assert 'brain_plan.get("historicalStrategyProfile")' in runtime
assert '"historicalSolutions": planner_historical_solutions()' in brain
assert '"historicalStrategyProfile": str(plan.get("historicalStrategyProfile") or "")' in brain

print("Brain historical solution execution contract passed")
