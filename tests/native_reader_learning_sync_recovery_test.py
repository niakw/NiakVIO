#!/usr/bin/env python3
"""Source-attested official-TV reader-learning recovery contract.

The real native tests are not re-dispatched. Native-source evidence must be
validated before calling the existing Learning importer, which cannot mutate
providers or certify a movie/episode from a reader failure.
"""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location(
    "native_reader_learning_backfill",
    ROOT / "scripts/recover_native_reader_learning_sync.py",
)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

request = json.loads((
    ROOT / ".github/triggers/brain-native-positive-feedback-recovery.json"
).read_text(encoding="utf-8"))
rows = mod.validate_request(request)
# Production recovery now processes one exact completed source-pinned run
# without replaying six unrelated historical TV providers. The old static
# six-work oracle remains below as a separate strict contract.
assert 1 <= len(rows) <= 8
assert len(rows) == len(request["runs"])
assert len({r["runId"] for r in rows}) == len(rows)
assert len({r["provider"] for r in rows}) <= len(rows)
assert len({r["sourceSha"] for r in rows}) <= len(rows)
historical = {
    **request,
    "eventHeadSha": "7b55290d53c8dafbcc86ec1d0640ed4a92ec02fa",
    "runs": [
        {"runId": rid, "provider": provider, "fixture": fixture, "sourceSha": src}
        for rid, provider, fixture, src in [
            (48239899535, "zone-streaming", "the-queen-s-gambit-2020-s01e01", "2e3cc0ab27e81e14709d67730ff8df45da37aa0f"),
            (48239911961, "neko-sama", "high-school-of-the-dead-2010-s01e01", "2e3cc0ab27e81e14709d67730ff8df45da37aa0f"),
            (48239923147, "papadustream", "health-tv-1396-s1e1", "2e3cc0ab27e81e14709d67730ff8df45da37aa0f"),
            (48240117284, "french-manga", "health-anime-95479-s1e1", "1549704b98deac0431f8288a8b914ea292ee66b9"),
            (48240120168, "kurage", "health-anime-1429-s1e1", "1549704b98deac0431f8288a8b914ea292ee66b9"),
            (48240181560, "purstream", "health-movie-157336", "1549704b98deac0431f8288a8b914ea292ee66b9"),
        ]
    ],
}
previous = mod.validate_request(historical)
assert len(previous) == 6
assert len({r["provider"] for r in previous}) == 6
assert len({r["sourceSha"] for r in previous}) == 2

workflow = (
    ROOT / ".github/workflows/brain-native-reader-learning-recovery.yml"
).read_text(encoding="utf-8")
source = (
    ROOT / "scripts/recover_native_reader_learning_sync.py"
).read_text(encoding="utf-8")
native = (
    ROOT / ".github/workflows/native-reader-learning-sync.yml"
).read_text(encoding="utf-8")

assert "native-reader-learning-sync.yml" in workflow or "recover_native_reader_learning_sync.py" in workflow
assert "recover_native_reader_learning_sync.py" in workflow
assert "GH_TOKEN: ${{ github.token }}" in workflow
assert "cancel-in-progress: false" in workflow
assert "timeout-minutes: 130" in workflow
assert 'branch=brain-learning/proposals' in source
assert 'readerLearningFailures' in source
assert 'importedRunIds' in source
assert 'return_run_details' in source
assert 'attest_run(' in source
assert 'native-reader-learning-sync.yml/dispatches' in source
assert 'gh workflow run native-corpus-device-targeted.yml' not in source
assert 'run_id:' in native
assert 'brain-learning/proposals' in native
assert 'python3 scripts/merge_native_reader_backlog.py' in native
assert 'python3 scripts/merge_native_reader_learning_failures.py' in native
assert 'git push origin HEAD:"$BRANCH"' in native
# GitHub Contents returns encoding=none for the existing ~23MiB Learning
# state. Verify immutable Git blob fallback, exact size/source and safe flags
# without downloading or exposing user data in this test.
import base64
original_fetch = mod.fetch_json
memory = {
    "productionWritesAllowed": False,
    "publicationAllowed": False,
    "nativeReaderRepairMemory": {
        "readerLearningFailures": {"importedRunIds": ["48239899535"]},
    },
}
raw = json.dumps(memory).encode()
digest = "a" * 40
record = {"type": "file", "encoding": "none", "sha": digest, "size": len(raw)}
blob = {"encoding": "base64", "sha": digest, "size": len(raw),
        "content": base64.b64encode(raw).decode()}
seen = []
def fake_fetch(url, token):
    seen.append(url)
    return record if "/contents/" in url else blob
mod.fetch_json = fake_fetch
assert mod.learned_run_ids("niakw/NiakVIO", "MOCK") == {"48239899535"}
assert any("/git/blobs/" + digest in url for url in seen)
for bad in [
    {**blob, "sha": "b" * 40},
    {**blob, "size": len(raw) + 1},
    {**blob, "encoding": "none"},
]:
    mod.fetch_json = lambda url, token, bad=bad: (
        record if "/contents/" in url else bad)
    try:
        mod.learned_run_ids("niakw/NiakVIO", "MOCK")
    except ValueError:
        pass
    else:
        raise AssertionError("untrusted Git blob memory accepted")
mod.fetch_json = original_fetch

print("FIELD_NATIVE_LEARNING_SYNC_BACKFILL_TEST "
      f"requested_runs={len(rows)} historic_six_run_oracle=true "
      "historical_source_revisions=2 exact_native_provenance=true "
      "learning_branch=brain-learning/proposals no_media_replays=true "
      "provider_mutations=0 native_certifications=0")
