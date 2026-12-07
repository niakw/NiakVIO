#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"update_brain_llm_force_memory.py"
spec=importlib.util.spec_from_file_location("force_memory",SCRIPT)
mod=importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(mod)

fp_a="a"*64
ctx_a="b"*64
base={"schemaVersion":1,"entries":[]}
failed={
    "currentSha":"c"*40,
    "sourceNiakvioSha":"d"*40,
    "sourceBrainLlmSha":"e"*40,
    "rows":[{
        "provider":"demo",
        "mutationFingerprint":fp_a,
        "mutationContextFingerprint":ctx_a,
        "accepted":False,
        "executionObserved":True,
        "materializedMutationObserved":True,
        "reason":"insufficient_playable_stream_proof",
        "baseline":{
            "streamsReturned":7,
            "streamsPlayable":5,
            "identityContradictions":0,
            "variantCoverage":{
                "qualityHeights":[480,720],
                "announcedQualityHeights":[480,720,1080,2160],
                "maxPlayableHeight":720,
                "announcedPlayerCandidates":20,
                "announcedVariantCandidates":40,
                "exploredPlayerRequests":16,
                "reachableHosts":["a.example","b.example"],
                "fanoutStates":["returned-subset","explored-not-resolved"],
            },
        },
        "candidate":{
            "streamsReturned":5,
            "streamsPlayable":5,
            "identityContradictions":0,
            "variantCoverage":{
                "qualityHeights":[480],
                "announcedQualityHeights":[480,720,1080,2160],
                "maxPlayableHeight":480,
                "announcedPlayerCandidates":20,
                "announcedVariantCandidates":27,
                "exploredPlayerRequests":8,
                "reachableHosts":["a.example"],
                "fanoutStates":["returned-subset"],
            },
        },
    }],
}
one=mod.merge(base,failed)
assert len(one["entries"])==1
row=one["entries"][0]
assert row["failures"]==1
assert row["consecutiveFailures"]==1
assert row["successes"]==0
assert row["lastOutcome"]=="rejected"
assert row["lastBaselineCoverage"]=={
    "streamsReturned":7,
    "streamsPlayable":5,
    "identityContradictions":0,
    "qualityHeights":[480,720],
    "announcedQualityHeights":[480,720,1080,2160],
    "maxPlayableHeight":720,
    "announcedPlayerCandidates":20,
    "announcedVariantCandidates":40,
    "exploredPlayerRequests":16,
    "reachableHostCount":2,
    "fanoutStates":["explored-not-resolved","returned-subset"],
}
assert row["lastCandidateCoverage"]["qualityHeights"]==[480]
assert row["lastCandidateCoverage"]["maxPlayableHeight"]==480
assert row["lastCoverageDelta"]["streamsReturned"]==-2
assert row["lastCoverageDelta"]["streamsPlayable"]==0
assert row["lastCoverageDelta"]["maxPlayableHeight"]==-240
assert row["lastCoverageDelta"]["announcedVariantCandidates"]==-13
assert row["lastCoverageDelta"]["exploredPlayerRequests"]==-8
assert row["lastCoverageDelta"]["qualityHeightCount"]==-1
assert "a.example" not in str(row)
assert "b.example" not in str(row)

two=mod.merge(one,failed)
row=two["entries"][0]
assert row["failures"]==2
assert row["consecutiveFailures"]==2

not_executed={
    **failed,
    "rows":[{
        **failed["rows"][0],
        "mutationFingerprint":"9"*64,
        "mutationContextFingerprint":"8"*64,
        "accepted":False,
        "executionObserved":False,
        "reason":"skipped_after_provider_winner",
    }],
}
unchanged=mod.merge(two,not_executed)
assert len(unchanged["entries"])==1
assert unchanged["entries"][0]["mutationFingerprint"]==fp_a
assert unchanged["entries"][0]["failures"]==2

accepted={
    **failed,
    "rows":[{
        **failed["rows"][0],
        "accepted":True,
        "reason":"strict_playable_stream_improvement",
        "repairFamily":{
            "version":1,
            "key":"1"*64,
            "failure":"route-proven-gap",
            "status":"route-proven",
            "archetype":"route-proven-gap:mixed-tag-nested-container",
            "mediaTypes":["movie","tv"],
            "signals":["mixed-tag-nested-container"],
            "stages":["provider-network-zero-result"],
            "mutationSurfaces":["provider-patch"],
        },
        "mechanismFamily":"balanced-class-container",
    }],
}
three=mod.merge(two,accepted)
row=three["entries"][0]
assert row["failures"]==2
assert row["successes"]==1
assert row["consecutiveFailures"]==0
assert row["lastOutcome"]=="accepted"
assert three["schemaVersion"]==2
assert three["validatedFamilyCount"]==1
family=three["validatedFamilies"][0]
assert family["repairFamily"]["key"]=="1"*64
assert family["mechanismFamily"]=="balanced-class-container"
assert family["successCount"]==1
assert family["providers"]==["demo"]
assert family["autoApply"] is False

