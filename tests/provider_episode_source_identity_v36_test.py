#!/usr/bin/env python3
from __future__ import annotations

import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import provider_base_store as base_store

provider_base_path = ROOT / "scripts" / "provider_base_store.py"
before = provider_base_path.read_bytes()
subprocess.run([sys.executable, "scripts/upgrade_provider_episode_source_identity_v36.py"], cwd=ROOT, check=True)
after_first = provider_base_path.read_bytes()
assert after_first == before, "committed ProviderBase must already be at the V36 fixed point"
subprocess.run([sys.executable, "scripts/upgrade_provider_episode_source_identity_v36.py"], cwd=ROOT, check=True)
assert provider_base_path.read_bytes() == after_first, "V36 migration must be byte-idempotent"

model = base_store.build_provider_data_model(
    "episode-v36-demo",
    {
        "id": "episode-v36-demo",
        "name": "Episode V36 Demo",
        "supportedTypes": ["anime", "tv"],
    },
    known_site="https://provider.example",
    provider_model={
        "strategy": "mixed_embed_resolver",
        "knownSite": "https://provider.example",
        "officialSite": "https://provider.example",
        "origins": ["https://provider.example"],
        "observedUrls": ["https://provider.example"],
        "routes": ["/?s={query}"],
        "identityInput": {
            "mode": "catalog_search",
            "requiresTmdbBeforeRun": True,
            "requiredFields": ["title", "mediaType"],
        },
        "strictHtmlIdentity": False,
    },
)
base = base_store.build_clean_provider_seed("episode-v36-demo")
bundle = base_store.compose_provider_bundle("episode-v36-demo", base, model)

runner = r'''
const provider = require(process.argv[2]);
const calls = [];
function headers(type) {
  return { get: (key) => String(key).toLowerCase() === "content-type" ? type : "" };
}
function response(url, body, type="text/html") {
  return { ok:true, status:200, url, headers:headers(type), text:async()=>body, json:async()=>({}) };
}
global.__nuvioCoreGetTmdbDataV1 = async () => ({
  state:"ok",
  metadata:{
    name:"Jujutsu Kaisen",
    original_name:"Jujutsu Kaisen",
    first_air_date:"2020-10-03",
    alternative_titles:{results:[]},
    external_ids:{imdb_id:"tt12343534"}
  }
});
global.fetch = async (url) => {
  const u = String(url);
  calls.push(u);
  if (u.startsWith("https://provider.example/?s=")) {
    return response(u, '<a href="https://provider.example/anime/jujutsu-kaisen">Jujutsu Kaisen</a>');
  }
  if (u === "https://provider.example/anime/jujutsu-kaisen") {
    return response(u,
      '<html><head><title>Jujutsu Kaisen</title></head><body>'
      + '<h1>Jujutsu Kaisen</h1>'
      + '<a href="/anime/jujutsu-kaisen-01-vostfr">Episode 1 VOSTFR</a>'
      + '</body></html>');
  }
  if (u === "https://provider.example/anime/jujutsu-kaisen-01-vostfr") {
    return response(u, '<video src="https://media.example/master.m3u8"></video>');
  }
  throw new Error("unexpected fetch " + u);
};

(async () => {
  const ok = await provider.getStreams("95479", "anime", 1, 1);
  if (!ok.length) throw new Error("exact episode hop produced no stream: " + JSON.stringify(calls));
  for (const row of ok) {
    if (row.niakvioIdentityAuthority !== "provider-source-coordinate-v1")
      throw new Error("managed source authority missing: " + JSON.stringify(row));
    if (row.niakvioIdentitySourceTitle !== "Jujutsu Kaisen")
      throw new Error("provider-owned source title missing: " + JSON.stringify(row));
    if (row.niakvioIdentityMediaType !== "anime"
        || row.niakvioIdentitySeason !== 1
        || row.niakvioIdentityEpisode !== 1
        || row.niakvioPresentationOnly !== true)
      throw new Error("episode coordinate mismatch: " + JSON.stringify(row));
  }

  calls.length = 0;
  const wrong = await provider.getStreams("95479", "anime", 1, 2);
  if (wrong.some(row => row && row.niakvioIdentityAuthority === "provider-source-coordinate-v1"))
    throw new Error("wrong episode gained source-coordinate authority: " + JSON.stringify(wrong));
  if (wrong.length)
    throw new Error("episode-table fail-closed regressed; E2 returned streams: " + JSON.stringify(wrong));

  console.log("PROVIDER_EPISODE_SOURCE_IDENTITY_V36_RUNTIME_OK rows=" + ok.length);
})().catch(error => {
  console.error(error && error.stack || error);
  process.exit(1);
});
'''

with tempfile.TemporaryDirectory(prefix="niakvio-episode-identity-v36-") as td:
    root = Path(td)
    provider = root / "provider.js"
    script = root / "test.js"
    provider.write_bytes(bundle)
    script.write_text(runner, encoding="utf-8")
    subprocess.run(["node", str(script), str(provider)], check=True, timeout=30)

source = provider_base_path.read_text(encoding="utf-8")
assert source.count("NIAKVIO_PROVIDER_EPISODE_SOURCE_IDENTITY_V36") == 1
assert "function _spv36ProviderSourceTitle(html, detailUrl, meta) {" in source
assert "function _spv36AttachEpisodeIdentity(rows, sourceTitle, mediaType, season, episode) {" in source
assert 'niakvioIdentityAuthority: "provider-source-coordinate-v1"' in source
assert "niakvioIdentitySourceTitle: meta" not in source
assert source.count("_spv22ResolveEpisodeHop(") == 4
assert source.count(", meta);") >= 3

materializer = (ROOT / "scripts/materialize_provider_base_v3_store.py").read_text(encoding="utf-8")
assert "upgrade_provider_episode_source_identity_v36.py" in materializer
assert '"episode_source_identity": "v36"' in materializer
assert "store.update(desired_store)" in materializer

print("ProviderBase V36 exact episode source-identity contract passed")
