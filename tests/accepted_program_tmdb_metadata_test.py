#!/usr/bin/env python3
"""Accepted-program runtime consumes Core metadata and never requests TMDB directly."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))

from provider_patches import accepted_program_runtime_v1

BASE_PROVIDER = "module.exports={getStreams:async function(){return []}};\n"
OVERRIDES = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))["provider_patches"]["primewire"]
LEGO = next(name for name in OVERRIDES["provider_lego_scripts"] if "accepted_program_runtime_v1" in name)
OPTIONS = OVERRIDES["provider_lego_options"][LEGO]

HARNESS = r'''
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(process.argv[2], 'utf8');
global.module = { exports: {} };
global.exports = global.module.exports;
const calls = [];
global.fetch = async function (url) {
  url = String(url);
  calls.push(url);
  const html = url.indexOf('/watch/movie/438631') >= 0
    ? '<html><body><a href="/home-v1?to=">next</a><a href="/home-v1?to=/watch/movie/438631?dv1=1">watch</a></body></html>'
    : '<html><head><title>none</title></head><body>none</body></html>';
  return {
    ok: true, status: 200, url: url,
    headers: { get: (k) => k.toLowerCase() === 'content-type' ? 'text/html' : null },
    text: async () => html,
    json: async () => ({}),
  };
};
global.__nuvioMediaContext = {
  tmdbId: '438631',
  mediaType: 'movie',
  tmdbMetadata: { title: 'Dune', release_date: '2021-09-15' },
};
vm.runInThisContext(source, { filename: 'accepted_program.js' });
(async () => {
  const rows = await global.module.exports.getStreams('438631', 'movie');
  console.log(JSON.stringify({
    rows: (rows || []).map(row => row && row.url).filter(Boolean),
    calls,
    tmdbCalls: calls.filter(url => url.indexOf('api.themoviedb.org') >= 0),
    emptyHandoffCalls: calls.filter(url => /\/home-v1\?(?:.*&)?to=(?:&|$)/.test(url)),
  }));
})().catch(e => { console.error(e); process.exit(1); });
'''


def run(bundle: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="niakvio-accepted-program-") as tmp:
        provider = Path(tmp) / "provider.cjs"
        runner = Path(tmp) / "runner.cjs"
        provider.write_text(bundle, encoding="utf-8")
        runner.write_text(HARNESS, encoding="utf-8")
        proc = subprocess.run(
            ["node", str(runner), str(provider)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
            timeout=40,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        return json.loads(proc.stdout.strip().splitlines()[-1])


bundle = accepted_program_runtime_v1.apply(BASE_PROVIDER, OPTIONS, context={"provider_id": "primewire"})
assert "if(!b&&K){" not in bundle
assert "api.themoviedb.org/3/" not in bundle
assert "api_key=" not in bundle
assert "g.__nuvioMediaContext" in bundle and "g.__nuvioTmdbMetadataCacheV1" in bundle
assert "g.__nuvioCoreGetTmdbDataV1" in bundle
assert "/home-v1?to=/watch/movie/{tmdbId}?dv1=1" in bundle
assert "/home-v1?to=/watch/tv/{tmdbId}/{season}/{episode}?dv1=1" in bundle
assert "to=[^&]+" in bundle
assert accepted_program_runtime_v1.apply(bundle, OPTIONS, context={"provider_id": "primewire"}) == bundle

result = run(bundle)
assert result["rows"] == [], result
assert result["tmdbCalls"] == [], result
assert result["emptyHandoffCalls"] == [], result
assert any(call.startswith("https://primewire.gd/") for call in result["calls"]), result
assert any("search" in call and "Dune" in call for call in result["calls"]), result

print("Accepted-program runtime passed: Core TMDB metadata only, no direct TMDB call, /home-v1 handoff guarded")
