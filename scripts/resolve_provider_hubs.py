#!/usr/bin/env python3
"""Resolve provider address sources into validated terminal routes.

The registry supports several complementary discovery methods:
- official address hubs and wikis;
- public Telegram address channels;
- redirector pages;
- curated direct candidates;
- bounded public search-engine fallback (deep mode only);
- persistent last-known-good domain history.

A hub, search result page or Telegram page is never persisted as the provider
itself. Every terminal candidate is validated first. Search-only discoveries
require confirmation on two consecutive runs before they may replace a known
route. When discovery is inconclusive, the current last-known-good route is
retained rather than being overwritten.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import html
import ipaddress
import json
import re
import ssl
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Iterable

ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "provider-overrides.json"
HUBS_PATH = ROOT / "provider-hubs.json"
HISTORY_PATH = ROOT / "provider-domain-history.json"
UA = "NuvioProviderDomainResolver/5.20 (+https://github.com/niakw/niakw-nuvio-providers-group-1-0)"
SOCIAL_HOST_SUFFIXES = (
    "telegram.org", "t.me", "discord.gg", "discord.com", "facebook.com",
    "x.com", "twitter.com", "youtube.com", "youtu.be", "instagram.com",
)
SEARCH_HOST_SUFFIXES = (
    "yandex.com", "yandex.fr", "yandex.ru", "duckduckgo.com", "google.com",
    "bing.com", "search.yahoo.com",
)
INFRASTRUCTURE_HOST_SUFFIXES = (
    "cloudflare.com", "github.com", "githubusercontent.com", "jsdelivr.net",
    "gstatic.com", "googleapis.com", "cdnjs.com", "unpkg.com",
)


def host_matches_suffixes(hostname: str, suffixes: Iterable[str]) -> bool:
    """Match a DNS suffix only on a label boundary.

    Raw str.endswith("x.com") incorrectly classifies kehflix.com as X/Twitter.
    Exact host equality or a preceding dot is required for every domain suffix.
    """
    value = str(hostname or "").casefold().strip(".")
    if not value:
        return False
    for raw_suffix in suffixes:
        suffix = str(raw_suffix or "").casefold().strip(".")
        if suffix and (value == suffix or value.endswith("." + suffix)):
            return True
    return False


PARKING_MARKERS = (
    "domain is for sale", "buy this domain", "domain parked", "sedo domain parking",
    "this domain may be for sale", "website is under construction",
)
HUB_MARKERS = (
    "liste des adresses", "address hub", "hub d’accès", "hub d'acces",
    "nouvelle adresse officielle", "adresse officielle active", "domaines historiques",
)
SEARCH_CHALLENGE_MARKERS = (
    "captcha", "verify you are human", "unusual traffic", "robot check",
    "smart captcha", "are you not a robot",
)
FORBIDDEN_TERMINAL_FILE_SUFFIXES = (
    # Windows executables / installers / scripts
    ".exe", ".msi", ".msix", ".msixbundle", ".appx", ".appxbundle", ".com", ".scr",
    ".cpl", ".dll", ".sys", ".bat", ".cmd", ".ps1",
    # Android / iOS packages
    ".apk", ".apks", ".xapk", ".aab", ".ipa",
    # macOS / Linux packages and executables
    ".dmg", ".pkg", ".mpkg", ".appimage", ".deb", ".rpm", ".snap", ".flatpak",
    ".flatpakref", ".flatpakrepo", ".run", ".bin", ".elf", ".so", ".dylib",
    ".sh", ".bash", ".zsh",
    # Disk / VM / firmware images
    ".iso", ".img", ".vhd", ".vhdx", ".vmdk", ".qcow", ".qcow2", ".sparseimage",
    ".sparsebundle", ".rom", ".firmware", ".hex",
    # Archives / packaged payloads
    ".zip", ".rar", ".7z", ".tar", ".tgz", ".tbz", ".tbz2", ".txz", ".gz", ".bz2",
    ".xz", ".zst", ".jar", ".war", ".ear",
    # Direct media / playlists / documents / static assets are not site origins.
    ".m3u8", ".mpd", ".mp4", ".mkv", ".avi", ".mov", ".webm", ".m2ts", ".mp3",
    ".m4a", ".aac", ".flac", ".wav", ".pdf", ".png", ".jpg", ".jpeg", ".gif",
    ".webp", ".svg", ".ico", ".woff", ".woff2", ".ttf", ".otf", ".js", ".mjs", ".cjs",
)
FORBIDDEN_TERMINAL_CONTENT_TYPES = (
    "application/octet-stream",
    "application/vnd.android.package-archive",
    "application/zip",
    "application/x-7z-compressed",
    "application/x-rar-compressed",
    "application/x-apple-diskimage",
    "application/x-msdownload",
    "application/x-msi",
    "application/pdf",
)


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat()


def load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def atomic_write_json(path: Path, payload: Any) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    temp.replace(path)


def host(url: str) -> str:
    return (urllib.parse.urlparse(str(url)).hostname or "").lower().strip(".")


def _rewrite_mapped_domain_url(value: object, rewrites: dict[str, str]) -> object:
    if not isinstance(value, str) or not is_http_url(value):
        return value
    try:
        parsed = urllib.parse.urlparse(value)
    except ValueError:
        return value
    source_host = str(parsed.hostname or "").casefold()
    target_host = rewrites.get(source_host)
    if not target_host or target_host == source_host:
        return value
    port = f":{parsed.port}" if parsed.port else ""
    return urllib.parse.urlunparse((
        parsed.scheme or "https",
        target_host + port,
        parsed.path,
        parsed.params,
        parsed.query,
        parsed.fragment,
    )).rstrip("/")


def _rewrite_mapped_domain_list(values: object, rewrites: dict[str, str]) -> tuple[object, bool]:
    if not isinstance(values, list):
        return values, False
    output: list[Any] = []
    seen: set[str] = set()
    changed = False
    for raw in values:
        rewritten = _rewrite_mapped_domain_url(raw, rewrites)
        if rewritten != raw:
            changed = True
        identity = json.dumps(rewritten, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        if identity in seen:
            changed = True
            continue
        seen.add(identity)
        output.append(rewritten)
    return output, changed


def compact(value: str) -> str:
    folded = unicodedata.normalize("NFKD", str(value).casefold())
    folded = "".join(char for char in folded if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]", "", folded)


def canonical_provider_id(value: str) -> str:
    return re.sub(r"[^a-z0-9.-]+", "-", str(value).casefold()).strip(".-").replace("_", "-")


def is_http_url(value: Any) -> bool:
    if not isinstance(value, str):
        return False
    raw = value.strip()
    if not raw.lower().startswith(("http://", "https://")):
        return False
    # Hub pages frequently embed JS/template URL constructors. They are address
    # recipes, never concrete provider terminals and must not enter the registry.
    if any(token in raw for token in ("${", "{{", "}}", "<%", "%>")) or "{" in raw or "}" in raw:
        return False
    parsed = urllib.parse.urlparse(raw)
    hostname = str(parsed.hostname or "").strip().lower()
    return bool(hostname) and not any(char in hostname for char in ("$", "{", "}"))


def is_public_url(url: str) -> bool:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in {"http", "https"} or not parsed.hostname:
        return False
    hostname = parsed.hostname.strip(".").lower()
    if hostname in {"localhost", "localhost.localdomain"} or hostname.endswith(".local"):
        return False
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        return True
    return not (address.is_private or address.is_loopback or address.is_link_local or address.is_reserved or address.is_multicast)


def is_provider_terminal_site_url(url: str) -> bool:
    """Return True only for a public HTTP(S) URL suitable as provider site origin."""
    if not is_public_url(url):
        return False
    parsed = urllib.parse.urlparse(str(url))
    path = urllib.parse.unquote(parsed.path or "").casefold().rstrip("/")
    return not any(path.endswith(suffix) for suffix in FORBIDDEN_TERMINAL_FILE_SUFFIXES)


def is_forbidden_terminal_content_type(content_type: str) -> bool:
    value = str(content_type or "").split(";", 1)[0].strip().casefold()
    return (
        value.startswith(("audio/", "video/", "image/", "font/"))
        or value in FORBIDDEN_TERMINAL_CONTENT_TYPES
    )


def fetch(url: str, timeout: float = 10.0) -> tuple[int, str, str, dict[str, str]]:
    if not is_public_url(url):
        raise ValueError(f"unsafe or unsupported URL: {url}")
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": UA,
            "Accept": "text/html,application/xhtml+xml,application/json,text/plain,*/*;q=0.6",
            "Accept-Language": "fr-FR,fr;q=0.9,en-US;q=0.7,en;q=0.6",
            "Cache-Control": "no-cache",
            "DNT": "1",
            "Upgrade-Insecure-Requests": "1",
        },
    )
    context = ssl.create_default_context()
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            raw = response.read(2_000_000)
            charset = response.headers.get_content_charset() or "utf-8"
            return response.status, response.geturl(), raw.decode(charset, errors="replace"), dict(response.headers.items())
    except urllib.error.HTTPError as exc:
        body = exc.read(300_000).decode("utf-8", errors="replace")
        return exc.code, exc.geturl(), body, dict(exc.headers.items())


def aliases_for(provider_id: str, cfg: dict[str, Any]) -> list[str]:
    values = [provider_id, *(cfg.get("aliases") or []), *(cfg.get("terminal_aliases") or [])]
    return sorted({compact(value) for value in values if compact(value)})


def exact_allowed_hosts(cfg: dict[str, Any]) -> set[str]:
    values: list[str] = []
    values.extend(str(item) for item in cfg.get("allowed_terminal_hosts") or [])
    values.extend(str(item) for item in cfg.get("known_hosts") or [])
    for url in cfg.get("direct_candidates") or []:
        values.append(host(str(url)))
    for url in cfg.get("historical_terminal_candidates") or []:
        values.append(host(str(url)))
    fallback = cfg.get("direct_fallback")
    if fallback:
        values.append(host(str(fallback)))
    return {item.lower().strip(".") for item in values if item}


def allowed_by_host_pattern(hostname: str, cfg: dict[str, Any]) -> bool:
    for raw_pattern in cfg.get("allowed_terminal_host_patterns") or []:
        pattern = str(raw_pattern).strip()
        if not pattern or len(pattern) > 240:
            continue
        try:
            if re.fullmatch(pattern, hostname, re.I):
                return True
        except re.error:
            continue
    return False


def _versioned_brand_stem(value: str) -> str:
    """Return a stable brand stem only for explicit trailing MMYY-like revisions.

    This is intentionally narrow: exactly four trailing digits and a long
    alphanumeric stem. It lets recurring address generations such as
    1jour1film0626 -> 1jour1film1126 remain same-brand without treating unrelated
    redirect destinations as provider authority.
    """
    token = compact(value)
    match = re.fullmatch(r"(.{6,}?)(\d{4})", token)
    if not match:
        return ""
    digits = match.group(2)
    month = int(digits[:2])
    year = int(digits[2:])
    if not (1 <= month <= 12 and 20 <= year <= 39):
        return ""
    return match.group(1)


def same_brand(provider_id: str, candidate: str, cfg: dict[str, Any]) -> bool:
    hostname = host(candidate)
    if not hostname:
        return False
    if hostname in exact_allowed_hosts(cfg) or allowed_by_host_pattern(hostname, cfg):
        return True
    labels = [compact(part) for part in hostname.split(".") if part]
    aliases = aliases_for(provider_id, cfg)
    if any(alias in label or label in alias for alias in aliases for label in labels if len(label) >= 3):
        return True
    # Some providers encode a rolling month/year revision in the hostname. The
    # stable alphanumeric stem is accepted only when BOTH sides carry a four-digit
    # suffix. Cross-brand redirects remain rejected.
    alias_stems = {_versioned_brand_stem(alias) for alias in aliases}
    alias_stems.discard("")
    label_stems = {_versioned_brand_stem(label) for label in labels}
    label_stems.discard("")
    return bool(alias_stems & label_stems)


def _decode_search_redirect(url: str) -> str:
    parsed = urllib.parse.urlparse(html.unescape(url))
    query = urllib.parse.parse_qs(parsed.query)
    for key in ("uddg", "url", "u", "target", "r"):
        value = query.get(key, [None])[0]
        if value and str(value).startswith(("http://", "https://")):
            return urllib.parse.unquote(str(value))
    return url




class _TelegramPublicParser(HTMLParser):
    """Collect links together with the numeric Telegram post containing them.

    Public Telegram pages expose stable ``data-post=channel/message_id`` values.
    Using the message id is safer than assuming that raw document order always
    corresponds to publication order (pinned posts and partial pages can alter it).
    """

    def __init__(self, base: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base
        self._context_stack: list[tuple[str, int | None]] = []
        self._current_message_id: int | None = None
        self._anchor: dict[str, Any] | None = None
        self._message_text: dict[int, list[str]] = {}
        self.rows: list[dict[str, Any]] = []
        self._index = 0

    @staticmethod
    def _post_id(attrs: dict[str, str | None]) -> int | None:
        value = str(attrs.get("data-post") or "")
        match = re.search(r"/(\d+)(?:$|[?#])", value)
        return int(match.group(1)) if match else None

    def handle_starttag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        attrs = dict(attrs_list)
        previous = self._current_message_id
        message_id = self._post_id(attrs) or previous
        if tag.casefold() not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            self._context_stack.append((tag.casefold(), previous))
        self._current_message_id = message_id
        if tag.casefold() == "a" and attrs.get("href"):
            self._anchor = {
                "url": urllib.parse.urljoin(self.base, html.unescape(str(attrs["href"]))),
                "label_parts": [],
                "message_id": message_id,
                "document_index": self._index,
            }
            self._index += 1

    def handle_startendtag(self, tag: str, attrs_list: list[tuple[str, str | None]]) -> None:
        # Self-closing tags do not alter the inherited message context.
        if tag.casefold() == "a":
            self.handle_starttag(tag, attrs_list)
            self.handle_endtag(tag)

    def handle_data(self, data: str) -> None:
        text = re.sub(r"\s+", " ", data).strip()
        if not text:
            return
        if self._current_message_id is not None:
            self._message_text.setdefault(self._current_message_id, []).append(text)
        if self._anchor is not None:
            self._anchor["label_parts"].append(text)

    def handle_endtag(self, tag: str) -> None:
        if tag.casefold() == "a" and self._anchor is not None:
            url = _decode_search_redirect(str(self._anchor["url"]))
            if url.startswith(("http://", "https://")):
                self.rows.append({
                    "url": url,
                    "label": " ".join(self._anchor["label_parts"]).strip(),
                    "message_id": self._anchor["message_id"],
                    "document_index": self._anchor["document_index"],
                })
            self._anchor = None
        lowered = tag.casefold()
        while self._context_stack:
            opened, previous = self._context_stack.pop()
            if opened == lowered:
                self._current_message_id = previous
                break

    def finalized_rows(self) -> list[dict[str, Any]]:
        for row in self.rows:
            message_id = row.get("message_id")
            row["context"] = " ".join(self._message_text.get(message_id, []))[:4000] if message_id is not None else ""
        return self.rows


def telegram_links(document: str, base: str) -> list[dict[str, Any]]:
    parser = _TelegramPublicParser(base)
    try:
        parser.feed(document)
        parser.close()
    except Exception:
        # Public Telegram HTML occasionally contains malformed fragments. The
        # generic link parser remains available as a conservative fallback.
        return []
    seen: set[tuple[str, int | None]] = set()
    output: list[dict[str, Any]] = []
    for row in parser.finalized_rows():
        normalized = str(row.get("url") or "").rstrip("/")
        key = (normalized, row.get("message_id"))
        if not normalized or key in seen:
            continue
        seen.add(key)
        row["url"] = normalized
        output.append(row)
    return output


def _anchor_context_label(document: str, match: re.Match[str], anchor_text: str) -> str:
    """Keep strong nearby address semantics without bleeding across link cards.

    Many address hubs render the canonical domain in text immediately before a
    CTA whose own label is only "Entrer".  The previous implementation sampled a
    wide symmetric window, so a following backup card could inherit "principal"
    and a backup link could inherit the previous primary card.  Bound the context
    to text introduced since the previous anchor and ending at the current anchor.
    """
    search_floor = max(0, match.start() - 1600)
    left = max(search_floor, match.start() - 900)
    lowered = document.casefold()
    previous_anchor_end = lowered.rfind("</a", search_floor, match.start())
    if previous_anchor_end >= 0:
        previous_close = document.find(">", previous_anchor_end, match.start())
        if previous_close >= 0:
            left = max(left, previous_close + 1)

    window = document[left:match.end()]
    plain = re.sub(r"<[^>]+>", " ", html.unescape(window))
    plain = re.sub(r"\s+", " ", plain).strip()
    folded = compact(plain)
    positive = (
        "accesprincipal", "adresseverifiee", "adresseverifie", "verifiedaddress",
        "verifiedonline", "enligne", "actif", "active", "adresseactive", "domaineactif",
        "plateformeprincipale", "versionprincipale",
        "principal", "primary", "current", "actuel", "officiel", "official",
    )
    negative = (
        "backup", "secours", "miroir", "mirror", "alternative", "fallback",
        "indisponibilite", "indisponible", "old", "ancien",
    )
    markers: list[str] = []
    for token in positive:
        if token in folded:
            markers.append(token)
    for token in negative:
        if token in folded:
            markers.append(token)
    if not markers:
        return anchor_text
    return (anchor_text + " " + " ".join(markers)).strip()

def links(document: str, base: str) -> list[tuple[str, str, int]]:
    output: list[tuple[str, str, int]] = []
    pattern = re.compile(r"<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>([\s\S]*?)</a>", re.I)
    for index, match in enumerate(pattern.finditer(document)):
        href, label = match.group(1), match.group(2)
        text = re.sub(r"<[^>]+>", " ", html.unescape(label))
        text = re.sub(r"\s+", " ", text).strip()
        text = _anchor_context_label(document, match, text)
        url = urllib.parse.urljoin(base, html.unescape(href))
        url = _decode_search_redirect(url)
        if url.startswith(("http://", "https://")):
            output.append((url, text, index))
    decoded = html.unescape(document).replace("\\/", "/")
    dynamic_patterns = [
        r"https?://[a-z0-9.-]+(?:/[A-Za-z0-9_./?=&%+#~:@-]*)?",
        r"(?:href|url|officialUrl|official_url|currentUrl|current_url|target|destination)\s*[:=]\s*[\"'](https?://[^\"']+)",
        r"(?:window\.)?location(?:\.href)?\s*=\s*[\"'](https?://[^\"']+)",
        r"content=[\"'][^\"']*url=(https?://[^\"'; ]+)",
    ]
    offset = len(output)
    for pattern_value in dynamic_patterns:
        for match in re.findall(pattern_value, decoded, re.I):
            url = match if isinstance(match, str) else match[0]
            url = _decode_search_redirect(url.rstrip("\\"))
            output.append((url, "dynamic terminal URL", offset))
            offset += 1
    seen: set[str] = set()
    unique: list[tuple[str, str, int]] = []
    for url, label, index in output:
        normalized = url.rstrip("/")
        if normalized not in seen:
            seen.add(normalized)
            unique.append((url, label, index))
    return unique


def _linked_telegram_address_sources(
    provider_id: str,
    cfg: dict[str, Any],
    document: str,
    base_url: str,
) -> list[dict[str, Any]]:
    """Discover bounded official Telegram address feeds linked by a trusted hub.

    The link is discovery evidence only on this run. Domain Refresh may persist
    it as a fallback source, but it cannot publish a terminal through that newly
    discovered channel until a later run observes it as configured authority.
    """
    aliases = aliases_for(provider_id, cfg)
    output: list[dict[str, Any]] = []
    seen: set[str] = set()
    for url, label, index in links(document, base_url):
        hostname = host(url)
        if not host_matches_suffixes(hostname, ("t.me", "telegram.me")):
            continue
        normalized = url.rstrip("/")
        if normalized in seen:
            continue
        folded = compact(f"{url} {label}")
        brand_signal = any(alias and alias in folded for alias in aliases)
        address_signal = (
            "telegram" in folded
            and any(
                token in folded
                for token in (
                    "officiel", "official", "adresse", "address",
                    "canal", "channel", "domaine", "domain", "annonce",
                )
            )
        )
        if not brand_signal and not address_signal:
            continue
        seen.add(normalized)
        output.append({
            "type": "telegram_public",
            "url": normalized,
            "resolver": "latest_telegram_domain",
            "role": "fallback",
            "priority": 90,
            "purpose": "Official address fallback discovered from authoritative hub link",
            "document_index": index,
            "label": label,
        })
        if len(output) >= 2:
            break
    return output


def _default_source_type(url: str, resolver: str) -> str:
    hostname = host(url)
    if host_matches_suffixes(hostname, ("t.me", "telegram.me")) or resolver in {"latest_telegram_domain", "telegram_description"}:
        return "telegram_public"
    if resolver == "redirect":
        return "redirect"
    return "hub"


def _search_query_from_legacy(value: str) -> str | None:
    text = str(value).strip()
    if not text or is_http_url(text):
        return None
    match = re.search(r"(?:terme suivant[^:]*:|recherche[^:]*:)\s*(.+)$", text, re.I)
    return (match.group(1) if match else text).strip().strip('"')


def merge_hub_registry(config: dict[str, Any]) -> dict[str, dict[str, Any]]:
    merged = {
        canonical_provider_id(key): dict(value)
        for key, value in (config.get("official_domain_hubs") or {}).items()
        if isinstance(value, dict)
    }
    registry = load_json(HUBS_PATH, {"providers": {}})
    providers = registry.get("providers") or {}
    if isinstance(providers, list):
        providers = {str(row.get("id")): row for row in providers if isinstance(row, dict) and row.get("id")}
    if not isinstance(providers, dict):
        raise ValueError("provider-hubs.json providers must be an object or array")

    for raw_id, row in providers.items():
        if not isinstance(row, dict):
            continue
        provider_id = canonical_provider_id(raw_id)
        target = merged.setdefault(provider_id, {})
        target.setdefault("aliases", row.get("aliases") or [provider_id])
        target.setdefault("terminal_aliases", row.get("terminal_aliases") or [])
        target.setdefault("resolver", row.get("resolver") or "official_outbound")
        target.setdefault("official_link_labels", row.get("official_link_labels") or [
            "Entrer", "Accéder", "Accedez", "site officiel", "adresse officielle", "ouvrir",
            "website", "click here", "go to homepage", "watch now", "visit now",
        ])
        target.setdefault("require_api_validation", bool(row.get("require_api_validation", False)))
        target.setdefault("persist_official_site_without_api", True)
        target.setdefault("manifest_status", row.get("manifest_status"))
        target.setdefault("blocked_hosts", row.get("blocked_hosts") or [])
        target.setdefault("allowed_terminal_host_patterns", row.get("allowed_terminal_host_patterns") or [])
        target.setdefault("terminal_markers", row.get("terminal_markers") or [])
        target.setdefault("search_confirmation_runs", int(row.get("search_confirmation_runs") or 2))
        target.setdefault("legacy_search_refresh", bool(row.get("legacy_search_refresh", False)))
        target.setdefault("search_role", str(row.get("search_role") or "supplementary"))

        sources = [dict(item) for item in (target.get("sources") or []) if isinstance(item, dict)]
        for item in row.get("sources") or []:
            if isinstance(item, dict):
                sources.append(dict(item))

        hub_value = row.get("hub")
        if is_http_url(hub_value):
            target.setdefault("hub", str(hub_value).strip())
            sources.append({
                "type": _default_source_type(str(hub_value), str(row.get("resolver") or target.get("resolver"))),
                "url": str(hub_value).strip(),
                "priority": 100,
            })
        else:
            query = _search_query_from_legacy(str(hub_value or ""))
            if query:
                target.setdefault("search_queries", []).append(query)

        for query in row.get("search_queries") or []:
            if str(query).strip():
                target.setdefault("search_queries", []).append(str(query).strip())
        for query in target.get("search_queries") or []:
            sources.append({"type": "search", "query": query, "priority": 35})

        direct_values: list[str] = []
        direct = row.get("direct")
        if is_http_url(direct):
            direct_value = str(direct).strip()
            direct_values.append(direct_value)
            # Registry current-terminal authority must survive config merging.
            # Without this, direct_authority=explicit_current is silently lost
            # before refresh_authoritative_hub_domains can enforce it.
            target["direct"] = direct_value
        for field in (
            "direct_authority",
            "direct_authority_source",
            "direct_authority_observed_at",
        ):
            value = row.get(field)
            if value not in (None, ""):
                target[field] = value

        explicit_current = str(target.get("direct_authority") or "").strip().casefold() == "explicit_current"
        direct_values.extend(str(item).strip() for item in row.get("direct_candidates") or [] if is_http_url(item))
        if not explicit_current:
            direct_values.extend(str(item).strip() for item in target.get("direct_candidates") or [] if is_http_url(item))
        direct_values = list(dict.fromkeys(direct_values))
        if direct_values:
            target["direct_candidates"] = direct_values
            if explicit_current:
                target["direct_fallback"] = direct_values[0]
            else:
                target.setdefault("direct_fallback", direct_values[0])

        allowed = set() if explicit_current else set(
            str(item) for item in target.get("allowed_terminal_hosts") or [] if item
        )
        allowed.update(str(item) for item in row.get("allowed_terminal_hosts") or [] if item)
        allowed.update(host(url) for url in direct_values if host(url))
        target["allowed_terminal_hosts"] = sorted(allowed)

        dedup_sources: list[dict[str, Any]] = []
        seen_sources: set[tuple[str, str]] = set()
        for source in sources:
            source_type = str(source.get("type") or "hub")
            identity = str(source.get("url") or source.get("query") or "").strip()
            if not identity:
                continue
            key = (source_type, identity)
            if key in seen_sources:
                continue
            seen_sources.add(key)
            source.setdefault("priority", 50)
            dedup_sources.append(source)
        target["sources"] = sorted(dedup_sources, key=lambda item: -int(item.get("priority") or 0))

    # Keep explicit config values authoritative when the registry has no value.
    for provider_id, target in merged.items():
        direct = target.get("direct_fallback")
        candidates = [str(item) for item in target.get("direct_candidates") or [] if is_http_url(item)]
        if is_http_url(direct) and str(direct) not in candidates:
            candidates.insert(0, str(direct))
        target["direct_candidates"] = list(dict.fromkeys(candidates))
        allowed = set(target.get("allowed_terminal_hosts") or [])
        allowed.update(host(url) for url in target["direct_candidates"] if host(url))
        target["allowed_terminal_hosts"] = sorted(allowed)

        # Previous domains and replacement sources are trusted peer candidates,
        # but they still have to pass the same runtime terminal validation as a
        # newly discovered address. This lets the resolver recover automatically
        # when the current/LKG domain starts returning 403/5xx while an older
        # same-provider terminal becomes live again.
        patches = config.get("provider_patches") or {}
        patch = patches.get(provider_id) if isinstance(patches, dict) else None
        if not isinstance(patch, dict) and isinstance(patches, dict):
            patch = next((value for key, value in patches.items() if canonical_provider_id(key) == provider_id and isinstance(value, dict)), {})
        patch = patch if isinstance(patch, dict) else {}
        historical_hosts = {str(item).lower().strip(".") for item in target.get("old_site_hosts") or [] if item}
        for mapping_name in ("replacements", "runtime_domain_replacements"):
            mapping = patch.get(mapping_name)
            if isinstance(mapping, dict):
                historical_hosts.update(str(key).lower().strip(".") for key in mapping if key)
        previous_site = patch.get("official_site")
        if previous_site and host(str(previous_site)):
            historical_hosts.add(host(str(previous_site)))
        blocked = {str(item).lower().strip(".") for item in target.get("blocked_hosts") or [] if item}
        historical = []
        for peer_host in sorted(historical_hosts):
            if not peer_host or peer_host in blocked or host_matches_suffixes(
                peer_host,
                SOCIAL_HOST_SUFFIXES + SEARCH_HOST_SUFFIXES + INFRASTRUCTURE_HOST_SUFFIXES,
            ):
                continue
            candidate = f"https://{peer_host}"
            if candidate.rstrip("/") not in {url.rstrip("/") for url in target["direct_candidates"]}:
                historical.append(candidate)
        target["historical_terminal_candidates"] = historical
        target.setdefault("sources", [])
    return merged


def discovery_source_hosts(cfg: dict[str, Any]) -> set[str]:
    """Hosts used only to discover a provider address; never valid terminals."""
    return {
        host(str(source.get("url")))
        for source in cfg.get("sources") or []
        if source.get("url")
        and str(source.get("type") or "").strip().casefold() in {"hub", "telegram_public"}
        and host(str(source.get("url")))
    }


def candidate_score(provider_id: str, cfg: dict[str, Any], url: str, label: str, index: int, total: int) -> int:
    candidate_host = host(url)
    if not candidate_host or not is_public_url(url):
        return -1
    hub_hosts = discovery_source_hosts(cfg)
    if candidate_host in hub_hosts:
        return -1
    if host_matches_suffixes(
        candidate_host,
        SOCIAL_HOST_SUFFIXES + SEARCH_HOST_SUFFIXES + INFRASTRUCTURE_HOST_SUFFIXES,
    ):
        return -1
    if candidate_host in {str(item).lower() for item in cfg.get("blocked_hosts") or []}:
        return -1
    normalized = compact(label)
    labels = [compact(str(value)) for value in (cfg.get("official_link_labels") or [])]
    resolver = str(cfg.get("resolver") or "official_outbound")
    brand = same_brand(provider_id, url, cfg)
    label_match = any(token and token in normalized for token in labels)
    if not brand and not label_match:
        return -1
    score = 55 if brand else 25
    if label_match:
        score += 30
    positive_markers = (
        "official", "officiel", "actuel", "current", "verifie", "verified",
        "principal", "primary", "accesprincipal", "adresseverifiee", "enligne",
        "plateformeprincipale", "versionprincipale",
    )
    negative_markers = (
        "backup", "secours", "miroir", "mirror", "alternative", "fallback",
        "ancien", "ancienne", "old", "bloque", "blocked", "ferme", "closed",
        "indisponible", "indisponibilite",
    )
    if any(token in normalized for token in positive_markers):
        score += 15
    if any(token in normalized for token in negative_markers):
        score -= 25
    if resolver == "service_catalogue" and any(token in normalized for token in ("catalogue", "streaming", "service")):
        score += 20
    if resolver == "latest_telegram_domain":
        score += int(20 * ((index + 1) / max(total, 1)))
    if resolver == "alias_outbound" and brand:
        score += 10
    return min(score, 100)


def _telegram_context_score(provider_id: str, cfg: dict[str, Any], label: str, context: str) -> int:
    combined = compact(f"{label} {context}")
    aliases = aliases_for(provider_id, cfg)
    mentions_brand = any(alias and alias in combined for alias in aliases)
    announcement = any(token in combined for token in (
        "nouveaulien", "nouvelleadresse", "adresseofficielle", "siteofficiel",
        "urlnouveausite", "changementdadresse", "acceder", "regarder",
    ))
    if mentions_brand and announcement:
        return 25
    if mentions_brand:
        return 10
    return 0


def _sort_official_candidates(candidates: list[dict[str, Any]], resolver: str) -> None:
    if resolver == "latest_telegram_domain":
        candidates.sort(key=lambda row: (
            row.get("fallback", False),
            -int(row.get("message_id") or -1),
            -int(row.get("score") or 0),
            -int(row.get("document_index") or -1),
            row["url"],
        ))
        return
    candidates.sort(
        key=lambda row: (
            -int(row["score"]),
            row.get("fallback", False),
            int(row["document_index"]),
            row["url"],
        )
    )


def choose_official(provider_id: str, cfg: dict[str, Any], hub_url: str, document: str) -> tuple[list[dict[str, Any]], str | None]:
    resolver = str(cfg.get("resolver") or "official_outbound")
    candidates: list[dict[str, Any]] = []
    if resolver == "telegram_description":
        # Some official channels publish the current domain in the channel
        # description rather than a message. Parse the whole public page but
        # keep the normal brand/allow-list checks, so unrelated message links
        # never become terminal routes.
        extracted = links(document, hub_url)
        for url, label, index in extracted:
            score = candidate_score(provider_id, cfg, url, label, index, len(extracted))
            if score >= 0:
                candidates.append({"url": url.rstrip("/"), "label": label, "score": score, "document_index": index})
    elif resolver == "latest_telegram_domain":
        extracted_rows = telegram_links(document, hub_url)
        if extracted_rows:
            for row in extracted_rows:
                url = str(row["url"])
                label = str(row.get("label") or "")
                context = str(row.get("context") or "")
                index = int(row.get("document_index") or 0)
                score = candidate_score(provider_id, cfg, url, label, index, max(len(extracted_rows), 1))
                context_bonus = _telegram_context_score(provider_id, cfg, label, context)
                # A Telegram announcement can introduce a new official hostname
                # before it is present in the curated allow-list. Require both a
                # provider mention and an address announcement in that case.
                if score < 0 and context_bonus >= 25:
                    candidate_host = host(url)
                    source_hosts = discovery_source_hosts(cfg)
                    if (
                        candidate_host
                        and candidate_host not in source_hosts
                        and not host_matches_suffixes(
                            candidate_host,
                            SOCIAL_HOST_SUFFIXES + SEARCH_HOST_SUFFIXES + INFRASTRUCTURE_HOST_SUFFIXES,
                        )
                    ):
                        score = 45 + context_bonus
                elif score >= 0:
                    score += context_bonus
                if score >= 0:
                    candidates.append({
                        "url": url.rstrip("/"),
                        "label": label or "Telegram address announcement",
                        "score": min(score, 100),
                        "document_index": index,
                        "message_id": row.get("message_id"),
                    })
        else:
            # Conservative compatibility fallback for Telegram mirrors whose
            # HTML omits data-post attributes.
            extracted = links(document, hub_url)
            for url, label, index in extracted:
                score = candidate_score(provider_id, cfg, url, label, index, len(extracted))
                if score >= 0:
                    candidates.append({"url": url.rstrip("/"), "label": label, "score": score, "document_index": index})
    else:
        extracted = links(document, hub_url)
        for url, label, index in extracted:
            score = candidate_score(provider_id, cfg, url, label, index, len(extracted))
            if score >= 0:
                candidates.append({"url": url.rstrip("/"), "label": label, "score": score, "document_index": index})

    fallback = str(cfg.get("direct_fallback") or "").strip().rstrip("/")
    if fallback and host(fallback) != host(hub_url):
        candidates.append({"url": fallback, "label": "curated direct fallback", "score": 70, "document_index": -1, "fallback": True})
    _sort_official_candidates(candidates, resolver)
    return candidates, candidates[0]["url"] if candidates else None


def search_engine_urls(query: str) -> list[tuple[str, str]]:
    encoded = urllib.parse.quote_plus(query)
    return [
        ("yandex", f"https://yandex.com/search/?text={encoded}"),
        ("duckduckgo", f"https://html.duckduckgo.com/html/?q={encoded}"),
    ]


def search_candidates(provider_id: str, cfg: dict[str, Any], query: str, timeout: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    candidates: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []
    for engine, url in search_engine_urls(query):
        try:
            status, final, document, _headers = fetch(url, timeout)
            lowered = document[:200_000].casefold()
            challenged = any(marker in lowered for marker in SEARCH_CHALLENGE_MARKERS)
            observations.append({"engine": engine, "url": url, "status": status, "final_url": final, "challenged": challenged})
            if not 200 <= status < 400 or challenged:
                continue
            for result_url, label, index in links(document, final):
                result_host = host(result_url)
                if not result_host or host_matches_suffixes(
                    result_host,
                    SEARCH_HOST_SUFFIXES + SOCIAL_HOST_SUFFIXES + INFRASTRUCTURE_HOST_SUFFIXES,
                ):
                    continue
                if not same_brand(provider_id, result_url, cfg):
                    continue
                candidates.append({
                    "url": result_url.rstrip("/"),
                    "label": label or f"{engine} search result",
                    "score": 22 - min(index, 10),
                    "source_type": "search",
                    "source": engine,
                    "query": query,
                    "document_index": index,
                })
                # DOMAIN_SEARCH_RESULT_REDIRECT_V1
                # Search ranking is never publication authority by itself. A search
                # result may become source_redirect evidence only after we fetch that
                # exact same-brand result and observe a deterministic cross-host move.
                if len([row for row in observations if row.get("search_result_probe")]) < 4:
                    try:
                        r_status, r_final, _r_doc, _r_headers = fetch(result_url, timeout)
                        redirect_observation = {
                            "engine": engine,
                            "source_type": "search",
                            "url": result_url,
                            "status": r_status,
                            "final_url": r_final,
                            "query": query,
                            "search_result_probe": True,
                        }
                        observations.append(redirect_observation)
                        final_url = str(r_final or "").strip().rstrip("/")
                        if (
                            200 <= r_status < 400
                            and final_url
                            and host(final_url) != host(result_url)
                            and is_provider_terminal_site_url(final_url)
                            and same_brand(provider_id, final_url, cfg)
                            and host(final_url) not in {str(item).casefold().strip(".") for item in cfg.get("blocked_hosts") or []}
                        ):
                            candidates.append({
                                "url": final_url,
                                "label": "search result redirect destination",
                                "score": 62 - min(index, 10),
                                "source_type": "source_redirect",
                                "source": result_url,
                                "query": query,
                                "document_index": index,
                                "source_redirect": True,
                            })
                    except Exception as exc:
                        observations.append({
                            "engine": engine,
                            "source_type": "search",
                            "url": result_url,
                            "query": query,
                            "search_result_probe": True,
                            "error": f"{type(exc).__name__}: {exc}",
                        })
                if len(candidates) >= 8:
                    break
        except Exception as exc:
            observations.append({"engine": engine, "url": url, "error": f"{type(exc).__name__}: {exc}"})
    return candidates, observations


def validate_terminal(provider_id: str, cfg: dict[str, Any], candidate: str, timeout: float) -> dict[str, Any]:
    try:
        status, final, document, headers = fetch(candidate, timeout)
    except Exception as exc:
        return {"url": candidate, "ok": False, "error": f"{type(exc).__name__}: {exc}"}
    final_host = host(final)
    content_type = headers.get("Content-Type", headers.get("content-type", ""))
    allowed_statuses = {int(item) for item in cfg.get("terminal_success_statuses") or list(range(200, 400))}
    blocked_hosts = {str(item).casefold().strip(".") for item in cfg.get("blocked_hosts") or []}
    content_disposition = headers.get("Content-Disposition", headers.get("content-disposition", ""))
    safe_site_url = is_provider_terminal_site_url(final)
    safe_content_type = not is_forbidden_terminal_content_type(content_type)
    attachment = "attachment" in str(content_disposition or "").casefold()
    ok = (
        status in allowed_statuses
        and bool(final_host)
        and safe_site_url
        and safe_content_type
        and not attachment
        and final_host not in blocked_hosts
    )
    if ok and not same_brand(provider_id, final, cfg):
        ok = False
    lowered = re.sub(r"\s+", " ", document[:150_000].casefold())
    if ok and any(marker in lowered for marker in PARKING_MARKERS):
        ok = False
    source_hosts = discovery_source_hosts(cfg)
    # Address hubs and public announcement channels are discovery sources, never
    # catalogue origins. A 200 response or a cached history entry must not turn
    # the hub itself into the provider terminal route.
    if ok and final_host in source_hosts:
        ok = False
    required_markers = [str(item).casefold() for item in cfg.get("terminal_markers") or [] if str(item).strip()]
    if ok and required_markers and not any(marker in lowered for marker in required_markers):
        ok = False
    return {
        "url": candidate,
        "final_url": final.rstrip("/"),
        "status": status,
        "ok": ok,
        "content_type": content_type,
        "content_disposition": content_disposition,
        "safe_site_url": safe_site_url,
        "safe_content_type": safe_content_type,
        "attachment": attachment,
        "brand_match": same_brand(provider_id, final, cfg),
    }


def extract_api_candidates(site_url: str, document: str, provider_id: str, cfg: dict[str, Any]) -> list[str]:
    found: set[str] = set()
    for value in re.findall(r"https?://[a-z0-9.-]+(?::\d+)?(?:/[A-Za-z0-9_./?=&%+#{}:~-]*)?", document.replace("\\/", "/"), re.I):
        if "api" in host(value) and same_brand(provider_id, value, cfg):
            found.add(value.rstrip("/"))
    site_host = host(site_url)
    tld = ".".join(site_host.split(".")[1:]) if "." in site_host else ""
    for template in cfg.get("api_templates") or []:
        found.add(str(template).format(site=site_url.rstrip("/"), host=site_host, tld=tld).rstrip("/"))
    return sorted(found)


def probe(base: str, routes: list[str], success_statuses: set[int], timeout: float) -> dict[str, Any]:
    observations = []
    for route in routes or ["/"]:
        url = urllib.parse.urljoin(base.rstrip("/") + "/", route.lstrip("/"))
        try:
            status, final, _body, headers = fetch(url, timeout)
            ok = status in success_statuses
            observation = {"url": url, "final_url": final, "status": status, "ok": ok, "content_type": headers.get("Content-Type", "")}
            observations.append(observation)
            if ok:
                return {"ok": True, "base": base, "observation": observation, "observations": observations}
        except Exception as exc:
            observations.append({"url": url, "ok": False, "error": f"{type(exc).__name__}: {exc}"})
    return {"ok": False, "base": base, "observations": observations}


def _candidate_identity(candidate: dict[str, Any]) -> str:
    return str(candidate.get("url") or "").rstrip("/")


NON_AUTHORITATIVE_SOURCE_ROLES = {"supplementary", "reference", "informational", "discovery"}


def source_role_value(source: dict[str, Any]) -> str:
    return str(source.get("role") or source.get("source_role") or "primary").strip().casefold()


def source_role_is_supplementary(source: dict[str, Any]) -> bool:
    return source_role_value(source) in NON_AUTHORITATIVE_SOURCE_ROLES


def source_role_is_fallback(source: dict[str, Any]) -> bool:
    return source_role_value(source) in {"fallback", "secondary", "backup"} | NON_AUTHORITATIVE_SOURCE_ROLES


def has_authoritative_hub_source(cfg: dict[str, Any]) -> bool:
    """Only a primary address hub outranks a curated direct terminal.

    Fallback directories still participate in bounded discovery, but cannot
    silently suppress an explicit reachable direct candidate. A fallback hub
    can remain authoritative when no curated direct address exists. Directory
    sources marked supplementary/reference/discovery are never authoritative,
    even when the direct candidate set is empty.
    """
    removed_states = {"removed", "dead", "retired", "graveyard", "compromised"}
    hub_value = cfg.get("hub")
    hub_state = str(cfg.get("hub_status") or "").strip().casefold()
    if is_http_url(hub_value) and hub_state not in removed_states:
        return True
    explicit_direct = (
        is_http_url(cfg.get("direct_fallback"))
        or any(is_http_url(value) for value in (cfg.get("direct_candidates") or []))
    )
    return any(
        isinstance(source, dict)
        and str(source.get("type") or "").strip().casefold() in {"hub", "telegram_public", "redirect"}
        and not source_role_is_supplementary(source)
        and (not source_role_is_fallback(source) or not explicit_direct)
        and str(source.get("source_status") or source.get("status") or "").strip().casefold() not in removed_states
        and is_http_url(source.get("url"))
        for source in (cfg.get("sources") or [])
    )


def has_authoritative_direct_source(cfg: dict[str, Any]) -> bool:
    """Explicit registry direct URLs supersede history/search when no hub exists."""
    if has_authoritative_hub_source(cfg):
        return False
    if is_http_url(cfg.get("direct_fallback")):
        return True
    return any(is_http_url(url) for url in (cfg.get("direct_candidates") or []))


def has_authoritative_route_source(cfg: dict[str, Any]) -> bool:
    return has_authoritative_hub_source(cfg) or has_authoritative_direct_source(cfg)


def _seed_known_candidates(cfg: dict[str, Any], history_row: dict[str, Any]) -> list[dict[str, Any]]:
    # Declared routing sources outrank history. A hub starts from the hub only;
    # otherwise explicit direct URLs are tested before any historical fallback.
    if has_authoritative_hub_source(cfg):
        return []

    candidates: list[dict[str, Any]] = []
    for index, url in enumerate(cfg.get("direct_candidates") or []):
        if is_http_url(url):
            candidates.append({
                "url": str(url).rstrip("/"),
                "label": "curated direct candidate",
                "score": 92 - min(index, 10),
                "source_type": "curated_direct",
                "source": "provider-hubs.json",
            })
    direct_fallback = str(cfg.get("direct_fallback") or "").strip()
    if is_http_url(direct_fallback):
        normalized_fallback = direct_fallback.rstrip("/")
        if all(_candidate_identity(row) != normalized_fallback for row in candidates):
            candidates.append({
                "url": normalized_fallback,
                "label": "declared direct fallback",
                "score": 90,
                "source_type": "curated_direct",
                "source": "provider-hubs.json",
            })
    if candidates:
        return candidates

    for index, url in enumerate(cfg.get("historical_terminal_candidates") or []):
        if is_http_url(url):
            candidates.append({
                "url": str(url).rstrip("/"),
                "label": "validated historical peer candidate",
                "score": 66 - min(index, 12),
                "source_type": "historical_peer",
                "source": "provider routing history",
            })
    current = history_row.get("current") if isinstance(history_row, dict) else None
    if (not has_authoritative_direct_source(cfg)) and isinstance(current, dict) and is_http_url(current.get("url")):
        candidates.append({
            "url": str(current["url"]).rstrip("/"),
            "label": "last-known-good domain",
            "score": 78,
            "source_type": "history_lkg",
            "source": "provider-domain-history.json",
        })
    return candidates


def _dedupe_ordered_candidates(candidates: list[dict[str, Any]]) -> list[dict[str, Any]]:
    dedup: dict[str, dict[str, Any]] = {}
    for candidate in candidates:
        identity = _candidate_identity(candidate)
        if not identity or not is_provider_terminal_site_url(identity):
            continue
        previous = dedup.get(identity)
        candidate_fallback = bool(candidate.get("source_fallback"))
        previous_fallback = bool(previous.get("source_fallback")) if previous else True
        if (
            previous is None
            or (previous_fallback and not candidate_fallback)
            or (
                previous_fallback == candidate_fallback
                and int(candidate.get("score") or 0) > int(previous.get("score") or 0)
            )
        ):
            dedup[identity] = candidate
    return sorted(
        dedup.values(),
        key=lambda row: (
            bool(row.get("source_fallback")),
            -int(row.get("score") or 0),
            -int(row.get("source_priority") or 0),
            row.get("source_type") == "search",
            row["url"],
        ),
    )


def _curated_direct_redirect_candidates(
    provider_id: str,
    cfg: dict[str, Any],
    seeded: list[dict[str, Any]],
    timeout: float,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Follow curated direct addresses only to learn deterministic moves.

    This is address discovery, not terminal health validation. Only
    direct_authority=operator_pin is immutable. A refreshable explicit_current may
    itself redirect to the provider's next same-brand terminal; that deterministic
    move is stronger current-address evidence than yesterday's URL.
    """
    # DOMAIN_CURATED_DIRECT_REDIRECT_V1
    if str(cfg.get("direct_authority") or "").strip().casefold() == "operator_pin":
        return [], []
    output: list[dict[str, Any]] = []
    observations: list[dict[str, Any]] = []
    seen: set[str] = set()
    for row in seeded:
        if str(row.get("source_type") or "").strip().casefold() != "curated_direct":
            continue
        url = str(row.get("url") or "").strip()
        identity = url.rstrip("/").casefold()
        if not is_http_url(url) or identity in seen:
            continue
        seen.add(identity)
        if len(seen) > 3:
            break
        try:
            status, final, _document, _headers = fetch(url, timeout)
            observation = {
                "source_type": "curated_direct",
                "url": url,
                "status": status,
                "final_url": final,
                "redirect_discovery": True,
            }
            observations.append(observation)
            final_url = str(final or "").strip().rstrip("/")
            if not 200 <= status < 400:
                continue
            if not final_url or host(final_url) == host(url):
                continue
            if not is_provider_terminal_site_url(final_url):
                continue
            if not same_brand(provider_id, final_url, cfg):
                continue
            if host(final_url) in {str(item).casefold().strip(".") for item in cfg.get("blocked_hosts") or []}:
                continue
            output.append({
                "url": final_url,
                "label": "curated direct redirect destination",
                "score": 110,
                "source_type": "source_redirect",
                "source": url,
                "source_redirect": True,
            })
        except Exception as exc:
            observations.append({
                "source_type": "curated_direct",
                "url": url,
                "redirect_discovery": True,
                "error": f"{type(exc).__name__}: {exc}",
            })
    return output, observations


