#!/usr/bin/env python3
"""Cloudflare challenge bypass transport for Brain discovery probes.

Normal requests use urllib.  When a response looks like a Cloudflare challenge
(403/429/503 with challenge markup or cf-mitigated) or an HTTP 200 JavaScript
proof-of-work interstitial such as "Quick check", the fetcher switches to a
persistent Chromium CDP session (Botasaurus-style browser clearance) and asks
the browser page to fetch the target with cleared cookies.  The browser helper
is optional: if Chromium is absent, the original bounded response is returned.
"""
from __future__ import annotations

import json
import os
import re
import select
import shutil
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

from provider_source_discovery import fetch as base_fetch

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_HELPER = ROOT / "scripts/brain_oracles/cloudflare_browser_fetch.mjs"
DEFAULT_PATCHRIGHT_HELPER = ROOT / "scripts/brain_oracles/cloudflare_patchright_fetch.py"
CHALLENGE_MARKERS = (
    "just a moment",
    "un instant",
    "one moment",
    "cf-chl",
    "cf_chl_opt",
    "cf-browser-verification",
    "cf-turnstile",
    "challenge-platform",
    "__cf_chl",
    "attention required",
    "enable javascript and cookies",
    "checking your browser",
    "verify you are human",
    "vérifiez que vous êtes humain",
    "vérification de sécurité",
    "vérification de votre navigateur",
    "patientez",
    "ddos-guard",
)
STRONG_CHALLENGE_MARKERS = (
    "just a moment",
    "un instant…",
    "un instant...",
    "cf-chl",
    "cf_chl_opt",
    "cf-browser-verification",
    "cf-turnstile",
    "challenge-platform",
    "__cf_chl",
    "verify you are human",
    "vérifiez que vous êtes humain",
    "vérification de sécurité",
    "vérification de votre navigateur",
)
QUICK_CHECK_TITLE = re.compile(
    r"<title[^>]*>\s*(?:just a\s+)?quick check\s*</title>", re.I,
)


def is_cloudflare_challenge(response: dict[str, Any] | None) -> bool:
    if not isinstance(response, dict):
        return False
    if response.get("cfMitigated") is True:
        return True
    raw_body = str(response.get("body") or "")
    if QUICK_CHECK_TITLE.search(raw_body) or "__hvtok" in raw_body[:16000].lower():
        return True
    status = int(response.get("status") or 0)
    body = raw_body.lower()[:16000]
    if any(marker in body for marker in CHALLENGE_MARKERS):
        if status in {0, 403, 429, 503} or any(marker in body for marker in STRONG_CHALLENGE_MARKERS):
            return True
    if status in {403, 429, 503}:
        server = str(response.get("server") or "").lower()
        if "cloudflare" in server or "cf-ray" in str(response.get("cfRay") or "").lower():
            return True
    return False


def _is_media_binary(url: str) -> bool:
    path = url.lower().split("?", 1)[0]
    return path.endswith((".mp4", ".webm", ".mkv"))


def browser_launch_plan(
    helper: Path | str,
    *,
    env: dict[str, str] | None = None,
    which=shutil.which,
) -> tuple[list[str], dict[str, str], str]:
    """Prefer a visible Chrome under Xvfb for Cloudflare clearance.

    Headless Chrome still receives Cloudflare 403 responses on protected pages.
    When xvfb-run is available (or DISPLAY already exists), launch the CDP helper
    with NIAKVIO_CF_HEADLESS=0 so the browser is a normal visible Chrome inside a
    virtual display. Fall back to headless only when no display server is possible.
    """
    environment = dict(os.environ if env is None else env)
    helper_command = ["node", str(helper), "--serve"]
    explicit = str(environment.get("NIAKVIO_CF_HEADLESS") or "").strip().casefold()
    if explicit in {"1", "true", "yes", "headless"}:
        environment["NIAKVIO_CF_HEADLESS"] = "1"
        return helper_command, environment, "headless"
    has_display = bool(str(environment.get("DISPLAY") or "").strip())
    if has_display:
        environment["NIAKVIO_CF_HEADLESS"] = "0"
        return helper_command, environment, "display"
    if which("xvfb-run"):
        environment["NIAKVIO_CF_HEADLESS"] = "0"
        return [
            "xvfb-run", "-a", "-s", "-screen 0 1366x900x24", *helper_command,
        ], environment, "xvfb"
    environment["NIAKVIO_CF_HEADLESS"] = "1"
    return helper_command, environment, "headless"


