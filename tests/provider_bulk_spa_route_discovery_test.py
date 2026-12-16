#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "scripts" / "probe_bulk_provider_routes.py"
spec = importlib.util.spec_from_file_location("probe_bulk_provider_routes", PATH)
assert spec and spec.loader
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)

movie = {"title": "Interstellar", "tmdbId": "157336", "mediaType": "movie"}
tv = {"title": "Breaking Bad", "tmdbId": "1396", "mediaType": "tv", "season": 1, "episode": 1}
dollar = "$"

assert module._template_js_route(
    "/api/source?tmdb_id=" + dollar + "{id}&type=movie", movie
) == "/api/source?tmdb_id={tmdbId}&type={media}"

assert module._template_js_route(
    "/embed/tv/" + dollar + "{id}/" + dollar + "{season}/" + dollar + "{episode}", tv
) == "/embed/tv/{tmdbId}/{season}/{episode}"

bundle = (
    'const a = "/api/source?tmdb_id=' + dollar + '{id}&type=movie";\n'
    'const b = "https://api.themoviedb.org/3/movie/157336";\n'
    'const c = "/embed/tv/' + dollar + '{id}/' + dollar + '{season}/' + dollar + '{episode}";\n'
)
movie_routes = module._js_route_templates(bundle, movie, origin_host="example.test")
tv_routes = module._js_route_templates(bundle, tv, origin_host="example.test")

assert "/api/source?tmdb_id={tmdbId}&type={media}" in movie_routes, movie_routes
assert "/embed/tv/{tmdbId}/{season}/{episode}" in tv_routes, tv_routes
def absolute_hostname(route: str) -> str:
    parsed = urlsplit(route)
    return (parsed.hostname or "").casefold() if parsed.scheme in {"http", "https"} else ""

assert all(
    absolute_hostname(route) != "api.themoviedb.org"
    for route in movie_routes + tv_routes
)

assert module._safe_spa_route_candidate("/api/source?tmdb_id={tmdbId}&type={media}")
assert not module._safe_spa_route_candidate('/<iframe src="https://vidsrc.sh/embed/movie/{tmdbId}">')
assert not module._safe_spa_route_candidate("/,{query:e,include_adult:!1,page:1})).results")

assert module._identity_bound_api_response(
    b'{"src":"https://player.example/embed/movie/157336"}',
    "/api/source?tmdb_id={tmdbId}&type=movie",
    movie,
)
assert module._identity_bound_api_response(
    b'{"url":"https://cdn.example/master.m3u8"}',
    "/api/source?tmdb_id={tmdbId}&season={season}&episode={episode}",
    tv,
)
assert not module._identity_bound_api_response(
    b'{"url":"https://cdn.example/master.m3u8"}',
    "/api/source?tmdb_id={tmdbId}",
    tv,
)


# Typed TMDB source catalogue details have their own route proof class:
# neither the HTTP status nor a generic 200 search page is media identity.
from unittest.mock import patch

movie_detail = b'<html><title>Popular movies</title><h1>Interstellar</h1><a href="/watch/movie/157336">Watch</a></html>'
assert module._source_owned_tmdb_detail(
    movie_detail, movie,
    request_url="https://catalogue.example/movie/157336",
    final_url="https://catalogue.example/movie/157336/",
    content_type="text/html; charset=utf-8",
)
tv_detail = b'<html><h1>Breaking Bad</h1><p>Season 1</p></html>'
assert module._source_owned_tmdb_detail(
    tv_detail, tv, request_url="https://catalogue.example/tv/1396",
    final_url="https://catalogue.example/tv/1396", content_type="text/html",
)
for foreign, wrong_title, wrong_id, search_echo, wrong_lane, wrong_type in (
    ("https://attacker.example/movie/157336", movie_detail, "157336", False, False, "text/html"),
    ("https://catalogue.example/movie/157336", b"<h1>The Dark Knight</h1>Interstellar", "157336", False, False, "text/html"),
    ("https://catalogue.example/movie/1396", movie_detail, "1396", False, False, "text/html"),
    ("https://catalogue.example/movie/157336?search=Interstellar", movie_detail, "157336", True, False, "text/html"),
    ("https://catalogue.example/tv/157336", movie_detail, "157336", False, True, "text/html"),
    ("https://catalogue.example/movie/157336", movie_detail, "157336", False, False, "application/json"),
):
    assert not module._source_owned_tmdb_detail(
        wrong_title, movie,
        request_url="https://catalogue.example/movie/157336",
        final_url=foreign, content_type=wrong_type,
    ), (foreign, wrong_id, search_echo, wrong_lane, wrong_type)
assert not module._source_owned_tmdb_detail(
    b'<html><title>Interstellar</title><a href="/movie/157336">Interstellar</a></html>',
    movie, request_url="https://catalogue.example/movie/157336",
    final_url="https://catalogue.example/movie/157336",
    content_type="text/html",
)

# End-to-end discovery on a synthetic server that returns 200+generic search
# HTML, but a real source title only on /movie/{tmdbId}. No MP4/HLS is needed
# for a DETAIL, nor can the generic search echo be promoted.
calls = []
class ObservedResponse:
    status = 200
    def __init__(self, url):
        self.url = url
        self.headers = {"Content-Type": "text/html"}
    def __enter__(self):
        return self
    def __exit__(self, *_):
        return False
    def read(self, count):
        return movie_detail if self.url.endswith("/movie/157336") else b"<html><h1>Search: Interstellar</h1></html>"
    def geturl(self):
        return self.url

def observe(request, timeout):
    calls.append(request.full_url)
    return ObservedResponse(request.full_url)

with patch.object(module.urllib.request, "urlopen", side_effect=observe):
    accepted = module.probe_common_identity_routes(
        "https://catalogue.example/", movie, timeout=1,
    )
assert "/movie/{tmdbId}" in accepted, accepted
assert not any("query" in candidate or "recherche" in candidate for candidate in accepted), accepted
assert "https://catalogue.example/movie/157336" in calls, calls

print("PROVIDER_BULK_SPA_ROUTE_DISCOVERY_OK typed_html_detail=true media_proof=false")
