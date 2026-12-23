#!/usr/bin/env python3
"""Anime-Sama runtime rejects placeholder test-video URLs from embed pages."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))

from provider_patches import anime_sama_runtime_v1

BASE_PROVIDER = "module.exports={getStreams:async function(){return []}};\n"
OPTIONS = {"base": "https://anime-sama.tv", "fallbackBases": [], "languages": ["vostfr", "vf"], "targetStreams": 40}

HARNESS = r'''
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(process.argv[2], 'utf8');
global.module = { exports: {} };
global.exports = global.module.exports;
function resp(body, status) {
  status = status || 200;
  return { ok: status >= 200 && status < 300, status: status, headers: { get: () => 'text/html' }, text: async () => String(body) };
}
global.fetch = async function (url) {
  url = String(url);
  if (url === 'https://anime-sama.tv/catalogue/one-piece/saison1/vostfr/') {
    return resp('<html><script>var eps1 = ["https://embed.test/e/abc"]; var epsJeton = "tok";</script></body></html>');
  }
  return resp('not found', 404);
};
global._crawlDirectMedia = async () => [
  { url: 'https://cdn.test/real/master.m3u8', headers: { Referer: 'https://anime-sama.tv/' } },
  { url: 'https://test-videos.co.uk/vids/bigbuckbunny/mp4/av1/1080/Big_Buck_Bunny_1080_10s_5MB.mp4' },
];
global.__nuvioCoreGetTmdbDataV1 = async () => ({ state: 'ok', metadata: { name: 'One Piece', title: 'One Piece', first_air_date: '1999-10-20' } });
vm.runInThisContext(source, { filename: 'anime_sama_runtime.js' });
(async () => {
  const rows = await global.__niakvioProviderRuntimeResolverV1.resolve([{ tmdbId: '30984', mediaType: 'tv', season: 1, episode: 1 }], {});
  console.log(JSON.stringify(rows.map(r => r.url)));
})().catch(e => { console.error(e); process.exit(1); });
'''


def run(bundle: str) -> list[str]:
    with tempfile.TemporaryDirectory(prefix="niakvio-animesama-") as tmp:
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
            timeout=30,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        return json.loads(proc.stdout.strip().splitlines()[-1])


bundle = anime_sama_runtime_v1.apply(BASE_PROVIDER, OPTIONS)
urls = run(bundle)
assert urls == ["https://cdn.test/real/master.m3u8"], urls
assert anime_sama_runtime_v1.apply(bundle, OPTIONS) == bundle

print("Anime-Sama runtime placeholder rejection passed")