def gather_candidates(provider_id: str, cfg: dict[str, Any], history_row: dict[str, Any], mode: str, timeout: float) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    candidates = _seed_known_candidates(cfg, history_row)
    observations: list[dict[str, Any]] = []

    direct_redirects, direct_observations = _curated_direct_redirect_candidates(
        provider_id, cfg, list(candidates), timeout
    )
    candidates.extend(direct_redirects)
    observations.extend(direct_observations)

    # A curated direct address remains the preferred authority while it is
    # reachable. When every bounded direct probe fails (network error or
    # non-success status), allow the configured search channel to act as a
    # discovery fallback. Search never publishes by itself: authoritative
    # Domain Refresh still requires terminal validation + consecutive-run
    # confirmation before a plain search result can become authority.
    direct_probe_failed = bool(direct_observations) and not any(
        not row.get("error") and 200 <= int(row.get("status") or 0) < 400
        for row in direct_observations
        if row.get("redirect_discovery") is True
    )
    allow_failed_direct_search = bool(
        has_authoritative_direct_source(cfg)
        and direct_probe_failed
        and str(cfg.get("direct_authority") or "").strip().casefold() != "operator_pin"
        and any(str(value or "").strip() for value in cfg.get("search_queries") or [])
    )

    for source in cfg.get("sources") or []:
        if not isinstance(source, dict):
            continue
        if str(source.get("source_status") or source.get("status") or "").strip().casefold() in {"removed", "dead", "retired", "graveyard", "compromised"}:
            observations.append({
                "source_type": str(source.get("type") or "hub"),
                "url": str(source.get("url") or ""),
                "skipped": True,
                "reason": "source_marked_removed",
            })
            continue
        source_type = str(source.get("type") or "hub").strip().casefold()
        if source_type == "search":
            continue
        url = str(source.get("url") or "").strip()
        if not is_http_url(url):
            continue
        if source_type == "telegram_public":
            parsed_source = urllib.parse.urlparse(url)
            telegram_host = (parsed_source.hostname or "").casefold()
            public_preview = parsed_source.path.startswith("/s/")
            if telegram_host in {"t.me", "telegram.me", "www.telegram.me"} and not public_preview:
                observations.append({
                    "source_type": source_type,
                    "url": url,
                    "skipped": True,
                    "reason": "interactive_or_nonpublic_telegram_source",
                    "publication_authority": False,
                })
                continue

        # A provider may expose several address authorities with different
        # extraction semantics (HTML hub, Telegram chronology/description,
        # redirector, catalogue page, etc.). Keep the provider-level resolver
        # as a default, but let each source describe its own parser/priority.
        source_cfg = dict(cfg)
        explicit_source_resolver = str(source.get("resolver") or "").strip()
        if explicit_source_resolver:
            source_cfg["resolver"] = explicit_source_resolver
        elif source_type == "telegram_public":
            configured_resolver = str(source_cfg.get("resolver") or "")
            if configured_resolver not in {"latest_telegram_domain", "telegram_description"}:
                source_cfg["resolver"] = "latest_telegram_domain"

        for field in (
            "official_link_labels",
            "terminal_markers",
            "allowed_terminal_hosts",
            "allowed_terminal_host_patterns",
            "blocked_hosts",
        ):
            source_values = source.get(field)
            if not isinstance(source_values, list):
                continue
            merged_values = list(source_cfg.get(field) or [])
            for value in source_values:
                if value not in merged_values:
                    merged_values.append(value)
            source_cfg[field] = merged_values

        source_role = source_role_value(source)
        source_fallback = source_role_is_fallback(source)
        base_priority = int(source.get("priority") or 50)
        try:
            status, final, document, _headers = fetch(url, timeout)
            observation = {
                "source_type": source_type,
                "source_role": source_role,
                "source_priority": base_priority,
                "resolver": str(source_cfg.get("resolver") or "official_outbound"),
                "url": url,
                "status": status,
                "final_url": final,
            }
            observations.append(observation)
            if not 200 <= status < 400:
                continue

            if source_type in {"hub", "redirect"}:
                for discovered_source in _linked_telegram_address_sources(
                    provider_id, source_cfg, document, final
                ):
                    observations.append({
                        "source_type": "telegram_public",
                        "source_role": "fallback",
                        "source_priority": int(discovered_source.get("priority") or 90),
                        "resolver": "latest_telegram_domain",
                        "url": discovered_source["url"],
                        "status": 0,
                        "final_url": discovered_source["url"],
                        "discovered_address_source": True,
                        "discovered_from": url,
                        "purpose": discovered_source["purpose"],
                    })
            if source_type == "redirect" and host(final) != host(url):
                candidates.append({
                    "url": final.rstrip("/"),
                    "label": "validated redirect destination",
                    "score": 92,
                    "source_type": source_type,
                    "source": url,
                    "source_role": source_role,
                    "source_priority": base_priority,
                    "source_fallback": source_fallback,
                })
            source_cfg["hub"] = final
            if has_authoritative_hub_source(cfg):
                # The hub is the only route authority. Direct candidates remain
                # useful as brand allow-list hints but must never be injected as
                # fallback terminal URLs.
                source_cfg.pop("direct_fallback", None)
            source_candidates, _preferred = choose_official(provider_id, source_cfg, final, document)
            for row in source_candidates:
                row = dict(row)
                row["score"] = min(100, int(row.get("score") or 0) + max(0, min(15, (base_priority - 50) // 4)))
                row["source_type"] = source_type
                row["source"] = url
                row["source_role"] = source_role
                row["source_priority"] = base_priority
                row["source_fallback"] = source_fallback
                candidates.append(row)
        except Exception as exc:
            observations.append({"source_type": source_type, "url": url, "error": f"{type(exc).__name__}: {exc}"})

    disabled = str(cfg.get("manifest_status") or "").casefold() in {"désactivé", "desactive", "disabled", "inactif", "inactive"}
    legacy_search = bool(cfg.get("legacy_search_refresh", False))
    deep_search = mode == "deep" and (
        not has_authoritative_route_source(cfg) or allow_failed_direct_search
    )
    historical_quick_search = mode == "quick" and legacy_search
    failed_direct_quick_search = mode == "quick" and allow_failed_direct_search
    if (deep_search or historical_quick_search or failed_direct_quick_search) and (
        not disabled or bool(cfg.get("search_when_disabled", False)) or legacy_search
    ):
        search_limit = 1 if failed_direct_quick_search and not legacy_search else 2
        for query in list(dict.fromkeys(str(item).strip() for item in cfg.get("search_queries") or [] if str(item).strip()))[:search_limit]:
            found, search_observations = search_candidates(provider_id, cfg, query, timeout)
            for row in search_observations:
                row.setdefault("fallback_reason", "direct_unreachable" if allow_failed_direct_search else "configured_search")
            candidates.extend(found)
            observations.extend(search_observations)

    return _dedupe_ordered_candidates(candidates), observations


def _hostish(value: str) -> bool:
    return bool(re.fullmatch(r"[a-z0-9.-]+", value.casefold())) and "." in value and "/" not in value


def preserve_published_api_path(patch: dict[str, Any], api_url: str | None) -> str | None:
    """Keep a proven API base path when discovery only proves a new/root host.

    Hub discovery commonly finds an API origin while route probing validates
    endpoints beneath it. A root-only discovery is not evidence that an existing
    base path such as /api/v1 disappeared. Explicit non-root discovered paths win.
    """
    if not api_url:
        return None
    incoming = urllib.parse.urlparse(str(api_url))
    if incoming.path not in {"", "/"}:
        return str(api_url).rstrip("/")

    candidates: list[str] = []
    recipe = patch.get("api_recipe")
    if isinstance(recipe, dict):
        candidates.append(str(recipe.get("base") or ""))
    fixed = patch.get("fixed_endpoint")
    if isinstance(fixed, dict):
        candidates.append(str(fixed.get("api") or ""))
    candidates.append(str(patch.get("official_api") or ""))

    for existing in candidates:
        parsed = urllib.parse.urlparse(existing)
        if parsed.path in {"", "/"}:
            continue
        return urllib.parse.urlunparse((
            incoming.scheme or parsed.scheme or "https",
            incoming.netloc,
            parsed.path,
            parsed.params,
            parsed.query if parsed.query else "",
            parsed.fragment if parsed.fragment else "",
        )).rstrip("/")
    return str(api_url).rstrip("/")


def update_provider_patch(config: dict[str, Any], provider_id: str, hub_cfg: dict[str, Any], site_url: str, api_url: str | None, history_row: dict[str, Any] | None = None, documented_routes: list[str] | None = None) -> list[dict[str, str]]:
    patch = config.setdefault("provider_patches", {}).setdefault(provider_id, {})
    api_url = preserve_published_api_path(patch, api_url)
    if documented_routes:
        existing_documented = [str(value) for value in patch.get("documented_routes") or [] if str(value).startswith("/")]
        merged_documented = list(dict.fromkeys([*existing_documented, *[str(value) for value in documented_routes if str(value).startswith("/")]]))[:32]
        if merged_documented != existing_documented:
            patch["documented_routes"] = merged_documented
            patch["architecture_evidence"] = {
                "authority": "official-provider-documentation",
                "site": site_url.rstrip("/"),
                "routeCount": len(merged_documented),
                "proofScope": "architecture-prior-not-playback-proof",
            }
    replacements = patch.setdefault("replacements", {})
    runtime = patch.setdefault("runtime_domain_replacements", {})
    changes: list[dict[str, str]] = []
    new_site_host = host(site_url)
    if not new_site_host or new_site_host in discovery_source_hosts(hub_cfg):
        raise ValueError(
            f"{provider_id}: discovery hub/channel cannot be published as terminal site: {site_url}"
        )

    # A domain that becomes current must never remain a replacement source,
    # otherwise a later fs16 -> fs03 style rollback creates a migration cycle.
    for mapping in (replacements, runtime):
        if new_site_host in mapping:
            mapping.pop(new_site_host, None)
            changes.append({"from": new_site_host, "to": new_site_host, "kind": "cycle_removed"})

    old_hosts = {str(item).lower().strip(".") for item in hub_cfg.get("old_site_hosts") or [] if item}
    old_hosts.update(str(item).lower().strip(".") for item in replacements if item)
    old_hosts.update(str(item).lower().strip(".") for item in runtime if item)
    for candidate in hub_cfg.get("historical_terminal_candidates") or []:
        if host(str(candidate)):
            old_hosts.add(host(str(candidate)))
    previous_site = patch.get("official_site")
    if previous_site and host(str(previous_site)):
        old_hosts.add(host(str(previous_site)))
    for direct in hub_cfg.get("direct_candidates") or []:
        if host(str(direct)):
            old_hosts.add(host(str(direct)))
    if isinstance(history_row, dict):
        current = history_row.get("current")
        if isinstance(current, dict) and host(str(current.get("url") or "")):
            old_hosts.add(host(str(current.get("url"))))
        for prior in history_row.get("previous") or []:
            if isinstance(prior, dict) and host(str(prior.get("url") or "")):
                old_hosts.add(host(str(prior.get("url"))))

    for old in sorted(old_hosts):
        if old and old != new_site_host:
            if replacements.get(old) != new_site_host or runtime.get(old) != new_site_host:
                replacements[old] = new_site_host
                runtime[old] = new_site_host
                changes.append({"from": old, "to": new_site_host, "kind": "site"})

    # Explicit old->current maps are executable authority. Reconcile bounded
    # Provider DATA derivatives from that map even when official_site is already
    # current (catch-up after a previous partial transaction). Unmapped mirrors
    # remain untouched.
    rewrites = {
        str(source).casefold().strip("."): new_site_host
        for source in set(replacements) | set(runtime)
        if str(source).strip()
        and (
            str(replacements.get(source) or "").casefold().strip(".") == new_site_host
            or str(runtime.get(source) or "").casefold().strip(".") == new_site_host
        )
    }
    for field in ("proof_search_bases", "proof_detail_bases"):
        rewritten, field_changed = _rewrite_mapped_domain_list(patch.get(field), rewrites)
        if field_changed:
            patch[field] = rewritten
            changes.append({"from": "structured", "to": new_site_host, "kind": field})

    lego_site_keys = {
        "base", "site", "referer", "referrer", "origin",
        "base_url", "baseUrl", "site_url", "siteUrl",
    }
    provider_lego_options = patch.get("provider_lego_options")
    if isinstance(provider_lego_options, dict):
        for script_name, options in provider_lego_options.items():
            if not isinstance(options, dict):
                continue
            for key in lego_site_keys:
                raw = options.get(key)
                rewritten = _rewrite_mapped_domain_url(raw, rewrites)
                if rewritten != raw:
                    options[key] = rewritten
                    changes.append({
                        "from": host(str(raw)),
                        "to": new_site_host,
                        "kind": f"provider_lego_option:{script_name}:{key}",
                    })
            rewritten, list_changed = _rewrite_mapped_domain_list(options.get("bases"), rewrites)
            if list_changed:
                options["bases"] = rewritten
                changes.append({
                    "from": "mapped-list",
                    "to": new_site_host,
                    "kind": f"provider_lego_option:{script_name}:bases",
                })

    if api_url:
        new_api_host = host(api_url)
        old_api_hosts = {str(item).lower().strip(".") for item in hub_cfg.get("old_api_hosts") or [] if item}
        previous_api = patch.get("official_api")
        if previous_api and host(str(previous_api)):
            old_api_hosts.add(host(str(previous_api)))
        for mapping in (replacements, runtime):
            if new_api_host in mapping:
                mapping.pop(new_api_host, None)
                changes.append({"from": new_api_host, "to": new_api_host, "kind": "api_cycle_removed"})
        for old in sorted(old_api_hosts):
            if old and old != new_api_host:
                if replacements.get(old) != new_api_host or runtime.get(old) != new_api_host:
                    replacements[old] = new_api_host
                    runtime[old] = new_api_host
                    changes.append({"from": old, "to": new_api_host, "kind": "api"})

    patch["official_hub"] = hub_cfg.get("hub") or next((source.get("url") for source in hub_cfg.get("sources") or [] if source.get("type") in {"hub", "telegram_public"}), None)
    patch["official_site"] = site_url
    if api_url:
        patch["official_api"] = api_url

    fixed_endpoint = patch.get("fixed_endpoint")
    if isinstance(fixed_endpoint, dict):
        fixed_endpoint["referer"] = site_url.rstrip("/") + "/"
        if api_url:
            fixed_endpoint["api"] = api_url.rstrip("/")
        else:
            existing_api = str(fixed_endpoint.get("api") or "")
            existing_api_host = host(existing_api)
            if existing_api_host.startswith("api.") and new_site_host:
                parsed_api = urllib.parse.urlparse(existing_api)
                new_api_host = "api." + new_site_host
                fixed_endpoint["api"] = urllib.parse.urlunparse((
                    parsed_api.scheme or "https", new_api_host, parsed_api.path,
                    parsed_api.params, parsed_api.query, parsed_api.fragment,
                )).rstrip("/")

    # ProviderBase reconstruction consumes api_recipe as structured knowledge.
    # Keeping it pinned to yesterday's terminal makes a later deep rebuild
    # faithfully reconstruct the wrong route even when the hub resolver already
    # learned a newer one. Routing metadata and reconstruction knowledge must
    # therefore move atomically.
    api_recipe = patch.get("api_recipe")
    if isinstance(api_recipe, dict):
        api_recipe["referer"] = site_url.rstrip("/") + "/"
        if api_url:
            api_recipe["base"] = api_url.rstrip("/")
        else:
            existing_base = str(api_recipe.get("base") or "")
            existing_base_host = host(existing_base)
            if existing_base_host.startswith("api.") and new_site_host:
                parsed_base = urllib.parse.urlparse(existing_base)
                derived_host = "api." + new_site_host
                api_recipe["base"] = urllib.parse.urlunparse((
                    parsed_base.scheme or "https", derived_host, parsed_base.path,
                    parsed_base.params, parsed_base.query, parsed_base.fragment,
                )).rstrip("/")

    script_options = patch.setdefault("patch_script_options", {})
    toflix_script = "scripts/provider_patches/toflix_official_endpoint.py"
    if toflix_script in (patch.get("patch_scripts") or []):
        options = script_options.setdefault(toflix_script, {})
        options["site"] = site_url.rstrip("/")
        api_base = (api_url or f"https://api.{new_site_host}").rstrip("/")
        options["fallback_api"] = api_base if api_base.endswith("toflix_api.php") else api_base + "/toflix_api.php"
    recovery_script = "scripts/provider_patches/vf_catalogue_recovery.py"
    if recovery_script in (patch.get("patch_scripts") or []):
        options = script_options.setdefault(recovery_script, {})
        options["base_url"] = site_url.rstrip("/")
        if str(options.get("strategy") or "") in {"api_discovery", "api_fixed"}:
            if api_url:
                options["api_url"] = api_url.rstrip("/")
            else:
                options["api_url"] = f"https://api.{new_site_host}".rstrip("/")
    # `required_values` is reserved for concrete code markers injected by a
    # patch profile/script. A resolved domain is routing metadata and may never
    # appear literally in a provider bundle (for example when the endpoint is
    # discovered dynamically or supplied by an API). Treating bare hosts as
    # required code markers caused false pipeline failures after successful
    # domain resolution. Remove legacy host-only entries and let replacement,
    # fixed-endpoint and runtime-wrapper records prove that a route patch landed.
    required = [str(value) for value in (patch.get("required_values") or [])]
    required = [value for value in required if not _hostish(value)]
    patch["required_values"] = required
    manifest_overrides = patch.get("manifest_overrides")
    if isinstance(manifest_overrides, dict) and manifest_overrides.get("logo"):
        logo_host = host(str(manifest_overrides["logo"]))
        if logo_host in old_hosts and logo_host != new_site_host:
            manifest_overrides["logo"] = f"https://{new_site_host}/favicon.ico"
    return changes


def _apply_confirmation(history_row: dict[str, Any], terminal: str, source_type: str, required_runs: int) -> tuple[bool, dict[str, Any]]:
    if source_type != "search":
        history_row.pop("pending", None)
        return True, {"required": 1, "observed": 1}
    pending = history_row.get("pending") if isinstance(history_row.get("pending"), dict) else {}
    observed = int(pending.get("count") or 0) + 1 if pending.get("url") == terminal else 1
    history_row["pending"] = {"url": terminal, "count": observed, "source_type": source_type, "last_seen": now_iso()}
    return observed >= required_runs, {"required": required_runs, "observed": observed}




def discover_documented_routes(site_url: str, site_document: str) -> list[str]:
    """Extract only literal placeholder routes from provider-owned documentation."""
    # PROVIDER_DOCUMENTED_ROUTE_DISCOVERY_V1
    decoded = html.unescape(str(site_document or "")).replace("\\/", "/")
    decoded = decoded.replace("%7B", "{").replace("%7D", "}").replace("%7b", "{").replace("%7d", "}")
    placeholders = ("{id}", "{tmdbId}", "{imdbId}", "{season}", "{episode}", "{query}", "{slug}")
    found: list[str] = []
    seen: set[str] = set()
    for match in re.finditer(r"https?://[^\s<>\"'`]+", decoded, re.I):
        value = str(match.group(0) or "").strip().rstrip(".,;:)")
        if not any(token in value for token in placeholders):
            continue
        try:
            parsed = urllib.parse.urlparse(value)
        except ValueError:
            continue
        if parsed.hostname and host(site_url) and parsed.hostname.casefold() != host(site_url):
            continue
        route = parsed.path or "/"
        if parsed.query:
            route += "?" + parsed.query
        if route.startswith("/") and len(route) <= 320 and route not in seen:
            seen.add(route)
            found.append(route)
        if len(found) >= 16:
            break
    return found

def _discover_api_probe_routes(site_url: str, site_document: str, api_origin: str, cfg: dict[str, Any], timeout: float) -> list[str]:
    """Discover concrete API probe paths from the official page and its JS bundles.

    This is intentionally conservative: only same-origin API candidates are used,
    obsolete/foreign route tokens are rejected, and placeholders are materialized
    with a representative movie fixture before probing.
    """
    if not bool(cfg.get("api_route_discovery", False)):
        return list(cfg.get("api_probe_routes") or [])
    documents = [str(site_document or "")]
    scripts: list[str] = []
    for match in re.finditer(r'<script\b[^>]*src=["\']([^"\']+)["\']', documents[0], re.I):
        absolute_url = urllib.parse.urljoin(site_url.rstrip("/") + "/", html.unescape(match.group(1)))
        if absolute_url not in scripts and is_public_url(absolute_url):
            scripts.append(absolute_url)
        if len(scripts) >= int(cfg.get("max_discovery_scripts") or 10):
            break
    for script_url in scripts:
        try:
            status, _final, body, _headers = fetch(script_url, timeout)
        except Exception:
            continue
        if 200 <= int(status) < 400 and body:
            documents.append(body)

    obsolete = [str(token).casefold() for token in cfg.get("obsolete_route_tokens") or [] if str(token)]
    fixture_id = str((cfg.get("api_discovery_fixture") or {}).get("movie") or "157336")
    found: list[str] = []
    route_re = re.compile(r'["\'`]([^"\'`]{0,180}/api/[^"\'`]{1,220})["\'`]', re.I)
    for document in documents:
        for match in route_re.finditer(str(document or "").replace('\\/', '/')):
            value = html.unescape(match.group(1)).strip()
            low = value.casefold()
            if not any(word in low for word in ("movie", "film", "catalog", "stream", "player")):
                continue
            if any(token in low for token in obsolete):
                continue
            value = re.sub(r'\$\{[^}]+\}|:[a-z_][a-z0-9_]*|\{(?:id|tmdbid|tmdb_id)\}', '{id}', value, flags=re.I)
            value = re.sub(r'\{(?:type|media_type|mediatype)\}', 'movie', value, flags=re.I)
            if '{id}' not in value:
                if re.search(r'/(?:movie|film)(?:/|$)', value, re.I):
                    value = value.rstrip('/') + '/{id}'
                else:
                    continue
            concrete = value.replace('{id}', urllib.parse.quote(fixture_id))
            endpoint = urllib.parse.urljoin(api_origin.rstrip('/') + '/', concrete)
            try:
                if urllib.parse.urlparse(endpoint).netloc != urllib.parse.urlparse(api_origin).netloc:
                    continue
            except Exception:
                continue
            path = urllib.parse.urlparse(endpoint).path
            if urllib.parse.urlparse(endpoint).query:
                path += '?' + urllib.parse.urlparse(endpoint).query
            if path not in found:
                found.append(path)
            if len(found) >= 24:
                return found
    return found

def retained_lkg_site(provider_id: str, cfg: dict[str, Any], history_row: dict[str, Any]) -> str | None:
    """Return the last safe provider terminal without treating it as fresh proof.

    Authoritative hubs may be temporarily unavailable or may render their current
    address dynamically. A failed refresh must never erase the last published
    terminal or make downstream rebuilds behave as if no route had ever existed.
    """
    candidates: list[str] = []
    current = history_row.get("current") if isinstance(history_row, dict) else None
    if isinstance(current, dict) and is_http_url(current.get("url")):
        candidates.append(str(current.get("url")))
    published = cfg.get("_published_official_site")
    if is_http_url(published):
        candidates.append(str(published))
    for raw in candidates:
        value = raw.rstrip("/")
        if (
            is_provider_terminal_site_url(value)
            and same_brand(provider_id, value, cfg)
            and host(value) not in discovery_source_hosts(cfg)
        ):
            return value
    return None


def resolve_one(provider_id: str, cfg: dict[str, Any], history_row: dict[str, Any], mode: str, timeout: float) -> dict[str, Any]:
    item: dict[str, Any] = {"provider_id": provider_id, "status": "inconclusive"}
    candidates, source_observations = gather_candidates(provider_id, cfg, history_row, mode, timeout)
    if bool(cfg.get("_domain_only")):
        allowed_source_types = {"hub", "telegram_public", "redirect"}
        candidates = [
            candidate for candidate in candidates
            if str(candidate.get("source_type") or "") in allowed_source_types
        ]
    item["sources"] = source_observations
    item["site_candidates"] = candidates
    validations: list[dict[str, Any]] = []
    selected: dict[str, Any] | None = None
    for candidate in candidates:
        validation = validate_terminal(provider_id, cfg, str(candidate["url"]), timeout)
        validation["source_type"] = candidate.get("source_type")
        validation["source"] = candidate.get("source")
        validation["candidate_score"] = candidate.get("score")
        validations.append(validation)
        if validation.get("ok"):
            selected = {**candidate, **validation}
            break
    item["site_validations"] = validations
    if not selected and has_authoritative_hub_source(cfg):
        # A hub is the provider's address authority. CI/CD may receive 403,
        # anti-bot or another non-success response from the terminal site; that
        # does not make an older LKG more authoritative. Accept the final
        # same-brand public destination reached from the hub and let runtime
        # provider/media validation judge functionality separately.
        selected = next((
            {**candidate, **validation, "hub_authoritative": True}
            for candidate, validation in zip(candidates, validations)
            if str(candidate.get("source_type") or "") in {"hub", "telegram_public", "redirect"}
            and validation.get("final_url")
            and validation.get("brand_match") is True
            and is_provider_terminal_site_url(str(validation.get("final_url")))
            and host(str(validation.get("final_url"))) not in discovery_source_hosts(cfg)
            and not is_forbidden_terminal_content_type(str(validation.get("content_type") or ""))
            and validation.get("attachment") is not True
        ), None)

    if not selected:
        if has_authoritative_hub_source(cfg):
            retained = retained_lkg_site(provider_id, cfg, history_row)
            if retained:
                item["status"] = "retained_last_known_good"
                item["official_site"] = retained
                item["reason"] = "authoritative_hub_unresolved_preserved_last_known_good"
                item["fresh_validation"] = False
            else:
                item["status"] = "hub_unresolved"
                item["reason"] = "authoritative_hub_no_terminal_candidate_or_lkg"
            return item
        if has_authoritative_direct_source(cfg):
            item["status"] = "direct_unresolved"
            item["reason"] = "authoritative_direct_no_runtime_validated_terminal"
            return item
        current = history_row.get("current") if isinstance(history_row, dict) else None
        if isinstance(current, dict) and current.get("url"):
            item["status"] = "retained_last_known_good"
            item["official_site"] = current.get("url")
            item["reason"] = "no_new_candidate_validated"
        else:
            item["reason"] = "no_runtime_validated_terminal_site"
        return item

    terminal = str(selected["final_url"]).rstrip("/")
    source_type = str(selected.get("source_type") or "unknown")
    confirmed, confirmation = _apply_confirmation(history_row, terminal, source_type, int(cfg.get("search_confirmation_runs") or 2))
    item["confirmation"] = confirmation
    item["official_site"] = terminal
    item["selected_source_type"] = source_type
    item["selected_source"] = selected.get("source")
    if not confirmed:
        item["status"] = "pending_confirmation"
        item["reason"] = "search_only_candidate_requires_consecutive_confirmation"
        return item

    try:
        site_status, final_site, site_document, _headers = fetch(terminal, timeout)
    except Exception as exc:
        item["reason"] = "terminal_refetch_failed"
        item["error"] = f"{type(exc).__name__}: {exc}"
        return item
    item["site_status"] = site_status
    item["site_final_url"] = final_site
    item["documented_routes"] = discover_documented_routes(final_site, site_document)
    if bool(cfg.get("_domain_only")):
        item["api_candidates"] = []
        item["api_probes"] = []
        item["validated_api"] = None
        item["status"] = "site_validated"
        item["reason"] = (
            "authoritative_hub_primary_domain_resolved"
            if selected.get("hub_authoritative")
            else "primary_domain_runtime_validated"
        )
        return item
    api_candidates = extract_api_candidates(final_site, site_document, provider_id, cfg)
    item["api_candidates"] = api_candidates
    validated_api = None
    api_probes = []
    for candidate in api_candidates:
        probe_routes = _discover_api_probe_routes(final_site, site_document, candidate, cfg, timeout)
        if bool(cfg.get("api_route_discovery", False)) and not probe_routes:
            api_probes.append({"base": candidate, "ok": False, "reason": "no_discovered_api_route", "probes": []})
            continue
        result = probe(candidate, probe_routes, set(cfg.get("api_success_statuses") or [200, 400, 401, 403, 404, 405]), timeout)
        result["discovered_routes"] = probe_routes
        api_probes.append(result)
        if result["ok"]:
            validated_api = candidate
            break
    item["api_probes"] = api_probes
    if bool(cfg.get("require_api_validation", False)) and not validated_api:
        item["reason"] = "api_not_runtime_validated"
        return item
    item["validated_api"] = validated_api
    item["status"] = "validated" if validated_api else "site_validated"
    item["reason"] = (
        "authoritative_hub_terminal_resolved"
        if selected.get("hub_authoritative")
        else "terminal_site_runtime_validated"
    )
    return item


def sanitize_unsafe_published_routes(
    config: dict[str, Any],
    hubs: dict[str, dict[str, Any]],
    history_providers: dict[str, Any],
) -> list[dict[str, Any]]:
    """Remove already-published binary/download routes before normal discovery."""
    patches = config.get("provider_patches") if isinstance(config.get("provider_patches"), dict) else {}
    config["provider_patches"] = patches
    changes: list[dict[str, Any]] = []

    for provider_id, cfg in hubs.items():
        patch = patches.get(provider_id) if isinstance(patches.get(provider_id), dict) else {}
        history_row = history_providers.get(provider_id) if isinstance(history_providers.get(provider_id), dict) else {}
        current = history_row.get("current") if isinstance(history_row.get("current"), dict) else None
        unsafe_urls = [
            str(value)
            for value in (patch.get("official_site"), current.get("url") if current else None)
            if is_http_url(value) and not is_provider_terminal_site_url(str(value))
        ]
        if not unsafe_urls:
            continue

        unsafe_hosts = {host(url) for url in unsafe_urls if host(url)}
        direct_candidates = [
            str(url).rstrip("/")
            for url in cfg.get("direct_candidates") or []
            if is_http_url(url) and is_provider_terminal_site_url(str(url))
        ]
        safe_direct = direct_candidates[0] if direct_candidates else None

        for mapping_name in ("replacements", "runtime_domain_replacements"):
            mapping = patch.get(mapping_name)
            if isinstance(mapping, dict):
                for old_host, new_host in list(mapping.items()):
                    if str(new_host).casefold().strip(".") in unsafe_hosts:
                        mapping.pop(old_host, None)

        history_row["previous"] = [
            row
            for row in (history_row.get("previous") or [])
            if isinstance(row, dict)
            and (
                not is_http_url(row.get("url"))
                or is_provider_terminal_site_url(str(row.get("url")))
            )
        ][:5]

        if safe_direct:
            patch["official_site"] = safe_direct
            history_row["current"] = {
                "url": safe_direct,
                "host": host(safe_direct),
                "validated_at": now_iso(),
                "source_type": "curated_direct",
                "source": "provider-hubs.json",
            }
        else:
            patch.pop("official_site", None)
            history_row.pop("current", None)

        patches[provider_id] = patch
        history_providers[provider_id] = history_row
        changes.append({
            "provider_id": provider_id,
            "unsafe_urls": unsafe_urls,
            "safe_fallback": safe_direct,
        })
    return changes


def update_history_row(history_row: dict[str, Any], item: dict[str, Any]) -> None:
    """Persist consecutive address-authority outcomes for autonomous arbitration."""
    # DOMAIN_AUTHORITY_FAILURE_MEMORY_V1
    status = str(item.get("status") or "inconclusive").strip().casefold()
    if status not in {"validated", "site_validated"}:
        # Search confirmation is an unfinished positive observation, not a failure.
        if status == "pending_confirmation":
            return
        previous = history_row.get("authority_failures") if isinstance(history_row.get("authority_failures"), dict) else {}
        history_row["authority_failures"] = {
            "consecutive": max(0, int(previous.get("consecutive") or 0)) + 1,
            "last_status": status,
            "last_reason": str(item.get("reason") or ""),
            "last_seen": now_iso(),
        }
        return
    history_row.pop("authority_failures", None)
    terminal = str(item.get("official_site") or "").rstrip("/")
    if not terminal:
        return
    current = history_row.get("current") if isinstance(history_row.get("current"), dict) else None
    if current and str(current.get("url") or "").rstrip("/") != terminal:
        previous = [current, *(history_row.get("previous") or [])]
        history_row["previous"] = previous[:5]
    next_source_type = item.get("selected_source_type")
    next_source = item.get("selected_source")
    same_current = bool(
        current
        and str(current.get("url") or "").rstrip("/") == terminal
        and current.get("source_type") == next_source_type
        and current.get("source") == next_source
    )
    history_row["current"] = {
        "url": terminal,
        "host": host(terminal),
        "validated_at": (
            current.get("validated_at")
            if same_current and current.get("validated_at")
            else now_iso()
        ),
        "last_seen": now_iso(),
        "source_type": next_source_type,
        "source": next_source,
    }
    history_row.pop("pending", None)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", default="health-output/provider-hub-report.json")
    parser.add_argument("--apply", action="store_true")
    parser.add_argument("--domain-only", action="store_true", help="When applying, update only provider_patches.<id>.official_site plus domain history; never API/routes/fix metadata.")
    parser.add_argument("--timeout", type=float, default=8.0)
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--mode", choices=("quick", "deep"), default="quick")
    parser.add_argument("--include-disabled", action="store_true")
    parser.add_argument(
        "--search-disabled",
        action="store_true",
        help="Allow deep search-engine fallback for disabled providers without re-enabling them.",
    )
    parser.add_argument("--provider", action="append", default=[])
    args = parser.parse_args()

    config = load_json(CONFIG_PATH, {})
    hubs = merge_hub_registry(config)
    history = load_json(HISTORY_PATH, {"schema_version": 1, "providers": {}})
    history.setdefault("schema_version", 1)
    history_providers = history.setdefault("providers", {})
    history_providers_before = json.dumps(history_providers, sort_keys=True, ensure_ascii=False)
    selected_ids = {canonical_provider_id(item) for item in args.provider}
    sanitize_hubs = (
        {provider_id: cfg for provider_id, cfg in hubs.items() if provider_id in selected_ids}
        if selected_ids
        else hubs
    )
    security_route_sanitizations = (
        sanitize_unsafe_published_routes(config, sanitize_hubs, history_providers)
        if args.apply and not args.domain_only
        else []
    )

    work: list[tuple[str, dict[str, Any], dict[str, Any]]] = []
    for provider_id, cfg in sorted(hubs.items()):
        if selected_ids and provider_id not in selected_ids:
            continue
        disabled = str(cfg.get("manifest_status") or "").casefold() in {"désactivé", "desactive", "disabled"}
        if not args.include_disabled and disabled:
            continue
        effective_cfg = dict(cfg)
        if args.domain_only:
            if not has_authoritative_hub_source(cfg):
                continue
            effective_cfg["_domain_only"] = True
        provider_patch = (
            config.get("provider_patches", {}).get(provider_id, {})
            if isinstance(config.get("provider_patches"), dict)
            else {}
        )
        if isinstance(provider_patch, dict) and is_http_url(provider_patch.get("official_site")):
            # Read-only handoff: this is fallback/LKG state, never fresh hub proof.
            effective_cfg["_published_official_site"] = str(provider_patch["official_site"]).rstrip("/")
        if args.search_disabled and disabled:
            effective_cfg["search_when_disabled"] = True
        work.append((provider_id, effective_cfg, history_providers.setdefault(provider_id, {})))

    report: dict[str, Any] = {
        "schema_version": 3,
        "generated_at": now_iso(),
        "mode": args.mode,
        "providers": {},
        "applied": 0,
        "security_route_sanitizations": security_route_sanitizations,
    }
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, min(args.workers, 16))) as pool:
        future_map = {
            pool.submit(resolve_one, provider_id, cfg, history_row, args.mode, args.timeout): (provider_id, cfg, history_row)
            for provider_id, cfg, history_row in work
        }
        for future in concurrent.futures.as_completed(future_map):
            provider_id, cfg, history_row = future_map[future]
            try:
                item = future.result()
            except Exception as exc:
                item = {"provider_id": provider_id, "status": "inconclusive", "reason": "exception", "error": f"{type(exc).__name__}: {exc}"}
            if args.apply:
                update_history_row(history_row, item)
            if args.apply and item.get("status") in {"validated", "site_validated"}:
                if args.domain_only:
                    patch = config.setdefault("provider_patches", {}).setdefault(provider_id, {})
                    before_site = str(patch.get("official_site") or "").rstrip("/")
                    next_site = str(item["official_site"]).rstrip("/")
                    changes = []
                    if before_site != next_site:
                        patch["official_site"] = next_site
                        changes.append({"from": before_site, "to": next_site, "kind": "official_site"})
                    item["applied_changes"] = changes
                    report["applied"] += len(changes)
                else:
                    changes = update_provider_patch(
                        config, provider_id, cfg, str(item["official_site"]),
                        item.get("validated_api"), history_row, item.get("documented_routes") or [],
                    )
                    item["applied_changes"] = changes
                    report["applied"] += len(changes)
            report["providers"][provider_id] = item

    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(output, report)
    if args.apply:
        atomic_write_json(CONFIG_PATH, config)
        history_changed = (
            json.dumps(history_providers, sort_keys=True, ensure_ascii=False)
            != history_providers_before
        )
        if history_changed:
            history["updated_at"] = now_iso()
        atomic_write_json(HISTORY_PATH, history)
    validated = sum(1 for row in report["providers"].values() if row.get("status") in {"validated", "site_validated"})
    retained = sum(1 for row in report["providers"].values() if row.get("status") == "retained_last_known_good")
    pending = sum(1 for row in report["providers"].values() if row.get("status") == "pending_confirmation")
    print(f"provider hub resolution complete: validated={validated} retained_lkg={retained} pending={pending} applied={report['applied']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
