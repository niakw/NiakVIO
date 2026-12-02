#!/usr/bin/env python3
"""Read-only, source-pinned public API second-hop diagnostic.

Search JSON and the existing public resolver route are inspected only in bounded
memory. No raw response, signed stream address, request header or body persists.
Neither a positive candidate nor a direct URL grants native playback authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from probe_canonical_provider_api_transport import (
    HEADER_ALLOWLIST, MAX_API_SHAPE_BYTES, _SamePublicHostRedirect,
    _safe_label, public_https,
)

IDENT = re.compile(r"[A-Za-z0-9_-]{1,60}")
FIELD = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,60}")
ROUTE = re.compile(r"/[A-Za-z0-9_/?&=+{}%.-]{1,220}")


def _records(body: bytes) -> list[dict[str, Any]]:
    if len(body) > MAX_API_SHAPE_BYTES:
        return []
    try:
        root = json.loads(body.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        return []
    found: list[dict[str, Any]] = []
    queue: list[tuple[Any, int]] = [(root, 0)]
    visited = 0
    while queue and visited < 1800 and len(found) < 400:
        obj, depth = queue.pop()
        visited += 1
        if isinstance(obj, dict):
            found.append(obj)
            if depth < 6:
                queue.extend((v, depth + 1) for v in list(obj.values())[:250]
                             if isinstance(v, (dict, list)))
        elif isinstance(obj, list) and depth < 6:
            queue.extend((v, depth + 1) for v in reversed(obj[:250]))
    return found


def select_exact_title_id(data: bytes, title: str,
                          id_fields: list[str], title_fields: list[str]) -> tuple[str, int]:
    """Unique title/ID only; no fabricated TMDB identity or fallback."""
    matches: set[str] = set()
    for row in _records(data):
        if not any(_safe_label(row.get(k)) == _safe_label(title)
                   for k in title_fields if isinstance(row.get(k), str)):
            continue
        for key in id_fields:
            value = row.get(key)
            if type(value) not in (str, int):
                continue
            id_value = str(value).strip()
            if IDENT.fullmatch(id_value):
                matches.add(id_value)
                break
    return (next(iter(matches)) if len(matches) == 1 else "", len(matches))


def inspect_source_body(content: bytes, status: int, source_fields: list[str]) -> dict:
    result = {
        "httpStatus": int(status) if type(status) is int and 0 <= status <= 599 else 0,
        "result": "source_non_json",
        "sourceFieldsFound": 0,
        "directMediaUrlCandidates": 0,
        "rootType": "unknown",
        "bodyTruncated": False,
    }
    if len(content) > MAX_API_SHAPE_BYTES:
        result["result"] = "bounded_source_exceeded"
        result["bodyTruncated"] = True
        return result
    try:
        root = json.loads(content.decode("utf-8-sig"))
    except (ValueError, UnicodeDecodeError):
        if content[:64].lstrip().lower().startswith((b"<html", b"<!doctype html")):
            result["result"] = "source_html_instead_of_json"
        return result
    result["rootType"] = ("object" if isinstance(root, dict) else
                          "array" if isinstance(root, list) else "scalar")
    for row in _records(content):
        for key in source_fields:
            value = row.get(key)
            if isinstance(value, str) and value.strip():
                result["sourceFieldsFound"] += 1
                url = urllib.parse.urlsplit(value.strip())
                if (url.scheme == "https" and url.hostname
                    and re.search(r"\.(?:m3u8|mp4|mpd|mkv)(?:$|/)", url.path, re.I)):
                    result["directMediaUrlCandidates"] += 1
    result["result"] = ("json_direct_source_fields" if result["sourceFieldsFound"] else
                        "json_without_expected_source_fields")
    return result


def _get_bounded(prepared: dict, url: str) -> tuple[int, bytes, str]:
    host = public_https(prepared["resolverBase"]).hostname
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname != host or parsed.port is not None:
        raise ValueError("outside exact public provider API origin")
    safe_headers = {
        k: v for k, v in (prepared.get("headers") or {}).items()
        if k in HEADER_ALLOWLIST and isinstance(v, str) and len(v) <= 500
    }
    opener = urllib.request.build_opener(
        urllib.request.ProxyHandler({}), _SamePublicHostRedirect(host),
    )
    request = urllib.request.Request(url, headers=safe_headers, method="GET")
    try:
        with opener.open(request, timeout=12) as response:
            return response.status, response.read(MAX_API_SHAPE_BYTES + 1), "none"
    except urllib.error.HTTPError as ex:
        return ex.code, ex.read(MAX_API_SHAPE_BYTES + 1), "none"
    except (urllib.error.URLError, TimeoutError, ValueError, OSError) as ex:
        category = type(ex).__name__
        return 0, b"", category if category in {
            "URLError", "TimeoutError", "SSLError", "gaierror",
            "ConnectionResetError", "ConnectionRefusedError"
        } else "other_transport_error"


def _source_url(prepared: dict, identifier: str) -> str:
    base = public_https(prepared.get("resolverBase", ""))
    media = prepared.get("mediaType")
    template = (prepared.get("resolverMovieRoute") if media == "movie"
                else prepared.get("resolverEpisodeRoute") if media in {"tv", "anime"}
                else "")
    if not isinstance(template, str) or not ROUTE.fullmatch(template):
        raise ValueError("no bounded canonical second-hop route")
    if template.count("{id}") != 1:
        raise ValueError("second-hop route must consume one observed ID")
    if not IDENT.fullmatch(identifier):
        raise ValueError("invalid observed candidate ID")
    route = template.replace("{id}", urllib.parse.quote(identifier, safe=""))
    for field in ("season", "episode"):
        marker = "{" + field + "}"
        if marker in route:
            value = prepared.get("fixture" + field.capitalize())
            if type(value) is not int or value < 1 or value > 2000:
                raise ValueError("missing exact numeric episode identity")
            route = route.replace(marker, str(value))
    if "{" in route or "}" in route or "//" in route or ".." in route:
        raise ValueError("unresolved or unsafe resolver route")
    path, sep, query = route.partition("?")
    if sep and not all(re.fullmatch(r"(?:season|episode)=\d{1,4}", p) for p in query.split("&")):
        raise ValueError("unexpected second-hop query parameters")
    return urllib.parse.urlunsplit((
        base.scheme, base.netloc, base.path.rstrip("/") + path,
        query, "",
    ))


def diagnose(prepared: dict) -> dict:
    if prepared.get("networkRequestScope") != "public_source_search_only":
        raise ValueError("not a prepared public source")
    search_url = str(prepared.get("searchUrl") or "")
    public_https(search_url)
    if hashlib.sha256(search_url.encode()).hexdigest() != prepared.get("searchUrlSha256"):
        raise ValueError("search source hash mismatch")
    if (public_https(search_url).hostname !=
            public_https(prepared.get("resolverBase", "")).hostname):
        raise ValueError("different source origin")
    result = {
        "schemaVersion": 1,
        "provider": prepared["provider"],
        "fixture": prepared["fixture"],
        "sourceNiakvioSha": prepared["sourceNiakvioSha"],
        "providerArtifactSha256": prepared["providerArtifactSha256"],
        "sourceSearchUrlSha256": prepared["searchUrlSha256"],
        "searchHttpStatus": 0,
        "searchUniqueExactTitleCandidates": 0,
        "sourceHttpStatus": 0,
        "sourceResult": "not_reached",
        "sourceFieldsFound": 0,
        "directMediaUrlCandidates": 0,
        "transportErrorClass": "none",
        "networkScope": "public_source_search_and_declared_resolver_only",
        "transportProfile": "runner_python_stdlib_no_proxy_not_android",
        "nativePlaybackAuthority": False,
        "identityProofAuthority": False,
        "providerMutationAuthority": False,
        "publicationAuthority": False,
        "proofAuthority": False,
        "rawAddressRetained": False,
        "headersRetained": False,
        "bodyRetained": False,
    }
    status, body, error = _get_bounded(prepared, search_url)
    result["searchHttpStatus"] = status
    if error != "none":
        result["sourceResult"] = "search_transport_error"
        result["transportErrorClass"] = error
        return result
    if status != 200 or len(body) > MAX_API_SHAPE_BYTES:
        result["sourceResult"] = "search_http_error_or_truncated"
        return result
    identifier, count = select_exact_title_id(
        body, str(prepared.get("queryTitle") or ""),
        prepared.get("identityIdFields") or ["id"],
        prepared.get("identityTitleFields") or ["title"],
    )
    result["searchUniqueExactTitleCandidates"] = count
    if count != 1:
        result["sourceResult"] = ("search_ambiguous_exact_titles"
                                  if count > 1 else "search_no_exact_candidate")
        return result
    url = _source_url(prepared, identifier)
    source_status, source_body, source_error = _get_bounded(prepared, url)
    result["sourceHttpStatus"] = source_status
    if source_error != "none":
        result["sourceResult"] = "source_transport_error"
        result["transportErrorClass"] = source_error
        return result
    if source_status != 200:
        result["sourceResult"] = "source_http_error"
        return result
    shape = inspect_source_body(
        source_body, source_status,
        prepared.get("resolverSourceFields") or ["stream_url", "url"],
    )
    result["sourceResult"] = shape["result"]
    result["sourceFieldsFound"] = shape["sourceFieldsFound"]
    result["directMediaUrlCandidates"] = shape["directMediaUrlCandidates"]
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--prepared", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    prepared = json.loads(args.prepared.read_text(encoding="utf-8"))
    report = diagnose(prepared)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print("FIELD_BRAIN_SOURCE_API_SECOND_HOP provider=" + report["provider"] +
          " search_status=" + str(report["searchHttpStatus"]) +
          " search_exact_candidates=" + str(report["searchUniqueExactTitleCandidates"]) +
          " source_status=" + str(report["sourceHttpStatus"]) +
          " result=" + report["sourceResult"] +
          " direct_media_candidates=" + str(report["directMediaUrlCandidates"]) +
          " proof_authority=false")


if __name__ == "__main__":
    main()
