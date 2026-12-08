#!/usr/bin/env python3
"""Offline red/green contracts for factual global movie-duration metadata."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("global_movie_corpus", ROOT / "scripts/build_recent_global_lab_corpus.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

examples = {
    1061474: {"id": 1061474, "release_date": "2025-07-11", "runtime": 129},
    157336: {"id": 157336, "release_date": "2014-11-07", "runtime": 169},
}
def verified_get(path, _params):
    mid = int(path.rsplit("/", 1)[-1])
    return examples[mid]
with patch.object(mod, "get", side_effect=verified_get) as mock:
    row = mod.movie_row({"title": "Superman", "id": 1061474, "release_date": "2025-07-11"}, 2025)
    assert row == {
        "slug": "superman-2025", "tmdbId": "1061474",
        "mediaType": "movie", "category": "movie",
        "title": "Superman", "year": 2025,
        "expectedDurationMinutes": 129,
        "durationReference": "tmdb-movie-details-v3",
    }, row
    assert mock.call_count == 1
    assert mod.movie_row({"title": "Superman", "id": 1061474, "release_date": "2024-07-11"}, 2025) is None

    existing = {
        "schema_version": 2,
        "lists": {
            "movie": [
                {"slug": "superman-2025", "tmdbId": "1061474", "mediaType": "movie",
                 "category": "movie", "title": "Superman", "year": 2025},
                {"slug": "interstellar-2014", "tmdbId": "157336", "mediaType": "movie",
                 "category": "movie", "title": "Interstellar", "year": 2014},
            ],
            "tv": [{"slug": "demo-tv", "mediaType": "tv", "category": "tv",
                    "tmdbId": "99", "title": "Demo TV", "year": 2020,
                    "season": 1, "episode": 1, "expectedDurationMinutes": 45}],
            "anime": [{"slug": "demo-anime", "mediaType": "anime", "category": "anime",
                       "tmdbId": "199", "title": "Demo Anime", "year": 2020,
                       "season": 1, "episode": 1, "expectedDurationMinutes": 22}],
        },
        "selection": {"mode": "deterministic_seeded_one_at_a_time"},
    }
    prior = json.dumps(existing, sort_keys=True)
    updated = mod.backfill_existing_movie_runtimes(existing)
    assert json.dumps(existing, sort_keys=True) == prior, "no in-place manifest changes"
    assert updated["lists"]["movie"][0]["expectedDurationMinutes"] == 129
    assert updated["lists"]["movie"][1]["expectedDurationMinutes"] == 169
    assert updated["lists"]["tv"] == existing["lists"]["tv"]
    assert updated["lists"]["anime"] == existing["lists"]["anime"]
    assert updated["selection"] == existing["selection"]
    mod.validate(updated, min_year=2010, max_year=2025, per_lane=1)
    assert "expectedDurationMinutes" not in existing["lists"]["movie"][0]
    assert mock.call_count == 3, "one detail lookup per movie"

for bad in [
    {"id": 14, "release_date": "2025-07-11", "runtime": 129},
    {"id": 1061474, "release_date": "2024-07-11", "runtime": 129},
    {"id": 1061474, "release_date": "2025-07-11", "runtime": True},
    {"id": 1061474, "release_date": "2025-07-11", "runtime": 0},
    {"id": 1061474, "release_date": "2025-07-11", "runtime": 600},
    {"id": 1061474, "release_date": "2025-07-11", "runtime": "129"},
    {"id": 1061474, "release_date": "2025-07-11", "runtime": None},
]:
    with patch.object(mod, "get", return_value=bad):
        assert mod.movie_runtime_minutes(1061474, 2025) is None, bad

with patch.object(mod, "get", side_effect=lambda path, p: (
    examples[int(path.rsplit("/", 1)[-1])] if path.endswith("1061474")
    else {"id": 157336, "release_date": "2014-11-07", "runtime": 0}
)):
    try:
        mod.backfill_existing_movie_runtimes(existing)
        raise AssertionError("partial backfill must be impossible")
    except ValueError as e:
        assert "unverified movie duration" in str(e)

duplicate = json.loads(json.dumps(existing))
duplicate["lists"]["movie"][1]["tmdbId"] = "1061474"
with patch.object(mod, "get", side_effect=verified_get):
    try:
        mod.backfill_existing_movie_runtimes(duplicate)
        raise AssertionError("duplicate IDs should be rejected")
    except ValueError as e:
        assert "duplicate" in str(e)

# Actual global corpus baseline, no fabricated runtime values. This test
# deliberately measures missing evidence rather than asserting it is repaired.
corpus = json.loads((ROOT / ".github/triggers/rotating-popular-corpus.json").read_text())
movie_rows = corpus["lists"]["movie"]
missing = sum(type(row.get("expectedDurationMinutes")) is not int for row in movie_rows)
print(
    f"GLOBAL_MOVIE_DURATION_CONTRACT_OK source=tmdb_details "
    f"movie_fixtures={len(movie_rows)} missing_reference_runtime={missing} "
    "fake_duration_rejected=true partial_write=false other_lanes_preserved=true"
)
