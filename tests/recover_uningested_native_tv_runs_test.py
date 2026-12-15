#!/usr/bin/env python3
"""Exact-source native backfill: real ZIP only, no candidates or foreign runs."""
from __future__ import annotations
import importlib.util
from pathlib import Path

root = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "native_tv_backfill", root/"scripts/recover_uningested_native_tv_runs.py"
)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
repo = "niakw/NiakVIO"
sha = "a"*40
ledger = {
    "schemaVersion": 1, "authority": "official-android-tv-emulator-diagnostic-only",
    "primaryClient": "tv", "rows": [{
        "nativeRunId": "49426679600", "sourceNiakvioSha": sha,
        "proofAuthority": False, "publicationAuthority": False,
        "nativePlaybackAuthority": False, "providerMutationAuthority": False,
    }],
}
def run(n, **kwargs):
    row = {"id":n, "name":"NATIVE - Device Corpus Tests", "status":"completed",
           "head_branch":"main", "event":"workflow_dispatch", "head_sha":sha,
           "head_repository":{"full_name":repo}}
    return {**row, **kwargs}
def archive(n, **kwargs):
    return {"name":f"native-corpus-tv-purstream-global-health-tv-1396-s1e1-{n}",
            "expired":False, **kwargs}
runs = {"workflow_runs":[
    run(49435518896, status="in_progress"),
    run(49430900590),
    run(49426679600),
    run(49417091465),
    run(49411212771),
]}
called=[]
def fetch(path):
    called.append(path)
    if path.endswith("/runs?per_page=100"):
        return runs
    n=int(path.split("/")[-2])
    if n==49430900590: return {"artifacts":[archive(n)]}
    if n==49417091465: return {"artifacts":[archive(n, name=f"native-candidate-tv-webflix-{n}")]}
    if n==49411212771: return {"artifacts":[archive(n)]}
    return {"artifacts":[]}

assert mod.choose(repo, ledger, fetch) == {
    "native_run_id":"49430900590", "native_event_head_sha":sha
}
assert not any("49426679600/artifacts" in p for p in called)
assert not any("49435518896/artifacts" in p for p in called)
assert mod.choose(repo, ledger, fetch, skip="49430900590") == {
    "native_run_id":"49411212771", "native_event_head_sha":sha
}
assert mod.choose(repo, ledger, fetch, skip="49430900590", max_probes=1) is None
for bad in [
    {"name":"Fake workflow"}, {"head_branch":"not-main"},
    {"status":"in_progress"}, {"head_sha":"garbage"},
    {"head_repository":{"full_name":"attacker/NiakVIO"}}, {"event":"pull_request"},
]:
    def fake(path):
        if path.endswith("/runs?per_page=100"):
            return {"workflow_runs":[run(49430900590,**bad)]}
        raise AssertionError("untrusted run reached artifact lookup")
    assert mod.choose(repo, ledger, fake) is None, bad
def expired(path):
    if path.endswith("/runs?per_page=100"):
        return {"workflow_runs":[run(49430900590)]}
    return {"artifacts":[archive(49430900590, expired=True)]}
assert mod.choose(repo, ledger, expired) is None
try:
    mod.choose(repo, {"schemaVersion":1,"rows":[]}, fetch)
except ValueError: pass
else: raise AssertionError("untrusted memory")
def duplicates(path):
    if path.endswith("/runs?per_page=100"):
        return {"workflow_runs":[run(49430900590)]}
    return {"artifacts":[archive(49430900590),archive(49430900590)]}
try:
    mod.choose(repo, ledger, duplicates)
except ValueError: pass
else: raise AssertionError("ambiguous real archives")
workflow = (root/".github/workflows/brain-android-tv-emulator-feedback.yml").read_text(encoding="utf-8")
assert "native_backfill_depth:" in workflow
assert '[[ "$PRIOR_BACKFILL_DEPTH" =~ ^[0-3]$ ]] || exit 2' in workflow
assert 'if [ "$PRIOR_BACKFILL_DEPTH" -ge 3 ]; then' in workflow
assert 'native_backfill_depth="$((PRIOR_BACKFILL_DEPTH + 1))"' in workflow
assert "status=bounded_chain_complete max_dispatches=3" in workflow

print("NATIVE_TV_BACKFILL_FAIL_CLOSED_OK exact_run=true candidate_rejected=true "
      "processed_run_skipped=true stale_rejected=true model_executed=false media_replay=false")
