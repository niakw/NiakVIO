#!/usr/bin/env python3
"""Generated Brain must follow a named reader's same-origin play API contract.

Deterministic mocked-network test: one reader exposes only a short-lived token,
a server list and a relative fetch('api.php?a=play&ref='...&t='...') contract.
The first server returns a manifest whose segment is an image (must be
rejected); the second returns a real HLS manifest with an MPEG-TS segment.
No remote JavaScript executes and no live network is used.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "source_owned_reader_play_api_generator",
    ROOT / "scripts" / "adaptive_runtime" / "runtime_recovery_generator.py",
)
assert spec and spec.loader
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)

parent = "module.exports={getStreams:async function(){return []}};"
cfg = {
    "provider_name": "Play API Fixture",
    "base_url": "https://legacy.example",
    "source_reader_origins": ["https://current.example"],
    "types": ["movie"],
    "search_paths": [],
    "direct_paths": [],
    "request_recipes": [],
    "scripted_request_mining": True,
    "document_request_mining": False,
    "max_reader_attempts": 24,
    "max_pages": 8,
    "max_embeds": 24,
    "max_depth": 3,
    "timeout_ms": 1800,
}
generated = generator.apply(parent, cfg)
assert "namedReaderPlayApiRows" in generated
assert "source_owned_named_reader_play_api" in generated

runner = r"""
const vm = require('vm'), fs = require('fs');
const program = fs.readFileSync(process.argv[2], 'utf8');
const mode = process.argv[3] || 'positive';
const calls = [], events = {};
function response(url, type, body, status = 200) {
  const headers = { get: k => k.toLowerCase() === 'content-type' ? type : null, getSetCookie: () => [] };
  const bytes = body instanceof Uint8Array ? body : new Uint8Array(Buffer.from(String(body)));
  return { ok: status >= 200 && status < 300, status, url, headers,
    text: async () => String(body), json: async () => JSON.parse(String(body)),
    body: { getReader: () => { let used = false; return {
      read: async () => { if (used) return { done: true }; used = true; return { done: false, value: bytes }; },
      cancel: async () => {} }; } },
    clone() { return response(url, type, body, status); } };
}
const layout = 'const config=1;streamingProvider:"Rive";let Z=e=>{let{media_type:a,id:s,imdb_id:n}=e;return [' +
  '{title:"Rive",source:"tv"!==a?"https://reader1.example/embed/movie/".concat(s):"https://tv1.example/embed/tv/".concat(s)},' +
  '{title:"VidLink",source:"tv"!==a?"https://reader2.example/embed/movie/".concat(s):"https://tv2.example/embed/tv/".concat(s)}]};';
const buzz = '<html><head><base href="/pl/"></head><body><script>Q = ' +
  JSON.stringify({ type: 'movie', id: '969681', t: 'tok-123',
    ssr: { servers: [{ name: 'A', ref: 'ref-bad' }, { name: 'B', ref: 'ref-good' }] } }) +
  ';</script><script>function mint(ref){return fetch("api.php?a=play&ref="+encodeURIComponent(ref)+"&t="+encodeURIComponent(Q.t),{cache:"no-store"})}</script></body></html>';
