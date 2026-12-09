#!/usr/bin/env python3
"""A workflow_dispatch HEAD drift is safe only with exact source witness."""
from __future__ import annotations

import importlib.util
import copy
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "native_child_pin",ROOT/"scripts/verify_source_pinned_native_child.py")
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

SOURCE="a"*40
HEAD="b"*40
PROVIDER="kurage"
FIXTURE="health-anime-1429-s1e1"
RUN_ID=987123456
event={
    "id":RUN_ID,"path":".github/workflows/native-corpus-device-targeted.yml",
    "event":"workflow_dispatch","status":"completed",
    "conclusion":"success","head_sha":HEAD,
}
jobs=[
    {"name":"resolve","conclusion":"success","steps":[
        {"name":"Checkout selected Niakvio generation","conclusion":"success"},
        {"name":"Resolve selected devices and manifests","conclusion":"success"},
    ]},
    {"name":f"native-corpus (tv, {FIXTURE}, {PROVIDER}, vf/manifest.json, vf, false, false, {SOURCE})",
     "conclusion":"success","steps":[
        {"name":"Checkout exact Niakvio generation","conclusion":"success"},
        {"name":"Execute six works across every provider in isolated Android TV emulator","conclusion":"success"},
    ]},
]
log=(f"2026-12-09T05:42:11.123456Z FIELD_NATIVE_TARGET_SOURCE_ATTESTATION "
     f"source_sha={SOURCE} provider={PROVIDER} fixture={FIXTURE} device=tv candidate=false\n")
kw={"source_sha":SOURCE,"provider":PROVIDER,"fixture":FIXTURE,"run_id":RUN_ID}

assert mod.verify_child(event,jobs,log,**kw)==(True,"dispatch-head-drift-source-pinned")
assert mod.verify_child({**event,"head_sha":SOURCE},jobs,log,**kw)==(True,"exact-pinned-child")
native_failure=copy.deepcopy(jobs)
native_failure[1]["conclusion"]="failure"
native_failure[1]["steps"][1]["conclusion"]="failure"
assert mod.verify_child({**event,"conclusion":"failure"},native_failure,log,**kw)[0] is True

bad=[
    ({**event,"head_sha":"c"*39},jobs,log,kw,"invalid-child-event-head"),
    ({**event,"event":"push"},jobs,log,kw,"different-child-event"),
    ({**event,"path":".github/workflows/other.yml"},jobs,log,kw,"different-child-workflow"),
    ({**event,"id":1},jobs,log,kw,"different-child-workflow"),
    ({**event,"status":"in_progress"},jobs,log,kw,"nonterminal-child"),
    (event,[{**jobs[0],"conclusion":"failure"},jobs[1]],log,kw,"resolve-not-successful"),
    (event,[jobs[0],{**jobs[1],"name":"native-corpus (tv, other, kurage,...)"}],log,kw,"native-work-scope-mismatch"),
    (event,jobs,"",kw,"exact-source-selection-not-attested"),
    (event,jobs,log.replace(SOURCE,"c"*40),kw,"exact-source-selection-not-attested"),
    (event,jobs,log.replace(FIXTURE,"wrong-fixture"),kw,"exact-source-selection-not-attested"),
    (event,jobs,log.replace("candidate=false","candidate=true"),kw,"exact-source-selection-not-attested"),
    (event,jobs,log+log,kw,"exact-source-selection-not-attested"),
    (event,jobs,log.replace("FIELD_NATIVE_TARGET_SOURCE_ATTESTATION","print('FIELD_NATIVE_TARGET_SOURCE_ATTESTATION"),kw,"exact-source-selection-not-attested"),
    (event,jobs,log,{**kw,"provider":"nakios"},"exact-source-selection-not-attested"),
    (event,jobs,log,{**kw,"run_id":0},"invalid-request"),
]
for i,(run,rows,output,request,reason) in enumerate(bad):
    actual=mod.verify_child(run,rows,output,**request)
    assert actual==(False,reason),(i,actual,reason)
not_checked_out=copy.deepcopy(jobs)
not_checked_out[1]["steps"][0]["conclusion"]="failure"
assert mod.verify_child(event,not_checked_out,log,**kw)==(
    False,"native-source-checkout-not-proved")
no_player=copy.deepcopy(jobs)
no_player[1]["steps"][1]["conclusion"]="failure"
assert mod.verify_child(event,no_player,log,**kw)==(
    False,"native-reader-test-not-successful")

workflow=(ROOT/".github/workflows/native-source-identity-replay.yml").read_text()
child=(ROOT/".github/workflows/native-corpus-device-targeted.yml").read_text()
assert "verify_source_pinned_native_child" in workflow
assert "read_resolve_job_log" in workflow
assert "Resolve selected devices and manifests" in child
assert "FIELD_NATIVE_TARGET_SOURCE_ATTESTATION" in child
assert ('ref: $'+'{{ matrix.sourceSha }}') in child
assert ('ref: $'+'{{ inputs.source_sha || github.sha }}') in child
assert "return_run_details" in workflow
assert "dispatch_monotonic=time.monotonic()" in workflow
assert "error.code==404 and time.monotonic()-dispatch_monotonic<120" in workflow
assert "reason=run_not_yet_indexed" in workflow
assert "time.sleep(8)" in workflow
assert 'child.get("head_sha")!=sha' not in workflow
assert "max-parallel: 2" in workflow
print("FIELD_SOURCE_NATIVE_CHILD_HEAD_DRIFT_TEST passed=true "
      "mismatched_main_head_accepted_only_with_exact_source=true "
      "tamper_countertests=17 privacy=true native_certifications=0")
