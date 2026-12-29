#!/usr/bin/env python3
"""VidNest published runtime behavior contract.

Executes the exact published VidNest runtime block with a deterministic fetch
mock. Covers the proxied API sources, TV season/episode routing, AES-GCM v2
payload decryption, legacy decrypt fallback, server ordering, deduplication,
validation and failure handling.
"""
from __future__ import annotations

import json
import os
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import parse_qs, urlparse, urlencode, urlunparse

ROOT = Path(__file__).resolve().parents[1]
FIX_ID = "PROVIDER.VIDNEST.RUNTIME.V1"
BEGIN = f"/* STARTFIX:{FIX_ID} */"
END = f"/* CLOSEFIX:{FIX_ID} */"
MARKER = "NIAKVIO_VIDNEST_RUNTIME_V1"
LEGO_PATH = "scripts/provider_patches/vidnest_runtime_v1.py"

API_BASE = "https://promox.vidnest.fun"
FETCH_PROXY = "https://megacloud.animanga.fun/fetch"
HLS_PROXY = "https://megacloud.animanga.fun/proxy"
DECRYPT_URL = "https://aesdec.nuvioapp.space/decrypt"
PASSPHRASE = "A7kP9mQeXU2BWcD4fRZV+Sg8yN0/M5tLbC1HJQwYe6o="
SECRET = "K3p8vQ2mX9rL5wZ0fN7bG1sH4tJ6dC9_y8S3wM1nQ5pL2"
SERVERS = ["flixhq", "primesrc", "yflix"]
PLAYBACK_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"
)
REFERER = "https://vidnest.fun/"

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
assert options.get("fetch_proxy") == FETCH_PROXY, options.get("fetch_proxy")
assert options.get("hls_proxy") == HLS_PROXY, options.get("hls_proxy")
assert options.get("secret") == SECRET, options.get("secret")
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
for token in (
    MARKER,
    "__niakvioVidnestRuntimeV1",
    "getStreams",
    "apiBase",
    "fetchProxy",
    "decryptV2",
    API_BASE,
    FETCH_PROXY,
    HLS_PROXY,
    DECRYPT_URL,
    SECRET,
    PASSPHRASE,
    '"servers":["flixhq","primesrc","yflix"]',
):
    assert token in block, token


def api(server: str, media_type: str, tmdb_id: str, suffix: str = "") -> str:
    query = ""
    if server == "flixhq":
        query = "?server=upcloud"
    return f"{API_BASE}/{server}/{media_type}/{tmdb_id}{suffix}{query}"


