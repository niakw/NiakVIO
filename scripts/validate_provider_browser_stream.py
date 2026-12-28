#!/usr/bin/env python3
"""Validate a provider that fails the Node/GitHub probe in a real browser.

The browser opens provider-owned public routes, handles ordinary browser
JavaScript/challenge pages, captures a media request, then independently reads
the HLS manifest/first segment or video bytes. Only sanitized host/path hashes
and byte-level validation evidence are persisted; stream tokens and cookies do
not leave the browser process.
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import quote_plus, urljoin, urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
PROBE = ROOT / "scripts" / "browser_stream_probe.mjs"
CORPUS = ROOT / ".github" / "triggers" / "nuvio-client-lab.json"
OVERRIDES = ROOT / "provider-overrides.json"
DEFAULT_REPORT = ROOT / "automation" / "provider-census-local-exact-probe-latest.json"
DEFAULT_OUTPUT = ROOT / "automation" / "provider-browser-stream-proofs.json"


def load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"expected JSON object: {path}")
    return value


def sanitize_url(raw: str) -> str:
    try:
        parsed = urlsplit(str(raw or "").strip())
    except ValueError:
        return ""
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return ""
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", "", ""))


def navigation_url(raw: str) -> str:
    """Keep provider search/query parameters for browser navigation only."""
    try:
        parsed = urlsplit(str(raw or "").strip())
    except ValueError:
        return ""
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return ""
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", parsed.query, ""))


def fixture_from_corpus(slug: str) -> dict[str, Any] | None:
    if not slug or not CORPUS.is_file():
        return None
    data = load_json(CORPUS)
    for record in data.get("fixtures") or []:
        if not isinstance(record, dict) or not isinstance(record.get("fixture"), dict):
            continue
        fixture = dict(record["fixture"])
        if str(record.get("slug") or fixture.get("slug") or "") == slug:
            fixture.setdefault("slug", slug)
            return fixture
    return None


def clean_fixture(fixture: dict[str, Any]) -> dict[str, Any]:
    keys = ("slug", "tmdbId", "mediaType", "category", "title", "year", "season", "episode")
    return {key: fixture.get(key) for key in keys if fixture.get(key) is not None}


def slugify(text: str) -> str:
    value = str(text or "").strip().lower()
    value = re.sub(r"['’]", "", value)
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-") or "fixture"


def substitute_route(template: str, fixture: dict[str, Any]) -> str | None:
    title = str(fixture.get("title") or "")
    values = {
        "query": quote_plus(title),
        "slug": slugify(title),
        "tmdbId": str(fixture.get("tmdbId") or ""),
        "id": str(fixture.get("tmdbId") or ""),
        "season": str(int(fixture.get("season") or 1)),
        "episode": str(int(fixture.get("episode") or 1)),
        "mediaType": str(fixture.get("category") or fixture.get("mediaType") or "movie").lower(),
        "N": "1",
    }
    if "binding:" in template or "{value}" in template:
        return None
    template = re.sub(r"\$\{([A-Za-z0-9_:-]+)\}", r"{\1}", template)

    def replace(match: re.Match[str]) -> str:
        key = match.group(1)
        return values.get(key, match.group(0))

    rendered = re.sub(r"\{([A-Za-z0-9_:-]+)\}", replace, template)
    if "{" in rendered or "}" in rendered:
        return None
    return rendered


def build_candidate_urls(
    provider: str,
    fixture: dict[str, Any],
    overrides: dict[str, Any],
    explicit_urls: list[str] | None = None,
) -> list[str]:
    patches = overrides.get("provider_patches") if isinstance(overrides.get("provider_patches"), dict) else {}
    patch = patches.get(provider) if isinstance(patches.get(provider), dict) else {}
    base_raw = str(
        patch.get("official_site")
        or patch.get("known_site")
        or patch.get("officialSite")
        or patch.get("knownSite")
        or ""
    ).strip()
    base = sanitize_url(base_raw) or (base_raw if base_raw.startswith(("http://", "https://")) else "")
    templates: list[str] = []
    for key in ("learned_routes", "candidate_learned_routes"):
        values = patch.get(key)
        if isinstance(values, list):
            templates.extend(str(value).strip() for value in values if isinstance(value, str) and str(value).strip())
    candidates: list[str] = []
    seen: set[str] = set()

    def add(raw: str) -> None:
        clean = navigation_url(raw)
        if clean and clean not in seen:
            seen.add(clean)
            candidates.append(clean)

    for raw in explicit_urls or []:
        add(str(raw))
    rendered_direct: list[str] = []
    rendered_search: list[str] = []
    for template in templates:
        rendered = substitute_route(template, fixture)
        if not rendered:
            continue
        absolute = rendered if rendered.startswith(("http://", "https://")) else urljoin(base + ("" if base.endswith("/") else "/"), rendered.lstrip("/"))
        if "{query}" in template:
            rendered_search.append(absolute)
        else:
            rendered_direct.append(absolute)
    for raw in [*rendered_direct, *rendered_search]:
        add(raw)
    if base:
        add(base)
    return candidates[:12]


def select_report_row(report: dict[str, Any], provider: str, lane: str) -> dict[str, Any] | None:
    rows = [
        row for row in report.get("rows") or []
        if isinstance(row, dict) and str(row.get("provider_id") or "").strip().casefold() == provider.casefold()
    ]
    if lane:
        return next((row for row in rows if str(row.get("semantic_type") or "").casefold() == lane.casefold()), None)
    failing = [row for row in rows if not bool(row.get("playable")) and int(row.get("playable") or 0) == 0]
    if failing:
        return sorted(failing, key=lambda row: str(row.get("semantic_type") or ""))[0]
    return rows[0] if rows else None


def run_browser_probe(
    urls: list[str],
    *,
    wait_ms: int,
    timeout: int,
    max_pages: int = 6,
    fixture_title: str = "",
    fixture_id: str = "",
) -> dict[str, Any]:
    config = {
        "urls": urls,
        "waitMs": wait_ms,
        "maxPages": max_pages,
        "fixtureTitle": fixture_title,
        "fixtureId": fixture_id,
        "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
    }
    try:
        proc = subprocess.run(
            ["node", str(PROBE)],
            input=json.dumps(config, ensure_ascii=False),
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=max(20, int(timeout)),
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "browser_probe_timeout", "attempts": []}
    payload = None
    for line in reversed((proc.stdout or "").splitlines()):
        line = line.strip()
        if not line:
            continue
        try:
            candidate = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(candidate, dict):
            payload = candidate
            break
    if payload is None:
        return {
            "ok": False,
            "error": "browser_probe_no_result",
            "stderr_tail": (proc.stderr or "")[-500:],
            "attempts": [],
        }
    return payload


def make_proof_row(
    provider: str,
    lane: str,
    fixture: dict[str, Any],
    browser_result: dict[str, Any],
    *,
    source_sha: str,
) -> dict[str, Any]:
    proof = browser_result.get("proof") if isinstance(browser_result.get("proof"), dict) else {}
    return {
        "provider_id": provider.casefold(),
        "semantic_type": lane.casefold(),
        "fixture_title": str(fixture.get("title") or ""),
        "fixture": clean_fixture(fixture),
        "status": "playable_unverified",
        "debug_stage": "provider_returned_streams",
        "debug_progress_stage": "chain_reached",
        "raw": 1,
        "playable": 1,
        "verified": 0,
        "contradictions": 0,
        "identity_safe": True,
        "browserProof": {
            "validation": "chromium-browser-stream",
            "sourceSha": source_sha,
            "testedAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
            "browser": "chromium-cdp",
            **proof,
        },
    }


def upsert_proof_file(path: Path, rows: list[dict[str, Any]], *, source_sha: str) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if path.is_file():
        try:
            payload = load_json(path)
        except Exception:
            payload = {}
    existing = [row for row in payload.get("rows") or [] if isinstance(row, dict)]
    merged: dict[tuple[str, str], dict[str, Any]] = {
        (str(row.get("provider_id") or "").casefold(), str(row.get("semantic_type") or "").casefold()): row
        for row in existing
        if row.get("provider_id")
    }
    for row in rows:
        merged[(str(row.get("provider_id") or "").casefold(), str(row.get("semantic_type") or "").casefold())] = row
    output_rows = sorted(merged.values(), key=lambda row: (str(row.get("provider_id") or ""), str(row.get("semantic_type") or "")))
    payload = {
        "schemaVersion": 1,
        "kind": "browser-stream-proofs",
        "isOfficialTmdbCensus": False,
        "role": "browser stream validation evidence for providers failing the Node/GitHub probe",
        "sourceReport": "automation/provider-census-local-exact-probe-latest.json",
        "sourceSha": source_sha,
        "updatedAt": datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "proofAuthority": False,
        "rows": output_rows,
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", required=True)
    parser.add_argument("--lane", default="")
    parser.add_argument("--fixture-slug", default="")
    parser.add_argument("--fixture-json", default="")
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--url", action="append", default=[])
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--wait-ms", type=int, default=18000)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--max-pages", type=int, default=6)
    args = parser.parse_args()

    provider = str(args.provider).strip().casefold()
    report = load_json(args.report) if args.report.is_file() else {}
    row = select_report_row(report, provider, str(args.lane or "").strip())
    fixture: dict[str, Any] | None = None
    if args.fixture_json:
        fixture = json.loads(args.fixture_json)
        if not isinstance(fixture, dict):
            raise SystemExit("fixture must be a JSON object")
    elif args.fixture_slug:
        fixture = fixture_from_corpus(args.fixture_slug)
        if fixture is None:
            raise SystemExit(f"fixture slug not found: {args.fixture_slug}")
    elif row and isinstance(row.get("fixture"), dict):
        fixture = dict(row["fixture"])
    if fixture is None:
        raise SystemExit("fixture is required: pass --fixture-slug, --fixture-json or a report row with fixture")
    lane = str(args.lane or fixture.get("semantic_type") or fixture.get("mediaType") or fixture.get("category") or "movie").strip().casefold()
    if lane == "anime":
        fixture.setdefault("category", "anime")
        fixture.setdefault("mediaType", "anime")
    overrides = load_json(OVERRIDES) if OVERRIDES.is_file() else {}
    urls = build_candidate_urls(provider, fixture, overrides, list(args.url))
    if not urls:
        raise SystemExit(f"no public route found for provider: {provider}")

    provenance = report.get("provenance") if isinstance(report.get("provenance"), dict) else {}
    source_sha = str(provenance.get("sourceSha") or "")
    payload = run_browser_probe(
        urls,
        wait_ms=args.wait_ms,
        timeout=args.timeout,
        max_pages=args.max_pages,
        fixture_title=str(fixture.get("title") or ""),
        fixture_id=str(fixture.get("tmdbId") or ""),
    )
    if payload.get("ok") and isinstance(payload.get("proof"), dict):
        proof_row = make_proof_row(provider, lane, fixture, payload, source_sha=source_sha)
        upsert_proof_file(args.output, [proof_row], source_sha=source_sha)
        proof = proof_row["browserProof"]
        print(
            "BROWSER_STREAM_PROOF "
            f"provider={provider} lane={lane} ok=true "
            f"media_host={proof.get('host')} kind={proof.get('mediaKind')} "
            f"manifest={proof.get('manifestValid')} segment_status={proof.get('segmentStatus')} "
            f"segment_bytes={proof.get('segmentBytes')} output={args.output}"
        )
        return 0
    error = str(payload.get("error") or "no_validated_stream")
    media_seen = [item for attempt in payload.get("attempts") or [] if isinstance(attempt, dict) for item in attempt.get("mediaSeen") or []]
    print(
        "BROWSER_STREAM_PROOF "
        f"provider={provider} lane={lane} ok=false error={error} "
        f"attempts={len(payload.get('attempts') or [])} media_seen={len(media_seen)}"
    )
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
