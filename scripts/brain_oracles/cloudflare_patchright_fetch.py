#!/usr/bin/env python3
"""Persistent Patchright browser transport for Cloudflare-protected pages.

Reads one JSON request per stdin line ({"url", "waitMs"}) and writes one JSON
response per stdout line.  Uses a visible Chromium under Xvfb and optionally an
upstream proxy (NIAKVIO_CF_PROXY, e.g. a WARP HTTP CONNECT proxy).
"""
from __future__ import annotations

import json
import os
import sys
import time


def is_challenge(title: str, html: str) -> bool:
    low = (title + "\n" + html[:8000]).lower()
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

    def fetch(self, url: str, wait_ms: int) -> dict:
        page = self.page
        try:
            response = page.goto(url, wait_until="domcontentloaded", timeout=60000)
            status = int(response.status) if response is not None else 0
        except Exception as error:  # noqa: BLE001
            return {"ok": False, "status": 0, "url": url, "body": "", "contentType": "", "via": "patchright-bypass", "error": type(error).__name__}
        clicked = False
        deadline = time.time() + max(10.0, min(wait_ms / 1000.0, 90.0))
        while time.time() < deadline:
            try:
                title = page.title()
                html = page.content() if not is_challenge(title, "") else ""
            except Exception:
                title, html = "", ""
            if title and not is_challenge(title, html):
                break
            if not clicked:
                for frame in page.frames:
                    try:
                        box = frame.locator('input[type="checkbox"]')
                        if box.count() > 0:
                            rect = box.first.bounding_box()
                            if rect and rect.get("width", 0) > 0:
                                box.first.click(position={"x": 12, "y": 12}, timeout=5000)
                                clicked = True
                                page.wait_for_timeout(1200)
                                break
                    except Exception:
                        continue
            page.wait_for_timeout(1000)
        try:
            title = page.title()
            html = page.content()
            final_url = page.url
        except Exception as error:  # noqa: BLE001
            return {"ok": False, "status": 0, "url": url, "body": "", "contentType": "", "via": "patchright-bypass", "error": type(error).__name__}
        challenge = is_challenge(title, html)
        ok = (not challenge) and len(html) > 500
        if ok and status in {0, 403, 429, 503}:
            status = 200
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
