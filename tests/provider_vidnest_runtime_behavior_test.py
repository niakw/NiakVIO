#!/usr/bin/env python3
"""VidNest published runtime behavior contract.

Executes the exact published VidNest runtime block with a deterministic fetch
mock. Covers direct API sources, TV season/episode routing, encrypted payload
decryption, proxy rewriting, server ordering, validation and failure handling.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
FIX_ID = "PROVIDER.VIDNEST.RUNTIME.V1"
BEGIN = f"/* STARTFIX:{FIX_ID} */"
END = f"/* CLOSEFIX:{FIX_ID} */"
MARKER = "NIAKVIO_VIDNEST_RUNTIME_V1"
LEGO_PATH = "scripts/provider_patches/vidnest_runtime_v1.py"

API_BASE = "https://first.vidnest.fun"
PROXY_URL = "https://vidnest.animanga.fun/proxy"
DECRYPT_URL = "https://aesdec.nuvioapp.space/decrypt"
PASSPHRASE = "A7kP9mQeXU2BWcD4fRZV+Sg8yN0/M5tLbC1HJQwYe6o="
SERVERS = ["hollymoviehd", "primesrc", "ophim", "flixhq", "vidlink", "rogflix"]
PLAYBACK_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/137 Safari/537.36"

manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
manifest_rows = {
    str(row.get("id") or "").strip().casefold(): row
    for row in manifest.get("scrapers") or []
    if isinstance(row, dict)
}
overrides = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))
patch = (overrides.get("provider_patches") or {}).get("vidnest") or {}
assert patch.get("provider_lego_scripts") == [LEGO_PATH], patch.get("provider_lego_scripts")
options = (patch.get("provider_lego_options") or {}).get(LEGO_PATH) or {}
assert options.get("api_base") == API_BASE, options.get("api_base")
assert options.get("proxy_url") == PROXY_URL, options.get("proxy_url")
assert options.get("decrypt_url") == DECRYPT_URL, options.get("decrypt_url")
assert options.get("servers") == SERVERS, options.get("servers")

entry = manifest_rows.get("vidnest")
assert isinstance(entry, dict), "vidnest manifest row missing"
relative = str(entry.get("filename") or "")
assert relative.startswith("providers/"), relative
bundle_path = ROOT / relative
assert bundle_path.is_file(), bundle_path
bundle = bundle_path.read_text(encoding="utf-8")
assert bundle.count(BEGIN) == 1 and bundle.count(END) == 1, "vidnest runtime block cardinality"
block = bundle[bundle.index(BEGIN):bundle.index(END) + len(END)]
for token in (MARKER, "__niakvioVidnestRuntimeV1", "getStreams", "apiBase", "proxyUrl", "decryptUrl"):
    assert token in block, token
for token in (API_BASE, PROXY_URL, DECRYPT_URL, PASSPHRASE, "Vidnest "):
    assert token in block, token
for server in SERVERS:
    assert f'"{server}"' in block, server


def response(status: int = 200, body: str = "", content_type: str = "application/json") -> dict:
    return {"status": status, "body": body, "contentType": content_type}


def json_response(value: object) -> dict:
    return response(200, json.dumps(value, ensure_ascii=False), "application/json")


def api(server: str, media_type: str, tmdb_id: str, suffix: str = "") -> str:
    url = f"{API_BASE}/{server}/{media_type}/{tmdb_id}{suffix}"
    if server == "flixhq":
        url += "?server=upcloud"
    return url


MOVIE_ARGS = [
    {
        "tmdbId": "27205",
        "mediaType": "movie",
        "tmdbMetadata": {
            "title": "Inception",
            "release_date": "2010-07-16",
            "imdbId": "tt1375666",
        },
    }
]
TV_ARGS = [
    {
        "tmdbId": "46296",
        "mediaType": "tv",
        "season": 0,
        "episode": 2,
        "tmdbMetadata": {
            "title": "Spartacus: Gods of the Arena",
            "first_air_date": "2011-01-21",
        },
    }
]

ROUTES_MOVIE = {
    f"GET {api('hollymoviehd', 'movie', '27205')}": json_response(
        {
            "sources": [
                {
                    "file": "https://flashstream.cc/embed/abc",
                    "quality": "1080p",
                    "language": "en",
                },
                {
                    "url": "https://cdn.example/inception.mp4",
                    "quality": "720p",
                    "language": "en",
                },
            ]
        }
    ),
    f"GET {api('primesrc', 'movie', '27205')}": json_response(
        {
            "streams": [
                {
                    "src": "https://rogflix.example/embed/p1",
                    "quality": "1080p",
                    "language": "fr",
                }
            ]
        }
    ),
    f"GET {api('ophim', 'movie', '27205')}": json_response(
        {"url": "https://cdn.example/ophim.mp4", "quality": "480p"}
    ),
    f"GET {api('flixhq', 'movie', '27205')}": response(404, "{}"),
    f"GET {api('vidlink', 'movie', '27205')}": json_response(
        {"url": "https://cdn.example/inception.mp4", "quality": "720p"}
    ),
    f"GET {api('rogflix', 'movie', '27205')}": response(404, "{}"),
}

ROUTES_TV = {
    f"GET {api('hollymoviehd', 'tv', '46296', '/0/2')}": json_response(
        {"encrypted": True, "data": "cipher-s00e02"}
    ),
    f"POST {DECRYPT_URL}": json_response(
        {
            "decrypted": json.dumps(
                {
                    "sources": [
                        {
                            "url": "https://cdn.example/spartacus-s00e02.m3u8",
                            "quality": "1080p",
                            "language": "en",
                        }
                    ]
                }
            )
        }
    ),
    f"GET {api('primesrc', 'tv', '46296', '/0/2')}": response(404, "{}"),
    f"GET {api('ophim', 'tv', '46296', '/0/2')}": response(404, "{}"),
    f"GET {api('flixhq', 'tv', '46296', '/0/2')}": response(404, "{}"),
    f"GET {api('vidlink', 'tv', '46296', '/0/2')}": response(404, "{}"),
    f"GET {api('rogflix', 'tv', '46296', '/0/2')}": response(404, "{}"),
}

ROUTES_DECRYPT_FAILURE = {
    f"GET {api('hollymoviehd', 'tv', '46296', '/1/1')}": json_response(
        {"encrypted": True, "data": "bad-cipher"}
    ),
    f"POST {DECRYPT_URL}": json_response({"error": True}),
}

SCENARIOS = {
    "movie_sources": {"args": MOVIE_ARGS, "routes": ROUTES_MOVIE},
    "tv_encrypted": {"args": TV_ARGS, "routes": ROUTES_TV},
    "invalid_id": {
        "args": [{"tmdbId": "not-a-number", "mediaType": "movie"}],
        "routes": {},
    },
    "invalid_tv_episode": {
        "args": [
            {
                "tmdbId": "46296",
                "mediaType": "tv",
                "season": -1,
                "episode": 2,
                "tmdbMetadata": {"title": "Spartacus: Gods of the Arena"},
            }
        ],
        "routes": {},
    },
    "decrypt_failure": {
        "args": [
            {
                "tmdbId": "46296",
                "mediaType": "tv",
                "season": 1,
                "episode": 1,
                "tmdbMetadata": {"title": "Spartacus: Blood and Sand"},
            }
        ],
        "routes": ROUTES_DECRYPT_FAILURE,
    },
}

HARNESS_PREFIX = r'''
"use strict";
const scenarioSet = __SCENARIOS__;
let current = null;
let fetchTrace = [];
function makeResponse(url, spec) {
  const status = Number(spec && spec.status != null ? spec.status : 200);
  const body = String(spec && spec.body != null ? spec.body : "");
  return {
    ok: status >= 200 && status < 300,
    status: status,
    url: url,
    headers: {get: function(name){
      const key = String(name || "").toLowerCase();
      if (key === "content-type") return (spec && spec.contentType) || "application/json";
      return null;
    }},
    text: async function(){ return body; },
    json: async function(){ return JSON.parse(body); },
  };
}
globalThis.fetch = async function(url, options) {
  const target = String(url);
  const method = String((options && options.method) || "GET").toUpperCase();
  const body = options && options.body != null ? String(options.body) : "";
  const headers = (options && options.headers) || {};
  fetchTrace.push({method: method, url: target, body: body, headers: headers});
  const routes = (current && current.routes) || {};
  const spec = routes[method + " " + target];
  if (spec) return makeResponse(target, spec);
  return makeResponse(target, {status: 404, body: ""});
};
module.exports.getStreams = async function(){ return []; };
globalThis.getStreams = async function(){ return []; };
'''

HARNESS_SUFFIX = r'''
(async function(){
  const getStreams = globalThis.getStreams;
  if (typeof getStreams !== "function" || !getStreams.__niakvioVidnestRuntimeV1) {
    throw new Error("published VidNest runtime hook missing");
  }
  const output = {};
  for (const name of Object.keys(scenarioSet)) {
    current = scenarioSet[name];
    fetchTrace = [];
    const rows = await getStreams(...scenarioSet[name].args);
    output[name] = {rows: rows, trace: fetchTrace};
  }
  console.log(JSON.stringify(output));
})().catch(function(error){
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
'''

script = (
    HARNESS_PREFIX.replace("__SCENARIOS__", json.dumps(SCENARIOS, ensure_ascii=False))
    + "\n"
    + block
    + "\n"
    + HARNESS_SUFFIX
)

with tempfile.TemporaryDirectory() as folder:
    probe = Path(folder) / "vidnest_runtime_probe.cjs"
    probe.write_text(script, encoding="utf-8")
    completed = subprocess.run(
        ["node", str(probe)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
assert completed.returncode == 0, (completed.returncode, completed.stdout, completed.stderr)
result = json.loads(completed.stdout.strip().splitlines()[-1])


def decode_proxy(url: str) -> tuple[str, dict]:
    parsed = urlparse(url)
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == PROXY_URL, url
    query = parse_qs(parsed.query)
    assert set(query) == {"url", "headers"}, query
    return query["url"][0], json.loads(query["headers"][0])


movie = result["movie_sources"]
rows = movie["rows"]
assert len(rows) == 4, rows
assert [row["name"] for row in rows] == [
    "Vidnest hollymoviehd",
    "Vidnest hollymoviehd",
    "Vidnest primesrc",
    "Vidnest ophim",
], [row["name"] for row in rows]
assert all(row["provider"] == "vidnest" for row in rows), rows
assert all(row["title"] == "Inception (2010)" for row in rows), [row["title"] for row in rows]

flash, cdn, proxy_rogflix, ophim = rows
assert flash["quality"] == "1080p" and flash["language"] == "en", flash
inner_url, inner_headers = decode_proxy(flash["url"])
assert inner_url == "https://flashstream.cc/embed/abc", inner_url
assert inner_headers["origin"] == "https://flashstream.cc", inner_headers
assert inner_headers["referer"] == "https://flashstream.cc/", inner_headers
assert inner_headers["user-agent"] == PLAYBACK_UA, inner_headers
assert cdn["url"] == "https://cdn.example/inception.mp4", cdn
assert cdn["quality"] == "720p" and cdn["language"] == "en", cdn
inner_url, inner_headers = decode_proxy(proxy_rogflix["url"])
assert inner_url == "https://rogflix.example/embed/p1", inner_url
assert inner_headers["origin"] == "https://flashstream.cc", inner_headers
assert proxy_rogflix["language"] == "fr", proxy_rogflix
assert ophim["url"] == "https://cdn.example/ophim.mp4", ophim
assert ophim["quality"] == "auto" and ophim["language"] == "", ophim

movie_fetch = movie["trace"]
assert [entry["url"] for entry in movie_fetch] == [
    api("hollymoviehd", "movie", "27205"),
    api("primesrc", "movie", "27205"),
    api("ophim", "movie", "27205"),
    api("flixhq", "movie", "27205"),
    api("vidlink", "movie", "27205"),
    api("rogflix", "movie", "27205"),
], [entry["url"] for entry in movie_fetch]
assert all(entry["method"] == "GET" for entry in movie_fetch), movie_fetch
assert all(entry["headers"]["Origin"] == "https://vidnest.fun" for entry in movie_fetch), movie_fetch
assert all(entry["headers"]["Referer"] == "https://vidnest.fun/" for entry in movie_fetch), movie_fetch
assert "?server=upcloud" in movie_fetch[3]["url"], movie_fetch[3]

tv = result["tv_encrypted"]
assert len(tv["rows"]) == 1, tv["rows"]
tv_row = tv["rows"][0]
assert tv_row["url"] == "https://cdn.example/spartacus-s00e02.m3u8", tv_row
assert tv_row["name"] == "Vidnest hollymoviehd", tv_row
assert tv_row["title"] == "Spartacus: Gods of the Arena S0E2", tv_row
assert tv_row["quality"] == "1080p" and tv_row["language"] == "en", tv_row
tv_fetch = tv["trace"]
assert tv_fetch[0]["url"] == api("hollymoviehd", "tv", "46296", "/0/2"), tv_fetch
decrypt_posts = [entry for entry in tv_fetch if entry["url"] == DECRYPT_URL]
assert len(decrypt_posts) == 1 and decrypt_posts[0]["method"] == "POST", tv_fetch
decrypt_body = json.loads(decrypt_posts[0]["body"])
assert decrypt_body == {"encryptedData": "cipher-s00e02", "passphrase": PASSPHRASE}, decrypt_body
flixhq_entries = [entry for entry in tv_fetch if "/flixhq/" in entry["url"]]
assert len(flixhq_entries) == 1 and "?server=upcloud" in flixhq_entries[0]["url"], flixhq_entries

assert result["invalid_id"]["rows"] == [], result["invalid_id"]
assert result["invalid_id"]["trace"] == [], result["invalid_id"]
assert result["invalid_tv_episode"]["rows"] == [], result["invalid_tv_episode"]
assert result["invalid_tv_episode"]["trace"] == [], result["invalid_tv_episode"]
failure = result["decrypt_failure"]
assert failure["rows"] == [], failure["rows"]
failure_posts = [entry for entry in failure["trace"] if entry["url"] == DECRYPT_URL]
assert len(failure_posts) == 1 and failure_posts[0]["method"] == "POST", failure["trace"]

print(
    "VidNest runtime behavior contract passed "
    f"bundle={bundle_path} cases={len(result)}"
)
