#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"filter_brain_learning_guidance.py"
spec=importlib.util.spec_from_file_location("learning_guidance_filter",SCRIPT)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

dead="16ad894fc3c03be89539c14fb749def9501831b455f58f6f6f475b20acd36ad6"
live="a"*64
payload={
    "schemaVersion":2,
    "sourceSha":"1"*40,
    "brainLlmSha":"2"*40,
    "publicationAuthority":False,
    "directMutationAuthority":False,
    "proofAuthority":False,
    "rawMutationContentRetained":False,
    "providerCount":2,
    "rows":[
        {
            "providerId":"moviebox",
            "failureClass":"route-proven-gap",
            "targetLayer":"provider",
            "strategy":"search-detail-player-terminal-traversal",
            "profile":"proven_route_terminal_traversal_v1",
            "confidence":0.96,
            "priorOnly":True,
            "experiment":{},
            "experimentFingerprint":dead,
        },
        {
            "providerId":"vidfast",
            "failureClass":"route-proven-gap",
            "targetLayer":"provider",
            "strategy":"discover-api-from-current-page-and-bundles",
            "profile":"search_contract_inference_v1",
            "confidence":0.96,
            "priorOnly":True,
            "experiment":{},
            "experimentFingerprint":live,
        },
    ],
}
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    memory=tmp/"repair-memory.json"
    memory.write_text(json.dumps({
        "entries":[{
            "providerId":"moviebox",
            "profile":"proven_route_terminal_traversal_v1",
            "llmAdvisorExperimentFingerprint":dead,
            "consecutiveFailures":1,
            "failures":1,
            "executionObserved":True,
            "lastOutcome":"rejected",
            "lastReason":"introduced_runtime_error",
        }]
    }),encoding="utf-8")
    filtered,dropped=mod.filter_guidance(payload,[memory])

assert dropped==1,(filtered,dropped)
assert filtered["providerCount"]==1,filtered
assert [r["providerId"] for r in filtered["rows"]]==["vidfast"],filtered
assert filtered["rows"][0]["experimentFingerprint"]==live

# Actual Learning output uses nested experimentMemory.entries, not the flat
# Repair ledger. A newly executed identity-contradicting experiment must veto
# its *exact* fingerprint when the memory publisher merges the same run.
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    older=tmp/"repair-memory.json"
    newest=tmp/"learning-latest.json"
    older.write_text(json.dumps({"entries":[{
        "providerId":"moviebox",
        "profile":"proven_route_terminal_traversal_v1",
        "llmAdvisorExperimentFingerprint":dead,
        "consecutiveFailures":1,
        "executionObserved":True,
        "lastOutcome":"rejected",
    }]}),encoding="utf-8")
    newest.write_text(json.dumps({"experimentMemory":{"entries":[{
        "providerId":"vidfast",
        "profile":"search_contract_inference_v1",
        "llmAdvisorExperimentFingerprint":live,
        "consecutiveFailures":1,
        "executionObserved":True,
        "causalExerciseObserved":True,
        "lastOutcome":"rejected",
        "lastReason":"safety_gate:no_playable_proof",
        "lastExecutionEvidence":{
            "streamsReturnedAfter":11,
            "streamsPlayableAfter":0,
            "identityContradictionsAfter":2,
            "explorationReason":"exploration_introduced_identity_contradiction",
        },
    }]}}),encoding="utf-8")
    filtered,dropped=mod.filter_guidance(payload,[older,newest])
    assert dropped==2,(filtered,dropped)
    assert filtered["rows"]==[],filtered
    assert filtered["providerCount"]==0,filtered

    # A bad old counter or non-executed row must not erase a future
    # executable fingerprint even if its other fields match.
    for count in (True,False,1.5,2.0,"2",-1,None,10001):
        data=json.loads(newest.read_text(encoding="utf-8"))
        data["experimentMemory"]["entries"][0]["consecutiveFailures"]=count
        newest.write_text(json.dumps(data),encoding="utf-8")
        filtered,dropped=mod.filter_guidance(payload,[newest])
        assert dropped==0,(count,filtered,dropped)
    data=json.loads(newest.read_text(encoding="utf-8"))
    data["experimentMemory"]["entries"][0].update({
        "executionObserved":False,"consecutiveFailures":2,
    })
    newest.write_text(json.dumps(data),encoding="utf-8")
    filtered,dropped=mod.filter_guidance(payload,[newest])
    assert dropped==0,(filtered,dropped)

