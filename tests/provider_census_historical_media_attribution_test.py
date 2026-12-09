#!/usr/bin/env python3
"""A new timeout must not erase source-pinned historical media-response evidence.

Separates source-level positive responses, current probe result, strict Repair,
manifest membership, and native playback. No provider-specific classifier rules.
"""
from __future__ import annotations

import copy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from render_provider_census_status import (
    build_status_rows, media_evidence_summary,
)
import project_provider_census_media_status as projector

OLD_RUN = "48000001234"
OLD_SHA = "1" * 40
NEW_RUN = "48000005678"
NEW_SHA = "2" * 40

def lane(provider, kind, status, stage=""):
    return {
        "provider_id": provider, "semantic_type": kind,
        "status": status, "verified": 1 if status == "playable_verified" else 0,
        "playable": 1 if status == "playable_unverified" else 0,
        "contradictions": 0, "debug_stage": stage or status,
    }

report = {
    "provider_count": 5,
    "rows": [
        lane("film-a", "movie", "timeout"),
        lane("film-a", "tv", "no_streams", "provider_network_zero_result"),
        lane("anime-b", "anime", "timeout"),
        lane("new-c", "movie", "playable_unverified", "provider_returned_streams"),
        lane("disabled-d", "movie", "timeout"),
        lane("nonmedia-e", "movie", "returned_unplayable"),
    ],
}
baseline = {
    "runId": OLD_RUN,
    "triggerSha": OLD_SHA,
    "providers": [
        {"provider": "film-a", "status": "PROOF REFRESH REQUIRED",
         "declaredLanes": ["movie", "tv"], "currentVerifiedLanes": [],
         "latestLaneVerdicts": [
             "movie=playable_unverified/provider_returned_streams",
             "tv=no_streams/provider_network_zero_result",
         ], "mediaEvidenceFresh": True},
        {"provider": "anime-b", "status": "PROOF REFRESH REQUIRED",
         "declaredLanes": ["anime"], "currentVerifiedLanes": [],
         "latestLaneVerdicts": ["anime=playable_unverified/provider_returned_streams"],
         "mediaEvidenceFresh": True},
        {"provider": "disabled-d", "status": "PROOF REFRESH REQUIRED",
         "declaredLanes": ["movie"], "currentVerifiedLanes": [],
         "latestLaneVerdicts": ["movie=playable_unverified/provider_returned_streams"],
         "mediaEvidenceFresh": True},
        {"provider": "retired-old", "status": "FULL OK",
         "declaredLanes": ["movie"], "currentVerifiedLanes": ["movie"],
         "latestLaneVerdicts": ["movie=OK"]},
    ],
}
authority = {"providers": [
    {"provider": "disabled-d", "action": "KEEP_DISABLED",
     "authorityClass": "disabled", "repairEligible": False},
]}
current = {"film-a", "anime-b", "new-c", "disabled-d", "nonmedia-e"}
rows = build_status_rows(
    report, {}, baseline, authority_status=authority,
    current_catalogue_ids=current,
    observation_run_id=NEW_RUN, observation_sha=NEW_SHA,
)
by = {x["provider"]: x for x in rows}
assert set(by) == current, set(by)
assert by["film-a"]["latestLaneVerdicts"][0] == "movie=timeout"
assert by["film-a"]["mediaLatestPositiveLanes"] == []
assert by["film-a"]["mediaPositiveLanes"] == ["movie"]
assert by["film-a"]["identityPendingLanes"] == ["movie"]
assert by["film-a"]["mediaResponseTier"] == "PARTIAL OK"
assert by["film-a"]["mediaEvidenceFresh"] is False
assert by["film-a"]["currentVerifiedLanes"] == []
assert by["film-a"]["mediaLastObservedWitnesses"][0]["snapshotRunId"] == OLD_RUN
assert by["film-a"]["mediaLastObservedWitnesses"][0]["snapshotTriggerSha"] == OLD_SHA
assert by["anime-b"]["mediaPositiveLanes"] == ["anime"]
assert by["anime-b"]["mediaLatestPositiveLanes"] == []
assert by["anime-b"]["mediaResponseTier"] == "PARTIAL OK"
assert by["new-c"]["mediaPositiveLanes"] == ["movie"]
assert by["new-c"]["mediaLatestPositiveLanes"] == ["movie"]
assert by["new-c"]["mediaLastObservedWitnesses"][0]["snapshotRunId"] == NEW_RUN
assert by["new-c"]["mediaEvidenceFresh"] is True
assert by["nonmedia-e"]["mediaPositiveLanes"] == []
assert by["disabled-d"]["status"] == "DISABLED"
assert by["disabled-d"]["mediaPositiveLanes"] == ["movie"]
assert by["disabled-d"]["mediaResponseTier"] == "DISABLED"
assert by["disabled-d"]["repairEligible"] is False