MOVIE_ARGS = [
    {
        "tmdbId": "27205",
        "mediaType": "movie",
        "tmdbMetadata": {"title": "Inception", "release_date": "2010-07-16"},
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
LEGACY_TV_ARGS = [
    {
        "tmdbId": "46296",
        "mediaType": "tv",
        "season": 1,
        "episode": 1,
        "tmdbMetadata": {"title": "Spartacus", "first_air_date": "2010-01-22"},
    }
]

ROUTES_MOVIE = {
    api("flixhq", "movie", "27205"): {
        "body": {
            "sources": [
                {
                    "file": "https://cdn.example/flix-1080.mp4",
                    "quality": "1080p",
                    "language": "en",
                },
                {
                    "url": "https://cdn.example/flix-720.mp4",
                    "quality": "720p",
                    "language": "en",
                },
            ]
        }
    },
    api("primesrc", "movie", "27205"): {
        "body": {
            "streams": [
                {"src": "https://cdn.example/flix-1080.mp4", "quality": "1080p"},
                {
                    "src": "https://cdn.example/prime.m3u8",
                    "quality": "1080p",
                    "language": "fr",
                    "headers": {"Referer": "https://prime.example/"},
                },
            ]
        }
    },
    api("yflix", "movie", "27205"): {
        "body": {
            "url": "https://cdn.example/yflix.mp4",
            "quality": "auto",
            "language": "fr",
        }
    },
}
ROUTES_TV_V2 = {
    api("flixhq", "tv", "46296", "/0/2"): {
        "encryptV2": {
            "sources": [
                {
                    "url": "https://cdn.example/spartacus-s00e02.m3u8",
                    "quality": "1080p",
                    "language": "en",
                }
            ]
        },
        "nonce": "server-nonce-v2",
    },
    api("primesrc", "tv", "46296", "/0/2"): {"status": 404, "body": "{}"},
    api("yflix", "tv", "46296", "/0/2"): {"status": 404, "body": "{}"},
}
ROUTES_LEGACY = {
    api("flixhq", "tv", "46296", "/1/1"): {
        "body": {"encrypted": True, "data": "legacy-cipher"}
    },
    api("primesrc", "tv", "46296", "/1/1"): {"status": 404, "body": "{}"},
    api("yflix", "tv", "46296", "/1/1"): {"status": 404, "body": "{}"},
    f"POST {DECRYPT_URL}": {
        "decrypted": {
            "url": "https://cdn.example/legacy.mp4",
            "quality": "480p",
        }
    },
}
ROUTES_404 = {
    api("flixhq", "movie", "99999"): {"status": 404, "body": "{}"},
    api("primesrc", "movie", "99999"): {"status": 404, "body": "{}"},
    api("yflix", "movie", "99999"): {"status": 404, "body": "{}"},
}

SCENARIOS = {
    "movie_plain": {"args": MOVIE_ARGS, "routes": ROUTES_MOVIE},
    "tv_v2": {"args": TV_ARGS, "routes": ROUTES_TV_V2},
    "legacy_encrypted": {"args": LEGACY_TV_ARGS, "routes": ROUTES_LEGACY},
    "invalid_id": {
        "args": [{"tmdbId": "not-a-number", "mediaType": "movie"}],
        "routes": {},
    },
    "invalid_tv_season": {
        "args": [{"tmdbId": "46296", "mediaType": "tv", "season": -1, "episode": 2}],
        "routes": {},
    },
    "invalid_tv_episode": {
        "args": [{"tmdbId": "46296", "mediaType": "tv", "season": 1, "episode": 0}],
        "routes": {},
    },
    "failure_404": {
        "args": [
            {
                "tmdbId": "99999",
                "mediaType": "movie",
                "tmdbMetadata": {"title": "Missing Movie"},
            }
        ],
        "routes": ROUTES_404,
    },
}

HARNESS_PREFIX = r'''
"use strict";
const scenarioSet = __SCENARIOS__;
const proxyUrl = __FETCH_PROXY__;
const decryptUrl = __DECRYPT_URL__;
const secret = process.env.NIAKVIO_VIDNEST_TEST_SECRET || "";
let current = null;
let fetchTrace = [];
function b64url(bytes) {
  let bin = "";
  for (let i = 0; i < bytes.length; i++) bin += String.fromCharCode(bytes[i]);
  return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/g, "");
}
async function encryptV2(payload, nonceText) {
  const material = new TextEncoder().encode(nonceText + "|" + secret);
  const hash = await crypto.subtle.digest("SHA-256", material);
  const key = await crypto.subtle.importKey("raw", hash, "AES-GCM", false, ["encrypt"]);
  const iv = new Uint8Array(12);
  crypto.getRandomValues(iv);
  const cipher = new Uint8Array(await crypto.subtle.encrypt(
    {name: "AES-GCM", iv: iv},
    key,
    new TextEncoder().encode(JSON.stringify(payload)),
  ));
  const combined = new Uint8Array(iv.length + cipher.length);
  combined.set(iv);
  combined.set(cipher, iv.length);
  return {d: b64url(combined), n: nonceText};
}
function makeResponse(url, spec) {
  const status = Number(spec && spec.status != null ? spec.status : 200);
  const body = String(spec && spec.body != null ? spec.body : "");
  return {
    ok: status >= 200 && status < 300,
    status: status,
    url: url,
    headers: {get: function(name){
      const key = String(name || "").toLowerCase();
      if (key === "content-type") return "application/json";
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
  const routes = (current && current.routes) || {};
  if (method === "POST" && target === decryptUrl) {
    fetchTrace.push({method: method, url: target, body: body, headers: headers});
    const spec = routes["POST " + decryptUrl];
    if (spec && spec.decrypted) {
      return makeResponse(target, {status: 200, body: JSON.stringify({decrypted: JSON.stringify(spec.decrypted)})});
    }
    return makeResponse(target, {status: 404, body: "{}"});
  }
  const parsed = new URL(target);
  if (parsed.origin + parsed.pathname !== proxyUrl) {
    return makeResponse(target, {status: 404, body: ""});
  }
  const inner = parsed.searchParams.get("url") || "";
  const innerUrl = new URL(inner);
  const nonce = innerUrl.searchParams.get("_n") || "";
  innerUrl.searchParams.delete("_n");
  const normalized = innerUrl.toString();
  fetchTrace.push({
    method: method,
    url: target,
    inner: normalized,
    nonce: nonce,
    ref: parsed.searchParams.get("ref") || "",
    headers: headers,
  });
  const spec = routes[normalized] || routes[inner];
  if (!spec) return makeResponse(target, {status: 404, body: "{}"});
  if (spec.encryptV2) {
    const encrypted = await encryptV2(spec.encryptV2, String(spec.nonce || "server-nonce-v2"));
    return makeResponse(target, {status: 200, body: JSON.stringify(encrypted)});
  }
  if (spec.body && typeof spec.body === "object") {
    return makeResponse(target, {status: spec.status || 200, body: JSON.stringify(spec.body)});
  }
  return makeResponse(target, spec);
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
    .replace("__FETCH_PROXY__", json.dumps(FETCH_PROXY))
    .replace("__DECRYPT_URL__", json.dumps(DECRYPT_URL))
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
        env={**os.environ, "NIAKVIO_VIDNEST_TEST_SECRET": SECRET},
    )
assert completed.returncode == 0, (completed.returncode, completed.stdout, completed.stderr)
result = json.loads(completed.stdout.strip().splitlines()[-1])


def proxy_request(url: str) -> dict:
    parsed = urlparse(url)
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == FETCH_PROXY, url
    query = parse_qs(parsed.query)
    assert set(query) == {"url", "ref"}, query
    return {"url": query["url"][0], "ref": query["ref"][0]}


movie = result["movie_plain"]
rows = movie["rows"]
assert len(rows) == 4, rows
assert [row["name"] for row in rows] == [
    "Vidnest FlixHQ",
    "Vidnest FlixHQ",
    "Vidnest PrimeSrc",
    "Vidnest Yflix",
], [row["name"] for row in rows]
assert all(row["provider"] == "vidnest" for row in rows), rows
assert all(row["title"] == "Inception (2010)" for row in rows), [row["title"] for row in rows]
flix_1080, flix_720, prime, yflix = rows
assert flix_1080["url"] == "https://cdn.example/flix-1080.mp4", flix_1080
assert flix_1080["quality"] == "1080p" and flix_1080["language"] == "en", flix_1080
assert flix_720["url"] == "https://cdn.example/flix-720.mp4", flix_720
assert flix_720["quality"] == "720p" and flix_720["language"] == "en", flix_720
assert prime["url"] == "https://cdn.example/prime.m3u8", prime
assert prime["quality"] == "1080p" and prime["language"] == "fr", prime
assert prime.get("headers") == {"Referer": "https://prime.example/"}, prime
assert yflix["url"] == "https://cdn.example/yflix.mp4", yflix
assert yflix["quality"] == "auto" and yflix["language"] == "", yflix

movie_trace = movie["trace"]
assert len(movie_trace) == 3, movie_trace
assert [entry["inner"] for entry in movie_trace] == [
    api("flixhq", "movie", "27205"),
    api("primesrc", "movie", "27205"),
    api("yflix", "movie", "27205"),
], [entry["inner"] for entry in movie_trace]
assert all(entry["method"] == "GET" for entry in movie_trace), movie_trace
assert all(entry["headers"].get("Origin") == "https://vidnest.fun" for entry in movie_trace), movie_trace
assert all(entry["headers"].get("Referer") == REFERER for entry in movie_trace), movie_trace
assert all(entry["headers"].get("User-Agent") == PLAYBACK_UA for entry in movie_trace), movie_trace
assert all(entry["nonce"] and len(entry["nonce"]) >= 16 for entry in movie_trace), movie_trace
assert len({entry["nonce"] for entry in movie_trace}) == 3, movie_trace
for entry in movie_trace:
    request = proxy_request(entry["url"])
    assert request["ref"] == REFERER, request
    assert request["url"].startswith(API_BASE + "/"), request

tv = result["tv_v2"]
assert len(tv["rows"]) == 1, tv["rows"]
tv_row = tv["rows"][0]
assert tv_row["url"] == "https://cdn.example/spartacus-s00e02.m3u8", tv_row
assert tv_row["name"] == "Vidnest FlixHQ", tv_row
assert tv_row["title"] == "Spartacus: Gods of the Arena S0E2", tv_row
assert tv_row["quality"] == "1080p" and tv_row["language"] == "en", tv_row
assert tv["trace"][0]["inner"] == api("flixhq", "tv", "46296", "/0/2"), tv["trace"][0]
assert len(tv["trace"]) == 3, tv["trace"]

legacy = result["legacy_encrypted"]
assert len(legacy["rows"]) == 1, legacy["rows"]
legacy_row = legacy["rows"][0]
assert legacy_row["url"] == "https://cdn.example/legacy.mp4", legacy_row
assert legacy_row["name"] == "Vidnest FlixHQ", legacy_row
assert legacy_row["title"] == "Spartacus S1E1", legacy_row
assert legacy_row["quality"] == "480p", legacy_row
decrypt_posts = [entry for entry in legacy["trace"] if entry["url"] == DECRYPT_URL]
assert len(decrypt_posts) == 1 and decrypt_posts[0]["method"] == "POST", legacy["trace"]
decrypt_body = json.loads(decrypt_posts[0]["body"])
assert decrypt_body == {"encryptedData": "legacy-cipher", "passphrase": PASSPHRASE}, decrypt_body

assert result["invalid_id"]["rows"] == [] and result["invalid_id"]["trace"] == [], result["invalid_id"]
assert result["invalid_tv_season"]["rows"] == [] and result["invalid_tv_season"]["trace"] == [], result["invalid_tv_season"]
assert result["invalid_tv_episode"]["rows"] == [] and result["invalid_tv_episode"]["trace"] == [], result["invalid_tv_episode"]
failure = result["failure_404"]
assert failure["rows"] == [], failure["rows"]
assert len(failure["trace"]) == 3, failure["trace"]

print(
    "VidNest runtime behavior contract passed "
    f"bundle={bundle_path} cases={len(result)}"
)
