#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import prepare_native_corpus_validation as corpus  # noqa: E402
from rotating_corpus import fixture_by_slug  # noqa: E402

vf_manifest = json.loads((ROOT / "vf/manifest.json").read_text(encoding="utf-8"))
rows = [row for row in vf_manifest.get("scrapers", []) if str(row.get("id") or "").casefold() == "papadustream"]
assert len(rows) == 1, "papadustream must have exactly one VF manifest row"
published = (ROOT / str(rows[0]["filename"]).replace("../", "")).resolve()
published.relative_to((ROOT / "providers").resolve())
assert published.is_file(), published

fixture = fixture_by_slug("breaking-bad-s01e01")
assert fixture["tmdbId"] == "1396" and fixture["season"] == 1 and fixture["episode"] == 1
metadata = corpus.canonical_fixture_metadata(fixture)
suffix = corpus.canonical_hydration_suffix(fixture)
assert metadata["title"] == "Breaking Bad" and metadata["first_air_date"] == "2008-01-01"
assert "NIAKVIO_CANONICAL_TMDB_HYDRATION_V1" in suffix

runner = r'''
'use strict';
const path = require('node:path');
const providerPath = process.argv[2];
const metadata = JSON.parse(process.argv[3]);
const calls = [];
function html(body, status = 200) {
  return new Response(body, { status, headers: { 'content-type': 'text/html; charset=utf-8' } });
}
function json(body, status = 200) {
  return new Response(JSON.stringify(body), { status, headers: { 'content-type': 'application/json' } });
}
const pageHtml = '<html><head><title>Breaking Bad - Papadustream</title></head><body>'
  + '<script>var EPISODES=[{"season":1,"episode":1,"title":"Pilot",'
  + '"url":"/hls/s1/serial/tt0903747/1/1/playlist.m3u8"}];</script></body></html>';
const master = '#EXTM3U\n'
  + '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="audio",NAME="Français",LANGUAGE="fr"\n'
  + '#EXT-X-STREAM-INF:BANDWIDTH=5000000,RESOLUTION=1920x1080,AUDIO="audio"\nchild.m3u8\n';
globalThis.fetch = async function (input) {
  const raw = typeof input === 'string' ? input : (input && input.url) || String(input);
  const url = new URL(raw);
  calls.push(url.toString());
  let response;
  if (url.hostname.endsWith('papadustream.club')) {
    if (url.pathname === '/search') response = html('<a href="/series/tt0903747">Breaking Bad</a>');
    else if (url.pathname === '/series/tt0903747') response = html(pageHtml);
    else if (url.pathname === '/__id') response = json({ vid: 'abcdef1234567890' });
    else if (url.pathname === '/api/play/grant') {
      response = json({ url: 'https://cdn.papadustream.invalid/hls/p/123/token/index.m3u8', mode: 'hls' });
    } else response = html('not found', 404);
  } else if (url.hostname === 'cdn.papadustream.invalid') {
    response = new Response(master, { status: 200, headers: { 'content-type': 'application/vnd.apple.mpegurl' } });
  } else response = json({}, 404);
  try { Object.defineProperty(response, 'url', { value: url.toString() }); } catch (_) {}
  return response;
};
globalThis.window = globalThis;
globalThis.self = globalThis;
globalThis.console = { log() {}, warn() {}, error() {}, info() {}, debug() {} };
try {
  Object.defineProperty(globalThis, 'navigator', {
    value: {
      userAgent: 'Mozilla/5.0 (Linux; Android 14; Nuvio)',
      language: 'fr-FR', languages: ['fr-FR', 'fr'], platform: 'android',
      product: 'ReactNative', onLine: true,
    },
    configurable: true,
  });
} catch (_) {}
const location = { href: 'https://app.nuvio.local/', origin: 'https://app.nuvio.local', protocol: 'https:', hostname: 'app.nuvio.local', pathname: '/', search: '', hash: '' };
globalThis.document = { cookie: '', location, createElement: () => ({ style: {} }), querySelectorAll: () => [], addEventListener() {} };
globalThis.location = location;
const store = {};
globalThis.localStorage = { getItem: (key) => store[key] ?? null, setItem: (key, value) => { store[key] = String(value); }, removeItem: (key) => { delete store[key]; }, clear: () => {} };
globalThis.sessionStorage = globalThis.localStorage;
(async () => {
  const provider = require(path.resolve(providerPath));
  const rows = await provider.getStreams.apply(provider, ['1396', 'tv', 1, 1]);
  const out = Array.isArray(rows) ? rows : [];
  if (out.length !== 1) throw new Error('Papadustream TV fixture returned ' + out.length + ' streams');
  const row = out[0];
  if (row.quality !== '1080p' || row.language !== 'fr') throw new Error('unexpected row ' + JSON.stringify(row));
  if (!String(row.name || '').includes('Papadustream')) throw new Error('unexpected name ' + row.name);
  if (calls.length < 6) throw new Error('expected full series/grant/HLS flow, calls=' + calls.length);
  process.stdout.write('PAPADUSTREAM_SERIES_TV_FIXTURE_OK streams=1 quality=1080p language=fr calls=' + calls.length + '\n');
})().catch((error) => { process.stderr.write(String(error && error.stack || error) + '\n'); process.exit(1); });
'''

with tempfile.TemporaryDirectory() as raw_tmp:
    tmp = Path(raw_tmp)
    provider_path = tmp / "papadustream-hydrated.js"
    runner_path = tmp / "runner.cjs"
    provider_path.write_text(
        published.read_text(encoding="utf-8") + suffix,
        encoding="utf-8",
    )
    runner_path.write_text(runner, encoding="utf-8")
    result = subprocess.run(
        ["node", str(runner_path), str(provider_path), json.dumps(metadata, ensure_ascii=False)],
        cwd=ROOT, text=True, capture_output=True, timeout=40,
    )
    if result.returncode:
        raise AssertionError(result.stdout + "\n" + result.stderr)
    assert "PAPADUSTREAM_SERIES_TV_FIXTURE_OK streams=1 quality=1080p language=fr" in result.stdout, result.stdout + result.stderr

patch_source = (ROOT / "scripts/provider_patches/papadustream_api_runtime_v2.py").read_text(encoding="utf-8")
assert 'niakvioIdentitySourceTitle:(q.aliases[0]||"")' in patch_source
print("Papadustream TV fixture series regression passed: breaking-bad-s01e01 streams=1 quality=1080p language=fr")
