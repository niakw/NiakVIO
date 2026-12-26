#!/usr/bin/env python3
"""HollyMovieHD shared hub runtime contract (published bundle block).

Exercises the exact published runtime block from the active HollyMovieHD
bundle with a deterministic fetch/crawler mock. Cases cover:
- Spartacus: Gods of the Arena S00E02 via the direct season-0 episode route
- season-0 episode discovery through the /series/<slug>-season-0 route
- movie resolution (Inception, 2010)
- mirror fallback when the primary host is Cloudflare-blocked
- exhaustive mirror ordering when every mirror is blocked
- wrong TMDB identity and wrong IMDb identity rejection without AJAX
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
FIX_ID = "PROVIDER.GENERIC.HOLLYMOVIEHD_HUB.RUNTIME.V1"
BEGIN = f"/* STARTFIX:{FIX_ID} */"
END = f"/* CLOSEFIX:{FIX_ID} */"
MARKER = "NIAKVIO_HOLLYMOVIEHD_HUB_RUNTIME_V1"
LEGO_PATH = "scripts/provider_patches/hollymoviehd_hub_runtime_v1.py"

EXPECTED_BASES = {
    "yeshd": [
        "https://yeshd.net",
        "https://nmovies.cc",
        "https://hollymoviehd.cc",
        "https://novamovie.net",
    ],
    "nmovies": [
        "https://nmovies.cc",
        "https://yeshd.net",
        "https://hollymoviehd.cc",
        "https://novamovie.net",
    ],
    "hollymoviehd": [
        "https://hollymoviehd.cc",
        "https://yeshd.net",
        "https://novamovie.net",
        "https://nmovies.cc",
    ],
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


for pid, expected_bases in EXPECTED_BASES.items():
    patch = patches.get(pid) or {}
    assert patch.get("provider_lego_scripts") == [LEGO_PATH], (pid, patch.get("provider_lego_scripts"))
    options = (patch.get("provider_lego_options") or {}).get(LEGO_PATH) or {}
    assert options.get("provider") == pid, (pid, options.get("provider"))
    assert options.get("bases") == expected_bases, (pid, options.get("bases"))
    relative, block = extract_published_block(pid)
    assert f'"provider":"{pid}"' in block, (relative, pid)
    for base in expected_bases:
        assert base in block, (relative, base)

bundle_path, wrapper = extract_published_block("hollymoviehd")


def episode_html(
    *,
    slug: str,
    tmdb_id: str = "46296",
    imdb_id: str = "tt1754196",
    streamkey: str = "key-s00e02",
    nonce: str = "nonce-s00e02",
    title: str = "Spartacus: Gods of the Arena - Season 0 Episode 2",
) -> str:
    return (
        "<!doctype html><html><head>"
        f"<title>{title} - HollyMovieHD</title>"
        "</head><body>"
        f"<h1>{title}</h1>"
        f'<div class="player" data-streamkey="{streamkey}" '
        f'data-wpnonce="{nonce}" data-tmdbid="{tmdb_id}" data-imdbid="{imdb_id}"></div>'
        "</body></html>"
    )


def movie_html(
    *,
    title: str = "Inception (2010)",
    tmdb_id: str = "27205",
    streamkey: str = "key-inception",
    nonce: str = "nonce-inception",
) -> str:
    return (
        "<!doctype html><html><head>"
        f"<title>{title} - HollyMovieHD</title>"
        "</head><body>"
        f"<h1>{title}</h1>"
        f'<div class="player" data-streamkey="{streamkey}" '
        f'data-wpnonce="{nonce}" data-tmdbid="{tmdb_id}"></div>'
        "</body></html>"
    )


def response(status: int = 200, body: str = "", content_type: str = "text/html") -> dict:
    return {"status": status, "body": body, "contentType": content_type}


def ajax_response(data: dict) -> dict:
    return response(200, json.dumps(data), "application/json")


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

SPARTACUS_EP_URL = "https://hollymoviehd.cc/episode/spartacus-gods-of-the-arena-season-0-episode-2"
SPARTACUS_SERIES_URL = "https://hollymoviehd.cc/series/spartacus-gods-of-the-arena-season-0"
SPARTACUS_ALT_EP_URL = "https://hollymoviehd.cc/episode/spartacus-arena-season-0-episode-2"
SPARTACUS_AJAX_URL = "https://hollymoviehd.cc/wp-admin/admin-ajax.php"
GOODSTREAM_EMBED = "https://goodstream.cc/embed/tUOTl8tcNS"
HYDRAX_EMBED = "https://hollymoviehd.cc/embed/hydrax-s00e02"
HYDRAX_SERIES_EMBED = "https://hollymoviehd.cc/embed/hydrax-series-s00e02"

SPARTACUS_AJAX_DATA = {
    "servers_iframe": {
        "streamsvr": GOODSTREAM_EMBED,
        "hydrax": HYDRAX_EMBED,
    },
    "mq": [
        {
            "title": "Spartacus S00E02 480p",
            "url": "https://media.example/spartacus-s00e02-480p.mp4",
        }
    ],
}

SCENARIOS = {
    "s00e02_direct": {
        "args": SPARTACUS_ARGS,
        "routes": {
            f"GET {SPARTACUS_EP_URL}": response(200, episode_html(slug="spartacus-gods-of-the-arena")),
            f"POST {SPARTACUS_AJAX_URL}": ajax_response(SPARTACUS_AJAX_DATA),
        },
        "crawler": {
            GOODSTREAM_EMBED: [
                {
                    "url": "https://cdn.goodstream.example/spartacus-s00e02-720p.mp4",
                    "quality": "720p",
                    "headers": {"X-Crawler": "goodstream"},
                }
            ],
            HYDRAX_EMBED: [
                {
                    "url": "https://cdn.hydrax.example/spartacus-s00e02-1080p.m3u8",
                    "quality": "1080p",
                }
            ],
        },
    },
    "s00e02_series_fallback": {
        "args": SPARTACUS_ARGS,
        "routes": {
            f"GET {SPARTACUS_EP_URL}": response(404, ""),
            f"GET {SPARTACUS_SERIES_URL}": response(
                200,
                '<html><body><a href="/episode/spartacus-arena-season-0-episode-2">'
                "Spartacus: Gods of the Arena S0E2 Missio</a></body></html>",
            ),
            f"GET {SPARTACUS_ALT_EP_URL}": response(
                200,
                episode_html(
                    slug="spartacus-arena",
                    streamkey="key-series",
                    nonce="nonce-series",
                ),
            ),
            f"POST {SPARTACUS_AJAX_URL}": ajax_response(
                {"servers_iframe": {"hydrax": HYDRAX_SERIES_EMBED}}
            ),
        },
        "crawler": {
            HYDRAX_SERIES_EMBED: [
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
            "GET https://hollymoviehd.cc/inception-2010": response(200, movie_html()),
            f"POST {SPARTACUS_AJAX_URL}": ajax_response(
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
        "blockedHosts": ["hollymoviehd.cc"],
        "routes": {
            "GET https://yeshd.net/episode/spartacus-gods-of-the-arena-season-0-episode-2": response(
                200,
                episode_html(
                    slug="spartacus-gods-of-the-arena",
                    streamkey="key-mirror",
                    nonce="nonce-mirror",
                ),
            ),
            "POST https://yeshd.net/wp-admin/admin-ajax.php": ajax_response(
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
        "blockedHosts": [
            "hollymoviehd.cc",
            "yeshd.net",
            "novamovie.net",
            "nmovies.cc",
        ],
        "routes": {},
        "crawler": {},
    },
    "wrong_tmdb_identity": {
        "args": SPARTACUS_ARGS,
        "routes": {
            f"GET {SPARTACUS_EP_URL}": response(
                200,
                episode_html(slug="spartacus-gods-of-the-arena", tmdb_id="111111"),
            ),
            f"POST {SPARTACUS_AJAX_URL}": ajax_response(SPARTACUS_AJAX_DATA),
        },
        "crawler": {
            GOODSTREAM_EMBED: [
                {
                    "url": "https://cdn.goodstream.example/wrong-identity.mp4",
                    "quality": "720p",
                }
            ],
        },
    },
    "wrong_imdb_identity": {
        "args": SPARTACUS_ARGS,
        "routes": {
            f"GET {SPARTACUS_EP_URL}": response(
                200,
                episode_html(
                    slug="spartacus-gods-of-the-arena",
                    tmdb_id="46296",
                    imdb_id="tt000000000",
                ),
            ),
            f"POST {SPARTACUS_AJAX_URL}": ajax_response(SPARTACUS_AJAX_DATA),
        },
        "crawler": {},
    },
}

HARNESS_PREFIX = r'''
"use strict";
const scenarios = __SCENARIOS__;
let current = scenarios.s00e02_direct;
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
  if (!hook || hook.provider !== "hollymoviehd") {
    throw new Error("published HollyMovieHD runtime hook missing: " + JSON.stringify(hook || null));
  }
  const output = {};
  for (const name of Object.keys(scenarios)) {
    current = scenarios[name];
    fetchTrace = [];
    crawlTrace = [];
    const rows = await hook.resolve(scenarios[name].args);
    output[name] = {rows: rows, trace: fetchTrace, crawler: crawlTrace};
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
    + wrapper
    + "\n"
    + HARNESS_SUFFIX
)

with tempfile.TemporaryDirectory() as folder:
    probe = Path(folder) / "hollymoviehd_hub_probe.cjs"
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


def hosts(trace: list[dict]) -> list[str]:
    out = []
    for row in trace:
        host = str(row.get("url") or "").split("://", 1)[-1].split("/", 1)[0]
        out.append(host)
    return out


def posts(trace: list[dict]) -> list[dict]:
    return [row for row in trace if row.get("method") == "POST"]


# 1. S00E02 direct season-0 episode route.
direct = result["s00e02_direct"]
rows = direct["rows"]
assert len(rows) == 3, rows
by_url = {row["url"]: row for row in rows}
assert set(by_url) == {
    "https://cdn.goodstream.example/spartacus-s00e02-720p.mp4",
    "https://cdn.hydrax.example/spartacus-s00e02-1080p.m3u8",
    "https://media.example/spartacus-s00e02-480p.mp4",
}, sorted(by_url)
assert by_url["https://cdn.goodstream.example/spartacus-s00e02-720p.mp4"]["quality"] == "720p"
assert by_url["https://cdn.hydrax.example/spartacus-s00e02-1080p.m3u8"]["quality"] == "1080p"
assert by_url["https://media.example/spartacus-s00e02-480p.mp4"]["quality"] == "480p"
for row in rows:
    assert row["provider"] == "hollymoviehd", row
    assert row["name"] == "HollyMovieHD", row
    assert row["season"] == 0 and row["episode"] == 2, row
    assert row["title"].startswith("HollyMovieHD - S0E2 - "), row["title"]
    assert row["language"] == "en", row
    assert row["isDirect"] is True, row
assert by_url["https://cdn.goodstream.example/spartacus-s00e02-720p.mp4"]["headers"]["Referer"] == GOODSTREAM_EMBED
assert by_url["https://cdn.goodstream.example/spartacus-s00e02-720p.mp4"]["headers"]["X-Crawler"] == "goodstream"
assert direct["trace"][0] == {
    "method": "GET",
    "url": SPARTACUS_EP_URL,
    "body": "",
}, direct["trace"][0]
ajax = posts(direct["trace"])
assert len(ajax) == 1, ajax
assert ajax[0]["url"] == SPARTACUS_AJAX_URL, ajax
assert "action=ajax_getlinkstream" in ajax[0]["body"], ajax[0]["body"]
assert "streamkey=key-s00e02" in ajax[0]["body"], ajax[0]["body"]
assert "nonce=nonce-s00e02" in ajax[0]["body"], ajax[0]["body"]
assert "tmdbid=46296" in ajax[0]["body"], ajax[0]["body"]
assert "imdbid=tt1754196" in ajax[0]["body"], ajax[0]["body"]
assert len(direct["crawler"]) == 2, direct["crawler"]
assert {entry["urls"][0] for entry in direct["crawler"]} == {GOODSTREAM_EMBED, HYDRAX_EMBED}
assert all(entry["depth"] == 2 for entry in direct["crawler"]), direct["crawler"]

# 2. Season 0 discovery through the series page when the direct slug is absent.
series = result["s00e02_series_fallback"]
assert len(series["rows"]) == 1, series["rows"]
series_row = series["rows"][0]
assert series_row["url"] == "https://cdn.hydrax.example/spartacus-s00e02-1080p.m3u8", series_row
assert series_row["season"] == 0 and series_row["episode"] == 2, series_row
assert "S0E2" in series_row["title"], series_row["title"]
assert [(row["method"], row["url"]) for row in series["trace"]] == [
    ("GET", SPARTACUS_EP_URL),
    ("GET", SPARTACUS_SERIES_URL),
    ("GET", SPARTACUS_ALT_EP_URL),
    ("POST", SPARTACUS_AJAX_URL),
], series["trace"]

# 3. Movie resolution.
movie = result["movie_inception"]
assert len(movie["rows"]) == 1, movie["rows"]
movie_row = movie["rows"][0]
assert movie_row["url"] == "https://cdn.streamsvr.example/inception-1080p.mp4", movie_row
assert movie_row["title"] == "HollyMovieHD - 1080p", movie_row["title"]
assert "season" not in movie_row and "episode" not in movie_row, movie_row
assert movie["trace"][0]["url"] == "https://hollymoviehd.cc/inception-2010", movie["trace"]
ajax_movie = posts(movie["trace"])
assert len(ajax_movie) == 1, ajax_movie
assert "tmdbid=27205" in ajax_movie[0]["body"], ajax_movie[0]["body"]
assert "imdbid=tt1375666" in ajax_movie[0]["body"], ajax_movie[0]["body"]
assert "S0E" not in movie_row["title"], movie_row["title"]

# 4. Primary mirror blocked -> next mirror serves S00E02.
fallback = result["mirrors_fallback"]
assert len(fallback["rows"]) == 1, fallback["rows"]
assert fallback["rows"][0]["season"] == 0 and fallback["rows"][0]["episode"] == 2, fallback["rows"]
assert hosts(fallback["trace"]) == ["hollymoviehd.cc", "yeshd.net", "yeshd.net"], fallback["trace"]
assert [row["method"] for row in fallback["trace"]] == ["GET", "GET", "POST"], fallback["trace"]
assert fallback["trace"][0]["url"] == SPARTACUS_EP_URL, fallback["trace"]
assert len(posts(fallback["trace"])) == 1, fallback["trace"]

# 5. All mirrors blocked -> bounded mirror order and no AJAX.
blocked = result["mirrors_all_blocked"]
assert blocked["rows"] == [], blocked["rows"]
assert [row["method"] for row in blocked["trace"]] == ["GET", "GET", "GET", "GET"], blocked["trace"]
assert hosts(blocked["trace"]) == [
    "hollymoviehd.cc",
    "yeshd.net",
    "novamovie.net",
    "nmovies.cc",
], blocked["trace"]
assert posts(blocked["trace"]) == [], blocked["trace"]

# 6. Wrong TMDB identity must be rejected without AJAX or crawler calls.
wrong_tmdb = result["wrong_tmdb_identity"]
assert wrong_tmdb["rows"] == [], wrong_tmdb["rows"]
assert posts(wrong_tmdb["trace"]) == [], wrong_tmdb["trace"]
assert wrong_tmdb["crawler"] == [], wrong_tmdb["crawler"]
assert wrong_tmdb["trace"][0]["url"] == SPARTACUS_EP_URL, wrong_tmdb["trace"]

# 7. Wrong IMDb identity must also be rejected without AJAX.
wrong_imdb = result["wrong_imdb_identity"]
assert wrong_imdb["rows"] == [], wrong_imdb["rows"]
assert posts(wrong_imdb["trace"]) == [], wrong_imdb["trace"]
assert wrong_imdb["crawler"] == [], wrong_imdb["crawler"]
assert wrong_imdb["trace"][0]["url"] == SPARTACUS_EP_URL, wrong_imdb["trace"]

print(
    "HollyMovieHD hub runtime behavior contract passed "
    f"bundle={bundle_path} cases={len(result)}"
)
