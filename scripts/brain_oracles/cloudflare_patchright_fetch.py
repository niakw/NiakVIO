#!/usr/bin/env python3
"""Persistent Patchright browser transport for Cloudflare-protected pages.

Reads one JSON request per stdin line ({"url", "waitMs"}) and writes one JSON
response per stdout line.  Uses a visible Chromium under Xvfb and optionally an
upstream proxy (NIAKVIO_CF_PROXY, e.g. a WARP HTTP CONNECT proxy).
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.parse


def is_challenge(title: str, html: str) -> bool:
    normalized_title = (title or "").strip().lower()
    if normalized_title in {"quick check", "just a quick check"}:
        return True
    low = (title + "\n" + html[:8000]).lower()
    if "__hvtok" in low and "quick check" in low:
        return True
    markers = (
        "just a moment",
        "un instant",
        "one moment",
        "verify you are human",
        "vérifiez que vous êtes humain",
        "performing security verification",
        "vérification de sécurité",
        "enable javascript and cookies",
        "attention required",
    )
    return any(marker in low for marker in markers)


def is_transient_jump(title: str, html: str) -> bool:
    """Detect a small HTML page that redirects itself via meta refresh or JS."""
    if not html or len(html) > 8000:
        return False
    low = html.lower()
    if re.search(r"<meta[^>]+http-equiv\s*=\s*[\"']?refresh\b", low):
        return True
    return bool(re.search(
        r"(?:window\.)?location\.(?:replace|assign)\s*\(|(?:window\.)?location\.href\s*=",
        html,
        re.I,
    ))


class BrowserSession:
    def __init__(self) -> None:
        from patchright.sync_api import sync_playwright

        self._pw = sync_playwright().start()
        launch = {"headless": False}
        proxy = os.environ.get("NIAKVIO_CF_PROXY", "").strip()
        if proxy:
            launch["proxy"] = {"server": proxy}
        self.browser = self._pw.chromium.launch(**launch)
        self.context = self.browser.new_context(viewport={"width": 1365, "height": 812})
        self.page = self.context.new_page()
        self._warmed = False

    def _click_checkbox(self, page) -> bool:
        try:
            if (page.title() or "").strip().lower() in {"quick check", "just a quick check"}:
                for frame in page.frames:
                    try:
                        button = frame.locator("#b")
                        if button.count() > 0:
                            rect = button.first.bounding_box()
                            if rect and rect.get("width", 0) > 0:
                                button.first.click(timeout=8000)
                                page.wait_for_timeout(1500)
                                return True
                    except Exception:
                        continue
        except Exception:
            pass
        for frame in page.frames:
            try:
                box = frame.locator('input[type="checkbox"]')
                if box.count() > 0:
                    rect = box.first.bounding_box()
                    if rect and rect.get("width", 0) > 0:
                        box.first.click(position={"x": 12, "y": 12}, timeout=5000)
                        page.wait_for_timeout(1500)
                        return True
            except Exception:
                continue
        return False

    def _warm_origin(self, url: str, wait_ms: int) -> None:
        page = self.page
        parts = url.split("/", 3)
        origin = "/".join(parts[:3]) + "/" if len(parts) >= 3 else url
        try:
            page.goto(origin, wait_until="domcontentloaded", timeout=60000)
        except Exception:
            return
        deadline = time.time() + max(10.0, min(wait_ms / 1000.0, 45.0))
        while time.time() < deadline:
            try:
                title = page.title()
                html = page.content()
            except Exception:
                title, html = "", ""
            if html and (is_challenge(title, html) or is_transient_jump(title, html)):
                self._click_checkbox(page)
                page.wait_for_timeout(1000)
                continue
            if html and len(html) > 500:
                break
            self._click_checkbox(page)
            page.wait_for_timeout(1000)

    def fetch(self, url: str, wait_ms: int) -> dict:
        page = self.page
        if not self._warmed and url:
            self._warmed = True
            self._warm_origin(url, wait_ms)
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
            status = int(response.status) if response is not None else 0
        except Exception as error:  # noqa: BLE001
            if "ERR_ABORTED" not in str(error):
                return {"ok": False, "status": 0, "url": url, "body": "", "contentType": "", "via": "patchright-bypass", "error": type(error).__name__}
            status = 0
        clicked = False
        deadline = time.time() + max(10.0, min(wait_ms / 1000.0, 90.0))
        while time.time() < deadline:
            try:
                title = page.title()
                html = page.content() if not is_challenge(title, "") else ""
            except Exception:
                title, html = "", ""
            if html and is_transient_jump(title, html):
                page.wait_for_timeout(1000)
                continue
            if html and len(html) > 500 and not is_challenge(title, html):
                break
            if html and len(html) <= 500 and "just a moment" not in (title or "").lower() and "un instant" not in (title or "").lower():
                break
            if not clicked and self._click_checkbox(page):
                clicked = True
                page.wait_for_timeout(1200)
            page.wait_for_timeout(1000)
        try:
            title = page.title()
            html = page.content()
            final_url = page.url
            if ("Access denied" in html and len(html) < 1000) or is_challenge(title, html):
                parts = url.split("/", 3)
                origin = "/".join(parts[:3]) + "/" if len(parts) >= 3 else url
                try:
                    page.goto(origin, wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_timeout(2000)
                    if self._click_checkbox(page):
                        clicked = True
                    page.wait_for_timeout(1500)
                    page.goto(url, wait_until="domcontentloaded", timeout=60000)
                    page.wait_for_timeout(2500)
                    if self._click_checkbox(page):
                        clicked = True
                        page.wait_for_timeout(1500)
                except Exception:
                    pass
                title = page.title()
                html = page.content()
                final_url = page.url
                if "Access denied" in html and len(html) < 1000:
                    parsed = urllib.parse.urlsplit(url)
                    params = urllib.parse.parse_qs(parsed.query)
                    query = (params.get("story") or params.get("s") or params.get("q") or [""])[0]
                    if query and ("do=search" in parsed.query or parsed.path in {"/", "/index.php"}):
                        try:
                            page.goto(origin, wait_until="domcontentloaded", timeout=60000)
                            page.wait_for_timeout(1800)
                            self._click_checkbox(page)
                            field = page.locator('input[name="story"], input#story').first
                            if field.count() > 0:
                                field.fill(str(query))
                                field.press("Enter")
                                page.wait_for_timeout(4000)
                                self._click_checkbox(page)
                                page.wait_for_timeout(2500)
                                title = page.title()
                                html = page.content()
                                final_url = page.url
                                clicked = True
                        except Exception:
                            pass
        except Exception as error:  # noqa: BLE001
            return {"ok": False, "status": 0, "url": url, "body": "", "contentType": "", "via": "patchright-bypass", "error": type(error).__name__}
        challenge = is_challenge(title, html)
        ok = (not challenge) and len(html) > 500 and not is_transient_jump(title, html)
        if ok and status in {0, 403, 429, 503}:
            status = 200
        cookies = []
        try:
            for cookie in self.context.cookies() or []:
                row = {
                    "name": str(cookie.get("name") or ""),
                    "value": str(cookie.get("value") or ""),
                    "domain": str(cookie.get("domain") or ""),
                    "path": str(cookie.get("path") or "/"),
                    "secure": bool(cookie.get("secure")),
                    "httpOnly": bool(cookie.get("httpOnly")),
                }
                if row["name"] and row["value"] and row["domain"]:
                    cookies.append(row)
                if len(cookies) >= 40:
                    break
        except Exception:
            pass
        user_agent = ""
        try:
            user_agent = str(self.page.evaluate("navigator.userAgent || ''") or "")
        except Exception:
            pass
        return {
            "ok": ok,
            "status": status if status > 0 else 200,
            "url": final_url,
            "body": html,
            "contentType": "text/html; charset=utf-8",
            "via": "patchright-bypass",
            "challengeTitle": "" if not challenge else title,
            "challengeClicks": 1 if clicked else 0,
            "clicked": clicked,
            "cookies": cookies,
            "userAgent": user_agent,
        }

    def close(self) -> None:
        try:
            self.browser.close()
        except Exception:
            pass
        try:
            self._pw.stop()
        except Exception:
            pass


def main() -> int:
    if "--serve" not in sys.argv:
        print("usage: cloudflare_patchright_fetch.py --serve", file=sys.stderr)
        return 2
    try:
        session = BrowserSession()
    except Exception as error:  # noqa: BLE001
        print(json.dumps({"ok": False, "status": 0, "body": "", "error": type(error).__name__}), flush=True)
        return 1
    try:
        for line in sys.stdin:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
                result = session.fetch(str(request.get("url") or ""), int(request.get("waitMs") or 30000))
            except Exception as error:  # noqa: BLE001
                result = {"ok": False, "status": 0, "body": "", "via": "patchright-bypass", "error": type(error).__name__}
            print(json.dumps(result, ensure_ascii=False), flush=True)
    finally:
        session.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
