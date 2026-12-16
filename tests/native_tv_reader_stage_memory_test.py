#!/usr/bin/env python3
"""Real-family replay: native media readiness survives independent proof debt.

Purstream's real Android TV diagnosis observed ready video + HLS child + source
hash correlation, but lacked provider-owned movie title and player audio UI
observer. Kurage's real diagnosis observed extracted rows but reader timeout.
Neither observation may grant identity, decode certification, mutation or FULL.
"""
from __future__ import annotations
import copy
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "native_tv_evidence_ingest", ROOT / "scripts/ingest_brain_android_tv_emulator.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = mod
spec.loader.exec_module(mod)

PROVIDER = "purstream"
FIXTURE = "health-movie-157336"
SCOPE = dict(client="tv", provider=PROVIDER, fixture=FIXTURE, requestType="movie")
report = {
    "schemaVersion": 5, "evidenceComplete": False, "officialClientSha": "a" * 40,
    "appSelectionObservations": [{**SCOPE, "eligible": True}],
    "extractionHealthyObservations": [{
        **SCOPE, "routeMode": "declared", "observationLayer": "extraction",
        "state": "non_empty", "failureClass": "healthy", "returnedCount": 1,
    }],
    "observations": [{
        **SCOPE, "routeMode": "declared", "observationLayer": "player",
        "state": "ready", "failureStage": "none", "failureClass": "playback_audio_ui_observer_empty",
        "playerVideoFormatObserved": True, "independentTransportConflict": False,
    }],
    "nativeIdentityJoinDiagnostics": [{
        **SCOPE, "complete": False, "blockingStage": "stream_identity_unverified",
        "hashCorrelations": 1, "healthyPlayerHashCorrelations": 1,
        "hlsChainHashCorrelations": 1, "nodeSourceIdentityConflicts": 0,
        "diagnosticOnly": True, "publicationAuthority": False,
        "providerJsMutationAllowed": False, "rawAddressRetained": False,
    }],
}
def first(payload):
    rows = mod.sanitized_rows(payload)
    assert len(rows) == 1, rows
    return rows[0]

row = first(report)
assert row["nativeReaderStage"] == "hls_ready_identity_unverified", row
assert row["readerEvidenceComplete"] is False
assert row["nativeExtractionPositiveObserved"] is True
assert row["nativeExtractionReturnedCount"] == 1
assert row["playerStates"] == ["ready"]
assert all(row[k] is False for k in (
    "nativePlaybackAuthority","proofAuthority","publicationAuthority",
    "providerMutationAuthority",
))

# Current Purstream/Oppenheimer run #49855672367 now has the exact Node/native
# stream joined to MATCH source-owned movie metadata and the real HLS child.
# That transition must NOT erase the observed READY reader in Brain memory.
# It still does not prove terminal decode, subtitle UI, or correct content.
matched = copy.deepcopy(report)
matched["observations"][0]["failureClass"] = "playback_subtitle_tracks_unverified"
matched["nativeIdentityJoinDiagnostics"][0].update(
    complete=True, blockingStage="none", nodeSourceIdentityMatches=1,
    nodeSourceIdentityUnknown=0, nodeSourceIdentityConflicts=0)
matched_row = first(matched)
assert matched_row["nativeReaderStage"] == "hls_ready_identity_unverified"
assert matched_row["playerFailureClasses"] == ["playback_subtitle_tracks_unverified"]
assert matched_row["readerEvidenceComplete"] is False
assert all(matched_row[k] is False for k in (
    "nativePlaybackAuthority","proofAuthority","publicationAuthority",
    "providerMutationAuthority",
))
for defect in ("complete", "blockingStage", "nodeSourceIdentityMatches",
               "nodeSourceIdentityConflicts", "hlsChainHashCorrelations"):
    tampered = copy.deepcopy(matched)
    if defect == "complete":
        tampered["nativeIdentityJoinDiagnostics"][0][defect] = False
    elif defect == "blockingStage":
        tampered["nativeIdentityJoinDiagnostics"][0][defect] = "conflicting_evidence"
    elif defect == "nodeSourceIdentityMatches":
        tampered["nativeIdentityJoinDiagnostics"][0][defect] = 0
    elif defect == "nodeSourceIdentityConflicts":
        tampered["nativeIdentityJoinDiagnostics"][0][defect] = 1
    else:
        tampered["nativeIdentityJoinDiagnostics"][0][defect] = 0
    assert first(tampered)["nativeReaderStage"] == "not_observed", defect
duplicated_matched = copy.deepcopy(matched)
duplicated_matched["nativeIdentityJoinDiagnostics"].append(
    copy.deepcopy(duplicated_matched["nativeIdentityJoinDiagnostics"][0]))
assert first(duplicated_matched)["nativeReaderStage"] == "not_observed"

