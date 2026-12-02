#!/usr/bin/env python3
"""Offline causal tests for official public API search -> source second-hop."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import probe_canonical_provider_api_second_hop as second

search_url = "https://api.example.org/api/v1/search-bar/search/Interstellar"
prepared = {
    "schemaVersion": 1,
    "provider": "demo",
    "fixture": "interstellar",
    "mediaType": "movie",
    "sourceNiakvioSha": "a" * 40,
    "providerArtifactSha256": "b" * 64,
    "searchUrl": search_url,
    "searchUrlSha256": hashlib.sha256(search_url.encode()).hexdigest(),
    "networkRequestScope": "public_source_search_only",
    "queryTitle": "Interstellar",
    "identityIdFields": ["id"],
    "identityTitleFields": ["title"],
    "resolverBase": "https://api.example.org/api/v1",
    "resolverMovieRoute": "/stream/{id}",
    "resolverEpisodeRoute": "/stream/{id}/episode?season={season}&episode={episode}",
    "resolverSourceFields": ["stream_url", "url"],
    "headers": {"accept": "application/json"},
}
search_body = json.dumps({
    "results": [
        {"id": 2466, "title": "Interstellar", "release_date": "2014-11-05"},
        {"id": 987, "title": "Another Film", "release_date": "2021-01-01"},
    ]
}).encode()
source_body = json.dumps({
    "data": {"stream_url": "https://cdn.example.net/play/master.m3u8?token=TOP_SECRET",
             "headers": {"Authorization": "PRIVATE"},
             "other_url": "https://private.example/download"},
}).encode()

identity, matches = second.select_exact_title_id(
    search_body, "INTERSTELLAR", ["id"], ["title"])
assert (identity, matches) == ("2466", 1)
ambiguous = json.dumps([
    {"id": 1, "title": "Interstellar"},
    {"id": 2, "title": "Interstellar"},
]).encode()
assert second.select_exact_title_id(ambiguous, "Interstellar", ["id"], ["title"]) == ("", 2)
assert second.select_exact_title_id(b'{"errors":["SECRET"]}', "Interstellar",
                                     ["id"], ["title"]) == ("", 0)

route = second._source_url(prepared, "2466")
assert route == "https://api.example.org/api/v1/stream/2466"
for candidate in ("/etc/passwd", "../", "https://private.example", ""):
    try:
        second._source_url(prepared, candidate)
        assert False, candidate
    except ValueError:
        pass
try:
    second._source_url({**prepared, "resolverMovieRoute": "/../admin/{id}"}, "2466")
    assert False, "path traversal"
except ValueError:
    pass

shape = second.inspect_source_body(source_body, 200, ["stream_url", "url"])
assert shape["result"] == "json_direct_source_fields", shape
assert shape["sourceFieldsFound"] == 1
assert shape["directMediaUrlCandidates"] == 1
for secret in ("TOP_SECRET", "PRIVATE", "cdn.example.net", "https://", "Interstellar"):
    assert secret not in json.dumps(shape), secret
assert second.inspect_source_body(b"<html>not an API</html>",200,["url"])[
    "result"] == "source_html_instead_of_json"
assert second.inspect_source_body(b'{"data":[]}',200,["url"])[
    "result"] == "json_without_expected_source_fields"
assert second.inspect_source_body(b"x"*(second.MAX_API_SHAPE_BYTES+1),200,["url"])[
    "result"] == "bounded_source_exceeded"

real_get = second._get_bounded
requests = []

def mock_get(_prepared, url):
    requests.append(url)
    return (200, search_body, "none") if "search-bar" in url else (200, source_body, "none")

try:
    second._get_bounded = mock_get
    report = second.diagnose(prepared)
    assert len(requests) == 2, requests
    assert report["searchHttpStatus"] == report["sourceHttpStatus"] == 200
    assert report["searchUniqueExactTitleCandidates"] == 1
    assert report["directMediaUrlCandidates"] == 1
    assert report["sourceResult"] == "json_direct_source_fields"
    assert report["sourceSearchUrlSha256"] == prepared["searchUrlSha256"]
    for field in ("proofAuthority","nativePlaybackAuthority","identityProofAuthority",
                  "providerMutationAuthority","publicationAuthority",
                  "rawAddressRetained","headersRetained","bodyRetained"):
        assert report[field] is False, field
    for secret in ("TOP_SECRET", "PRIVATE", "cdn.example.net", "api.example.org",
                   "https://", "Interstellar", "2466"):
        assert secret not in json.dumps(report), secret

    requests.clear()
    def mock_source_denied(_prepared, url):
        requests.append(url)
        return (200, search_body, "none") if "search-bar" in url else (403, b"denied", "none")
    second._get_bounded = mock_source_denied
    denied = second.diagnose(prepared)
    assert denied["sourceResult"] == "source_http_error"
    assert denied["sourceHttpStatus"] == 403
    assert len(requests) == 2

    requests.clear()
    def mock_no_match(_prepared, url):
        requests.append(url)
        return (200, json.dumps([{"id":44, "title":"Wrong Film"}]).encode(), "none")
    second._get_bounded = mock_no_match
    miss = second.diagnose(prepared)
    assert miss["sourceResult"] == "search_no_exact_candidate"
    assert miss["sourceHttpStatus"] == 0 and len(requests) == 1

    try:
        second.diagnose({**prepared, "searchUrlSha256": "0"*64})
        assert False, "hash mismatch must stop before any fetch"
    except ValueError:
        pass
finally:
    second._get_bounded = real_get

print("Canonical public API source second-hop diagnostic contracts passed")
