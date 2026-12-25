#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
config = json.loads((ROOT / 'health-config.json').read_text(encoding='utf-8'))
source = (ROOT / 'scripts' / 'promote_candidates.py').read_text(encoding='utf-8')

assert config['activation'].get('allow_type_scoped_activation') is True
assert 'def independently_proven_categories(' in source
type_scope_block = source[
    source.index('def independently_proven_categories('):
    source.index('\ndef gate(', source.index('def independently_proven_categories('))
]
assert 'minimum_height' not in type_scope_block
assert 'minimum_bandwidth' not in type_scope_block
assert 'require_language' not in type_scope_block
assert 'playable_identity_contradiction_count' in type_scope_block
assert 'playable_duration_identity_mismatch_count' in type_scope_block
assert 'scoped_categories = required_categories & independently_proven' in source
assert '"activation_supported_types": sorted(scoped_categories)' in source
assert 'authoritative_published_types = [' in source
assert 'curated_capability_types = [' in source
assert 'authoritative_catalogue_types = authoritative_published_types or curated_capability_types' in source
assert 'and not authoritative_catalogue_types' in source
assert 'promoted_entry["supportedTypes"] = activation_supported_types' in source
assert 'tracked_fields = ("filename", "supportedTypes", "supportsExternalPlayer")' in source

# A type cannot be published from metadata alone: the independently-proven set
# requires a healthy current fixture, surviving playable media, verified payload,
# and no positive identity/duration contradiction. Stream quality/language never
# decides provider type capability.
healthy_idx = source.index('if test.get("status") != "healthy":')
stream_idx = source.index('if int(test.get("streams_playable", 0)) < minimum_streams:')
payload_idx = source.index('if int(test.get("payload_verified_streams", 0)) < minimum_payload:')
identity_idx = source.index('if int(test.get("playable_identity_contradiction_count", 0) or 0) > 0:')
duration_idx = source.index('if int(test.get("playable_duration_identity_mismatch_count", 0) or 0) > 0:')
publish_idx = source.index('promoted_entry["supportedTypes"] = activation_supported_types')
assert healthy_idx < stream_idx < payload_idx < identity_idx < duration_idx < publish_idx

# A catalogue may miss several representative titles before one current payload
# proves the type. Raw title misses must not reduce type-scoped coverage.
import importlib.util
import json
import sys
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("promote_type_scope", ROOT / "scripts" / "promote_candidates.py")
assert spec and spec.loader
promoter = importlib.util.module_from_spec(spec)
spec.loader.exec_module(promoter)
activation = json.loads((ROOT / "health-config.json").read_text(encoding="utf-8"))["activation"]
healthy_movie = {
    "fixture": {"category": "movie"},
    "status": "healthy",
    "streams_playable": 1,
    "payload_verified_streams": 1,
    "effective_max_height": 360,
    "max_bandwidth": 300000,
    "accepted_audio_languages": [],
    "accepted_subtitle_languages": [],
    "accepted_subtitles_advertised": 0,
    "accepted_subtitles_reachable": 0,
}
miss = lambda: {"fixture": {"category": "movie"}, "status": "no_streams", "streams_playable": 0, "payload_verified_streams": 0}
item = {
    "health": {
        "status": "healthy",
        "score": 60,
        "tests": [miss(), miss(), miss(), healthy_movie],
        "evidence": {
            "required_fixture_categories": ["movie", "tv", "anime"],
            "healthy_fixture_categories": ["movie"],
            "healthy_fixtures": 1,
            "healthy_fixture_ratio": 0.25,
            "fixtures_tested": 4,
            "streams_playable": 1,
            "playable_fixtures": 1,
            "payload_verified_streams": 1,
            "distinct_reachable_hosts": 1,
            "reachable_hosts": ["media.example"],
            "effective_max_height": 360,
            "max_bandwidth": 300000,
            "accepted_audio_languages": [],
            "accepted_subtitle_languages": [],
            "audio_languages": ["hi"],
            "subtitle_languages": [],
            "accepted_subtitles_advertised": 0,
            "accepted_subtitles_reachable": 0,
            "disallowed_streams": 0,
            "provider_server_accessible": True,
            "provider_server_successful_response": True,
            "provider_median_latency_ms": 500,
            "stream_median_latency_ms": 500,
            "manifest_description_present": True,
            "manifest_supported_types": ["movie", "tv", "anime"],
            "manifest_formats": ["mp4"],
            "manifest_curation_score": 5,
        },
    }
}
gates, proof = promoter.evaluate_pre_stability_gates(item, activation)
assert proof["activation_supported_types"] == ["movie"], proof
assert gates["04_fixture_and_type_coverage"]["passed"] is True, gates["04_fixture_and_type_coverage"]
assert gates["04_fixture_and_type_coverage"]["evidence"]["healthy_fixture_ratio"] == 1.0
assert gates["04_fixture_and_type_coverage"]["evidence"]["fixtures_tested"] == 1

import copy

duplicate_item = copy.deepcopy(item)
healthy_movie_with_duration = copy.deepcopy(healthy_movie)
healthy_movie_with_duration["fixture"] = {"category": "movie", "tmdbId": "27205", "label": "Inception"}
healthy_movie_with_duration["host_results"] = [{
    "playback_verified": True,
    "payload_verified": True,
    "media_duration_seconds": 3728.725,
}]
healthy_tv_with_duration = copy.deepcopy(healthy_movie_with_duration)
healthy_tv_with_duration["fixture"] = {"category": "tv", "tmdbId": "1396", "label": "Breaking Bad S01E01"}
duplicate_item["health"]["tests"] = [healthy_movie_with_duration, healthy_tv_with_duration]
duplicate_gates, duplicate_proof = promoter.evaluate_pre_stability_gates(duplicate_item, activation)
assert duplicate_gates["10_content_identity_integrity"]["passed"] is False, duplicate_gates["10_content_identity_integrity"]
assert duplicate_gates["10_content_identity_integrity"]["evidence"]["playable_cross_fixture_duplicate_duration"] is True
assert duplicate_proof["activation_supported_types"] == [], duplicate_proof
assert promoter.independently_proven_categories(duplicate_item["health"], activation) == set()

same_fixture_item = copy.deepcopy(duplicate_item)
same_fixture_item["health"]["tests"][1] = copy.deepcopy(healthy_movie_with_duration)
same_fixture_gates, _ = promoter.evaluate_pre_stability_gates(same_fixture_item, activation)
assert same_fixture_gates["10_content_identity_integrity"]["passed"] is True, same_fixture_gates["10_content_identity_integrity"]

print('type-scoped activation tests passed')
