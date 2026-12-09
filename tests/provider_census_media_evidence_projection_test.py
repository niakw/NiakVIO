#!/usr/bin/env python3
"""A media-positive lane must survive global mixed-status consolidation.

Transport-positive != source identity verified != decoded native playback.
The actual Repair queue must remain separate from the identity-proof queue.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from render_provider_census_status import (
    build_status_rows, media_evidence_summary, observed_media_lanes, render,
)

report = {
    "provider_count": 5,
    "rows": [
        {"provider_id": "healthy", "semantic_type": "movie",
         "status": "playable_verified", "verified": 1, "contradictions": 0,
         "debug_stage": "provider_returned_streams"},
        {"provider_id": "identity-pending", "semantic_type": "anime",
         "status": "playable_unverified", "verified": 0, "playable": 2,
         "contradictions": 0, "debug_stage": "provider_returned_streams"},
        {"provider_id": "mixed", "semantic_type": "movie",
         "status": "playable_unverified", "verified": 0, "playable": 1,
         "contradictions": 0, "debug_stage": "provider_returned_streams"},
        {"provider_id": "mixed", "semantic_type": "tv",
         "status": "no_streams", "verified": 0, "contradictions": 0,
         "debug_stage": "gate_runtime_plan_missing"},
        {"provider_id": "disabled", "semantic_type": "anime",
         "status": "playable_unverified", "verified": 0, "playable": 1,
         "contradictions": 0, "debug_stage": "provider_returned_streams"},
        {"provider_id": "not-media", "semantic_type": "movie",
         "status": "returned_unplayable", "verified": 0, "contradictions": 0,
         "debug_stage": "provider_returned_streams"},
    ],
}
baseline = {
    "providers": [
        {"provider": "carried-positive", "status": "PROOF REFRESH REQUIRED",
         "declaredLanes": ["tv"], "currentVerifiedLanes": [],
         "latestLaneVerdicts": ["tv=playable_unverified/provider_returned_streams"],
         "brainCheckRequired": False, "repairEligible": False},
    ],
}
authority = {
    "providers": [
        {"provider": "disabled", "action": "KEEP_DISABLED",
         "authorityClass": "disabled", "repairEligible": False},
    ],
}
rows = build_status_rows(report, {}, baseline, authority_status=authority)
by = {x["provider"]: x for x in rows}
assert len(by) == 6, by
assert by["healthy"]["status"] == "FULL OK"
assert by["healthy"]["currentVerifiedLanes"] == ["movie"]
assert by["healthy"]["mediaPositiveLanes"] == ["movie"]
assert by["healthy"]["identityPendingLanes"] == []
assert by["identity-pending"]["status"] == "PROOF REFRESH REQUIRED"
assert by["identity-pending"]["mediaPositiveLanes"] == ["anime"]
assert by["identity-pending"]["identityPendingLanes"] == ["anime"]
assert by["identity-pending"]["repairEligible"] is False
assert by["mixed"]["status"] == "PROVIDER JS BROKEN"
assert by["mixed"]["mediaPositiveLanes"] == ["movie"]
assert by["mixed"]["identityPendingLanes"] == ["movie"]
assert by["mixed"]["repairEligible"] is True
assert by["not-media"]["mediaPositiveLanes"] == []
assert by["not-media"]["identityPendingLanes"] == []
assert by["disabled"]["status"] == "DISABLED"
assert by["disabled"]["mediaPositiveLanes"] == ["anime"]
assert by["carried-positive"]["testedThisRun"] is False
assert by["carried-positive"]["mediaEvidenceFresh"] is False
assert by["carried-positive"]["identityPendingLanes"] == ["tv"]
assert by["carried-positive"]["brainCheckRequired"] is False

summary = media_evidence_summary(rows)
assert summary["mediaPositiveProviders"] == [
    "carried-positive", "healthy", "identity-pending", "mixed"
], summary
assert summary["mediaPositiveFreshProviders"] == ["healthy", "identity-pending", "mixed"]
assert summary["mediaIdentityPendingQueue"] == [
    "carried-positive", "identity-pending", "mixed"
], summary
assert summary["mediaPositiveCount"] == 4, summary
assert summary["mediaIdentityPendingCount"] == 3, summary
assert summary["nativeDecodedCount"] is None
assert summary["nativeDecodedAuthority"] is False
assert summary["repairAuthority"] is False
assert observed_media_lanes(
    ["movie=playable_unverified/not-verified", "tv=OK", "movie=no_streams"],
    ["movie"], []
) == (["movie"], ["movie"])
assert observed_media_lanes(
    ["movie=playable", "movie=returned_unplayable", "hacked=OK", "movie=wrong_content"],
    ["movie"], []
) == ([], [])
md = render(report, run_id="controlled", sha="a"*40, baseline=baseline, authority_status=authority)
assert "Last-observed transport-positive media: **4 active providers**" in md
assert "identity/native proof pending: **3 providers**" in md
assert "These counts are NOT new repairs or native decoded playback" in md
print("FIELD_CENSUS_MEDIA_EVIDENCE_LEDGER "
      "transport_positive=4 fresh=3 identity_pending=3 "
      "mixed_lane_preserved=true disabled_excluded=true "
      "native_decoded_authority=false repair_authority=false")
