#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
SCRIPT=ROOT/"scripts"/"import_persistent_brain_learning_guidance.py"
spec=importlib.util.spec_from_file_location("persistent_learning_import",SCRIPT)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

from brain_llm_experiment import fingerprint

CURRENT="2"*40
SOURCE="1"*40
EXPERIMENT={
    "routePolicy":"owned_plus_peer", "recipePolicy":"current_only",
    "roleOrder":["search","detail","api","episode","player","source","other"],
    "terminalOnly":False, "aliasSearch":True, "responseSalvage":True,
    "documentRequestMining":True, "sessionBootstrap":False,
    "maxDepth":5, "maxPages":30, "maxEmbeds":24, "maxRecipePasses":5,
}
FP=fingerprint(EXPERIMENT)

def payload(source=CURRENT):
    return {
        "schemaVersion":2,
        "sourceSha":source,
        "brainLlmSha":"b"*40,
        "publicationAuthority":False,
        "directMutationAuthority":False,
        "proofAuthority":False,
        "rawMutationContentRetained":False,
        "minConfidence":0.8,
        "providerCount":1,
        "rows":[{
            "providerId":"moviebox",
            "failureClass":"route_proven_gap",
            "targetLayer":"provider",
            "strategy":"meta-gap-search-contract-fallback",
            "profile":"search_contract_inference_v1",
            "confidence":0.86,
            "priorOnly":True,
            "experiment":EXPERIMENT,
            "experimentFingerprint":FP,
        }],
    }

normalized,stats=mod.normalize(payload(),current_sha=CURRENT,repo_root=ROOT,negative_memory={})
assert normalized["sourceSha"]==CURRENT,normalized
assert normalized["providerCount"]==1,normalized
row=normalized["rows"][0]
assert row["providerId"]=="moviebox",row
assert row["profile"]=="search_contract_inference_v1",row
assert row["experimentFingerprint"]==FP,row
assert row["guidanceKind"]=="meta-gap-synthesis",row
assert stats["droppedProviderDriftRows"]==0,stats

failed_memory={"entries":[{
    "providerId":"moviebox",
    "profile":"search_contract_inference_v1",
    "llmAdvisorExperimentFingerprint":FP,
    "consecutiveFailures":1,
    "executionObserved":True,
}]}
filtered,stats=mod.normalize(payload(),current_sha=CURRENT,repo_root=ROOT,negative_memory=failed_memory)
assert filtered["providerCount"]==0,filtered
assert filtered["rows"]==[],filtered
assert stats["droppedFailedFingerprintRows"]==1,stats

original=mod.source_drift
try:
    mod.source_drift=lambda _root,_source,_current:(["MEMORY.md"],{"moviebox"})
    drifted,stats=mod.normalize(payload(SOURCE),current_sha=CURRENT,repo_root=ROOT,negative_memory={})
finally:
    mod.source_drift=original
assert drifted["providerCount"]==0,drifted
assert drifted["rows"]==[],drifted
assert stats["droppedProviderDriftRows"]==1,stats

unsafe=payload()
unsafe["publicationAuthority"]=True
try:
    mod.normalize(unsafe,current_sha=CURRENT,repo_root=ROOT,negative_memory={})
except ValueError:
    pass
else:
    raise AssertionError("unsafe persistent Learning authority must be rejected")

# Explicit V2 experiments must match their claimed digest. A missing digest
# cannot be computed by a generic helper and then presented as an existing
# experiment. Schema must be a native integer, not a coerced boolean/string.
for invalid in ("",None,True,"f"*63,"F"*64,"a"*64):
    value=payload()
    value["rows"][0]["experimentFingerprint"]=invalid
    kept,counts=mod.normalize(value,current_sha=CURRENT,repo_root=ROOT)
    assert kept["rows"]==[] and counts["rejectedMalformedRows"]==1,(invalid,kept,counts)
for invalid in (None,True,False,"1","2",0,3,1.0,[],{}):
    value=payload()
    value["schemaVersion"]=invalid
    try: mod.normalize(value,current_sha=CURRENT,repo_root=ROOT)
    except ValueError: pass
    else: raise AssertionError(("invalid persistent schema accepted",invalid))
for invalid in (float("nan"),float("inf"),True,"not-a-number"):
    value=payload()
    value["rows"][0]["confidence"]=invalid
    kept,counts=mod.normalize(value,current_sha=CURRENT,repo_root=ROOT)
    assert kept["rows"]==[] and counts["rejectedMalformedRows"]==1,(invalid,kept,counts)
for invalid in ("not-object",None,[],42):
    value=payload()
    value["rows"][0]["experiment"]=invalid
    kept,counts=mod.normalize(value,current_sha=CURRENT,repo_root=ROOT)
    assert kept["rows"]==[] and counts["rejectedMalformedRows"]==1,(invalid,kept,counts)
# Positive cohort witness: one bad advisor proposal cannot poison a healthy
# different-provider prior. All malformed rows stay non-executable.
two=payload()
two["rows"]=[{**two["rows"][0],"experimentFingerprint":"0"*64},
             {**two["rows"][0],"providerId":"healthy-provider"}]
