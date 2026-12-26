#!/usr/bin/env python3
"""MoviesHunt runtime: JSON/TBOX final links and dead-host filtering."""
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
    "movieshunt_runtime_v2_fixture", ROOT / "scripts" / "provider_patches" / "movieshunt_runtime_v2.py"
)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

source = (ROOT / "scripts" / "provider_patches" / "movieshunt_runtime_v2.py").read_text(encoding="utf-8")
for needle in (
    "mhJsonLinks",
    "mhDeadDirect",
    "mhHubcloud",
    "resolveV2",
    "RESOLVER_V2",
    "star.server-7.workers.dev",
):
    assert needle in source, needle
assert 'resolve:resolveV2' in mod.apply("module.exports={};\n", {"base": "https://movieshunt.run"})

HARNESS = r'''
const wrapperPath = process.argv[2];
function response(url, body, status, finalUrl) {
  return {
    ok: status >= 200 && status < 300,
    status: status,
    url: finalUrl || url,
    headers: {get: function(name){return name.toLowerCase() === "content-type" ? "text/html" : null;}},
    text: async function(){return body;},
  };
}
const tbox = '<html><script>window.__DATA__=' + String.raw`{"state":"ready","links":["https:\/\/ddl2.cloudserver-7.workers.dev\/media\/TheMatrix.mp4"]}` + ';</script><a href="https://star.server-7.workers.dev/dead">dead</a><a href="https://pixeldrain.dev/u/negn6f">pixel</a></html>';
const routes = {
  "https://movieshunt.run/?s=The%20Matrix": response("https://movieshunt.run/?s=The%20Matrix", '<h2 class="entry-title"><a href="https://movieshunt.cam/the-matrix-1999/">The Matrix (1999)</a></h2>', 200),
  "https://movieshunt.cam/the-matrix-1999/": response("https://movieshunt.cam/the-matrix-1999/", '<html><a href="https://www.imdb.com/title/tt0133093/">IMDb</a><h1>The Matrix</h1><p>1999</p><a href="https://abhilinks.site/archives/9166/">Download</a></html>', 200),
  "https://abhilinks.site/archives/9166/": response("https://abhilinks.site/archives/9166/", '<a href="https://hubcloud.mov/drive/abc123">1080p 2GB HubCloud</a>', 200),
  "https://hubcloud.mov/drive/abc123": response("https://hubcloud.mov/drive/abc123", '<a href="https://gamerxyt.com/hubcloud.php?host=hubcloud&id=x&token=y">Continue</a>', 200),
  "https://gamerxyt.com/hubcloud.php?host=hubcloud&id=x&token=y": response("https://gamerxyt.com/hubcloud.php?host=hubcloud&id=x&token=y", '<a href="https://pixeldrain.dev/u/negn6f">pixel</a><a href="https://hubcloud.mov/drive/zd/xyz">final</a>', 200),
  "https://hubcloud.mov/drive/zd/xyz": response("https://hubcloud.mov/drive/zd/xyz", tbox, 200),
};
const seen = [];
globalThis.fetch = async function(url) {
  const key = String(url);
  seen.push(key);
  if (routes[key]) return routes[key];
  return response(key, "", 404);
};
require(wrapperPath);
(async function(){
  const rows = await globalThis.__niakvioProviderRuntimeResolverV1.resolve([
    {tmdbId: "603", mediaType: "movie", tmdbMetadata: {title: "The Matrix", release_date: "1999-03-31", external_ids: {imdb_id: "tt0133093"}}}
  ]);
  console.log(JSON.stringify(rows));
  if (!Array.isArray(rows) || !rows.length) process.exit(2);
  if (!rows.some(function(row){return String(row.url).includes("ddl2.cloudserver-7.workers.dev/media/TheMatrix.mp4");})) process.exit(3);
  if (rows.some(function(row){return String(row.url).includes("star.server-7.workers.dev") || String(row.url).includes("pixeldrain.dev/u/");})) process.exit(4);
  if (!rows.every(function(row){return row.niakvioIdentityImdbId === "tt0133093" && row.niakvioIdentityTmdbId === "603";})) process.exit(5);
})().catch(function(error){console.error(error);process.exit(1);});
'''

with tempfile.TemporaryDirectory() as folder:
    wrapper = Path(folder) / "movieshunt.cjs"
    wrapper.write_text(mod.apply("module.exports={};\n", {"base": "https://movieshunt.run"}), encoding="utf-8")
    harness = Path(folder) / "harness.cjs"
    harness.write_text(HARNESS, encoding="utf-8")
    completed = subprocess.run(
        ["node", str(harness), str(wrapper)],
        capture_output=True, text=True, timeout=30,
    )
    assert completed.returncode == 0, (completed.returncode, completed.stdout, completed.stderr)
    rows = json.loads(completed.stdout.strip().splitlines()[-1])
    assert rows and all(row["provider"] == "movieshunt" for row in rows), rows

assert '"candidateOnly": False' in source
assert '"candidateOnly": True' not in source
v1 = (ROOT / "scripts" / "provider_patches" / "movieshunt_runtime_v1.py").read_text(encoding="utf-8")
assert "mhJsonLinks" not in v1, "historical V1 must remain unchanged"
assert "scripts/provider_patches/movieshunt_runtime_v2.py" in json.loads(
    (ROOT / "provider-overrides.json").read_text(encoding="utf-8")
)["provider_patches"]["movieshunt"]["provider_lego_scripts"]

print("MoviesHunt JSON/TBOX runtime fixture passed")
