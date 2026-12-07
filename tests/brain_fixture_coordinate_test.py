#!/usr/bin/env python3
"""Reject ambiguous coordinates and unsubstantiated positive fixture priors."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "scripts/brain_fixture_coordinate.py"
spec = importlib.util.spec_from_file_location("fixture_coordinate_under_test", path)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

base = {"mediaType": "tv", "tmdbId": 123, "season": 1, "episode": 2}
movie = {"mediaType": "movie", "tmdbId": 123}
positive = {"fixture": base, "streams_playable": 1, "identity_contradiction_count": 0}
cases = [
    ("valid tv", mod.fixture_coordinate, base, "tv:123:1:2"),
    ("valid movie", mod.fixture_coordinate, movie, "movie:123:0:0"),
    ("valid anime", mod.fixture_coordinate, {**base, "mediaType": "anime"}, "anime:123:1:2"),
    ("numeric strings", mod.fixture_coordinate, {**base, "season": "01", "episode": " 002 "}, "tv:123:1:2"),
    ("positive evidence", mod.positive_fixture_coordinates, {"tests": [positive, positive]}, ["tv:123:1:2"]),
]
for field in ("season", "episode"):
    for bad in (True, 1.9, 1.0, float("inf"), "1e0", "1.0", -1, 1000, "١", [], {}):
        cases.append((f"{field}={bad!r}", mod.fixture_coordinate, {**base, field: bad}, ""))
cases.extend([
    ("false movie season", mod.fixture_coordinate, {**movie, "season": False}, ""),
    ("fraction movie episode", mod.fixture_coordinate, {**movie, "episode": 0.9}, ""),
    ("movie episode", mod.fixture_coordinate, {**movie, "episode": 2}, ""),
    ("missing TV season", mod.fixture_coordinate, {**base, "season": None}, ""),
    ("missing contradiction evidence", mod.positive_fixture_coordinates, {"tests": [{"fixture": base, "streams_playable": 1}]}, []),
    ("boolean playable", mod.positive_fixture_coordinates, {"tests": [{**positive, "streams_playable": True}]}, []),
    ("fraction playable", mod.positive_fixture_coordinates, {"tests": [{**positive, "streams_playable": 1.9}]}, []),
    ("fraction contradiction", mod.positive_fixture_coordinates, {"tests": [{**positive, "identity_contradiction_count": 0.9}]}, []),
    ("known contradiction", mod.positive_fixture_coordinates, {"tests": [{**positive, "identity_contradiction_count": 1}]}, []),
    ("infinite counter", mod.positive_fixture_coordinates, {"tests": [{**positive, "streams_playable": float("inf")}]}, []),
    ("malformed test container", mod.positive_fixture_coordinates, {"tests": {"fixture": base}}, []),
])
failures = []
for name, fn, argument, expected in cases:
    try:
        observed = fn(argument)
    except Exception as exc:
        failures.append((name, type(exc).__name__, expected))
    else:
        if observed != expected:
            failures.append((name, observed, expected))
print(f"FIXTURE_COORDINATE_CONTROLS passed={len(cases)-len(failures)} total={len(cases)}")
for failure in failures:
    print(repr(failure))
assert not failures, failures
