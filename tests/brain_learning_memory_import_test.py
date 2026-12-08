#!/usr/bin/env python3
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT=Path(__file__).resolve().parents[1]

san_spec=importlib.util.spec_from_file_location("sanitize_learning", ROOT/"scripts"/"sanitize_brain_learning_memory.py")
assert san_spec and san_spec.loader
san=importlib.util.module_from_spec(san_spec)
san_spec.loader.exec_module(san)

from brain_llm_experiment import fingerprint as experiment_fingerprint

VALID_EXPERIMENT={
    "routePolicy":"owned_plus_peer_generic",
    "recipePolicy":"current_plus_provider_peer",
    "roleOrder":["search","detail","api","episode","player","source","other"],
    "terminalOnly":False,
    "aliasSearch":True,
    "responseSalvage":True,
    "documentRequestMining":True,
    "sessionBootstrap":False,
    "maxDepth":5,
    "maxPages":28,
    "maxEmbeds":18,
    "maxRecipePasses":5,
}
VALID_EXPERIMENT_FP=experiment_fingerprint(VALID_EXPERIMENT)

runtime_spec=importlib.util.spec_from_file_location("brain_runtime_learning", ROOT/"scripts"/"brain_repair_runtime.py")
assert runtime_spec and runtime_spec.loader
runtime=importlib.util.module_from_spec(runtime_spec)
runtime_spec.loader.exec_module(runtime)

raw={
    "schemaVersion":5,
    "generatedAt":"2026-09-22T00:00:00Z",
    "publicationAllowed":False,
    "productionWritesAllowed":False,
    "learnedSkills":{
        "trusted-demo":{
            "id":"trusted-demo",
            "failureClass":"search_gap",
            "profile":"adaptive_runtime_recovery",
            "actions":["repair parser"],
            "capabilities":["search"],
            "providers":["a","b"],
            "successCount":4,
            "failureCount":0,
            "validated":True,
            "confidence":0.95,
            "maturity":"trusted",
            "autoApply":True,
            "lastValidatedMode":"learning",
        },
        "candidate-demo":{
            "id":"candidate-demo",
            "failureClass":"search_gap",
            "profile":"adaptive_runtime_recovery",
            "actions":["try candidate"],
            "capabilities":["search"],
            "providers":["a"],
            "signatures":["sig-candidate"],
            "capabilityStrategies":["mixed_embed_resolver"],
            "observedPipelineStages":["player"],
            "successCount":1,
            "failureCount":0,
            "validated":True,
            "confidence":1,
            "maturity":"candidate",
        },
    },
    "proposals":[{"danger":"must not cross"}],
    "experimentMemory":{"entries":[
        {
            "providerId":"x",
            "providerVersion":"*",
            "failureClass":"content_identity_gap",
            "signature":"sig-x",
            "profile":"identity_alias_search_traversal_v1",
            "llmAdvisorExperimentFingerprint":VALID_EXPERIMENT_FP,
            "llmAdvisorExperiment":VALID_EXPERIMENT,
            "llmAdvisorGuidanceKind":"meta-gap-synthesis",
            "llmAdvisorMetaGapGeneration":2,
            "experimentVariant":1,
            "experimentGeneration":2,
            "failures":1,
            "consecutiveFailures":1,
            "executionObserved":True,
            "lastOutcome":"rejected",
            "lastReason":"exploration_request_amplification_without_frontier",
            "lastObservedRunId":46192936549,
            "lastObservedAt":"2026-11-28T21:50:32.100000+00:00",
            "networkExecutionSummary":{
                "schemaVersion":99,
                "providerRequestCount":54,
                "successfulProviderRequestCount":54,
                "networkFailureCount":0,
                "statusBuckets":{"2xx":54,"3xx":0,"4xx":0,"5xx":0,"network":0,"secret":9},
                "methods":["GET","DELETE"],
                "stages":["player","credential_theft"],
                "deepestStage":"player",
                "responseKinds":["json","private_blob"],
                "playerResponseFields":[
                    "results[].servers[].embed:string",
                    "https://secret.invalid/private:string",
                    "results[].poster:secret"
                ],
                "url":"https://secret.invalid/private",
            },
            "networkExecutionDelta":{
                "providerRequestDelta":30,
                "successfulProviderRequestDelta":30,
                "networkFailureDelta":0,
                "statusBucketDelta":{"2xx":30,"3xx":0,"4xx":0,"5xx":0,"network":0},
                "newMethods":["GET","DELETE"],
                "newStages":["player","credential_theft"],
                "newResponseKinds":["json","private_blob"],
                "newPlayerResponseFields":[
                    "results[].servers[].embed:string",
                    "https://secret.invalid/private:string"
                ],
                "parentDeepestStage":"search",
                "candidateDeepestStage":"player",
                "stageRankDelta":3,
                "stageAdvanced":True,
            },
            "lastExecutionEvidence":{
                "streamsReturnedBefore":11,
                "streamsReturnedAfter":0,
                "streamsPlayableBefore":0,
                "streamsPlayableAfter":0,
                "identityContradictionsBefore":20,
                "identityContradictionsAfter":0,
                "explorationReason":"exploration_request_amplification_without_frontier",
            },
        },
        {
            "providerId":"ignored",
            "signature":"not-executed",
            "profile":"adaptive_runtime_recovery",
            "executionObserved":False,
            "lastOutcome":"rejected",
            "failures":99,
        },
    ]},
}
safe=san.sanitize(raw)
# Trust hints for learned skills are not integer/float coercion targets.
for key, malformed in (
    ("successCount", True), ("successCount", 2.5),
    ("successCount", "2"), ("successCount", -1),
    ("failureCount", True), ("failureCount", "2"),
    ("failureCount", -1), ("confidence", True),
    ("confidence", "0.95"), ("confidence", 1.5),
    ("confidence", float("nan")), ("confidence", float("inf")),
):
    invalid=copy.deepcopy(raw)
    invalid["learnedSkills"]={
        "forged": {
            **invalid["learnedSkills"]["trusted-demo"],
            key: malformed,
        }
    }
    clean=san.sanitize(invalid)
    assert clean["learnedSkillCount"]==0,(key,malformed,clean["learnedSkills"])
