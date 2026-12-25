#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import disabled_recovery_integrity_rules as rules


def fixture_test(tmdb: str, duration: float, *, lane: str = "movie", status: str = "match") -> dict:
    return {
        "fixture": {"category": lane, "tmdbId": tmdb, "label": f"Fixture {tmdb}"},
        "host_results": [
            {
                "host": "cdn.example",
                "kind": "hls",
                "playback_verified": True,
                "payload_verified": True,
                "content_identity_status": status,
                "duration_identity_mismatch": False,
                "short_vod_preview": False,
                "media_duration_seconds": duration,
            }
        ],
    }


assert rules.transport_inconclusive([{"status": "blocked"}]) is True
assert rules.transport_inconclusive([{"status": "provider_unreachable"}]) is True
assert rules.transport_inconclusive(
    [{"status": "failed", "evidence": {"failure_classes": ["no_provider_request_observed"]}}]
) is True
assert rules.transport_inconclusive([{"status": "healthy"}]) is False

same_fixture = [{"tests": [fixture_test("1", 1200), fixture_test("1", 1200)]}]
assert rules.cross_fixture_duplicate_duration(same_fixture) is False
cross_fixture = [{"tests": [fixture_test("1", 1200), fixture_test("2", 1200)]}]
assert rules.cross_fixture_duplicate_duration(cross_fixture) is True
assert rules.identity_verified_lanes(cross_fixture) == {"movie"}

unverified = [{"tests": [fixture_test("1", 1200, status="mismatch")]}]
assert rules.identity_verified_lanes(unverified) == set()
assert rules.declared_lanes(
    [{"candidate_profile": {"required_fixture_categories": ["Movie"]}}]
) == {"movie"}
assert rules.matching_health_rows(
    {"providers": [{"canonical_id": "wooka_fr"}]}, "wooka-fr"
) == [{"canonical_id": "wooka_fr"}]

# Compatibility wrappers must keep delegating to the one shared rule set.
import promote_candidates
import reactivate_disabled_from_recovery
import run_brain_learning_queue

assert promote_candidates.has_cross_fixture_duplicate_duration(cross_fixture[0]) is True
assert reactivate_disabled_from_recovery.cross_fixture_duplicate_duration(cross_fixture[0]) is True
assert run_brain_learning_queue.health_cross_fixture_duplicate_duration(cross_fixture[0]) is True
assert run_brain_learning_queue.health_transport_inconclusive({"status": "unavailable"}) is True
assert run_brain_learning_queue.health_transport_inconclusive({"status": "healthy"}) is False

print("Disabled recovery integrity rules tests passed")
