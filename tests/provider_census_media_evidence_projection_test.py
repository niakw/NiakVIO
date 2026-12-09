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
    build_status_rows, enabled_manifest_provider_ids, media_evidence_summary,
    observed_media_lanes, media_response_tier, render,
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
assert by["mixed"]["mediaResponseTier"] == "PARTIAL OK"
assert by["mixed"]["status"] == "PROVIDER JS BROKEN"  # retain causal diagnosis
assert by["mixed"]["currentVerifiedLanes"] == []  # never promote proof
assert by["identity-pending"]["mediaResponseTier"] == "PARTIAL OK"
assert by["healthy"]["mediaResponseTier"] == "FULL OK"
assert by["not-media"]["mediaResponseTier"] == "NO MEDIA OBSERVED"
assert by["disabled"]["mediaResponseTier"] == "DISABLED"
assert by["carried-positive"]["mediaResponseTier"] == "PARTIAL OK"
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
assert summary["mediaResponseFullOkProviders"] == ["healthy"], summary
assert summary["mediaResponsePartialOkProviders"] == ["carried-positive", "identity-pending", "mixed"], summary
assert summary["mediaResponseFullOkCount"] == 1, summary
assert summary["mediaResponsePartialOkCount"] == 3, summary
assert summary["mediaResponseFreshCount"] == 3, summary
assert summary["mediaResponseCarriedCount"] == 1, summary
assert summary["nativeDecodedCount"] is None
assert summary["productionManifestFiltered"] is False
production = media_evidence_summary(rows, {"healthy", "mixed", "identity-pending"})
assert production["productionManifestFiltered"] is True, production
assert production["mediaPositiveCount"] == 3, production
assert production["mediaResponseFullOkCount"] == 1, production
assert production["mediaResponsePartialOkCount"] == 2, production
assert production["mediaResponseCarriedCount"] == 0, production
assert production["mediaIdentityPendingQueue"] == ["identity-pending", "mixed"], production
assert production["manifestEnabledFullOkProviders"] == ["healthy"], production
assert production["censusNonDisabledMediaPositiveCount"] == 4, production
assert production["censusNonDisabledIdentityPendingCount"] == 3, production
assert production["nativeDecodedCount"] is None
# The four production manifests, not Census non-DISABLED status, own enabled
# membership. Disabled entries, absent entries, and spoofed enabled strings
# must not enter production media counts.
import json
import tempfile
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    for rel, records in {
        "manifest.json": [
            {"id": "MOVIE-ACTIVE", "enabled": True},
            {"id": "not-enabled", "enabled": False},
            {"id": "truthy-but-not-boolean", "enabled": "true"},
        ],
        "vf/manifest.json": [{"id": "VF-ACTIVE", "enabled": True}],
        "no-anime/manifest.json": [{"id": "movie-active", "enabled": True}],
        "vf-no-anime/manifest.json": [{"id": "VF-ACTIVE", "enabled": True}],
    }.items():
        target = root / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps({"scrapers": records}), encoding="utf-8")
    assert enabled_manifest_provider_ids(root) == {"movie-active", "vf-active"}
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
md = render(report, run_id="controlled", sha="a"*40, authority_status=authority)
assert "Last-observed transport-positive media: **3 active providers**" in md
assert "identity/native proof pending: **2 providers**" in md
assert "These counts are NOT new repairs or native decoded playback" in md
from render_provider_census_status_from_state import render as render_projected_state
visible = render_projected_state({
    "schemaVersion": 3,
    "runId": "controlled",
    "triggerSha": "a" * 40,
    "counts": {},
    "providers": list(by.values()),
    "mediaEvidence": production,
    "symptomaticProviders": [],
    "repairQueue": [],
    "lifecycleDisabledQueue": ["disabled"],
    "authorityRediscoveryQueue": [],
})
assert "| Media observed lanes | Identity pending lanes |" in visible
mixed_line = next(line for line in visible.splitlines() if "| **mixed** |" in line)
assert "| movie | movie |" in mixed_line, mixed_line
assert "manifest-enabled FULL OK: **1**" in visible, visible
assert "**1 FULL OK** · **2 PARTIAL OK**" in visible, visible
assert "Media response tier |" in visible, visible
assert "| PARTIAL OK |" in next(line for line in visible.splitlines() if "| **mixed** |" in line), visible
assert "Non-disabled Census positive (including off-manifest): **4**" in visible
print("FIELD_CENSUS_MEDIA_EVIDENCE_LEDGER "
      "transport_positive=4 fresh=3 identity_pending=3 "
      "mixed_lane_preserved=true disabled_excluded=true "
      "native_decoded_authority=false repair_authority=false")
