#!/usr/bin/env python3
"""V36: preserve provider-owned episodic identity across an exact episode hop.

This migration is provider-agnostic. It does not create routes and never copies
the requested TMDB title into source identity. Identity is attached only after:
- ProviderBase has selected an exact same-origin season/episode link;
- a provider-owned title observed in the detail HTML or detail URL exactly
  matches one of the expected aliases;
- that exact hop produced a stream row.

Rows remain readable without identity when those conditions are not met.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "scripts" / "provider_base_store.py"
MARKER = "NIAKVIO_PROVIDER_EPISODE_SOURCE_IDENTITY_V36"

HELPERS = r'''/* NIAKVIO_PROVIDER_EPISODE_SOURCE_IDENTITY_V36 */
function _spv36ProviderSourceTitle(html, detailUrl, meta) {
  const expected = _spv4Titles(meta)
    .map(function(value){return {raw:_text(value).trim(),slug:_slug(value)}})
    .filter(function(row){return !!row.slug});
  if (!expected.length) return "";
  const candidates = [];
  function add(value) {
    value = _text(value).replace(/\s+/g, " ").trim();
    if (value && value.length <= 500 && candidates.indexOf(value) < 0) candidates.push(value);
  }
  const source = _text(html).slice(0, 1048576);
  for (const re of [
    /<h1\b[^>]*>([\s\S]{1,800}?)<\/h1>/gi,
    /<h2\b[^>]*>([\s\S]{1,800}?)<\/h2>/gi,
    /<title\b[^>]*>([\s\S]{1,800}?)<\/title>/gi
  ]) {
    let match, scanned = 0;
    while ((match = re.exec(source)) !== null && scanned++ < 8) add(_htmlVisibleText(match[1]));
  }
  try {
    const parsed = new URL(_text(detailUrl));
    const segments = decodeURIComponent(parsed.pathname || "").split("/").filter(Boolean).reverse();
    for (const segment of segments.slice(0, 4)) add(segment.replace(/\.(?:html?|php)$/i, "").replace(/[-_]+/g, " "));
  } catch (_) {}
  for (const candidate of candidates) {
    const slug = _slug(candidate);
    if (!slug) continue;
    if (expected.some(function(row){return row.slug === slug})) return candidate;
  }
  return "";
}
function _spv36AttachEpisodeIdentity(rows, sourceTitle, mediaType, season, episode) {
  if (!Array.isArray(rows) || !rows.length || !sourceTitle) return rows;
  const media = _mediaNamespace(mediaType);
  if (media !== "tv" && media !== "anime") return rows;
  if (season == null || episode == null) return rows;
  const rawSeason = _text(season).trim();
  const seasonNumber = rawSeason !== "" && Number(rawSeason) === 0 ? 0 : Math.max(1, Number(season) || 1);
  const episodeNumber = Math.max(1, Number(episode) || 1);
  return rows.map(function(row) {
    if (!row || typeof row !== "object") return row;
    return Object.assign({}, row, {
      niakvioIdentityAuthority: "provider-source-coordinate-v1",
      niakvioIdentitySourceTitle: sourceTitle,
      niakvioIdentityMediaType: media,
      niakvioIdentitySeason: seasonNumber,
      niakvioIdentityEpisode: episodeNumber,
      niakvioPresentationOnly: true
    });
  });
}
'''


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if text.count(old) != 1:
        raise AssertionError(f"V36 {label} anchor count={text.count(old)}")
    return text.replace(old, new, 1)


def patch() -> bool:
    text = TARGET.read_text(encoding="utf-8")
    before = text
    if MARKER in text:
        validate(text)
        return False

    text = replace_once(
        text,
        "/* NIAKVIO_PROVIDER_EPISODE_HOP_V22 */",
        HELPERS + "\n/* NIAKVIO_PROVIDER_EPISODE_HOP_V22 */",
        "helper insertion",
    )
    text = replace_once(
        text,
        '''async function _spv22ResolveEpisodeHop(html, detailUrl, mediaType, season, episode) {
  if (_text(mediaType).toLowerCase() === "movie" || season == null || episode == null) return [];
  const episodeLinks = _spv22EpisodeLinks(html, detailUrl, season, episode);
  if (!episodeLinks.length) return [];
  const fallbacks = [];''',
        '''async function _spv22ResolveEpisodeHop(html, detailUrl, mediaType, season, episode, meta) {
  if (_text(mediaType).toLowerCase() === "movie" || season == null || episode == null) return [];
  const episodeLinks = _spv22EpisodeLinks(html, detailUrl, season, episode);
  if (!episodeLinks.length) return [];
  const sourceTitle = _spv36ProviderSourceTitle(html, detailUrl, meta);
  const fallbacks = [];''',
        "episode-hop signature",
    )
    text = replace_once(
        text,
        '''  const deduped = _dedupeStreamRows(streams);
  if (deduped.length) return deduped.slice(0, 40);
  return _spv216FallbackStreams(fallbacks).slice(0, 40);
}
async function _resolveHtml''',
        '''  const deduped = _dedupeStreamRows(streams);
  if (deduped.length) return _spv36AttachEpisodeIdentity(deduped.slice(0, 40), sourceTitle, mediaType, season, episode);
  return _spv36AttachEpisodeIdentity(_spv216FallbackStreams(fallbacks).slice(0, 40), sourceTitle, mediaType, season, episode);
}
async function _resolveHtml''',
        "episode-hop return",
    )
    for old, new, label in (
        (
            "await _spv22ResolveEpisodeHop(html, resolvedDetailUrl, mediaType, season, episode);",
            "await _spv22ResolveEpisodeHop(html, resolvedDetailUrl, mediaType, season, episode, meta);",
            "resolve-html call",
        ),
        (
            "await _spv22ResolveEpisodeHop(scopedPayloadValue, payload.base || stepUrl, mediaType, season, episode);",
            "await _spv22ResolveEpisodeHop(scopedPayloadValue, payload.base || stepUrl, mediaType, season, episode, meta);",
            "provider-plan call",
        ),
        (
            "await _spv22ResolveEpisodeHop(html, base, mediaType, season, episode);",
            "await _spv22ResolveEpisodeHop(html, base, mediaType, season, episode, meta);",
            "source-family call",
        ),
    ):
        text = replace_once(text, old, new, label)

    validate(text)
    TARGET.write_text(text, encoding="utf-8")
    return text != before


def validate(text: str | None = None) -> None:
    source = text if text is not None else TARGET.read_text(encoding="utf-8")
    if source.count(MARKER) != 1:
        raise AssertionError(f"V36 marker cardinality invalid: {source.count(MARKER)}")
    required = (
        "function _spv36ProviderSourceTitle(html, detailUrl, meta) {",
        "function _spv36AttachEpisodeIdentity(rows, sourceTitle, mediaType, season, episode) {",
        'niakvioIdentityAuthority: "provider-source-coordinate-v1"',
        "async function _spv22ResolveEpisodeHop(html, detailUrl, mediaType, season, episode, meta) {",
        "const sourceTitle = _spv36ProviderSourceTitle(html, detailUrl, meta);",
        "_spv36AttachEpisodeIdentity(deduped.slice(0, 40), sourceTitle, mediaType, season, episode)",
        "await _spv22ResolveEpisodeHop(html, resolvedDetailUrl, mediaType, season, episode, meta);",
        "await _spv22ResolveEpisodeHop(scopedPayloadValue, payload.base || stepUrl, mediaType, season, episode, meta);",
        "await _spv22ResolveEpisodeHop(html, base, mediaType, season, episode, meta);",
    )
    for token in required:
        if token not in source:
            raise AssertionError(f"V36 ProviderBase contract missing: {token}")
    if source.count("niakvioIdentityAuthority: \"provider-source-coordinate-v1\"") != 1:
        raise AssertionError("V36 must own exactly one generic source-coordinate emission")
    if "niakvioIdentitySourceTitle: meta" in source:
        raise AssertionError("V36 may not copy TMDB/request title into provider source identity")
    if source.count("_spv22ResolveEpisodeHop(") != 4:
        raise AssertionError("V36 episode-hop call cardinality changed")


def main() -> int:
    changed = patch()
    validate()
    print(f"PROVIDER_EPISODE_SOURCE_IDENTITY_V36_OK changed={str(changed).lower()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