changed_context={
    **failed,
    "rows":[{
        **failed["rows"][0],
        "mutationContextFingerprint":"f"*64,
    }],
}
four=mod.merge(three,changed_context)
assert len(four["entries"])==2
assert {
    row["mutationContextFingerprint"] for row in four["entries"]
}=={ctx_a,"f"*64}

legacy_bloc = {**two['entries'][0], 'materializedMutationObserved': False,
               'lastMutationSummary': [{'scope': 'provider_bloc'}]}
audited = mod.merge({'entries': [legacy_bloc]}, {})
assert audited['entries'][0]['executionObserved'] is False
assert audited['entries'][0]['failures'] == legacy_bloc['failures']
assert audited['entries'][0]['executionAuditReason'] == 'legacy_bloc_missing_materialization_proof'
verified = {**failed, 'rows': [{**failed['rows'][0],
    'mutationSummary': [{'scope': 'provider_bloc'}], 'materializedMutationObserved': True}]}
retried = mod.merge(audited, verified)
assert retried['entries'][0]['executionObserved'] is True
assert retried['entries'][0]['materializedMutationObserved'] is True
assert mod.merge(retried, {})['entries'][0]['executionObserved'] is True
assert mod.merge({'entries': []}, {**verified, 'rows': [{**verified['rows'][0],
    'materializedMutationObserved': False}]})['entries'] == []
# No execution flag is not an implicit True, including an otherwise accepted
# candidate and a missing materialization attestation for a non-Bloc mutation.
for missing in ("executionObserved", "materializedMutationObserved"):
    row_without_proof = {**accepted["rows"][0],
                         "mutationContextFingerprint": "0"*64}
    row_without_proof.pop(missing, None)
    assert mod.merge({"entries": []}, {**accepted, "rows": [row_without_proof]})["entries"] == []
historical_unattested = {**two["entries"][0], "mutationContextFingerprint": "7"*64}
historical_unattested.pop("executionObserved", None)
historical_unattested.pop("materializedMutationObserved", None)
audited_unattested = mod.merge({"entries": [historical_unattested]}, {})
assert audited_unattested["entries"][0]["executionObserved"] is False
assert audited_unattested["entries"][0]["executionAuditReason"] == "missing_explicit_execution_proof"
assert audited_unattested["entries"][0]["failures"] == 2  # retain raw history, not authority
assert audited_unattested["validatedFamilyCount"] == 0
# Invalid model/harness metrics may not become recorded stream gains, variant
# quality, executed trials or a validated memory prior.
bad = {
    "streamsReturned": True, "streamsPlayable": 2.5,
    "identityContradictions": "1_2",
    "variantCoverage": {
        "qualityHeights": [True, False, 720.5, float("inf"), float("nan"),
                           1080.0, "720", "1_080", 4321, [], {}],
        "announcedQualityHeights": [1e308, 480, "1080"],
        "maxPlayableHeight": 1e308,
        "announcedPlayerCandidates": 1 << 53,
        "announcedVariantCandidates": str(1 << 53),
        "exploredPlayerRequests": "2.5",
    },
}
clean = mod.safe_coverage_summary(bad)
assert clean["streamsReturned"] == 0, clean
assert clean["streamsPlayable"] == 0, clean
assert clean["identityContradictions"] == 0, clean
assert clean["qualityHeights"] == [720, 1080], clean
assert clean["announcedQualityHeights"] == [480, 1080], clean
assert clean["maxPlayableHeight"] == 0, clean
assert clean["announcedPlayerCandidates"] == 0, clean
assert clean["announcedVariantCandidates"] == 0, clean
assert clean["exploredPlayerRequests"] == 0, clean
assert mod.strict_count("16") == 16
assert mod.strict_count(3.0) == 3
assert mod.strict_count(-8) == 0
for invalid in (True, False, 1.5, "1_2", "1.5", float("inf"), float("nan"),
                1e308, 1 << 53, str(1 << 53), {}, []):
    assert mod.strict_count(invalid) == 0, invalid
malformed = {**failed, "rows": [{**failed["rows"][0], "baseline": bad,
                               "candidate": bad, "mutationContextFingerprint": "0"*64}]}
sanitized = mod.merge({"entries": []}, malformed)
entry = sanitized["entries"][0]
assert entry["lastBaselineCoverage"]["streamsPlayable"] == 0
assert entry["lastCoverageDelta"]["streamsPlayable"] == 0
# A malformed historical counter must never create a positive validated family.
poisoned = {**three["entries"][0], "successes": True, "failures": 1e308,
            "consecutiveFailures": float("inf")}
filtered = mod.merge({"entries": [poisoned]}, {})
assert filtered["validatedFamilyCount"] == 0
assert filtered["entries"][0]["successes"] == 0, filtered
assert filtered["entries"][0]["failures"] == 0, filtered
assert filtered["entries"][0]["consecutiveFailures"] == 0, filtered
assert mod.merge(filtered, {})["entries"][0]["successes"] == 0
assert mod.merge({"entries": [poisoned]}, failed)["entries"][0]["failures"] == 1
assert mod.safe_repair_family({"version": float("inf"), "key": "1"*64})["version"] == 1

print("Brain LLM Force candidate memory tests passed, including unverified legacy v3 Bloc reclassification")
