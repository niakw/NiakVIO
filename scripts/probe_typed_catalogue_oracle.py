#!/usr/bin/env python3
"""Read-only, source-pinned, cross-family TMDB catalogue-route discovery oracle.

A site-owned detail is only a potential provider discovery route. No stream,
publication, provider mutation, client playback, WAF bypass, or media authority.
Never print/store request URLs, headers, bodies, cookies or signed links.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import socket
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from probe_bulk_provider_routes import _source_owned_tmdb_detail
from rotating_corpus import fixture_by_slug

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


def probe_one(provider: str, direct: str, fixture: dict[str, Any]) -> dict[str, Any]:
    lane = str(fixture["lane"])
    tmdb = str(fixture["tmdbId"])
    template = "/tv/{tmdbId}" if lane == "anime" else f"/{lane}/{{tmdbId}}"
    target = urllib.parse.urljoin(direct.rstrip("/") + "/", template.replace("{tmdbId}", tmdb).lstrip("/"))
    status, body, content_type, final = network_probe(target)
    accepted = status == "http_2xx" and _source_owned_tmdb_detail(
        body, fixture, request_url=target, final_url=final, content_type=content_type,
    )
    return {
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
    a = p.parse_args()
    sha = os.environ.get("GITHUB_SHA", "").strip().lower()
    if not SHA.fullmatch(sha):
        raise SystemExit("source SHA missing: exact pinned GitHub workflow required")
    request = load(a.request)
    if request.get("schemaVersion") != 1 or request.get("publicationAllowed") is not False:
        raise SystemExit("invalid read-only request contract")
    plan = select_targets(request, load(ROOT / "provider-hubs.json").get("providers") or {}, active_ids())
    results = [probe_one(provider, direct, fixture) for provider, direct, fixture in plan]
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
              " playable_certified=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