summary = media_evidence_summary(rows, {"film-a", "anime-b", "new-c", "disabled-d"})
assert summary["mediaPositiveProviders"] == ["anime-b", "film-a", "new-c"], summary
assert summary["mediaLatestSourcePositiveProviders"] == ["new-c"], summary
assert summary["mediaHistoricalOnlyPositiveProviders"] == ["anime-b", "film-a"], summary
assert summary["mediaPositiveCount"] == 3, summary
assert summary["mediaLatestSourcePositiveCount"] == 1, summary
assert summary["mediaHistoricalOnlyPositiveCount"] == 2, summary
assert summary["mediaResponseFullOkCount"] == 0, summary
assert summary["mediaResponsePartialOkCount"] == 3, summary
assert summary["mediaIdentityPendingCount"] == 3, summary
assert summary["nativeDecodedAuthority"] is False
assert summary["repairAuthority"] is False

# Lost-before-fix case: even baseline no longer contains media-positive values.
lost = copy.deepcopy(baseline)
for old in lost["providers"]:
    if old["provider"] in {"film-a", "anime-b"}:
        old["latestLaneVerdicts"] = [old["declaredLanes"][0] + "=timeout"]
        old["mediaPositiveLanes"] = []
        old["identityPendingLanes"] = []
        old["mediaResponseTier"] = "NO MEDIA OBSERVED"
seed = {"schemaVersion": 1, "providers": {
    "film-a": [{"lane": "movie", "response": "playable_unverified",
                "snapshotRunId": OLD_RUN, "snapshotTriggerSha": OLD_SHA,
                "snapshotCommit": "3" * 40, "sourceTestedInSnapshot": True},
               {"lane": "alien", "response": "OK", "snapshotRunId": OLD_RUN}],
    "anime-b": [{"lane": "anime", "response": "playable_unverified",
                 "snapshotRunId": OLD_RUN, "snapshotTriggerSha": OLD_SHA,
                 "snapshotCommit": "3" * 40, "sourceTestedInSnapshot": True}],
    "nonmedia-e": [{"lane": "movie", "response": "returned_unplayable"}],
    "retired-old": [{"lane": "movie", "response": "OK"}],
}}
restored = build_status_rows(
    report, {}, lost, authority_status=authority,
    current_catalogue_ids=current, media_history=seed,
    observation_run_id=NEW_RUN, observation_sha=NEW_SHA,
)
restored_by = {x["provider"]: x for x in restored}
assert restored_by["film-a"]["mediaPositiveLanes"] == ["movie"]
assert restored_by["anime-b"]["mediaPositiveLanes"] == ["anime"]
assert restored_by["nonmedia-e"]["mediaPositiveLanes"] == []
assert "retired-old" not in restored_by
assert restored_by["film-a"]["mediaLastObservedWitnesses"][0]["snapshotCommit"] == "3"*40

# The existing persisted JSON projector must preserve and rehydrate the same
# history without modifying runId, source verdict, status, verified or queues.
projector.enabled_manifest_provider_ids = lambda: {"film-a", "anime-b", "new-c"}
state = {
    "schemaVersion": 3, "runId": NEW_RUN, "triggerSha": NEW_SHA,
    "providers": copy.deepcopy(restored),
    "counts": {"CHAIN REACHED": 2}, "repairQueue": ["film-a"],
    "brainQueue": ["film-a"], "symptomaticProviders": ["film-a"],
}
before = copy.deepcopy(state)
projected = projector.project(state, seed)
assert projected["runId"] == before["runId"]
assert projected["counts"] == before["counts"]
assert projected["repairQueue"] == before["repairQueue"]
assert projected["providers"][0]["latestLaneVerdicts"] == before["providers"][0]["latestLaneVerdicts"]
assert projected["mediaEvidence"]["mediaPositiveCount"] == 3
assert projected["mediaEvidence"]["mediaLatestSourcePositiveCount"] == 1
assert projected["mediaEvidence"]["mediaHistoricalOnlyPositiveCount"] == 2
assert projector.project(copy.deepcopy(projected), seed) == projected
print("FIELD_CENSUS_HISTORY_SOURCE_REPLAY "
      "historical_timeout_preserved=2 latest_media_positive=1 "
      "retired_excluded=true disabled_excluded=true "
      "source_provenance_kept=true source_verdicts_immutable=true "
      "projection_idempotent=true native_decode=false repairs=0")
