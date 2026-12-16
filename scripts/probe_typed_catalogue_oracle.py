#!/usr/bin/env python3
"""Read-only, source-pinned, cross-family TMDB catalogue-route discovery oracle.

A site-owned detail is only a potential provider discovery route. No stream,
publication, provider mutation, client playback, WAF bypass, or media authority.
Never print/store request URLs, headers, bodies, cookies or signed links.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from probe_bulk_provider_routes import _source_owned_tmdb_detail, _norm_text
from rotating_corpus import fixture_by_slug
from probe_waf_browser_session import browser_binary, classify_dom

SAFE_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,80}\Z")
SHA = re.compile(r"[0-9a-f]{40}\Z")
TIMEOUT = 6.0


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("oracle input must be an object")
    return value


def active_ids() -> set[str]:
    active = set()
    for path in ("manifest.json", "vf/manifest.json"):
        for row in load(ROOT / path).get("scrapers") or []:
            if row.get("enabled") is True:
                active.add(str(row.get("id") or "").strip().casefold().replace("_", "-"))
    return active


def select_targets(spec: dict[str, Any], hubs: dict[str, Any], enabled: set[str]) -> list[tuple[str, str, dict[str, Any]]]:
    rows = spec.get("targets")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 4:
        raise ValueError("must select 1..4 representative provider families")
    planned = []
    seen = set()
    for entry in rows:
        if not isinstance(entry, dict):
            raise ValueError("invalid target")
        provider = str(entry.get("provider") or "").strip().casefold().replace("_", "-")
        if not SAFE_ID.fullmatch(provider) or provider in seen or provider not in enabled:
            raise ValueError("target must be one distinct active provider")
        seen.add(provider)
        hub = hubs.get(provider) or {}
        direct = str(hub.get("direct") or "").strip()
        address = urllib.parse.urlsplit(direct)
        allowed = {str(v).casefold() for v in hub.get("allowed_terminal_hosts") or []}
        if (address.scheme != "https" or not address.hostname
                or address.hostname.casefold() not in allowed
                or address.username or address.password
                or address.query or address.fragment):
            raise ValueError("target has no canonical allowlisted HTTPS origin")
        slugs = entry.get("fixtureSlugs")
        if not isinstance(slugs, list) or not 1 <= len(slugs) <= 2:
            raise ValueError("require 1..2 source-pinned fixtures per provider")
        for slug in slugs:
            if not isinstance(slug, str) or not SAFE_ID.fullmatch(slug):
                raise ValueError("fixture slug invalid")
            fixture = fixture_by_slug(slug)
            lane = str(fixture.get("lane") or fixture.get("mediaType") or "")
            if lane not in {"movie", "tv", "anime"}:
                raise ValueError("unsupported fixture lane")
            if not re.fullmatch(r"[1-9][0-9]{2,11}", str(fixture.get("tmdbId") or "")):
                raise ValueError("fixture TMDB identifier invalid")
            planned.append((provider, direct, fixture))
    return planned


def network_probe(url: str) -> tuple[str, bytes, str, str]:
    request = urllib.request.Request(
        url, method="GET",
        headers={"Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.5",
                 "User-Agent": "Mozilla/5.0 NiakVIO-Provider-Route-Oracle/1"},
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            status = int(getattr(response, "status", 200) or 200)
            body = response.read(1_500_001)
            content_type = str(response.headers.get("Content-Type") or "")
            final_url = str(response.geturl() or url)
            return "http_2xx" if 200 <= status < 300 else "http_non_2xx", body, content_type, final_url
    except urllib.error.HTTPError as error:
        return "http_non_2xx", b"", "", ""
    except (TimeoutError, socket.timeout):
        return "timeout", b"", "", ""
    except (urllib.error.URLError, OSError, ValueError):
        return "transport_error", b"", "", ""


def diagnose_owned_detail(
    status: str, body: bytes, content_type: str, target: str,
    final: str, fixture: dict[str, Any],
) -> dict[str, Any]:
    """Shape-only causal discrimination: no raw page text, URL or media token."""
    record = {"documentClass": "unknown", "mainHeadingPresent": False,
              "mainHeadingExact": False, "openGraphTitleExact": False,
              "canonicalPathRetained": False}
    if status != "http_2xx":
        record["documentClass"] = "transport_not_successful"
        return record
    try:
        original, last = urllib.parse.urlsplit(target), urllib.parse.urlsplit(final)
        if original.scheme != last.scheme or original.netloc.casefold() != last.netloc.casefold():
            record["documentClass"] = "cross_origin_redirect"
            return record
        if original.path.rstrip("/") != last.path.rstrip("/") or bool(last.query):
            record["documentClass"] = "different_path_or_query"
            return record
        record["canonicalPathRetained"] = True
    except ValueError:
        record["documentClass"] = "invalid_redirect"
        return record
    if not re.match(r"^(?:text/html|application/xhtml\+xml)(?:;|$)", content_type.strip(), flags=re.I):
        record["documentClass"] = "non_html"
        return record
    if not body or len(body) > 1_500_000:
        record["documentClass"] = "missing_or_oversized_html"
        return record
    page = body.decode("utf-8", errors="ignore")
    expected = _norm_text(fixture.get("title"))
    heading = re.search(r"<h1\b[^>]{0,800}>([\s\S]{1,700}?)</h1\s*>", page, flags=re.I)
    record["mainHeadingPresent"] = bool(heading)
    if heading:
        label = _norm_text(html.unescape(re.sub(r"<[^>]{0,300}>", " ", heading.group(1))))
        record["mainHeadingExact"] = label == expected
    og = re.search(
        r'<meta\b[^>]{0,600}(?:property|name)\s*=\s*["\']og:title["\'][^>]{0,600}'
        r'content\s*=\s*["\']([^"\']{1,300})["\']', page, flags=re.I,
    )
    if og:
        record["openGraphTitleExact"] = _norm_text(html.unescape(og.group(1))) == expected
    if record["mainHeadingExact"]:
        record["documentClass"] = "exact_source_heading"
    elif heading:
        record["documentClass"] = "unrelated_main_heading"
    elif record["openGraphTitleExact"]:
        record["documentClass"] = "og_title_only_needs_second_witness"
    elif "__NEXT_DATA__" in page or "id=\"__next\"" in page:
        record["documentClass"] = "client_rendered_shell"
    else:
        record["documentClass"] = "no_source_heading"
    return record


def browser_probe_heading(url: str, fixture: dict[str, Any]) -> dict[str, Any]:
    """Ordinary isolated Chromium DOM observation, NEVER an origin/identity proof.

    Headless Chrome can execute site JavaScript, unlike urllib. The browser
    final address is not attested by --dump-dom, so even an exact rendered H1
    has no executable route or media authority. No profiles, cookies, HTML,
    network addresses or script bytes are persisted.
    """
    diagnostic = {
        "attempted": False, "renderedClass": "browser_unavailable",
        "renderedMainHeadingExact": False,
        "finalBrowserOriginAttested": False, "routeAuthority": False,
    }
    browser = browser_binary()
    if not browser:
        return diagnostic
    diagnostic["attempted"] = True
    with tempfile.TemporaryDirectory(prefix="niakvio-typed-detail-browser-") as profile:
        command = [
            browser, "--headless=new", "--disable-gpu", "--no-sandbox",
            "--disable-dev-shm-usage", "--disable-background-networking",
            "--disable-sync", "--no-first-run", "--no-default-browser-check",
            "--virtual-time-budget=4500", f"--user-data-dir={profile}",
            "--dump-dom", url,
        ]
        try:
            completed = subprocess.run(
                command, capture_output=True, text=True, timeout=16, check=False,
            )
        except subprocess.TimeoutExpired:
            diagnostic["renderedClass"] = "browser_timeout"
            return diagnostic
        except (OSError, ValueError):
            diagnostic["renderedClass"] = "browser_error"
            return diagnostic
    if not completed.stdout.strip():
        diagnostic["renderedClass"] = "browser_no_dom"
        return diagnostic
    dom = completed.stdout[:1_500_000]
    diagnostic["renderedClass"] = classify_dom(dom)
    heading = re.search(r"<h1\b[^>]{0,800}>([\s\S]{1,700}?)</h1\s*>", dom, flags=re.I)
    if heading:
        title = _norm_text(html.unescape(re.sub(r"<[^>]{0,300}>", " ", heading.group(1))))
        expected = _norm_text(fixture.get("title"))
        diagnostic["renderedMainHeadingExact"] = bool(expected and title == expected)
    return diagnostic


def probe_one(provider: str, direct: str, fixture: dict[str, Any], *, browser_diagnostic: bool = False) -> dict[str, Any]:
    lane = str(fixture["lane"])
    tmdb = str(fixture["tmdbId"])
    template = "/tv/{tmdbId}" if lane == "anime" else f"/{lane}/{{tmdbId}}"
    target = urllib.parse.urljoin(direct.rstrip("/") + "/", template.replace("{tmdbId}", tmdb).lstrip("/"))
    status, body, content_type, final = network_probe(target)
    diagnostic = diagnose_owned_detail(status, body, content_type, target, final, fixture)
    accepted = status == "http_2xx" and _source_owned_tmdb_detail(
        body, fixture, request_url=target, final_url=final, content_type=content_type,
    )
    browser_observation = (
        browser_probe_heading(target, fixture)
        if browser_diagnostic and status == "http_2xx" and not accepted
        else {"attempted": False, "renderedClass": "not_requested",
              "renderedMainHeadingExact": False,
              "finalBrowserOriginAttested": False, "routeAuthority": False}
    )
    return {
        "browserObservation": browser_observation,
        "diagnostic": diagnostic,
        "provider": provider,
        "fixture": fixture["slug"],
        "lane": lane,
        "routeTemplate": template,
        "transportClass": status,
        "sourceOwnedDetailAttested": accepted,
        "candidateRoute": template if accepted else None,
        "detailOnly": True,
        "terminalMediaVerified": False,
        "nativePlaybackVerified": False,
        "providerMutationAllowed": False,
        "publicationAuthority": False,
        "rawAddressRetained": False,
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--request", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--browser-diagnostic", action="store_true")
    a = p.parse_args()
    sha = os.environ.get("GITHUB_SHA", "").strip().lower()
    if not SHA.fullmatch(sha):
        raise SystemExit("source SHA missing: exact pinned GitHub workflow required")
    request = load(a.request)
    if request.get("schemaVersion") != 1 or request.get("publicationAllowed") is not False:
        raise SystemExit("invalid read-only request contract")
    plan = select_targets(request, load(ROOT / "provider-hubs.json").get("providers") or {}, active_ids())
    results = [probe_one(provider, direct, fixture, browser_diagnostic=a.browser_diagnostic)
               for provider, direct, fixture in plan]
    payload = {
        "schemaVersion": 1,
        "authority": "observational-source-owned-typed-detail-only",
        "sourceSha": sha,
        "runId": str(os.environ.get("GITHUB_RUN_ID", "")),
        "tested": len(results),
        "sourceOwnedDetailAttestedCount": sum(row["sourceOwnedDetailAttested"] for row in results),
        "functionalProvidersCertified": 0,
        "nativeMediaCertified": 0,
        "publicationAuthority": False,
        "rows": results,
    }
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("FIELD_BRAIN_TYPED_DETAIL_ORACLE tested=" + str(payload["tested"])
          + " source_owned=" + str(payload["sourceOwnedDetailAttestedCount"])
          + " playable_certified=0 native_certified=0 publication=false")
    for row in results:
        print("FIELD_BRAIN_TYPED_DETAIL_PROVIDER provider=" + row["provider"] +
              " fixture=" + row["fixture"] + " transport=" + row["transportClass"] +
              " source_owned=" + str(row["sourceOwnedDetailAttested"]).lower() +
              " shape=" + row["diagnostic"]["documentClass"] +
              " browser=" + row["browserObservation"]["renderedClass"] +
              " browser_h1_exact=" + str(row["browserObservation"]["renderedMainHeadingExact"]).lower() +
              " playable_certified=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
