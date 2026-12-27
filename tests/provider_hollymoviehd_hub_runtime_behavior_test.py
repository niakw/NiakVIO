#!/usr/bin/env python3
"""HollyMovieHD shared hub runtime contract (published bundle block).

Executes the exact published shared runtime block from the active YESHD,
NMovies and HollyMovieHD bundles with a deterministic fetch/crawler mock.
The three providers share the same WordPress/AJAX runtime but have distinct
mirror orders, names and provider ids. Cases cover direct season-0 episodes,
series fallback, movies, mirror fallback, all-mirrors-blocked, wrong TMDB
identity and wrong IMDb identity rejection.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
FIX_ID = "PROVIDER.GENERIC.HOLLYMOVIEHD_HUB.RUNTIME.V1"
BEGIN = f"/* STARTFIX:{FIX_ID} */"
END = f"/* CLOSEFIX:{FIX_ID} */"
MARKER = "NIAKVIO_HOLLYMOVIEHD_HUB_RUNTIME_V1"
LEGO_PATH = "scripts/provider_patches/hollymoviehd_hub_runtime_v1.py"

EXPECTED = {
    "yeshd": {
        "name": "YESHD",
        "bases": [
            "https://yeshd.net",
            "https://nmovies.cc",
            "https://hollymoviehd.cc",
            "https://novamovie.net",
        ],
    },
    "nmovies": {
        "name": "NMovies",
        "bases": [
            "https://nmovies.cc",
            "https://yeshd.net",
            "https://hollymoviehd.cc",
            "https://novamovie.net",
        ],
    },
    "hollymoviehd": {
        "name": "HollyMovieHD",
        "bases": [
            "https://hollymoviehd.cc",
            "https://yeshd.net",
            "https://novamovie.net",
            "https://nmovies.cc",
        ],
    },
}

source = (ROOT / LEGO_PATH).read_text(encoding="utf-8")
for token in (
    f'MANAGED_FIX_ID = "{FIX_ID}"',
    "GENERIC_REUSABLE = True",
    '"seasonZeroSupported": True',
    '"runtimeFamily": "hollymoviehd-shared-wordpress-ajax-hub-v1"',
):
    assert token in source, token

manifest = json.loads((ROOT / "manifest.json").read_text(encoding="utf-8"))
manifest_rows = {
    str(row.get("id") or "").strip().casefold(): row
    for row in manifest.get("scrapers") or []
    if isinstance(row, dict)
}
overrides = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))
patches = overrides["provider_patches"]


def extract_published_block(provider_id: str) -> tuple[str, str]:
    row = manifest_rows.get(provider_id)
    assert isinstance(row, dict), provider_id
    relative = str(row.get("filename") or "")
    assert relative.startswith("providers/"), (provider_id, relative)
    path = ROOT / relative
    assert path.is_file(), path
    bundle = path.read_text(encoding="utf-8")
    assert bundle.count(BEGIN) == 1 and bundle.count(END) == 1, (provider_id, "managed block cardinality")
    block = bundle[bundle.index(BEGIN):bundle.index(END) + len(END)]
    assert MARKER in block, (provider_id, "runtime marker missing")
    assert "__niakvioProviderRuntimeResolverV1" in block, (provider_id, "resolver hook missing")
    assert "_crawlDirectMedia" in block, (provider_id, "bounded crawler hook missing")
    return path.as_posix(), block


def response(status: int = 200, body: str = "", content_type: str = "text/html") -> dict:
    return {"status": status, "body": body, "contentType": content_type}


def ajax_response(data: dict) -> dict:
    return response(200, json.dumps(data), "application/json")


def episode_html(
    *,
    provider_name: str,
    tmdb_id: str = "46296",
    imdb_id: str = "tt1754196",
    streamkey: str = "key-s00e02",
    nonce: str = "nonce-s00e02",
    title: str = "Spartacus: Gods of the Arena - Season 0 Episode 2",
) -> str:
    return (
        "<!doctype html><html><head>"
        f"<title>{title} - {provider_name}</title>"
        "</head><body>"
        f"<h1>{title}</h1>"
        f'<div class="player" data-streamkey="{streamkey}" '
        f'data-wpnonce="{nonce}" data-tmdbid="{tmdb_id}" data-imdbid="{imdb_id}"></div>'
        "</body></html>"
    )


def movie_html(
    *,
    provider_name: str,
    title: str = "Inception (2010)",
    tmdb_id: str = "27205",
    streamkey: str = "key-inception",
    nonce: str = "nonce-inception",
) -> str:
    return (
        "<!doctype html><html><head>"
        f"<title>{title} - {provider_name}</title>"
        "</head><body>"
        f"<h1>{title}</h1>"
        f'<div class="player" data-streamkey="{streamkey}" '
        f'data-wpnonce="{nonce}" data-tmdbid="{tmdb_id}"></div>'
        "</body></html>"
    )


SPARTACUS_ARGS = [
    {
        "tmdbId": "46296",
        "mediaType": "tv",
        "season": 0,
        "episode": 2,
        "tmdbMetadata": {
            "title": "Spartacus: Gods of the Arena",
            "year": "2011",
            "imdbId": "tt1754196",
        },
    }
]
INCEPTION_ARGS = [
    {
        "tmdbId": "27205",
        "mediaType": "movie",
        "tmdbMetadata": {
            "title": "Inception",
            "year": "2010",
            "release_date": "2010-07-16",
            "imdbId": "tt1375666",
        },
    }
]

GOODSTREAM_EMBED = "https://goodstream.cc/embed/tUOTl8tcNS"
GOODSTREAM_EMBED_TOKEN = "https://goodstream.cc/embed/tUOTl8tcNS?e=test-token"
GOODSTREAM_CSRF = "csrf-s00e02-test"


def build_scenarios(provider_id: str) -> dict:
    name = EXPECTED[provider_id]["name"]
    bases = EXPECTED[provider_id]["bases"]
    primary, secondary = bases[0], bases[1]
    ep_url = f"{primary}/episode/spartacus-gods-of-the-arena-season-0-episode-2"
    series_url = f"{primary}/series/spartacus-gods-of-the-arena-season-0"
    alt_ep_url = f"{primary}/episode/spartacus-arena-season-0-episode-2"
    ajax_url = f"{primary}/wp-admin/admin-ajax.php"
    hydrax_embed = f"{primary}/embed/hydrax-s00e02"
    hydrax_series_embed = f"{primary}/embed/hydrax-series-s00e02"
    secondary_ep_url = f"{secondary}/episode/spartacus-gods-of-the-arena-season-0-episode-2"
    secondary_ajax_url = f"{secondary}/wp-admin/admin-ajax.php"
    ajax_data = {
        "servers_iframe": {
            "streamsvr": GOODSTREAM_EMBED,
            "hydrax": hydrax_embed,
        },
        "mq": [
            {
                "title": "Spartacus S00E02 480p",
                "url": "https://media.example/spartacus-s00e02-480p.mp4",
            }
        ],
    }
    goodstream_embed_html = (
        "<!doctype html><html><body>"
        f'<input type="hiden" id="csrf_token" value="{GOODSTREAM_CSRF}">'
        "</body></html>"
    )
    goodstream_sources = json.dumps(
        {
            "success": True,
            "sources": [
                {
                    "file": "/streamsvr/tUOTl8tcNS/1-50?e=",
                    "label": "LS-25",
                    "type": "hls",
                },
                {
                    "file": "https://goodstream.cc/pl/542I6dc4U71A2d7/0-50?e=",
                    "label": "GS-25",
                    "type": "hls",
                },
            ],
        }
    )
    goodstream_ajax_data = {
        "servers_iframe": {"streamsvr": GOODSTREAM_EMBED_TOKEN},
        "subtitles": [],
        "mq": [
            {
                "keyid": "542I6dc4U71A2d7",
                "title": "Spartacus.Gods.of.the.Arena.Part.2.720p.BluRay.x264-ESub.Hollymoviehd.mp4",
                "subtitles": [],
                "tag": "",
                "servers_iframe": {
                    "streamsvr": GOODSTREAM_EMBED,
                    "hydrax": "https://playhydrax.com/?v=test-s00e02",
                },
            }
        ],
    }
    return {
        "s00e02_direct": {
            "args": SPARTACUS_ARGS,
            "routes": {
                f"GET {ep_url}": response(200, episode_html(provider_name=name)),
                f"POST {ajax_url}": ajax_response(ajax_data),
            },
            "crawler": {
                GOODSTREAM_EMBED: [
                    {
                        "url": "https://cdn.goodstream.example/spartacus-s00e02-720p.mp4",
                        "quality": "720p",
                        "headers": {"X-Crawler": "goodstream"},
                    }
                ],
                hydrax_embed: [
                    {
                        "url": "https://cdn.hydrax.example/spartacus-s00e02-1080p.m3u8",
                        "quality": "1080p",
                    }
                ],
            },
        },
        "s00e02_goodstream_post": {
            "args": SPARTACUS_ARGS,
            "routes": {
                f"GET {ep_url}": response(200, episode_html(provider_name=name)),
                f"POST {ajax_url}": ajax_response(goodstream_ajax_data),
                f"GET {GOODSTREAM_EMBED_TOKEN}": response(
                    200, goodstream_embed_html, content_type="text/html"
                ),
                f"POST {GOODSTREAM_EMBED_TOKEN}": response(
                    200, goodstream_sources, content_type="application/json"
                ),
            },
            "crawler": {},
        },
        "s00e02_series_fallback": {
            "args": SPARTACUS_ARGS,
            "routes": {
                f"GET {ep_url}": response(404, ""),
                f"GET {series_url}": response(
                    200,
                    '<html><body><a href="/episode/spartacus-arena-season-0-episode-2">'
                    "Spartacus: Gods of the Arena S0E2 Missio</a></body></html>",
                ),
                f"GET {alt_ep_url}": response(
                    200,
                    episode_html(
                        provider_name=name,
                        streamkey="key-series",
                        nonce="nonce-series",
                    ),
                ),
                f"POST {ajax_url}": ajax_response(
                    {"servers_iframe": {"hydrax": hydrax_series_embed}}
                ),
            },
            "crawler": {
                hydrax_series_embed: [
                    {
                        "url": "https://cdn.hydrax.example/spartacus-s00e02-1080p.m3u8",
                        "quality": "1080p",
                    }
                ],
            },
        },
        "movie_inception": {
            "args": INCEPTION_ARGS,
            "routes": {
                f"GET {primary}/inception-2010": response(200, movie_html(provider_name=name)),
                f"POST {ajax_url}": ajax_response(
                    {"servers_iframe": {"streamsvr": "https://streamsvr.to/embed/inception"}}
                ),
            },
            "crawler": {
                "https://streamsvr.to/embed/inception": [
                    {
                        "url": "https://cdn.streamsvr.example/inception-1080p.mp4",
                        "quality": "1080p",
                    }
                ],
            },
        },
        "mirrors_fallback": {
            "args": SPARTACUS_ARGS,
            "blockedHosts": [urlparse(primary).hostname],
            "routes": {
                f"GET {secondary_ep_url}": response(
                    200,
                    episode_html(
                        provider_name=name,
                        streamkey="key-mirror",
                        nonce="nonce-mirror",
                    ),
                ),
                f"POST {secondary_ajax_url}": ajax_response(
                    {"servers_iframe": {"hydrax": "https://playhydrax.com/?v=mirror-s00e02"}}
                ),
            },
            "crawler": {
                "https://playhydrax.com/?v=mirror-s00e02": [
                    {
                        "url": "https://cdn.hydrax.example/mirror-s00e02-720p.mp4",
                        "quality": "720p",
                    }
                ],
            },
        },
        "mirrors_all_blocked": {
            "args": SPARTACUS_ARGS,
            "blockedHosts": [urlparse(base).hostname for base in bases],
            "routes": {},
            "crawler": {},
        },
        "wrong_tmdb_identity": {
            "args": SPARTACUS_ARGS,
            "routes": {
                f"GET {ep_url}": response(
                    200,
                    episode_html(provider_name=name, tmdb_id="111111"),
                ),
                f"POST {ajax_url}": ajax_response(ajax_data),
            },
            "crawler": {},
        },
        "wrong_imdb_identity": {
            "args": SPARTACUS_ARGS,
            "routes": {
                f"GET {ep_url}": response(
                    200,
                    episode_html(
                        provider_name=name,
                        tmdb_id="46296",
                        imdb_id="tt000000000",
                    ),
                ),
                f"POST {ajax_url}": ajax_response(ajax_data),
            },
            "crawler": {},
        },
    }


HARNESS_PREFIX = r'''
"use strict";
const scenarioSet = __SCENARIOS__;
let scenarioName = "s00e02_direct";
let current = scenarioSet[scenarioName];
let fetchTrace = [];
let crawlTrace = [];
function makeResponse(url, spec) {
  const status = Number(spec && spec.status != null ? spec.status : 200);
  const body = String(spec && spec.body != null ? spec.body : "");
  return {
    ok: status >= 200 && status < 300,
    status: status,
    url: url,
    headers: {get: function(name){
      const key = String(name || "").toLowerCase();
      if (key === "content-type") return (spec && spec.contentType) || "text/html";
      return null;
    }},
    text: async function(){ return body; },
  };
}
globalThis.fetch = async function(url, options) {
  const target = String(url);
  const method = String((options && options.method) || "GET").toUpperCase();
  const body = options && options.body != null ? String(options.body) : "";
  fetchTrace.push({method: method, url: target, body: body});
  let host = "";
  try { host = new URL(target).hostname.toLowerCase(); } catch (_e) {}
  const blocked = (current.blockedHosts || []).map(function(item){ return String(item).toLowerCase(); });
  if (blocked.indexOf(host) >= 0) {
    return makeResponse(target, {status: 403, body: "<html><title>Just a moment...</title></html>"});
  }
  const routes = current.routes || {};
  const spec = routes[method + " " + target];
  if (spec) return makeResponse(target, spec);
  return makeResponse(target, {status: 404, body: ""});
};
globalThis._crawlDirectMedia = async function(urls, ref, depth) {
  crawlTrace.push({
    urls: Array.from(urls || []).map(String),
    ref: String(ref || ""),
    depth: Number(depth || 0),
  });
  const out = [];
  const crawler = current.crawler || {};
  for (const raw of (urls || [])) {
    const rows = crawler[String(raw)];
    if (!Array.isArray(rows)) continue;
    for (const row of rows) out.push(Object.assign({}, row));
  }
  return out;
};
const _crawlDirectMedia = globalThis._crawlDirectMedia;
'''

HARNESS_SUFFIX = r'''
(async function(){
  const hook = globalThis.__niakvioProviderRuntimeResolverV1;
  if (!hook || hook.provider !== __PROVIDER_ID__) {
    throw new Error("published runtime hook missing: " + JSON.stringify(hook || null));
  }
  const output = {};
  for (const name of Object.keys(scenarioSet)) {
    scenarioName = name;
    current = scenarioSet[name];
    fetchTrace = [];
    crawlTrace = [];
    const rows = await hook.resolve(scenarioSet[name].args);
    output[name] = {rows: rows, trace: fetchTrace, crawler: crawlTrace};
  }
  console.log(JSON.stringify(output));
})().catch(function(error){
  console.error(error && error.stack ? error.stack : String(error));
  process.exit(1);
});
'''


def run_probe(provider_id: str, block: str) -> dict:
    scenarios = build_scenarios(provider_id)
    script = (
        HARNESS_PREFIX.replace("__SCENARIOS__", json.dumps(scenarios, ensure_ascii=False))
        + "\n"
        + block
        + "\n"
        + HARNESS_SUFFIX.replace("__PROVIDER_ID__", json.dumps(provider_id))
    )
    with tempfile.TemporaryDirectory() as folder:
        probe = Path(folder) / f"{provider_id}_hub_probe.cjs"
        probe.write_text(script, encoding="utf-8")
        completed = subprocess.run(
            ["node", str(probe)],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
    assert completed.returncode == 0, (provider_id, completed.returncode, completed.stdout, completed.stderr)
    return json.loads(completed.stdout.strip().splitlines()[-1])


def hosts(trace: list[dict]) -> list[str]:
    return [
        str(row.get("url") or "").split("://", 1)[-1].split("/", 1)[0]
        for row in trace
    ]


def posts(trace: list[dict]) -> list[dict]:
    return [row for row in trace if row.get("method") == "POST"]


for pid, spec in EXPECTED.items():
    name = spec["name"]
    bases = spec["bases"]
    primary, secondary = bases[0], bases[1]
    primary_host = urlparse(primary).hostname
    secondary_host = urlparse(secondary).hostname
    patch = patches.get(pid) or {}
    assert patch.get("provider_lego_scripts") == [LEGO_PATH], (pid, patch.get("provider_lego_scripts"))
    options = (patch.get("provider_lego_options") or {}).get(LEGO_PATH) or {}
    assert options.get("provider") == pid, (pid, options.get("provider"))
    assert options.get("name") == name, (pid, options.get("name"))
    assert options.get("bases") == bases, (pid, options.get("bases"))
    bundle_path, block = extract_published_block(pid)
    assert f'"provider":"{pid}"' in block, (bundle_path, pid)
    assert f'"name":"{name}"' in block, (bundle_path, name)
    for base in bases:
        assert base in block, (bundle_path, base)

    result = run_probe(pid, block)
    ep_url = f"{primary}/episode/spartacus-gods-of-the-arena-season-0-episode-2"
    series_url = f"{primary}/series/spartacus-gods-of-the-arena-season-0"
    alt_ep_url = f"{primary}/episode/spartacus-arena-season-0-episode-2"
    ajax_url = f"{primary}/wp-admin/admin-ajax.php"

    direct = result["s00e02_direct"]
    rows = direct["rows"]
    assert len(rows) == 3, (pid, rows)
    by_url = {row["url"]: row for row in rows}
    assert set(by_url) == {
        "https://cdn.goodstream.example/spartacus-s00e02-720p.mp4",
        "https://cdn.hydrax.example/spartacus-s00e02-1080p.m3u8",
        "https://media.example/spartacus-s00e02-480p.mp4",
    }, (pid, sorted(by_url))
    expected_labels = {
        "https://cdn.goodstream.example/spartacus-s00e02-720p.mp4": "streamsvr",
        "https://cdn.hydrax.example/spartacus-s00e02-1080p.m3u8": "hydrax",
        "https://media.example/spartacus-s00e02-480p.mp4": "mq",
    }
    for row in rows:
        label = expected_labels[row["url"]]
        assert row["provider"] == pid, (pid, row)
        assert row["sourceLabel"] == label, (pid, row)
        assert row["name"] == f"{name} | {label}", (pid, row)
        assert row["season"] == 0 and row["episode"] == 2, (pid, row)
        assert row["title"] == f"{name} | {label} - S0E2 - {row['quality']}", (pid, row)
        assert row["language"] == "en", (pid, row)
        assert row["isDirect"] is True, (pid, row)
    goodstream = by_url["https://cdn.goodstream.example/spartacus-s00e02-720p.mp4"]
    assert goodstream["quality"] == "720p", (pid, goodstream)
    assert goodstream["headers"]["Referer"] == GOODSTREAM_EMBED, (pid, goodstream)
    assert goodstream["headers"]["X-Crawler"] == "goodstream", (pid, goodstream)
    assert by_url["https://cdn.hydrax.example/spartacus-s00e02-1080p.m3u8"]["quality"] == "1080p"
    assert by_url["https://media.example/spartacus-s00e02-480p.mp4"]["quality"] == "480p"
    assert direct["trace"][0] == {"method": "GET", "url": ep_url, "body": ""}, (pid, direct["trace"])
    ajax = posts(direct["trace"])
    assert len(ajax) == 1 and ajax[0]["url"] == ajax_url, (pid, ajax)
    assert "action=ajax_getlinkstream" in ajax[0]["body"], (pid, ajax[0]["body"])
    assert "streamkey=key-s00e02" in ajax[0]["body"]
    assert "nonce=nonce-s00e02" in ajax[0]["body"]
    assert "tmdbid=46296" in ajax[0]["body"]
    assert "imdbid=tt1754196" in ajax[0]["body"]
    assert len(direct["crawler"]) == 2, (pid, direct["crawler"])
    assert all(entry["depth"] == 2 for entry in direct["crawler"]), (pid, direct["crawler"])
    assert {entry["urls"][0] for entry in direct["crawler"]} == {
        GOODSTREAM_EMBED,
        f"{primary}/embed/hydrax-s00e02",
    }, (pid, direct["crawler"])

    goodstream_post = result["s00e02_goodstream_post"]
    goodstream_rows = goodstream_post["rows"]
    assert len(goodstream_rows) == 2, (pid, goodstream_rows)
    goodstream_by_url = {row["url"]: row for row in goodstream_rows}
    assert set(goodstream_by_url) == {
        "https://goodstream.cc/streamsvr/tUOTl8tcNS/1-50.m3u8?e=test-token",
        "https://goodstream.cc/pl/542I6dc4U71A2d7/0-50.m3u8?e=test-token",
    }, (pid, sorted(goodstream_by_url))
    expected_goodstream_labels = {
        "https://goodstream.cc/streamsvr/tUOTl8tcNS/1-50.m3u8?e=test-token": "LS-25",
        "https://goodstream.cc/pl/542I6dc4U71A2d7/0-50.m3u8?e=test-token": "GS-25",
    }
    for row in goodstream_rows:
        label = expected_goodstream_labels[row["url"]]
        assert row["provider"] == pid and row["sourceLabel"] == label, (pid, row)
        assert row["name"] == f"{name} | {label}", (pid, row)
        assert row["season"] == 0 and row["episode"] == 2, (pid, row)
        assert row["title"] == f"{name} | {label} - S0E2 - 720p", (pid, row)
        assert row["quality"] == "720p" and row["language"] == "en", (pid, row)
        assert row["isDirect"] is True, (pid, row)
        assert row["headers"]["Referer"] == GOODSTREAM_EMBED_TOKEN, (pid, row)
        assert row["headers"]["Origin"] == "https://goodstream.cc", (pid, row)
    goodstream_trace = goodstream_post["trace"]
    assert [(row["method"], row["url"]) for row in goodstream_trace[:4]] == [
        ("GET", ep_url),
        ("POST", ajax_url),
        ("GET", GOODSTREAM_EMBED_TOKEN),
        ("POST", GOODSTREAM_EMBED_TOKEN),
    ], (pid, goodstream_trace)
    # The hub aggregates streams from every configured mirror, so the remaining
    # bases are probed after the primary base produced its two Goodstream rows.
    probed_base_hosts = {urlparse(row["url"]).hostname for row in goodstream_trace[4:]}
    assert probed_base_hosts == {urlparse(base).hostname for base in bases[1:]}, (pid, goodstream_trace)
    assert len(posts(goodstream_trace)) == 2, (pid, goodstream_trace)
    embed_post = posts(goodstream_trace)[1]
    assert embed_post["body"] == f"token=&csrf_token={GOODSTREAM_CSRF}", (pid, embed_post)

    series = result["s00e02_series_fallback"]
    assert len(series["rows"]) == 1, (pid, series["rows"])
    series_row = series["rows"][0]
    assert series_row["url"] == "https://cdn.hydrax.example/spartacus-s00e02-1080p.m3u8", (pid, series_row)
    assert series_row["provider"] == pid and series_row["sourceLabel"] == "hydrax", (pid, series_row)
    assert series_row["name"] == f"{name} | hydrax", (pid, series_row)
    assert series_row["season"] == 0 and series_row["episode"] == 2, (pid, series_row)
    assert series_row["title"] == f"{name} | hydrax - S0E2 - 1080p", (pid, series_row["title"])
    assert [(row["method"], row["url"]) for row in series["trace"][:4]] == [
        ("GET", ep_url),
        ("GET", series_url),
        ("GET", alt_ep_url),
        ("POST", ajax_url),
    ], (pid, series["trace"])
    assert {urlparse(row["url"]).hostname for row in series["trace"][4:]} == {
        urlparse(base).hostname for base in bases[1:]
    }, (pid, series["trace"])
    assert len(posts(series["trace"])) == 1, (pid, series["trace"])

    movie = result["movie_inception"]
    assert len(movie["rows"]) == 1, (pid, movie["rows"])
    movie_row = movie["rows"][0]
    assert movie_row["url"] == "https://cdn.streamsvr.example/inception-1080p.mp4", (pid, movie_row)
    assert movie_row["title"] == f"{name} | streamsvr - 1080p", (pid, movie_row["title"])
    assert movie_row["provider"] == pid and movie_row["sourceLabel"] == "streamsvr", (pid, movie_row)
    assert movie_row["name"] == f"{name} | streamsvr", (pid, movie_row)
    assert "season" not in movie_row and "episode" not in movie_row, (pid, movie_row)
    assert movie["trace"][0]["url"] == f"{primary}/inception-2010", (pid, movie["trace"])
    ajax_movie = posts(movie["trace"])
    assert len(ajax_movie) == 1, (pid, ajax_movie)
    assert "tmdbid=27205" in ajax_movie[0]["body"] and "imdbid=tt1375666" in ajax_movie[0]["body"]

    fallback = result["mirrors_fallback"]
    assert len(fallback["rows"]) == 1, (pid, fallback["rows"])
    assert fallback["rows"][0]["provider"] == pid and fallback["rows"][0]["sourceLabel"] == "hydrax"
    assert fallback["rows"][0]["name"] == f"{name} | hydrax"
    assert fallback["rows"][0]["season"] == 0 and fallback["rows"][0]["episode"] == 2
    assert hosts(fallback["trace"])[:3] == [primary_host, secondary_host, secondary_host], (pid, fallback["trace"])
    assert [row["method"] for row in fallback["trace"][:3]] == ["GET", "GET", "POST"], (pid, fallback["trace"])
    assert fallback["trace"][0]["url"] == ep_url, (pid, fallback["trace"])
    assert {urlparse(row["url"]).hostname for row in fallback["trace"][3:]} == {
        urlparse(base).hostname for base in bases[2:]
    }, (pid, fallback["trace"])
    assert len(posts(fallback["trace"])) == 1, (pid, fallback["trace"])

    blocked = result["mirrors_all_blocked"]
    assert blocked["rows"] == [], (pid, blocked["rows"])
    assert [row["method"] for row in blocked["trace"]] == ["GET", "GET", "GET", "GET"], (pid, blocked["trace"])
    assert hosts(blocked["trace"]) == [urlparse(base).hostname for base in bases], (pid, blocked["trace"])
    assert posts(blocked["trace"]) == [], (pid, blocked["trace"])

    wrong_tmdb = result["wrong_tmdb_identity"]
    assert wrong_tmdb["rows"] == [], (pid, wrong_tmdb["rows"])
    assert posts(wrong_tmdb["trace"]) == [], (pid, wrong_tmdb["trace"])
    assert wrong_tmdb["crawler"] == [], (pid, wrong_tmdb["crawler"])
    assert wrong_tmdb["trace"][0]["url"] == ep_url, (pid, wrong_tmdb["trace"])

    wrong_imdb = result["wrong_imdb_identity"]
    assert wrong_imdb["rows"] == [], (pid, wrong_imdb["rows"])
    assert posts(wrong_imdb["trace"]) == [], (pid, wrong_imdb["trace"])
    assert wrong_imdb["crawler"] == [], (pid, wrong_imdb["crawler"])
    assert wrong_imdb["trace"][0]["url"] == ep_url, (pid, wrong_imdb["trace"])

    print(
        f"{pid} shared hub mirror runtime behavior passed "
        f"bundle={bundle_path} cases={len(result)}"
    )

print(
    "HollyMovieHD hub runtime behavior contract passed "
    f"providers={len(EXPECTED)} cases_per_provider={len(result)}"
)
