#!/usr/bin/env python3
"""Movish runtime keeps only live-proven playable streams."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))

from provider_patches import movish_runtime_v1

BASE_PROVIDER = "module.exports={getStreams:async function(){return []}};\n"
OPTIONS = {"base": "https://movish.to", "maxStreams": 40}

HARNESS = r'''
const fs = require('fs');
const vm = require('vm');
const source = fs.readFileSync(process.argv[2], 'utf8');
global.module = { exports: {} };
global.exports = global.module.exports;
global.__nuvioCoreGetTmdbDataV1 = async () => ({ state: 'ok', metadata: { title: 'Dune', release_date: '2021-09-15' } });
function resp(body, type, status) {
  status = status || 200;
  return {
    ok: status >= 200 && status < 300,
    status: status,
    headers: { get: (k) => k.toLowerCase() === 'content-type' ? type : null },
    text: async () => String(body),
    json: async () => JSON.parse(String(body)),
  };
}
const calls = [];
global.fetch = async function (url) {
  url = String(url);
  calls.push(url);
  if (url === 'https://movish.to/player-sources/rigel/movie/438631') {
    return resp(JSON.stringify({
      success: true,
      streams: [
        { url: 'https://api.movish.to/hls/good.m3u8', label: 'Banyan', type: 'hls', quality: '1080p' },
        { url: 'https://api.movish.to/v1/play/protected', label: 'Linden', type: 'hls', quality: '1080p' },
        { url: 'https://video.test/direct.mp4', label: 'Direct', type: 'mp4', quality: '720p' },
      ],
    }), 'application/json');
  }
  if (url === 'https://api.movish.to/hls/good.m3u8') return resp('#EXTM3U\n#EXT-X-VERSION:3\n', 'application/vnd.apple.mpegurl');
  if (url.indexOf('https://api.movish.to/v1/play/') === 0) return resp('{"success":false,"error":"proof required"}', 'application/json', 403);
  if (url === 'https://video.test/direct.mp4') return resp('\u0000\u0000\u0000 ftypmp42', 'video/mp4', 206);
  return resp('not found', 'text/plain', 404);
};
vm.runInThisContext(source, { filename: 'movish_runtime.js' });
(async () => {
  const resolver = global.__niakvioProviderRuntimeResolverV1;
  const rows = await resolver.resolve([{ tmdbId: '438631', mediaType: 'movie' }], {});
  console.log(JSON.stringify({ rows: rows.map(r => ({ url: r.url, quality: r.quality })), calls }));
})().catch(e => { console.error(e); process.exit(1); });
'''


def run(bundle: str) -> dict:
    with tempfile.TemporaryDirectory(prefix="niakvio-movish-") as tmp:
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


bundle = movish_runtime_v1.apply(BASE_PROVIDER, OPTIONS)
result = run(bundle)
assert result["rows"] == [
    {"url": "https://api.movish.to/hls/good.m3u8", "quality": "1080p"},
    {"url": "https://video.test/direct.mp4", "quality": "720p"},
], result
assert "https://api.movish.to/v1/play/protected" in result["calls"]
assert movish_runtime_v1.apply(bundle, OPTIONS) == bundle

print("Movish runtime proof filter passed: protected /v1/play rejected, #EXTM3U and direct video kept")
