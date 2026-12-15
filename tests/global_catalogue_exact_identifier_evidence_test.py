#!/usr/bin/env python3
"""Replay the ACTUAL generated ProviderBase catalogue identity guard.

A TMDB/IMDb prefix is not an exact source identity. This is diagnostic only;
it does not certify playback, S/E, provider repair or manifest publication.
"""
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts/provider_patches"))
import global_catalogue_alias_recovery_v2 as catalogue

source = catalogue.apply(
    'module.exports={getStreams:async function(){return []}};',
    {"provider_name": "Synthetic", "search_paths": []},
)
start = source.index("function idEvidence(body,m)")
stop = source.index("async function recover(", start)
guard = source[start:stop]
assert "tmdb" in guard and "imdb" in guard
assert len(guard) < 1600

cases = [
    ["tmdb id: 95479", {"tmdbId": "95479"}, True],
    ['{"tmdb_id":95479}', {"tmdbId": "95479"}, True],
    ["TMDB_ID:95479; source", {"tmdbId": "95479"}, True],
    ["tmdb id: 954790", {"tmdbId": "95479"}, False],
    ["tmdb id: 95479x", {"tmdbId": "95479"}, False],
    ["xtmdb id: 95479", {"tmdbId": "95479"}, False],
    ["other id: 95479", {"tmdbId": "95479"}, False],
    ["tmdb id: 95479", {"tmdbId": "9547.9"}, False],
    ["imdb id: tt1234567", {"imdbId": "tt1234567"}, True],
    ["imdb id: tt12345670", {"imdbId": "tt1234567"}, False],
    ["imdb id: tt1234567x", {"imdbId": "tt1234567"}, False],
    ["ximdb id: tt1234567", {"imdbId": "tt1234567"}, False],
    ["other id: tt1234567", {"imdbId": "tt1234567"}, False],
    ["imdb id: tt1234567", {"imdbId": "tt123456?"}, False],
    ["imdb id: tt1234567", {}, False],
]
script = guard + "\n" + (
    "for(const [body,meta,expected] of " + json.dumps(cases) + "){"
    "const observed=idEvidence(body,meta);"
    "if(observed!==expected){"
    "console.error('identity_guard_mismatch expected='+expected+' observed='+observed);"
    "process.exit(2);"
    "}}"
    "console.log('GLOBAL_CATALOGUE_EXACT_ID_OK cases=" + str(len(cases)) + " false_prefixes_rejected=true publication=false');"
)
with tempfile.TemporaryDirectory() as d:
    p = Path(d) / "probe.cjs"
    p.write_text(script, encoding="utf-8")
    result = subprocess.run(
        ["node", str(p)], capture_output=True, text=True, timeout=8,
        cwd=ROOT,
    )
    assert result.returncode == 0, (result.stderr, result.stdout)
    assert "GLOBAL_CATALOGUE_EXACT_ID_OK" in result.stdout, result.stdout
print("GLOBAL_CATALOGUE_IDENTIFIER_BOUNDARY_TEST_OK actual_generated_js=true false_identifiers_rejected=true native_playback=false")