# The real Neko-Sama family has a successfully played HLS child but signed
# Node vs official TV media URLs differ. The exact native route still advances
# to reader-ready; never claim that the anime episode identity is verified.
neko = copy.deepcopy(report)
for group in ("appSelectionObservations", "extractionHealthyObservations",
              "observations", "nativeIdentityJoinDiagnostics"):
    for observation in neko[group]:
        observation.update(provider="neko-sama",
                           fixture="high-school-of-the-dead-2010-s01e01",
                           requestType="anime")
neko["observations"][0]["nativeMediaTransportKind"] = "hls_media_child"
neko["observations"][0]["failureClass"] = "healthy"
neko["nativeIdentityJoinDiagnostics"][0].update(
    hashCorrelations=0, healthyPlayerHashCorrelations=0,
    hlsChainHashCorrelations=0)
neko_row = first(neko)
assert neko_row["nativeReaderStage"] == "hls_ready_identity_unverified"
assert neko_row["readerEvidenceComplete"] is False
assert all(neko_row[k] is False for k in (
    "nativePlaybackAuthority","proofAuthority","publicationAuthority",
    "providerMutationAuthority",
))
no_hls = copy.deepcopy(neko)
no_hls["observations"][0]["nativeMediaTransportKind"] = "not_observed"
assert first(no_hls)["nativeReaderStage"] == "not_observed"

# The real Kurage case: two native results and a timeout cannot inherit READY.
kurage = copy.deepcopy(report)
for group in ("appSelectionObservations", "extractionHealthyObservations",
              "observations", "nativeIdentityJoinDiagnostics"):
    for observation in kurage[group]:
        observation.update(provider="kurage",fixture="health-anime-1429-s1e1",requestType="anime")
kurage["extractionHealthyObservations"][0]["returnedCount"] = 2
kurage["observations"][0].update(state="timeout",failureStage="timeout",
    failureClass="playback_telemetry_unresolved",playerVideoFormatObserved=False)
kurage["nativeIdentityJoinDiagnostics"][0].update(
    blockingStage="official_player_timeout",hashCorrelations=0,
    healthyPlayerHashCorrelations=0,hlsChainHashCorrelations=0)
assert first(kurage)["nativeReaderStage"] == "not_observed"

# Current real Kurage #49904898416 / Black Clover S01E01, not the old
# timeout family: one official reader READY, observed video format, one
# selected supported Media3 audio format, source stream positive, and an exact
# source-owned identity-debt witness. The underlying player transport kind was
# "not_observed" (HLS receipt unavailable) and Node/TV URLs diverged. Preserve
# that REAL progress as a lower diagnostic stage, never HLS/media identity.
current_kurage = copy.deepcopy(report)
current_kurage["evidenceComplete"] = True
for group in ("appSelectionObservations", "extractionHealthyObservations",
              "observations", "nativeIdentityJoinDiagnostics"):
    for observation in current_kurage[group]:
        observation.update(provider="kurage",
                           fixture="black-clover-2017-s01e01",
                           requestType="anime")
current_kurage["observations"][0].update(
    state="ready", failureStage="none", failureClass="healthy",
    index=0, sourceLogIndex=0, playerVideoFormatObserved=True,
    nativeMediaTransportKind="not_observed",
    independentTransportConflict=False,
)
current_kurage["nativeIdentityJoinDiagnostics"][0].update(
    complete=False, blockingStage="stream_identity_unverified",
    hashCorrelations=0, healthyPlayerHashCorrelations=0,
    hlsChainHashCorrelations=0, nodeSourceIdentityMatches=0,
    nodeSourceIdentityUnknown=1, nodeSourceIdentityConflicts=0,
)
current_kurage["nativeTvMedia3TrackDiagnostics"] = [{
    **{k: current_kurage["observations"][0][k]
       for k in ("provider", "fixture", "requestType")},
    "client": "tv", "index": 0, "sourceLogIndex": 0,
    "media3TrackState": "observed",
    "media3AudioFormats": 1, "media3AudioSupported": 1,
    "media3AudioSelected": 1, "media3AudioLanguages": "",
    "media3TextFormats": 0, "media3TextSupported": 0,
    "media3TextSelected": 0, "media3TextLanguages": "",
    "uiAudioTrackCount": 1, "uiSubtitleTrackCount": 0,
    "audioUiObserverGap": False, "subtitleUiObserverGap": False,
    "diagnosis": "native_tracks_observation_inconclusive",
    "nextEvidenceTool": "official_player_track_snapshot",
    "proofAuthority": False, "publicationAuthority": False,
    "nativePlaybackAuthority": False, "providerJsMutationAllowed": False,
    "contentIdentityAuthority": False, "rawAddressRetained": False,
}]
current_kurage_row = first(current_kurage)
assert current_kurage_row["nativeReaderStage"] == "player_ready_transport_unverified", current_kurage_row
assert current_kurage_row["nativeExtractionPositiveObserved"] is True
assert current_kurage_row["nativeExtractionReturnedCount"] == 1
assert current_kurage_row["nativeTvMedia3TrackEvidence"][0]["media3AudioSelected"] == 1
assert mod.causal_reader_history_family(current_kurage_row) != mod.causal_reader_history_family(first(kurage))
assert all(current_kurage_row[k] is False for k in (
    "nativePlaybackAuthority", "proofAuthority", "publicationAuthority",
    "providerMutationAuthority",
))
for group, key, invalid in (
    ("appSelectionObservations", "eligible", False),
    ("extractionHealthyObservations", "returnedCount", 0),
    ("observations", "state", "timeout"),
    ("observations", "playerVideoFormatObserved", False),
    ("observations", "independentTransportConflict", True),
    ("observations", "sourceLogIndex", 1),
    ("nativeIdentityJoinDiagnostics", "nodeSourceIdentityConflicts", 1),
    ("nativeIdentityJoinDiagnostics", "blockingStage", "conflicting_evidence"),
    ("nativeIdentityJoinDiagnostics", "diagnosticOnly", False),
    ("nativeTvMedia3TrackDiagnostics", "media3AudioSelected", 0),
    ("nativeTvMedia3TrackDiagnostics", "media3TrackState", "unknown"),
    ("nativeTvMedia3TrackDiagnostics", "sourceLogIndex", 2),
    ("nativeTvMedia3TrackDiagnostics", "contentIdentityAuthority", True),
):
    negative = copy.deepcopy(current_kurage)
    negative[group][0][key] = invalid
    assert first(negative)["nativeReaderStage"] == "not_observed", (group, key)