# This contract belongs to the actual publication step, not only an
# import-time filter which cannot see experiments executed later.
publish_script=(ROOT/"scripts/publish_brain_learning_memory.sh").read_text(encoding="utf-8")
assert "--negative-memory brain-learning-output/latest.json" in publish_script
assert "--negative-memory automation/brain-repair-memory.json" in publish_script
# Fast Repair must apply the *same* fresh executed-negative Learning ledger
# when its external Brain source is absent and it falls back to persisted
# Learning guidance. Otherwise identical failed experiments are replayed.
fast_workflow=(ROOT/".github/workflows/provider-fast-repair.yml").read_text(
    encoding="utf-8"
)
fallback=fast_workflow.split(
    "if python scripts/import_persistent_brain_learning_guidance.py",1
)[1].split("; then",1)[0]
assert '--negative-memory automation/brain-repair-memory.json' in fallback
assert '--negative-memory "$RUNNER_TEMP/brain-learning-fast-repair.json"' in fallback


# Non-executed/unavailable attempts are not exact negative execution proof and
# must not poison a future executable hypothesis.
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    memory=tmp/"repair-memory.json"
    memory.write_text(json.dumps({
        "entries":[{
            "providerId":"moviebox",
            "profile":"proven_route_terminal_traversal_v1",
            "llmAdvisorExperimentFingerprint":dead,
            # Older memory debited unavailable profiles as failures even
            # though the matching strategy never produced a candidate.
            "consecutiveFailures":4,
            "failures":4,
            "executionObserved":False,
            "lastOutcome":"profile_unavailable",
        }]
    }),encoding="utf-8")
    filtered,dropped=mod.filter_guidance(payload,[memory])
assert dropped==0,(filtered,dropped)
assert filtered["providerCount"]==2,filtered

# Legacy unavailable rows may predate the explicit execution flag. They are
# applicability evidence, and must not blacklist an executable advisor prior.
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    memory=tmp/"repair-memory.json"
    memory.write_text(json.dumps({
        "entries":[{
            "providerId":"moviebox",
            "profile":"proven_route_terminal_traversal_v1",
            "llmAdvisorExperimentFingerprint":dead,
            "consecutiveFailures":2,
            "lastOutcome":"profile_unavailable",
            "lastReason":"planned_profile_not_applicable_to_current_bytes",
        }]
    }),encoding="utf-8")
    filtered,dropped=mod.filter_guidance(payload,[memory])
assert dropped==0,(filtered,dropped)
assert filtered["providerCount"]==2,filtered

# The outer wave scheduler must agree with the import filter. Otherwise an
# imported hypothesis can still be called exhausted without ever executing.
runner_spec=importlib.util.spec_from_file_location(
    "learning_guidance_runner",ROOT/"scripts"/"run_provider_brain_repair.py"
)
assert runner_spec and runner_spec.loader
runner=importlib.util.module_from_spec(runner_spec)
runner_spec.loader.exec_module(runner)
cases=[
    ({"executionObserved":False,"lastOutcome":"profile_unavailable","consecutiveFailures":4},False),
    ({"executionObserved":False,"lastOutcome":"rejected","consecutiveFailures":4},False),
    ({"lastOutcome":"profile_unavailable","consecutiveFailures":2},False),
    ({"lastOutcome":" PROFILE-UNAVAILABLE ","consecutiveFailures":2},False),
    ({"lastOutcome":"not_generated","consecutiveFailures":2},False),
    ({"executionObserved":True,"lastOutcome":"not_generated","consecutiveFailures":3},False),
    ({"executionObserved":True,"lastOutcome":"profile_unavailable","consecutiveFailures":3},False),
    ({"lastOutcome":"rejected","consecutiveFailures":"invalid"},False),
    ({"executionObserved":True,"lastOutcome":"rejected","consecutiveFailures":1},True),
    # A legacy failure without an executed-child receipt is history, not proof.
    ({"lastOutcome":"rejected","consecutiveFailures":1},False),
    ({"lastOutcome":"rejected","consecutiveFailures":4},False),
    ({"executionObserved":True,"lastOutcome":"accepted","consecutiveFailures":0,"successes":1},False),
    ({"executionObserved":True,"lastOutcome":"accepted","consecutiveFailures":1,"successes":1},False),
]
with tempfile.TemporaryDirectory() as tmp:
    tmp=Path(tmp)
    memory=tmp/"repair-memory.json"
    guidance=tmp/"guidance.json"
    original_memory=runner.REPAIR_MEMORY
    runner.REPAIR_MEMORY=memory
    try:
        for evidence,failed in cases:
            memory.write_text(json.dumps({"entries":[{
                "providerId":"moviebox",
                "profile":"proven_route_terminal_traversal_v1",
                "llmAdvisorExperimentFingerprint":dead,
                **evidence,
            }]}),encoding="utf-8")
            filtered,dropped=mod.filter_guidance(payload,[memory])
            assert dropped==int(failed),(evidence,filtered,dropped)
            # Check the same raw guidance too: scheduler correctness must not
            # depend on an earlier import having hidden the erroneous debt.
            guidance.write_text(json.dumps(payload),encoding="utf-8")
            pending=runner.untried_advisor_fingerprints(["moviebox"],guidance)
            assert bool(pending.get("moviebox")) is not failed,(evidence,pending)
            guidance.write_text(json.dumps(filtered),encoding="utf-8")
            imported_pending=runner.untried_advisor_fingerprints(["moviebox"],guidance)
            assert imported_pending==pending,(evidence,imported_pending,pending)
    finally:
        runner.REPAIR_MEMORY=original_memory

