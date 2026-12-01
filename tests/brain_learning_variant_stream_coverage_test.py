#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "run_brain_learning_queue.py"

spec = importlib.util.spec_from_file_location("brain_learning_variant_stream_coverage", SCRIPT)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

assert mod.learning_stream_probe_policy(40, False) == (2, False)
assert mod.learning_stream_probe_policy(1, False) == (1, False)
assert mod.learning_stream_probe_policy(40, True) == (40, True)
assert mod.learning_stream_probe_policy(100, True) == (40, True)

assert mod.requires_full_variant_probe({"failureClass": "variant_coverage_gap"}) is True
assert mod.requires_full_variant_probe({"groupId": "variant-coverage|mixed_embed_resolver"}) is True
assert mod.requires_full_variant_probe({"observedPipelineStage": "variant-coverage"}) is True
assert mod.requires_full_variant_probe({"failureClass": "provider_network_zero_result"}) is False
assert mod.requires_full_variant_probe(None) is False

source = SCRIPT.read_text(encoding="utf-8")
assert '"max_streams_per_runtime": stream_probe_cap' in source
assert '"probe_all_streams": probe_all_streams' in source
assert '"all_streams_safety_cap": stream_probe_cap if probe_all_streams else 40' in source
assert 'summary["variantCoverageProbe"] = bool(full_variant_probe)' in source
assert 'requires_full_variant_probe(provider_plan)' in source
assert 'default=40' in source

# A missing or malformed client report used to return status=playable
# because the unresolved loop began false and never iterated. That is a
# dangerous false positive independent of provisional/strict classification.
fixture = {"tmdbId": "157336", "mediaType": "movie", "title": "Interstellar"}
assert mod.summarize_lab({"providers": []}, "synthetic", fixture)["status"] == "unresolved"
assert mod.summarize_lab({"providers": [{"id": "synthetic", "clients": {}}]}, "synthetic", fixture)["status"] == "unresolved"
good_client = {
    "verdict": "playable", "runtime_stream_count": 2, "probed_stream_count": 2,
    "playable_probe_count": 2, "unplayable_probe_count": 0,
    "inconclusive_probe_count": 0, "identity_contradiction_count": 0,
    "probe_coverage_complete": True, "identity_status": "verified",
}
good = {"providers": [{"id": "synthetic", "clients": {
    "tv": dict(good_client), "desktop": dict(good_client), "mobile": dict(good_client),
}}]}
assert mod.summarize_lab(good, "synthetic", fixture)["status"] == "playable"
for client in ("tv", "desktop", "mobile"):
    missing = {"providers": [{"id": "synthetic", "clients": {
        name: row for name, row in good["providers"][0]["clients"].items() if name != client
    }}]}
    assert mod.summarize_lab(missing, "synthetic", fixture)["status"] == "unresolved"
empty_probes = {"providers": [{"id": "synthetic", "clients": {
    "tv": {**good_client, "playable_probe_count": 0},
    "desktop": dict(good_client), "mobile": dict(good_client),
}}]}
assert mod.summarize_lab(empty_probes, "synthetic", fixture)["status"] == "unresolved"

fixtures = {"fixtures": {"movie": [
    {"tmdbId": "157336", "mediaType": "movie", "title": "Interstellar"},
    {"tmdbId": "577922", "mediaType": "movie", "title": "Tenet"},
    {"tmdbId": "872585", "mediaType": "movie", "title": "Oppenheimer"},
]}}
state = {"fixtureCursor": {"movie": 1}}
second = mod.independent_learning_fixture(fixtures, state, "movie", fixture)
assert second["tmdbId"] == "577922" and state["fixtureCursor"]["movie"] == 2, second
assert mod.independent_learning_fixture(
    {"fixtures": {"movie": [fixture]}}, state, "movie", fixture,
) is None
assert '"FIELD_BRAIN_PROVISIONAL_INDEPENDENT_FIXTURE "' in source
assert 'args.stream_safety_cap, True,' in source

print("Brain Learning variant stream coverage contract passed")