two["providerCount"]=2
recovered,counts=mod.normalize(two,current_sha=CURRENT,repo_root=ROOT)
assert recovered["providerCount"]==1 and [r["providerId"] for r in recovered["rows"]]==["healthy-provider"],(recovered,counts)
assert counts["rejectedMalformedRows"]==1,counts
# A v1 historical row remains diagnostic-only, with no executable experiment.
v1=payload()
v1["schemaVersion"]=1
v1["rows"]=[{k:v for k,v in v1["rows"][0].items() if k not in {"experiment","experimentFingerprint"}}]
older,older_stats=mod.normalize(v1,current_sha=CURRENT,repo_root=ROOT)
assert older["providerCount"]==0 and older["rows"]==[],older
assert older_stats["legacyDiagnosticRows"]==1,older_stats
assert older["legacyDiagnosticRowCount"]==1,older
# Defense in depth: even a caller bypassing the importer cannot promote a
# historical V1 row without an executable fingerprint into an advisor plan.
for guidance_kind in ("external-brain-llm","persistent-learning"):
    bypass=mod.brain._validated_guidance_rows(
        v1,current_sha=CURRENT,require_exact_sha=True,
        guidance_kind=guidance_kind,
    )
    assert bypass==[],(guidance_kind,bypass)

assert older["publicationAuthority"] is False and older["proofAuthority"] is False
# The runtime must reject non-finite, boolean or malformed confidence even if a
# caller bypasses the importers. Python's min(1.0, NaN) otherwise becomes 1.0.
for invalid in (float("nan"),float("inf"),-float("inf"),True,False,"nan","inf","not-a-number"):
    raw=payload()
    raw["rows"][0]["confidence"]=invalid
    for guidance_kind in ("external-brain-llm","persistent-learning"):
        admitted=mod.brain._validated_guidance_rows(
            raw,current_sha=CURRENT,require_exact_sha=True,
            guidance_kind=guidance_kind,
        )
        assert admitted==[],(invalid,guidance_kind,admitted)


# CLI reuses both negative ledgers, not just the first one.
script=SCRIPT.read_text(encoding="utf-8")
assert 'action="append", default=[]' in script, "persistent importer must support independent negative ledgers"
assert "validate_persistent_rows(value)" in script
workflow=(ROOT/".github/workflows/provider-recognition-repair-v6.yml").read_text(encoding="utf-8")
assert "scripts/import_persistent_brain_learning_guidance.py" in workflow
assert "brain-learning-llm-guidance-repair.json" in workflow
assert 'python - "$RUNNER_TEMP/brain-learning-llm-guidance.json"' not in workflow, "unsafe inline SHA rebind remains in Repair"
assert "if python scripts/import_persistent_brain_learning_guidance.py" in workflow
assert "reason=persistent-guidance-source-or-schema-rejected" in workflow, "invalid optional prior must not abort Repair"

private=payload()
private["privateContentRetained"]=True
try: mod.normalize(private,current_sha=CURRENT,repo_root=ROOT)
except ValueError: pass
else: raise AssertionError("private-retaining Learning guidance imported")

# Exercise the real CLI with two independent negative-memory files. The
# optional historical guidance must be source-pinned and both ledgers must
# remove their respective executed-negative experiments.
with tempfile.TemporaryDirectory() as work:
    directory=Path(work)
    input_file=directory/"input.json"
    output_file=directory/"output.json"
    first_file=directory/"repair.json"
    second_file=directory/"learning.json"
    value=payload()
    other={**value["rows"][0], "providerId":"other-provider"}
    value["rows"].append(other)
    value["providerCount"]=2
    input_file.write_text(json.dumps(value),encoding="utf-8")
    first_file.write_text(json.dumps({"entries":[{
        "providerId":"moviebox","profile":"search_contract_inference_v1",
        "llmAdvisorExperimentFingerprint":FP,"consecutiveFailures":1,
        "executionObserved":True,"lastOutcome":"rejected"
    }]}),encoding="utf-8")
    second_file.write_text(json.dumps({"experimentMemory":{"entries":[{
        "providerId":"other-provider","profile":"search_contract_inference_v1",
        "llmAdvisorExperimentFingerprint":FP,"consecutiveFailures":1,
        "executionObserved":True,"lastOutcome":"rejected"
    }]}}),encoding="utf-8")
    result=subprocess.run([
        sys.executable,str(SCRIPT),"--input",str(input_file),
        "--output",str(output_file),"--current-sha",CURRENT,
        "--negative-memory",str(first_file),
        "--negative-memory",str(second_file),
    ],text=True,capture_output=True,check=False)
    assert result.returncode==0,(result.stdout,result.stderr)
    imported=json.loads(output_file.read_text(encoding="utf-8"))
    assert imported["sourceSha"]==CURRENT and imported["sourcePersistentLearningSha"]==CURRENT,imported
    assert imported["rows"]==[] and imported["providerCount"]==0,imported
    assert "failed_fingerprints=2" in result.stdout,result.stdout

print("Persistent Brain Learning guidance import contract passed")