# The outer Repair scheduler reads the raw ledger, not the planner's
# executed-only view. No prior, unexecuted or changed-parent receipt may
# exhaust a current-byte family even if its consecutiveFailures is high.
parent_sha="b"*64
wrong_sha="c"*64
outer_plan={"plans":{"published:moviebox":{
    "providerId":"moviebox",
    "signature":"outer-negative-receipt",
    "failureClass":"chain_terminal_gap",
    "parentAuthority":"published-exact-current-bytes",
    "parentArtifactSha256":parent_sha,
    "experimentVariantCount":2,
    "experimentGeneration":2,
    "allowedProfiles":["terminal_transition_graph_v1"],
}}}
def receipt(variant):
    return {
        "providerId":"moviebox",
        "signature":"outer-negative-receipt",
        "failureClass":"chain_terminal_gap",
        "parentArtifactSha256":parent_sha,
        "parentAuthority":"published-exact-current-bytes",
        "profile":"adaptive_runtime_recovery" if variant==0 else "terminal_transition_graph_v1",
        "experimentVariant":variant,
        "experimentGeneration":1 if variant==0 else 2,
        "executionObserved":True,
        "causalExerciseObserved":True,
        "lastOutcome":"rejected",
        "consecutiveFailures":1,
    }
with tempfile.TemporaryDirectory() as td:
    old_memory=runner.REPAIR_MEMORY
    runner.REPAIR_MEMORY=Path(td)/"repair-memory.json"
    try:
        def exhausted(rows):
            runner.REPAIR_MEMORY.write_text(json.dumps({"entries":rows}),encoding="utf-8")
            return runner.exhausted_from_negative_memory(outer_plan)
        first,final=receipt(0),receipt(1)
        assert exhausted([first,final])=={"moviebox"}
        # A previous accepted experiment does not mask a fresh executed failure.
        assert exhausted([first,{**final,"successes":3}])=={"moviebox"}
        for unproved in (
            {**final,"executionObserved":False,"consecutiveFailures":5},
            {**final,"lastOutcome":"not_generated"},
            {**final,"lastOutcome":"profile_unavailable"},
            {**final,"lastOutcome":"accepted"},
            {**final,"causalExerciseObserved":False},
            {**final,"parentArtifactSha256":wrong_sha},
            {**final,"parentArtifactSha256":""},
            {**final,"consecutiveFailures":"malformed"},
            {**final,"experimentGeneration":1},
            {**final,"profile":"adaptive_runtime_recovery"},
            {**final,"providerId":"other-provider"},
            {**final,"lastOutcome":"executed_inconclusive"},
            {**final,"lastOutcome":"pending"},
            {**final,"experimentVariant":True},
            {**final,"experimentVariant":1.5},
            {**final,"experimentVariant":-1},
            {**final,"experimentVariant":2},
            {**final,"experimentVariant":None},
            {**final,"consecutiveFailures":True},
            {**final,"consecutiveFailures":1.5},
            {**final,"experimentGeneration":True},
            {**final,"experimentGeneration":0},
            {**final,"experimentGeneration":2.5},
        ):
            assert exhausted([first,unproved])==set(),unproved
        assert exhausted([first,{**final,"consecutiveFailures":0}])==set()
        for bad_count in (True, 1.5, 0, -1, 1025, "invalid"):
            malformed_plan={"plans":{"published:moviebox":{
                **outer_plan["plans"]["published:moviebox"],
                "experimentVariantCount":bad_count,
            }}}
            assert runner.exhausted_from_negative_memory(malformed_plan)==set(),bad_count
        malformed_parent={"plans":{"published:moviebox":{
            **outer_plan["plans"]["published:moviebox"],
            "parentArtifactSha256":"invalid",
        }}}
        assert runner.exhausted_from_negative_memory(malformed_parent)==set()
    finally:
        runner.REPAIR_MEMORY=old_memory

print("Brain Learning negative-guidance filter contract passed")