negative = copy.deepcopy(current_kurage)
negative["nativeTvMedia3TrackDiagnostics"] = []
assert first(negative)["nativeReaderStage"] == "not_observed"
negative = copy.deepcopy(current_kurage)
negative["nativeIdentityJoinDiagnostics"].append(
    copy.deepcopy(negative["nativeIdentityJoinDiagnostics"][0]))
assert first(negative)["nativeReaderStage"] == "not_observed"
print("FIELD_NATIVE_TV_KURAGE_SOURCE_READY_V1 "
      "official_ready_video_audio_source_owned=true "
      "independent_hls_receipt_absent=true source_episode_identity_unproven=true "
      "adversarial_scope_and_audio_proofs_rejected=true "
      "publication=false native_playback_authority=false new_full_ok=0")

mutations = [
    ("appSelectionObservations", "eligible", False),
    ("extractionHealthyObservations", "returnedCount", 0),
    ("extractionHealthyObservations", "state", "empty"),
    ("observations", "state", "timeout"),
    ("observations", "failureStage", "player"),
    ("observations", "playerVideoFormatObserved", False),
    ("observations", "independentTransportConflict", True),
    ("nativeIdentityJoinDiagnostics", "hashCorrelations", 0),
    ("nativeIdentityJoinDiagnostics", "healthyPlayerHashCorrelations", 0),
    ("nativeIdentityJoinDiagnostics", "hlsChainHashCorrelations", 0),
    ("nativeIdentityJoinDiagnostics", "nodeSourceIdentityConflicts", 1),
    ("nativeIdentityJoinDiagnostics", "blockingStage", "conflicting_evidence"),
    ("nativeIdentityJoinDiagnostics", "diagnosticOnly", False),
    ("nativeIdentityJoinDiagnostics", "publicationAuthority", True),
    ("nativeIdentityJoinDiagnostics", "provider", "kurage"),
    ("nativeIdentityJoinDiagnostics", "fixture", "wrong-movie"),
]
for group,field,value in mutations:
    changed = copy.deepcopy(report)
    changed[group][0][field] = value
    row = first(changed)
    assert row["nativeReaderStage"] == "not_observed", (group,field,row)
    assert row["nativePlaybackAuthority"] is False

duplicate = copy.deepcopy(report)
duplicate["nativeIdentityJoinDiagnostics"].append(copy.deepcopy(duplicate["nativeIdentityJoinDiagnostics"][0]))
assert first(duplicate)["nativeReaderStage"] == "not_observed"

# No native media stage is admissible from an unselected provider, regardless
# of forged counters, and the same sanitized memory cannot carry raw URLs.
invalid = copy.deepcopy(report)
invalid["appSelectionObservations"][0]["eligible"] = False
assert first(invalid)["nativeReaderStage"] == "not_observed"
assert "https://" not in str(row)
print("FIELD_NATIVE_TV_READER_STAGE_MEMORY "
      "purstream_hls_ready_preserved=true neko_signed_url_rotation_preserved=true kurage_timeout_not_promoted=true "
      "negative_provenance=18 proof_authority=false "
      "provider_mutations=0 native_certifications=0")
