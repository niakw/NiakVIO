#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "brain_oracles"))

from cloudflare_bypass import CloudflareBypassFetcher, browser_launch_plan, is_cloudflare_challenge  # noqa: E402
from cloudflare_patchright_fetch import is_challenge, is_transient_jump  # noqa: E402


def challenge_response(url: str) -> dict:
    return {
        "ok": False,
        "status": 403,
        "url": url,
        "body": "<title>Just a moment...</title>Verify you are human",
        "contentType": "text/html",
        "server": "cloudflare",
    }


def main() -> int:
    helper = Path("scripts/brain_oracles/cloudflare_browser_fetch.mjs")
    command, env, mode = browser_launch_plan(helper, env={"PATH": "/usr/bin"}, which=lambda name: "/usr/bin/xvfb-run" if name == "xvfb-run" else None)
    assert mode == "xvfb" and env["NIAKVIO_CF_HEADLESS"] == "0", (command, env, mode)
    assert command[:2] == ["xvfb-run", "-a"] and command[-3:] == ["node", str(helper), "--serve"], command
    command, env, mode = browser_launch_plan(helper, env={"DISPLAY": ":99"}, which=lambda name: None)
    assert mode == "display" and env["NIAKVIO_CF_HEADLESS"] == "0", (command, env, mode)
    assert command == ["node", str(helper), "--serve"], command
    command, env, mode = browser_launch_plan(helper, env={"NIAKVIO_CF_HEADLESS": "1"}, which=lambda name: "/usr/bin/xvfb-run")
    assert mode == "headless" and env["NIAKVIO_CF_HEADLESS"] == "1"
    assert not command[:2] == ["xvfb-run", "-a"], command
    command, env, mode = browser_launch_plan(helper, env={"PATH": "/usr/bin"}, which=lambda name: None)
    assert mode == "headless" and env["NIAKVIO_CF_HEADLESS"] == "1", (command, env, mode)

    assert is_cloudflare_challenge(challenge_response("https://example.test"))
    assert is_cloudflare_challenge({"ok": True, "status": 200, "body": "<title>Un instant…</title><p>Vérification de votre navigateur</p>", "cfMitigated": False})
    assert not is_cloudflare_challenge({"ok": True, "status": 200, "body": "<title>French Anime</title><p>Un instant de lecture</p>", "cfMitigated": False})
    assert is_cloudflare_challenge({"ok": True, "status": 200, "body": "<title>Quick check</title><h1>Just a quick check</h1><script>__hvtok</script>", "contentType": "text/html"})
    assert is_cloudflare_challenge({"ok": True, "status": 200, "body": "<html><head><title> Just a quick check </title></head></html>", "contentType": "text/html"})
    assert not is_cloudflare_challenge({"ok": True, "status": 200, "body": "<title>Movie review</title><p>Just a quick check of the plot</p>", "contentType": "text/html"})
    assert is_cloudflare_challenge({"status": 503, "body": "", "server": "cloudflare"})
    assert is_cloudflare_challenge({"status": 200, "body": "", "cfMitigated": True})
    assert not is_cloudflare_challenge({"status": 200, "body": "ok", "server": "nginx"})
    assert not is_cloudflare_challenge({"status": 403, "body": "forbidden", "server": "nginx"})
    assert is_challenge("Quick check", "<h1>Just a quick check</h1>")
    assert is_challenge("", "<script>var EP = '?__hvtok=1'; // quick check</script>")
    assert not is_challenge("Interstellar (2014)", "<title>Interstellar</title><p>Just a quick check of the plot</p>")
    assert is_transient_jump("67movies.gd", '<meta http-equiv="refresh" content="0;url=/watch/movie/1?dv1=1">')
    assert is_transient_jump("67movies.gd", '<script>location.replace("/watch/movie/1?dv1=1")</script>')
    assert not is_transient_jump("Watch Interstellar", '<html><head><title>Watch Interstellar</title></head><body>ok</body></html>')

    calls = {"base": 0, "browser": 0}

    def base(url, headers, timeout=8):
        calls["base"] += 1
        if "protected" in url:
            return challenge_response(url)
        return {"ok": True, "status": 200, "url": url, "body": "plain ok", "contentType": "text/html"}

    def browser(url, headers, wait_ms):
        calls["browser"] += 1
        return {
            "ok": True, "status": 200, "url": url, "body": "BYPASS OK",
            "contentType": "text/html", "via": "browser-bypass",
        }

    fetcher = CloudflareBypassFetcher(base_fetcher=base, browser_fetch_fn=browser, max_browser_fetches=4)
    normal = fetcher.fetch("https://example.test/public")
    assert normal["ok"] and normal["body"] == "plain ok"
    assert calls == {"base": 1, "browser": 0}, calls

    protected = fetcher.fetch("https://example.test/protected")
    assert protected["ok"] and protected["body"] == "BYPASS OK", protected
    assert protected["via"] == "browser-bypass"
    assert calls == {"base": 2, "browser": 1}, calls
    assert fetcher.stats["cloudflareDetected"] == 1
    assert fetcher.stats["browserAttempts"] == 1
    assert fetcher.stats["browserSuccesses"] == 1

    # Browser failure returns the bounded original challenge response, not a fake proof.
    def browser_fail(url, headers, wait_ms):
        calls["browser"] += 1
        return {"ok": False, "status": 403, "url": url, "body": "Just a moment...", "contentType": "text/html"}

    failing = CloudflareBypassFetcher(base_fetcher=base, browser_fetch_fn=browser_fail)
    result = failing.fetch("https://example.test/protected")
    assert result["status"] == 403 and not result["ok"]
    assert failing.stats["browserFailures"] == 1

    # Browser transport error (status 0) falls back to the bounded original response.
    def browser_unavailable(url, headers, wait_ms):
        return {"ok": False, "status": 0, "url": url, "body": "", "error": "chromium_cdp_unavailable"}

    unavailable = CloudflareBypassFetcher(base_fetcher=base, browser_fetch_fn=browser_unavailable)
    fallback = unavailable.fetch("https://example.test/protected")
    assert fallback["status"] == 403 and "Just a moment" in fallback["body"]
    assert unavailable.stats["browserFailures"] == 1

    # No injected browser helper and missing helper file must degrade cleanly.
    missing_helper = CloudflareBypassFetcher(base_fetcher=base, helper=ROOT / "missing-browser-helper.mjs")
    degraded = missing_helper.fetch("https://example.test/protected")
    assert degraded["status"] == 403 and not degraded["ok"]
    assert missing_helper.stats["browserFailures"] == 1

    # Binary media URLs skip browser text download.
    before = calls["browser"]
    media = fetcher.fetch("https://cdn.example.test/movie.mp4")
    assert media["ok"]
    assert calls["browser"] == before

    # Call budget is honored.
    limited_calls = {"n": 0}

    def browser_counted(url, headers, wait_ms):
        limited_calls["n"] += 1
        return {"ok": True, "status": 200, "url": url, "body": "ok", "contentType": "text/html"}

    limited = CloudflareBypassFetcher(base_fetcher=base, browser_fetch_fn=browser_counted, max_browser_fetches=1)
    assert limited.fetch("https://example.test/protected")["ok"]
    second = limited.fetch("https://example.test/protected")
    assert second["status"] == 403 and not second["ok"]
    assert limited_calls["n"] == 1

    print("cloudflare bypass tests ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
