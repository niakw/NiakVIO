#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))

from provider_patches import wookafr_current_runtime_v2 as patch

src = patch.WRAPPER
assert "return[pick]" not in src, "direct master playlist must not return before server seeds"
assert "return[directPlay]" not in src, "direct play must not return before server seeds"
assert "add(directPlay)" in src and "servers.sort" in src
assert "add(directSeed)" not in src
assert 'host.indexOf("uqload.")<0' in src
assert "async function targetCrawl" in src
assert "octet-stream" not in src, "binary non-media assets must not become streams"

with tempfile.TemporaryDirectory() as tmp:
    provider = Path(tmp) / "wookafr.js"
    base = "module.exports={getStreams:async function(){return []}};\n"
    provider.write_text(patch.apply(base, {}), encoding="utf-8")
    harness = Path(tmp) / "harness.cjs"
    harness.write_text(r'''
const calls = [];
function response(url, body, headers, ok=true, status=200, finalUrl="") {
  return {
    ok, status, url: finalUrl || url,
    headers: {get: name => String((headers || {})[String(name).toLowerCase()] || "")},
    text: async () => String(body || ""),
    json: async () => JSON.parse(String(body || "{}")),
  };
}
globalThis.fetch = async function (url, options) {
  const value = String(url);
  calls.push(value);
  const path = new URL(value).pathname;
  if (path === "/" && value.includes("?s=")) {
    return response(value, '<a href="/streaming/aventure/interstellar/">Interstellar</a>', {"content-type": "text/html"});
  }
  if (path === "/streaming/aventure/interstellar/") {
    const smp = JSON.stringify({rest: "/wp-json/smp/v1/resolve", params: {pid: "1", title: "Interstellar", type: "movie"}}).replace(/"/g, "&quot;");
    return response(value, `<div data-smp="${smp}"></div><a href="https://www.imdb.com/title/tt0816692/">IMDb</a><h1>Interstellar</h1><p>2014</p>`, {"content-type": "text/html"});
  }
  if (path === "/wp-json/smp/v1/resolve") {
    return response(value, JSON.stringify({ok: true, key: "k", play: "https://strm1.uqload.vc/hls2/id/master.m3u8?e=1", servers: [{host: "lecteurvideo.com", i: 0}]}), {"content-type": "application/json"});
  }
  if (path === "/hls2/id/master.m3u8") {
    return response(value, "#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=800000\n/taunt/promo/index.m3u8\n#EXT-X-STREAM-INF:BANDWIDTH=600000\nindex-v1-a1.m3u8?e=1\n", {"content-type": "application/vnd.apple.mpegurl"});
  }
  if (path === "/wp-json/smp/v1/play") {
    return response(value, JSON.stringify({ok: true, url: "https://lecteurvideo.com/embed/abc"}), {"content-type": "application/json"});
  }
  if (value.includes("lecteurvideo.com/embed/abc")) {
    return response(value, '<iframe src="https://uqload.cx/embed-abc.html"></iframe>', {"content-type": "text/html"});
  }
  if (value.includes("uqload.cx/embed-abc.html")) {
    return response(value, '<script>var file="https://strm1.uqload.vc/hls2/id/master.m3u8?e=1";</script>', {"content-type": "text/html"}, true, 200, "https://uqload.vc/embed-abc.html?utm_source=x");
  }
  return response(value, "<html></html>", {"content-type": "text/html"});
};
(async () => {
  const provider = require(process.argv[2]);
  const rows = await provider.getStreams({tmdbId: "157336", mediaType: "movie", metadata: {title: "Interstellar", release_date: "2014-11-07", imdb_id: "tt0816692"}}, "movie");
  const playRequested = calls.some(u => u.includes("/wp-json/smp/v1/play?"));
  console.log(JSON.stringify({playRequested, calls, rowUrls: (rows || []).map(x => x.url), referers: (rows || []).map(x => x.headers && x.headers.Referer)}));
})().catch(error => { console.error(error); process.exit(1); });
''', encoding="utf-8")
    result = subprocess.run(
        ["node", str(harness), str(provider)],
        cwd=ROOT, text=True, capture_output=True, timeout=20,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout.strip().splitlines()[-1])
    assert payload["playRequested"] is True, payload
    assert any("strm1.uqload.vc/hls2/id/master.m3u8" in url for url in payload["rowUrls"]), payload
    assert any("uqload.vc/embed-abc.html" in (ref or "") for ref in payload["referers"]), payload
    assert any("uqload.cx/embed-abc.html" in url for url in payload["calls"]), payload
    assert not any("taunt/promo" in url for url in payload["calls"] + payload["rowUrls"]), payload

print("Wookafr current runtime resolve-seeds test passed")
