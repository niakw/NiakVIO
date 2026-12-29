#!/usr/bin/env python3
"""Non-regression contract for 1jour1film0626 Cloudflare clearance.

Covers the explicit cookie requirement, fail-closed wrapper behavior, and a
local census probe whose cleared cookie reaches the provider and produces a
FULL OK census row from one readable playable HLS stream.
"""
from __future__ import annotations

import http.server
import importlib.util
import json
import os
import socketserver
import stat
import subprocess
import sys
import tempfile
import threading
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "brain_oracles"))

import audit_provider_quick_yield  # noqa: E402
import cloudflare_bypass  # noqa: E402
import cloudflare_runtime_clearance as clearance  # noqa: E402
import render_provider_census_status as census_render  # noqa: E402


def load_module(name: str, relative: str):
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# The 1jour override must require browser-issued cookies and include the
# protected WordPress search route in the bounded clearance targets.
assert clearance.clearance_requires_cookies("1jour1film0626") is True
targets = clearance.clearance_target_urls("1jour1film0626")
assert "https://1jour1film1226c.cyou/?s=interstellar" in targets, targets
assert any(str(item).rstrip("/") == "https://vidfast.pro" for item in targets), targets


# A required-cookie provider must use the browser even when plain HTTP returns
# 200, otherwise the wrapper accepts a useless User-Agent-only pass.
seen_browser_urls = []


def browser_fetch_fn(url, headers, wait_ms):
    seen_browser_urls.append(url)
    return {
        "ok": True,
        "status": 200,
        "url": url,
        "body": "content",
        "contentType": "text/html",
        "via": "browser-bypass",
        "userAgent": "SyntheticClearanceUA/1.0",
        "cookies": [{
            "name": "cf_clearance", "value": "secret-token",
            "domain": "127.0.0.1", "path": "/", "secure": False,
        }],
    }


def direct_ok(url, headers, timeout):
    return {
        "ok": True, "status": 200, "url": url,
        "body": "plain", "contentType": "text/html",
    }


forced = cloudflare_bypass.CloudflareBypassFetcher(
    browser_fetch_fn=browser_fetch_fn,
    base_fetcher=direct_ok,
    force_browser=True,
    max_browser_fetches=2,
    wait_ms=2000,
)
forced_result = forced.fetch("https://1jour1film1226c.cyou/?s=interstellar")
assert seen_browser_urls == ["https://1jour1film1226c.cyou/?s=interstellar"], seen_browser_urls
assert forced_result["cookies"][0]["name"] == "cf_clearance", forced_result

seen_browser_urls.clear()
not_forced = cloudflare_bypass.CloudflareBypassFetcher(
    browser_fetch_fn=browser_fetch_fn,
    base_fetcher=direct_ok,
    force_browser=False,
    max_browser_fetches=2,
    wait_ms=2000,
)
not_forced_result = not_forced.fetch("https://example.test/")
assert seen_browser_urls == [], seen_browser_urls
assert "cookies" not in not_forced_result, not_forced_result


class FakeNoCookieFetcher:
    def fetch(self, url):
        return {
            "ok": True, "status": 200, "url": url,
            "cookies": [], "userAgent": "UA-only/1.0", "via": "evidence-ua",
        }

    def close(self):
        pass


# No cookie means no clearance for 1jour: never downgrade to UA-only success.
failed = clearance.acquire_cloudflare_clearance(
    "1jour1film0626", fetcher_factory=lambda: FakeNoCookieFetcher(),
)
assert failed["status"] == "no-cookies", failed


# The real acquisition path must construct the browser fetcher with
# force_browser=True for 1jour.
captured_kwargs = {}


class RecordingFetcher:
    def __init__(self, **kwargs):
        captured_kwargs.update(kwargs)
        self.stats = {}

    def fetch(self, url):
        return {
            "ok": True, "status": 200, "url": url,
            "via": "browser-bypass",
            "userAgent": "SyntheticClearanceUA/1.0",
            "cookies": [{
                "name": "cf_clearance", "value": "secret-token",
                "domain": "1jour1film1226c.cyou", "path": "/", "secure": True,
            }],
        }

    def close(self):
        pass


with mock.patch.object(cloudflare_bypass, "CloudflareBypassFetcher", RecordingFetcher):
    acquired = clearance.acquire_cloudflare_clearance("1jour1film0626")
assert acquired["status"] == "cleared", acquired
assert captured_kwargs.get("force_browser") is True, captured_kwargs


