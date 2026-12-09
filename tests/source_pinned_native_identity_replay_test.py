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
    ("french-manga","anime"):"health-anime-95479-s1e1",
    ("kurage","anime"):"health-anime-1429-s1e1",
    ("purstream","movie"):"health-movie-157336",
    ("purstream","tv"):"health-tv-1396-s1e1",
    ("papadustream","anime"):"health-anime-95479-s1e1",
    ("papadustream","movie"):"health-movie-157336",
}
actual={(r["provider"],r["lane"]):r["fixture"] for r in plan["tasks"]}
assert actual==expected,(actual,expected)
assert plan["taskCount"]==6 and plan["providerCount"]==4

# The first (already dispatched) native cohort and this nonoverlapping cohort
# cover ALL eleven real source media-positive identity debt lanes. They cannot
# accidentally replay a prior provider/lane and count it as wider coverage.
first_cohort={
    ("nakios","movie"),("movix-fr","movie"),("zone-streaming","tv"),
    ("neko-sama","anime"),("papadustream","tv"),
}
positive_rows={
    str(row["provider"]).strip().casefold().replace("_","-"):row
    for row in status.get("providers") or [] if isinstance(row,dict)
}
fresh=set((status.get("mediaEvidence") or {}).get("mediaPositiveFreshProviders") or [])
all_pending={
    (p,task["lane"])
    for family in mod.identity_proof_families(
        list(positive_rows.values()),overrides.get("provider_patches") or {},
        overrides.get("provider_capabilities") or {},set(),fresh)
    for task in family["tasks"]
    for p in (task["provider"],)
}
assert set(actual).isdisjoint(first_cohort)
assert set(actual)|first_cohort==all_pending,(set(actual)|first_cohort,all_pending)
assert len(all_pending)==11 and len({p for p,_ in all_pending})==8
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
    raw=next(x for x in cloned["rows"] if x.get("provider_id")=="purstream"
             and x.get("semantic_type")=="movie")
    raw["status"]=bad_status
    assert_refused(raw=cloned)
for field,value in (("title","Wrong movie"),("tmdbId","0")):
    cloned=copy.deepcopy(source)
    raw=next(x for x in cloned["rows"] if x.get("provider_id")=="purstream"
             and x.get("semantic_type")=="movie")
    raw["samples"][0]["fixture"][field]=value
    assert_refused(raw=cloned)
cloned=copy.deepcopy(source)
raw=next(x for x in cloned["rows"] if x.get("provider_id")=="purstream"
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
    "target_fixture","matrix.fixture","target_providers","matrix.provider",
    "FIELD_SOURCE_NATIVE_TERMINAL",
    "FIELD_SOURCE_NATIVE_SOURCE_ATTESTED",
    "read_resolve_job_log",
    "verify_source_pinned_native_child",
):
    assert expected_fragment in workflow,expected_fragment
assert "workflow_call:" in native
assert 'if event == "push" and not str(os.environ.get("INPUT_SOURCE_SHA") or "").strip():' in native
assert "inputs.target_providers || 'all'" in native
assert "inputs.target_fixture || 'all'" in native
print("FIELD_SOURCE_PINNED_NATIVE_IDENTITY_TEST_OK"
      " source_real=true providers=4 tasks=6 lanes=3"
      " missing_slug_resolved=true forged_or_stale_rejected=true"
      " native_certifications=0")
