#!/usr/bin/env python3
"""Real multi-provider source-positive work-to-native handoff and countertests."""
from __future__ import annotations
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "native_source_replay",ROOT/"scripts/compile_source_pinned_native_identity_replay.py")
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
status=json.loads((ROOT/"automation/provider-census-status.json").read_text())
trigger=json.loads((ROOT/".github/triggers/native-source-identity-replay.json").read_text())
overrides=json.loads((ROOT/"provider-overrides.json").read_text())
raw_path=ROOT/"automation"/f"current-bytes-full-provider-census-{trigger['sourceCensusRunId']}.json"
source=json.loads(raw_path.read_text())

def assert_refused(state=status,raw=source,request=trigger,path=raw_path):
    try:
        mod.compile_targets(state,raw,request,overrides,path)
    except ValueError:
        return
    raise AssertionError("unproven native target accepted")

# Once this historic source run is superseded, the replay must fail closed;
# a test about old evidence must not block an unrelated newer full Census.
if str(status.get("runId"))!=str(trigger.get("sourceCensusRunId")):
    assert_refused()
    print("FIELD_SOURCE_PINNED_NATIVE_IDENTITY_TEST_SUPERSEDED old_source_refused=true")
    sys.exit(0)

plan=mod.compile_targets(status,source,trigger,overrides,raw_path)
expected={
    ("nakios","movie"):"mon-ninja-et-moi-3",
    ("movix-fr","movie"):"health-movie-577922",
    ("zone-streaming","tv"):"the-queen-s-gambit-2020-s01e01",
    ("neko-sama","anime"):"high-school-of-the-dead-2010-s01e01",
    ("papadustream","tv"):"health-tv-1396-s1e1",
}
actual={(r["provider"],r["lane"]):r["fixture"] for r in plan["tasks"]}
assert actual==expected,(actual,expected)
assert plan["taskCount"]==5 and plan["providerCount"]==5
assert plan["nativeDecodedCount"] is None
assert plan["proofAuthority"] is False
assert plan["publicationAuthority"] is False
assert plan["providerMutationAuthority"] is False
assert all(r["requiresCorrectWork"] and r["requiresOfficialNativeDecode"]
           and r["publicationAuthority"] is False
           and r["providerMutationAuthority"] is False for r in plan["tasks"])
assert_refused(request={**trigger,"sourceCensusRunId":"0"})
assert_refused(path=Path("current-bytes-full-provider-census-000000.json"))
assert_refused(request={**trigger,"maxNativeTasks":0})
assert_refused(request={**trigger,"targetTasks":trigger["targetTasks"]*2})
for p,l in (("castle","movie"),("wookafr","tv"),("nakios","tv")):
    assert_refused(request={**trigger,"targetTasks":[{"provider":p,"lane":l}]})
assert_refused(state={**status,"runId":"999999999"})
assert_refused(state={**status,"mediaEvidence":{
    **status["mediaEvidence"],"mediaPositiveFreshProviders":["castle"]}})
for bad_status in ("wrong_content","no_streams","playable_verified"):
    cloned=copy.deepcopy(source)
    raw=next(x for x in cloned["rows"] if x.get("provider_id")=="nakios"
             and x.get("semantic_type")=="movie")
    raw["status"]=bad_status
    assert_refused(raw=cloned)
for field,value in (("title","Wrong movie"),("tmdbId","0")):
    cloned=copy.deepcopy(source)
    raw=next(x for x in cloned["rows"] if x.get("provider_id")=="nakios"
             and x.get("semantic_type")=="movie")
    raw["samples"][0]["fixture"][field]=value
    assert_refused(raw=cloned)
cloned=copy.deepcopy(source)
raw=next(x for x in cloned["rows"] if x.get("provider_id")=="nakios"
         and x.get("semantic_type")=="movie")
raw["samples"][0]["status"]="no_streams"
assert_refused(raw=cloned)

with tempfile.TemporaryDirectory() as td:
    dest=Path(td)/"proof.json"
    proc=subprocess.run([
        sys.executable,str(ROOT/"scripts/compile_source_pinned_native_identity_replay.py"),
        "--status",str(ROOT/"automation/provider-census-status.json"),
        "--trigger",str(ROOT/".github/triggers/native-source-identity-replay.json"),
        "--overrides",str(ROOT/"provider-overrides.json"),
        "--source-census",str(raw_path),"--output",str(dest),
    ],text=True,capture_output=True,check=True,timeout=45)
    assert "identity_proven=false" in proc.stdout
    assert json.loads(dest.read_text())==plan

workflow=(ROOT/".github/workflows/native-source-identity-replay.yml").read_text()
native=(ROOT/".github/workflows/native-corpus-device-targeted.yml").read_text()
for expected_fragment in (
    "max-parallel: 2","fail-fast: false",
    "tests/source_pinned_native_identity_replay_test.py",
    "scripts/compile_source_pinned_native_identity_replay.py",
    "native-corpus-device-targeted.yml",
    "return_run_details",
    "workflow_run_id",
    "target_fixture:","matrix.fixture","target_providers:","matrix.provider",
    "FIELD_SOURCE_NATIVE_TERMINAL",
):
    assert expected_fragment in workflow,expected_fragment
assert "workflow_call:" in native
assert 'if event == "push" and not str(os.environ.get("INPUT_SOURCE_SHA") or "").strip():' in native
assert "inputs.target_providers || 'all'" in native
assert "inputs.target_fixture || 'all'" in native
print("FIELD_SOURCE_PINNED_NATIVE_IDENTITY_TEST_OK"
      " source_real=true providers=5 tasks=5 lanes=3"
      " missing_slug_resolved=true forged_or_stale_rejected=true"
      " native_certifications=0")
