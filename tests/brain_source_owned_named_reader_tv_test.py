#!/usr/bin/env python3
"""Generated Brain must recover source-owned named readers for TV and anime.

Deterministic mocked-network test: the layout exposes separate movie and TV
URL constructors with season/episode variables. The source page identity gate
must prove the TV record, and the returned row must carry exact TMDB/S/E
identity for the worker and canonical identity validator.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "source_owned_named_reader_tv_generator",
    ROOT / "scripts" / "adaptive_runtime" / "runtime_recovery_generator.py",
)
assert spec and spec.loader
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)

parent = "module.exports={getStreams:async function(){return []}};"
cfg = {
    "provider_name": "TV Reader Fixture",
    "base_url": "https://legacy.example",
    "source_reader_origins": ["https://current.example"],
    "types": ["movie", "tv", "anime"],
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
assert "sourceOwnedNamedReaderRows" in generated
assert "seasonVar" in generated and "episodeVar" in generated

runner = r"""
const vm = require('vm'), fs = require('fs');
const program = fs.readFileSync(process.argv[2], 'utf8');
const layout = 'const config=1;streamingProvider:"Rive";let Z=e=>{let{media_type:a,id:s,imdb_id:n,season:o,episode:r}=e;return [' +
  '{title:"Rive",source:"tv"!==a?"https://reader1.example/embed/movie/".concat(s):"https://reader1.example/embed/tv/".concat(s,"/").concat(o,"/").concat(r),ads:!0},' +
  '{title:"2Embed",source:"tv"!==a?"https://reader2.example/embed/movie/".concat(s):"https://reader2.example/embedtv/".concat(s,"&s=").concat(o,"&e=").concat(r),ads:!0}]};';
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
const titles = { '1396': 'Breaking Bad', '280049': 'HELL MODE: The Hardcore Gamer Dominates in Another World with Garbage Balancing' };
const calls = [];
const sandbox = {
  module: { exports: {} }, exports: {}, URL, URLSearchParams, AbortController,
  setTimeout, clearTimeout, Uint8Array,
  __nuvioBrainCausalEvent: () => true,
  fetch: async (input, init = {}) => {
    const url = String(input); calls.push(url);
    if (url.startsWith('https://api.themoviedb.org/')) {
      const id = (url.match(/\/(?:tv|movie)\/(\d+)/) || [])[1];
      return response(url, 'application/json', JSON.stringify({ name: titles[id] || 'Synthetic', first_air_date: '2020-01-01', external_ids: {} }));
    }
    if (url === 'https://current.example/') return response(url, 'text/html',
      '<html><script src="/_next/static/chunks/app/layout-proofabc123.js"></script></html>');
    if (url === 'https://current.example/_next/static/chunks/app/layout-proofabc123.js')
      return response(url, 'application/javascript', layout);
    const page = url.match(/^https:\/\/current\.example\/tv\/(\d+)\?streaming=true$/);
    if (page) {
      const id = page[1], name = titles[id] || 'Synthetic';
      const record = JSON.stringify({ id: Number(id), first_air_date: '2020-01-01', name }).replace(/"/g, '\\"');
      return response(url, 'text/html',
        '<html><head><script type="application/ld+json">' +
        JSON.stringify({ '@context': 'https://schema.org', '@type': 'Movie', name }) +
        '</script></head><body><script>self.__next_f.push("' + record + '")</script></body></html>');
    }
    if (/^https:\/\/reader2\.example\/embedtv\/\d+&s=1&e=1$/.test(url))
      return response(url, 'text/html', '<video data-src="https://media.example/video.mp4"></video>');
    if (url === 'https://media.example/video.mp4') {
      const payload = new Uint8Array(64); payload[4] = 0x66; payload[5] = 0x74; payload[6] = 0x79; payload[7] = 0x70;
      return response(url, 'video/mp4', payload, 206);
    }
    return response(url, 'text/html', 'not found', 404);
  },
};
sandbox.globalThis = sandbox;
vm.runInNewContext(program, sandbox, { timeout: 20000 });
(async () => {
  const out = {};
  for (const fixture of [
    { tmdbId: '1396', mediaType: 'tv', season: 1, episode: 1, title: 'Breaking Bad', year: 2008 },
    { tmdbId: '280049', mediaType: 'anime', season: 1, episode: 1, title: 'Hell Mode', year: 2026 },
  ]) {
    const rows = await sandbox.module.exports.getStreams(fixture);
    out[fixture.mediaType] = rows.map(row => ({
      name: row.name, url: row.url, authority: row.niakvioIdentityAuthority,
      mediaType: row.niakvioIdentityMediaType, tmdb: row.niakvioIdentityTmdbId,
      season: row.niakvioIdentitySeason, episode: row.niakvioIdentityEpisode,
      matched: row.niakvioIdentitySourcePageMatched, presentation: row.niakvioPresentationOnly,
    }));
  }
  process.stdout.write(JSON.stringify({ out, calls }));
})().catch(error => { console.error(error); process.exit(1); });
"""

with tempfile.TemporaryDirectory(prefix="niak-tv-reader-") as directory:
    root = Path(directory)
    generated_path = root / "generated.cjs"
    generated_path.write_text(generated, encoding="utf-8")
    runner_path = root / "runner.cjs"
    runner_path.write_text(runner, encoding="utf-8")
    completed = subprocess.run(
        ["node", str(runner_path), str(generated_path)],
        cwd=ROOT, text=True, capture_output=True, timeout=60,
    )
    assert completed.returncode == 0, (completed.stdout, completed.stderr)
    result = json.loads(completed.stdout)

for media_type, tmdb_id, season, episode in [
    ("tv", "1396", 1, 1),
    ("anime", "280049", 1, 1),
]:
    rows = result["out"][media_type]
    assert len(rows) == 1, (media_type, rows)
    row = rows[0]
    assert row["name"] == "TV Reader Fixture - 2Embed", row
    assert row["url"] == "https://media.example/video.mp4", row
    assert row["authority"] == "source-owned-reader-page-tmdb-v1", row
    assert row["mediaType"] == media_type, row
    assert row["tmdb"] == tmdb_id, row
    assert row["season"] == season and row["episode"] == episode, row
    assert row["matched"] is True and row["presentation"] is True, row

assert "https://reader1.example/embed/tv/1396/1/1" in result["calls"], result["calls"]
assert "https://reader2.example/embedtv/1396&s=1&e=1" in result["calls"], result["calls"]
assert "https://reader2.example/embedtv/280049&s=1&e=1" in result["calls"], result["calls"]
print("FIELD_BRAIN_NAMED_SOURCE_TV_ANIME tv_reader_url=true anime_reader_url=true "
      "season_episode_identity=true source_page_identity=true remote_js_executed=false "
      "live_media=false publication=false")
