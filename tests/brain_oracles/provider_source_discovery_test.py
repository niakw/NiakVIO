#!/usr/bin/env python3
"""Deterministic Brain provider source discovery and source-test contract."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts/brain_oracles"))
spec = importlib.util.spec_from_file_location(
    "provider_source_discovery", ROOT / "scripts/brain_oracles/provider_source_discovery.py"
)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

SITE = "https://watch.demo.test"
PAGE = SITE + "/movies/157336?streaming=true"
SCRIPT = SITE + "/_next/static/chunks/layout.js"
PAGE_HTML = (
    "<!doctype html><html><head><title>Interstellar (2014) - Demo</title>"
    '<script src="/_next/static/chunks/layout.js"></script></head><body>'
    '<iframe src="https://default-dead.test/embed/movie/157336"></iframe>'
    "</body></html>"
)
CHUNK = """
let Z=e=>{var t;let{media_type:a,id:s,imdb_id:n,season:o,episode:r}=e;return [
 {title:"Dead",source:"tv"!==a?"https://dead.test/embed/movie/".concat(s):"https://dead.test/embed/tv/".concat(s,"/").concat(o,"/").concat(r)},
 {title:"Good",source:"tv"!==a?"https://good.test/player/movie/".concat(s):"https://good.test/player/tv/".concat(s,"/").concat(o,"/").concat(r)}
]}
"""


def fake_fetch(url: str, headers: dict[str, str]) -> dict:
    if url == PAGE:
        return {"ok": True, "status": 200, "url": url, "body": PAGE_HTML, "contentType": "text/html"}
    if url == SCRIPT:
        return {"ok": True, "status": 200, "url": url, "body": CHUNK, "contentType": "application/javascript"}
    if url.startswith("https://default-dead.test/"):
        return {"ok": False, "status": 404, "url": url, "body": "", "contentType": "text/html"}
    if url.startswith("https://dead.test/"):
        return {"ok": False, "status": 404, "url": url, "body": "", "contentType": "text/html"}
    if url == "https://good.test/player/movie/157336":
        return {
            "ok": True, "status": 200, "url": url,
            "body": json.dumps({"src": "https://good.test/embed/157336"}),
            "contentType": "application/json",
        }
    if url == "https://good.test/embed/157336":
        return {
            "ok": True, "status": 200, "url": url,
            "body": '<html><body><iframe src="https://good.test/watch/157336"></iframe></body></html>',
            "contentType": "text/html",
        }
    if url == "https://good.test/watch/157336":
        return {
            "ok": True, "status": 200, "url": url,
            "body": '<html><script>var file="https://cdn.good.test/master.m3u8";</script></html>',
            "contentType": "text/html",
        }
    if url == "https://cdn.good.test/master.m3u8":
        return {
            "ok": True, "status": 200, "url": url,
            "body": "#EXTM3U\n#EXT-X-STREAM-INF:RESOLUTION=1920x1080\nindex.m3u8",
            "contentType": "application/vnd.apple.mpegurl",
        }
    return {"ok": False, "status": 404, "url": url, "body": "", "contentType": "text/html"}


fixture = {
    "tmdbId": "157336",
    "mediaType": "movie",
    "title": "Interstellar",
    "year": 2014,
}
report = mod.discover_provider_sources(
    "demo-provider",
    SITE,
    [fixture],
    page_template="/movies/{tmdbId}?streaming=true",
    fetcher=fake_fetch,
)
assert report["kind"] == "brain-provider-source-discovery"
assert report["providerId"] == "demo-provider"
assert report["fixtures"][0]["pageIdentityVerified"] is True
assert report["fixtures"][0]["workingSources"] >= 1
assert report["discoveredSourceCount"] >= 2
working = report["workingSources"]
assert working and working[0]["template"] == "https://good.test/player/movie/{tmdbId}", working
assert working[0]["mediaKind"] == "hls"
assert all("dead.test" not in row["template"] for row in working)
assert any(row["template"] == "https://dead.test/embed/movie/{tmdbId}" for row in report["failedSources"])
assert "https://good.test/player/movie/{tmdbId}" in report["recommendedSourceTemplates"]
suggested = report["suggestedLego"]
assert suggested["script"] == "scripts/provider_patches/embed_source_discovery_runtime_v1.py"
assert suggested["options"]["provider"] == "demo-provider"
assert suggested["options"]["sourceTemplates"][0] == "https://good.test/player/movie/{tmdbId}"
# Ephemeral media URL is not stored in the Brain diagnostic report.
assert "cdn.good.test" not in json.dumps(report)
assert report["proofAuthority"] is False
assert report["publicationAuthority"] is False
assert report["nativePlaybackAuthority"] is False
assert report["providerMutationAuthority"] is False
assert report["candidateMutationAllowed"] is False

# Wrong page title fails closed before source probing.
probe_calls = []


def guarded_fetch(url: str, headers: dict[str, str]) -> dict:
    probe_calls.append(url)
    if url == PAGE:
        return {"ok": True, "status": 200, "url": url, "body": "<title>Another Movie</title>", "contentType": "text/html"}
    raise AssertionError("source must not be fetched after identity mismatch: " + url)


wrong = mod.discover_provider_sources(
    "demo-provider",
    SITE,
    [dict(fixture, title="Wrong Title")],
    fetcher=guarded_fetch,
)
assert wrong["fixtures"][0]["pageIdentityVerified"] is False
assert wrong["fixtures"][0]["testedSources"] == 0
assert wrong["workingSources"] == []
assert wrong["recommendedSourceTemplates"] == []
assert probe_calls == [PAGE], probe_calls

print("Brain provider source discovery and source testing contract passed")
