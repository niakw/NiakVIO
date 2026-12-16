#!/usr/bin/env python3
"""Fail-closed request and integration contract for existing native TV evidence.

This test never dispatches, replays a provider, claims native player certification
or accesses GitHub. Historic six-run provenance is checked independently; the live target may be a bounded single run.
"""
from __future__ import annotations

import copy
import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location(
    "native_evidence_backfill", ROOT / "scripts/recover_native_source_positive_feedback.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

trigger = ROOT / ".github/triggers/brain-native-positive-feedback-recovery.json"
if trigger.exists():
    request = json.loads(trigger.read_text(encoding="utf-8"))
else:
    # The source-owned trigger file may be created in the next commit.
    request = {
        "schemaVersion": 1,
        "authority": "completed-native-diagnostic-backfill-only",
        "providerMutationAuthority": False,
        "publicationAuthority": False,
        "eventHeadSha": "7b55290d53c8dafbcc86ec1d0640ed4a92ec02fa",
        "runs": [],
    }
source_a = "2e3cc0ab27e81e14709d67730ff8df45da37aa0f"
source_b = "1549704b98deac0431f8288a8b914ea292ee66b9"
expected = [
    (48239899535, "zone-streaming", "the-queen-s-gambit-2020-s01e01", source_a),
    (48239911961, "neko-sama", "high-school-of-the-dead-2010-s01e01", source_a),
    (48239923147, "papadustream", "health-tv-1396-s1e1", source_a),
    (48240117284, "french-manga", "health-anime-95479-s1e1", source_b),
    (48240120168, "kurage", "health-anime-1429-s1e1", source_b),
    (48240181560, "purstream", "health-movie-157336", source_b),
]
if not request["runs"]:
    request["runs"] = [
        {"runId": run, "provider": provider, "fixture": fixture, "sourceSha": source}
        for run, provider, fixture, source in expected
    ]
rows = mod.validate_request(request)
assert 1 <= len(rows) <= 8
assert len(rows) == len(request["runs"])
assert {(x["runId"], x["provider"], x["fixture"], x["sourceSha"]) for x in rows} == {
    (x["runId"], x["provider"], x["fixture"], x["sourceSha"])
    for x in request["runs"]
}
# The historical six-run audit is retained as an independent negative oracle.
# Updating the trigger to ingest a NEW completed native reader cannot require
# unrelated superseded fixture/run IDs forever.
historical = copy.deepcopy(request)
historical["eventHeadSha"] = "7b55290d53c8dafbcc86ec1d0640ed4a92ec02fa"
historical["runs"] = [
    {"runId": rid, "provider": provider, "fixture": fixture, "sourceSha": source}
    for rid, provider, fixture, source in expected
]
assert {(x["runId"], x["provider"], x["fixture"], x["sourceSha"])
        for x in mod.validate_request(historical)} == set(expected)
single = copy.deepcopy(request)
single["runs"] = single["runs"][:1]
assert len(mod.validate_request(single)) == 1
refreshed = copy.deepcopy(request)
refreshed["runs"][0]["expectedNativeReaderStage"] = "hls_ready_identity_unverified"
assert len(mod.validate_request(refreshed)) == len(rows)
refreshed["runs"][0]["expectedNativeReaderStage"] = "player_ready_transport_unverified"
assert len(mod.validate_request(refreshed)) == len(rows)
# The importer can fill the new diagnostic debt on an already observed
# source/run, but never accept a fabricated certification stage.
refreshed["runs"][0]["expectedNativeReaderStage"] = "FULL OK"
try:
    mod.validate_request(refreshed)
except ValueError:
    pass
else:
    raise AssertionError("fabricated native certification stage accepted")

def reject(change):
    payload = copy.deepcopy(request)
    change(payload)
    try:
        mod.validate_request(payload)
    except ValueError:
        pass
    else:
        raise AssertionError("invalid native backfill request accepted")

for key, value in [
    ("schemaVersion", 2),
    ("authority", "production"),
    ("providerMutationAuthority", True),
    ("publicationAuthority", True),
    ("eventHeadSha", "f" * 39),
]:
    reject(lambda x, k=key, v=value: x.__setitem__(k, v))
reject(lambda x: x.__setitem__("runs", []))
reject(lambda x: x.__setitem__("runs", x["runs"] * 2))
# The live cohort may contain only one run. Append a *second* row with the
# same run ID but a distinct fixture so duplicate detection is genuinely
# exercised; assigning runs[0] its current ID was a no-op and blocked CI.
reject(lambda x: x["runs"].append({
    **copy.deepcopy(x["runs"][0]), "fixture": "another-canonical-episode",
}))
reject(lambda x: x["runs"][0].__setitem__("runId", True))
reject(lambda x: x["runs"][0].__setitem__("sourceSha", "f" * 40 + "a"))
# Direct-HEAD official TV replays are admissible only as an *untrusted*
# request. attest_run() still requires immutable GitHub run/resolve/artifact
# provenance before any Brain import. Rejecting sourceSha==eventHeadSha here
# silently dropped the first real Neko Dr. STONE reader result.
direct = copy.deepcopy(request)
direct["eventHeadSha"] = direct["runs"][0]["sourceSha"]
assert len(mod.validate_request(direct)) == len(rows)
assert direct["runs"][0]["sourceSha"] == direct["eventHeadSha"]
assert "selected, reason = selected_source(run, jobs, log, event_head)" in (
    ROOT / "scripts/recover_native_source_positive_feedback.py"
).read_text(encoding="utf-8")
assert 'require(selected == row["sourceSha"]' in (
    ROOT / "scripts/recover_native_source_positive_feedback.py"
).read_text(encoding="utf-8")
reject(lambda x: x["runs"][0].__setitem__("provider", "wrong/provider"))
reject(lambda x: x["runs"][0].__setitem__("fixture", "http://secret.invalid"))
reject(lambda x: x["runs"][0].__setitem__("fixture", ""))
reject(lambda x: x["runs"][0].__setitem__("expectedNativeReaderStage", "FULL OK"))
reject(lambda x: x["runs"][0].__setitem__("provider", ""))

workflow = (ROOT / ".github/workflows/brain-native-positive-feedback-recovery.yml").read_text(encoding="utf-8")
feedback = (ROOT / ".github/workflows/brain-android-tv-emulator-feedback.yml").read_text(encoding="utf-8")
script = (ROOT / "scripts/recover_native_source_positive_feedback.py").read_text(encoding="utf-8")
assert "scripts/recover_native_source_positive_feedback.py" in workflow
assert "GH_TOKEN: ${{ github.token }}" in workflow
assert "cancel-in-progress: false" in workflow
assert "timeout-minutes: 100" in workflow
assert "native_run_id:" in feedback and "native_event_head_sha:" in feedback
assert "resolve_native_reader_execution_source.py" in feedback
assert "observed_in_main" in script and "attest_run" in script
assert "return_run_details" in script and "main" in script
assert "native-corpus-tv-" in script and "selected_source" in script
assert "gh workflow run native-corpus-device-targeted" not in script
assert "providerMutationAuthority" in script and "publicationAuthority" in script

print("FIELD_NATIVE_SOURCE_FEEDBACK_RECOVERY_CONTRACT "
      f"requested_runs={len(rows)} historical_oracle_runs=6 "
      f"source_revisions={len(set(x['sourceSha'] for x in rows))} "
      f"semantic_providers={len(set(x['provider'] for x in rows))} "
      "single_run_and_historical_batch=true strict_tamper_cases=15 "
      "native_replays=0 production_mutations=0")