# Coercible historical values must not silently become executed-negative
# counts or observed media/identity counters at the Learning -> Repair border.
# In particular, True cannot become one executed failure before the
# downstream exact-fingerprint blacklist checks its counter type.
for untrusted in (True, False, 2.5, 2.0, "2", -1, None):
    malformed=copy.deepcopy(raw)
    row=malformed["experimentMemory"]["entries"][0]
    for key in ("attempts", "failures", "consecutiveFailures", "successes", "progresses"):
        row[key]=untrusted
    for key in (
        "streamsReturnedBefore", "streamsReturnedAfter",
        "streamsPlayableBefore", "streamsPlayableAfter",
        "identityContradictionsBefore", "identityContradictionsAfter",
    ):
        row.setdefault("lastExecutionEvidence", {})[key]=untrusted
    sanitized=san.sanitize(malformed)["experimentMemory"]["entries"][0]
    assert all(
        sanitized[key]==0
        for key in ("attempts", "failures", "consecutiveFailures", "successes", "progresses")
    ),(untrusted,sanitized)
    assert all(
        sanitized["lastExecutionEvidence"][key]==0
        for key in (
            "streamsReturnedBefore", "streamsReturnedAfter",
            "streamsPlayableBefore", "streamsPlayableAfter",
            "identityContradictionsBefore", "identityContradictionsAfter",
        )
    ),(untrusted,sanitized)
