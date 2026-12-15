#!/usr/bin/env python3
"""Read-only Media3 track facts survive Brain Learning without adding authority."""
from __future__ import annotations

import copy
import importlib.util
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "native_tv_track_history", ROOT / "scripts/ingest_brain_android_tv_emulator.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

scope = {
    "client": "tv", "provider": "purstream", "fixture": "health-tv-1396-s1e1",
    "requestType": "tv",
}
authority = {
    "proofAuthority": False, "publicationAuthority": False,
    "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
    "contentIdentityAuthority": False, "rawAddressRetained": False,
}
good = {
    **scope, **authority, "sourceLogIndex": 2, "index": 0,
    "media3TrackState": "observed",
    "media3AudioFormats": 2, "media3AudioSupported": 2,
    "media3AudioSelected": 1, "media3AudioLanguages": "fr,en",
    "media3TextFormats": 2, "media3TextSupported": 2,
    "media3TextSelected": 0, "media3TextLanguages": "fr,en",
    "uiAudioTrackCount": 0, "uiSubtitleTrackCount": 0,
    "audioUiObserverGap": True, "subtitleUiObserverGap": True,
    "diagnosis": "native_tracks_present_but_tv_ui_unverified",
    "nextEvidenceTool": "official_player_track_menu_vs_media3",
    "url": "https://private.example/master.m3u8?token=SECRET",
}
no_gap = {
    **good, "index": 1,
    "media3AudioFormats": 1, "media3AudioSupported": 1,
    "media3AudioLanguages": "fr",
    "audioUiObserverGap": False, "subtitleUiObserverGap": False,
    "media3TextFormats": 0, "media3TextSupported": 0,
    "media3TextLanguages": "",
    "diagnosis": "native_tracks_observation_inconclusive",
    "nextEvidenceTool": "official_player_track_snapshot",
}
unavailable = {
    **good, "index": 2, "media3TrackState": "tracks_pending",
    **{k: -1 for k in (
        "media3AudioFormats", "media3AudioSupported", "media3AudioSelected",
        "media3TextFormats", "media3TextSupported", "media3TextSelected")},
    "media3AudioLanguages": "", "media3TextLanguages": "",
    "audioUiObserverGap": False, "subtitleUiObserverGap": False,
    "diagnosis": "native_tracks_observation_inconclusive",
    "nextEvidenceTool": "official_player_track_snapshot",
}


def report(*, selected=True, positive=True):
    return {
        "schemaVersion": 5, "evidenceComplete": False,  # UI proof is still missing.
        "officialClientSha": "c" * 40,
        "appSelectionObservations": [{**scope, "eligible": selected}],
        "extractionHealthyObservations": ([{
            **scope, "routeMode": "declared", "state": "non_empty",
            "observationLayer": "extraction", "failureClass": "healthy",
            "returnedCount": 3,
        }] if positive else []),
        "observations": [{
            **scope, "routeMode": "declared", "observationLayer": "player",
            "state": "ready", "failureClass": "healthy",
            "sourceLogIndex": 2, "index": index,
            "playerVideoFormatObserved": True,
        } for index in range(3)],
        "nativeTvMedia3TrackDiagnostics": [good, no_gap, unavailable],
    }


sanitized = mod.sanitized_rows(report())
assert len(sanitized) == 1, sanitized
evidence = sanitized[0]["nativeTvMedia3TrackEvidence"]
assert len(evidence) == 3, evidence
assert evidence[0]["media3AudioLanguages"] == "en,fr"
assert evidence[0]["audioUiObserverGap"] is True
assert evidence[0]["subtitleUiObserverGap"] is True
assert evidence[0]["nextEvidenceTool"] == "official_player_track_menu_vs_media3"
assert evidence[1]["audioUiObserverGap"] is False
assert evidence[2]["media3TrackState"] == "tracks_pending"
assert "SECRET" not in json.dumps(sanitized) and "private.example" not in json.dumps(sanitized)
for entry in evidence:
    assert all(entry[field] is False for field in authority)
assert sanitized[0]["readerEvidenceComplete"] is False
assert sanitized[0]["nativePlaybackAuthority"] is False

# Wrong client/source-log/provider/route/row cannot supply a track witness.
for changed in [
    {**good, "sourceLogIndex": 3},
    {**good, "index": 3},
    {**good, "provider": "webflix"},
    {**good, "requestType": "anime"},
    {**good, "client": "desktop"},
    {**good, "proofAuthority": True},
    {**good, "providerJsMutationAllowed": True},
    {**good, "media3AudioSelected": 3},
    {**good, "media3AudioLanguages": "https://private.example?token=SECRET"},
    {**good, "diagnosis": "native_tracks_observation_inconclusive"},
    {**good, "nextEvidenceTool": "manual_provider_patch"},
    {**good, "audioUiObserverGap": False},
    {**good, "uiAudioTrackCount": 3},
    {**good, "uiSubtitleTrackCount": -1},
    {**good, "media3AudioSupported": 1},
]:
    bad = report()
    bad["nativeTvMedia3TrackDiagnostics"] = [changed]
    assert mod.sanitized_rows(bad)[0]["nativeTvMedia3TrackEvidence"] == [], changed

# A conflicting duplicate (same exact reader index, different counts) must
# NEVER be silently resolved by log order.
bad = report()
bad["nativeTvMedia3TrackDiagnostics"] = [good, {**good, "media3AudioSelected": 2}]
assert mod.sanitized_rows(bad)[0]["nativeTvMedia3TrackEvidence"] == []
assert mod.sanitized_rows(report(selected=False))[0]["nativeTvMedia3TrackEvidence"] == []
assert mod.sanitized_rows(report(positive=False))[0]["nativeTvMedia3TrackEvidence"] == []

with tempfile.TemporaryDirectory() as temp:
    root = Path(temp)
    (root / "providers").mkdir()
    (root / "vf").mkdir()
    (root / "providers/purstream.js").write_bytes(b"purstream-current-byte-source")
    (root / "manifest.json").write_text(json.dumps({"scrapers": [{
        "id": "purstream", "enabled": True,
        "filename": "providers/purstream.js",
    }]}))
    (root / "vf/manifest.json").write_text('{"scrapers":[]}')
    result = mod.merge({}, [report()], source_root=root, source_sha="a" * 40,
                       run_id="49426679600")
    row = result["rows"][0]
    assert len(row["nativeTvMedia3TrackEvidence"]) == 3
    assert row["provider"] == "purstream"
    assert row["proofAuthority"] is False
    assert row["nativePlaybackAuthority"] is False
    assert "private.example" not in json.dumps(result)
    assert "SECRET" not in json.dumps(result)
    retained = mod.merge(result, [], source_root=root, source_sha="a" * 40,
                         run_id="49426679601")
    assert retained["rows"][0]["nativeTvMedia3TrackEvidence"] == row["nativeTvMedia3TrackEvidence"]
    assert mod.causal_reader_history_family(row) != mod.causal_reader_history_family({
        **row, "nativeTvMedia3TrackEvidence": []})
print("NATIVE_MEDIA3_TRACK_LEARNING_OK scoped=true false_authority=true conflicts_rejected=true")