class CloudflareBypassFetcher:
    """Bounded fetcher with browser clearance fallback for protected pages."""

    def __init__(
        self,
        *,
        timeout: int = 8,
        helper: Path | str = DEFAULT_HELPER,
        browser_enabled: bool = True,
        max_browser_fetches: int = 12,
        wait_ms: int = 12000,
        force_browser: bool = False,
        service_url: str = "",
        base_fetcher: Callable[..., dict[str, Any]] = base_fetch,
        browser_fetch_fn: Callable[[str, dict[str, str], int], dict[str, Any] | None] | None = None,
    ) -> None:
        self.timeout = max(1, int(timeout))
        self.helper = Path(helper)
        self.browser_enabled = bool(browser_enabled)
        self.max_browser_fetches = max(0, int(max_browser_fetches))
        self.wait_ms = max(2000, min(int(wait_ms), 60000))
        self.force_browser = bool(force_browser)
        self.service_url = str(service_url or os.environ.get("NIAKVIO_CF_BYPASS_SERVICE_URL") or "").strip().rstrip("/")
        self.base_fetcher = base_fetcher
        self.browser_fetch_fn = browser_fetch_fn
        self._process: subprocess.Popen[str] | None = None
        self._browser_calls = 0
        self.browser_mode = "not-started"
        self._disabled_reason = ""
        self.stats = {
            "requests": 0,
            "cloudflareDetected": 0,
            "browserAttempts": 0,
            "browserSuccesses": 0,
            "browserFailures": 0,
        }

    def _browser_binary_available(self) -> bool:
        if os.environ.get("CHROMIUM_PATH") or os.environ.get("CHROME_PATH"):
            return True
        roots = [
            Path.home() / ".cache" / "ms-playwright",
            Path(os.environ.get("LOCALAPPDATA") or "") / "ms-playwright",
        ]
        for root in roots:
            try:
                if root.is_dir() and any(root.glob("chromium*/chrome-*/chrome*")):
                    return True
            except OSError:
                continue
        return any(Path(p).is_file() for p in (
            "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/opt/google/chrome/chrome",
            "/usr/bin/chromium", "/usr/bin/chromium-browser", "/snap/bin/chromium",
        ))

    def _start_browser(self) -> bool:
        if self._process is not None and self._process.poll() is None:
            return True
        if self.browser_fetch_fn is not None:
            return True
        if not self.browser_enabled or self._browser_calls >= self.max_browser_fetches:
            return False
        if self._disabled_reason:
            return False
        use_patchright = os.environ.get("NIAKVIO_CF_PATCHRIGHT") == "1" and DEFAULT_PATCHRIGHT_HELPER.is_file()
        if use_patchright:
            helper = DEFAULT_PATCHRIGHT_HELPER
        else:
            helper = self.helper
            if not helper.is_file() or not self._browser_binary_available():
                self._disabled_reason = "browser_transport_unavailable"
                return False
        try:
            if use_patchright:
                environment = dict(os.environ)
                environment.setdefault("NIAKVIO_CF_PROXY", os.environ.get("NIAKVIO_CF_PROXY", ""))
                command = ["python3", str(helper), "--serve"]
                mode = "patchright-display" if environment.get("DISPLAY") else "patchright-headless"
                if not environment.get("DISPLAY") and shutil.which("xvfb-run"):
                    command = ["xvfb-run", "-a", "-s", "-screen 0 1366x900x24", *command]
                    mode = "patchright-xvfb"
            else:
                command, environment, mode = browser_launch_plan(helper)
            self._process = subprocess.Popen(
                command,
                cwd=str(ROOT),
                env=environment,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
            self.browser_mode = mode
            return True
        except OSError:
            self._disabled_reason = "browser_process_unavailable"
            self._process = None
            return False

    def _service_fetch(self, url: str) -> dict[str, Any] | None:
        if not self.service_url:
            return None
        query = urllib.parse.urlencode({"url": url})
        endpoint = f"{self.service_url}/html?{query}"
        try:
            request = urllib.request.Request(endpoint, method="GET", headers={"Accept": "text/html,*/*"})
            with urllib.request.urlopen(request, timeout=max(60, self.timeout + 150)) as response:
                body = response.read(4 * 1024 * 1024).decode("utf-8", errors="replace")
                final_url = str(response.headers.get("x-cf-bypasser-final-url") or url)
                user_agent = str(response.headers.get("x-cf-bypasser-user-agent") or "")
                return {
                    "ok": 200 <= int(response.status) < 300,
                    "status": int(response.status),
                    "url": final_url,
                    "contentType": str(response.headers.get("Content-Type") or "text/html; charset=utf-8").lower(),
                    "body": body,
                    "via": "bypass-service",
                    "userAgent": user_agent,
                }
        except Exception as error:  # noqa: BLE001 - service unavailable or timeout
            return {"ok": False, "status": 0, "url": url, "body": "", "contentType": "", "via": "bypass-service", "error": type(error).__name__}

    def _browser_fetch(self, url: str, headers: dict[str, str] | None) -> dict[str, Any] | None:
        if self._browser_calls >= self.max_browser_fetches:
            return None
        if self.browser_fetch_fn is not None:
            self._browser_calls += 1
            try:
                return self.browser_fetch_fn(url, dict(headers or {}), self.wait_ms)
            except Exception:
                return None
        if not self._start_browser() or self._process is None or self._process.stdin is None or self._process.stdout is None:
            return None
        self._browser_calls += 1
        request = {"url": url, "headers": dict(headers or {}), "waitMs": self.wait_ms}
        try:
            self._process.stdin.write(json.dumps(request, ensure_ascii=False) + "\n")
            self._process.stdin.flush()
            ready, _, _ = select.select([self._process.stdout], [], [], max(20.0, self.wait_ms / 1000.0 + 40.0))
            if not ready:
                self._disabled_reason = "browser_response_timeout"
                return None
            line = self._process.stdout.readline()
            if not line:
                self._disabled_reason = "browser_process_closed"
                return None
            result = json.loads(line)
            return result if isinstance(result, dict) else None
        except (OSError, ValueError, json.JSONDecodeError):
            self._disabled_reason = "browser_transport_error"
            return None

    def fetch(self, url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
        self.stats["requests"] += 1
        try:
            response = self.base_fetcher(url, headers, timeout=self.timeout)
        except TypeError:
            response = self.base_fetcher(url, headers)
        except Exception:
            response = {"ok": False, "status": 0, "url": url, "body": "", "contentType": "", "error": "fetch_error"}
        if not self.browser_enabled or _is_media_binary(url):
            return response
        challenged = is_cloudflare_challenge(response)
        if not challenged and not self.force_browser:
            return response
        if challenged:
            self.stats["cloudflareDetected"] += 1
        if self.service_url:
            self.stats["browserAttempts"] += 1
            service = self._service_fetch(url)
            if isinstance(service, dict):
                service_status = int(service.get("status") or 0)
                service_body = str(service.get("body") or "")
                if service_status > 0:
                    result = {
                        "ok": bool(service.get("ok")) and 200 <= service_status < 300,
                        "status": service_status,
                        "url": str(service.get("url") or url),
                        "body": service_body,
                        "contentType": str(service.get("contentType") or "").lower(),
                        "truncated": False,
                        "via": "bypass-service",
                    }
                    if service.get("userAgent"):
                        result["serviceUserAgent"] = str(service.get("userAgent"))
                    if service.get("cookies"):
                        result["cookies"] = service.get("cookies")
                    if is_cloudflare_challenge(result):
                        self.stats["browserFailures"] += 1
                        return result
                    if result["ok"]:
                        self.stats["browserSuccesses"] += 1
                    return result
            self.stats["browserFailures"] += 1
            return response
        self.stats["browserAttempts"] += 1
        browser = self._browser_fetch(url, headers)
        if not browser or not isinstance(browser, dict):
            self.stats["browserFailures"] += 1
            return response
        status = int(browser.get("status") or 0)
        body = str(browser.get("body") or "")
        if status <= 0:
            # Browser unavailable or clearance timed out: preserve the original
            # bounded response so callers do not treat transport loss as a probe.
            self.stats["browserFailures"] += 1
            return response
        result = {
            "ok": bool(browser.get("ok")) and status >= 200 and status < 300,
            "status": status,
            "url": str(browser.get("url") or url),
            "body": body,
            "contentType": str(browser.get("contentType") or "").lower(),
            "truncated": False,
            "via": str(browser.get("via") or "browser-bypass"),
        }
        for key in (
            "error", "challengeTitle", "challengeText", "challengeFrames", "challengeClicks",
            "challengeClickRect", "challengeClickStates", "challengeScreenshot", "clicked",
            "challengeNavigator", "challengeTurnstile", "challengeResources",
            "challengeShadowFrames", "challengeStage",
            "cookies", "userAgent",
        ):
            if key in browser:
                result[key] = browser[key]
        if is_cloudflare_challenge(result):
            self.stats["browserFailures"] += 1
            return result
        if result["ok"]:
            self.stats["browserSuccesses"] += 1
        return result

    def __call__(self, url: str, headers: dict[str, str] | None = None) -> dict[str, Any]:
        return self.fetch(url, headers)

    def close(self) -> None:
        process = self._process
        self._process = None
        if process is None:
            return
        try:
            if process.stdin:
                process.stdin.close()
        except OSError:
            pass
        try:
            process.wait(timeout=4)
        except Exception:
            try:
                process.terminate()
                process.wait(timeout=2)
            except Exception:
                try:
                    process.kill()
                except Exception:
                    pass

    def __enter__(self) -> "CloudflareBypassFetcher":
        return self

    def __exit__(self, *_exc: Any) -> None:
        self.close()