assert san.strict_evidence_count(4)==4
assert san.strict_evidence_count(99999999,1000)==1000
assert safe["learnedSkillCount"]==2,safe
assert "proposals" not in safe,safe
assert safe["negativeExperimentCount"]==1,safe
assert len(safe["experimentMemory"]["entries"])==1,safe
assert safe["experimentMemory"]["entries"][0]["providerId"]=="x",safe
assert safe["experimentMemory"]["entries"][0]["lastExecutionEvidence"]["identityContradictionsBefore"]==20,safe
assert safe["experimentMemory"]["entries"][0]["lastObservedRunId"]==46192936549,safe
assert safe["experimentMemory"]["entries"][0]["lastObservedAt"].startswith("2026-11-28T21:50:32"),safe
assert safe["experimentMemory"]["entries"][0]["llmAdvisorExperiment"]==VALID_EXPERIMENT,safe
assert safe["experimentMemory"]["entries"][0]["llmAdvisorGuidanceKind"]=="meta-gap-synthesis",safe
safe_entry=safe["experimentMemory"]["entries"][0]
assert safe_entry["networkExecutionSummary"]["methods"]==["GET"],safe_entry
assert safe_entry["networkExecutionSummary"]["stages"]==["player"],safe_entry
assert safe_entry["networkExecutionSummary"]["responseKinds"]==["json"],safe_entry
assert safe_entry["networkExecutionSummary"]["playerResponseFields"]==["results[].servers[].embed:string"],safe_entry
assert safe_entry["networkExecutionDelta"]["newPlayerResponseFields"]==["results[].servers[].embed:string"],safe_entry
assert "secret.invalid" not in json.dumps(safe_entry),safe_entry
assert "credential_theft" not in json.dumps(safe_entry),safe_entry
bad_experiment_raw=copy.deepcopy(raw)
bad_experiment_raw["experimentMemory"]["entries"][0]["llmAdvisorExperimentFingerprint"]="0"*64
bad_experiment_safe=san.sanitize(bad_experiment_raw)
assert bad_experiment_safe["experimentMemory"]["entries"][0]["llmAdvisorExperiment"]=={},bad_experiment_safe
assert safe["learnedSkills"]["trusted-demo"]["autoApply"] is False
assert safe["learnedSkills"]["candidate-demo"]["signatures"] == ["sig-candidate"]
assert safe["learnedSkills"]["candidate-demo"]["capabilityStrategies"] == ["mixed_embed_resolver"]
assert safe["learnedSkills"]["candidate-demo"]["observedPipelineStages"] == ["player"]