# Wrapper fail-closed: a failed acquisition must remove any stale clearance
# file from the child environment and preserve the child exit status.
wrapper = load_module("clearance_wrapper_regression", "scripts/run_with_cloudflare_clearance.py")
with tempfile.TemporaryDirectory() as tmp:
    td = Path(tmp)
    captured = td / "child-env.json"
    child_code = (
        "import json, os, pathlib; "
        f"pathlib.Path({str(captured)!r}).write_text("
        "json.dumps({'clearance': os.environ.get('NUVIO_CLOUDFLARE_CLEARANCE_FILE')}))"
    )
    old_env = os.environ.get("NUVIO_CLOUDFLARE_CLEARANCE_FILE")
    os.environ["NUVIO_CLOUDFLARE_CLEARANCE_FILE"] = "/tmp/stale-clearance.json"
    try:
        with mock.patch.object(wrapper, "provider_needs_cloudflare_bypass", lambda provider: True), \
             mock.patch.object(wrapper, "acquire_clearances", lambda ids, **kwargs: {}):
            rc = wrapper.main(["--provider", "1jour1film0626", "--", sys.executable, "-c", child_code])
            assert rc == 0, rc
            child_env = json.loads(captured.read_text(encoding="utf-8"))
            assert child_env["clearance"] is None, child_env
            with mock.patch.object(wrapper, "provider_needs_cloudflare_bypass", lambda provider: True), \
                 mock.patch.object(wrapper, "acquire_clearances", lambda ids, **kwargs: {}):
                assert wrapper.main(["--provider", "1jour1film0626", "--", sys.executable, "-c", "raise SystemExit(7)"]) == 7
            with mock.patch.object(wrapper, "provider_needs_cloudflare_bypass", lambda provider: True), \
                 mock.patch.object(wrapper, "acquire_clearances", lambda ids, **kwargs: {"1jour1film0626": acquired}):
                rc = wrapper.main(["--provider", "1jour1film0626", "--", sys.executable, "-c", child_code])
                assert rc == 0, rc
                child_env = json.loads(captured.read_text(encoding="utf-8"))
                assert child_env["clearance"], child_env
                assert not Path(child_env["clearance"]).exists(), child_env
    finally:
        if old_env is None:
            os.environ.pop("NUVIO_CLOUDFLARE_CLEARANCE_FILE", None)
        else:
            os.environ["NUVIO_CLOUDFLARE_CLEARANCE_FILE"] = old_env


# End-to-end local census probe: the clearance cookie and UA must reach the
# provider's HTTP requests, the probe must read one playable HLS stream, and
# the real census renderer must classify 1jour as FULL OK.
seen_requests: list[dict[str, object]] = []


class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self, *_args):
        pass

    def do_GET(self):
        seen_requests.append({
            "path": self.path,
            "cookie": self.headers.get("Cookie", ""),
            "ua": self.headers.get("User-Agent", ""),
        })
        if self.path.startswith("/api/search"):
            body = b'{"results":[{"title":"Interstellar"}]}'
            ctype = "application/json"
        elif self.path.startswith("/master.m3u8"):
            body = (
                "#EXTM3U\n"
                "#EXT-X-STREAM-INF:BANDWIDTH=504000,RESOLUTION=1280x720,"
                'CODECS="avc1.640020,mp4a.40.2"\n'
                "/variant.m3u8\n"
            ).encode()
            ctype = "application/vnd.apple.mpegurl"
        elif self.path.startswith("/variant.m3u8"):
            body = (
                "#EXTM3U\n"
                "#EXT-X-TARGETDURATION:6\n"
                "#EXT-X-MEDIA-SEQUENCE:0\n"
                "#EXT-X-PLAYLIST-TYPE:VOD\n"
                "#EXTINF:6.0,\n"
                "/seg.ts\n"
                "#EXT-X-ENDLIST\n"
            ).encode()
            ctype = "application/vnd.apple.mpegurl"
        else:
            body = b"\x47" * (188 * 8)
            ctype = "video/mp2t"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class LocalServer(socketserver.TCPServer):
    allow_reuse_address = True


