#!/usr/bin/env python3
"""A rotated title cannot prove that a source-pinned positive stopped working.

No network, provider bytes, mock HTTP or publication involved: this is the
shared Brain/Repair acceptance classifier with contradictory/unknown controls.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from audit_provider_repair_yield_v6_impl import (  # noqa: E402
    classify_source_pinned_replay,
)

upstream = {
    ("papadustream", "anime"),
    ("papadustream", "tv"),
    ("kurage", "anime"),
}
# The *rotated* Papadustream "Hell Teacher" and "House of the Dragon" both
# returned zero in #49887082630. That cannot establish a regression of the
# independent previously positive JJK and Breaking Bad fixtures.
rotated = [
    {"provider_id": "papadustream", "semantic_type": "anime",
     "fixture": {"slug": "hell-teacher-2025-s01e01"}, "raw": 0},
    {"provider_id": "papadustream", "semantic_type": "tv",
     "fixture": {"slug": "house-of-the-dragon-2022-s01e01"}, "raw": 0},
]
assert all(row["raw"] == 0 for row in rotated)
# Source-pinned exact current JS replays, NOT the rotated fixtures, decide
# which original positives still reproduce.
controls = {
    ("papadustream", "anime"): {"raw": 1, "playable": 1, "verified": 0,
                               "contradictions": 0, "status": "playable_unverified"},
    ("papadustream", "tv"): {"raw": 0, "playable": 0, "verified": 0,
                            "contradictions": 0, "status": "no_streams"},
    ("kurage", "anime"): {"raw": 2, "playable": 2, "verified": 0,
                          "contradictions": 0, "status": "playable_unverified"},
}
retained, contradictory, lost = classify_source_pinned_replay(upstream, controls)
assert retained == {("papadustream", "anime"), ("kurage", "anime")}
assert not contradictory
assert lost == [("papadustream", "tv")]
# A returned wrong episode never counts as source preserved; a missing
# control is likewise fail-closed. A different-title positive cannot rescue.
controls[("papadustream", "tv")] = {
    "raw": 2, "playable": 2, "verified": 0,
    "contradictions": 2, "status": "wrong_content",
}
retained, contradictory, lost = classify_source_pinned_replay(upstream, controls)
assert contradictory == {("papadustream", "tv")}
assert lost == [("papadustream", "tv")]
del controls[("papadustream", "anime")]
retained, contradictory, lost = classify_source_pinned_replay(upstream, controls)
assert retained == {("kurage", "anime")}
assert lost == [("papadustream", "anime"), ("papadustream", "tv")]
assert "https://" not in str((retained, contradictory, lost))
print("Source-pinned upstream positive/coverage regression classification passed")