with TemporaryDirectory() as td:
    p=Path(td)/"learning.json"
    p.write_text(json.dumps(safe),encoding="utf-8")
    runtime.LEARNING_MEMORY_PATH=p
    repair_path=Path(td)/"repair.json"
    repair_path.write_text(json.dumps({"schemaVersion":1,"entries":[]}),encoding="utf-8")
    old_repair_path=runtime.REPAIR_MEMORY_PATH
    runtime.REPAIR_MEMORY_PATH=repair_path
    skills=runtime.learned_skills()
    assert "trusted-demo" in skills,skills
    assert "candidate-demo" in skills,skills
    original_policy=runtime.policy
    runtime.policy=lambda:{
        "production":{
            "learnedSkillInputAllowed":True,
            "learnedSkillTransferPolicy":{
                "maturity":"trusted",
                "minimumConfidence":0.8,
                "minimumDistinctProviders":2,
                "provisionalFamilyPriorEnabled":True,
                "provisionalMinimumSuccesses":1,
                "provisionalMaximumFailures":0,
            },
        },
        "skillMaturity":{"minimumConfidence":0.8,"trustedProviders":2},
    }
    production=runtime.planner_learned_skills("repair")
    assert "trusted-demo" in production,production
    assert "candidate-demo" in production,production
    assert production["candidate-demo"]["familyPriorOnly"] is True,production
    old_mode=__import__("os").environ.get("NUVIO_BRAIN_PLANNER_MODE")
    __import__("os").environ["NUVIO_BRAIN_PLANNER_MODE"]="repair"
    negative=runtime.repair_memory()["entries"]
    assert any(row.get("providerId")=="x" and row.get("profile")=="identity_alias_search_traversal_v1" for row in negative),negative

    # Import must preserve a verified observation date and run identity,
    # rather than erase them before the exact-identity memory merge.
    imported=next(row for row in negative if row.get("providerId")=="x")
    assert imported["lastObservedAt"]=="2026-11-28T21:50:32.100000+00:00",imported
    assert imported["lastObservedRunId"]==46192936549,imported
    assert imported["llmAdvisorExperiment"]==VALID_EXPERIMENT,imported
    assert imported["llmAdvisorGuidanceKind"]=="meta-gap-synthesis",imported
    assert imported["networkExecutionSummary"]["playerResponseFields"]==["results[].servers[].embed:string"],imported
    assert imported["networkExecutionDelta"]["newPlayerResponseFields"]==["results[].servers[].embed:string"],imported
    local={**imported,"lastObservedAt":"2026-11-28T22:00:00+00:00",
        "lastObservedRunId":46192936550,"lastReason":"newer-local-verdict",
        "causalExerciseObserved":True,"lastExecutionEvidence":{"explorationReason":"newer-local-verdict"}}
    repair_path.write_text(json.dumps({"schemaVersion":1,"entries":[local]}),encoding="utf-8")
    merged=next(row for row in runtime.repair_memory()["entries"] if row["providerId"]=="x")
    assert merged["lastReason"]=="newer-local-verdict",merged
    assert merged["lastObservedAt"]==local["lastObservedAt"],merged
    assert merged["lastExecutionEvidence"]==local["lastExecutionEvidence"],merged
    assert merged["causalExerciseObserved"] is True,merged
    # Even an exact matching generation-only Learning row must not erase a
    # real canonical execution. The read-only import never rewrites disk.
    no_child={**safe["experimentMemory"]["entries"][0],"executionObserved":False,
        "lastOutcome":"not_generated","generationAttemptObserved":True,"lastObservedAt":"",
        "causalExerciseObserved":False}
    p.write_text(json.dumps({**safe,"experimentMemory":{"entries":[no_child]}}),encoding="utf-8")
    merged=next(row for row in runtime.repair_memory()["entries"] if row["providerId"]=="x")
    assert merged["executionObserved"] is True,merged
    assert merged["lastReason"]=="newer-local-verdict",merged
    assert merged["generationAttemptObserved"] is True,merged
    assert json.loads(repair_path.read_text(encoding="utf-8"))["entries"]==[local]
    # A genuinely newer imported observation is selected for the same key.
    p.write_text(json.dumps(safe),encoding="utf-8")
    older={**local,"lastObservedAt":"2026-11-28T21:00:00+00:00"}
    repair_path.write_text(json.dumps({"schemaVersion":1,"entries":[older]}),encoding="utf-8")
    merged=next(row for row in runtime.repair_memory()["entries"] if row["providerId"]=="x")
    assert merged["lastObservedAt"]==imported["lastObservedAt"],merged
    assert merged["lastReason"]==imported["lastReason"],merged
    repair_path.write_text(json.dumps({"schemaVersion":1,"entries":[]}),encoding="utf-8")
    # Meta-gap synthesis must see the exact same canonical + read-only Learning
    # negative overlay as the planner. This closes the direct runtime variant
    # of the V71 cross-day repeat loop.
    captured={}
    original_synth=runtime.synthesize_meta_gap_rows
    original_force=runtime._latest_local_force_winning_guidance
    runtime.synthesize_meta_gap_rows=lambda **kwargs: captured.update(kwargs) or []
    runtime._latest_local_force_winning_guidance=lambda: {}
    __import__("os").environ["NUVIO_BRAIN_PLANNER_MODE"]="learning"
    runtime.planner_llm_guidance()
    assert "memory" in captured,captured
    assert any(row.get("providerId")=="x" for row in captured["memory"].get("entries",[])),captured
    runtime.synthesize_meta_gap_rows=original_synth
    runtime._latest_local_force_winning_guidance=original_force
    canonical_only=runtime.repair_memory(include_learning_overlay=False)["entries"]
    assert not any(row.get("providerId")=="x" for row in canonical_only),canonical_only
    if old_mode is None:
        __import__("os").environ.pop("NUVIO_BRAIN_PLANNER_MODE",None)
    else:
        __import__("os").environ["NUVIO_BRAIN_PLANNER_MODE"]=old_mode
    runtime.REPAIR_MEMORY_PATH=old_repair_path
    runtime.policy=original_policy

unsafe=dict(raw)
unsafe["learnedSkills"]={
    "bad":{
        "id":"bad","failureClass":"search_gap","profile":"adaptive_runtime_recovery",
        "actions":["fetch https://secret.invalid/path"],
        "providers":["a","b"],"validated":True,"confidence":1,"maturity":"trusted",
    }
}
try:
    san.sanitize(unsafe)
except ValueError:
    pass
else:
    raise AssertionError("URL-bearing Learning skill must fail closed")

unsafe_auth=dict(raw)
unsafe_auth["publicationAllowed"]=True
try:
    san.sanitize(unsafe_auth)
except ValueError:
    pass
else:
    raise AssertionError("write-authorized Learning memory must fail closed")

print("sanitized Learning memory -> Fast Repair prior contract passed")
