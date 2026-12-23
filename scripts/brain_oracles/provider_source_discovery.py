#!/usr/bin/env python3
"""Brain generic provider source discovery and live source testing.

Given a provider page and TMDB fixtures, this diagnostic method:

1. validates the provider page identity for each fixture,
2. discovers external player/embed source candidates in the page HTML and its
   same-origin JavaScript chunks (including simple ``"url".concat(var)``
   templates bound by destructuring assignments),
3. probes each bounded source, follows only bounded player hops, and verifies
   a terminal ``#EXTM3U`` manifest or video payload,
4. returns ranked working source templates and a ready
   ``embed_source_discovery_runtime_v1.py`` Lego configuration.

It never executes provider JavaScript and never grants proof, publication or
provider-mutation authority.  Results are diagnostic inputs for Brain repair.
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[2]
IDENT = re.compile(r"[a-z0-9][a-z0-9-]{0,79}\Z")
MAX_BODY = 524288
MAX_SCRIPT_BODY = 1048576
MAX_SCRIPTS = 32
MAX_SOURCES = 48
MAX_PROBES = 24
MAX_HOPS = 2
TIMEOUT = 8
AUTHORITY_FLAGS = (
    "proofAuthority",
    "publicationAuthority",
    "nativePlaybackAuthority",
    "providerMutationAuthority",
)
SKIP_HOSTS = {
    "api.themoviedb.org",
    "image.tmdb.org",
    "www.themoviedb.org",
    "www.google-analytics.com",
    "googletagmanager.com",
    "www.googletagmanager.com",
    "fonts.googleapis.com",
    "fonts.gstatic.com",
    "cdn.jsdelivr.net",
    "cdnjs.cloudflare.com",
    "ajax.googleapis.com",
    "static.cloudflareinsights.com",
    "cloudflareinsights.com",
    "nextjs.org",
    "react.dev",
    "www.w3.org",
    "stenciljs.com",
    "chat.stenciljs.com",
    "github.com",
    "developer.mozilla.org",
    "momentjs.com",
    "localhost",
    "www.youtube.com",
    "youtube.com",
    "youtu.be",
    "letterboxd.com",
    "www.imdb.com",
    "imdb.com",
    "twitter.com",
    "x.com",
    "www.facebook.com",
    "facebook.com",
    "www.instagram.com",
    "instagram.com",
}
SOURCE_HINT = re.compile(
    r"embed|player|stream|watch|movie|/tv(?:/|\?|$)|type=tv|type=movie|film|serie|video|"
    r"directstream|multiembed|vidsrc|iframe|/e/|api/",
    re.I,
)
PLAYER_LINK_HINT = re.compile(
    r"/e/|/embed|embed-|/player|/watch|/stream|/video|/shell\.php|getvid|sibnet|uqload|"
    r"upstream|vudeo|vvide|filemoon|streamtape|vidmoly|sendvid|mixdrop|mp4upload|"
    r"dood|okru|vidsrc|multiembed|[?&](?:data|file|url|v)=",
    re.I,
)
SEARCH_NAV_SKIP = re.compile(
    r"^/(?:$|category/|tag/|genre/|search/|wp-|feed|contact|dmca|privacy|about|author/|page/)",
    re.I,
)
SKIP_SUFFIXES = (
    ".js", ".css", ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".ico",
    ".woff", ".woff2", ".ttf", ".eot", ".map", ".mp4?", ".zip",
)


def normalize(text: Any) -> str:
    raw = unicodedata.normalize("NFKD", html.unescape(str(text or "")))
    raw = raw.encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", " ", raw).strip()


def fetch(url: str, headers: dict[str, str] | None = None, *, timeout: int = TIMEOUT) -> dict[str, Any]:
    override_ua = str(os.environ.get("NIAKVIO_CF_USER_AGENT") or "").strip()
    if len(override_ua) > 512 or any(ch in override_ua for ch in "\r\n"):
        override_ua = ""
    request_headers = {
        "User-Agent": override_ua or (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/json,*/*",
        "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7",
    }
    if headers:
        request_headers.update({str(k): str(v) for k, v in headers.items() if v})
    request = urllib.request.Request(str(url), method="GET", headers=request_headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            raw = response.read(MAX_BODY + 1)
            body = raw[:MAX_BODY].decode("utf-8", errors="replace")
            return {
                "ok": 200 <= int(response.status) < 300,
                "status": int(response.status),
                "url": str(response.geturl() or url),
                "body": body,
                "contentType": str(response.headers.get("Content-Type") or "").lower(),
                "server": str(response.headers.get("Server") or "").lower(),
                "cfRay": str(response.headers.get("cf-ray") or ""),
                "cfMitigated": bool(response.headers.get("cf-mitigated")),
                "truncated": len(raw) > MAX_BODY,
            }
    except urllib.error.HTTPError as error:
        try:
            body = error.read(MAX_BODY).decode("utf-8", errors="replace")
        except Exception:
            body = ""
        return {
            "ok": False,
            "status": int(error.code or 0),
            "url": str(error.geturl() or url),
            "body": body,
            "contentType": str(error.headers.get("Content-Type") or "").lower() if error.headers else "",
            "server": str(error.headers.get("Server") or "").lower() if error.headers else "",
            "cfRay": str(error.headers.get("cf-ray") or "") if error.headers else "",
            "cfMitigated": bool(error.headers.get("cf-mitigated")) if error.headers else False,
            "truncated": False,
        }
    except Exception as error:  # noqa: BLE001 - bounded transport diagnostics
        return {"ok": False, "status": 0, "url": str(url), "body": "", "contentType": "", "error": type(error).__name__}


def _skip_ws(text: str, index: int) -> int:
    while index < len(text) and text[index].isspace():
        index += 1
    return index


def _read_js_string(text: str, index: int) -> tuple[str, int] | None:
    if index < 0 or index >= len(text) or text[index] not in "'\"":
        return None
    quote = text[index]
    index += 1
    out: list[str] = []
    escaped = False
    while index < len(text):
        ch = text[index]
        if escaped:
            out.append({"n": "\n", "r": "\r", "t": "\t"}.get(ch, ch))
            escaped = False
        elif ch == "\\":
            escaped = True
        elif ch == quote:
            return "".join(out), index + 1
        else:
            out.append(ch)
        index += 1
    return None


def _parse_call_args(text: str, start: int) -> tuple[list[str], int] | None:
    """Return top-level args after an opening parenthesis and index after ')'."""
    if start >= len(text) or text[start] != "(":
        return None
    args: list[str] = []
    start += 1
    index = start
    depth = 0
    quote = ""
    escaped = False
    while index < len(text):
        ch = text[index]
        if escaped:
            escaped = False
        elif ch == "\\":
            escaped = True
        elif quote:
            if ch == quote:
                quote = ""
        elif ch in "'\"":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            if depth == 0:
                if ch != ")":
                    return None
                args.append(text[start:index].strip())
                return args, index + 1
            depth -= 1
        elif ch == "," and depth == 0:
            args.append(text[start:index].strip())
            start = index + 1
        index += 1
    return None


def _eval_concat_arg(raw: str, variables: dict[str, str]) -> str | None:
    value = raw.strip()
    if not value:
        return None
    if value[0] in "'\"":
        parsed = _read_js_string(value, 0)
        if parsed and _skip_ws(value, parsed[1]) == len(value):
            return parsed[0]
        return None
    if re.fullmatch(r"\d+", value):
        return value
    base = re.sub(r"\.(?:toString|trim)\(\)$", "", value)
    base = re.sub(r"\.padStart\(\s*\d+\s*,\s*['\"]0['\"]\s*\)$", "", base)
    if re.fullmatch(r"[A-Za-z_$][\w$]*", base) and base in variables:
        return variables[base]
    return None


def _destructuring_maps(text: str) -> list[dict[str, str]]:
    """List JS destructured local maps, e.g. {media_type:a,id:s}=e."""
    aliases = {
        "media_type": "media_type", "mediaType": "media_type", "type": "media_type",
        "id": "id", "tmdb_id": "id", "tmdbId": "id",
        "imdb_id": "imdb_id", "imdbId": "imdb_id", "imdb": "imdb_id",
        "season": "season", "season_number": "season",
        "episode": "episode", "episode_number": "episode",
    }
    maps: list[dict[str, str]] = []
    seen: set[tuple[tuple[str, str], ...]] = set()
    for match in re.finditer(r"\{([^{}]{0,500})\}\s*=\s*[A-Za-z_$][\w$]*", text):
        mapping: dict[str, str] = {}
        for part in match.group(1).split(","):
            part = part.strip()
            if not part:
                continue
            alias = re.fullmatch(r"([A-Za-z_$][\w$]*)\s*:\s*([A-Za-z_$][\w$]*)", part)
            short = re.fullmatch(r"([A-Za-z_$][\w$]*)", part)
            field, var = (alias.group(1), alias.group(2)) if alias else (
                (short.group(1), short.group(1)) if short else ("", "")
            )
            canonical = aliases.get(field)
            if canonical and var:
                mapping[var] = canonical
        if not mapping:
            continue
        key = tuple(sorted(mapping.items()))
        if key in seen:
            continue
        seen.add(key)
        maps.append(mapping)
    maps.sort(key=lambda value: (-len(value), sorted(value.items())))
    return maps


def _destructuring_variables(text: str) -> dict[str, str]:
    maps = _destructuring_maps(text)
    return maps[0] if maps else {}


def _variables_for_fixture(mapping: dict[str, str], fixture: dict[str, Any]) -> dict[str, str]:
    values = {
        "media_type": str(fixture.get("mediaType") or "movie"),
        "id": str(fixture.get("tmdbId") or ""),
        "imdb_id": str(fixture.get("imdbId") or ""),
        "season": str(fixture.get("season") or 1),
        "episode": str(fixture.get("episode") or 1),
    }
    return {var: values.get(field, "") for var, field in mapping.items()}


def _concat_urls(text: str, variables: dict[str, str]) -> list[str]:
    out: list[str] = []
    pos = 0
    pattern = re.compile(r"([\"'])(https?://[^\"'\s\\]{1,600})\1")
    while True:
        match = pattern.search(text, pos)
        if not match:
            break
        pos = match.end()
        value = match.group(2)
        index = _skip_ws(text, match.end())
        if not text.startswith(".concat(", index):
            if not any(ext in value.lower() for ext in (".m3u8", ".mp4")):
                continue
            out.append(value)
            continue
        result = _read_js_string(text, match.start())
        if not result:
            continue
        base, after = result
        cursor = _skip_ws(text, after)
        pieces: list[str] = [base]
        ok = True
        while text.startswith(".concat(", cursor):
            parsed = _parse_call_args(text, cursor + len(".concat"))
            if not parsed:
                ok = False
                break
            args, end = parsed
            for arg in args:
                evaluated = _eval_concat_arg(arg, variables)
                if evaluated is None:
                    ok = False
                    break
                pieces.append(evaluated)
            if not ok:
                break
            cursor = _skip_ws(text, end)
        if ok and all(pieces):
            out.append("".join(pieces))
    return out


def _clean_url(value: Any, base: str, *, allow_asset: bool = False) -> str:
    text = html.unescape(str(value or "")).strip()
    if not text or text.startswith(("data:", "javascript:", "about:", "#")):
        return ""
    try:
        resolved = urllib.parse.urljoin(base, text)
        parsed = urllib.parse.urlsplit(resolved)
    except ValueError:
        return ""
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return ""
    if parsed.hostname.lower() in SKIP_HOSTS:
        return ""
    path = parsed.path.lower()
    if not allow_asset and any(path.endswith(suffix) for suffix in SKIP_SUFFIXES):
        return ""
    return urllib.parse.urlunsplit(parsed)


def _looks_like_embed_candidate(url: str) -> bool:
    parsed = urllib.parse.urlsplit(url)
    if not parsed.hostname:
        return False
    if any(ext in parsed.path.lower() for ext in (".m3u8", ".mp4", ".webm")):
        return True
    return True


def _looks_like_source_url(url: str) -> bool:
    parsed = urllib.parse.urlsplit(url)
    if not parsed.hostname:
        return False
    path = parsed.path.lower()
    if any(ext in path for ext in (".m3u8", ".mp4", ".webm")):
        return True
    return bool(SOURCE_HINT.search(parsed.path + "?" + parsed.query))


def _fits_media_type(url: str, media_type: str) -> bool:
    lowered = urllib.parse.unquote(url).lower()
    tv_markers = ("type=tv", "/tv/", "/tv?", "embedtv", "/series", "/serie", "/season", "&season=", "&sa=")
    movie_markers = ("type=movie", "/movie/", "/movie?", "/film/", "/film.php", "embed/movie", "/movies/")
    if media_type == "tv" and any(marker in lowered for marker in movie_markers):
        return False
    if media_type == "movie" and any(marker in lowered for marker in tv_markers):
        return False
    return True


def _unpack_dean_edwards(text: str, limit: int = 8) -> str:
    marker = "eval(function(p,a,c,k,e,d)"
    out: list[str] = []
    pos = 0
    while len(out) < limit:
        start = text.find(marker, pos)
        if start < 0:
            break
        pos = start + len(marker)
        match = re.search(
            r"\}\('([\s\S]*?)',(\d+),(\d+),'([\s\S]*?)'\.split\('\|'\)",
            text[start:start + 600000],
        )
        if not match:
            continue
        payload, radix_s, count_s, words_raw = match.groups()
        try:
            radix, count = int(radix_s), int(count_s)
        except ValueError:
            continue
        if not 1 < radix <= 62 or count <= 0 or count > 20000:
            continue
        words = words_raw.split("|")

        def base36(value: int) -> str:
            digits = "0123456789abcdefghijklmnopqrstuvwxyz"
            if value == 0:
                return "0"
            result = ""
            while value:
                result = digits[value % radix] + result
                value //= radix
            return result

        for index in range(count - 1, -1, -1):
            word = words[index] if index < len(words) else ""
            if not word:
                continue
            token = base36(index)
            if token:
                payload = re.sub(r"\b" + re.escape(token) + r"\b", lambda _m, w=word: w, payload)
        out.append(payload)
    return "\n".join(out)


def _title_candidates(fixture: dict[str, Any]) -> list[str]:
    out: list[str] = []
    values = [fixture.get("title")]
    aliases = fixture.get("aliases")
    if isinstance(aliases, list):
        values.extend(aliases)
    elif isinstance(aliases, str):
        values.append(aliases)
    for value in values:
        normalized = normalize(value)
        if len(normalized) >= 3 and normalized not in out:
            out.append(normalized)
    return out


def _identity_matches(page_html: str, fixture: dict[str, Any]) -> bool:
    haystack = normalize(page_html)
    if not haystack:
        return False
    return any(candidate in haystack for candidate in _title_candidates(fixture))


def _search_query_variants(fixture: dict[str, Any]) -> list[str]:
    out: list[str] = []
    values: list[str] = []
    aliases = fixture.get("aliases")
    if isinstance(aliases, list):
        values.extend(str(item) for item in aliases)
    elif isinstance(aliases, str):
        values.append(aliases)
    title = str(fixture.get("title") or "").strip()
    if title:
        values.append(title.split(":", 1)[0].strip())
        values.append(title)
    for value in sorted(values, key=len):
        cleaned = value.strip()
        if len(cleaned) >= 2 and cleaned not in out:
            out.append(cleaned)
    return out


def _fill_search_template(template: str, query: str, fixture: dict[str, Any]) -> str:
    value = str(template or "").strip()
    for token in ("{query}", "{search}", "{q}", "{title}"):
        value = value.replace(token, urllib.parse.quote_plus(query))
    return _fill_template(value, fixture)


def _search_result_links(search_html: str, search_url: str) -> list[dict[str, Any]]:
    origin = urllib.parse.urlsplit(search_url).netloc.lower()
    out: list[dict[str, Any]] = []
    seen: set[str] = set()
    for match in re.finditer(r"<a\b([^>]*)>([\s\S]{0,300}?)</a>", search_html, re.I):
        attrs, inner = match.group(1), match.group(2)
        href = re.search(r"\bhref\s*=\s*[\"']([^\"']+)[\"']", attrs, re.I)
        if not href:
            continue
        url = _clean_url(href.group(1), search_url)
        if not url:
            continue
        parsed = urllib.parse.urlsplit(url)
        if parsed.netloc.lower() != origin or SEARCH_NAV_SKIP.search(parsed.path.lower()):
            continue
        if "?" in url and re.search(r"[?&](?:s|q)=", url, re.I):
            continue
        if url in seen:
            continue
        seen.add(url)
        text = html.unescape(re.sub(r"<[^>]*>", " ", inner))
        slug = urllib.parse.unquote(parsed.path).replace("-", " ")
        out.append({"url": url, "text": text, "slug": slug})
    return out


def _score_search_link(link: dict[str, Any], candidates: list[str]) -> int:
    anchor = normalize(link.get("text"))
    slug = normalize(link.get("slug"))
    best = 0
    for candidate in candidates:
        if candidate in anchor or candidate in slug:
            best = max(best, 100 + len(candidate))
            continue
        tokens = [token for token in candidate.split() if len(token) >= 3]
        if len(tokens) < 2:
            continue
        haystack = anchor + " " + slug
        matched = sum(1 for token in tokens if token in haystack)
        ratio = matched / len(tokens)
        if ratio >= 0.8:
            best = max(best, int(50 + ratio * 10 + matched))
    return best


def extract_html_sources(page_html: str, page_url: str) -> tuple[list[str], list[str], str]:
    """Return (source URLs, same-origin script URLs, inline script text)."""
    sources: list[str] = []
    scripts: list[str] = []
    inline: list[str] = []
    origin = urllib.parse.urlsplit(page_url).netloc.lower()
    for match in re.finditer(r"<(iframe|video|source|embed|object)\b[^>]*>", page_html, re.I):
        tag = match.group(0)
        for attr in ("src", "data-src", "data-url", "data"):
            value = re.search(r"\b" + attr + r"\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
            if value:
                url = _clean_url(value.group(1), page_url)
                if url and _looks_like_embed_candidate(url):
                    sources.append(url)
    for match in re.finditer(r"<a\b([^>]*)>([\s\S]{0,300}?)</a>", page_html, re.I):
        attrs = match.group(1)
        for attr in ("href", "data-url", "data-src", "data-video", "data-embed", "data-player"):
            value = re.search(r"\b" + attr + r"\s*=\s*[\"']([^\"']+)[\"']", attrs, re.I)
            if not value:
                continue
            url = _clean_url(value.group(1), page_url)
            if not url or url in sources:
                continue
            parsed = urllib.parse.urlsplit(url)
            if parsed.netloc.lower() == origin:
                continue
            target = parsed.path + "?" + parsed.query
            if PLAYER_LINK_HINT.search(target) or PLAYER_LINK_HINT.search(parsed.hostname or ""):
                sources.append(url)
    for match in re.finditer(r"<script\b([^>]*)>([\s\S]*?)</script[^>]*>", page_html, re.I):
        attrs, body = match.group(1), match.group(2)
        src = re.search(r"\bsrc\s*=\s*[\"']([^\"']+)[\"']", attrs, re.I)
        if src:
            resolved = _clean_url(src.group(1), page_url, allow_asset=True)
            if resolved and urllib.parse.urlsplit(resolved).netloc.lower() == origin:
                scripts.append(resolved)
        elif body.strip():
            inline.append(body)
    return sources, scripts, "\n".join(inline)


def _media_urls_from_json(body: str, base_url: str) -> list[str]:
    out: list[str] = []
    try:
        payload = json.loads(body)
    except (ValueError, TypeError):
        return out

    def walk(node: Any, key: str = "") -> None:
        if len(out) >= 12:
            return
        if isinstance(node, dict):
            for child_key, value in node.items():
                walk(value, str(child_key).lower())
        elif isinstance(node, list):
            for value in node[:12]:
                walk(value, key)
        elif isinstance(node, str):
            candidate = node.strip()
            if not re.match(r"https?://", candidate, re.I):
                return
            lowered = urllib.parse.urlsplit(candidate).path.lower()
            if any(ext in lowered for ext in (".m3u8", ".mp4", ".webm")) or key in {
                "file", "src", "url", "source", "link", "stream", "hls", "mp4", "video",
            }:
                cleaned = _clean_url(candidate, base_url)
                if cleaned:
                    out.append(cleaned)

    walk(payload)
    return out


def _json_player_urls(body: str, base_url: str) -> list[str]:
    out: list[str] = []
    try:
        payload = json.loads(body)
    except (ValueError, TypeError):
        return out

    def walk(node: Any, key: str = "") -> None:
        if len(out) >= 8:
            return
        if isinstance(node, dict):
            for child_key, value in node.items():
                walk(value, str(child_key).lower())
        elif isinstance(node, list):
            for value in node[:12]:
                walk(value, key)
        elif isinstance(node, str) and key in {"src", "url", "file", "link", "player", "embed", "iframe"}:
            cleaned = _clean_url(node, base_url)
            if cleaned and not any(ext in cleaned.lower().split("?", 1)[0] for ext in (".m3u8", ".mp4", ".webm")):
                out.append(cleaned)

    walk(payload)
    return out


def _media_urls_from_text(body: str, base_url: str) -> list[str]:
    out: list[str] = []
    full = body + "\n" + _unpack_dean_edwards(body)
    for pattern in (
        r"https?://[^\"'<>\s\\]+\.m3u8[^\"'<>\s\\]*",
        r"https?://[^\"'<>\s\\]+\.mp4[^\"'<>\s\\]*",
        r"https?://[^\"'<>\s\\]+\.webm[^\"'<>\s\\]*",
        r"[\"']?(?:file|src|source)[\"']?\s*[:=]\s*[\"'](https?://[^\"']+)[\"']",
    ):
        for match in re.finditer(pattern, full, re.I):
            value = match.group(1) if match.groups() else match.group(0)
            cleaned = _clean_url(value, base_url)
            if cleaned and cleaned not in out:
                out.append(cleaned)
            if len(out) >= 12:
                return out
    return out


def verify_terminal(
    url: str,
    referer: str,
    *,
    fetcher: Callable[[str, dict[str, str]], dict[str, Any]] = fetch,
    timeout: int = TIMEOUT,
) -> dict[str, Any]:
    headers = {"Referer": referer}
    if not url.lower().split("?", 1)[0].endswith(".m3u8"):
        headers["Range"] = "bytes=0-2047"
    response = fetcher(url, headers) if fetcher is not fetch else fetch(url, headers, timeout=timeout)
    if not response.get("ok"):
        return {"verified": False, "status": response.get("status")}
    body = response.get("body") or ""
    content_type = response.get("contentType") or ""
    head = body.lstrip()[:64]
    if head.startswith("#EXTM3U"):
        return {"verified": True, "mediaKind": "hls", "status": response.get("status")}
    if content_type.startswith("video/") or "kind=mpegurl" in content_type:
        return {"verified": True, "mediaKind": "hls" if "mpegurl" in content_type else "mp4", "status": response.get("status")}
    if "ftyp" in body[:64] or url.lower().split("?", 1)[0].endswith((".mp4", ".webm")):
        return {"verified": True, "mediaKind": "mp4", "status": response.get("status")}
    return {"verified": False, "status": response.get("status")}


def probe_source(
    url: str,
    provider_url: str,
    fixture: dict[str, Any],
    fetcher: Callable[[str, dict[str, str]], dict[str, Any]] = fetch,
    *,
    timeout: int = TIMEOUT,
) -> dict[str, Any]:
    """Bounded player probe; returns terminal media kind without storing stream URLs."""
    started = time.monotonic()
    visited: set[str] = set()
    title_norm = normalize(fixture.get("title") or "")
    identity_hint = False
    first = fetcher(url, {"Referer": provider_url})
    status = int(first.get("status") or 0)
    if not first.get("ok"):
        return {
            "ok": False, "status": status, "mediaKind": "", "identityHint": False,
            "durationMs": int((time.monotonic() - started) * 1000), "error": "source_http_error",
        }
    body = str(first.get("body") or "")
    content_type = str(first.get("contentType") or "").lower()
    final_url = str(first.get("url") or url)
    if title_norm and title_norm in normalize(body):
        identity_hint = True

    direct: list[str] = []
    if body.lstrip().startswith("#EXTM3U"):
        direct.append(final_url)
    elif content_type.startswith("video/") or final_url.lower().split("?", 1)[0].endswith((".mp4", ".webm")):
        direct.append(final_url)
    elif "json" in content_type or body.lstrip().startswith(("{", "[")):
        direct.extend(_media_urls_from_json(body, final_url))
    direct.extend(_media_urls_from_text(body, final_url))

    queue: list[tuple[str, int, str]] = []
    if "json" in content_type or body.lstrip().startswith(("{", "[")):
        for player_url in _json_player_urls(body, final_url):
            if player_url not in visited:
                queue.append((player_url, 0, final_url))
    for match in re.finditer(r"<iframe\b[^>]*>", body, re.I):
        tag = match.group(0)
        for attr in ("src", "data-src"):
            value = re.search(r"\b" + attr + r"\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
            if value:
                nested = _clean_url(value.group(1), final_url)
                if nested and nested not in visited:
                    queue.append((nested, 0, final_url))
        api = re.search(r"\bdata-api\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
        if api:
            api_url = _clean_url(api.group(1), final_url)
            if api_url and api_url not in visited:
                queue.append((api_url, 0, final_url))
    terminal: dict[str, Any] = {}
    checked: set[str] = set()

    def check_candidates(candidates: list[str], referer: str) -> None:
        nonlocal terminal, identity_hint
        for candidate in candidates:
            if terminal or candidate in checked:
                continue
            checked.add(candidate)
            result = verify_terminal(candidate, referer, fetcher=fetcher, timeout=timeout)
            if result.get("verified"):
                terminal = result
                return

    check_candidates(direct, final_url)
    hops = 0
    while queue and not terminal and hops < 12 and queue[0][1] <= MAX_HOPS:
        nested_url, depth, parent = queue.pop(0)
        if nested_url in visited:
            continue
        visited.add(nested_url)
        hops += 1
        nested_response = fetcher(nested_url, {"Referer": parent})
        if not nested_response.get("ok"):
            continue
        nested_body = str(nested_response.get("body") or "")
        nested_type = str(nested_response.get("contentType") or "").lower()
        nested_final = str(nested_response.get("url") or nested_url)
        if title_norm and title_norm in normalize(nested_body):
            identity_hint = True
        candidates: list[str] = []
        if "json" in nested_type or nested_body.lstrip().startswith(("{", "[")):
            candidates.extend(_media_urls_from_json(nested_body, nested_final))
            # AutoEmbed-style JSON can return {src: "https://player/page"}.
            if depth < MAX_HOPS:
                for player_url in _json_player_urls(nested_body, nested_final):
                    if player_url not in visited:
                        queue.append((player_url, depth + 1, nested_final))
        candidates.extend(_media_urls_from_text(nested_body, nested_final))
        check_candidates(candidates, nested_final)
        if depth < MAX_HOPS:
            for match in re.finditer(r"<iframe\b[^>]*>", nested_body, re.I):
                tag = match.group(0)
                for attr in ("src", "data-src"):
                    value = re.search(r"\b" + attr + r"\s*=\s*[\"']([^\"']+)[\"']", tag, re.I)
                    if value:
                        child = _clean_url(value.group(1), nested_final)
                        if child and child not in visited:
                            queue.append((child, depth + 1, nested_final))
            for match in re.finditer(
                r"(?:window\.)?location(?:\.href)?\s*=\s*[\"']([^\"']+)[\"']|"
                r"location\.replace\(\s*[\"']([^\"']+)[\"']",
                nested_body,
                re.I,
            ):
                child = _clean_url(match.group(1) or match.group(2), nested_final)
                if child and child not in visited:
                    queue.append((child, depth + 1, nested_final))

    return {
        "ok": bool(terminal),
        "status": status,
        "mediaKind": terminal.get("mediaKind", "") if terminal else "",
        "identityHint": bool(identity_hint),
        "durationMs": int((time.monotonic() - started) * 1000),
        "error": "" if terminal else "no_verified_terminal_media",
    }


def _template_from_url(url: str, fixture: dict[str, Any]) -> str:
    template = url
    replacements: list[tuple[str, str]] = []
    if fixture.get("imdbId"):
        replacements.append((str(fixture["imdbId"]), "{imdbId}"))
    replacements.append((str(fixture.get("tmdbId") or ""), "{tmdbId}"))
    if str(fixture.get("mediaType") or "movie") == "tv":
        replacements.append((str(fixture.get("season") or 1), "{season}"))
        replacements.append((str(fixture.get("episode") or 1), "{episode}"))
    for value, placeholder in sorted(replacements, key=lambda item: -len(item[0])):
        if not value:
            continue
        template = re.sub(
            r"(?<![A-Za-z0-9])" + re.escape(value) + r"(?![A-Za-z0-9])",
            placeholder,
            template,
        )
    return template


def _fill_template(template: str, fixture: dict[str, Any]) -> str:
    values = {
        "tmdbId": str(fixture.get("tmdbId") or ""),
        "imdbId": str(fixture.get("imdbId") or ""),
        "mediaType": str(fixture.get("mediaType") or "movie"),
        "season": str(fixture.get("season") or 1),
        "episode": str(fixture.get("episode") or 1),
    }
    result = str(template)
    for key, value in values.items():
        result = result.replace("{" + key + "}", urllib.parse.quote(value, safe=""))
    return result


def discover_provider_sources(
    provider_id: str,
    site_base: str,
    fixtures: list[dict[str, Any]],
    *,
    page_template: str = "/movies/{tmdbId}?streaming=true",
    tv_page_template: str = "/tv/{tmdbId}?streaming=true",
    search_template: str = "",
    max_sources: int = MAX_SOURCES,
    max_probes: int = MAX_PROBES,
    timeout: int = TIMEOUT,
    fetcher: Callable[[str, dict[str, str]], dict[str, Any]] = fetch,
) -> dict[str, Any]:
    if not IDENT.fullmatch(str(provider_id or "")):
        raise ValueError("invalid provider id")
    parsed_site = urllib.parse.urlsplit(str(site_base or ""))
    if parsed_site.scheme not in {"http", "https"} or not parsed_site.hostname:
        raise ValueError("site base must be http(s)")
    site_base = urllib.parse.urlunsplit(parsed_site).rstrip("/")
    if not isinstance(fixtures, list) or not fixtures or len(fixtures) > 4:
        raise ValueError("one to four fixtures are required")
    max_sources = max(1, min(int(max_sources), MAX_SOURCES))
    max_probes = max(1, min(int(max_probes), MAX_PROBES))

    fixture_reports: list[dict[str, Any]] = []
    source_stats: dict[str, dict[str, Any]] = {}
    total_discovered = 0
    total_tested = 0
    for raw_fixture in fixtures:
        if not isinstance(raw_fixture, dict):
            raise ValueError("fixture must be an object")
        fixture = dict(raw_fixture)
        media_type = str(fixture.get("mediaType") or "movie").lower()
        if media_type not in {"movie", "tv"}:
            raise ValueError("fixture mediaType must be movie or tv")
        if not re.fullmatch(r"\d+", str(fixture.get("tmdbId") or "")):
            raise ValueError("fixture tmdbId must be numeric")
        fixture["mediaType"] = media_type
        title = str(fixture.get("title") or "").strip()
        template = tv_page_template if media_type == "tv" else page_template
        page_url = site_base + _fill_template(template, fixture)
        page_response = fetcher(page_url, {"Referer": site_base + "/"})
        page_ok = bool(page_response.get("ok"))
        page_html = str(page_response.get("body") or "")
        identity_ok = page_ok and (not title or _identity_matches(page_html, fixture))
        search_used = False
        search_tried = False
        if not identity_ok and search_template and title:
            candidates = _title_candidates(fixture)
            queries = _search_query_variants(fixture)[:2]
            result_urls: list[str] = []
            for query in queries:
                search_url = site_base + _fill_search_template(search_template, query, fixture)
                search_tried = True
                search_response = fetcher(search_url, {"Referer": site_base + "/"})
                if not search_response.get("ok"):
                    continue
                scored: list[tuple[int, str]] = []
                for link in _search_result_links(str(search_response.get("body") or ""), str(search_response.get("url") or search_url)):
                    score = _score_search_link(link, candidates)
                    if score > 0:
                        scored.append((score, link["url"]))
                scored.sort(key=lambda row: (-row[0], row[1]))
                for _score, url in scored[:3]:
                    if url not in result_urls:
                        result_urls.append(url)
                if result_urls:
                    break
            for candidate_url in result_urls[:2]:
                candidate_response = fetcher(candidate_url, {"Referer": site_base + "/"})
                candidate_html = str(candidate_response.get("body") or "")
                if candidate_response.get("ok") and _identity_matches(candidate_html, fixture):
                    page_url = candidate_url
                    page_response = candidate_response
                    page_ok = True
                    page_html = candidate_html
                    identity_ok = True
                    search_used = True
                    break
        report: dict[str, Any] = {
            "fixture": {
                "tmdbId": str(fixture["tmdbId"]),
                "mediaType": media_type,
                "season": fixture.get("season"),
                "episode": fixture.get("episode"),
                "title": title,
            },
            "pageStatus": int(page_response.get("status") or 0),
            "pageIdentityVerified": bool(identity_ok),
            "searchTried": bool(search_tried),
            "searchUsed": bool(search_used),
            "discoveredSources": 0,
            "testedSources": 0,
            "workingSources": 0,
        }
        fixture_reports.append(report)
        if not identity_ok:
            report["error"] = "page_identity_not_verified"
            continue

        html_sources, script_urls, inline_scripts = extract_html_sources(page_html, page_url)
        script_texts: list[str] = [inline_scripts] if inline_scripts else []
        for script_url in script_urls[:MAX_SCRIPTS]:
            script_response = fetcher(script_url, {"Referer": page_url})
            if script_response.get("ok") and len(script_texts) < MAX_SCRIPTS + 1:
                script_texts.append(str(script_response.get("body") or "")[:MAX_SCRIPT_BODY])
        page_maps = _destructuring_maps(page_html + "\n" + inline_scripts)

        candidates: list[str] = list(html_sources)
        plain_candidates: list[str] = []
        for script in script_texts:
            local_maps = _destructuring_maps(script) or page_maps
            tried: set[tuple[tuple[str, str], ...]] = set()
            for mapping in local_maps + page_maps:
                key = tuple(sorted(mapping.items()))
                if not key or key in tried:
                    continue
                tried.add(key)
                variables = _variables_for_fixture(mapping, fixture)
                candidates.extend(_concat_urls(script, variables))
            for match in re.finditer(r"https?://[^\"'\s<>\\]{6,500}", script):
                cleaned = _clean_url(match.group(0), page_url)
                if cleaned and _looks_like_source_url(cleaned):
                    plain_candidates.append(cleaned)
        candidates.extend(plain_candidates)
        deduped: list[str] = []
        seen_local: set[str] = set()
        for candidate in candidates:
            cleaned = _clean_url(candidate, page_url)
            if not cleaned or cleaned in seen_local:
                continue
            seen_local.add(cleaned)
            if not _fits_media_type(cleaned, media_type):
                continue
            deduped.append(cleaned)
        deduped.sort(key=lambda source_url: 0 if "{tmdbId}" in _template_from_url(source_url, fixture) or "{imdbId}" in _template_from_url(source_url, fixture) else 1)
        report["discoveredSources"] = len(deduped)
        total_discovered += len(deduped)

        tested = 0
        working = 0
        for source_url in deduped[:max_sources]:
            if tested >= max_probes:
                break
            template_key = _template_from_url(source_url, fixture)
            entry = source_stats.setdefault(template_key, {
                "template": template_key,
                "host": urllib.parse.urlsplit(source_url).hostname or "",
                "mediaKind": "",
                "identityHint": False,
                "successFixtures": [],
                "failureFixtures": [],
                "attempts": 0,
            })
            tested += 1
            total_tested += 1
            entry["attempts"] += 1
            result = probe_source(source_url, page_url, fixture, fetcher, timeout=timeout)
            fixture_key = f"{media_type}:{fixture['tmdbId']}"
            entry["lastStatus"] = int(result.get("status") or 0)
            entry["lastError"] = str(result.get("error") or "")
            if result.get("ok"):
                working += 1
                entry["mediaKind"] = entry["mediaKind"] or result.get("mediaKind", "")
                entry["identityHint"] = bool(entry["identityHint"] or result.get("identityHint"))
                if fixture_key not in entry["successFixtures"]:
                    entry["successFixtures"].append(fixture_key)
            else:
                if fixture_key not in entry["failureFixtures"]:
                    entry["failureFixtures"].append(fixture_key)
        report["testedSources"] = tested
        report["workingSources"] = working

    working_sources: list[dict[str, Any]] = []
    for row in source_stats.values():
        if not row["successFixtures"]:
            continue
        total = len(row["successFixtures"]) + len(row["failureFixtures"])
        row["successRatio"] = round(len(row["successFixtures"]) / max(1, total), 3)
        row["kindRank"] = 0 if row["mediaKind"] == "hls" else 1 if row["mediaKind"] == "mp4" else 2
        working_sources.append(row)
    working_sources.sort(
        key=lambda row: (
            -len(row["successFixtures"]),
            row["kindRank"],
            not row["identityHint"],
            row["host"],
            row["template"],
        )
    )
    failed_sources = [
        {
            "template": row["template"],
            "host": row["host"],
            "attempts": row["attempts"],
            "failureFixtures": row["failureFixtures"],
            "lastStatus": row.get("lastStatus", 0),
            "lastError": row.get("lastError", ""),
        }
        for row in source_stats.values()
        if not row["successFixtures"]
    ]
    failed_sources.sort(key=lambda row: (row["host"], row["template"]))
    recommended = [row["template"] for row in working_sources[:8]]
    suggested_options: dict[str, Any] = {
        "provider": str(provider_id),
        "name": str(provider_id).replace("-", " ").title(),
        "siteBase": site_base,
        "pageTemplate": page_template,
        "tvPageTemplate": tv_page_template,
        "sourceTemplates": recommended[:4],
        "maxSources": max(4, min(12, len(recommended) or 4)),
        "maxStreams": 3,
        "dynamicSources": True,
        "timeoutMs": max(3000, min(15000, timeout * 1000)),
    }
    if search_template:
        suggested_options["searchTemplate"] = search_template
    suggested_lego = {
        "script": "scripts/provider_patches/embed_source_discovery_runtime_v1.py",
        "options": suggested_options,
    }
    return {
        "schemaVersion": 1,
        "kind": "brain-provider-source-discovery",
        "authority": "brain-diagnostic-only",
        "providerId": str(provider_id),
        "siteBase": site_base,
        "pageTemplate": page_template,
        "tvPageTemplate": tv_page_template,
        "searchTemplate": search_template,
        "fixtures": fixture_reports,
        "discoveredSourceCount": total_discovered,
        "testedSourceCount": total_tested,
        "workingSources": working_sources,
        "failedSources": failed_sources[:32],
        "recommendedSourceTemplates": recommended,
        "suggestedLego": suggested_lego,
        "independentNetworkNotOfficialClient": True,
        "generatedByBrain": True,
        "validatedRepair": False,
        "candidateMutationAllowed": False,
        **{flag: False for flag in AUTHORITY_FLAGS},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--provider", required=True)
    parser.add_argument("--site", required=True)
    parser.add_argument("--fixtures", type=Path, required=True,
                        help="JSON array of {tmdbId, mediaType, title, season?, episode?, imdbId?}")
    parser.add_argument("--page-template", default="/movies/{tmdbId}?streaming=true")
    parser.add_argument("--tv-page-template", default="/tv/{tmdbId}?streaming=true")
    parser.add_argument("--search-template", default="")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--max-sources", type=int, default=MAX_SOURCES)
    parser.add_argument("--max-probes", type=int, default=MAX_PROBES)
    parser.add_argument("--timeout", type=int, default=TIMEOUT)
    args = parser.parse_args()
    fixtures = json.loads(args.fixtures.read_text(encoding="utf-8"))
    report = discover_provider_sources(
        args.provider,
        args.site,
        fixtures,
        page_template=args.page_template,
        tv_page_template=args.tv_page_template,
        search_template=args.search_template,
        max_sources=args.max_sources,
        max_probes=args.max_probes,
        timeout=args.timeout,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(
        "FIELD_BRAIN_PROVIDER_SOURCE_DISCOVERY "
        f"provider={report['providerId']} discovered={report['discoveredSourceCount']} "
        f"tested={report['testedSourceCount']} working={len(report['workingSources'])} "
        "authority=false publication=false"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
