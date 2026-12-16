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
# Independent source/fixture oracle: this test must validate the *current*
# explicitly pinned Census, not assume a December 9 six-task cohort forever.
# A fresh Black Clover/Kurage positive is not permission to replay unrelated
# historical Papadustream/Purstream lanes.
requested = {
    (mod.cid(row.get("provider")), mod.cid(row.get("lane")))
    for row in trigger.get("targetTasks") or []
    if isinstance(row, dict)
}
assert requested and len(requested) == len(trigger["targetTasks"])
observed = {
    (mod.cid(row.get("provider_id")), mod.cid(row.get("semantic_type"))): row
    for row in source.get("rows") or []
    if isinstance(row, dict)
    and row.get("status") == "playable_unverified"
    and type(row.get("playable")) is int and row["playable"] > 0
    and row.get("identity_safe") is True
    and row.get("contradictions") == 0 and row.get("verified") == 0
}
expected = {}
for pair in requested:
    assert pair in observed, ("missing fresh, safe source-positive", pair)
    row = observed[pair]
    samples = [
        sample["fixture"]
        for sample in row.get("samples") or []
        if isinstance(sample, dict) and isinstance(sample.get("fixture"), dict)
        and sample.get("status") == "playable_unverified"
        and type(sample.get("playable")) is int and sample["playable"] > 0
        and sample.get("contradictions") == 0
    ]
    assert len(samples) == 1
    assert mod.identity(row.get("fixture") or {}) == mod.identity(samples[0])
    expected[pair] = mod.fixture_slug(samples[0], mod.all_fixtures())
actual = {(row["provider"], row["lane"]): row["fixture"] for row in plan["tasks"]}
assert actual == expected, (actual, expected)
assert plan["taskCount"] == len(expected)
assert plan["providerCount"] == len({p for p, _lane in expected})

# All task members must remain within the current provider/identity family;
# the historical 11-lane/6-task source is no longer an executable entitlement.
state_rows = {
    mod.cid(row.get("provider")): row
    for row in status.get("providers") or [] if isinstance(row, dict)
}
fresh = {mod.cid(value) for value in (status.get("mediaEvidence") or {}).get("mediaPositiveFreshProviders") or []}
families = mod.identity_proof_families(
    list(state_rows.values()), overrides.get("provider_patches") or {},
    overrides.get("provider_capabilities") or {}, set(), fresh,
)
eligible = {
    (task["provider"], task["lane"])
    for family in families for task in family["tasks"]
}
assert requested <= eligible, (requested, eligible)
assert requested <= set(observed), (requested, set(observed))
# When every fresh safe positive has an identity-pending lane, our bounded
# request should cover it; a smaller operator-selected cohort stays allowed.
fresh_positive = set(observed) & eligible
assert requested <= fresh_positive
if str(status.get("runId")) == "49902354132":
    assert requested == {("kurage", "anime")}, requested
    assert fresh_positive == {("kurage", "anime")}, fresh_positive
    assert expected[("kurage", "anime")] == "black-clover-2017-s01e01"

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
witness = next(iter(requested))
witness_provider, witness_lane = witness
def source_witness(payload):
    matches = [
        row for row in payload["rows"]
        if mod.cid(row.get("provider_id")) == witness_provider
        and mod.cid(row.get("semantic_type")) == witness_lane
        and row.get("status") == "playable_unverified"
    ]
    assert len(matches) == 1, (witness, len(matches))
    return matches[0]

for bad_status in ("wrong_content", "no_streams", "playable_verified"):
    cloned = copy.deepcopy(source)
    source_witness(cloned)["status"] = bad_status
    assert_refused(raw=cloned)
# On a multi-fixture Census, samples[0] may be a genuine zero-yield
# episode while the sole source-positive fixture occurs later. Tamper exactly
# the positive sample that compile_targets() is supposed to attest; otherwise
# the negative oracle mutates an irrelevant miss and falsely blocks all TV
# validation BEFORE dispatching a real source-positive candidate.
def positive_source_sample(payload):
    rows = [
        item for item in source_witness(payload).get("samples") or []
        if isinstance(item, dict) and isinstance(item.get("fixture"), dict)
        and item.get("status") == "playable_unverified"
        and type(item.get("playable")) is int and item["playable"] > 0
        and item.get("contradictions") == 0
    ]
    assert len(rows) == 1, (witness, len(rows))
    return rows[0]

assert mod.identity(positive_source_sample(source)["fixture"]) == mod.identity(source_witness(source)["fixture"])
for field, value in (("title", "Wrong film or episode"), ("tmdbId", "0")):
    cloned = copy.deepcopy(source)
    positive_source_sample(cloned)["fixture"][field] = value
    assert_refused(raw=cloned)
cloned = copy.deepcopy(source)
positive_source_sample(cloned)["status"] = "no_streams"
assert_refused(raw=cloned)
cloned = copy.deepcopy(source)
source_witness(cloned)["identity_safe"] = False
assert_refused(raw=cloned)
cloned = copy.deepcopy(source)
source_witness(cloned)["contradictions"] = 1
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
# The official TV witness is immutable and runner-isolated; one provider
# cannot hold a branch-wide scheduling mutex while another has ready evidence.
# Keep per-SHA retries serial and internal per-cohort fanout bounded.
assert 'group: native-source-pinned-identity-${{ github.ref }}-${{ github.sha }}' in workflow
assert "cancel-in-progress: false" in workflow
assert "max-parallel: 2" in workflow
assert "group: native-source-pinned-identity-${{ github.ref }}\n" not in workflow
assert "workflow_call:" in native
assert 'if event == "push" and not str(os.environ.get("INPUT_SOURCE_SHA") or "").strip():' in native
assert "inputs.target_providers || 'all'" in native
assert "inputs.target_fixture || 'all'" in native
print("FIELD_SOURCE_PINNED_NATIVE_IDENTITY_TEST_OK"
      f" source_real=true providers={plan['providerCount']} tasks={plan['taskCount']}"
      f" lanes={len({lane for _provider, lane in requested})}"
      " forged_or_stale_rejected=true native_certifications=0")
