#!/usr/bin/env python3
"""Corsflix runtime: frembed.blog headers and /api/stream redirect chain."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))
spec = importlib.util.spec_from_file_location(
    "corsflix_runtime_v2_fixture", ROOT / "scripts" / "provider_patches" / "corsflix_runtime_v2.py"
)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

source = (ROOT / "scripts" / "provider_patches" / "corsflix_runtime_v2.py").read_text(encoding="utf-8")
for needle in (
    "frembed.blog",
    "/api/stream",
    "cServerTarget",
    "resolveV2",
    "RESOLVER_V2",
    "cOrigin",
    "cHeaders",
):
    assert needle in source, needle
patched = mod.apply("module.exports={};\n", {"base": "https://frembed.cv"})
assert '"base":"https://frembed.blog"' in patched
assert "resolve:resolveV2" in patched

HARNESS = r'''
const wrapperPath = process.argv[2];
const requests = [];
function response(url, body, status, finalUrl, contentType) {
  const headers = {
    "content-type": contentType || "text/html; charset=utf-8",
    "location": "",
  };
  return {
    ok: status >= 200 && status < 300,
    status: status,
    url: finalUrl || url,
    headers: {get: function(name){return headers[String(name).toLowerCase()] || null;}},
    text: async function(){return body;},
  };
}
globalThis.fetch = async function(url, init) {
  const key = String(url);
  const headers = (init && init.headers) || {};
  requests.push({url: key, referer: headers.Referer || "", origin: headers.Origin || ""});
  if (key === "https://watch.corsflix.net/movies/603?streaming=true") {
    return response(key, "<html><title>Inception - Corsflix</title><body>frembed player for Inception</body></html>", 200);
  }
  if (key === "https://frembed.blog/api/films?id=603&idType=tmdb") {
    return response(key, JSON.stringify({
      title: "Inception",
      link7: "/api/stream?type=movie&tmdb=603&server=link7",
      link1: "/api/stream?type=movie&tmdb=603&server=link1"
    }), 200, undefined, "application/json");
  }
  if (key === "https://frembed.blog/api/stream?type=movie&tmdb=603&server=link7") {
    return response(key, '<html><script>var player={file:"https://cdn.uqload.example/master.m3u8"};</script></html>', 200, "https://uqload.vc/embed-jve49x36w6s2.html");
  }
  if (key === "https://frembed.blog/api/stream?type=movie&tmdb=603&server=link1") {
    return response(key, "<html><title>Video not found | DoodStream</title></html>", 200, "https://playmogo.com/e/0t2ouytfy80q");
  }
  if (key === "https://uqload.vc/embed-jve49x36w6s2.html") {
    return response(key, '<html><script>var player={file:"https://cdn.uqload.example/master.m3u8"};</script></html>', 200);
  }
  if (key.includes(".m3u8")) {
    return response(key, "#EXTM3U\n#EXTINF:10,\nhttps://cdn.uqload.example/seg0.ts\n", 200, key, "application/vnd.apple.mpegurl");
  }
  return response(key, "", 404);
};
require(wrapperPath);
(async function(){
  const rows = await globalThis.__niakvioProviderRuntimeResolverV1.resolve([
    {tmdbId: "603", mediaType: "movie", tmdbMetadata: {title: "Inception"}}
  ]);
  console.log(JSON.stringify({rows: rows, requests: requests}));
  if (!Array.isArray(rows) || !rows.length) process.exit(2);
  if (!rows.some(function(row){return String(row.url).includes("cdn.uqload.example/master.m3u8");})) process.exit(3);
  if (rows.some(function(row){return String(row.url).includes("playmogo.com");})) process.exit(4);
  const api = requests.find(function(row){return row.url.includes("/api/films?id=603");});
  if (!api || api.referer !== "https://frembed.blog/films?id=603" || api.origin !== "https://frembed.blog") process.exit(5);
  const stream = requests.find(function(row){return row.url.includes("/api/stream?") && row.url.includes("server=link7");});
  if (!stream || stream.referer !== "https://frembed.blog/films?id=603" || stream.origin !== "https://frembed.blog") process.exit(6);
  if (requests.some(function(row){return row.url.includes("frembed.cv");})) process.exit(7);
})().catch(function(error){console.error(error);process.exit(1);});
'''

with tempfile.TemporaryDirectory() as folder:
    wrapper = Path(folder) / "corsflix.cjs"
    wrapper.write_text(patched, encoding="utf-8")
    harness = Path(folder) / "harness.cjs"
    harness.write_text(HARNESS, encoding="utf-8")
    completed = subprocess.run(
        ["node", str(harness), str(wrapper)],
        capture_output=True, text=True, timeout=30,
    )
    assert completed.returncode == 0, (completed.returncode, completed.stdout, completed.stderr)
    payload = json.loads(completed.stdout.strip().splitlines()[-1])
    assert payload["rows"], payload

active = (ROOT / "scripts" / "provider_patches" / "corsflix_runtime_v1.py").read_text(encoding="utf-8")
assert "cServerTarget" not in active, "candidate V2 must not alter active V1"
assert "scripts/provider_patches/corsflix_runtime_v1.py" in json.loads(
    (ROOT / "provider-overrides.json").read_text(encoding="utf-8")
)["provider_patches"]["corsflix"]["provider_lego_scripts"]

print("Corsflix frembed/api-stream runtime contract passed")
