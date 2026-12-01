#!/usr/bin/env python3
"""Regression: native current-byte proof uses canonical fixtures and semantic lanes."""
from __future__ import annotations
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
SCRIPT=ROOT/"scripts/select_native_target_fixtures.py"
spec=importlib.util.spec_from_file_location("native_target_fixture_selection",SCRIPT)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

rotating=["barbie-2023","stranger-things-2016-s01e01","sakamoto-days-2025-s01e01"]
for slug in rotating:
    row=mod.fixture_by_slug(slug)
    assert row["slug"]==slug and str(row["tmdbId"]).isdigit()
    assert mod.canonical_lane(row) in {"movie","tv","anime"}
assert [mod.canonical_lane(mod.fixture_by_slug(x)) for x in rotating]==["movie","tv","anime"]
manifest={"scrapers":[
    {"id":"ANIME_ONLY","enabled":True,"supportedTypes":["anime","tv"],"canonicalSupportedTypes":["anime"]},
    {"id":"MOVIE_SERIES","enabled":True,"supportedTypes":["movie","tv"]},
    {"id":"ALL_TYPES","enabled":True,"supportedTypes":["movie","tv","anime"]},
    {"id":"DISABLED","enabled":False,"supportedTypes":["anime"]},
]}
assert mod.select(manifest,"anime-only",rotating)==[rotating[2]]
assert mod.select(manifest,"movie_series",rotating)==rotating[:2]
assert mod.select(manifest,"all-types",rotating)==rotating
for name in ("disabled","missing"):
    try: mod.select(manifest,name,rotating)
    except ValueError: pass
    else: raise AssertionError("disabled or missing provider must fail closed")
try: mod.select(manifest,"anime-only",rotating[:2])
except ValueError: pass
else: raise AssertionError("incompatible target must not silently skip proof")
for name in ("scripts/native_provider_identity_sidecar.cjs",
             "scripts/analyze_native_corpus_results.cjs"):
    source=(ROOT/name).read_text(encoding="utf-8")
    assert "canonicalFixture(root,fixtureSlug)" in source,name
node=ROOT/"tests/native_corpus_fixture_resolution_test.cjs"
subprocess.run(["node",str(node)],cwd=ROOT,check=True)
suite=(ROOT/"scripts/run_native_corpus_tv_suite.sh").read_text(encoding="utf-8")
assert "select_native_target_fixtures.py" in suite
assert 'TARGETED_CANONICAL_FILTER=1' in suite
assert '"$TARGETED_CANONICAL_FILTER" = "1"' in suite
print("Canonical native fixture and semantic-lane matrix regression passed")
