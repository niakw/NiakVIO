#!/usr/bin/env python3
"""Old red / new green: dispatch event HEAD != actual source checkout."""
from __future__ import annotations

import importlib.util
import copy
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "native_reader_source", ROOT / "scripts/resolve_native_reader_execution_source.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
# The helper imports a neighboring module when loaded as an ordinary script.
import sys
sys.path.insert(0, str(ROOT / "scripts"))
spec.loader.exec_module(mod)

HEAD = "7b55290d53c8dafbcc86ec1d0640ed4a92ec02fa"
PIN = "1549704b98deac0431f8288a8b914ea292ee66b9"
PROVIDER = "kurage"
FIXTURE = "health-anime-1429-s1e1"
RUN = {
    "id": 48240120168,
    "name": "NATIVE - Device Corpus Tests",
    "path": ".github/workflows/native-corpus-device-targeted.yml",
    "event": "workflow_dispatch",
    "head_branch": "main",
    "head_sha": HEAD,
    "status": "completed",
    "conclusion": "failure",
}
JOBS = [
    {"name": "resolve", "conclusion": "success", "steps": [
        {"name": "Resolve selected devices and manifests", "conclusion": "success"}]},
    {"name": f"native-corpus (tv, {FIXTURE}, {PROVIDER}, manifest.json, global, false, false, {PIN})",
     "conclusion": "failure", "steps": [
         {"name": "Checkout exact Niakvio generation", "conclusion": "success"},
         {"name": "Execute six works across every provider in isolated Android TV emulator",
          "conclusion": "failure"}]},
]
MARK = (f"2026-12-09T05:59:24.1110256Z FIELD_NATIVE_TARGET_SOURCE_ATTESTATION "
        f"source_sha={PIN} provider={PROVIDER} fixture={FIXTURE} "
        "device=tv candidate=false")
assert PIN != HEAD
assert mod.selected_source(RUN, JOBS, MARK, HEAD) == (
    PIN, "exact-pinned-native-source")
assert mod.selected_source({**RUN, "head_sha": PIN}, JOBS, MARK, PIN) == (
    PIN, "native-source-equals-head")
assert mod.selected_source({**RUN, "event": "push"}, JOBS, "", HEAD) == (
    HEAD, "push-head")
assert mod.selected_source(RUN, JOBS, "", HEAD) == (
    HEAD, "dispatch-head-no-exact-fixture")
# The parent may fail at the reader gate; its pinned diagnostic still belongs
# to the executed provider bytes. This never grants native playback authority.
bad = [
    ({**RUN, "name": "Other"}, JOBS, MARK, HEAD),
    ({**RUN, "path": "other.yml"}, JOBS, MARK, HEAD),
    ({**RUN, "head_sha": "f" * 40}, JOBS, MARK, HEAD),
    (RUN, JOBS, MARK + "\n" + MARK, HEAD),
    (RUN, JOBS, MARK.replace(PIN, "f" * 40)
     + "\n" + MARK, HEAD),
    (RUN, JOBS, MARK.replace("candidate=false", "candidate=true"), HEAD),
    (RUN, JOBS, MARK.replace("candidate=false", "candidate=no"), HEAD),
    (RUN, JOBS, MARK.replace(PROVIDER, "nakios"), HEAD),
    (RUN, JOBS, MARK.replace(FIXTURE, "wrong-fixture"), HEAD),
    (RUN, JOBS[:1], MARK, HEAD),
    (RUN, [dict(JOBS[0], conclusion="failure"), JOBS[1]], MARK, HEAD),
]
not_checked_out = copy.deepcopy(JOBS)
not_checked_out[1]["steps"][0]["conclusion"] = "failure"
bad.append((RUN, not_checked_out, MARK, HEAD))
for i, (run, jobs, log, head) in enumerate(bad):
    try:
        mod.selected_source(run, jobs, log, head)
    except ValueError:
        pass
    else:
        raise AssertionError(f"source provenance tamper unexpectedly accepted: {i}")

workflow = (ROOT / ".github/workflows/brain-android-tv-emulator-feedback.yml").read_text()
assert "Resolve actual native execution source from attested TV matrix" in workflow
assert "resolve_native_reader_execution_source.py" in workflow
assert "ref: ${{ steps.execution_source.outputs.sha }}" in workflow
assert 'NATIVE_SOURCE_SHA=${{ steps.execution_source.outputs.sha }}' in workflow
preflight = (ROOT / ".github/workflows/brain-native-evidence-preflight.yml").read_text()
assert "tests/native_reader_execution_source_test.py" in preflight
print("FIELD_NATIVE_READER_SOURCE_RECONCILIATION_TEST passed=true "
      "real_run_head_drift=true original_6_children_attributable=true "
      "tamper_countertests=12 native_repairs_certified=0")
