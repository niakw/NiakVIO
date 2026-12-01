#!/usr/bin/env python3
"""Real-run negative witness plus exact selected-profile positive control."""
import copy
import hashlib
import importlib.util
import json
import tempfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "representative_guard",ROOT/"scripts/brain_force_representative_plan_guard.py"
)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
actual=json.loads(
    (ROOT/"automation/provider-brain-repair-42414140056.json").read_text(encoding="utf-8")
)
RUN_ID="42414140056"
SOURCE_SHA="8b5ef622df9c558e028ba646351c0779ee3de0fd"
assert actual["sourceCensusRunId"]==RUN_ID+"-pre-repair"
assert actual["experienceMemory"]["sourceSha"]==SOURCE_SHA
assert actual["processedProviders"]==["allanime"] and actual["acceptedRepairCount"]==0
try:
    mod.verify(actual,provider="allanime",profile="terminal_transition_graph_v9")
except ValueError as exc:
    assert "not selected" in str(exc),exc
else:
    raise AssertionError("Historical wrong-profile FORCE replay became green")
positive=copy.deepcopy(actual)
plan=positive["waves"][0]["batches"][0]["brain"]["plans"]["published:allanime"]
plan["forcePreferredSelected"]=True
plan["postExhaustionStrategyProfile"]="terminal_transition_graph_v9"
plan["allowedProfiles"]=["terminal_transition_graph_v9"]
assert mod.verify(positive,provider="allanime",profile="terminal_transition_graph_v9",run_id=RUN_ID,source_sha=SOURCE_SHA)==1
for wrong in ("terminal_transition_graph_v8","unknown_v900"):
    try:
        mod.verify(positive,provider="allanime",profile=wrong)
    except ValueError:pass
    else:raise AssertionError("Nonselected strategy accepted")
# Current-byte authority is independent from plan selection. All four
# production manifests must project the same provider file and the exact
# generated attempt parent must hash to those current bytes.
with tempfile.TemporaryDirectory() as tmp_raw:
    tmp=Path(tmp_raw)
    provider_bytes=b'/* exact current representative */\n'
    provider_rel=Path("providers/allanime--nuvio--current.js")
    (tmp/provider_rel).parent.mkdir(parents=True,exist_ok=True)
    (tmp/provider_rel).write_bytes(provider_bytes)
    expected=hashlib.sha256(provider_bytes).hexdigest()
    for rel,filename in (
        ("manifest.json",str(provider_rel)),
        ("vf/manifest.json","../"+str(provider_rel)),
        ("no-anime/manifest.json","../"+str(provider_rel)),
        ("vf-no-anime/manifest.json","../"+str(provider_rel)),
    ):
        path=tmp/rel
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(json.dumps({"scrapers":[{"id":"ALLANIME","filename":filename}]})+"\n",encoding="utf-8")
    current=copy.deepcopy(positive)
    current["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"]=[{
        "provider":"allanime","profile":"terminal_transition_graph_v9",
        "status":"generated","parentSha256":expected,"repairSha256":"c"*64,
    }]
    assert mod.verify_current_parent(
        current,provider="allanime",profile="terminal_transition_graph_v9",root=tmp,
    )==expected
    stale=copy.deepcopy(current)
    stale["waves"][0]["batches"][0]["brain"]["attemptDiagnostics"][0]["parentSha256"]="d"*64
    try:
        mod.verify_current_parent(
            stale,provider="allanime",profile="terminal_transition_graph_v9",root=tmp,
        )
    except ValueError as exc:
        assert "superseded provider bytes" in str(exc),exc
    else:
        raise AssertionError("superseded current-parent FORCE report accepted")
    divergent=tmp/"vf-no-anime/manifest.json"
    divergent.write_text(json.dumps({"scrapers":[{"id":"ALLANIME","filename":"../providers/other.js"}]})+"\n",encoding="utf-8")
    (tmp/"providers/other.js").write_text("different",encoding="utf-8")
    try:
        mod.current_provider_path(tmp,"allanime")
    except ValueError as exc:
        assert "disagree" in str(exc),exc
    else:
        raise AssertionError("manifest provider-byte divergence accepted")

for broken in (
    {**positive,"processedProviders":["allanime","4khdhub"]},
    {**positive,"schemaVersion":None},
    {**positive,"waves":[]},
):
    try:
        mod.verify(broken,provider="allanime",profile="terminal_transition_graph_v9")
    except ValueError:pass
    else:raise AssertionError("Unverified mixed/malformed FORCE report accepted")
# Copying the exact accepted-looking plan onto a stale "latest" artifact
# must fail on provenance even for the same provider and profile.
for wrong_run, wrong_sha in (
    ("42413160855", SOURCE_SHA),
    (RUN_ID, "b"*40),
    ("not-a-github-run", SOURCE_SHA),
):
    try:
        mod.verify(
            positive, provider="allanime", profile="terminal_transition_graph_v9",
            run_id=wrong_run, source_sha=wrong_sha,
        )
    except ValueError:
        pass
    else:
        raise AssertionError("stale-run or wrong-SHA FORCE report accepted")
print("FORCE representative plan selection gate passed; playable media unproven")
