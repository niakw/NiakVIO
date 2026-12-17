'use strict';

const NON_MEDIA_HOST = /(?:^|\.)(?:youtube\.com|youtu\.be|facebook\.com|instagram\.com|twitter\.com|x\.com|telegram\.me|t\.me|themoviedb\.org)$/i;
const STATIC_PATH = /\.(?:css|js|jpe?g|png|gif|webp|svg|avif|ico|woff2?|ttf)(?:[?#]|$)/i;
const PLAYER_OWNED_KEY = /(?:server(?:_link)?|player|embed|stream|source|video|file|download|mirror)/i;
const PLAYER_CONTEXT = /(?:lecteur|server|player|embed|stream|watch|download|mirror|source|video|direct|vf|vostfr|2160|1080|720|480|4k|uhd|m3u8|mp4)/i;
const QUALITY_CONTEXT = /(?:lecteur|server|player|embed|stream|watch|download|mirror|source|video|direct|vf|vostfr|m3u8|mp4|quality|resolution|height|rendition)/i;
const PLAYER_PATH = /\/(?:e|embed|player|watch|play|video|stream|server|source|download|file|v)(?:[/?#.-]|$)/i;

function normalizeQuality(value) {
  const text = String(value || '').toLowerCase();
  if (/\b(?:2160p?|4k|uhd)\b/.test(text)) return 2160;
  const match = text.match(/\b(1440|1080|720|576|540|480|360)p?\b/);
  return match ? Number(match[1]) : 0;
}

function candidate(raw, base, trustedContext) {
  const value = String(raw || '').replace(/&amp;/gi, '&').replace(/\\\//g, '/').trim();
  if (!value || value.length > 1800) return null;
  if (!/^(?:https?:)?\/\//i.test(value) && !/[\/?#]/.test(value)) return null;
  let parsed;
  try { parsed = new URL(value, base || undefined); } catch { return null; }
  if (!/^https?:$/i.test(parsed.protocol)) return null;
  const host = String(parsed.hostname || '').toLowerCase();
  const path = String(parsed.pathname || '') + String(parsed.search || '');
  if (!host || NON_MEDIA_HOST.test(host) || STATIC_PATH.test(path)) return null;
  const direct = /\.(?:m3u8|mpd|mp4|mkv|webm)(?:[?#]|$)/i.test(path);
  if (!trustedContext && !direct && !PLAYER_PATH.test(path)) return null;
  parsed.hash = '';
  return { key: parsed.toString(), host };
}

// Static, source-owned player bundles can expose a numbered server fan-out
// without emitting any iframe in the server HTML. Read only bounded JavaScript
// literals; never evaluate downloaded code or synthesize media evidence.
// "movieURL" templates use the requested TMDB id; "imdb_id" templates need
// independent TMDB metadata and MUST NOT fall back to a TMDB number.
function indexedScriptPlayerCandidates(value, baseUrl) {
  const script = String(value || '').slice(0, 262144);
  if (!script.includes('movieURL:') || !script.includes('seriesURL:')) {
    return { count: 0, hosts: [] };
  }
  // An actual rendered positional label ties list order to "Server N".
  if (!/["']Server\s+["']\s*,\s*[A-Za-z_$][\w$]*\s*\+\s*1/.test(script)) {
    return { count: 0, hosts: [] };
  }
  const sources = new Set();
  const pattern = /label:("(?:\\.|[^"\\]){1,120}"),movieURL:("(?:\\.|[^"\\]){1,240}")\.concat\(\s*null==([A-Za-z_$][\w$]*)\?void 0:\3\.(?:id|imdb_id)(?:\s*,\s*("(?:\\.|[^"\\]){0,120}"))?\s*\),seriesURL:/g;
  let m, count = 0;
  while ((m = pattern.exec(script)) !== null && count < 96) {
    let literal;
    try { literal = JSON.parse(m[2]); } catch { continue; }
    if (!/^(?:https?:)?\/\//i.test(literal)) continue;
    try {
      const parsed = new URL(literal.startsWith('//') ? 'https:' + literal : literal, baseUrl || undefined);
      if (parsed.protocol !== 'https:' && parsed.protocol !== 'http:') continue;
      if (parsed.username || parsed.password || !parsed.hostname) continue;
      if (/^(?:localhost|.*\.localhost|.*\.local|.*\.internal)$/i.test(parsed.hostname)) continue;
      if (/^(?:0|10|127|169\.254|192\.168)\./.test(parsed.hostname)) continue;
      count++;
      sources.add(parsed.hostname.toLowerCase());
    } catch { continue; }
  }
  // A single literal near a "Server" heading may be unrelated to a selector.
  return count >= 2 ? { count, hosts: [...sources].sort().slice(0, 32) }
    : { count: 0, hosts: [] };
}

// A different source-owned player family uses named React selectors rather
// than "Server N": \`{title:"Rive",source:"tv"!==a?"https://...".concat(id)...}\`.
// The source must also bind its list to a streaming-provider selector. Parse
// static declarations only: remote JS is NEVER executed and URLs are not
// promoted to a playable-media claim. A query IMDb id must not be inferred
// from a TMDB number; this observer records only host/count, not URLs.
function namedScriptPlayerCandidates(value) {
  const script = String(value || '').slice(0, 262144);
  if (!script.includes('streamingProvider:') ||
      !script.includes(',source:"tv"!==')) return { count: 0, hosts: [] };
  const hostNames = new Set();
  const names = new Set();
  const pattern = /\{title:"([^"\\]{2,100})",source:"tv"!==[A-Za-z_$][\w$]*\?"(https?:\/\/[^"\\]{8,260})"\.concat\(\s*([A-Za-z_$][\w$]*)/g;
  let m, count = 0, mediaIntent = 0;
  while ((m = pattern.exec(script)) !== null && count < 48) {
    const name = m[1], url = m[2], binding = m[3];
    if (names.has(name) || !/^[A-Za-z_$][\w$]*$/.test(binding)) continue;
    try {
      const parsed = new URL(url);
      if (!/^https?:$/.test(parsed.protocol) || parsed.username || parsed.password) continue;
      const host = parsed.hostname.toLowerCase();
      if (!host || /(?:^localhost$|\.localhost$|\.local$|\.internal$)/.test(host) ||
          /^(?:0|10|127|169\.254|192\.168|172\.(?:1[6-9]|2\d|3[01]))\./.test(host)) continue;
      // The family signature is not granted by unrelated title/source cards.
      if (/\/(?:embed|watch|player|movie|tv|video|stream|api\/film)(?:[/?#._-]|$)/i.test(parsed.pathname) ||
          /\/directstream(?:\.php)?/i.test(parsed.pathname)) mediaIntent++;
      names.add(name);
      hostNames.add(host);
      count++;
    } catch { continue; }
  }
  return count >= 2 && mediaIntent >= 2
    ? { count, hosts: [...hostNames].sort().slice(0, 32) }
    : { count: 0, hosts: [] };
}

function indexedPlayerCandidateCount(text) {
  const indices = new Set();
  const tag = /<(?:button|a|li|div)\b[^>]{0,1800}>/gi;
  let match;
  while ((match = tag.exec(text)) !== null && indices.size < 128) {
    const rawTag = String(match[0] || '');
    const indexMatch = rawTag.match(/\bdata-(?:i|index|player-index|server-index)\s*=\s*(?:["']\s*)?(\d{1,4})/i);
    if (!indexMatch) continue;
    const roleMenuItem = /\brole\s*=\s*["']menuitem["']/i.test(rawTag);
    const around = text.slice(Math.max(0, match.index - 180), Math.min(text.length, tag.lastIndex + 360));
    if (!roleMenuItem && !PLAYER_CONTEXT.test(around)) continue;
    if (!PLAYER_CONTEXT.test(around)) continue;
    indices.add(Number(indexMatch[1]));
  }
  return indices.size;
}

function structuredPlayerCandidates(value, base) {
  let root = value;
  if (typeof root === 'string') {
    const trimmed = root.trim();
    if (!trimmed || !/^[\[{]/.test(trimmed)) return new Map();
    try { root = JSON.parse(trimmed); } catch { return new Map(); }
  }
  if (!root || typeof root !== 'object') return new Map();
  const out = new Map();
  const seen = new Set();

  function add(raw) {
    const row = candidate(raw, base, true);
    if (row) out.set(row.key, row.host);
  }

  function addUntrusted(raw) {
    const row = candidate(raw, base, false);
    if (row) out.set(row.key, row.host);
  }

  function trustedValue(raw, depth) {
    if (depth > 7 || raw == null) return;
    if (typeof raw === 'string') { add(raw); return; }
    if (Array.isArray(raw)) {
      for (const value of raw.slice(0, 128)) trustedValue(value, depth + 1);
      return;
    }
    if (typeof raw !== 'object') return;
    for (const [key, value] of Object.entries(raw).slice(0, 128)) {
      if (typeof value === 'string' && /^(?:url|href|src|link|file|embed|player|server_link)$/i.test(String(key))) add(value);
      else trustedValue(value, depth + 1);
    }
  }

  function walk(node, depth) {
    if (depth > 7 || node == null || out.size >= 128) return;
    if (Array.isArray(node)) {
      for (const value of node.slice(0, 128)) walk(value, depth + 1);
      return;
    }
    if (typeof node !== 'object') return;
    if (seen.has(node)) return;
    seen.add(node);
    for (const [key, value] of Object.entries(node).slice(0, 128)) {
      if (PLAYER_OWNED_KEY.test(String(key))) trustedValue(value, depth + 1);
      else if (String(key).toLowerCase() === 'link' && typeof value === 'string') addUntrusted(value);
      walk(value, depth + 1);
    }
  }

  walk(root, 0);
  return out;
}

function extractResponseVariantHints(value, options = {}) {
  const base = String(options.baseUrl || '');
  let text = '';
  if (typeof value === 'string') text = value;
  else {
    try { text = JSON.stringify(value); } catch { text = ''; }
  }
  if (!text) return {
    declared_player_candidate_count: 0,
    declared_url_player_candidate_count: 0,
    declared_indexed_player_candidate_count: 0,
    declared_player_hosts: [],
    declared_quality_heights: [],
  };
  text = text.slice(0, 1024 * 1024);
  const urls = new Map();
  const structured = structuredPlayerCandidates(value, base);
  const qualities = new Set();

  const qualityPattern = /\b(?:2160p?|1440p?|1080p?|720p?|576p?|540p?|480p?|360p?|4k|uhd)\b/gi;
  let qualityMatch;
  while ((qualityMatch = qualityPattern.exec(text)) !== null) {
    const around = text.slice(Math.max(0, qualityMatch.index - 120), Math.min(text.length, qualityPattern.lastIndex + 120));
    if (!QUALITY_CONTEXT.test(around)) continue;
    const height = normalizeQuality(qualityMatch[0]);
    if (height) qualities.add(height);
  }

  const keyed = /["']?([A-Za-z0-9_.-]{1,64})["']?\s*[:=]\s*["'](https?:\\?\/\\?\/[^"'<>\s]{3,1600})["']/gi;
  let match;
  while ((match = keyed.exec(text)) !== null && urls.size < 64) {
    const row = candidate(match[2], base, PLAYER_OWNED_KEY.test(match[1]));
    if (row) urls.set(row.key, row.host);
  }

  // Only an actual player-bearing element may confer a reader candidate.
  // The old attribute scan used nearby page words (including a global
  // "Server 16" heading) and promoted ordinary /movies/* navigation anchors.
  // That produced false "player" counts for catalogue pages.
  const tags = /<(iframe|video|source|a|button|div|li|option)\b([^>]{0,8192})>/gi;
  const attributes = /\b(href|src|data-src|data-url|data-link|data-player|data-embed)\s*=\s*(["'])([^"']{1,1600})\2/gi;
  while ((match = tags.exec(text)) !== null && urls.size < 64) {
    const tag = match[1].toLowerCase();
    const element = match[2];
    let attribute;
    attributes.lastIndex = 0;
    while ((attribute = attributes.exec(element)) !== null && urls.size < 64) {
      const field = attribute[1].toLowerCase();
      const embeddedElement = ['iframe', 'video', 'source'].includes(tag);
      const explicitPlayerField = /^(?:data-player|data-embed|data-src|data-url)$/.test(field);
      // A generic href cannot become a reader just because "Server"
      // appears elsewhere in the HTML. Candidate's path/media check is
      // authoritative unless the source element explicitly owns playback.
      const trusted = embeddedElement || explicitPlayerField;
      const row = candidate(attribute[3], base, trusted);
      if (row) urls.set(row.key, row.host);
    }
  }

  // Free-floating absolute URLs must identify a player route or media asset.
  // Context in an unrelated nearby description is not sufficient.
  const absolute = /https?:\\?\/\\?\/[^\s"'<>\\]{4,1600}/gi;
  while ((match = absolute.exec(text)) !== null && urls.size < 64) {
    // A JS template ending at `"https://reader/embed/movie/".concat(tmdb)`
    // is not a runnable URL. Only source-owned template enumeration may
    // account for it; the ordinary URL count must stay at zero.
    if (/^["']\.concat\s*\(/.test(text.slice(absolute.lastIndex, absolute.lastIndex + 24))) continue;
    const row = candidate(match[0], base, false);
    if (row) urls.set(row.key, row.host);
  }

  const effectiveUrls = structured.size ? structured : urls;
  const scriptFanout = indexedScriptPlayerCandidates(text, base);
  const namedFanout = namedScriptPlayerCandidates(text);
  const indexedCount = Math.max(indexedPlayerCandidateCount(text), scriptFanout.count, namedFanout.count);
  return {
    declared_player_candidate_count: Math.max(effectiveUrls.size, indexedCount),
    declared_url_player_candidate_count: effectiveUrls.size,
    declared_indexed_player_candidate_count: indexedCount,
    declared_player_hosts: [...new Set([...effectiveUrls.values(), ...scriptFanout.hosts, ...namedFanout.hosts])].sort().slice(0, 32),
    declared_quality_heights: [...qualities].sort((a, b) => a - b).slice(0, 12),
  };
}

// A security/interstitial document is never evidence of a playable reader,
// variant, quality or player host. Keep HTTP/WAF diagnostics in the network
// trace, but quarantine candidate hints even when a challenge returned 200.
// Do not alter the underlying HTTP response, provider bytes or content parser.
function quarantineChallengeVariantHints(hints, challenge) {
  if (!challenge) return hints;
  return {
    declared_player_candidate_count: 0,
    declared_url_player_candidate_count: 0,
    declared_indexed_player_candidate_count: 0,
    declared_player_hosts: [],
    declared_quality_heights: [],
  };
}

module.exports = { extractResponseVariantHints, quarantineChallengeVariantHints };