const sandbox = {
  module: { exports: {} }, exports: {}, URL, URLSearchParams, AbortController,
  setTimeout, clearTimeout, Uint8Array,
  __nuvioBrainCausalEvent: name => { events[name] = (events[name] || 0) + 1; return true; },
  fetch: async (input, init = {}) => {
    const url = String(input); calls.push({ url, headers: init.headers || {} });
    if (url.startsWith('https://api.themoviedb.org/')) return response(url, 'application/json',
      JSON.stringify({ title: 'Synthetic Title', release_date: '2026-07-29', external_ids: { imdb_id: 'tt22084616' } }));
    if (url === 'https://current.example/movies/969681?streaming=true') return response(url, 'text/html',
      '<html><head><title>Synthetic Title</title><script type="application/ld+json">' +
      JSON.stringify({ '@context': 'https://schema.org', '@type': 'Movie', name: 'Synthetic Title' }) +
      '</script></head><body><script>self.__next_f.push("{\\"id\\":969681,\\"imdb_id\\":\\"tt22084616\\"}")</script></body></html>');
    if (url === 'https://current.example/') return response(url, 'text/html',
      '<html><script src="/_next/static/chunks/app/layout-proofabc123.js"></script></html>');
    if (url === 'https://current.example/_next/static/chunks/app/layout-proofabc123.js')
      return response(url, 'application/javascript', layout);
    if (url === 'https://legacy.example/') return response(url, 'text/html', '<html>no readers</html>');
    if (url === 'https://reader1.example/embed/movie/969681') return response(url, 'text/html', '<div>offline</div>');
    if (url === 'https://reader2.example/embed/movie/969681') return response(url, 'text/html',
      '<div class="dropdown-content"><a href="javascript:void(0);" onclick="go(\'https://vidsrc.example/embed/movie/969681\')">Vsrc</a></div>');
    if (url === 'https://vidsrc.example/embed/movie/969681') return response(url, 'text/html', buzz);
    if (url.startsWith('https://vidsrc.example/pl/api.php')) {
      const parsed = new URL(url);
      if (mode === 'bad-token' || parsed.searchParams.get('t') !== 'tok-123')
        return response(url, 'application/json', '{"error":"bad token"}', 403);
      const ref = parsed.searchParams.get('ref');
      if (ref === 'ref-bad') return response(url, 'application/json', JSON.stringify({ url: '/_stream?id=bad', type: 'hls' }));
      if (ref === 'ref-good') return response(url, 'application/json', JSON.stringify({ url: '/_stream?id=good', type: 'hls' }));
      return response(url, 'application/json', '{}', 404);
    }
    if (url === 'https://vidsrc.example/_stream?id=bad')
      return response(url, 'application/vnd.apple.mpegurl', '#EXTM3U\n#EXTINF:5,\nframe.jpg\n');
    if (url === 'https://vidsrc.example/frame.jpg')
      return response(url, 'image/jpeg', new Uint8Array([255, 216, 255, 224, 0, 16, 74, 70, 73, 70, 0, 1]), 206);
    if (url === 'https://vidsrc.example/_stream?id=good')
      return response(url, 'application/vnd.apple.mpegurl', '#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000\nchild.m3u8\n');
    if (url === 'https://vidsrc.example/child.m3u8')
      return response(url, 'application/vnd.apple.mpegurl', '#EXTM3U\n#EXTINF:5,\nseg.ts\n');
    if (url === 'https://vidsrc.example/seg.ts') {
      const payload = new Uint8Array(377); payload[0] = 71; payload[188] = 71; payload[376] = 71;
      return response(url, 'video/mp2t', payload, 206);
    }
    return response(url, 'text/html', 'no source', 404);
  },
};
sandbox.globalThis = sandbox;
vm.runInNewContext(program, sandbox, { timeout: 8000 });
sandbox.module.exports.getStreams.apply(null, [{ tmdbId: '969681', mediaType: 'movie', title: 'Synthetic Title', year: 2026 }])
  .then(rows => process.stdout.write(JSON.stringify({ rows: rows.map(x => ({
    name: x.name, url: x.url, authority: x.niakvioIdentityAuthority,
    tmdb: x.niakvioIdentityTmdbId, imdb: x.niakvioIdentityImdbId })), calls, events }), () => process.exit(0)))
  .catch(err => { console.error(err.stack || err); process.exit(1); });
setTimeout(() => { console.error('play-api-test-deadline'); process.exit(2); }, 12000);
"""

with tempfile.TemporaryDirectory() as folder:
    root = Path(folder)
    source_path = root / "generated.cjs"
    runner_path = root / "runner.cjs"
    source_path.write_text(generated, encoding="utf-8")
    runner_path.write_text(runner, encoding="utf-8")
    results = {}
    for mode in ("positive", "bad-token"):
        run = subprocess.run(
            ["node", str(runner_path), str(source_path), mode],
            cwd=ROOT, text=True, capture_output=True, timeout=40,
        )
        assert run.returncode == 0, (mode, run.stdout, run.stderr)
        results[mode] = json.loads(run.stdout)

good = results["positive"]
assert len(good["rows"]) == 1, good
assert good["rows"][0]["name"] == "Play API Fixture - VidLink", good
assert good["rows"][0]["url"] == "https://vidsrc.example/_stream?id=good", good
assert good["rows"][0]["authority"] == "source-owned-reader-page-tmdb-v1", good
assert good["rows"][0]["tmdb"] == "969681" and good["rows"][0]["imdb"] == "tt22084616", good
assert good["events"].get("source_owned_named_reader_play_api") == 1, good
assert good["events"].get("source_owned_named_reader_manifest_segment_unverified") == 1, good
assert good["events"].get("source_owned_named_reader_manifest_segment_verified") == 1, good
assert good["events"].get("source_owned_named_reader_terminal") == 1, good
assert any(c["url"] == "https://vidsrc.example/embed/movie/969681" for c in good["calls"]), good
api_calls = [c for c in good["calls"] if "/pl/api.php?a=play" in c["url"]]
assert len(api_calls) == 2, good
assert all("tok-123" in c["url"] and "a=play" in c["url"] and "ref=" in c["url"] for c in api_calls), good
assert any(c["url"] == "https://vidsrc.example/seg.ts" for c in good["calls"]), good
assert not any("evil" in c["url"] for c in good["calls"]), good

bad = results["bad-token"]
assert bad["rows"] == [], bad
assert not any("_stream" in c["url"] for c in bad["calls"]), bad
assert bad["events"].get("source_owned_named_reader_play_api") is None, bad

print("FIELD_BRAIN_NAMED_READER_PLAY_API token_bound=true base_href_respected=true "
      "image_segment_rejected=true second_server_verified=true "
      "terminal_identity_preserved=true bad_token_zero_rows=true remote_js_executed=false")