server = LocalServer(("127.0.0.1", 0), Handler)
port = int(server.server_address[1])
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
try:
    with tempfile.TemporaryDirectory() as tmp:
        td = Path(tmp)
        provider = td / "synthetic-1jour-provider.js"
        provider.write_text(
            "/* NIAKVIO_PROVIDER_ID:1jour1film0626 */\n"
            "const NIAKVIO_PROVIDER_MODEL = Object.freeze("
            + json.dumps({
                "schemaVersion": 1,
                "providerId": "1jour1film0626",
                "supportedTypes": ["movie", "tv", "anime"],
                "sourceRuntimeFamily": "catalogue-html",
                "routes": ["/api/search", "/player"],
                "apiRecipe": None,
                "officialSite": f"http://127.0.0.1:{port}",
            }, separators=(",", ":"))
            + ");\n"
            "module.exports = { getStreams: async function() {\n"
            f"  const response = await fetch('http://127.0.0.1:{port}/api/search?q=interstellar');\n"
            "  await response.text();\n"
            "  return [{\n"
            f"    url: 'http://127.0.0.1:{port}/master.m3u8',\n"
            "    name: 'Synthetic 720p', quality: '720p', language: 'fr',\n"
            "  }];\n"
            "} };\n",
            encoding="utf-8",
        )
        preload = td / "tmdb-preload.cjs"
        preload.write_text(
            "const nativeFetch = globalThis.fetch;\n"
            "globalThis.fetch = async function(input, init) {\n"
            "  const raw = typeof input === 'string' || input instanceof URL ? String(input) : (input && input.url) || '';\n"
            "  let url; try { url = new URL(raw); } catch { url = null; }\n"
            "  if (url && url.hostname === 'api.themoviedb.org') {\n"
            "    const payload = {\n"
            "      id: 157336, title: 'Interstellar', original_title: 'Interstellar',\n"
            "      release_date: '2014-11-05', overview: '', runtime: 169,\n"
            "      alternative_titles: { titles: [] },\n"
            "      external_ids: { imdb_id: 'tt0816692' }, keywords: { keywords: [] },\n"
            "    };\n"
            "    return new Response(JSON.stringify(payload), { status: 200, headers: { 'content-type': 'application/json' } });\n"
            "  }\n"
            "  return nativeFetch.call(this, input, init);\n"
            "};\n",
            encoding="utf-8",
        )
        clearance_file = td / "clearance.json"
        clearance_file.write_text(json.dumps({
            "schemaVersion": 1,
            "providers": {
                "1jour1film0626": {
                    "status": "cleared",
                    "provider": "1jour1film0626",
                    "siteUrl": f"http://127.0.0.1:{port}",
                    "userAgent": "SyntheticClearanceUA/1.0",
                    "cookies": [{
                        "name": "cf_clearance", "value": "secret-cookie-value",
                        "domain": "127.0.0.1", "path": "/", "secure": False,
                    }],
                },
            },
        }), encoding="utf-8")
        clearance_file.chmod(stat.S_IRUSR | stat.S_IWUSR)

        env = os.environ.copy()
        env.pop("TMDB_ACCESS_TOKEN", None)
        env["TMDB_API_KEY"] = "0123456789abcdef0123456789abcdef"
        env["NUVIO_CLOUDFLARE_CLEARANCE_FILE"] = str(clearance_file)
        existing_node_options = str(env.get("NODE_OPTIONS") or "").strip()
        env["NODE_OPTIONS"] = (
            f"{existing_node_options} --require {preload}".strip()
        )
        task = {
            "provider_id": "1jour1film0626",
            "provider_name": "1jour1film0626",
            "filename": str(provider),
            "semantic_type": "movie",
            "fixture": {
                "slug": "interstellar", "tmdbId": "157336",
                "mediaType": "movie", "category": "movie",
                "title": "Interstellar", "year": 2014,
            },
        }
        with mock.patch.dict(os.environ, env, clear=False):
            row = audit_provider_quick_yield.run_single(task, timeout_seconds=30)
        assert int(row.get("raw") or 0) == 1, row
        assert int(row.get("playable") or 0) == 1, row
        assert int(row.get("contradictions") or 0) == 0, row
        assert row.get("status") in {"playable_unverified", "playable_verified"}, row
        assert row.get("debug_stage") == "provider_returned_streams", row
        assert census_render.lane_ok(row) is True, row
        built = census_render.build_status_rows(
            {"provider_count": 1, "rows": [row]},
            current_catalogue_ids={"1jour1film0626"},
        )
        assert len(built) == 1 and built[0]["status"] == "FULL OK", built
        assert any(req["path"].startswith("/api/search") for req in seen_requests), seen_requests
        assert all(req["ua"] == "SyntheticClearanceUA/1.0" for req in seen_requests), seen_requests
        assert all("cf_clearance=secret-cookie-value" in str(req["cookie"]) for req in seen_requests), seen_requests
        trace = row.get("debug_fetches") or []
        assert trace and all("cookie" not in {k.lower() for k in (f.get("request_headers") or {})} for f in trace), trace
        assert "secret-cookie-value" not in json.dumps(row, ensure_ascii=False), row
finally:
    server.shutdown()
    server.server_close()
    thread.join(timeout=5)

print("1jour Cloudflare clearance regression passed")
