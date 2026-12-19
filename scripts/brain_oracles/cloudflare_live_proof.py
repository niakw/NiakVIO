#!/usr/bin/env python3
"""Live proof: Chromium CDP clears the Cloudflare challenge on french-anime."""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts" / "brain_oracles"))

from cloudflare_bypass import CloudflareBypassFetcher, is_cloudflare_challenge  # noqa: E402

TARGET_URL = "https://ww1.french-anime.com/"


def main() -> int:
    with CloudflareBypassFetcher(timeout=12, wait_ms=25000, max_browser_fetches=2) as fetcher:
        response = fetcher.fetch(
            TARGET_URL,
            {
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
            },
        )
        stats = dict(fetcher.stats)
        browser_mode = str(getattr(fetcher, "browser_mode", "not-started"))
    body = str(response.get("body") or "")
    title_match = re.search(r"<title[^>]*>(.*?)</title>", body, re.IGNORECASE | re.DOTALL)
    title = re.sub(r"\s+", " ", title_match.group(1)).strip()[:120] if title_match else ""
    summary = {
        "provider": "french-anime",
        "targetUrl": TARGET_URL,
        "browserMode": browser_mode,
        "headless": browser_mode == "headless",
        "status": int(response.get("status") or 0),
        "ok": bool(response.get("ok")),
        "via": str(response.get("via") or ""),
        "contentType": str(response.get("contentType") or ""),
        "bodyLength": len(body),
        "title": title,
        "challengeStillPresent": is_cloudflare_challenge(response),
        "detected": int(stats.get("cloudflareDetected") or 0),
        "attempts": int(stats.get("browserAttempts") or 0),
        "successes": int(stats.get("browserSuccesses") or 0),
        "failures": int(stats.get("browserFailures") or 0),
    }
    print("FIELD_CLOUDFLARE_LIVE_PROOF " + json.dumps(summary, ensure_ascii=False, sort_keys=True), flush=True)
    passed = (
        summary["status"] == 200
        and summary["ok"] is True
        and summary["via"] == "browser-bypass"
        and summary["challengeStillPresent"] is False
        and summary["detected"] >= 1
        and summary["attempts"] >= 1
        and summary["successes"] >= 1
        and summary["bodyLength"] > 0
    )
    print(
        "FIELD_CLOUDFLARE_LIVE_PROOF_RESULT "
        f"provider=french-anime detected={summary['detected']} attempts={summary['attempts']} "
        f"successes={summary['successes']} failures={summary['failures']} "
        f"status={summary['status']} via={summary['via'] or 'none'} "
        f"body_length={summary['bodyLength']} passed={str(passed).lower()}",
        flush=True,
    )
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        try:
            Path(summary_path).write_text(
                "## Cloudflare live bypass proof\n\n"
                f"- Provider: `french-anime`\n"
                f"- URL: `{TARGET_URL}`\n"
                f"- Detected: **{summary['detected']}**\n"
                f"- Attempts: **{summary['attempts']}**\n"
                f"- Successes: **{summary['successes']}**\n"
                f"- Failures: **{summary['failures']}**\n"
                f"- Status: **{summary['status']}** via `{summary['via'] or 'none'}`\n"
                f"- Passed: **{str(passed).lower()}**\n",
                encoding="utf-8",
            )
        except OSError:
            pass
    return 0 if passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
