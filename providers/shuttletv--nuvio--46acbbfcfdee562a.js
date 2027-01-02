/* BEGIN NIAKVIO_PROVIDER */
/* NIAKVIO_PROVIDER_ID:shuttletv */
/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */
/* NIAKVIO_PROVIDER_BASE_AUTHORING:niakvio-owned-v3 */
"use strict";

function _uniq(values) {
  return [...new Set((values || []).filter(Boolean))];
}
function _origin(value) {
  try { return new URL(value).origin; } catch (_) { return ""; }
}
function _substituteDomain(raw) {
  const value = _text(raw).trim();
  if (!value) return value;
  try {
    const parsed = new URL(value);
    const mapping = NIAKVIO_PROVIDER_MODEL.domainSubstitutions &&
      typeof NIAKVIO_PROVIDER_MODEL.domainSubstitutions === "object"
      ? NIAKVIO_PROVIDER_MODEL.domainSubstitutions
      : {};
    const host = _text(parsed.hostname).toLowerCase();
    const target = _text(mapping[host]).toLowerCase();
    if (target) parsed.hostname = target;
    return parsed.toString();
  } catch (_) {
    return value;
  }
}
function _absolute(value, base) {
  try { return _substituteDomain(new URL(value, base).toString()); } catch (_) { return ""; }
}
function _text(value) {
  return String(value == null ? "" : value);
}
function _embeddedText(value) {
  return _text(value).split("\\/").join("/").replace(
    /\\u002[fF]|\\u003[aA]|\\u0026|\\u003[dD]|\\"|&quot;|&#34;|&amp;/gi,
    token => {
      const normalized = token.toLowerCase();
      if (normalized === "\\u002f") return "/";
      if (normalized === "\\u003a") return ":";
      if (normalized === "\\u0026" || normalized === "&amp;") return "&";
      if (normalized === "\\u003d") return "=";
      if (normalized === '\\"' || normalized === "&quot;" || normalized === "&#34;") return '"';
      return token;
    }
  );
}
function _slug(value) {
  return _text(value)
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}
function _directMedia(url) {
  return /\.(?:m3u8|mpd|mp4|mkv|webm)(?:[?#]|$)|\/(?:hls|dash|stream)(?:\/|[?#]|$)/i.test(_text(url));
}
function _extractUrls(text, base) {
  const out = [];
  const normalized = _embeddedText(text);
  const patterns = [
    /(?:src|href|file|url|pathname|permalink|embedUrl|embed_url|contentUrl|data-(?:src|url|video|embed|player|file|stream|link|href))\s*["']?\s*[:=]\s*["']([^"'<>\s]+)["']/gi,
    /["'](\/(?:api|watch|embed|player|play|video|videos|stream|streams|source|sources|server|servers|resolve|proxy|manifest|hls|dash|action)(?:[^"'<>\\\s]{0,500}))["']/gi,
    /https?:\/\/[^"'<>\s]+/gi
  ];
  for (const pattern of patterns) {
    let match;
    while ((match = pattern.exec(normalized))) {
      const raw = match[1] || match[0] || "";
      const absolute = _absolute(raw, base);
      if (absolute && /^https?:/i.test(absolute)) out.push(absolute);
      if (out.length >= 240) break;
    }
  }
  return _uniq(out);
}
/* NIAKVIO_PROVIDER_CANONICAL_MEDIA_TRANSPORT_V32 */
function _mediaNamespace(mediaType) {
  // This helper is provider transport, not TMDB identity namespace. Core has
  // already applied any explicit requestTypeAliases before invoking ProviderBase.
  // Preserve canonical anime by default, matching the official Nuvio ABI.
  let value = _text(mediaType || "movie").toLowerCase();
  if (value === "series" || value === "show" || value === "other") value = "tv";
  if (value === "anime") return "anime";
  return value === "movie" ? "movie" : "tv";
}
function _tmdbNamespace(mediaType) {
  try {
    const ctx = typeof globalThis !== "undefined" ? globalThis.__nuvioMediaContext : null;
    if (ctx && (ctx.tmdbNamespace === "movie" || ctx.tmdbNamespace === "tv")) return ctx.tmdbNamespace;
  } catch (_) {}
  return _mediaNamespace(mediaType) === "movie" ? "movie" : "tv";
}
function _playerLike(url) {
  try {
    const parsed = new URL(url);
    const host = _text(parsed.hostname).toLowerCase();
    // Shared download/intermediate hosts used by multiple catalogue providers.
    // They are resolver pages, not playable output, so the bounded crawler may
    // traverse them but _directMedia() must still prove the final stream.
    if (/(?:^|\.)(?:abhilinks\.(?:site|life)|vcloud\.zip|hubcloud\.[a-z0-9.-]+|driveseed\.[a-z0-9.-]+|hubdrive\.[a-z0-9.-]+|gdflix\.[a-z0-9.-]+)$/i.test(host)) {
      return true;
    }
    const providerOrigin = _runtimeBases().some(base => _origin(base) === parsed.origin);
    if (!providerOrigin && /^\/e\/[^/?#]+(?:[/?#]|$)/i.test(parsed.pathname + parsed.search)) return true;
    return /\/(?:watch|embed|player|play|video|videos|stream|streams|source|sources|server|servers|resolve|proxy|drive|download|file|files)(?:[/?#.-]|$)/i.test(parsed.pathname + parsed.search);
  } catch (_) {
    return false;
  }
}
function _crawlUrlScore(url) {
  try {
    // HTML reader /stream URLs are not proven files and should not starve
    // the bounded queue ahead of observed manifest/MP4 paths.
    if (_crawlMediaFileUrl(url)) return 5000;
    const parsed = new URL(url);
    const host = _text(parsed.hostname).toLowerCase();
    const path = (parsed.pathname + parsed.search).toLowerCase();
    let score = 0;
    if (/(?:^|\.)(?:vcloud|hubcloud|driveseed|hubdrive|gdflix|gofile|pixeldrain|streamtape|vidmoly|filelions|filemoon|streamwish|wishfast|dood|doodstream|mixdrop|voe|lulustream|savefiles)\./i.test(host)) score += 900;
    if (/(?:^|\.)(?:abhilinks\.(?:site|life))$/i.test(host)) score += 500;
    if (/\/(?:watch|embed|player|play|video|stream|source|server|resolve|proxy|drive|download|file|files|dl|links?|redirect)(?:[/?#.-]|$)/i.test(path)) score += 420;
    if (/\/archives?\/\d+/i.test(path)) score += 180;
    if (/(?:^|\.)(?:t\.me|telegram\.me|facebook\.com|instagram\.com|twitter\.com|x\.com|youtube\.com|youtu\.be)$/i.test(host)) score -= 1600;
    if (/\/(?:feed|comments?\/feed|wp-json\/oembed|assets?|static|images?|icons?|fonts?)(?:[/?#.-]|$)/i.test(path)) score -= 1200;
    if (/\.(?:css|js|jpe?g|png|gif|webp|svg|avif|ico|woff2?|ttf)(?:[?#]|$)/i.test(path)) score -= 1600;
    return score;
  } catch (_) { return -5000; }
}
function _crawlCanonical(url) {
try {
const parsed = new URL(url);
if (!/^https?:$/i.test(parsed.protocol)) return "";
parsed.hash = "";
return parsed.toString();
} catch (_) { return ""; }
}
/* NIAKVIO_PROVIDER_INCOMPLETE_PLAYER_URL_REJECTION_V24_4 */
function _incompletePlayerUrl(url) {
  try {
    const parsed = new URL(_text(url));
    if (!/^https?:$/i.test(parsed.protocol)) return true;
    const path = _text(parsed.pathname).replace(/\/+$/, "");
    // A player family/type prefix without any content identity is a JavaScript
    // template fragment, not an executable player URL. Following it can throw
    // upstream or resolve unrelated/default content.
    if (/\/(?:embed|player|watch|play|video|stream)\/(?:movie|tv|series|anime)$/i.test(path)
        && !parsed.search && !parsed.hash) return true;
    return false;
  } catch (_) {
    return true;
  }
}
function _crawlEligible(url) {
  try {
    if (_directMedia(url)) return true;
    if (_incompletePlayerUrl(url)) return false;
    const parsed = new URL(url);
    if (!/^https?:$/i.test(parsed.protocol)) return false;
    const host = _text(parsed.hostname).toLowerCase();
    const path = (parsed.pathname + parsed.search).toLowerCase();
    const hash = _text(parsed.hash).toLowerCase();
    if (/^#(?:comments?|respond|reply|share)/i.test(hash)) return false;
    if (/(?:^|\.)(?:t\.me|telegram\.me|facebook\.com|instagram\.com|twitter\.com|x\.com|youtube\.com|youtu\.be)$/i.test(host)) return false;
    if (/\/(?:feed|comments?\/feed|wp-json(?:\/|$)|wp-admin|admin|login|register|signin|signup|collapse|assets?|static|images?|icons?|fonts?)(?:[/?#.-]|$)/i.test(path)) return false;
    if (/\.(?:css|js|jpe?g|png|gif|webp|svg|avif|ico|woff2?|ttf)(?:[?#]|$)/i.test(path)) return false;
    if (/(?:\+t\.uri|code%3a|message%3a|xhr%3a|\{status:)/i.test(path)) return false;
    return _playerLike(url) || _crawlUrlScore(url) > 0;
  } catch (_) { return false; }
}
/* NIAKVIO_PROVIDER_BASE_BOUNDED_EXTERNAL_ROOT_V10 */
function _crawlFollowable(url, fromUrl) {
  if (!_crawlEligible(url)) return false;
  if (_directMedia(url)) return true;
  try {
    const next = new URL(url);
    const from = new URL(fromUrl);
    const rootOnly = (next.pathname === "/" || next.pathname === "") && !next.search && !next.hash;
    if (rootOnly && next.origin !== from.origin) return false;
    return true;
  } catch (_) { return false; }
}
/* NIAKVIO_PROVIDER_PACKED_PLAYER_V18_6 */
function _spv186UnpackPackedPlayer(code) {
  const source = _text(code);
  if (!source.includes("p,a,c,k,e,d")) return source;
  try {
    function blocks(input) {
      const out = [];
      let pos = 0;
      while (true) {
        const start = input.indexOf("eval(function(p,a,c,k,e,d)", pos);
        if (start < 0) break;
        let depth = 0, single = false, double = false, escaped = false, i = start;
        for (; i < input.length; i++) {
          const ch = input[i];
          if (escaped) { escaped = false; continue; }
          if (ch === "\\") { escaped = true; continue; }
          if (!double && ch === "'") single = !single;
          else if (!single && ch === '"') double = !double;
          if (single || double) continue;
          if (ch === "(") depth += 1;
          else if (ch === ")") {
            depth -= 1;
            if (depth === 0) { i += 1; break; }
          }
        }
        if (i > start) out.push(input.slice(start, i));
        pos = Math.max(i, start + 1);
      }
      return out.slice(0, 8);
    }
    function decodeString(src, start) {
      const quote = src[start];
      if (quote !== "'" && quote !== '"') return null;
      let out = "", escaped = false, i = start + 1;
      for (; i < src.length; i++) {
        const ch = src[i];
        if (escaped) {
          if (ch === "n") out += "\n";
          else if (ch === "r") out += "\r";
          else if (ch === "t") out += "\t";
          else out += ch;
          escaped = false;
          continue;
        }
        if (ch === "\\") { escaped = true; continue; }
        if (ch === quote) return { value: out, end: i + 1 };
        out += ch;
      }
      return null;
    }
    function skipWs(src, i) { while (i < src.length && /\s/.test(src[i])) i += 1; return i; }
    function integer(src, i) {
      i = skipWs(src, i);
      const match = src.slice(i).match(/^\d+/);
      return match ? { value: parseInt(match[0], 10), end: i + match[0].length } : null;
    }
    function decodeBlock(block) {
      const call = block.indexOf("}(");
      if (call < 0) return null;
      let i = skipWs(block, call + 2);
      const payload = decodeString(block, i);
      if (!payload) return null;
      i = skipWs(block, payload.end);
      if (block[i] !== ",") return null;
      const radixRow = integer(block, i + 1);
      if (!radixRow || radixRow.value < 2 || radixRow.value > 62) return null;
      const radix = radixRow.value;
      i = skipWs(block, radixRow.end);
      if (block[i] !== ",") return null;
      const countRow = integer(block, i + 1);
      if (!countRow || countRow.value > 10000) return null;
      let count = countRow.value;
      i = skipWs(block, countRow.end);
      if (block[i] !== ",") return null;
      const wordsRow = decodeString(block, skipWs(block, i + 1));
      if (!wordsRow) return null;
      if (!/^\s*\.split\(\s*['"]\|['"]\s*\)/.test(block.slice(wordsRow.end, wordsRow.end + 32))) return null;
      const words = wordsRow.value.split("|").slice(0, 10000);
      function key(value) {
        return (value < radix ? "" : key(parseInt(value / radix, 10)))
          + ((value = value % radix) > 35 ? String.fromCharCode(value + 29) : value.toString(36));
      }
      const dictionary = {};
      while (count-- > 0) dictionary[key(count)] = words[count] || key(count);
      return payload.value.replace(/\b\w+\b/g, word => dictionary[word] || word);
    }
    let result = source;
    for (const block of blocks(source)) {
      const decoded = decodeBlock(block);
      if (decoded) result = result.replace(block, decoded);
    }
    return result;
  } catch (_) {
    return source;
  }
}
/* NIAKVIO_PROVIDER_PLAYER_ROUTE_VARIANT_V18_7 */
function _spv187PlayerRouteVariants(raw) {
  try {
    const parsed = new URL(_text(raw));
    if (!/^https?:$/i.test(parsed.protocol)) return [];
    const original = parsed.toString();
    const nextPath = _text(parsed.pathname).replace(
      /^\/(?:embed|e|f|d|file|download)\/([^/?#]+)\/?$/i,
      "/v/$1"
    );
    if (!nextPath || nextPath === parsed.pathname) return [];
    parsed.pathname = nextPath;
    parsed.hash = "";
    const next = _crawlCanonical(parsed.toString());
    return next && next !== _crawlCanonical(original) ? [next] : [];
  } catch (_) {
    return [];
  }
}
function _spv187PrioritizedPlayerRoutes(values) {
  const out = [];
  for (const raw of values || []) {
    const canonical = _crawlCanonical(raw);
    if (!canonical) continue;
    for (const variant of _spv187PlayerRouteVariants(canonical)) out.push(variant);
    out.push(canonical);
  }
  return _uniq(out);
}
function _spv187QueueScore(url) {
  let bonus = 0;
  try {
    const path = _text(new URL(url).pathname);
    if (/^\/v\/[A-Za-z0-9_-]{3,160}\/?$/i.test(path)) bonus = 1000;
  } catch (_) {}
  return _crawlUrlScore(url) + bonus;
}
/* NIAKVIO_PROVIDER_PLAYER_FORM_HANDOFF_V18_8 */
function _spv188DecodeAttr(value) {
  return _text(value).replace(/&(amp|quot|#39);/gi, function(_match, entity) {
    const key = String(entity).toLowerCase();
    return key === "quot" ? '"' : key === "#39" ? "'" : "&";
  });
}
function _spv188HtmlAttr(tag, name) {
  const source = _text(tag);
  const key = _text(name);
  if (!/^[A-Za-z][A-Za-z0-9_-]*$/.test(key)) return "";
  const quoted = source.match(new RegExp("\\b" + key + "\\s*=\\s*([\\\"'])([\\s\\S]*?)\\1", "i"));
  if (quoted) return _spv188DecodeAttr(quoted[2]);
  const bare = source.match(new RegExp("\\b" + key + "\\s*=\\s*([^\\s>]+)", "i"));
  return bare ? _spv188DecodeAttr(bare[1]) : "";
}
function _spv188PlayerForm(html, pageUrl) {
  const source = _text(html).slice(0, 524288);
  if (!source || !/^https?:\/\//i.test(_text(pageUrl))) return null;
  const forms = /<form\b([^>]*)>([\s\S]*?)<\/form\s*>/gi;
  let match, scanned = 0;
  while ((match = forms.exec(source)) && scanned++ < 8) {
    const attrs = match[1] || "";
    if (_spv188HtmlAttr(attrs, "id").toUpperCase() !== "F1") continue;
    const method = _spv188HtmlAttr(attrs, "method").toUpperCase();
    if (method && method !== "POST") continue;
    let page, target;
    try {
      page = new URL(pageUrl);
      target = new URL(_spv188HtmlAttr(attrs, "action") || page.toString(), page.toString());
    } catch (_) { return null; }
    if (!/^https?:$/i.test(target.protocol) || target.origin !== page.origin) return null;
    const params = new URLSearchParams();
    const inputs = match[2].match(/<input\b[^>]*>/gi) || [];
    for (const tag of inputs.slice(0, 32)) {
      const type = _spv188HtmlAttr(tag, "type").toLowerCase();
      if (type && type !== "hidden") continue;
      const name = _spv188HtmlAttr(tag, "name");
      if (!/^[A-Za-z0-9_.:-]{1,64}$/.test(name)) continue;
      const value = _spv188HtmlAttr(tag, "value").slice(0, 2048);
      params.append(name, value);
    }
    if (!params.has("file_code")) {
      const code = page.pathname.split("/").filter(Boolean).pop() || "";
      if (/^[A-Za-z0-9_-]{3,160}$/.test(code)) params.set("file_code", code);
    }
    if (![...params.keys()].length) return null;
    target.hash = "";
    return { url: target.toString(), body: params.toString() };
  }
  return null;
}
/* NIAKVIO_PROVIDER_SHARED_PLAYER_TRACE_V21 */
/* NIAKVIO_PROVIDER_OBFUSCATED_HLS_PLAYER_V21 */
function _spv21DecodedObfuscatedHls(html, pageUrl) {
  const source = _text(html).slice(0, 1048576);
  if (!source || !/^https?:\/\//i.test(_text(pageUrl))) return "";
  let hostname = "";
  try { hostname = new URL(pageUrl).hostname || ""; } catch (_) { return ""; }
  let videoUrl = "";

  // Current family: encoded string is base64, reversed, then XOR-decoded with
  // a key derived from the response hostname. The visible /troll/ HLS is a decoy.
  const dynamic = source.match(/\}\)\(["']([A-Za-z0-9+/=_-]{50,})["']\)/);
  if (dynamic && source.includes("reverse().join")) {
    const encoded = dynamic[1].replace(/-/g, "+").replace(/_/g, "/");
    let binary = "";
    try { binary = atob(encoded); } catch (_) {}
    if (binary) {
      let hostHash = 0;
      for (let index = 0; index < hostname.length; index += 1) {
        hostHash = (hostHash + hostname.charCodeAt(index)) & 255;
      }
      const reversed = binary.split("").reverse().join("");
      let decoded = "";
      for (let index = 0; index < reversed.length; index += 1) {
        const key = (0x3d + index * 89 + hostHash) & 255;
        decoded += String.fromCharCode(reversed.charCodeAt(index) ^ key);
      }
      if (/^https?:\/\//i.test(decoded) && /\.m3u8(?:[?#]|$)/i.test(decoded) && !/\/troll\//i.test(decoded)) {
        videoUrl = decoded;
      }
    }
  }

  // Legacy family: static repeating XOR key stored directly in the player JS.
  if (!videoUrl) {
    const legacy = /(?:var|let|const)\s+k=\[([0-9,\s]+)\],b=atob\(s\)[\s\S]*?return\s+\w+\}\)\(["']([A-Za-z0-9+/=_-]+)["']\)/g;
    let match, scanned = 0;
    while ((match = legacy.exec(source)) !== null && scanned++ < 8) {
      const keys = match[1].split(",").map(value => Number.parseInt(value.trim(), 10)).filter(Number.isFinite).slice(0, 64);
      if (!keys.length) continue;
      const encoded = match[2].replace(/-/g, "+").replace(/_/g, "/");
      let binary = "";
      try { binary = atob(encoded); } catch (_) { continue; }
      let decoded = "";
      for (let index = 0; index < binary.length; index += 1) {
        decoded += String.fromCharCode(binary.charCodeAt(index) ^ keys[index % keys.length]);
      }
      if (/^https?:\/\//i.test(decoded) && /\.m3u8(?:[?#]|$)/i.test(decoded) && !/\/troll\//i.test(decoded)) {
        videoUrl = decoded;
        break;
      }
    }
  }
  return videoUrl;
}
/* NIAKVIO_PROVIDER_VOE_JSON_PLAYER_V35 */
function _spv35VoeDecodedMedia(html) {
  try {
    const m = /<script[^>]*type=["']application\/json["'][^>]*>([\s\S]*?)<\/script>/i.exec(_text(html));
    if (!m) return "";
    const raw = JSON.parse(m[1]);
    const payload = Array.isArray(raw) ? raw[0] : (typeof raw === "string" ? raw : "");
    if (!payload) return "";
    let s = String(payload).replace(/[a-zA-Z]/g, function(ch) {
      const c = ch.charCodeAt(0), base = c < 91 ? 65 : 97;
      return String.fromCharCode(((c - base + 13) % 26) + base);
    });
    s = s.replace(/[^A-Za-z0-9+/=]/g, "");
    while (s.length % 4) s += "=";
    let binary = "";
    try { binary = atob(s); } catch (_) { return ""; }
    let shifted = "";
    for (let i = 0; i < binary.length; i += 1) shifted += String.fromCharCode((binary.charCodeAt(i) - 3) & 255);
    let reversed = shifted.split("").reverse().join("").replace(/[^A-Za-z0-9+/=]/g, "");
    while (reversed.length % 4) reversed += "=";
    let decoded = "";
    try { decoded = atob(reversed); } catch (_) { return ""; }
    let obj = null;
    try { obj = JSON.parse(decoded); } catch (_) {}
    let candidate = obj && typeof obj === "object"
      ? (obj.source || obj.direct_access_url || obj.file || "")
      : (/^https?:\/\//i.test(decoded) ? decoded.trim() : "");
    candidate = _text(candidate);
    if (!/^https?:\/\//i.test(candidate) || /test-videos\.co\.uk|big_buck_bunny|\/troll\/|troll\.m3u8/i.test(candidate)) return "";
    if (!/\.(?:m3u8|mp4)(?:[?#]|$)/i.test(candidate)) return "";
    return candidate;
  } catch (_) { return ""; }
}
/* NIAKVIO_PROVIDER_EXPLICIT_PLAYER_PAYLOAD_V24_1 */
function _spv241ExplicitPlayerPayloadUrls(text, base) {
  const source = _text(text).slice(0, 524288);
  const out = [];
  // Decode only values explicitly handed to a video/player function. This is
  // not a generic base64 sweep and cannot turn unrelated page data into routes.
  /* NIAKVIO_PROVIDER_EXPLICIT_PLAYER_PAYLOAD_V24_2 */
  const re = /(?:showVideo|loadVideo|setVideo|playVideo)\s*\(\s*["']([A-Za-z0-9+/_=-]{12,4096})["']\s*(?:,\s*["']?\d{1,4}["']?)?\s*\)/gi;
  let match, scanned = 0;
  while ((match = re.exec(source)) !== null && scanned++ < 24) {
    let encoded = _text(match[1]).replace(/-/g, "+").replace(/_/g, "/");
    while (encoded.length % 4) encoded += "=";
    let decoded = "";
    try { decoded = atob(encoded); } catch (_) { continue; }
    if (!decoded || decoded.length > 16384) continue;
    const direct = _absolute(decoded.trim(), base);
    if (/^https?:\/\//i.test(direct)) out.push(direct);
    out.push(..._extractUrls(decoded, base));
    if (out.length >= 48) break;
  }
  return _uniq(out).slice(0, 48);
}
/* NIAKVIO_PROVIDER_ADAPTIVE_PLAYER_FANOUT_V25 */
/* NIAKVIO_PROVIDER_MULTI_VARIANT_FANOUT_V26 */
/* NIAKVIO_PROVIDER_MEDIA_MIME_BEFORE_URL_V33 */
// A path named /stream, /hls or /dash is often an HTML/JSON reader.
// Only an explicit media file suffix may be advertised without a media MIME.
// Document responses must be parsed for their actual media children first.
function _crawlMediaFileUrl(url) {
  return /\.(?:m3u8|mpd|mp4|mkv|webm)(?:[?#]|$)/i.test(_text(url));
}
async function _crawlDirectMedia(seedUrls, referer, maxDepth) {
  const rankedSeeds = _spv187PrioritizedPlayerRoutes(seedUrls).filter(_crawlEligible).sort((a,b)=>_spv187QueueScore(b)-_spv187QueueScore(a));
  // Enumerate bounded announced readers/sources before the final stream cap.
  // A page may legitimately expose 20+ language/server/quality choices.
  const seedCap = Math.min(32, Math.max(8, rankedSeeds.length));
  const queue = rankedSeeds.slice(0, seedCap).map(url => ({ url, depth: 0, referer }));
  const seen = new Set();
  const streams = [];
  let requests = 0;
  const requestBudget = Math.min(32, Math.max(12, queue.length + 8));
  /* NIAKVIO_PROVIDER_NATIVE_PLAYER_HEDGE_V27 */
  /* NIAKVIO_PROVIDER_NATIVE_FETCH_CAPABILITY_GATE_V28 */
  // Official NuvioTV QuickJS fetch() directly calls synchronous __native_fetch
  // -> OkHttp Call.execute(). Two JS promises cannot overlap that bridge.
  // Never infer transport concurrency merely from presence of __native_fetch.
  // Unless the host explicitly offers a verified nonblocking capability,
  // retain sequential/full variant enumeration (including language tracks).
  let nativeHedge = false;
  try {
    const deadline = Number(globalThis.__nuvioProviderDeadlineMs);
    nativeHedge = globalThis.__nuvioNonBlockingNativeFetchV1 === true &&
      typeof globalThis.__native_fetch === "function" &&
      Number.isFinite(deadline) && deadline > Date.now() && queue.length > 1;
    if (nativeHedge) {
      const primaryOrigin = _origin(queue[0].url);
      const peer = queue.findIndex((row, index) =>
        index > 0 && _origin(row.url) && _origin(row.url) !== primaryOrigin);
      if (peer < 0) nativeHedge = false;
      else if (peer > 1) queue.splice(1, 0, queue.splice(peer, 1)[0]);
    }
  } catch (_) { nativeHedge = false; }
  let hedgeStopped = false;
  let resolveFirstDirect = null;
  const firstDirect = new Promise(resolve => { resolveFirstDirect = resolve; });
  function directMediaFound() {
    return streams.some(row => row && _directMedia(_text(row.url || "")) &&
      !/\/troll\/master\.m3u8(?:[?#]|$)/i.test(_text(row.url)));
  }
  async function crawlWorker() {
  while (!hedgeStopped && queue.length && requests < requestBudget && streams.length < 40) {
    queue.sort((a,b)=>_spv187QueueScore(b.url)-_spv187QueueScore(a.url));
    const row = queue.shift();
    if (!row || seen.has(row.url)) continue;
    seen.add(row.url);
    requests += 1;
    try {
      const response = await _fetch(row.url, {
        headers: row.referer ? { Referer: row.referer } : {}
      });
      if (hedgeStopped) return;
      const responseUrl = response.url || row.url;
      const contentType = _text(response.headers.get("content-type")).toLowerCase();
      // Never return a successful HTML/JSON player as a video merely because
      // its URL contains /stream. Continue parsing that body and its sources.
      const mediaMime = /(?:mpegurl|dash\+xml|^video\/|^audio\/|application\/octet-stream)/i.test(contentType);
      const documentMime = /(?:text\/html|application\/(?:json|xhtml\+xml)|(?:text|application)\/javascript)/i.test(contentType);
      const explicitMediaFile = _crawlMediaFileUrl(responseUrl);
      const knownDecoy = /\/troll\/master\.m3u8(?:[?#]|$)/i.test(_text(responseUrl));
      if (!knownDecoy && (mediaMime || (explicitMediaFile && !documentMime))) {
        streams.push(..._streams([responseUrl], row.referer || referer || ""));
        continue;
      }
      let urls = [];
      let playerText = "";
      if (contentType.includes("json")) {
        const jsonValue = await response.json();
        urls = _jsonUrls(jsonValue);
        streams.push(..._spv26JsonMediaRows(jsonValue, responseUrl, responseUrl));
      } else {
        playerText = await response.text();
        const decodedPlayerText = _spv186UnpackPackedPlayer(playerText);
        streams.push(..._spv26ExplicitMediaRows(decodedPlayerText, responseUrl, responseUrl));
        /* NIAKVIO_PROVIDER_EXPLICIT_PLAYER_PRIORITY_V24_3 */
        const explicitPlayerUrls = _spv241ExplicitPlayerPayloadUrls(decodedPlayerText, responseUrl);
        const ordinaryPlayerUrls = _extractUrls(decodedPlayerText, responseUrl);
        urls = _uniq(explicitPlayerUrls.concat(ordinaryPlayerUrls));
        if (explicitPlayerUrls.length && row.depth < Math.max(0, Number(maxDepth) || 0)) {
          for (const nested of explicitPlayerUrls.filter(_crawlEligible).slice(0, 24)) {
            const next = _crawlCanonical(nested);
            if (next && !seen.has(next)) queue.push({ url: next, depth: row.depth + 1, referer: responseUrl });
          }
        }
      }
      const decodedObfuscatedHls = playerText
        ? _spv21DecodedObfuscatedHls(playerText, responseUrl) : "";
      if (decodedObfuscatedHls) {
        streams.push(..._streams([decodedObfuscatedHls], responseUrl));
      }
      const decodedVoeMedia = playerText
        ? _spv35VoeDecodedMedia(playerText) : "";
      if (decodedVoeMedia) {
        streams.push(..._streams([decodedVoeMedia], responseUrl));
      }
      // Never promote the known content-shape decoy as a direct stream.
      urls = urls.filter(url => !/\/troll\/master\.m3u8(?:[?#]|$)/i.test(_text(url)));
      const direct = urls.filter(_crawlMediaFileUrl);
      if (direct.length) {
        streams.push(..._streams(direct, responseUrl));
      }
      const formRequest = playerText ? _spv188PlayerForm(playerText, responseUrl) : null;
      if (formRequest && requests < requestBudget) {
        try {
          requests += 1;
          const postResponse = await fetch(formRequest.url, {
            method: "POST",
            headers: {
              Accept: "text/html,application/xhtml+xml,*/*;q=0.8",
              "Content-Type": "application/x-www-form-urlencoded",
              Referer: responseUrl
            },
            body: formRequest.body,
            redirect: "follow"
          });
          if (postResponse && postResponse.ok) {
            const postUrl = _text(postResponse.url || formRequest.url);
            const postText = await postResponse.text();
            const postDecoded = _spv186UnpackPackedPlayer(postText);
            streams.push(..._spv26ExplicitMediaRows(postDecoded, postUrl, postUrl));
            const postUrls = _extractUrls(postDecoded, postUrl);
            const postDirect = postUrls.filter(_crawlMediaFileUrl);
            if (postDirect.length) streams.push(..._streams(postDirect, postUrl));
            if (row.depth < Math.max(0, Number(maxDepth) || 0)) {
              for (const nested of postUrls.filter(_crawlEligible).slice(0, 16)) {
                const next = _crawlCanonical(nested);
                if (next && !seen.has(next)) queue.push({ url: next, depth: row.depth + 1, referer: postUrl });
              }
            }
          }
        } catch (_) {}
      }
      for (const variant of _spv187PlayerRouteVariants(responseUrl)) {
        if (!seen.has(variant)) queue.push({ url: variant, depth: row.depth, referer: responseUrl });
      }
      if (row.depth < Math.max(0, Number(maxDepth) || 0)) {
        for (const next of _uniq(urls.map(_crawlCanonical)).filter(Boolean).filter(next=>_crawlFollowable(next,responseUrl)).sort((a,b)=>_crawlUrlScore(b)-_crawlUrlScore(a)).slice(0, 16)) {
          if (!seen.has(next)) queue.push({ url: next, depth: row.depth + 1, referer: responseUrl });
        }
      }
    } catch (_) {}
    finally {
      // A direct candidate still passes the later common HLS/identity/player
      // gates. A pending failed sibling is not allowed to delay its handoff.
      if (nativeHedge && !hedgeStopped && directMediaFound() &&
          typeof resolveFirstDirect === "function") resolveFirstDirect();
    }
  }
  }
  if (nativeHedge) {
    const workers = [crawlWorker(), crawlWorker()];
    // Promise.all observes both workers' errors; firstDirect merely stops
    // awaiting an unrelated slow origin once a direct media candidate exists.
    await Promise.race([Promise.all(workers), firstDirect]);
    hedgeStopped = true;
  } else {
    await crawlWorker();
  }
  return _dedupeStreamRows(streams).slice(0, 40);
}
function _candidateScore(url, meta) {
  let parsed;
  try { parsed = new URL(url); } catch (_) { return -1; }
  const path = decodeURIComponent(parsed.pathname || "").toLowerCase();
  if (!path || path === "/" || /\/(?:_next|static|assets?|images?|icons?|fonts?)(?:\/|$)/i.test(path)) return -1;
  const slug = _slug(meta && meta.title);
  const tokens = slug.split("-").filter(token => token.length >= 3);
  let score = 0;
  if (slug && path.includes(slug)) score += 120;
  // NIAKVIO_PROVIDER_SOURCE_PLAN_V12
  if (slug) {
    const leaf = path.split("/").filter(Boolean).pop() || "";
    const titleTokens = slug.split("-").filter(Boolean);
    const leafTokens = leaf.split(/[^a-z0-9]+/).filter(Boolean);
    const titleSet = new Set(titleTokens);
    const missing = titleTokens.filter(token => !leafTokens.includes(token));
    if (!missing.length) {
      const extras = leafTokens.filter(token =>
        !titleSet.has(token) &&
        !["tv", "series", "show", "anime"].includes(token) &&
        !/^\d{4}$/.test(token)
      );
      score += Math.max(-120, 240 - extras.length * 60);
    }
  }
  for (const token of tokens) if (path.includes(token)) score += 18;
  if (meta && meta.year && path.includes(String(meta.year))) score += 20;
  if (meta && meta.tmdbId && path.includes(String(meta.tmdbId))) score += 45;
  if (/\/(?:movie|movies|film|films|series|tv|show|watch|title|media)\//i.test(path)) score += 12;
  return score;
}
function _identityMode() {
  const raw = NIAKVIO_PROVIDER_MODEL && NIAKVIO_PROVIDER_MODEL.identityInput;
  return _text(raw && raw.mode || "tmdb_direct").toLowerCase();
}
function _identityUsesTmdbId() {
  return _identityMode() === "tmdb_direct";
}
function _expandLearnedRoute(pattern, meta, mediaType, season, episode, bases) {
  let route = _text(pattern);
  if (/\$\{|encodeURIComponent\s*\(/i.test(route)) return [];
  if (!route || /^https?:\/\//i.test(route) && !/\{[^}]+\}/.test(route)) {
    return /^https?:\/\//i.test(route) ? [route] : [];
  }
  const id = _text(meta && meta.tmdbId);
  const imdbId = _text(meta && meta.imdbId);
  const title = _text(meta && meta.title);
  const slug = _slug(title);
  const transport = _mediaNamespace(mediaType);
  route = route.replace(/\{tmdb_?id\}/gi, encodeURIComponent(id));
  route = route.replace(/\{imdb_?id\}/gi, encodeURIComponent(imdbId));
  // {id} has no universal meaning across providers. It can be a provider
  // catalogue/session/file/MAL id. Only the explicit tmdb_direct identity
  // contract permits using the incoming TMDB id as its implicit value.
  if (/\{id\}/i.test(route)) {
    if (!_identityUsesTmdbId()) return [];
    route = route.replace(/\{id\}/gi, encodeURIComponent(id));
  }
  route = route
    .replace(/\{slug\}/gi, encodeURIComponent(slug))
    .replace(/\{(?:title|query|q)\}/gi, encodeURIComponent(title))
    .replace(/\{(?:media|media_?type|type)\}/gi, encodeURIComponent(transport))
    .replace(/\{season\}/gi, encodeURIComponent(season == null ? "" : season))
    .replace(/\{episode\}/gi, encodeURIComponent(episode == null ? "" : episode));
  if (/\{[^}]+\}/.test(route)) return [];
  const out = [];
  for (const base of (bases || _runtimeBases())) {
    const absolute = _absolute(route, base);
    if (absolute) out.push(absolute);
  }
  return _uniq(out);
}
function _routeKind(route) {
  const value = _text(route).toLowerCase();
  if (!value || /\/(?:track|report|warm|dead|working|ad-link|fp)(?:[/?#]|$)/i.test(value)) return "ignore";
  // Search semantics are more specific than a generic /api prefix. A route
  // such as /api?m=search&q={query} must carry Core title metadata instead of
  // falling into _apiUrls(), where title is intentionally empty for ID routes.
  if (/\/(?:search|recherche)(?:[/?#]|$)|[?&](?:s|q|query|keyword|search|story)=/i.test(value)) return "search";
  if (/\/(?:api)(?:[./?#]|$)/i.test(value)) return "api";
  if (/\/(?:player|embed|play)(?:[/?#]|$)/i.test(value)) return "player";
  if (/\{(?:tmdb_?id|imdb_?id|id|slug|title)\}/i.test(value) || /\/(?:title|movie|film|series|tv|show|watch|media)(?:[/?#]|$)/i.test(value)) return "detail";
  return "ignore";
}
function _spv35RoutePathMedia(route) {
  let path = _text(route).split(/[?#]/, 1)[0];
  try {
    if (/^https?:\/\//i.test(_text(route))) path = new URL(_text(route)).pathname || "";
    path = decodeURIComponent(path);
  } catch (_) {}
  const observed = new Set();
  for (const segment of _text(path).toLowerCase().split("/").filter(Boolean)) {
    if (/^animes?$/.test(segment)) observed.add("anime");
    else if (/^movies?$/.test(segment)) observed.add("movie");
    else if (segment === "tv") observed.add("tv");
  }
  return observed.size === 1 ? Array.from(observed)[0] : "";
}
function _spv34RouteMediaCompatible(route, mediaType) {
  /* NIAKVIO_PROVIDER_ROUTE_MEDIA_BINDING_V35 */
  const desired = _mediaNamespace(mediaType);
  const source = _text(route);
  const queryMatch = source.match(/(?:[?&](?:type|media|m)=)(movie|tv|series|anime)(?=&|#|$)/i);
  if (queryMatch) {
    let actual = _text(queryMatch[1]).toLowerCase();
    if (actual === "series") actual = "tv";
    return actual === desired;
  }

  const actual = _spv35RoutePathMedia(route);
  if (!actual) return true;
  const planTypes = new Set(
    (NIAKVIO_PROVIDER_MODEL.routes || [])
      .map(_spv35RoutePathMedia)
      .filter(Boolean)
  );
  // A lone /movie, /series-like or /anime-looking path can be provider-local
  // taxonomy. Treat path names as a transport discriminator only when the same
  // Provider DATA exposes parallel canonical route families.
  if (planTypes.size < 2) return true;
  return actual === desired;
}
function _learnedUrls(kind, meta, mediaType, season, episode) {
  const out = [];
  const bases = kind === "api" ? _apiBases() : _searchBases();
  for (const route of NIAKVIO_PROVIDER_MODEL.routes || []) {
    if (_routeKind(route) !== kind) continue;
    /* NIAKVIO_PROVIDER_ROUTE_MEDIA_COMPAT_V34 */
    if (!_spv34RouteMediaCompatible(route, mediaType)) continue;
    out.push(..._expandLearnedRoute(route, meta, mediaType, season, episode, bases));
  }
  return _uniq(out);
}
function _providerDeadlineExceeded() {
  try {
    const deadline = Number(globalThis && globalThis.__nuvioProviderDeadlineMs);
    return Number.isFinite(deadline) && deadline > 0 && Date.now() >= deadline;
  } catch (_) {
    return false;
  }
}
function _providerTimeoutError() {
  const error = new Error("nuvio_provider_timeout");
  error.name = "TimeoutError";
  error.code = "NUVIO_PROVIDER_TIMEOUT";
  error.__nuvioProviderTimeout = true;
  return error;
}
/* NIAKVIO_PROVIDER_TELEGRAM_DISCOVERY_ONLY_RUNTIME_V21_2 */
function _runtimeDiscoveryOnlyUrl(url) {
  try {
    const host = _text(new URL(_text(url)).hostname).toLowerCase().replace(/\.$/, "");
    return host === "t.me" || host.endsWith(".t.me") ||
      host === "telegram.me" || host.endsWith(".telegram.me") ||
      host === "telegram.dog" || host.endsWith(".telegram.dog");
  } catch (_) {
    return false;
  }
}
/* NIAKVIO_PROVIDER_CASE_INSENSITIVE_REQUEST_HEADERS_V21_1
   The fetch bridge uses WHATWG Headers, which APPENDS colliding object keys
   (Accept/accept, User-Agent/user-agent, Referer/referer). Collapse them first,
   preserving the last explicit value, for both native and Node fetch paths.
   Do not parse/split comma-separated Accept/Accept-Language; they are valid. */
function _requestHeadersCasefold(...sources) {
  const out = {}, names = Object.create(null);
  for (const source of sources) {
    if (!source || typeof source !== "object") continue;
    const entries = typeof source.forEach === "function"
      ? (() => { const pairs = []; source.forEach((v, k) => pairs.push([k, v])); return pairs; })()
      : Object.entries(source);
    for (const [rawName, value] of entries) {
      const name = _text(rawName).trim();
      if (!name || value == null) continue;
      const key = name.toLowerCase();
      if (names[key] !== undefined) delete out[names[key]];
      let normalizedValue = value;
      // HTTP Origin is a serialized origin, not a document URL. Some learned
      // request recipes carry a trailing "/" which browsers never send.
      // Normalize only an exact root URL; never silently strip a path/query.
      if (key === "origin" && typeof value === "string") {
        try {
          const candidate = new URL(_text(value));
          if (/^https?:$/.test(candidate.protocol) &&
              (candidate.pathname === "/" || candidate.pathname === "") &&
              !candidate.search && !candidate.hash &&
              !candidate.username && !candidate.password) {
            normalizedValue = candidate.origin;
          }
        } catch (_) {}
      }
      out[name] = normalizedValue;
      names[key] = name;
    }
  }
  return out;
}
async function _fetch(url, options) {
  if (_runtimeDiscoveryOnlyUrl(url)) throw new Error("provider_discovery_only_host");
  if (_providerDeadlineExceeded()) throw _providerTimeoutError();
  const requestOptions = options && typeof options === "object" ? Object.assign({}, options) : {};
  requestOptions.redirect = requestOptions.redirect || "follow";
  requestOptions.headers = _requestHeadersCasefold({
    "Accept": "application/json,text/html,application/xhtml+xml,text/plain,*/*",
    "User-Agent": "Mozilla/5.0 NiakVIO/3"
  }, requestOptions.headers || {});
  const response = await fetch(url, requestOptions);
  if (_providerDeadlineExceeded()) throw _providerTimeoutError();
  if (!response.ok) throw new Error("provider_http_" + response.status);
  return response;
}
async function _tmdb(tmdbId, mediaType) {
  if (!tmdbId) return null;
  const type = _tmdbNamespace(mediaType);
  const identity = type + ":" + String(tmdbId || "");
  function project(row) {
    if (!row || typeof row !== "object") return null;
    const alternativeRows = row.alternative_titles && (
      row.alternative_titles.titles || row.alternative_titles.results || row.alternative_titles
    );
    const aliases = _uniq([
      row.title,
      row.name,
      row.original_title,
      row.original_name,
      ...(Array.isArray(alternativeRows) ? alternativeRows.map(item => item && (item.title || item.name)) : [])
    ].map(_text).filter(Boolean));
    const externalIds = row.external_ids && typeof row.external_ids === "object"
      ? row.external_ids
      : {};
    const imdbId = _text(
      row.imdb_id || row.imdbId || externalIds.imdb_id || ""
    ).trim();
    return {
      title: aliases[0] || "",
      aliases,
      year: String(row.release_date || row.first_air_date || row.year || "").slice(0, 4),
      tmdbId: String(tmdbId || ""),
      imdbId,
      externalIds
    };
  }
  try {
    const ctx = typeof globalThis !== "undefined" ? globalThis.__nuvioMediaContext : null;
    const ctxId = String(ctx && ctx.tmdbId || "");
    const ctxNamespace = String(ctx && ctx.tmdbNamespace || "");
    if (ctx && (!ctxId || ctxId === String(tmdbId)) && (!ctxNamespace || ctxNamespace === type)) {
      const projected = project(ctx.tmdbMetadata);
      if (projected) return projected;
    }
  } catch (_) {}
  try {
    const cache = typeof globalThis !== "undefined" ? globalThis.__nuvioTmdbMetadataCacheV1 : null;
    const cached = cache && cache[identity];
    if (cached) {
      const settled = typeof cached.then === "function" ? await cached : cached;
      const row = settled && settled.metadata && typeof settled.metadata === "object" ? settled.metadata : settled;
      const projected = project(row);
      if (projected) return projected;
    }
  } catch (_) {}
  try {
    const getTmdbData = typeof globalThis !== "undefined" ? globalThis.__nuvioCoreGetTmdbDataV1 : null;
    if (typeof getTmdbData === "function") {
      const result = await getTmdbData({ tmdbId: String(tmdbId), mediaType: type, tmdbNamespace: type });
      const row = result && result.metadata && typeof result.metadata === "object" ? result.metadata : null;
      const projected = project(row);
      if (projected) return projected;
    }
  } catch (_) {}
  return null;
}
/* NIAKVIO_PROVIDER_RUNTIME_SEARCH_HUB_SEPARATION_V21_1 */
function _searchBases() {
  return _uniq([
    ...(Array.isArray(NIAKVIO_PROVIDER_MODEL.proofSearchBases) ? NIAKVIO_PROVIDER_MODEL.proofSearchBases : []),
    NIAKVIO_PROVIDER_MODEL.officialSite,
    NIAKVIO_PROVIDER_MODEL.knownSite
  ].map(_substituteDomain)).filter(value => /^https?:/i.test(value) && !_runtimeDiscoveryOnlyUrl(value));
}
function _apiBases() {
  return _uniq([
    NIAKVIO_PROVIDER_MODEL.fixedApi,
    NIAKVIO_PROVIDER_MODEL.officialApi,
    NIAKVIO_PROVIDER_MODEL.officialSite,
    NIAKVIO_PROVIDER_MODEL.knownSite
  ].map(_substituteDomain)).filter(value => /^https?:/i.test(value) && !_runtimeDiscoveryOnlyUrl(value));
}
function _runtimeBases() {
  return _uniq([
    ...(Array.isArray(NIAKVIO_PROVIDER_MODEL.proofDetailBases) ? NIAKVIO_PROVIDER_MODEL.proofDetailBases : []),
    ..._searchBases(),
    ..._apiBases()
  ].map(_substituteDomain));
}
function _searchUrls(meta, mediaType, season, episode) {
  return _learnedUrls("search", meta, mediaType, season, episode);
}
function _runtimePlanAvailable() {
  if (NIAKVIO_PROVIDER_MODEL.apiRecipe) return true;
  if (Array.isArray(NIAKVIO_PROVIDER_MODEL.providerValuePlan) && NIAKVIO_PROVIDER_MODEL.providerValuePlan.length) return true;
  if (Array.isArray(NIAKVIO_PROVIDER_MODEL.searchRequestPlan) && NIAKVIO_PROVIDER_MODEL.searchRequestPlan.length) return true;
  if (Array.isArray(NIAKVIO_PROVIDER_MODEL.externalIdentityPlan) && NIAKVIO_PROVIDER_MODEL.externalIdentityPlan.length) return true;
  return (NIAKVIO_PROVIDER_MODEL.routes || []).some(route => ["search","detail","player","api"].includes(_routeKind(route)));
}
function _apiUrls(tmdbId, mediaType, season, episode) {
  const bases = _apiBases();
  const out = [];
  // Route DATA is executable knowledge. API-family providers commonly persist
  // only a relative route plus one trusted origin; consume that plan directly
  // instead of requiring an observed full endpoint URL.
  out.push(..._learnedUrls(
    "api",
    { tmdbId: _text(tmdbId), title: "" },
    mediaType,
    season,
    episode
  ));
  // A bare API origin is not an executable request plan. The legacy fallback
  // that appended ?tmdbId=... is valid only for providers explicitly classified
  // tmdb_direct; catalogue providers must execute an observed route/search chain.
  if (!_identityUsesTmdbId()) return _uniq(out);
  for (const base of bases) {
    if (!/^https?:/i.test(base)) continue;
    let url = base
      .replace(/\{tmdb_?id\}/gi, encodeURIComponent(tmdbId || ""))
      .replace(/\{id\}/gi, encodeURIComponent(tmdbId || ""))
      .replace(/\{(?:media_?type|type)\}/gi, encodeURIComponent(mediaType || "movie"))
      .replace(/\{season\}/gi, encodeURIComponent(season == null ? "" : season))
      .replace(/\{episode\}/gi, encodeURIComponent(episode == null ? "" : episode));
    out.push(url);
    try {
      const parsed = new URL(url);
      if (!parsed.search) {
        const params = [
          ["tmdbId", tmdbId || ""],
          ["type", mediaType || "movie"]
        ];
        if (season != null) params.push(["season", String(season)]);
        if (episode != null) params.push(["episode", String(episode)]);
        out.push(parsed.origin + parsed.pathname + "?" + params
          .map(pair => encodeURIComponent(pair[0]) + "=" + encodeURIComponent(pair[1]))
          .join("&") + (parsed.hash || ""));
      }
    } catch (_) {}
  }
  return _uniq(out);
}
function _directPlayerUrls(tmdbId, mediaType, season, episode) {
  if (!tmdbId || !_identityUsesTmdbId()) return [];
  const out = _learnedUrls(
    "player",
    { tmdbId: _text(tmdbId), title: "" },
    mediaType,
    season,
    episode
  );

  // Preserve the historical /player?m=...&id=... convention only when the
  // provider explicitly declares the bare /player route. Typed discovered
  // /play/... or /embed/... patterns above are consumed exactly as DATA.
  const hasBarePlayerRoute = (NIAKVIO_PROVIDER_MODEL.routes || []).some(route =>
    /^\/player(?:[?#]|$)/i.test(_text(route))
  );
  if (hasBarePlayerRoute) {
    const transportType = _mediaNamespace(mediaType);
    for (const base of _searchBases()) {
      try {
        const parsed = new URL("/player", base);
        out.push(
          parsed.origin + parsed.pathname
          + "?m=" + encodeURIComponent(transportType)
          + "&id=" + encodeURIComponent(_text(tmdbId))
        );
      } catch (_) {}
    }
  }
  return _uniq(out);
}
function _runtimeApiUrls(playerUrl, mediaType, tmdbId, season, episode) {
  let player;
  try { player = new URL(playerUrl); } catch (_) { return []; }
  const out = [];
  // Provider media is canonical movie/tv/anime unless Core already applied an
  // explicit provider requestTypeAlias. TMDB namespace must not rewrite it.
  const desiredMedia = _mediaNamespace(mediaType);
  const observedMedia = _text(player.searchParams.get("m") || player.searchParams.get("media") || player.searchParams.get("type")).toLowerCase();
  for (const pattern of NIAKVIO_PROVIDER_MODEL.routes || []) {
    if (!/^\/api\/(?:streams?(?:\/|$)|source|sources|resolve|proxy)/i.test(_text(pattern))) continue;
    if (/\/(?:working|dead|warm)(?:[?#]|$)/i.test(_text(pattern))) continue;
    const parts = _text(pattern).split("?", 2);
    let path = parts[0].replace(/\{media\}/gi, encodeURIComponent(desiredMedia));
    if (observedMedia && /\/(?:movie|tv|anime)$/i.test(path)) {
      path = path.replace(/\/(?:movie|tv|anime)$/i, "/" + encodeURIComponent(desiredMedia));
    }
    const keys = (parts[1] || "").split("&").map(part => part.split("=", 1)[0]).filter(Boolean);
    if (!keys.length) continue;
    let target;
    try { target = new URL(path, player.origin); } catch (_) { continue; }
    let missing = false;
    const query = [];
    for (const key of keys) {
      const lower = key.toLowerCase();
      let value = player.searchParams.get(key);
      if (value == null && lower === "id" && _identityUsesTmdbId()) value = _text(tmdbId);
      if (value == null && /^(?:m|media|type)$/.test(lower)) value = desiredMedia;
      if (value == null && /^(?:season|s)$/.test(lower) && season != null) value = _text(season);
      if (value == null && /^(?:episode|e)$/.test(lower) && episode != null) value = _text(episode);
      if (value == null || value === "") { missing = true; break; }
      query.push(encodeURIComponent(key) + "=" + encodeURIComponent(_text(value)));
    }
    if (!missing) {
      const targetUrl = target.origin + target.pathname + (query.length ? "?" + query.join("&") : "");
      out.push({ url: targetUrl, referer: player.toString() });
    }
  }
  const seen = new Set();
  return out.filter(row => row.url && !seen.has(row.url) && seen.add(row.url));
}
function _jsonUrls(value, out) {
  out = out || [];
  if (typeof value === "string") {
    if (/^https?:/i.test(value)) out.push(value);
    return out;
  }
  if (Array.isArray(value)) {
    for (const child of value) _jsonUrls(child, out);
    return out;
  }
  if (value && typeof value === "object") {
    for (const child of Object.values(value)) _jsonUrls(child, out);
  }
  return out;
}
/* NIAKVIO_PROVIDER_BASE_STREAM_CONTAINERS_V12 */
function _sourceUrls(value, base, out, streamContainer) {
  out = out || [];
  if (typeof value === "string") {
    if (streamContainer) {
      const absolute = _absolute(value, base);
      if (absolute && /^https?:/i.test(absolute) &&
          !/\.(?:jpe?g|png|gif|webp|svg|avif)(?:[?#]|$)/i.test(absolute)) out.push(absolute);
    }
    return out;
  }
  if (Array.isArray(value)) {
    for (const child of value.slice(0, 80)) _sourceUrls(child, base, out, streamContainer);
    return out;
  }
  if (!value || typeof value !== "object") return out;
  for (const [key, child] of Object.entries(value)) {
    const directField = /^(?:src|url|file|stream|stream_url|streamUrl|source|source_url|sourceUrl)$/i.test(key);
    const pluralStreamContainer = /^(?:streams?|stream_urls?|streamUrls?|sources?|source_urls?|sourceUrls?)$/i.test(key);
    if (typeof child === "string" && directField) {
      const absolute = _absolute(child, base);
      if (absolute && /^https?:/i.test(absolute) &&
          !/\.(?:jpe?g|png|gif|webp|svg|avif)(?:[?#]|$)/i.test(absolute)) {
        out.push(absolute);
      }
    }
    if (child && typeof child === "object") {
      _sourceUrls(child, base, out, Boolean(streamContainer || pluralStreamContainer));
    }
  }
  return out;
}
function _rewriteOutputUrl(raw) {
  const value = _substituteDomain(_text(raw).trim());
  if (!/^https?:\/\//i.test(value)) return value;
  try {
    const parsed = new URL(value);
    const host = _text(parsed.hostname).toLowerCase();
    for (const rule of NIAKVIO_PROVIDER_MODEL.outputUrlHostRewrites || []) {
      const fromHost = _text(rule && rule.fromHost).toLowerCase();
      const toHost = _text(rule && rule.toHost).toLowerCase();
      if (!fromHost || !toHost || host !== fromHost) continue;
      parsed.hostname = toHost;
      return parsed.toString();
    }
  } catch (_) {}
  return value;
}
function _outputLanguage(url) {
  try {
    const host = new URL(_text(url)).hostname.toLowerCase();
    for (const rule of NIAKVIO_PROVIDER_MODEL.outputLanguageRules || []) {
      const prefix = _text(rule && rule.hostPrefix).toLowerCase();
      const language = _text(rule && rule.language).toLowerCase();
      if (prefix && language && host.startsWith(prefix)) return language;
    }
  } catch (_) {}
  return "";
}
function _outputQuality(value) {
  const source = _text(value).toLowerCase();
  if (/(?:^|[^0-9])(?:2160p?|4k|uhd)(?:[^0-9]|$)/i.test(source)) return "2160p";
  const match = source.match(/(?:^|[^0-9])(1440|1080|720|576|540|480|360)p?(?:[^0-9]|$)/i);
  if (match) return match[1] + "p";
  if (/(?:^|[^a-z])fhd(?:[^a-z]|$)/i.test(source)) return "1080p";
  return "";
}
function _streams(urls, referer, extraHeaders) {
  const headers = _requestHeadersCasefold(extraHeaders || {}, referer ? { Referer: referer } : {});
  const hasHeaders = Object.keys(headers).length > 0;
  return _uniq(urls)
    .map(_rewriteOutputUrl)
    .filter(Boolean)
    .filter((url, index, list) => list.indexOf(url) === index)
    .slice(0, 40)
    .map((url, index) => {
      const language = _outputLanguage(url);
      const quality = _outputQuality(url);
      return {
        name: NIAKVIO_PROVIDER_MODEL.displayName,
        title: NIAKVIO_PROVIDER_MODEL.displayName + (index ? " #" + (index + 1) : ""),
        url,
        quality: quality || undefined,
        language: language || undefined,
        headers: hasHeaders ? Object.assign({}, headers) : undefined
      };
    });
}
/* NIAKVIO_PROVIDER_STREAM_MULTIPLICITY_V26 */
function _streamPlaybackKey(stream) {
  if (!stream || typeof stream !== "object") return "";
  const headers = Object.assign(
    {},
    stream.headers && typeof stream.headers === "object" ? stream.headers : {},
    stream.behaviorHints && stream.behaviorHints.proxyHeaders &&
      stream.behaviorHints.proxyHeaders.request &&
      typeof stream.behaviorHints.proxyHeaders.request === "object"
      ? stream.behaviorHints.proxyHeaders.request : {}
  );
  const normalizedHeaders = Object.keys(headers).sort().map(key =>
    key.toLowerCase() + ":" + _text(headers[key])
  ).join("|");
  return _text(stream.url).trim() + "|" + normalizedHeaders;
}
function _dedupeStreamRows(rows) {
  const out = [];
  const seen = new Set();
  for (const row of rows || []) {
    const key = _streamPlaybackKey(row);
    if (!key || seen.has(key)) continue;
    seen.add(key);
    out.push(row);
    if (out.length >= 40) break;
  }
  return out;
}
function _recipeValue(row, fields) {
  if (!row || typeof row !== "object") return "";
  for (const field of fields || []) {
    const value = row[field];
    if (value != null && value !== "") return _text(value);
  }
  return "";
}
function _collectionMediaType(key) {
  const value = _text(key).toLowerCase().replace(/[^a-z0-9]+/g, "");
  if (["movie","movies","film","films"].includes(value)) return "movie";
  if (["tv","tvs","series","show","shows"].includes(value)) return "tv";
  if (["anime","animes"].includes(value)) return "anime";
  // episode/episodes is not a semantic media type; inherit the enclosing
  // movie/tv/anime collection instead of silently forcing TV.
  return "";
}
function _recipeObjects(value, out, inheritedMedia) {
  out = out || [];
  inheritedMedia = inheritedMedia || "";
  if (Array.isArray(value)) {
    for (const child of value) _recipeObjects(child, out, inheritedMedia);
    return out;
  }
  if (!value || typeof value !== "object") return out;
  if (inheritedMedia && !value.__nuvioCollectionMediaType) {
    out.push(Object.assign({ __nuvioCollectionMediaType: inheritedMedia }, value));
  } else {
    out.push(value);
  }
  for (const [key, child] of Object.entries(value)) {
    if (child && typeof child === "object") {
      _recipeObjects(child, out, _collectionMediaType(key) || inheritedMedia);
    }
    if (out.length >= 400) break;
  }
  return out;
}
function _recipeMediaType(row, recipe) {
  const raw = _recipeValue(row, recipe.typeFields || ["type","media_type","mediaType","kind","category"]).toLowerCase();
  if (raw) {
    if (["tv","series","show"].includes(raw)) return "tv";
    if (raw === "anime") return "anime";
    if (["movie","film"].includes(raw)) return "movie";
  }
  const inherited = _text(row && row.__nuvioCollectionMediaType).toLowerCase();
  return ["movie","tv","anime"].includes(inherited) ? inherited : "";
}
/* NIAKVIO_PROVIDER_BASE_SHARED_IDENTITY_POLICY_V9 */
function _identityPolicy() {
  try {
    const policy = typeof globalThis !== "undefined" ? globalThis.__nuvioIdentityPolicyV1 : null;
    return policy && typeof policy.catalogueScore === "function" && typeof policy.htmlIdentityOk === "function" ? policy : null;
  } catch (_) { return null; }
}
function _recipeScore(row, meta, recipe, expectedMedia) {
  const policy = _identityPolicy();
  if (!policy) return -1;
  return Number(policy.catalogueScore({
    title: _recipeValue(row, recipe.titleFields || ["title","name","post_title","original_title"]),
    expectedTitles: _uniq([meta && meta.title, ...((meta && Array.isArray(meta.aliases)) ? meta.aliases : [])]).filter(Boolean),
    actualMedia: _recipeMediaType(row, recipe),
    expectedMedia,
    year: _recipeValue(row, recipe.yearFields || ["year","release_date","first_air_date"]).slice(0, 4),
    expectedYear: _text(meta && meta.year).slice(0, 4),
    providerId: _recipeValue(row, recipe.idFields || ["id","_id","media_id","post_id"]),
    strictIdentity: recipe.strictIdentity === true,
    requireProviderTypeEvidence: recipe.requireProviderTypeEvidence === true
  }));
}
function _recipeSourceUrls(value, base, recipe) {
  const urls = _sourceUrls(value, base);
  if (!recipe || !recipe.directSourcesOnly) return urls;
  return urls.filter(_directMedia);
}
/* NIAKVIO_PROVIDER_API_RECIPE_SOURCE_COORDINATE_V22
   A selected API catalogue row may carry independently observed title/year
   evidence. Preserve it only for episodic media whose SERVER-RETURNED URL
   explicitly contains the same TMDB identifier and exact S/E coordinates.
   Neither a request title nor a generic 200/HLS is source identity proof. */
function _spv36ApiRecipeProvenEpisode(rows, providerMatch, meta, mediaType, season, episode) {
  if (!Array.isArray(rows) || !rows.length || !providerMatch || !meta) return rows;
  const media = _mediaNamespace(mediaType);
  /* NIAKVIO_PROVIDER_API_RECIPE_SOURCE_MOVIE_V45
     Preserve provider-returned catalogue title and release year only after
     strict source search selected a provider-owned ID and that SAME ID was
     used by the typed movie stream endpoint. This is metadata identity,
     NOT a hash of the media bytes or independent decoder proof. */
  if (media === "movie") {
    const recipe = NIAKVIO_PROVIDER_MODEL.apiRecipe;
    const sourceId = _text(providerMatch.id).trim();
    const sourceTitle = _text(providerMatch.sourceTitle).trim();
    const sourceYear = _text(providerMatch.sourceYear).trim();
    const expectedYear = _text(meta.year).trim().slice(0, 4);
    const expectedTitles = _spv4Titles(meta).map(_slug).filter(Boolean);
    if (!recipe || recipe.strictIdentity !== true || recipe.directSourcesOnly !== true
        || !recipe.searchRoute || !/\{(?:id|providerId)\}/.test(_text(recipe.movieRoute))
        || !/^[a-zA-Z0-9_-]{1,100}$/.test(sourceId)
        || !sourceTitle || !expectedTitles.includes(_slug(sourceTitle))
        || !/^(?:19|20)\d{2}$/.test(sourceYear) || sourceYear !== expectedYear
        || (providerMatch.sourceMedia && providerMatch.sourceMedia !== "movie")) {
      return rows;
    }
    return rows.map(function(row) {
      if (!row || typeof row !== "object") return row;
      return Object.assign({}, row, {
        niakvioIdentityAuthority: "provider-source-catalogue-movie-v1",
        niakvioIdentitySourceTitle: sourceTitle,
        niakvioIdentitySourceYear: sourceYear,
        niakvioIdentitySourceCatalogueBound: true,
        niakvioIdentityMediaType: "movie",
        niakvioPresentationOnly: true
      });
    });
  }
  if (media !== "tv" && media !== "anime") return rows;
  const sourceTitle = _text(providerMatch.sourceTitle).trim();
  const expectedTitles = _spv4Titles(meta).map(_slug).filter(Boolean);
  if (!sourceTitle || !expectedTitles.includes(_slug(sourceTitle))) return rows;
  const sourceYear = _text(providerMatch.sourceYear).slice(0, 4);
  const expectedYear = _text(meta.year).slice(0, 4);
  if (expectedYear && (!/^(?:19|20)\d{2}$/.test(sourceYear) || sourceYear !== expectedYear)) return rows;
  const tmdbId = _text(meta.tmdbId).trim();
  if (!/^\d{1,16}$/.test(tmdbId)) return rows;
  const s = Number(season), e = Number(episode);
  if (!Number.isInteger(s) || s < 0 || s > 999 ||
      !Number.isInteger(e) || e < 1 || e > 9999) return rows;
  const coordinate = new RegExp(
    "(?:^|/)(?:tv|series|shows)/" + tmdbId +
    "(?:-[a-z0-9]{1,32})?/S0*" + s + "/E0*" + e + "(?:/|$)", "i"
  );
  return rows.map(function(row) {
    if (!row || typeof row !== "object") return row;
    let path = "";
    try {
      const parsed = new URL(_text(row.url));
      if (!/^https?:$/.test(parsed.protocol)) return row;
      path = decodeURIComponent(parsed.pathname || "");
    } catch (_) { return row; }
    if (!coordinate.test(path)) return row;
    return _spv36AttachEpisodeIdentity([row], sourceTitle, media, s, e)[0] || row;
  });
}
function _recipePlaybackContext(recipe, requestSpec, base) {
  const raw = requestSpec && requestSpec.headers && typeof requestSpec.headers === "object"
    ? requestSpec.headers
    : {};
  const lower = {};
  for (const [key, value] of Object.entries(raw)) lower[_text(key).toLowerCase()] = _text(value);
  const headers = {};
  if (lower["origin"]) headers.Origin = lower["origin"];
  if (lower["user-agent"]) headers["User-Agent"] = lower["user-agent"];
  if (lower["accept-language"]) headers["Accept-Language"] = lower["accept-language"];
  const explicit = recipe && recipe.playbackHeaders && typeof recipe.playbackHeaders === "object"
    ? recipe.playbackHeaders
    : {};
  for (const [key, value] of Object.entries(explicit)) {
    if (!/^(?:origin|referer|referrer|user-agent|accept-language)$/i.test(_text(key))) continue;
    if (/^(?:referer|referrer)$/i.test(_text(key))) continue;
    headers[key] = _text(value);
  }
  if (recipe && recipe.origin) headers.Origin = _text(recipe.origin);
  const referer = _text(
    (recipe && recipe.referer)
    || lower["referer"]
    || lower["referrer"]
    || base
  );
  return { referer, headers };
}
function _recipeUrl(pattern, values, base) {
  let route = _text(pattern);
  if (!route) return "";
  const replacements = {
    query: values.query,
    title: values.query,
    id: values.providerId,
    providerId: values.providerId,
    slug: values.providerSlug,
    providerSlug: values.providerSlug,
    tmdbId: values.tmdbId,
    tmdb_id: values.tmdbId,
    imdbId: values.imdbId,
    imdb_id: values.imdbId,
    media: values.media,
    type: values.media,
    season: values.season,
    episode: values.episode,
    source: values.source
  };
  route = route.replace(/\{([^}]+)\}/g, (match, key) => {
    const value = replacements[key];
    return value == null ? "" : encodeURIComponent(_text(value));
  });
  let url;
  try {
    if (/^https?:\/\//i.test(route)) {
      url = new URL(route).toString();
    } else {
      const parsedBase = new URL(_text(base).trim());
      const basePath = _text(parsedBase.pathname || "").replace(/\/+$/, "");
      const prefix = parsedBase.origin + (basePath && basePath !== "/" ? basePath : "");
      url = prefix + "/" + route.replace(/^\/+/, "");
    }
  } catch (_) { return ""; }
  // NuvioTV's QuickJS URL polyfill does not synchronize URL.href after
  // searchParams mutations. Rebuild the query explicitly instead of relying
  // on mutating searchParams before toString().
  try {
    const parsed = new URL(url);
    const remove = new Set(
      ["season","episode","source"].filter(key => values[key] == null || values[key] === "")
    );
    if (!remove.size) return parsed.toString();
    const query = _text(parsed.search || "").replace(/^\?/, "");
    const kept = query ? query.split("&").filter(part => {
      const rawKey = part.split("=", 1)[0] || "";
      let key = rawKey;
      try { key = decodeURIComponent(rawKey); } catch (_) {}
      return !remove.has(_text(key).toLowerCase());
    }) : [];
    return parsed.origin + parsed.pathname + (kept.length ? "?" + kept.join("&") : "") + _text(parsed.hash || "");
  } catch (_) {
    return url;
  }
}
/* NIAKVIO_PROVIDER_BASE_ROUTE_REQUEST_SPEC_V1 */
/* NIAKVIO_PROVIDER_BASE_COMPOSITE_REQUEST_TEMPLATE_V21_8 */
function _recipeExpandScalar(value, values) {
  if (typeof value !== "string") return value;
  const replacements = {
    query: values.query,
    title: values.query,
    queryDots: _text(values.query).trim().replace(/\s+/g, "."),
    query_dots: _text(values.query).trim().replace(/\s+/g, "."),
    year: values.year,
    season2: String(values.season == null ? "" : values.season).padStart(2, "0"),
    episode2: String(values.episode == null ? "" : values.episode).padStart(2, "0"),
    id: values.providerId,
    providerId: values.providerId,
    slug: values.providerSlug,
    providerSlug: values.providerSlug,
    tmdbId: values.tmdbId,
    tmdb_id: values.tmdbId,
    imdbId: values.imdbId,
    imdb_id: values.imdbId,
    media: values.media,
    type: values.media,
    season: values.season,
    episode: values.episode,
    source: values.source
  };
  return value.replace(/\{([^}]+)\}/g, (match, key) => {
    const replacement = replacements[key];
    return replacement == null ? "" : _text(replacement);
  });
}
function _recipeExpandObject(value, values) {
  if (!value || typeof value !== "object" || Array.isArray(value)) return value;
  const out = {};
  for (const [key, raw] of Object.entries(value)) {
    if (raw && typeof raw === "object" && !Array.isArray(raw)) out[key] = _recipeExpandObject(raw, values);
    else if (Array.isArray(raw)) out[key] = raw.map(item => _recipeExpandScalar(item, values));
    else out[key] = _recipeExpandScalar(raw, values);
  }
  return out;
}
function _recipeRequestSpec(recipe, key, values) {
  const raw = recipe && recipe[key];
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) return null;
  const method = _text(raw.method || "GET").toUpperCase();
  if (!/^(?:GET|POST|PUT|PATCH|DELETE|HEAD)$/.test(method)) return null;
  const spec = { method, headers: _recipeExpandObject(raw.headers || {}, values) || {} };
  for (const key of Object.keys(spec.headers)) {
    if (/^(?:origin|referer|referrer)$/i.test(key) && /^https?:\/\//i.test(_text(spec.headers[key]))) {
      spec.headers[key] = _substituteDomain(spec.headers[key]);
    }
  }
  const bodyKind = _text(raw.bodyKind || "").toLowerCase();
  const body = _recipeExpandObject(raw.body || {}, values);
  if (bodyKind === "json" && body && typeof body === "object") {
    spec.body = JSON.stringify(body);
    if (!Object.keys(spec.headers).some(key => key.toLowerCase() === "content-type")) spec.headers["Content-Type"] = "application/json";
  } else if (bodyKind === "form" && body && typeof body === "object") {
    spec.body = Object.entries(body).map(([key, value]) => encodeURIComponent(key) + "=" + encodeURIComponent(_text(value))).join("&");
    if (!Object.keys(spec.headers).some(key => key.toLowerCase() === "content-type")) spec.headers["Content-Type"] = "application/x-www-form-urlencoded; charset=UTF-8";
  /* NIAKVIO_PROVIDER_BASE_TEXT_BODY_REQUEST_V9 */
  } else if (bodyKind === "text" && typeof raw.body === "string") {
    spec.body = _recipeExpandScalar(raw.body, values);
  }
  return spec;
}
async function _recipePayload(url, recipe, requestSpec, values) {
  const headers = Object.assign({}, recipe.requestHeaders || {}, requestSpec && requestSpec.headers || {});
  if (recipe.referer && !headers.Referer && !headers.referer) headers.Referer = recipe.referer;
  if (recipe.origin && !headers.Origin && !headers.origin) headers.Origin = recipe.origin;
  const options = { headers };
  if (requestSpec && requestSpec.method) options.method = requestSpec.method;
  if (requestSpec && requestSpec.body != null) options.body = requestSpec.body;
  const requestTimeoutMs = Math.max(0, Number(recipe.requestTimeoutMs || 0) || 0);
  if (requestTimeoutMs > 0) {
    try {
      let timeoutMs = requestTimeoutMs;
      const deadline = Number(globalThis && globalThis.__nuvioProviderDeadlineMs);
      if (Number.isFinite(deadline) && deadline > 0) timeoutMs = Math.max(1, Math.min(timeoutMs, deadline - Date.now()));
      if (typeof AbortSignal !== "undefined" && AbortSignal.timeout) options.signal = AbortSignal.timeout(timeoutMs);
    } catch (_) {}
  }
  const response = await _fetch(url, options);
  const type = _text(response.headers.get("content-type")).toLowerCase();
  if (type.includes("json")) return { value: await response.json(), base: response.url || url };
  const text = await response.text();
  try { return { value: JSON.parse(text), base: response.url || url }; }
  catch (_) { return { value: text, base: response.url || url }; }
}
function _recipeField(value,path){var cur=value;for(const part of _text(path).split(".").filter(Boolean)){if(!cur||typeof cur!=="object")return"";cur=cur[part]}return _text(cur)}
function _recipeStatusBase(domain,recipe){
  let raw=_text(domain).replace(/^https?:\/\//i,"").replace(/\/+$/,"");
  if(!raw)return"";
  let host=raw.split("/")[0];
  const prefix=_text(recipe.statusApiPrefix);
  if(prefix&&host.toLowerCase().indexOf(prefix.toLowerCase())!==0)host=prefix+host;
  const suffix=_text(recipe.statusApiSuffix);
  return "https://"+host+(suffix?(suffix.charAt(0)==="/"?suffix:"/"+suffix):"");
}
function _recipeStaticBases(recipe){
  const explicitFallbackBases=Array.isArray(recipe.fallbackBases)?recipe.fallbackBases:[];
  const modelFallbackBases=recipe.allowModelBases===true
    ? [NIAKVIO_PROVIDER_MODEL.fixedApi,NIAKVIO_PROVIDER_MODEL.officialApi,..._runtimeBases()]
    : [];
  return _uniq([
    recipe.base,
    ...explicitFallbackBases,
    ...modelFallbackBases
  ]).map(_substituteDomain).filter(value=>/^https?:/i.test(_text(value)));
}
async function _recipeStatusDynamicBase(recipe){
  if(!/^https?:\/\//i.test(_text(recipe.statusUrl))||!recipe.statusDomainField)return"";
  try{
    const statusOptions={headers:{Accept:"application/json,text/plain,*/*"}};
    try{
      const requestTimeoutMs=Math.max(0,Number(recipe.requestTimeoutMs||0)||0);
      if(requestTimeoutMs>0&&typeof AbortSignal!=="undefined"&&AbortSignal.timeout)statusOptions.signal=AbortSignal.timeout(requestTimeoutMs);
    }catch(_){}
    const response=await _fetch(_text(recipe.statusUrl),statusOptions);
    let value=null;
    const type=_text(response.headers&&response.headers.get?response.headers.get("content-type"):"").toLowerCase();
    if(type.includes("json"))value=await response.json();
    else{
      const body=await response.text();
      try{value=JSON.parse(body)}catch(_){value=null}
    }
    return _recipeStatusBase(_recipeField(value,recipe.statusDomainField),recipe);
  }catch(_){return""}
}
async function _recipeBases(recipe){
  return _recipeStaticBases(recipe);
}
/* NIAKVIO_PROVIDER_BASE_TYPED_RESOLVER_API_V11 */
async function _resolveApiRecipe(meta, mediaType, season, episode) {
  const recipe = NIAKVIO_PROVIDER_MODEL.apiRecipe;
  if (!recipe || typeof recipe !== "object") return [];
  const media = _mediaNamespace(mediaType);
  const bases = await _recipeBases(recipe);
  const typedResolverRoute = media === "movie" ? recipe.movieRoute : (recipe.episodeRoute || recipe.movieRoute);
  let typedResolverOrigin = "";
  if (recipe.recipeKind === "typed-resolver-api") {
    try {
      const parsed = new URL(_text(typedResolverRoute));
      if (/^https?:$/i.test(parsed.protocol)) typedResolverOrigin = parsed.origin;
    } catch (_) {}
  }
  if (!bases.length && !typedResolverOrigin) return [];
  const values = {
    query: _text(meta && meta.title),
    providerId: _text(meta && meta.tmdbId),
    tmdbId: _text(meta && meta.tmdbId),
    media,
    season,
    episode,
    source: null
  };

  if (recipe.directRoute) {
    const streams = [];
    const sources = Array.isArray(recipe.sources) && recipe.sources.length ? recipe.sources.slice(0, 12) : [null];
    const batchSize = Math.max(1, Math.min(Number(recipe.sourceBatchSize || 4) || 4, 6));
    /* NIAKVIO_PROVIDER_API_RECIPE_SOURCE_COVERAGE_V27 */
    // A declared source list is a bounded variant frontier, not a first-success
    // fallback chain. Exhaust the selected sources on the first working origin
    // (up to the shared 40-playback-identity cap) before trying a failover base.
    for (const base of bases.slice(0, 2)) {
      for (let offset = 0; offset < sources.length; offset += batchSize) {
        const batch = sources.slice(offset, offset + batchSize);
        const batchRows = await Promise.all(batch.map(async source => {
          const localValues = Object.assign({}, values, { source });
          const url = _recipeUrl(recipe.directRoute, localValues, base);
          if (!url) return [];
          try {
            const payload = await _recipePayload(url, recipe, _recipeRequestSpec(recipe, "directRequest", localValues), localValues);
            if (typeof payload.value === "string") {
              return _streams(
                _extractUrls(payload.value, payload.base).filter(_directMedia),
                recipe.referer || base,
                Object.assign({}, recipe.playbackHeaders || {}, recipe.origin ? { Origin: recipe.origin } : {})
              );
            }
            return _streams(
              _recipeSourceUrls(payload.value, payload.base, recipe),
              recipe.referer || base,
              Object.assign({}, recipe.playbackHeaders || {}, recipe.origin ? { Origin: recipe.origin } : {})
            );
          } catch (_) {
            return [];
          }
        }));
        for (const rows of batchRows) streams.push(...rows);
        if (_dedupeStreamRows(streams).length >= 40) break;
      }
      if (streams.length) break;
    }
    return _dedupeStreamRows(streams).slice(0, 40);
  }

  if (!recipe.searchRoute && !typedResolverOrigin) return [];
  const searchQueries = _uniq([
    meta && meta.title,
    ...((meta && Array.isArray(meta.aliases)) ? meta.aliases : [])
  ].map(_text).filter(Boolean)).slice(0, 3);

  let statusFallbackBlocked = false;
  async function findProvider(baseList) {
    const blockedBases = new Set();
    const skipStatuses = new Set(
      (Array.isArray(recipe.skipStatusOnHttpStatuses) ? recipe.skipStatusOnHttpStatuses : [])
        .map(value => Number(value))
        .filter(value => Number.isFinite(value))
    );
    const candidates = baseList.slice(0, 3);
    for (const query of searchQueries) {
      values.query = query;
      for (const base of candidates) {
        if (blockedBases.has(base)) continue;
        const url = _recipeUrl(recipe.searchRoute, values, base);
        if (!url) continue;
        try {
          const payload = await _recipePayload(url, recipe, _recipeRequestSpec(recipe, "searchRequest", values), values);
          if (!payload.value || typeof payload.value === "string") continue;
          const rows = _recipeObjects(payload.value, [])
            .map(row => ({ row, score: _recipeScore(row, meta, recipe, media) }))
            .filter(item => item.score > 0)
            .sort((a, b) => b.score - a.score);
          if (!rows.length) continue;
          const id = _recipeValue(rows[0].row, recipe.idFields || ["id","_id","media_id","post_id"]);
          if (id) return {
            id, base,
            sourceTitle: _recipeValue(rows[0].row, recipe.titleFields || ["title","name","post_title","original_title"]),
            sourceYear: _recipeValue(rows[0].row, recipe.yearFields || ["year","release_date","first_air_date"]).slice(0, 4),
            sourceMedia: _recipeMediaType(rows[0].row, recipe)
          };
        } catch (error) {
          const match = _text(error && error.message).match(/provider_http_(\d+)/i);
          const status = match ? Number(match[1]) : 0;
          if (status && skipStatuses.has(status)) blockedBases.add(base);
        }
      }
    }
    if (candidates.length && candidates.every(base => blockedBases.has(base))) statusFallbackBlocked = true;
    return null;
  }

  let providerMatch = typedResolverOrigin && !recipe.searchRoute
    ? { id: "", base: typedResolverOrigin }
    : await findProvider(bases);
  let dynamicStatusBase = "";
  if (!providerMatch && !statusFallbackBlocked) {
    dynamicStatusBase = await _recipeStatusDynamicBase(recipe);
    if (dynamicStatusBase && !bases.includes(dynamicStatusBase)) {
      providerMatch = await findProvider([dynamicStatusBase]);
    }
  }
  if (!providerMatch) return [];

  values.providerId = providerMatch.id;
  const route = media === "movie" ? recipe.movieRoute : (recipe.episodeRoute || recipe.movieRoute);
  if (!route) return [];

  async function resolveRoute(baseList) {
    for (const base of baseList.slice(0, 3)) {
      const url = _recipeUrl(route, values, base);
      if (!url) continue;
      try {
        const requestKey = media === "movie" ? "movieRequest" : "episodeRequest";
        const requestSpec = _recipeRequestSpec(recipe, requestKey, values);
        const payload = await _recipePayload(url, recipe, requestSpec, values);
        const playback = _recipePlaybackContext(recipe, requestSpec, base);
        if (typeof payload.value === "string") {
          const urls = _extractUrls(payload.value, payload.base).filter(_directMedia);
          if (urls.length) {
            const rows = _streams(urls, playback.referer, playback.headers);
            return _spv36ApiRecipeProvenEpisode(rows, providerMatch, meta, media, season, episode);
          }
        } else {
          const urls = _recipeSourceUrls(payload.value, payload.base, recipe);
          if (urls.length) {
            const rows = _streams(urls, playback.referer, playback.headers);
            return _spv36ApiRecipeProvenEpisode(rows, providerMatch, meta, media, season, episode);
          }
        }
      } catch (_) {}
    }
    return [];
  }

  const routeBases = _uniq([providerMatch.base, ...bases]);
  let resolved = await resolveRoute(routeBases);
  if (resolved.length) return resolved;

  if (!dynamicStatusBase) dynamicStatusBase = await _recipeStatusDynamicBase(recipe);
  if (dynamicStatusBase && !routeBases.includes(dynamicStatusBase)) {
    resolved = await resolveRoute([dynamicStatusBase]);
    if (resolved.length) return resolved;
  }
  return [];
}
/* NIAKVIO_PROVIDER_API_ROUTE_COVERAGE_V30 */
async function _resolveApi(tmdbId, mediaType, season, episode) {
  const streams = [];
  for (const url of _apiUrls(tmdbId, mediaType, season, episode).slice(0, 4)) {
    try {
      const response = await _fetch(url);
      const type = _text(response.headers.get("content-type")).toLowerCase();
      if (type.includes("json")) {
        const value = await response.json();
        streams.push(..._jsonUrls(value).filter(_directMedia));
      } else {
        const text = await response.text();
        streams.push(..._extractUrls(text, response.url || url).filter(_directMedia));
      }
    } catch (_) {}
    if (_uniq(streams).length >= 40) break;
  }
  return _streams(_uniq(streams).slice(0, 40), _searchBases()[0] || "");
}
/* NIAKVIO_PROVIDER_RUNTIME_PLAYER_COVERAGE_V27 */
async function _resolveRuntimeApi(playerUrls, mediaType, tmdbId, season, episode) {
  const streams = [];
  for (const playerUrl of _uniq(playerUrls).slice(0, 3)) {
    for (const row of _runtimeApiUrls(playerUrl, mediaType, tmdbId, season, episode).slice(0, 4)) {
      try {
        const response = await _fetch(row.url, {
          headers: row.referer ? { Referer: row.referer } : {}
        });
        const type = _text(response.headers.get("content-type")).toLowerCase();
        if (type.includes("json")) {
          const value = await response.json();
          const sources = _sourceUrls(value, response.url || row.url);
          if (sources.length) streams.push(..._streams(sources, row.referer));
        } else {
          const text = await response.text();
          const urls = _extractUrls(text, response.url || row.url);
          const direct = urls.filter(_directMedia);
          if (direct.length) streams.push(..._streams(direct, row.referer));
        }
      } catch (_) {}
      if (_dedupeStreamRows(streams).length >= 40) break;
    }
    if (_dedupeStreamRows(streams).length >= 40) break;
  }
  return _dedupeStreamRows(streams).slice(0, 40);
}
async function _resolveKnownPlayer(tmdbId, mediaType, season, episode) {
  const known = _directPlayerUrls(tmdbId, mediaType, season, episode).slice(0, 2);
  const streams = [];
  for (const playerUrl of known) {
    try {
      const response = await _fetch(playerUrl);
      const responseUrl = response.url || playerUrl;
      let text = "";
      try { text = await response.text(); } catch (_) {}
      const candidates = _uniq([
        responseUrl,
        ..._extractUrls(text, responseUrl).filter(_playerLike)
      ]).slice(0, 3);
      const runtime = await _resolveRuntimeApi(candidates, mediaType, tmdbId, season, episode);
      if (runtime.length) streams.push(...runtime);
      const direct = _extractUrls(text, responseUrl).filter(_directMedia);
      if (direct.length) streams.push(..._streams(direct, responseUrl));
      if (_dedupeStreamRows(streams).length >= 40) break;
    } catch (_) {}
  }
  return _dedupeStreamRows(streams).slice(0, 40);
}
function _htmlVisibleText(value) {
  const source = _text(value);
  const lower = source.toLowerCase();
  let out = "";
  let cursor = 0;
  let hidden = "";
  while (cursor < source.length) {
    if (hidden) {
      const closeAt = lower.indexOf("</" + hidden, cursor);
      if (closeAt < 0) break;
      cursor = closeAt;
      hidden = "";
      continue;
    }
    if (source.charAt(cursor) !== "<") {
      out += source.charAt(cursor);
      cursor += 1;
      continue;
    }
    const end = source.indexOf(">", cursor + 1);
    if (end < 0) {
      out += source.slice(cursor);
      break;
    }
    let raw = source.slice(cursor + 1, end).trim();
    let closing = raw.charAt(0) === "/";
    if (closing) raw = raw.slice(1).trim();
    let name = "";
    for (let i = 0; i < raw.length; i += 1) {
      const code = raw.charCodeAt(i);
      const alpha = (code >= 65 && code <= 90) || (code >= 97 && code <= 122);
      if (!alpha) break;
      name += raw.charAt(i).toLowerCase();
    }
    if (!closing && (name === "script" || name === "style")) hidden = name;
    out += " ";
    cursor = end + 1;
  }
  return out;
}
function _strictHtmlIdentityOk(html, meta, mediaType) {
  if (!NIAKVIO_PROVIDER_MODEL.strictHtmlIdentity) return true;
  const policy = _identityPolicy();
  if (!policy) return false;
  return policy.htmlIdentityOk({
    strictIdentity: true,
    html,
    visibleText: _htmlVisibleText(html),
    expectedTitles: _uniq([meta && meta.title, ...((meta && Array.isArray(meta.aliases)) ? meta.aliases : [])]).filter(Boolean),
    expectedYear: _text(meta && meta.year).slice(0, 4),
    mediaType
  }) === true;
}
/* NIAKVIO_PROVIDER_EPISODE_SOURCE_IDENTITY_V36 */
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

/* NIAKVIO_PROVIDER_EPISODE_HOP_V22 */
function _spv22EpisodeMarker(rawUrl, season, episode) {
  let path = "";
  try { const parsed = new URL(_text(rawUrl)); path = decodeURIComponent((parsed.pathname || "") + (parsed.search || "")).toLowerCase(); }
  catch (_) { return { marked: false, matches: false, strength: 0 }; }
  const requestedSeason = _text(season).trim();
  const wantedSeason = requestedSeason !== "" && Number(requestedSeason) === 0 ? 0 : Math.max(1, Number(season) || 1);
  const wantedEpisode = Math.max(1, Number(episode) || 1);
  const patterns = [
    { re: /[?&](?:season|s)=0*(\d{1,3})[^#]{0,120}?[&](?:episode|ep|e)=0*(\d{1,4})(?:[&#]|$)/i, strength: 5 },
    { re: /[?&](?:episode|ep|e)=0*(\d{1,4})[^#]{0,120}?[&](?:season|s)=0*(\d{1,3})(?:[&#]|$)/i, strength: 5, reversed: true },
    { re: /(?:^|[-_/])s(?:eason|aison)?[-_ ]*0*(\d{1,3})[-_ /]*(?:e|ep|episode)[-_ ]*0*(\d{1,4})(?:[-_/.]|$)/i, strength: 4 },
    { re: /(?:season|saison)[-_ /]*0*(\d{1,3})[^?#]{0,80}?(?:episode|ep)[-_ /]*0*(\d{1,4})(?:[-_/.]|$)/i, strength: 4 },
    { re: /(?:^|[-_/])0*(\d{1,3})x0*(\d{1,4})(?:[-_/.]|$)/i, strength: 4 },
    { re: /(?:^|[-_/])0*(\d{1,3})[-_ ]*episode[-_ ]*0*(\d{1,4})(?:[-_/.]|$)/i, strength: 4 }
  ];
  for (const row of patterns) {
    const match = path.match(row.re);
    if (!match) continue;
    const actualSeason = row.reversed ? Number(match[2]) : Number(match[1]);
    const actualEpisode = row.reversed ? Number(match[1]) : Number(match[2]);
    return {
      marked: true,
      matches: actualSeason === wantedSeason && actualEpisode === wantedEpisode,
      strength: row.strength
    };
  }
  const ep = path.match(/(?:^|[-_/])(?:episode|ep)[-_ ]*0*(\d{1,4})(?:[-_/.]|$)/i);
  if (ep) return {
    marked: true,
    matches: wantedSeason === 1 && Number(ep[1]) === wantedEpisode,
    strength: 2
  };
  /* NIAKVIO_PROVIDER_EPISODE_HOP_V24 */
  // Season-1 anime catalogues often expose an exact episode leaf such as
  // title-01-vostfr. The explicit language suffix is required so a year or
  // franchise number can never be mistaken for an episode.
  const languageEpisode = path.match(/(?:^|[-_/])0*(\d{1,4})[-_](?:vostfr|vf|vff|vfq|vo)(?:[-_/.]|$)/i);
  if (languageEpisode) return {
    marked: true,
    matches: wantedSeason === 1 && Number(languageEpisode[1]) === wantedEpisode,
    strength: 2
  };
  return { marked: false, matches: false, strength: 0 };
}
/* NIAKVIO_PROVIDER_EPISODE_IDENTITY_GUARD_V22_1 */
function _spv221EpisodeTableState(html, base, season, episode) {
  const source = _embeddedText(html).slice(0, 1048576);
  let baseUrl;
  try { baseUrl = new URL(_text(base)); } catch (_) { return { marked: false, matches: false }; }
  const re = /\b(?:href|data-href|data-url|data-link)\s*=\s*(["'])([^"']{1,1200})\1/gi;
  let match, scanned = 0, marked = false, matches = false;
  while ((match = re.exec(source)) !== null && scanned++ < 700) {
    const absolute = _absolute(match[2], baseUrl.toString());
    if (!absolute) continue;
    let parsed;
    try { parsed = new URL(absolute); } catch (_) { continue; }
    if (parsed.origin !== baseUrl.origin || !/^https?:$/i.test(parsed.protocol)) continue;
    const marker = _spv22EpisodeMarker(parsed.toString(), season, episode);
    if (!marker.marked) continue;
    marked = true;
    if (marker.matches) matches = true;
    if (matches) break;
  }
  return { marked, matches };
}
function _spv22EpisodeLinks(html, base, season, episode) {
  const source = _embeddedText(html).slice(0, 1048576);
  const out = [];
  let baseUrl;
  try { baseUrl = new URL(_text(base)); } catch (_) { return []; }
  const re = /\b(?:href|data-href|data-url|data-link)\s*=\s*(["'])([^"']{1,1200})\1/gi;
  let match, scanned = 0;
  while ((match = re.exec(source)) !== null && scanned++ < 700) {
    const absolute = _absolute(match[2], baseUrl.toString());
    if (!absolute) continue;
    let parsed;
    try { parsed = new URL(absolute); } catch (_) { continue; }
    if (parsed.origin !== baseUrl.origin) continue;
    if (!/^https?:$/i.test(parsed.protocol)) continue;
    if (/\.(?:css|js|jpe?g|png|gif|webp|svg|avif|ico|woff2?|ttf)(?:[?#]|$)/i.test(parsed.pathname)) continue;
    const marker = _spv22EpisodeMarker(parsed.toString(), season, episode);
    if (!marker.marked || !marker.matches) continue;
    out.push({ url: parsed.toString(), strength: marker.strength });
    if (out.length >= 16) break;
  }
  const seen = new Set();
  return out
    .sort((a,b)=>b.strength-a.strength)
    .filter(row => row.url && !seen.has(row.url) && seen.add(row.url))
    .map(row => row.url)
    .slice(0, 16);
}
async function _spv22ResolveEpisodeHop(html, detailUrl, mediaType, season, episode, meta) {
  if (_text(mediaType).toLowerCase() === "movie" || season == null || episode == null) return [];
  const episodeLinks = _spv22EpisodeLinks(html, detailUrl, season, episode);
  if (!episodeLinks.length) return [];
  const sourceTitle = _spv36ProviderSourceTitle(html, detailUrl, meta);
  const fallbacks = [];
  const streams = [];
  for (const episodeUrl of episodeLinks.slice(0, 12)) {
    try {
      const response = await _fetch(episodeUrl, { headers: { Referer: _text(detailUrl) } });
      const responseUrl = _text(response.url || episodeUrl);
      const body = await response.text();
      streams.push(..._spv26ExplicitMediaRows(body, responseUrl, responseUrl));
      const candidates = _uniq([
        ..._spv15ExplicitPlayerAttrs(body, responseUrl),
        ..._extractUrls(body, responseUrl)
      ]);
      const direct = candidates.filter(_directMedia);
      if (direct.length) streams.push(..._streams(direct, responseUrl));
      const players = candidates
        .filter(_crawlEligible)
        .sort((a,b)=>_crawlUrlScore(b)-_crawlUrlScore(a))
        .slice(0, 24);
      if (players.length) {
        const crawled = await _crawlDirectMedia(players, responseUrl, 3);
        if (crawled.length) streams.push(...crawled);
        for (const candidate of players) {
          if (_directMedia(candidate) || !_spv216PlayerFallbackEligible(candidate)) continue;
          if (!fallbacks.some(row => row.url === candidate)) fallbacks.push({ url: candidate, referer: responseUrl });
        }
      }
    } catch (_) {}
    if (streams.length >= 40) break;
  }
  const deduped = _dedupeStreamRows(streams);
  if (deduped.length) return _spv36AttachEpisodeIdentity(deduped.slice(0, 40), sourceTitle, mediaType, season, episode);
  return _spv36AttachEpisodeIdentity(_spv216FallbackStreams(fallbacks).slice(0, 40), sourceTitle, mediaType, season, episode);
}
async function _resolveHtml(meta, mediaType, season, episode) {
  if (!meta || (!meta.title && !meta.tmdbId)) return [];
  const candidates = [];
  if (meta.title) {
    /* NIAKVIO_PROVIDER_HTML_SEARCH_CANDIDATE_COVERAGE_V33 */
    // Search-page candidates are hypotheses only; strict title/year/episode
    // identity is checked on the detail page below. Do not let candidates from
    // the first bounded search endpoint suppress the second endpoint.
    for (const searchUrl of _searchUrls(meta, mediaType, season, episode).slice(0, 2)) {
      try {
        const response = await _fetch(searchUrl);
        const html = await response.text();
        const searchBase = response.url || searchUrl;
        /* NIAKVIO_PROVIDER_SOURCE_OWNED_HTML_SEARCH_CANDIDATES_V39
           An HTML search page can contain popular/related content. URL rank
           alone (shared year, /series/ path, title fragments) is NOT source
           identity and must not confer media rights on an unrelated detail.
           Preserve localized title slugs and opaque IDs with own anchor text. */
        const urls = _extractUrls(html, searchBase)
          .filter(value => {
            const host = _origin(value);
            return host && _searchBases().some(base => _origin(base) === host);
          })
          .filter(value => _spv37CatalogueTitleCorrelated(
            value, html, searchBase, meta, mediaType, season
          ))
          .map(value => ({
            url: value,
            score: Math.max(
              100, _candidateScore(value, meta),
              _spv14LabelScoreForUrl(html, searchBase, value, meta, mediaType, season)
            )
          }))
          .filter(row => row.score >= 18)
          .sort((a, b) => b.score - a.score)
          .map(row => row.url);
        candidates.push(...urls);
      } catch (_) {}
    }
  }
  candidates.push(..._learnedUrls("detail", meta, mediaType, season, episode));
  const streams = [];
  for (const detailUrl of _uniq(candidates).slice(0, 6)) {
    try {
      const response = await _fetch(detailUrl);
      const html = await response.text();
      if (!_strictHtmlIdentityOk(html, meta, mediaType)) continue;
      const resolvedDetailUrl = response.url || detailUrl;
      const detailEpisodeMarker = _spv22EpisodeMarker(resolvedDetailUrl, season, episode);
      if (mediaType !== "movie" && season != null && episode != null && detailEpisodeMarker.marked && !detailEpisodeMarker.matches) continue;
      const episodeTableState = mediaType !== "movie" && season != null && episode != null
        ? _spv221EpisodeTableState(html, resolvedDetailUrl, season, episode)
        : { marked: false, matches: false };
      if (episodeTableState.marked && !episodeTableState.matches && !(detailEpisodeMarker.marked && detailEpisodeMarker.matches)) continue;
      const episodeHop = await _spv22ResolveEpisodeHop(html, resolvedDetailUrl, mediaType, season, episode, meta);
      if (episodeHop.length) streams.push(...episodeHop);
      if (episodeTableState.marked && !(detailEpisodeMarker.marked && detailEpisodeMarker.matches)) continue;
      const explicitPlayers = _spv15ExplicitPlayerAttrs(html, resolvedDetailUrl);
      if (explicitPlayers.length) {
        const explicitCrawled = await _crawlDirectMedia(explicitPlayers, response.url || detailUrl, 3);
        if (explicitCrawled.length) streams.push(...explicitCrawled);
      }
      let urls = _uniq([
        ...explicitPlayers,
        ..._extractUrls(html, response.url || detailUrl)
      ]);
      if (mediaType !== "movie" && season != null && episode != null) {
        const token = new RegExp("(?:s(?:eason)?\\s*0*" + Number(season) + "[^\\n]{0,80}e(?:pisode)?\\s*0*" + Number(episode) + "|0*" + Number(season) + "x0*" + Number(episode) + ")", "i");
        const episodeLinks = urls.filter(value => token.test(value));
        if (episodeLinks.length) {
          for (const episodeUrl of episodeLinks.slice(0, 2)) {
            try {
              const episodeResponse = await _fetch(episodeUrl);
              const episodeHtml = await episodeResponse.text();
              urls = urls.concat(_extractUrls(episodeHtml, episodeResponse.url || episodeUrl));
            } catch (_) {}
          }
        }
      }
      const direct = urls.filter(_directMedia);
      if (direct.length) streams.push(..._streams(direct, response.url || detailUrl));
      if (/iframe|mixed_embed|html_scraper|direct_media/i.test(NIAKVIO_PROVIDER_MODEL.strategy)) {
        const discoveredNested = _uniq(urls.filter(_crawlEligible).sort((a,b)=>_crawlUrlScore(b)-_crawlUrlScore(a))).slice(0, 10);
        if (discoveredNested.length) {
          const runtimeCandidates = _uniq([
            ...discoveredNested,
            ..._directPlayerUrls(meta.tmdbId, mediaType, season, episode)
          ]);
          // A signed player URL can carry short-lived keys required by a
          // learned runtime API. Consume that exact route before recursively
          // crawling third-party embeds, otherwise an unrelated player-like
          // URL can steal the bounded crawl budget and the signed key is lost.
          const runtime = await _resolveRuntimeApi(
            runtimeCandidates,
            mediaType,
            meta.tmdbId,
            season,
            episode
          );
          if (runtime.length) {
            streams.push(...runtime);
          } else {
            // Runtime-route enrichment remains fail-open: providers without a
            // usable learned API continue through the generic player crawl.
            const crawled = await _crawlDirectMedia(
              discoveredNested,
              response.url || detailUrl,
              2
            );
            if (crawled.length) streams.push(...crawled);
          }
        } else {
          const runtimeCandidates = _directPlayerUrls(meta.tmdbId, mediaType);
          if (runtimeCandidates.length) {
            const runtime = await _resolveRuntimeApi(
              runtimeCandidates,
              mediaType,
              meta.tmdbId,
              season,
              episode
            );
            if (runtime.length) streams.push(...runtime);
          }
        }
      }
    } catch (_) {}
    if (streams.length >= 40) break;
  }
  return _dedupeStreamRows(streams).slice(0, 40);
}
/* NIAKVIO_PROVIDER_BASE_STRUCTURED_EXTERNAL_ID_V13 */
function _externalEpisodeMarker(url, season, episode) {
  let path = "";
  try { path = decodeURIComponent(new URL(url).pathname || "").toLowerCase(); }
  catch (_) { return { marked: false, matches: false }; }
  const requestedSeason = _text(season).trim();
  const wantedSeason = requestedSeason !== "" && Number(requestedSeason) === 0 ? 0 : Math.max(1, Number(season) || 1);
  const wantedEpisode = Math.max(1, Number(episode) || 1);
  let match = path.match(/\/(\d{1,3})\/(\d{1,4})\/[^/]*(?:playlist\.m3u8|manifest\.mpd|[^/]+\.(?:mp4|mkv|webm))(?:$|[?#])/i);
  if (match) return {
    marked: true,
    matches: Number(match[1]) === wantedSeason && Number(match[2]) === wantedEpisode
  };
  match = path.match(/(?:^|[-_/])s(?:eason)?[-_ ]*0*(\d{1,3})[-_ ]*e(?:pisode)?[-_ ]*0*(\d{1,4})(?:[-_/]|$)/i);
  if (match) return {
    marked: true,
    matches: Number(match[1]) === wantedSeason && Number(match[2]) === wantedEpisode
  };
  match = path.match(/(?:^|[-_/])0*(\d{1,3})x0*(\d{1,4})(?:[-_/]|$)/i);
  if (match) return {
    marked: true,
    matches: Number(match[1]) === wantedSeason && Number(match[2]) === wantedEpisode
  };
  return { marked: false, matches: false };
}
function _externalPlaybackHeaders(requestSpec) {
  const source = requestSpec && requestSpec.headers && typeof requestSpec.headers === "object"
    ? requestSpec.headers : {};
  const out = {};
  for (const [key, value] of Object.entries(source)) {
    if (/^(?:origin|referer|referrer|user-agent)$/i.test(key) && value != null && value !== "") out[key] = value;
  }
  return out;
}
/* NIAKVIO_PROVIDER_BASE_SEARCH_REQUEST_PLAN_V14 */
/* NIAKVIO_PROVIDER_BASE_CORRELATED_VALUE_PLAN_V18 */
function _spv18ProviderIdFromJson(value, meta) {
  /* NIAKVIO_PROVIDER_CORRELATED_VALUE_PLAN_V18_1 */
  const labelKeys = [
    "title","name","original_title","post_title","label","anime",
    "movie","series","show","matched","display_name","displayName"
  ];
  const identityKeys = [
    "id","ID","_id","media_id","post_id","anime_id","movie_id",
    "series_id","show_id","slug","provider_slug","seo_slug"
  ];
  let bestScore = -1;
  let bestIdentity = "";
  const rows = _spv4JsonRows(value, []).slice(0, 300);
  for (const row of rows) {
    if (!row || typeof row !== "object") continue;
    let rowScore = 0;
    for (const key of labelKeys) {
      const label = _spv4Scalar(row[key]);
      if (!label) continue;
      rowScore = Math.max(rowScore, _spv4TitleScore(label, meta));
    }
    if (rowScore < 90) continue;
    let identity = "";
    for (const key of identityKeys) {
      const candidate = _spv4Scalar(row[key]);
      if (candidate && candidate.length <= 160 && /^[A-Za-z0-9._~-]+$/.test(candidate)) {
        identity = candidate;
        break;
      }
    }
    if (!identity) continue;
    if (rowScore > bestScore) {
      bestScore = rowScore;
      bestIdentity = identity;
    }
  }
  return bestIdentity;
}
/* NIAKVIO_PROVIDER_RESPONSE_VALUE_CORRELATION_V20 */
function _spv20ProviderValuesFromHtml(html, meta) {
  const source = _text(html).slice(0, 786432);
  const anchorRe = /<a\b([^>]*)>([\s\S]*?)<\/a>/gi;
  let match, scanned = 0;
  let bestScore = -1;
  let best = { id: "", slug: "" };
  while ((match = anchorRe.exec(source)) !== null && scanned++ < 400) {
    const label = _htmlVisibleText(match[2]).replace(/\s+/g, " ").trim();
    const score = _spv4TitleScore(label, meta);
    if (score < 90 || score < bestScore) continue;
    const attrs = _text(match[1]);
    let id = "";
    let slug = "";
    const idMatch = attrs.match(/\bdata-(?:id|post-id|media-id|anime-id|movie-id|series-id|show-id)\s*=\s*["']?([A-Za-z0-9._~-]{1,160})/i);
    if (idMatch) id = idMatch[1];
    const hrefMatch = attrs.match(/\bhref\s*=\s*(["'])([^"']{1,900})\1/i);
    if (hrefMatch) {
      try {
        const parsed = new URL(hrefMatch[2], "https://invalid.local/");
        const raw = parsed.pathname.split("/").filter(Boolean).pop() || "";
        const segment = decodeURIComponent(raw).replace(/\.html?$/i, "");
        if (/^[A-Za-z0-9._~-]{2,160}$/.test(segment)) {
          slug = segment;
          const numeric = segment.match(/^(\d{2,})[-_.]/);
          if (!id && numeric) id = numeric[1];
        }
      } catch (_) {}
    }
    if (!id && !slug) continue;
    if (score > bestScore) {
      bestScore = score;
      best = { id, slug };
    }
  }
  if (!best.id) best.id = _spv18ProviderIdFromHtml(source, meta);
  if (!best.slug) best.slug = best.id;
  if (!best.id) best.id = best.slug;
  return best;
}
function _spv20ProviderValuesFromJson(value, meta) {
  const identity = _spv18ProviderIdFromJson(value, meta);
  return { id: identity, slug: identity };
}
function _spv18ProviderIdFromHtml(html, meta) {
  const source = _text(html);
  const anchorRe = /<a\b([^>]*)>([\s\S]*?)<\/a>/gi;
  let match;
  while ((match = anchorRe.exec(source)) !== null) {
    const label = _htmlVisibleText(match[2]).replace(/\s+/g, " ").trim();
    if (_spv4TitleScore(label, meta) < 90) continue;
    const attrs = _text(match[1]);
    const idMatch = attrs.match(/\bdata-(?:id|post-id|media-id|anime-id|movie-id|series-id|show-id)\s*=\s*["']?([A-Za-z0-9._~-]{1,160})/i);
    if (idMatch) return idMatch[1];
  }
  for (const title of _spv4Titles(meta)) {
    const token = _text(title).trim();
    if (!token) continue;
    const at = source.toLowerCase().indexOf(token.toLowerCase());
    if (at < 0) continue;
    const windowText = source.slice(Math.max(0, at - 1400), Math.min(source.length, at + 1400));
    const idMatch = windowText.match(/\bdata-(?:id|post-id|media-id|anime-id|movie-id|series-id|show-id)\s*=\s*["']?([A-Za-z0-9._~-]{1,160})/i);
    if (idMatch) return idMatch[1];
  }
  return "";
}
function _spv18ValueUrls(value, base, out) {
  out = out || [];
  if (Array.isArray(value)) {
    for (const child of value) _spv18ValueUrls(child, base, out);
    return out;
  }
  if (!value || typeof value !== "object") return out;
  for (const [key, child] of Object.entries(value)) {
    if (typeof child === "string" && /^(?:src|url|file|stream|stream_url|streamUrl|source|source_url|sourceUrl|iframe|embed|player|link|href)$/i.test(key)) {
      const absolute = _absolute(child, base);
      if (absolute && /^https?:/i.test(absolute)) out.push(absolute);
    }
    if (child && typeof child === "object") _spv18ValueUrls(child, base, out);
    if (out.length >= 160) break;
  }
  return out;
}
/* NIAKVIO_PROVIDER_VALUE_TRACE_V18_4 */
/* NIAKVIO_PROVIDER_CORRELATED_VALUE_SEMANTIC_LANE_V18_5 */
function _spv185PlanLaneAllowed(lanes, mediaType) {
  if (!Array.isArray(lanes) || !lanes.length) return true;
  let type = _text(mediaType).trim().toLowerCase();
  if (type === "series" || type === "show" || type === "other") type = "tv";
  // Plan semanticTypes are canonical DATA. Explicit provider transport aliases
  // have already been applied by Core to mediaType before ProviderBase runs.
  return lanes.includes(type);
}
/* NIAKVIO_PROVIDER_VALUE_TRACE_HISTORY_V21 */
function _spv184Trace(stage, mediaType, providerId, stepIndex, route) {
  try {
    const row = {
      stage: _text(stage).slice(0, 64),
      lane: _text(mediaType).slice(0, 32),
      providerId: _text(providerId).slice(0, 160),
      stepIndex: Number.isFinite(Number(stepIndex)) ? Number(stepIndex) : -1,
      route: _text(route).slice(0, 240)
    };
    globalThis.__nuvioProviderValueTraceV18 = row;
    const history = Array.isArray(globalThis.__nuvioProviderValueTraceHistoryV21)
      ? globalThis.__nuvioProviderValueTraceHistoryV21 : [];
    history.push(row);
    while (history.length > 48) history.shift();
    globalThis.__nuvioProviderValueTraceHistoryV21 = history;
  } catch (_) {}
}
/* NIAKVIO_PROVIDER_RESPONSE_VALUE_STATEFUL_V20_4 */
/* NIAKVIO_PROVIDER_RESPONSE_VALUE_DEPENDENCY_V20_5 */
function _spv205SeasonSignal(raw, season) {
  const text = _text(raw).toLowerCase();
  const wanted = Number(season);
  if (!text || !Number.isFinite(wanted) || wanted <= 0) return 0;
  const patterns = [
    /(?:saison|season)[\s._-]*0*(\d{1,3})\b/i,
    /(?:^|[^a-z0-9])s0*(\d{1,3})(?:[^a-z0-9]|$)/i,
    /-(\d{1,3})-episode-/i
  ];
  for (const pattern of patterns) {
    const match = text.match(pattern);
    if (!match) continue;
    const found = Number(match[1]);
    if (!Number.isFinite(found)) continue;
    return found === wanted ? 80 : -120;
  }
  return 0;
}
/* NIAKVIO_PROVIDER_MEDIA_IDENTITY_GUARD_V21_1 */
function _spv211RegexEscape(value) {
  return _text(value).replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}
/* NIAKVIO_PROVIDER_MEDIA_IDENTITY_GUARD_V21_2 */
function _spv212Slug(value) {
  return _text(value)
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "");
}
function _spv212Titles(meta) {
  const rows = [meta && meta.title, ...((meta && Array.isArray(meta.aliases)) ? meta.aliases : [])];
  const out = [];
  const seen = new Set();
  for (const row of rows.slice(0, 8)) {
    const value = _text(row).trim();
    const key = _spv212Slug(value);
    if (!value || !key || seen.has(key)) continue;
    seen.add(key);
    out.push(value);
  }
  return out.slice(0, 4);
}
/* NIAKVIO_PROVIDER_MOVIE_CATALOGUE_IDENTITY_V21_10 */
function _spv211MovieCatalogueEquivalent(actual, expected, meta) {
  const wantedYear = Number(meta && (meta.year || meta.releaseYear || meta.release_year));
  const noise = new Set([
    "stream", "streaming", "watch", "regarder", "online", "gratuit", "free",
    "vf", "vff", "vfq", "vostfr", "vo", "multi", "french", "francais",
    "hd", "fhd", "fullhd", "uhd", "4k", "2160p", "1440p", "1080p", "720p"
  ]);
  function presentationOnly(value) {
    const parts = _text(value).split("-").filter(Boolean);
    if (!parts.length) return false;
    return parts.every(part => {
      if (noise.has(part)) return true;
      if (/^(?:19|20)\d{2}$/.test(part)) {
        return Number.isFinite(wantedYear) && wantedYear > 1800 && Number(part) === wantedYear;
      }
      return false;
    });
  }
  for (const wanted of expected) {
    if (!wanted) continue;
    if (actual === wanted) return true;
    if (actual.startsWith(wanted + "-") && presentationOnly(actual.slice(wanted.length + 1))) return true;
    if (actual.endsWith("-" + wanted) && presentationOnly(actual.slice(0, -(wanted.length + 1)))) return true;
  }
  return false;
}
function _spv211CandidateIdentityScore(title, href, meta, mediaType, season) {
  const actual = _spv212Slug(title);
  if (!actual) return 0;
  const expected = _spv212Titles(meta).map(_spv212Slug).filter(Boolean);
  const exact = expected.includes(actual);
  let score = _spv4TitleScore(title, meta);
  const lane = _text(mediaType).toLowerCase();
  const context = _text(title) + " " + _text(href);

  if (lane === "movie") {
    if (!exact && !_spv211MovieCatalogueEquivalent(actual, expected, meta)) return -10000;
    if (!exact && /(?:^|[\s/_-])(?:saison|season|episode|ep)[\s._-]*\d{1,3}\b/i.test(context)) return -10000;
    const wantedYear = Number(meta && (meta.year || meta.releaseYear || meta.release_year));
    const years = context.match(/\b(?:19|20)\d{2}\b/g) || [];
    if (Number.isFinite(wantedYear) && wantedYear > 1800 && years.length) {
      if (!years.some(value => Number(value) === wantedYear)) return -10000;
      score += 100;
    }
    return score;
  }

  // Anime is a TV-series identity lane at the TMDB boundary. A non-exact bare
  // numeric franchise installment is not a season signal and commonly denotes
  // another work (movie/prequel/sequel). Accept it only when TMDB itself exposes
  // that complete title as an alias, which is covered by exact=true above.
  if (!exact) {
    for (const wanted of expected) {
      const suffix = actual.match(new RegExp("^" + _spv211RegexEscape(wanted) + "-(\\d{1,3})$", "i"));
      if (suffix) return -10000;
    }
  }
  /* NIAKVIO_PROVIDER_RUNTIME_RECONSTRUCTION_V21_12 */
  const explicitSeasonSignal = _spv205SeasonSignal(context, season);
  if (explicitSeasonSignal < 0) return -10000;
  score += explicitSeasonSignal;
  return score;
}
/* NIAKVIO_PROVIDER_SERIES_SLUG_ROLE_V21_3 */
function _spv213SlugCarriesEpisodeIdentity(value) {
  const slug = _text(value).toLowerCase();
  if (!slug) return false;
  return /(?:^|[-_.])(?:s\d{1,3}[-_.]?e\d{1,4}|(?:season|saison)[-_.]?\d{1,3}|(?:episode|ep)[-_.]?\d{1,4}|\d{1,3}[-_.]episode[-_.]\d{1,4})(?:$|[-_.])/i.test(slug);
}
function _spv213StableSeriesSlug(currentSlug, candidateSlug, mediaType, valueSteps, completedSteps, currentStepIndex) {
  const current = _text(currentSlug).trim();
  const candidate = _text(candidateSlug).trim();
  if (!candidate || !current || candidate === current) return candidate || current;
  const lane = _text(mediaType).trim().toLowerCase();
  if (lane !== "tv" && lane !== "anime") return candidate;
  if (_spv213SlugCarriesEpisodeIdentity(current) || !_spv213SlugCarriesEpisodeIdentity(candidate)) return candidate;

  const steps = Array.isArray(valueSteps) ? valueSteps : [];
  const done = completedSteps && typeof completedSteps.has === "function" ? completedSteps : null;
  let laterNeedsSeriesCoordinates = false;
  for (let index = 0; index < steps.length; index += 1) {
    if (index === Number(currentStepIndex) || (done && done.has(index))) continue;
    const route = _text(steps[index] && steps[index].route);
    if (!/\{slug\}/i.test(route)) continue;
    if (/\{(?:season|episode)\}/i.test(route)) {
      laterNeedsSeriesCoordinates = true;
      break;
    }
  }
  return laterNeedsSeriesCoordinates ? current : candidate;
}
/* NIAKVIO_PROVIDER_EPISODE_SCOPED_JSON_V21_4 */
/* Historical V20.5 proof marker only; executable V21.4 extraction below must
   never use this unscoped expression: ..._spv205HttpValues(payload.value, payload.base, []) */
/* NIAKVIO_PROVIDER_EMBEDDED_STRUCTURED_EPISODE_V25_1 */
function _spv251DecodeJsString(source, start) {
  const quote = source[start];
  if (quote !== '"' && quote !== "'") return null;
  let out = "", escaped = false;
  for (let i = start + 1; i < source.length && out.length <= 2097152; i += 1) {
    const ch = source[i];
    if (escaped) {
      if (ch === "n") out += "\n";
      else if (ch === "r") out += "\r";
      else if (ch === "t") out += "\t";
      else if (ch === "b") out += "\b";
      else if (ch === "f") out += "\f";
      else if (ch === "u" && /^[0-9a-fA-F]{4}$/.test(source.slice(i + 1, i + 5))) {
        out += String.fromCharCode(parseInt(source.slice(i + 1, i + 5), 16)); i += 4;
      } else out += ch;
      escaped = false; continue;
    }
    if (ch === "\\") { escaped = true; continue; }
    if (ch === quote) return { value: out, end: i + 1 };
    out += ch;
  }
  return null;
}
function _spv251BalancedJsonAt(source, start) {
  const open = source[start], close = open === "{" ? "}" : open === "[" ? "]" : "";
  if (!close) return null;
  const stack = [close];
  let quote = "", escaped = false;
  for (let i = start + 1; i < source.length && i - start <= 1048576; i += 1) {
    const ch = source[i];
    if (quote) {
      if (escaped) { escaped = false; continue; }
      if (ch === "\\") { escaped = true; continue; }
      if (ch === quote) quote = "";
      continue;
    }
    if (ch === '"') { quote = ch; continue; }
    if (ch === "{" ) stack.push("}");
    else if (ch === "[") stack.push("]");
    else if (ch === "}" || ch === "]") {
      if (stack[stack.length - 1] !== ch) return null;
      stack.pop();
      if (!stack.length) return { text: source.slice(start, i + 1), end: i + 1 };
    }
  }
  return null;
}
function _spv251EmbeddedJsonValues(raw) {
  const source = _text(raw).slice(0, 4194304);
  const chunks = [];
  const markers = ["self.__next_f.push([1,", "self.__next_f.push([0,"];
  for (const marker of markers) {
    let pos = 0, count = 0;
    while (count++ < 96) {
      const hit = source.indexOf(marker, pos);
      if (hit < 0) break;
      let cursor = hit + marker.length;
      while (cursor < source.length && /\s/.test(source[cursor])) cursor += 1;
      const decoded = _spv251DecodeJsString(source, cursor);
      if (decoded) { chunks.push(decoded.value); pos = decoded.end; }
      else pos = cursor + 1;
    }
  }
  const decoded = chunks.join("").slice(0, 2097152);
  const out = [], seen = new Set();
  for (let i = 0, scanned = 0; i < decoded.length && scanned < 160 && out.length < 40; i += 1) {
    if (decoded[i] !== ":") continue;
    let cursor = i + 1;
    while (cursor < decoded.length && /\s/.test(decoded[cursor])) cursor += 1;
    if (decoded[cursor] !== "{" && decoded[cursor] !== "[") continue;
    scanned += 1;
    const block = _spv251BalancedJsonAt(decoded, cursor);
    if (!block) continue;
    try {
      const value = JSON.parse(block.text);
      const fingerprint = block.text.slice(0, 512) + ":" + block.text.length;
      if (!seen.has(fingerprint)) { seen.add(fingerprint); out.push(value); }
    } catch (_) {}
    i = Math.max(i, block.end - 1);
  }
  return out;
}
function _spv251SeasonNumber(row) {
  if (!row || typeof row !== "object" || Array.isArray(row)) return -1;
  for (const key of ["season", "season_number", "seasonNumber"]) {
    if (row[key] == null || _text(row[key]).trim() === "") continue;
    const value = Number(row[key]);
    if (Number.isInteger(value) && value >= 0 && value <= 1000) return value;
  }
  const id = _text(row.id).trim();
  const structural = row.lang || row.languages || row.episodes || row.episode || row.sources;
  if (structural && /^\d{1,3}$/.test(id)) return Number(id);
  return -1;
}
function _spv251UrlMatrix(value, wantedEpisode) {
  if (!Array.isArray(value) || !value.length || value.length > 12 || wantedEpisode <= 0) return null;
  if (!value.every(row => Array.isArray(row) && row.length >= wantedEpisode && row.length <= 2000)) return null;
  let urlCells = 0;
  const selected = [];
  for (const row of value) {
    for (const cell of row.slice(0, 12)) {
      if (typeof cell === "string" && /^(?:https?:)?\/\//i.test(cell.trim())) { urlCells += 1; break; }
    }
    const cell = row[wantedEpisode - 1];
    if (typeof cell === "string" && /^(?:https?:)?\/\//i.test(cell.trim())) selected.push(cell);
  }
  return urlCells === value.length && selected.length ? selected : null;
}
function _spv251SeasonEpisodeScopedValue(value, mediaType, season, episode, depth) {
  const lane = _text(mediaType).trim().toLowerCase();
  const wantedSeason = season == null || _text(season).trim() === "" ? -1 : Math.floor(Number(season)), wantedEpisode = Math.floor(Number(episode) || 0);
  depth = Number(depth) || 0;
  if ((lane !== "tv" && lane !== "anime") || wantedEpisode <= 0 || depth > 12 || value == null) return value;
  if (Array.isArray(value)) {
    const seasonRows = value.filter(row => _spv251SeasonNumber(row) >= 0);
    if (wantedSeason >= 0 && seasonRows.length) {
      const exact = seasonRows.filter(row => _spv251SeasonNumber(row) === wantedSeason);
      if (exact.length) return exact.map(row => _spv251SeasonEpisodeScopedValue(row, lane, wantedSeason, wantedEpisode, depth + 1));
      return []; // Explicit season catalogue exists but the requested season is absent.
    }
    const matrix = _spv251UrlMatrix(value, wantedEpisode);
    if (matrix) return matrix;
    return value.map(row => _spv251SeasonEpisodeScopedValue(row, lane, wantedSeason, wantedEpisode, depth + 1)).filter(row => row != null);
  }
  if (typeof value !== "object") return value;
  const rowSeason = _spv251SeasonNumber(value);
  if (wantedSeason >= 0 && rowSeason >= 0 && rowSeason !== wantedSeason) return null;
  const out = {};
  for (const [key, child] of Object.entries(value).slice(0, 256)) {
    const scoped = _spv251SeasonEpisodeScopedValue(child, lane, wantedSeason, wantedEpisode, depth + 1);
    if (scoped != null) out[key] = scoped;
  }
  return out;
}
function _spv214EpisodeNumber(row) {
  if (!row || typeof row !== "object" || Array.isArray(row)) return 0;
  for (const key of ["episode", "episode_number", "episodeNumber", "ep", "number", "num"]) {
    const value = Number(row[key]);
    if (Number.isFinite(value) && value > 0 && value <= 10000) return Math.floor(value);
  }
  return 0;
}
function _spv214EpisodeTableKeys(value) {
  if (!value || typeof value !== "object" || Array.isArray(value)) return [];
  const keys = Object.keys(value).filter(key => /^\d{1,4}$/.test(key));
  if (!keys.length) return [];
  const structured = keys.filter(key => {
    const child = value[key];
    return !!child && typeof child === "object";
  });
  return structured.length === keys.length ? keys : [];
}
function _spv214EpisodeScopedValue(value, mediaType, episode, depth) {
  const lane = _text(mediaType).trim().toLowerCase();
  const wanted = Math.floor(Number(episode) || 0);
  depth = Number(depth) || 0;
  if ((lane !== "tv" && lane !== "anime") || wanted <= 0 || depth > 10 || value == null) return value;

  if (Array.isArray(value)) {
    const tagged = value.filter(row => _spv214EpisodeNumber(row) > 0);
    if (tagged.length) {
      const exact = tagged.filter(row => _spv214EpisodeNumber(row) === wanted);
      return exact.length ? exact : null;
    }
    return value
      .map(row => _spv214EpisodeScopedValue(row, lane, wanted, depth + 1))
      .filter(row => row != null);
  }
  if (typeof value !== "object") return value;

  const rowEpisode = _spv214EpisodeNumber(value);
  if (rowEpisode > 0 && rowEpisode !== wanted) return null;

  const episodeKeys = _spv214EpisodeTableKeys(value);
  if (episodeKeys.length) {
    const key = String(wanted);
    if (!Object.prototype.hasOwnProperty.call(value, key)) return null;
    return _spv214EpisodeScopedValue(value[key], lane, wanted, depth + 1);
  }

  const out = {};
  for (const [key, child] of Object.entries(value).slice(0, 256)) {
    const scoped = _spv214EpisodeScopedValue(child, lane, wanted, depth + 1);
    if (scoped != null) out[key] = scoped;
  }
  return out;
}
function _spv211ProviderIdAllowed(key, rawValue) {
  const field = _text(key).trim().toLowerCase();
  const value = _text(rawValue).trim();
  if (!value || value.length > 160) return false;
  if (/tracking|analytics|measurement|gtag|google[_-]?tag|pixel|telemetry|client[_-]?id|visitor[_-]?id/i.test(field)) return false;
  if (/^(?:G-[A-Z0-9]{6,}|GTM-[A-Z0-9-]{4,}|UA-\d+(?:-\d+)?|AW-\d+)$/i.test(value)) return false;
  return /^[A-Za-z0-9._~-]{1,160}$/.test(value);
}
/* NIAKVIO_PROVIDER_CATALOGUE_IDENTITY_CORRELATION_V21_5 */
function _spv215CatalogueCardValues(value, base, meta, season, mediaType) {
  const source = _text(value).slice(0, 786432);
  if (!source) return { id: "", slug: "", score: -1e9 };

  // A title and navigation target from the same search/result/card record are
  // stronger identity evidence than an unrelated path or data-id elsewhere in
  // the response. Bound both the number of records and bytes inspected. Search
  // results may themselves be anchors, so <a class="...search-result..."> is a
  // first-class record boundary too.
  const startRe = /<(?:a|div|article|li)\b[^>]*\bclass\s*=\s*(["'])[^"']*(?:search[-_ ]?item|search[-_ ]?result|result[-_ ]?item|catalog(?:ue)?[-_ ]?item|media[-_ ]?item|result[-_ ]?card)[^"']*\1[^>]*>/gi;
  const starts = [];
  let match, scanned = 0;
  while ((match = startRe.exec(source)) !== null && scanned++ < 160) {
    starts.push({ index: match.index, opening: match[0] });
  }
  if (!starts.length) return { id: "", slug: "", score: -1e9 };

  let best = { id: "", slug: "", score: -1e9 };
  for (let index = 0; index < starts.length; index += 1) {
    const row = starts[index];
    const nextIndex = index + 1 < starts.length ? starts[index + 1].index : source.length;
    const card = source.slice(row.index, Math.min(nextIndex, row.index + 12000));
    const opening = row.opening;

    let href = "";
    const directHref = opening.match(/\bhref\s*=\s*(["'])([^"']{1,900})\1/i);
    if (directHref) href = directHref[2];
    if (!href) {
      const click = opening.match(/(?:location\s*\.\s*)?href\s*=\s*['"]([^'"]{1,900})['"]/i);
      if (click) href = click[1];
    }
    if (!href) {
      const dataHref = opening.match(/\b(?:data-href|data-url|data-link)\s*=\s*(["'])([^"']{1,900})\1/i);
      if (dataHref) href = dataHref[2];
    }
    if (!href) {
      const anchor = card.match(/<a\b[^>]*\bhref\s*=\s*(["'])([^"']{1,900})\1[^>]*>/i);
      if (anchor) href = anchor[2];
    }
    if (!href) continue;

    let label = "";
    const title = card.match(/<[^>]*\bclass\s*=\s*(["'])[^"']*(?:search[-_ ]?title|result[-_ ]?title|item[-_ ]?title|card[-_ ]?title|media[-_ ]?title)[^"']*\1[^>]*>([\s\S]{0,2400}?)<\/(?:div|span|p|h[1-6]|a)>/i);
    if (title) label = _htmlVisibleText(title[2]).replace(/\s+/g, " ").trim();
    if (!label) continue;

    const score = _spv211CandidateIdentityScore(label, href, meta, mediaType, season);
    if (score < 90 || score <= best.score) continue;

    let id = "";
    let slug = "";
    try {
      const parsed = new URL(href, base || "https://invalid.local/");
      const raw = parsed.pathname.split("/").filter(Boolean).pop() || "";
      const segment = decodeURIComponent(raw).replace(/\.html?$/i, "");
      if (/^[A-Za-z0-9._~-]{2,160}$/.test(segment)) {
        slug = segment;
        const numeric = segment.match(/^(\d{2,})[-_.]/);
        if (numeric) id = numeric[1];
      }
      if (!id) {
        for (const key of ["newsid", "postid", "post_id", "mediaid", "media_id", "id"]) {
          const candidate = _text(parsed.searchParams.get(key)).trim();
          if (_spv211ProviderIdAllowed(key, candidate)) { id = candidate; break; }
        }
      }
    } catch (_) {}
    if (!id && !slug) continue;
    best = { id, slug, score };
  }
  return best;
}
/* NIAKVIO_PROVIDER_JSON_CATALOGUE_PRESERVATION_V21_9 */
function _spv219JsonProviderValues(value, meta, season, mediaType) {
  const rows = _spv4JsonRows(value, []).slice(0, 300);
  const idKeys = ["id","ID","_id","media_id","post_id","anime_id","movie_id","series_id","show_id"];
  const slugKeys = ["slug","provider_slug","seo_slug"];
  let best = { id: "", slug: "", score: -1e9 };
  for (const row of rows) {
    if (!row || typeof row !== "object") continue;
    const label =
      _spv4Scalar(row.title) || _spv4Scalar(row.name) ||
      _spv4Scalar(row.original_title) || _spv4Scalar(row.post_title) ||
      _spv4Scalar(row.label) || _spv4Scalar(row.anime) ||
      _spv4Scalar(row.movie) || _spv4Scalar(row.series) ||
      _spv4Scalar(row.show) || _spv4Scalar(row.matched) || "";
    const href = _spv4Scalar(row.url) || _spv4Scalar(row.href) || _spv4Scalar(row.permalink) || "";
    const score = _spv211CandidateIdentityScore(label, href, meta, mediaType, season);
    if (score < 90 || score < best.score) continue;
    let id = "";
    let slug = "";
    for (const key of idKeys) {
      const candidate = _spv4Scalar(row[key]);
      if (_spv211ProviderIdAllowed(key, candidate)) { id = candidate; break; }
    }
    for (const key of slugKeys) {
      const candidate = _spv4Scalar(row[key]);
      if (candidate && candidate.length <= 160 && /^[A-Za-z0-9._~-]+$/.test(candidate)) { slug = candidate; break; }
    }
    if (!id && !slug) continue;
    if (score > best.score) best = { id, slug, score };
  }
  return { id: best.id || "", slug: best.slug || "" };
}
function _spv215CatalogueProviderValues(value, base, meta, season, mediaType) {
  const fallback = _spv205StrictProviderValues(value, base, meta, season, mediaType) || { id: "", slug: "" };
  if (typeof value !== "string") return fallback;
  const card = _spv215CatalogueCardValues(value, base, meta, season, mediaType);
  if (!card || (!card.id && !card.slug) || card.score < 90) return fallback;
  return {
    id: card.id || fallback.id || "",
    slug: card.slug || fallback.slug || ""
  };
}
function _spv205StrictProviderValues(value, base, meta, season, mediaType) {
  if (value && typeof value === "object") {
    const id = _spv18ProviderIdFromJson(value, meta) || "";
    let slug = "";
    const rows = _spv4JsonRows(value, [])
      .map(row => ({
        row,
        score: _spv211CandidateIdentityScore(
          _spv4Scalar(row.title) || _spv4Scalar(row.name) ||
          _spv4Scalar(row.original_title) || _spv4Scalar(row.post_title) ||
          _spv4Scalar(row.label) || "",
          _spv4Scalar(row.url) || _spv4Scalar(row.href) || _spv4Scalar(row.permalink) || "",
          meta,
          mediaType,
          season
        )
      }))
      .filter(item => item.score >= 90)
      .sort((a,b)=>b.score-a.score)
      .slice(0, 12);
    for (const item of rows) {
      const candidate = _spv4Scalar((item.row || {}).slug);
      if (candidate && candidate.length <= 160 && /^[A-Za-z0-9._~-]+$/.test(candidate)) {
        slug = candidate;
        break;
      }
    }
    return { id, slug };
  }

  const source = _text(value).slice(0, 786432);
  let bestScore = -1e9;
  let best = { id: "", slug: "" };
  const anchorRe = /<a\b([^>]*)>([\s\S]*?)<\/a>/gi;
  let match, scanned = 0;
  while ((match = anchorRe.exec(source)) !== null && scanned++ < 400) {
    const attrs = _text(match[1]);
    const label = _htmlVisibleText(match[2]).replace(/\s+/g, " ").trim();
    const hrefMatch = attrs.match(/\bhref\s*=\s*(["'])([^"']{1,900})\1/i);
    const href = hrefMatch ? hrefMatch[2] : "";
    const score = _spv211CandidateIdentityScore(label, href, meta, mediaType, season);
    if (score < 90 || score < bestScore) continue;
    let id = "";
    let slug = "";
    const idMatch = attrs.match(/\bdata-(id|post-id|media-id|anime-id|movie-id|series-id|show-id)\s*=\s*["']?([A-Za-z0-9._~-]{1,160})/i);
    if (idMatch && _spv211ProviderIdAllowed(idMatch[1], idMatch[2])) id = idMatch[2];
    if (href) {
      try {
        const parsed = new URL(href, base || "https://invalid.local/");
        const raw = parsed.pathname.split("/").filter(Boolean).pop() || "";
        const segment = decodeURIComponent(raw).replace(/\.html?$/i, "");
        if (/^[A-Za-z0-9._~-]{2,160}$/.test(segment)) {
          slug = segment;
          const numeric = segment.match(/^(\d{2,})[-_.]/);
          if (!id && numeric) id = numeric[1];
        }
      } catch (_) {}
    }
    if (!id && !slug) continue;
    if (score > bestScore) {
      bestScore = score;
      best = { id, slug };
    }
  }

  const pathRe = /(?:https?:\/\/[^\s"'<>]{1,300}\/)?(\d{2,}-[A-Za-z0-9._~-]{2,150})\.html(?:[?#][^\s"'<>]*)?/gi;
  scanned = 0;
  while ((match = pathRe.exec(source)) !== null && scanned++ < 240) {
    const segment = _text(match[1]);
    const numeric = segment.match(/^(\d{2,})[-_.]/);
    if (!numeric) continue;
    const label = segment.replace(/^\d+[-_.]?/, "").replace(/[._-]+/g, " ");
    const score = _spv211CandidateIdentityScore(label, segment, meta, mediaType, season);
    if (score < 90 || score < bestScore) continue;
    bestScore = score;
    best = { id: numeric[1], slug: segment };
  }

  let bestId = "";
  let bestIdCount = 0;
  const counts = new Map();
  const attrRe = /\b(?:href|src|data-src)\s*=\s*(["'])([^"']{1,900})\1/gi;
  scanned = 0;
  while ((match = attrRe.exec(source)) !== null && scanned++ < 320) {
    let parsed;
    try { parsed = new URL(match[2], base || "https://invalid.local/"); }
    catch (_) { continue; }
    for (const [rawKey, rawValue] of [...parsed.searchParams.entries()].slice(0, 24)) {
      const key = _text(rawKey).trim().toLowerCase();
      const candidate = _text(rawValue).trim();
      if (!key || !candidate || candidate.length > 160) continue;
      if (/api[_-]?key|token|auth|authorization|signature|sig|secret|password|cookie|session|nonce|hash|expires?|timestamp|^ts$/i.test(key)) continue;
      if (/^(?:tmdb|tmdbid|tmdb_id|imdb|imdbid|imdb_id|season|season_number|episode|episode_number|year)$/i.test(key)) continue;
      if (!/(?:^|[_-])id$|id$/i.test(key)) continue;
      if (!_spv211ProviderIdAllowed(key, candidate)) continue;
      const count = (counts.get(candidate) || 0) + 1;
      counts.set(candidate, count);
      if (count > bestIdCount) {
        bestId = candidate;
        bestIdCount = count;
      }
    }
  }
  const dataIdRe = /\bdata-((?:id|[a-z0-9_-]*[_-]id))\s*=\s*["']?([A-Za-z0-9._~-]{1,160})/gi;
  scanned = 0;
  while ((match = dataIdRe.exec(source)) !== null && scanned++ < 320) {
    const key = _text(match[1]).trim();
    const candidate = _text(match[2]).trim();
    if (!_spv211ProviderIdAllowed(key, candidate)) continue;
    const count = (counts.get(candidate) || 0) + 1;
    counts.set(candidate, count);
    if (count > bestIdCount) {
      bestId = candidate;
      bestIdCount = count;
    }
  }
  if (bestId) best.id = bestId;
  return best;
}
function _spv205HttpValues(value, base, out, depth) {
  out = out || [];
  depth = Number(depth) || 0;
  if (out.length >= 160 || depth > 8 || value == null) return out;
  if (typeof value === "string") {
    const raw = _text(value).trim();
    if (!/^https?:\/\//i.test(raw) || raw.length > 4096) return out;
    try {
      const parsed = new URL(raw, base || undefined);
      if (!/^https?:$/i.test(parsed.protocol) || parsed.username || parsed.password) return out;
      if (/\.(?:jpe?g|png|webp|gif|svg|ico)(?:[?#]|$)/i.test(parsed.pathname)) return out;
      out.push(parsed.toString());
    } catch (_) {}
    return out;
  }
  if (Array.isArray(value)) {
    for (const child of value.slice(0, 160)) {
      _spv205HttpValues(child, base, out, depth + 1);
      if (out.length >= 160) break;
    }
    return out;
  }
  if (typeof value !== "object") return out;
  let scannedEntries = 0;
  for (const [rawKey, child] of Object.entries(value)) {
    if (scannedEntries++ >= 160 || out.length >= 160) break;
    const key = _text(rawKey).toLowerCase();
    if (/api[_-]?key|token|auth|authorization|signature|sig|secret|password|cookie|session|nonce|hash|expires?|timestamp|^ts$/i.test(key)) continue;
    _spv205HttpValues(child, base, out, depth + 1);
  }
  return out;
}
function _spv204ResponseProviderValues(value, base, meta) {
  if (value && typeof value === "object") {
    return _spv20ProviderValuesFromJson(value, meta) || { id: "", slug: "" };
  }
  const source = _text(value).slice(0, 786432);
  let pair = _spv20ProviderValuesFromHtml(source, meta) || { id: "", slug: "" };
  let bestId = "";
  let bestIdCount = 0;
  const idCounts = new Map();

  const attrRe = /\b(?:href|src|data-src)\s*=\s*(["'])([^"']{1,900})\1/gi;
  let match, scanned = 0;
  while ((match = attrRe.exec(source)) !== null && scanned++ < 320) {
    let parsed;
    try { parsed = new URL(match[2], base || "https://invalid.local/"); }
    catch (_) { continue; }
    for (const [rawKey, rawValue] of [...parsed.searchParams.entries()].slice(0, 24)) {
      const key = _text(rawKey).trim().toLowerCase();
      const candidate = _text(rawValue).trim();
      if (!key || !candidate || candidate.length > 160) continue;
      if (/api[_-]?key|token|auth|authorization|signature|sig|secret|password|cookie|session|nonce|hash|expires?|timestamp|^ts$/i.test(key)) continue;
      if (/^(?:tmdb|tmdbid|tmdb_id|imdb|imdbid|imdb_id|season|season_number|episode|episode_number|year)$/i.test(key)) continue;
      if (!/(?:^|[_-])id$|id$/i.test(key)) continue;
      if (!/^[A-Za-z0-9._~-]{1,160}$/.test(candidate)) continue;
      const count = (idCounts.get(candidate) || 0) + 1;
      idCounts.set(candidate, count);
      if (count > bestIdCount) {
        bestId = candidate;
        bestIdCount = count;
      }
    }
  }

  const dataIdRe = /\bdata-(?:id|[a-z0-9_-]*[_-]id)\s*=\s*["']?([A-Za-z0-9._~-]{1,160})/gi;
  scanned = 0;
  while ((match = dataIdRe.exec(source)) !== null && scanned++ < 320) {
    const candidate = _text(match[1]).trim();
    if (!candidate) continue;
    const count = (idCounts.get(candidate) || 0) + 1;
    idCounts.set(candidate, count);
    if (count > bestIdCount) {
      bestId = candidate;
      bestIdCount = count;
    }
  }

  if (bestId) pair.id = bestId;
  if (!pair.slug) pair.slug = pair.id || "";
  return pair;
}
/* NIAKVIO_PROVIDER_PLAYER_FALLBACK_V21_6 */
function _spv216PlayerFallbackEligible(rawUrl) {
  const value = _text(rawUrl).trim();
  if (!/^https?:\/\//i.test(value)) return false;
  if (_directMedia(value) || _playerLike(value)) return true;
  try {
    const parsed = new URL(value);
    const host = _text(parsed.hostname).toLowerCase();
    if (/(?:sibnet|vidmoly|streamtape|sendvid|vidoza|myvi)/i.test(host)) return true;
    for (const key of parsed.searchParams.keys()) {
      if (/^(?:video|videoid|video_id|file|fileid|file_id|embed|embedid|embed_id|player|playerid|player_id|stream|streamid|stream_id|source|sourceid|source_id)$/i.test(key)) return true;
    }
  } catch (_) {}
  return false;
}
function _spv216FallbackReferer(stepSpec, stepBase) {
  const headers = stepSpec && stepSpec.headers && typeof stepSpec.headers === "object"
    ? stepSpec.headers : {};
  return _text(headers.Referer || headers.referer || stepBase || "");
}
/* NIAKVIO_PROVIDER_PLAYER_FALLBACK_V21_7 */
function _spv216FallbackStreams(rows) {
  const out = [];
  const seen = new Set();
  for (const row of Array.isArray(rows) ? rows.slice(0, 12) : []) {
    const url = _text(row && row.url).trim();
    if (!url || seen.has(url) || !_spv216PlayerFallbackEligible(url)) continue;
    seen.add(url);
    const emitted = _streams([url], _text(row && row.referer));
    for (const stream of emitted) {
      if (!_directMedia(url) && stream && typeof stream === "object") {
        stream.__nuvioCorrelatedPlayerFallbackV1 = { url };
      }
      out.push(stream);
    }
    if (out.length >= 40) break;
  }
  return out.slice(0, 12);
}
async function _resolveProviderValuePlan(meta, mediaType, season, episode) {
  const plans = Array.isArray(NIAKVIO_PROVIDER_MODEL.providerValuePlan)
    ? NIAKVIO_PROVIDER_MODEL.providerValuePlan : [];
  if (!plans.length || !meta || !meta.title) return [];
  const media = _mediaNamespace(mediaType);
  const baseValues = {
    query: _text(meta.title),
    providerId: "",
    tmdbId: _text(meta.tmdbId),
    imdbId: _text(meta.imdbId),
    media,
    season,
    episode,
    source: null
  };
  for (const plan of plans.slice(0, 12)) {
    const lanes = Array.isArray(plan && plan.semanticTypes) ? plan.semanticTypes : [];
    if (!_spv185PlanLaneAllowed(lanes, mediaType)) {
      _spv184Trace("lane_skip", mediaType, "", -1, "");
      continue;
    }
    _spv184Trace("plan_selected", mediaType, "", -1, _text(plan && plan.searchRoute));
    const searchBase = _text(plan && plan.searchBase);
    const searchRoute = _text(plan && plan.searchRoute);
    if (!/^https?:\/\//i.test(searchBase) || !searchRoute) continue;
    const searchUrl = _recipeUrl(searchRoute, baseValues, searchBase);
    if (!searchUrl) continue;
    try {
      const searchSpec = _recipeRequestSpec(
        { providerValueSearch: plan.searchRequestSpec || { method: "GET" } },
        "providerValueSearch",
        baseValues
      );
      const searchPayload = await _recipePayload(searchUrl, {}, searchSpec, baseValues);
      /* NIAKVIO_PROVIDER_CORRELATED_VALUE_JSON_TEXT_V18_4 */
      /* NIAKVIO_PROVIDER_RESPONSE_VALUE_CORRELATION_V20_2 */
      let providerValues = { id: "", slug: "" };
      if (typeof searchPayload.value === "string") {
        const rawSearchValue = _text(searchPayload.value).trim();
        if (rawSearchValue && rawSearchValue.length <= 4 * 1024 * 1024 && /^[\[{]/.test(rawSearchValue)) {
          try {
            providerValues = _spv219JsonProviderValues(JSON.parse(rawSearchValue), meta, season, mediaType);
          } catch (_) {}
        }
        if (!providerValues || (!providerValues.id && !providerValues.slug)) {
          providerValues = _spv20ProviderValuesFromHtml(rawSearchValue, meta);
        }
      } else {
        providerValues = _spv219JsonProviderValues(searchPayload.value, meta, season, mediaType);
      }
      const catalogueProviderValues = _spv215CatalogueProviderValues(
        searchPayload.value,
        searchPayload.base || searchUrl,
        meta,
        season,
        mediaType
      ) || { id: "", slug: "" };
      providerValues = {
        id: providerValues.id || catalogueProviderValues.id || "",
        slug: providerValues.slug || catalogueProviderValues.slug || ""
      };
      const providerTraceId = providerValues.id || providerValues.slug || "";
      _spv184Trace(providerTraceId ? "identity_hit" : "identity_miss", mediaType, providerTraceId, -1, searchRoute);
      if (!providerValues.id && !providerValues.slug) continue;
      let values = Object.assign({}, baseValues, {
        providerId: providerValues.id || "",
        /* NIAKVIO_PROVIDER_RESPONSE_VALUE_VALIDATOR_COMPAT_V20_5_1
         legacy ownership signatures only; NOT executable runtime:
         providerSlug: providerValues.slug || providerValues.id
         providerSlug: providerValues.slug || providerValues.id || providerId
         const nextProviderValues = _spv204ResponseProviderValues(
         providerId: nextProviderValues.id || values.providerId
         providerSlug: nextProviderValues.slug || values.providerSlug
         _spv184Trace("step_fetch", mediaType, values.providerId, stepIndex, stepRoute);
      */
      providerSlug: providerValues.slug || ""
      });
      const valueSteps = (plan.steps || []).slice(0, 8);
      const completedSteps = new Set();
      const playerFallbacks = [];
      const planStreams = [];
      for (let dependencyPass = 0; dependencyPass < valueSteps.length + 1; dependencyPass += 1) {
        let progressed = false;
        for (let stepIndex = 0; stepIndex < valueSteps.length; stepIndex += 1) {
          if (completedSteps.has(stepIndex)) continue;
          const step = valueSteps[stepIndex];
          const stepBase = _text(step && step.base);
          const stepRoute = _text(step && step.route);
          if (!/^https?:\/\//i.test(stepBase) || !stepRoute || !/\{(?:id|slug)\}/i.test(stepRoute)) {
            completedSteps.add(stepIndex);
            _spv184Trace("step_shape_rejected", mediaType, values.providerId, stepIndex, stepRoute);
            continue;
          }
          const needsId = /\{id\}/i.test(stepRoute);
          const needsSlug = /\{slug\}/i.test(stepRoute);
          if ((needsId && !values.providerId) || (needsSlug && !values.providerSlug)) {
            _spv184Trace("step_deferred", mediaType, values.providerId || values.providerSlug, stepIndex, stepRoute);
            continue;
          }
          completedSteps.add(stepIndex);
          progressed = true;
          const stepUrl = _recipeUrl(stepRoute, values, stepBase);
          if (!stepUrl) {
            _spv184Trace("step_url_empty", mediaType, values.providerId, stepIndex, stepRoute);
            continue;
          }
          _spv184Trace("step_fetch", mediaType, values.providerId || values.providerSlug, stepIndex, stepRoute);
          const stepSpec = _recipeRequestSpec(
            { providerValueStep: step.requestSpec || { method: "GET" } },
            "providerValueStep",
            values
          );
          let payload;
          try {
            payload = await _recipePayload(stepUrl, {}, stepSpec, values);
          } catch (_) {
            if (_spv216PlayerFallbackEligible(stepUrl)) {
              const fallbackReferer = _spv216FallbackReferer(stepSpec, stepBase);
              if (!playerFallbacks.some(row => row.url === stepUrl)) {
                playerFallbacks.push({ url: stepUrl, referer: fallbackReferer });
              }
              _spv184Trace("step_player_fallback", mediaType, values.providerId || values.providerSlug, stepIndex, stepRoute);
            }
            continue;
          }
          _spv184Trace("step_response", mediaType, values.providerId || values.providerSlug, stepIndex, stepRoute);
          const nextProviderValues = _spv205StrictProviderValues(
            payload.value,
            payload.base || stepUrl,
            meta,
            season,
            mediaType
          ) || { id: "", slug: "" };
          if (nextProviderValues.slug) {
            nextProviderValues.slug = _spv213StableSeriesSlug(
              values.providerSlug,
              nextProviderValues.slug,
              mediaType,
              valueSteps,
              completedSteps,
              stepIndex
            );
          }
          if (nextProviderValues.id || nextProviderValues.slug) {
            values = Object.assign({}, values, {
              providerId: nextProviderValues.id || values.providerId,
              providerSlug: nextProviderValues.slug || values.providerSlug
            });
          }
          const scopedPayloadValue = _spv214EpisodeScopedValue(payload.value, mediaType, episode, 0);
          let urls = [];
        if (typeof scopedPayloadValue === "string") {
          urls = _uniq([
            ..._extractUrls(scopedPayloadValue, payload.base),
            ..._spv15ExplicitPlayerAttrs(payload.value, payload.base)
          ]);
          const embeddedValues = _spv251EmbeddedJsonValues(payload.value);
          for (const embeddedValue of embeddedValues.slice(0, 16)) {
            const scopedEmbedded = _spv251SeasonEpisodeScopedValue(
              embeddedValue, mediaType, season, episode, 0
            );
            if (scopedEmbedded == null) continue;
            urls.push(..._jsonUrls(scopedEmbedded));
            urls.push(..._sourceUrls(scopedEmbedded, payload.base));
            urls.push(..._spv18ValueUrls(scopedEmbedded, payload.base, []));
            urls.push(..._spv205HttpValues(scopedEmbedded, payload.base, []));
          }
          urls = _uniq(urls);
        } else {
          urls = _uniq([
            ..._jsonUrls(scopedPayloadValue),
            ..._sourceUrls(scopedPayloadValue, payload.base),
            ..._spv18ValueUrls(scopedPayloadValue, payload.base, []),
            ..._spv205HttpValues(scopedPayloadValue, payload.base, [])
          ]);
        }
        const direct = urls.filter(_directMedia);
        if (direct.length) planStreams.push(..._streams(direct, payload.base || stepUrl));
        if (typeof scopedPayloadValue === "string") {
          const episodeHop = await _spv22ResolveEpisodeHop(scopedPayloadValue, payload.base || stepUrl, mediaType, season, episode, meta);
          if (episodeHop.length) planStreams.push(...episodeHop);
        }
        const crawl = urls.filter(_crawlEligible).sort((a,b)=>_crawlUrlScore(b)-_crawlUrlScore(a));
        if (crawl.length) {
          const crawledStreams = await _crawlDirectMedia(crawl.slice(0, 10), payload.base || stepUrl, 3);
          if (crawledStreams.length) planStreams.push(...crawledStreams);
          // V21.12: a successful HTTP player page is still a valid native-player
          // fallback when this exact URL came from the proof-correlated response.
          // Direct media remains on the ordinary probed path and is never marked.
          const fallbackReferer = _text(payload.base || stepUrl);
          for (const candidate of crawl.slice(0, 10)) {
            if (_directMedia(candidate) || !_spv216PlayerFallbackEligible(candidate)) continue;
            if (!playerFallbacks.some(row => row.url === candidate)) {
              playerFallbacks.push({ url: candidate, referer: fallbackReferer });
            }
          }
        }
        const boundedPlanStreams = _dedupeStreamRows(planStreams);
        if (boundedPlanStreams.length >= 40) return boundedPlanStreams.slice(0, 40);
        }
        if (!progressed) break;
      }
      if (playerFallbacks.length) {
        const fallbackStreams = _spv216FallbackStreams(playerFallbacks);
        if (fallbackStreams.length) planStreams.push(...fallbackStreams);
      }
      const resolvedPlanStreams = _dedupeStreamRows(planStreams);
      if (resolvedPlanStreams.length) return resolvedPlanStreams.slice(0, 40);
    } catch (_) {}
  }
  return [];
}
async function _resolveSearchRequestPlan(meta, mediaType, season, episode) {
  const plans = Array.isArray(NIAKVIO_PROVIDER_MODEL.searchRequestPlan)
    ? NIAKVIO_PROVIDER_MODEL.searchRequestPlan : [];
  if (!plans.length || !meta || !meta.title) return [];
  const media = _mediaNamespace(mediaType);
  const values = {
    query: _text(meta.title),
    providerId: _text(meta.tmdbId),
    tmdbId: _text(meta.tmdbId),
    imdbId: _text(meta.imdbId),
    media,
    year: _text(meta.year),
    season,
    episode,
    source: null
  };
  /* NIAKVIO_PROVIDER_PLAN_STREAM_COVERAGE_V28 */
  const planStreams = [];
  for (const plan of plans.slice(0, 6)) {
    const lanes = Array.isArray(plan && plan.semanticTypes) ? plan.semanticTypes : [];
    if (!_spv185PlanLaneAllowed(lanes, mediaType)) continue;
    const base = _text(plan && plan.base);
    const route = _text(plan && plan.route);
    if (!/^https?:\/\//i.test(base) || !route) continue;
    const url = _recipeUrl(route, values, base);
    if (!url) continue;
    try {
      const requestSpec = _recipeRequestSpec(
        { searchPlanRequest: plan.requestSpec || { method: "GET" } },
        "searchPlanRequest",
        values
      );
      const payload = await _recipePayload(url, {}, requestSpec, values);
      const directUrls = typeof payload.value === "string"
        ? _extractUrls(payload.value, payload.base).filter(_directMedia)
        : _sourceUrls(payload.value, payload.base).filter(_directMedia);
      if (directUrls.length) {
        planStreams.push(..._streams(_uniq(directUrls), payload.base || url));
        if (_dedupeStreamRows(planStreams).length >= 40) return _dedupeStreamRows(planStreams).slice(0, 40);
      }

      const details = typeof payload.value === "string"
        ? _spv4HtmlDetails(payload.value, payload.base, meta, mediaType, season)
        : _spv4JsonDetails(
            payload.value,
            payload.base,
            meta,
            mediaType,
            season,
            episode,
            NIAKVIO_PROVIDER_MODEL.sourceRuntimeFamily
          );
      if (details.length) {
        const family = _spv4Family();
        const boundedDetails = _uniq(details).slice(0, 8);
        for (const detailUrl of boundedDetails) {
          const detailStreams = await _spv4ResolveDetail(
            detailUrl,
            meta,
            mediaType,
            season,
            episode,
            family
          );
          if (Array.isArray(detailStreams) && detailStreams.length) planStreams.push(...detailStreams);
          if (_dedupeStreamRows(planStreams).length >= 40) return _dedupeStreamRows(planStreams).slice(0, 40);
        }
        const crawled = await _crawlDirectMedia(boundedDetails, payload.base || url, 3);
        if (crawled.length) planStreams.push(...crawled);
        if (_dedupeStreamRows(planStreams).length >= 40) return _dedupeStreamRows(planStreams).slice(0, 40);
      }
    } catch (_) {}
  }
  return _dedupeStreamRows(planStreams).slice(0, 40);
}
/* NIAKVIO_PROVIDER_SOURCE_OWNED_EPISODE_PLAYLIST_V23
   Transferable source-owned family: EPISODES=[{season,episode,title,url}].
   Parse, match and probe the site-provided exact S/E HLS, never construct or
   persist a signed URL/token. Refresh the same catalogue page at most once
   after a rejected master; never reuse an expired token or another episode. */
function _spv23StructuredEpisodes(html, pageUrl, imdbId, mediaType, season, episode) {
  const absent = {present:false, candidates:[]};
  const media = _mediaNamespace(mediaType);
  if (media === "movie" || !/^tt\d{5,12}$/i.test(_text(imdbId))) return absent;
  const s = Number(season), e = Number(episode);
  if (!Number.isInteger(s) || s < 0 || s > 999 ||
      !Number.isInteger(e) || e < 1 || e > 9999) return absent;
  const source = _text(html).slice(0, 1048576);
  const marker = /\bEPISODES\s*=\s*\[/gi.exec(source);
  if (!marker) return absent;
  const begin = source.indexOf("[", marker.index);
  if (begin < 0) return {present:true, candidates:[]};
  let end = -1, depth = 0, quoted = false, escaped = false;
  const limit = Math.min(source.length, begin + 262144);
  for (let i=begin; i<limit; i++) {
    const ch = source.charAt(i);
    if (quoted) {
      if (escaped) escaped = false;
      else if (ch === "\\") escaped = true;
      else if (ch === '"') quoted = false;
      continue;
    }
    if (ch === '"') { quoted = true; continue; }
    if (ch === "[") depth++;
    if (ch === "]" && --depth === 0) { end = i+1; break; }
  }
  if (end < 0) return {present:true, candidates:[]};
  let rows = [];
  try {
    const value = JSON.parse(source.slice(begin,end));
    if (Array.isArray(value)) rows = value.slice(0,1500);
  } catch (_) { return {present:true, candidates:[]}; }
  let parentHost = "";
  try { parentHost = new URL(_text(pageUrl)).hostname.toLowerCase().replace(/^www\./, ""); }
  catch (_) { return {present:true, candidates:[]}; }
  const found = [], seen = new Set();
  for (const item of rows) {
    if (!item || typeof item !== "object" || Array.isArray(item)) continue;
    if (Number(item.season) !== s || Number(item.episode) !== e) continue;
    const raw = _text(item.url);
    if (!raw || raw.length > 2000) continue;
    const url = _absolute(raw,pageUrl);
    if (!url || seen.has(url) || !_directMedia(url)) continue;
    let parsed;
    try { parsed = new URL(url); } catch (_) { continue; }
    const host = parsed.hostname.toLowerCase().replace(/^www\./, "");
    if (parsed.protocol !== "https:" || !parentHost || host !== parentHost) continue;
    let path;
    try { path = decodeURIComponent(parsed.pathname); } catch (_) { continue; }
    const expected = new RegExp(
      "/(?:hls/)?(?:p/\\d+/[A-Za-z0-9_-]+/)?s\\d+/serial/"
      + _text(imdbId) + "/0*" + s + "/0*" + e + "/playlist\\.m3u8$", "i"
    );
    if (!expected.test(path)) continue;
    const marker = _externalEpisodeMarker(url,s,e);
    if (!marker.marked || !marker.matches) continue;
    seen.add(url);
    found.push(url);
    if (found.length >= 8) break;
  }
  return {present:true, candidates:found};
}
async function _spv23VerifiedHlsEpisodes(rows, pageUrl, requestSpec) {
  const headers = _externalPlaybackHeaders(requestSpec);
  const result = [];
  for (const url of rows.slice(0,3)) {
    try {
      const response = await _fetch(url, {
        method:"GET",
        headers:_requestHeadersCasefold(headers, {Referer:pageUrl})
      });
      if (!response || !response.ok) continue;
      const body = await response.text();
      if (!/^#EXTM3U(?:\r?\n|$)/.test(_text(body).trimStart())) continue;
      result.push(..._streams([url], pageUrl, headers));
    } catch (_) {}
    if (result.length >= 40) break;
  }
  return _dedupeStreamRows(result).slice(0, 40);
}
async function _resolveExternalIdentityPlan(meta, mediaType, season, episode) {
  const plans = Array.isArray(NIAKVIO_PROVIDER_MODEL.externalIdentityPlan)
    ? NIAKVIO_PROVIDER_MODEL.externalIdentityPlan : [];
  if (!plans.length || !meta || !meta.imdbId) return [];
  const media = _mediaNamespace(mediaType);
  const values = {
    query: _text(meta.title),
    providerId: _text(meta.tmdbId),
    tmdbId: _text(meta.tmdbId),
    imdbId: _text(meta.imdbId),
    media,
    season,
    episode,
    source: null
  };
  /* NIAKVIO_PROVIDER_EXTERNAL_IDENTITY_COVERAGE_V28 */
  const planStreams = [];
  for (const plan of plans.slice(0, 4)) {
    const base = _substituteDomain(_text(plan && plan.base));
    const route = _text(plan && plan.route);
    if (!base || !route || !/\{imdb_?id\}/i.test(route)) continue;
    const url = _recipeUrl(route, values, base);
    if (!url) continue;
    try {
      const requestSpec = _recipeRequestSpec(
        { externalIdentityRequest: plan.requestSpec || { method: "GET" } },
        "externalIdentityRequest",
        values
      );
      const payload = await _recipePayload(url, {}, requestSpec, values);
      if (typeof payload.value === "string") {
        const first = _spv23StructuredEpisodes(
          payload.value, payload.base || url, values.imdbId, media, season, episode
        );
        if (first.present) {
          let proven = await _spv23VerifiedHlsEpisodes(
            first.candidates, payload.base || url, requestSpec
          );
          if (proven.length) {
            planStreams.push(...proven);
            if (_dedupeStreamRows(planStreams).length >= 40) return _dedupeStreamRows(planStreams).slice(0,40);
            continue;
          }
          if (first.candidates.length) {
            try {
              const next = await _recipePayload(url, {}, requestSpec, values);
              const fresh = typeof next.value === "string" ? _spv23StructuredEpisodes(
                next.value, next.base || url, values.imdbId, media, season, episode
              ) : {present:false,candidates:[]};
              const used = new Set(first.candidates);
              const freshOnly = fresh.candidates.filter(value=>!used.has(value));
              proven = await _spv23VerifiedHlsEpisodes(freshOnly, next.base || url, requestSpec);
              if (proven.length) planStreams.push(...proven);
            } catch (_) {}
          }
          // Structured, source-owned episode tables are authoritative for
          // this plan: don't reintroduce stale/wrong HLS via generic URL scans.
          continue;
        }
      }
      const urls = typeof payload.value === "string"
        ? _extractUrls(payload.value, payload.base)
        : _sourceUrls(payload.value, payload.base);
      const direct = _uniq(urls.filter(_directMedia));
      if (direct.length) {
        let selected = direct;
        if (media !== "movie" && season != null && episode != null) {
          const classified = direct.map(value => ({ value, marker: _externalEpisodeMarker(value, season, episode) }));
          const marked = classified.filter(row => row.marker.marked);
          selected = marked.filter(row => row.marker.matches).map(row => row.value);
          if (!marked.length) selected = [];
        }
        if (selected.length) {
          planStreams.push(..._streams(selected, payload.base || url, _externalPlaybackHeaders(requestSpec)));
          if (_dedupeStreamRows(planStreams).length >= 40) return _dedupeStreamRows(planStreams).slice(0, 40);
        }
      }
      /* Direct media rejected for a different episode must not be recrawled
         through the unscoped nested-page crawler. */
      const nested = _uniq(urls.filter(value => !_directMedia(value) && _crawlEligible(value))).slice(0, 10);
      if (nested.length) {
        const crawled = await _crawlDirectMedia(nested, payload.base || url, 2);
        if (crawled.length) planStreams.push(...crawled);
        if (_dedupeStreamRows(planStreams).length >= 40) return _dedupeStreamRows(planStreams).slice(0, 40);
      }
    } catch (_) {}
  }
  return _dedupeStreamRows(planStreams).slice(0, 40);
}
async function getStreams(tmdbId, mediaType, season, episode) {
  const type = String(mediaType || "movie").toLowerCase();
  if (NIAKVIO_PROVIDER_MODEL.supportedTypes.length &&
      !NIAKVIO_PROVIDER_MODEL.supportedTypes.includes(type) &&
      !(type === "tv" && NIAKVIO_PROVIDER_MODEL.supportedTypes.includes("anime"))) {
    return [];
  }
  if (!_runtimePlanAvailable()) return [];
  const strategy = NIAKVIO_PROVIDER_MODEL.strategy;

  if (Array.isArray(NIAKVIO_PROVIDER_MODEL.providerValuePlan) && NIAKVIO_PROVIDER_MODEL.providerValuePlan.length) {
    const providerValueMeta = await _tmdb(tmdbId, type) || null;
    const providerValueStreams = await _resolveProviderValuePlan(providerValueMeta, type, season, episode);
    if (providerValueStreams.length) return providerValueStreams;
  }

  if (Array.isArray(NIAKVIO_PROVIDER_MODEL.searchRequestPlan) && NIAKVIO_PROVIDER_MODEL.searchRequestPlan.length) {
    const searchMeta = await _tmdb(tmdbId, type) || null;
    const searchStreams = await _resolveSearchRequestPlan(searchMeta, type, season, episode);
    if (searchStreams.length) return searchStreams;
  }

  if (Array.isArray(NIAKVIO_PROVIDER_MODEL.externalIdentityPlan) && NIAKVIO_PROVIDER_MODEL.externalIdentityPlan.length) {
    const externalMeta = await _tmdb(tmdbId, type) || null;
    const externalStreams = await _resolveExternalIdentityPlan(externalMeta, type, season, episode);
    if (externalStreams.length) return externalStreams;
  }

  // Declarative ProviderBase recipe: a clean reconstruction may need a bounded
  // search -> provider-id -> source chain. This remains data-driven and executes
  // no upstream JavaScript.
  if (NIAKVIO_PROVIDER_MODEL.apiRecipe) {
    const recipeMeta = await _tmdb(tmdbId, type) || {
      title: "",
      year: "",
      tmdbId: String(tmdbId || "")
    };
    const recipe = await _resolveApiRecipe(recipeMeta, type, season, episode);
    if (recipe.length) return recipe;
    if (NIAKVIO_PROVIDER_MODEL.apiRecipe.allowGenericFallback !== true) return [];
  }

  // Reader fast path: consume already learned ID/API/player routes before any
  // title metadata lookup. Runtime executes a plan; it does not discover one.
  if (/api_stream_resolver|direct_media/i.test(strategy)) {
    const api = await _resolveApi(tmdbId, type, season, episode);
    if (api.length) return api;
  }
  const player = await _resolveKnownPlayer(tmdbId, type, season, episode);
  if (player.length) return player;

  const needsMetadata = (NIAKVIO_PROVIDER_MODEL.routes || []).some(route =>
    ["search","detail"].includes(_routeKind(route))
  );
  if (!needsMetadata) {
    if (!/api_stream_resolver|direct_media/i.test(strategy)) {
      return _resolveApi(tmdbId, type, season, episode);
    }
    return [];
  }

  const meta = await _tmdb(tmdbId, type) || {
    title: "",
    year: "",
    tmdbId: String(tmdbId || "")
  };
  const html = await _resolveHtml(meta, type, season, episode);
  if (html.length) return html;
  if (!/api_stream_resolver|direct_media/i.test(strategy)) {
    return _resolveApi(tmdbId, type, season, episode);
  }
  return [];
}
/* NIAKVIO_PROVIDER_SOURCE_PLAN_V10 */
/* NIAKVIO_PROVIDER_BASE_SOURCE_PLAN_V4 */
/* NIAKVIO_PROVIDER_BASE_RUNTIME_V5 */
/* NIAKVIO_PROVIDER_BASE_RUNTIME_V6 */
/* NIAKVIO_PROVIDER_BASE_RUNTIME_V7 */
function _spv4Family() {
  return _text(NIAKVIO_PROVIDER_MODEL.sourceRuntimeFamily || "unknown").toLowerCase();
}
function _spv4Routes() {
  return Array.isArray(NIAKVIO_PROVIDER_MODEL.routes) ? NIAKVIO_PROVIDER_MODEL.routes.map(_text).filter(Boolean) : [];
}
function _spv4Titles(meta) {
  return _uniq([meta && meta.title, ...((meta && Array.isArray(meta.aliases)) ? meta.aliases : [])])
    .map(_text).filter(Boolean).slice(0, 4);
}
function _spv4Base64(value) {
  const raw = _text(value).replace(/\s+/g, "");
  try { if (typeof atob === "function") return atob(raw); } catch (_) {}
  const alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/";
  let bits = 0, bitCount = 0, out = "";
  for (let i = 0; i < raw.length; i += 1) {
    if (raw[i] === "=") break;
    const n = alphabet.indexOf(raw[i]);
    if (n < 0) continue;
    bits = (bits << 6) | n;
    bitCount += 6;
    if (bitCount >= 8) {
      bitCount -= 8;
      out += String.fromCharCode((bits >> bitCount) & 255);
    }
  }
  return out;
}
function _spv4Expand(pattern, meta, vars, mediaType, season, episode) {
  let route = _text(pattern);
  if (!route) return [];
  vars = vars || {};
  const values = {
    query: vars.query != null ? vars.query : (meta && meta.title),
    title: vars.query != null ? vars.query : (meta && meta.title),
    slug: vars.slug != null ? vars.slug : _slug(meta && meta.title),
    id: vars.providerId != null ? vars.providerId : "",
    providerid: vars.providerId != null ? vars.providerId : "",
    tmdbid: meta && meta.tmdbId,
    tmdb_id: meta && meta.tmdbId,
    imdbid: meta && meta.imdbId,
    imdb_id: meta && meta.imdbId,
    media: _mediaNamespace(mediaType),
    type: _mediaNamespace(mediaType),
    season,
    episode
  };
  const encodedQuery = values.query == null ? "" : encodeURIComponent(_text(values.query));
  if (encodedQuery) route = route.replace(/([?&](?:s|q|query|keyword|search|story)=)(?:\.{3})?(?=&|#|$)/gi, function(_, prefix) { return prefix + encodedQuery; });
  route = route.replace(/\{([^}]+)\}/g, function(match, key) {
    const value = values[_text(key).toLowerCase()];
    return value == null || value === "" ? "" : encodeURIComponent(_text(value));
  });
  if (/\{[^}]+\}/.test(route)) return [];
  if (/^https?:\/\//i.test(route)) return [route];
  const out = [];
  for (const base of _runtimeBases()) {
    const absolute = _absolute(route, base);
    if (absolute) out.push(absolute);
  }
  return _uniq(out);
}
function _spv4IsSearchRoute(route, family) {
  const value = _text(route).toLowerCase();
  if (/\{query\}|[?&](?:s|q|query|keyword|search|story)=/i.test(value)) return true;
  if (/\/api\/search(?:[/?#]|$)/i.test(value)) return true;
  return /form/.test(family) && /\/template-php\/[^?#]*fetch\.php(?:[?#]|$)/i.test(value);
}
function _spv4IsActionRoute(route) {
  return /full-story\.php|controller\.php\?mod=playepisode/i.test(_text(route));
}
function _spv4IsDetailRoute(route, family) {
  const value = _text(route).toLowerCase();
  if (!value || _spv4IsSearchRoute(value, family) || _spv4IsActionRoute(value)) return false;
  return /\{(?:slug|id|imdbid|imdb_id|tmdbid|tmdb_id|season|episode)\}/i.test(value) ||
    /\/(?:anime|animes|movie|movies|film|films|serie|series|voir-series|episode|saison|season|saga|catalogue|watch)(?:[/?#.-]|$)/i.test(value);
}
function _spv4SameProviderOrigin(url, currentBase) {
const candidate = _origin(_substituteDomain(url));
const current = _origin(_substituteDomain(currentBase));
if (candidate && current && candidate === current) return true;
return !!candidate && _runtimeBases().some(base => _origin(_substituteDomain(base)) === candidate);
}
function _spv4AttrUrls(text, base) {
  const out = [];
  const value = _embeddedText(text);
  const re = /(?:src|href|file|url|data-(?:src|url|video|embed|player|file|stream|link|href))\s*=\s*["']([^"']+)["']/gi;
  let match;
  while ((match = re.exec(value)) !== null) {
    const absolute = _absolute(match[1], base);
    if (absolute && /^https?:/i.test(absolute)) out.push(absolute);
    if (out.length >= 160) break;
  }
  return _uniq(out.concat(_extractUrls(value, base)));
}
function _spv10SeasonUrlScore(url, mediaType, season) {
  if (mediaType === "movie" || season == null) return 0;
  let path = "";
  try { path = decodeURIComponent(new URL(url).pathname || "").toLowerCase(); } catch (_) { return 0; }
  const wanted = Math.max(1, Number(season) || 1);
  let observed = null;
  const match = path.match(/(?:season|saison)[-_ /]*(\d{1,3})|(?:^|[-_/])(\d{1,3})(?:st|nd|rd|th)[-_ ]*season(?:[-_/]|$)|(?:^|[-_/])s(\d{1,3})(?:[-_/]|$)/i);
  if (match) observed = Number(match[1] || match[2] || match[3] || 0) || null;
  if (observed == null) return 0;
  return observed === wanted ? 180 : -320;
}
function _spv4UrlScore(url, meta, mediaType, season) {
  let score = _candidateScore(url, meta) + _spv10SeasonUrlScore(url, mediaType, season);
  try {
    const path = decodeURIComponent(new URL(url).pathname || "").toLowerCase();
    if (mediaType !== "movie" && /(?:^|[-_/])(?:movie|film|specials?|ova|ona)(?:[-_/]|$)/i.test(path)) score -= 220;
    if (mediaType === "movie" && /(?:season|saison)[-_ /]*\d{1,3}|(?:^|[-_/])s\d{1,3}(?:[-_/]|$)/i.test(path)) score -= 220;
  } catch (_) {}
  try {
    const path = decodeURIComponent(new URL(url).pathname || "").toLowerCase();
    const wanted = _spv4Titles(meta).map(_slug).filter(Boolean);
    for (const title of wanted) {
      if (title && path.includes(title)) score += 100;
      for (const token of title.split("-").filter(v => v.length >= 3)) if (path.includes(token)) score += 16;
    }
    if (/\/(?:anime|animes|movie|movies|film|films|serie|series|voir-series|watch|title)\//i.test(path)) score += 24;
  } catch (_) {}
  return score;
}
function _spv7DetailUrlEligible(url) {
try {
const parsed = new URL(url);
const path = _text(parsed.pathname).toLowerCase();
const hash = _text(parsed.hash).toLowerCase();
if (/^#(?:comments?|respond|reply|share)/i.test(hash)) return false;
if (/\/(?:feed|wp-json|wp-admin|admin|login|register|privacy|terms)(?:[/?#.-]|$)/i.test(path)) return false;
if (/\.(?:css|js|jpe?g|png|gif|webp|svg|avif|ico|woff2?|ttf)(?:[?#]|$)/i.test(path)) return false;
return true;
} catch (_) { return false; }
}
/* NIAKVIO_PROVIDER_SEARCH_REQUEST_PLAN_V14_1 */
function _spv14LabelScoreForUrl(html, base, targetUrl, meta, mediaType, season) {
  const target = _text(targetUrl);
  if (!target) return 0;
  const expectedYear = _text(meta && meta.year).slice(0, 4);
  const source = _text(html);
  const pattern = /<a\b([^>]*?)href\s*=\s*["']([^"']+)["']([^>]*)>([\s\S]*?)<\/a>/gi;
  let best = 0;
  let match;
  while ((match = pattern.exec(source))) {
    const candidate = _absolute(match[2], base);
    if (!candidate || candidate !== target) continue;
    const label = _htmlVisibleText(match[4]);
    if (!label) continue;
    let score = _spv4TitleScore(label, meta);
    // A loose token overlap cannot promote a catalogue result by itself.
    if (score < 90) continue;
    const observedYearMatch = label.match(/\b(?:19|20)\d{2}\b/);
    const observedYear = observedYearMatch ? observedYearMatch[0] : "";
    if (mediaType === "movie" && expectedYear && observedYear && observedYear !== expectedYear) continue;
    if (expectedYear && observedYear === expectedYear) score += 40;
    const attrs = _text(match[1]) + " " + _text(match[3]);
    if (/\brel\s*=\s*["'][^"']*\bbookmark\b/i.test(attrs)) score += 24;
    score += _spv10SeasonUrlScore(candidate, mediaType, season);
    best = Math.max(best, score);
  }
  return best;
}
/* NIAKVIO_PROVIDER_SOURCE_PLAN_V15 */
function _spv15ExplicitPlayerAttrs(html, base) {
  const out = [];
  const source = _embeddedText(html);
  const re = /\bdata-(?:video|embed|player|src|url|file|stream|link|href)\s*=\s*["']([^"']+)["']/gi;
  let match;
  while ((match = re.exec(source)) !== null) {
    const absolute = _absolute(match[1], base);
    if (absolute && /^https?:/i.test(absolute)) out.push(absolute);
    if (out.length >= 40) break;
  }
  return _uniq(out);
}
/* NIAKVIO_PROVIDER_EXPLICIT_MEDIA_VARIANTS_V26 */
function _spv26Quality(value) {
  return _outputQuality(value);
}
function _spv26ExplicitMediaRows(html, base, referer) {
  const source = _embeddedText(html).slice(0, 1048576);
  const rows = [];
  const tagRe = /<(?:source|video)\b([^>]{0,3000})>/gi;
  let match, scanned = 0;
  while ((match = tagRe.exec(source)) !== null && scanned++ < 160) {
    const attrs = _text(match[1]);
    const src = attrs.match(/\b(?:src|data-src|file|url)\s*=\s*["']([^"']{1,2000})["']/i);
    if (!src) continue;
    const url = _absolute(src[1], base);
    if (!url || !_directMedia(url)) continue;
    const label = attrs.match(/\b(?:label|res|resolution|quality|data-quality|data-res)\s*=\s*["']?([^"'\s>]{1,80})/i);
    const row = _streams([url], referer || base)[0];
    if (!row) continue;
    const quality = _spv26Quality(label && label[1]);
    if (quality) row.quality = quality;
    row.sourceUrl = base;
    rows.push(row);
    if (rows.length >= 40) break;
  }
  const objectRe = /(?:file|src|url)\s*[:=]\s*["']([^"']{1,2000})["'][\s\S]{0,180}?(?:label|quality|res(?:olution)?)\s*[:=]\s*["']?([^"',}<\s]{1,80})/gi;
  scanned = 0;
  while ((match = objectRe.exec(source)) !== null && scanned++ < 160) {
    const url = _absolute(match[1], base);
    if (!url || !_directMedia(url)) continue;
    const row = _streams([url], referer || base)[0];
    if (!row) continue;
    const quality = _spv26Quality(match[2]);
    if (quality) row.quality = quality;
    row.sourceUrl = base;
    rows.push(row);
    if (rows.length >= 40) break;
  }
  return _dedupeStreamRows(rows);
}
function _spv26JsonMediaRows(value, base, referer, out) {
  out = out || [];
  if (out.length >= 40) return out;
  if (Array.isArray(value)) {
    for (const child of value) {
      _spv26JsonMediaRows(child, base, referer, out);
      if (out.length >= 40) break;
    }
    return out;
  }
  if (!value || typeof value !== "object") return out;
  let raw = "";
  for (const key of ["url","file","src","stream","stream_url","streamUrl","source","source_url","sourceUrl"]) {
    if (typeof value[key] === "string" && value[key]) { raw = value[key]; break; }
  }
  if (raw) {
    const url = _absolute(raw, base);
    if (url && _directMedia(url)) {
      const row = _streams([url], referer || base)[0];
      if (row) {
        const quality = _spv26Quality(
          value.quality || value.label || value.resolution || value.res || value.height || ""
        );
        if (quality) row.quality = quality;
        row.sourceUrl = base;
        out.push(row);
      }
    }
  }
  for (const child of Object.values(value)) {
    if (child && typeof child === "object") _spv26JsonMediaRows(child, base, referer, out);
    if (out.length >= 40) break;
  }
  return _dedupeStreamRows(out);
}
/* NIAKVIO_PROVIDER_SEARCH_DETAIL_BRIDGE_V17 */
function _spv17CurrentResponseUrl(value, base) {
  try {
    const raw = new URL(value, base).toString();
    const current = new URL(base).origin;
    if (new URL(raw).origin === current) return raw;
  } catch (_) {}
  return _absolute(value, base);
}
function _spv15ArticleDetails(html, base, meta, mediaType, season) {
  const out = [];
  const source = _text(html);
  const expectedYear = _text(meta && meta.year).slice(0, 4);
  const articleRe = /<article\b[^>]*>[\s\S]{0,12000}?<\/article>/gi;
  let article;
  while ((article = articleRe.exec(source)) !== null) {
    const block = article[0];
    const visible = _htmlVisibleText(block).replace(/\s+/g, " ").trim();
    let identityScore = _spv4TitleScore(visible, meta);
    if (identityScore < 90) continue;
    const years = [];
    const yearRe = /\b(?:19|20)\d{2}\b/g;
    let yearMatch;
    while ((yearMatch = yearRe.exec(visible)) !== null) {
      if (!years.includes(yearMatch[0])) years.push(yearMatch[0]);
      if (years.length >= 6) break;
    }
    if (mediaType === "movie" && expectedYear && years.length && !years.includes(expectedYear)) continue;
    if (expectedYear && years.includes(expectedYear)) identityScore += 40;
    const hrefRe = /<a\b([^>]*?)href\s*=\s*["']([^"']+)["']([^>]*)>/gi;
    let link;
    while ((link = hrefRe.exec(block)) !== null) {
      const url = _spv17CurrentResponseUrl(link[2], base);
      if (!url || !_spv4SameProviderOrigin(url, base) || !_spv7DetailUrlEligible(url)) continue;
      // A correlated article body cannot lend its identity to unrelated links.
      // Apply the same independent path/own-anchor identity gate as V37 rows.
      if (!_spv37CatalogueTitleCorrelated(url, block, base, meta, mediaType, season)) continue;
      const attrs = _text(link[1]) + " " + _text(link[3]);
      const bookmark = /\brel\s*=\s*["'][^"']*\bbookmark\b/i.test(attrs);
      const urlScore = _spv4UrlScore(url, meta, mediaType, season);
      if (!bookmark && urlScore < 36) continue;
      out.push({
        url,
        score: Math.max(identityScore, urlScore) + (bookmark ? 24 : 0) + _spv10SeasonUrlScore(url, mediaType, season)
      });
      if (out.length >= 40) break;
    }
    if (out.length >= 40) break;
  }
  return out;
}
/* NIAKVIO_PROVIDER_CATALOGUE_TITLE_BEFORE_SEASON_V37
   A same-season match is not a same-series match. Search result links must
   first be independently correlated to the work through source-owned
   catalogue anchor text or a complete normalized title/alias in their path.
   Never use request-title labels, generic route role, or season-only
   bonuses to confer source identity. */
function _spv37CatalogueTitleCorrelated(url, html, base, meta, mediaType, season) {
  const aliases = _spv4Titles(meta).map(_slug).filter(value => value.length >= 3);
  if (!aliases.length) return false;
  let path = "";
  try {
    path = decodeURIComponent(new URL(url).pathname || "");
  } catch (_) { return false; }
  if (!path || path === "/" ||
      /^\/(?:category|categories|tag|tags|author|search|recherche)(?:\/|$)/i.test(path)) return false;
  const slug = _slug(path);
  // Match a whole slug token sequence, never a partial word or generic year.
  if (aliases.some(title => ("-" + slug + "-").includes("-" + title + "-"))) return true;
  return _spv14LabelScoreForUrl(html, base, url, meta, mediaType, season) >= 90;
}
function _spv4HtmlDetails(html, base, meta, mediaType, season) {
  const rows = _spv4AttrUrls(html, base)
    .filter(url => _spv4SameProviderOrigin(url, base))
    .filter(_spv7DetailUrlEligible)
    .filter(url => _spv37CatalogueTitleCorrelated(url, html, base, meta, mediaType, season))
    .map(url => ({
      url: _spv17CurrentResponseUrl(url, base),
      score: Math.max(
        _spv4UrlScore(url, meta, mediaType, season),
        _spv14LabelScoreForUrl(html, base, url, meta, mediaType, season)
      )
    }))
    .filter(row => row.score >= 36);
  rows.push(..._spv15ArticleDetails(html, base, meta, mediaType, season));
  const best = new Map();
  for (const row of rows) {
    if (!row || !row.url) continue;
    const previous = best.get(row.url);
    if (!previous || Number(row.score || 0) > Number(previous.score || 0)) best.set(row.url, row);
  }
  return [...best.values()]
    .sort((a, b) => b.score - a.score)
    .map(row => row.url)
    .slice(0, 8);
}
function _spv4JsonRows(value, out) {
  out = out || [];
  if (Array.isArray(value)) {
    for (const child of value) _spv4JsonRows(child, out);
    return out;
  }
  if (!value || typeof value !== "object") return out;
  out.push(value);
  for (const child of Object.values(value)) {
    if (child && typeof child === "object") _spv4JsonRows(child, out);
    if (out.length >= 300) break;
  }
  return out;
}
function _spv4TitleScore(title, meta) {
  const actual = _slug(title);
  if (!actual) return 0;
  let best = 0;
  for (const expected of _spv4Titles(meta).map(_slug).filter(Boolean)) {
    if (actual === expected) best = Math.max(best, 240);
    else if (actual.includes(expected) || expected.includes(actual)) best = Math.max(best, 110);
    else {
      let score = 0;
      for (const token of expected.split("-").filter(v => v.length >= 3)) if (actual.includes(token)) score += 18;
      best = Math.max(best, score);
    }
  }
  return best;
}
function _spv4Scalar(value) {
  if (value == null) return "";
  if (typeof value === "string" || typeof value === "number") return _text(value);
  if (typeof value !== "object") return "";
  for (const key of ["rendered","raw","value","text","title","name","slug","href","url","link","path"]) {
    const child = value[key];
    if (typeof child === "string" || typeof child === "number") return _text(child);
  }
  return "";
}
function _spv4JsonDetails(value, base, meta, mediaType, season, episode, family) {
  const details = [];
  const detailRoutes = _spv4Routes().filter(route => _spv4IsDetailRoute(route, family));
  const rows = _spv4JsonRows(value, [])
    .map(row => ({
      row,
      score: _spv4TitleScore(_spv4Scalar(row.title) || _spv4Scalar(row.name) || _spv4Scalar(row.original_title) || _spv4Scalar(row.post_title) || _spv4Scalar(row.label) || "", meta)
    }))
    .filter(item => item.score >= 36)
    .sort((a, b) => b.score - a.score)
    .slice(0, 6);
  for (const item of rows) {
    const row = item.row;
    const direct = _spv4Scalar(row.url) || _spv4Scalar(row.href) || _spv4Scalar(row.permalink) || _spv4Scalar(row.link) || _spv4Scalar(row.path) || _spv4Scalar(row.guid) || "";
    if (direct) {
      const absolute = _absolute(direct, base);
      if (absolute && _spv4SameProviderOrigin(absolute)) details.push(absolute);
    }
    const vars = {
      slug: _spv4Scalar(row.slug) || _spv4Scalar(row.permalink_slug) || _spv4Scalar(row.seo_slug) || _slug(_spv4Scalar(row.title) || _spv4Scalar(row.name) || meta.title),
      providerId: _spv4Scalar(row.id) || _spv4Scalar(row.ID) || _spv4Scalar(row._id) || _spv4Scalar(row.media_id) || _spv4Scalar(row.post_id)
    };
    for (const route of detailRoutes) {
      details.push(..._spv4Expand(route, meta, vars, mediaType, season, episode));
    }
  }
  return _uniq(details).slice(0, 12);
}
async function _spv4SearchResponse(url, query, family) {
  const form = /form/.test(family) && /\/template-php\/[^?#]*fetch\.php(?:[?#]|$)/i.test(url);
  const options = form ? {
    method: "POST",
    headers: {
      "Content-Type": "application/x-www-form-urlencoded",
      "X-Requested-With": "XMLHttpRequest",
      "Referer": _searchBases()[0] || ""
    },
    body: "query=" + encodeURIComponent(_text(query))
  } : {};
  const response = await _fetch(url, options);
  const contentType = _text(response.headers.get("content-type")).toLowerCase();
  if (contentType.includes("json")) return { json: await response.json(), text: "", base: response.url || url };
  const text = await response.text();
  try {
    if (/^\s*[\[{]/.test(text)) return { json: JSON.parse(text), text: "", base: response.url || url };
  } catch (_) {}
  return { json: null, text, base: response.url || url };
}
async function _spv4FindDetails(meta, mediaType, season, episode, family) {
  const out = [];
  const searchRoutes = _spv4Routes().filter(route => _spv4IsSearchRoute(route, family));
  for (const query of _spv4Titles(meta).slice(0, 3)) {
    for (const route of searchRoutes.slice(0, 3)) {
      const urls = _spv4Expand(route, Object.assign({}, meta, { title: query }), { query }, mediaType, season, episode);
      for (const url of urls.slice(0, 2)) {
        try {
          const payload = await _spv4SearchResponse(url, query, family);
          if (payload.json != null) out.push(..._spv4JsonDetails(payload.json, payload.base, meta, mediaType, season, episode, family));
          else out.push(..._spv4HtmlDetails(payload.text, payload.base, meta, mediaType, season));
        } catch (_) {}
        if (out.length) break;
      }
      if (out.length) break;
    }
    if (out.length) break;
  }

  // NIAKVIO_PROVIDER_BASE_EXTERNAL_IDENTITY_ROUTE_V11
  // External-ID catalogues may have no title search endpoint. Core already owns
  // TMDB -> IMDb metadata resolution, so execute only routes whose `{imdbId}`
  // placeholder was proof-derived from a prior response.
  const detailRoutes = _spv4Routes().filter(route => _spv4IsDetailRoute(route, family));
  if (meta && meta.imdbId) {
    for (const route of detailRoutes) {
      if (!/\{imdb_?id\}/i.test(route)) continue;
      out.push(..._spv4Expand(route, meta, {}, mediaType, season, episode));
    }
  }
  // Slug-driven catalogues (Sekai and similar) do not expose a search endpoint.
  // Generate only deterministic title slugs from Core metadata.
  for (const title of _spv4Titles(meta).slice(0, 3)) {
    const slug = _slug(title);
    if (!slug) continue;
    for (const route of detailRoutes) {
      const signedTmdbDetail = family === "signed-player-api" &&
        /\{slug\}/i.test(route) && /\{id\}/i.test(route) &&
        /\/title\/(?:movie|tv)\//i.test(route);
      if (signedTmdbDetail) {
        const wantsMovie = /\/title\/movie\//i.test(route);
        if ((mediaType === "movie") !== wantsMovie) continue;
        const tmdbId = _text(meta && meta.tmdbId).trim();
        if (!tmdbId) continue;
        out.push(..._spv4Expand(
          route,
          Object.assign({}, meta, { title }),
          { slug, providerId: tmdbId },
          mediaType,
          season,
          episode
        ));
        continue;
      }
      if (!/\{slug\}/i.test(route) || /\{id\}/i.test(route)) continue;
      out.push(..._spv4Expand(route, Object.assign({}, meta, { title }), { slug }, mediaType, season, episode));
    }
  }
  return _uniq(out).slice(0, 16);
}
function _spv4DirectStreams(urls, referer) {
  const direct = _uniq(urls).filter(_directMedia);
  return direct.length ? _streams(direct, referer).slice(0, 40) : [];
}
async function _spv4NestedStreams(urls, referer) {
  const candidates = _uniq(urls.map(_crawlCanonical)).filter(Boolean).filter(url => _crawlEligible(url) || /(?:sibnet|vidmoly|streamtape|sendvid|vidoza|myvi)/i.test(url)).sort((a,b)=>_crawlUrlScore(b)-_crawlUrlScore(a)).slice(0, 40);
  if (!candidates.length) return [];
  return (await _crawlDirectMedia(candidates, referer, 2)).slice(0, 40);
}
async function _spv4FullStory(detailUrl, meta, mediaType, season, episode) {
  const idMatch = _text(detailUrl).match(/\/(\d+)-/);
  if (!idMatch) return [];
  const route = _spv4Routes().find(value => /full-story\.php/i.test(value));
  if (!route) return [];
  const targets = _spv4Expand(route, meta, { providerId: idMatch[1] }, mediaType, season, episode);
  for (const target of targets.slice(0, 2)) {
    try {
      const response = await _fetch(target, { headers: { "X-Requested-With": "XMLHttpRequest", "Referer": detailUrl } });
      let html = "";
      const contentType = _text(response.headers.get("content-type")).toLowerCase();
      if (contentType.includes("json")) {
        const value = await response.json();
        html = _text(value && value.html);
      } else {
        const raw = await response.text();
        try { const value = JSON.parse(raw); html = _text(value && value.html); } catch (_) { html = raw; }
      }
      if (!html) continue;
      const wanted = Math.max(1, Number(episode) || 1);
      const epNumbers = [];
      const epRe = /data-number\s*=\s*["'](\d+)["']/gi;
      let epMatch;
      while ((epMatch = epRe.exec(html)) !== null) epNumbers.push(Number(epMatch[1]));
      const players = [];
      const cpRe = /id\s*=\s*["']content_player_(\d+)[a-z]*["'][^>]*>\s*(\d+)\s*</gi;
      let cp;
      while ((cp = cpRe.exec(html)) !== null) players.push(cp[2]);
      /* NIAKVIO_PROVIDER_DLE_FULL_STORY_EPISODE_VARIANT_COVERAGE_V34 */
      const streams = [];
      const index = epNumbers.indexOf(wanted);
      if (index >= 0 && index < players.length && /^\d+$/.test(players[index])) {
        streams.push(..._streams(["https://video.sibnet.ru/shell.php?videoid=" + players[index]], detailUrl));
      }
      /* NIAKVIO_PROVIDER_DLE_FULL_STORY_COVERAGE_V31 */
      const urls = _spv4AttrUrls(html, target);
      const direct = _spv4DirectStreams(urls, target);
      if (direct.length) streams.push(...direct);
      const nested = await _spv4NestedStreams(urls, target);
      if (nested.length) streams.push(...nested);
      if (streams.length) return _dedupeStreamRows(streams).slice(0, 40);
    } catch (_) {}
  }
  return [];
}
async function _spv4PlayEpisode(detailUrl, html, meta, mediaType, season, episode) {
  let pageUrl = detailUrl;
  let pageHtml = html;
  if (mediaType !== "movie" && season != null && episode != null && /\.html(?:[?#]|$)/i.test(detailUrl)) {
    pageUrl = detailUrl.replace(/\.html(?:[?#].*)?$/i, "") + "/" + Number(season || 1) + "-saison/" + Number(episode || 1) + "-episode.html";
    try {
      const response = await _fetch(pageUrl);
      pageHtml = await response.text();
    } catch (_) { return []; }
  }
  const pairs = [];
  const pairRe = /playEpisode\([^,]+,\s*["'](\d+)["']\s*,\s*["']([^"']+)["']/gi;
  let match;
  while ((match = pairRe.exec(pageHtml)) !== null) {
    const key = match[1] + "\u0000" + match[2];
    if (!pairs.some(row => row.key === key)) pairs.push({ key, id: match[1], xfield: match[2] });
    if (pairs.length >= 6) break;
  }
  if (!pairs.length) return [];
  const actionRoute = _spv4Routes().find(value => /controller\.php\?mod=playepisode/i.test(value));
  if (!actionRoute) return [];
  const actionUrls = _spv4Expand(actionRoute, meta, {}, mediaType, season, episode);
  /* NIAKVIO_PROVIDER_DLE_PLAYER_COVERAGE_V29 */
  const streams = [];
  for (const actionUrl of actionUrls.slice(0, 2)) {
    for (const pair of pairs.slice(0, 4)) {
      try {
        const response = await _fetch(actionUrl, {
          method: "POST",
          headers: {
            "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8",
            "X-Requested-With": "XMLHttpRequest",
            "Referer": pageUrl
          },
          body: "id=" + encodeURIComponent(pair.id) + "&xfield=" + encodeURIComponent(pair.xfield) + "&action=playEpisode"
        });
        const text = await response.text();
        const urls = _spv4AttrUrls(text, response.url || actionUrl);
        const direct = _spv4DirectStreams(urls, pageUrl);
        if (direct.length) streams.push(...direct);
        const nested = await _spv4NestedStreams(urls, pageUrl);
        if (nested.length) streams.push(...nested);
        if (_dedupeStreamRows(streams).length >= 40) return _dedupeStreamRows(streams).slice(0, 40);
      } catch (_) {}
    }
  }
  return _dedupeStreamRows(streams).slice(0, 40);
}
function _spv4SagaTargets(episode) {
  const out = [];
  try {
    const ctx = typeof globalThis !== "undefined" ? globalThis.__nuvioMediaContext : null;
    for (const key of ["absoluteEpisode", "absoluteEpisodeNumber", "episodeAbsolute", "absolute_episode"]) {
      const n = Number(ctx && ctx[key]);
      if (Number.isFinite(n) && n > 0 && !out.includes(n)) out.push(n);
    }
  } catch (_) {}
  const ep = Number(episode);
  if (Number.isFinite(ep) && ep > 0 && !out.includes(ep)) out.push(ep);
  return out;
}
function _spv4ParseSagaMedia(html, targets) {
  const constants = Object.create(null);
  const constRe = /var\s+([A-Za-z0-9_]+)\s*=\s*atob\(["']([^"']+)["']\)/g;
  let cm;
  while ((cm = constRe.exec(html)) !== null) constants[cm[1]] = _spv4Base64(cm[2]);
  const found = [];
  const assignment = /(episodeHD|episodeLow|episode)\s*\[\s*(\d+)\s*\]\s*=\s*([A-Za-z0-9_]+)\s*\+\s*["']([^"']+\.(?:mp4|m3u8))["']/gi;
  let row;
  while ((row = assignment.exec(html)) !== null) {
    const number = Number(row[2]);
    if (!targets.includes(number)) continue;
    const url = _text(constants[row[3]]) + row[4];
    if (/^https?:\/\//i.test(url)) found.push(url);
  }
  return _uniq(found);
}
async function _spv4Saga(detailUrl, html, episode) {
  const targets = _spv4SagaTargets(episode);
  if (!targets.length) return [];
  let urls = _spv4ParseSagaMedia(html, targets);
  if (urls.length) return _streams(urls, detailUrl).slice(0, 40);
  const sagaUrls = _spv4AttrUrls(html, detailUrl).filter(url => /\/saga-\d+(?:[/?#]|$)/i.test(url)).slice(0, 40);
  for (const sagaUrl of sagaUrls) {
    try {
      const response = await _fetch(sagaUrl);
      const sagaHtml = await response.text();
      urls = _spv4ParseSagaMedia(sagaHtml, targets);
      if (urls.length) return _streams(urls, sagaUrl).slice(0, 40);
    } catch (_) {}
  }
  return [];
}
function _spv5SafeHttpStreamUrl(value) {
  const url = _text(value).trim();
  if (!/^https?:\/\//i.test(url)) return "";
  if (/\.torrent(?:[?#]|$)|[?&](?:magnet|infohash|btih)=/i.test(url)) return "";
  return url;
}
async function _spv5Stremio(tmdbId, mediaType, season, episode) {
  const type = mediaType === "movie" ? "movie" : "tv";
  const routes = _spv4Routes().filter(route => {
    const low = _text(route).toLowerCase();
    return /\/stream\//.test(low) && (type === "movie" ? /\/stream\/movie\//.test(low) : /\/stream\/(?:series|tv)\//.test(low));
  });
  /* NIAKVIO_PROVIDER_STREMIO_COVERAGE_V29 */
  const streams = [];
  for (const route of routes.slice(0, 4)) {
    for (const target of _spv4Expand(route, {tmdbId:_text(tmdbId),title:""}, {providerId:_text(tmdbId)}, type, season, episode).slice(0,3)) {
      try {
        const response = await _fetch(target, {headers:{Accept:"application/json"}});
        let value = null;
        const ct = _text(response.headers.get("content-type")).toLowerCase();
        if (ct.includes("json")) value = await response.json(); else { const raw=await response.text(); try{value=JSON.parse(raw)}catch(_){} }
        const urls=[];
        for (const row of (value && Array.isArray(value.streams) ? value.streams : []).slice(0,40)) {
          if (!row || typeof row !== "object" || row.infoHash || row.infohash || row.magnet || row.torrent) continue;
          const url=_spv5SafeHttpStreamUrl(row.url || row.streamUrl || row.stream_url || "");
          if (url) urls.push(url);
        }
        if (urls.length) streams.push(..._streams(urls, response.url || target));
        if (_dedupeStreamRows(streams).length >= 40) return _dedupeStreamRows(streams).slice(0, 40);
      } catch (_) {}
    }
  }
  return _dedupeStreamRows(streams).slice(0, 40);
}
async function _spv5DleFilmApi(detailUrl, html, meta, mediaType, season, episode) {
  if (mediaType !== "movie") return [];
  const route = _spv4Routes().find(value => /\/engine\/ajax\/film_api\.php/i.test(_text(value)));
  if (!route) return [];
  const idMatch = _text(detailUrl).match(/\/(\d{2,})-[^/?#]+/) || _text(html).match(/(?:news[_-]?id|data-id|post[_-]?id)\s*[:=]\s*["']?(\d{2,})/i);
  if (!idMatch) return [];
  let targets = _spv4Expand(route, meta, {providerId:idMatch[1]}, mediaType, season, episode);
  targets = targets.map(value => /[?&]id=\d+/i.test(value) ? value : value + (value.includes("?") ? "&" : "?") + "id=" + encodeURIComponent(idMatch[1]));
  /* NIAKVIO_PROVIDER_DLE_FILM_API_COVERAGE_V29 */
  const streams = [];
  for (const target of targets.slice(0,3)) {
    try {
      const response = await _fetch(target,{headers:{"X-Requested-With":"XMLHttpRequest",Referer:detailUrl}});
      const ct=_text(response.headers.get("content-type")).toLowerCase();
      let urls=[];
      if (ct.includes("json")) { const value=await response.json(); urls=_uniq(_sourceUrls(value,response.url||target).concat(_jsonUrls(value))); }
      else { const raw=await response.text(); try{const value=JSON.parse(raw);urls=_uniq(_sourceUrls(value,response.url||target).concat(_jsonUrls(value)))}catch(_){urls=_spv4AttrUrls(raw,response.url||target)} }
      const direct=_spv4DirectStreams(urls,detailUrl); if (direct.length) streams.push(...direct);
      const nested=await _spv4NestedStreams(urls,detailUrl); if (nested.length) streams.push(...nested);
      if (_dedupeStreamRows(streams).length >= 40) return _dedupeStreamRows(streams).slice(0, 40);
    } catch (_) {}
  }
  return _dedupeStreamRows(streams).slice(0, 40);
}
async function _spv4ResolveDetail(detailUrl, meta, mediaType, season, episode, family) {
  let response, html;
  try {
    response = await _fetch(detailUrl);
    html = await response.text();
  } catch (_) { return []; }
  const base = response.url || detailUrl;
  if (!_strictHtmlIdentityOk(html, meta)) return [];

  // V24: every proof-backed HTML source family gets the same exact episodic
  // navigation contract before family-specific extraction. This is bounded to
  // same-origin links carrying the requested season/episode identity.
  const exactEpisodeHop = await _spv22ResolveEpisodeHop(html, base, mediaType, season, episode, meta);
  if (exactEpisodeHop.length) return exactEpisodeHop.slice(0, 40);

  if (family === "dle-full-story") {
    const special = await _spv4FullStory(base, meta, mediaType, season, episode);
    if (special.length) return special;
  }
  if (family === "dle-playepisode-form") {
    const special = await _spv4PlayEpisode(base, html, meta, mediaType, season, episode);
    if (special.length) return special;
  }
  if (family === "slug-saga-inline-media") {
    const special = await _spv4Saga(base, html, episode);
    if (special.length) return special;
  }
  if (family === "dle-film-api") {
    const special = await _spv5DleFilmApi(base, html, meta, mediaType, season, episode);
    if (special.length) return special;
  }
  /* NIAKVIO_SIGNED_PLAYER_API_RUNTIME_V1 */
  if (family === "signed-player-api") {
    const signedPlayers = _spv4AttrUrls(html, base)
      .filter(_spv4SameProviderOrigin)
      .filter(url => {
        try {
          const parsed = new URL(url);
          if (!/\/player(?:[/?#.-]|$)/i.test(parsed.pathname)) return false;
          const id = _text(parsed.searchParams && parsed.searchParams.get("id")).trim();
          const key = _text(parsed.searchParams && (parsed.searchParams.get("k") || parsed.searchParams.get("key"))).trim();
          return !!id && !!key;
        } catch (_) { return false; }
      });
    if (signedPlayers.length) {
      const runtime = await _resolveRuntimeApi(
        signedPlayers.slice(0, 4),
        mediaType,
        meta && meta.tmdbId,
        season,
        episode
      );
      if (runtime.length) return runtime;
    }
  }

  let urls = _spv4AttrUrls(html, base);
  if (mediaType !== "movie" && season != null && episode != null) {
    const s = Math.max(1, Number(season) || 1);
    const e = Math.max(1, Number(episode) || 1);
    const patterns = [
      new RegExp("/saison[-_/]?0*" + s + "[^?#]*episode[-_/]?0*" + e + "(?:[./?#]|$)", "i"),
      new RegExp("/0*" + s + "-saison/0*" + e + "-episode(?:[./?#]|$)", "i"),
      new RegExp("/episode/[^?#/]*-(?:saison-)?0*" + s + "-episode-0*" + e + "(?:[./?#-]|$)", "i"),
      new RegExp("/[^?#/]*-(?:saison-)?0*" + s + "-episode-0*" + e + "(?:[./?#-]|$)", "i"),
      new RegExp("/episode[-_/]?0*" + e + "(?:[./?#]|$)", "i")
    ];
    const episodeLinks = urls.filter(url => patterns.some(pattern => pattern.test(url))).slice(0, 3);
    for (const episodeUrl of episodeLinks) {
      try {
        const epResponse = await _fetch(episodeUrl);
        const epHtml = await epResponse.text();
        urls = urls.concat(_spv4AttrUrls(epHtml, epResponse.url || episodeUrl));
      } catch (_) {}
    }
  }

  // DLE/legacy pages sometimes expose a numeric Sibnet id without a URL.
  const numeric = [];
  const sibRe = /(?:content_player_[^>]+>|videoid\s*[:=]\s*["']?)(\d{3,})/gi;
  let sm;
  while ((sm = sibRe.exec(html)) !== null) numeric.push("https://video.sibnet.ru/shell.php?videoid=" + sm[1]);
  urls = urls.concat(numeric);

  /* NIAKVIO_PROVIDER_DETAIL_STREAM_COVERAGE_V29 */
  const streams = [];
  const direct = _spv4DirectStreams(urls, base);
  if (direct.length) streams.push(...direct);
  const nested = await _spv4NestedStreams(urls, base);
  if (nested.length) streams.push(...nested);
  return _dedupeStreamRows(streams).slice(0, 40);
}
function _spv7ProviderSiteBases() {
  return _uniq([NIAKVIO_PROVIDER_MODEL.officialSite, NIAKVIO_PROVIDER_MODEL.knownSite])
    .map(_substituteDomain).filter(value => /^https?:/i.test(value));
}
function _spv7DleDetailLinks(html, base, meta) {
  const out = [];
  const text = _embeddedText(html);
  const re = /<a\b([^>]*)href=["']([^"']*(?:newsid=\d+|\/\d+[^"']*))['"]([^>]*)>([\s\S]*?)<\/a>/gi;
  let match;
  while ((match = re.exec(text)) !== null) {
    const label = _text(match[1]) + " " + _text(match[3]) + " " + _htmlVisibleText(match[4]);
    const score = _spv4TitleScore(label, meta);
    const url = _absolute(match[2], base);
    if (url && score >= 36 && _spv4SameProviderOrigin(url)) out.push({url:_substituteDomain(url), score});
    if (out.length >= 40) break;
  }
  return out.sort((a,b)=>b.score-a.score).map(row=>row.url).slice(0,40);
}
async function _spv7DleFindDetails(meta, mediaType, season, episode) {
  const out = [];
  for (const base of _spv7ProviderSiteBases().slice(0,2)) {
    try {
      const target = new URL("/engine/ajax/search.php", base).toString();
      const response = await _fetch(target, {
        method:"POST",
        headers:{"Content-Type":"application/x-www-form-urlencoded; charset=UTF-8","X-Requested-With":"XMLHttpRequest",Referer:base+"/"},
        body:"query="+encodeURIComponent(_text(meta && meta.title))+"&page=1"
      });
      out.push(..._spv7DleDetailLinks(await response.text(), response.url || target, meta));
    } catch (_) {}
    if (out.length) break;
  }
  if (out.length) return _uniq(out).slice(0,40);
  return _spv4FindDetails(meta, mediaType, season, episode, "dle-film-api");
}
async function _spv7DleTv(tmdbId, mediaType, season, episode) {
  if (mediaType === "movie" || tmdbId == null || episode == null) return [];
  const requestedSeason = _text(season).trim();
  const wantedSeason = requestedSeason !== "" && Number(requestedSeason) === 0 ? 0 : Math.max(1, Number(season) || 1);
  const wantedEpisode = String(Math.max(1, Number(episode) || 1));
  for (const base of _spv7ProviderSiteBases().slice(0,2)) {
    try {
      const seasonsUrl = new URL("/engine/ajax/get_seasons.php?serie_tag=s-"+encodeURIComponent(_text(tmdbId))+"&news_id=0", base).toString();
      const response = await _fetch(seasonsUrl, {headers:{Accept:"application/json,text/plain,*/*",Referer:base+"/"}});
      const raw = await response.text();
      let seasons = null; try { seasons = JSON.parse(raw); } catch (_) {}
      if (!Array.isArray(seasons) || !seasons.length) continue;
      let chosen = seasons.find(row => {
        const match = _text(row && row.title).match(/saison\s*(\d+)/i);
        return match && Number(match[1]) === wantedSeason;
      });
      if (!chosen && wantedSeason === 0) continue; // Never substitute saison 1 for specials.
      chosen = chosen || seasons[0];
      const seasonId = _text(chosen && chosen.id).trim();
      if (!seasonId) continue;
      const epsUrl = new URL("/data/eps_"+encodeURIComponent(seasonId)+".txt?v="+Math.floor(Date.now()/30000), base).toString();
      const epsResponse = await _fetch(epsUrl, {headers:{Accept:"application/json,text/plain,*/*",Referer:base+"/"}});
      const epsRaw = await epsResponse.text();
      let eps = null; try { eps = JSON.parse(epsRaw); } catch (_) {}
      if (!eps || typeof eps !== "object") continue;
      const rows = [];
      const seen = new Set();
      for (const lang of ["vf","vostfr","vo"]) {
        const bucket = eps[lang];
        const players = bucket && (bucket[wantedEpisode] || bucket[Number(wantedEpisode)]);
        if (!players || typeof players !== "object") continue;
        for (const [host, value] of Object.entries(players)) {
          const url = _text(value).trim();
          if (!/^https?:\/\//i.test(url) || seen.has(url)) continue;
          seen.add(url);
          rows.push({name:NIAKVIO_PROVIDER_MODEL.displayName,title:"["+lang.toUpperCase()+"] "+_text(host).toUpperCase(),url,language:lang,headers:{Referer:base+"/"}});
        }
      }
      if (rows.length) return rows.slice(0,40);
    } catch (_) {}
  }
  return [];
}
async function _spv4GetStreams(tmdbId, mediaType, season, episode) {
const family = _spv4Family();
const type = _text(mediaType || "movie").toLowerCase();
/* NIAKVIO_PROVIDER_BASE_API_RECIPE_FIRST_V8 */
/* NIAKVIO_PROVIDER_EXECUTION_AUTHORITY_V16 */
/* NIAKVIO_PROVIDER_CORRELATED_VALUE_AUTHORITY_V18_2 */
const hasProofValue = Array.isArray(NIAKVIO_PROVIDER_MODEL.providerValuePlan) && NIAKVIO_PROVIDER_MODEL.providerValuePlan.length > 0;
const hasProofRecipe = !!NIAKVIO_PROVIDER_MODEL.apiRecipe;
const hasProofSearch = Array.isArray(NIAKVIO_PROVIDER_MODEL.searchRequestPlan) && NIAKVIO_PROVIDER_MODEL.searchRequestPlan.length > 0;
const hasProofExternal = Array.isArray(NIAKVIO_PROVIDER_MODEL.externalIdentityPlan) && NIAKVIO_PROVIDER_MODEL.externalIdentityPlan.length > 0;
let proofMeta = null;
if (hasProofValue || hasProofRecipe || hasProofSearch) proofMeta = await _tmdb(tmdbId, type);
/* NIAKVIO_PROVIDER_RAW_TMDB_ROUTE_IDENTITY_V19 */
const rawTmdbRouteId = _text(tmdbId).replace(/^tmdb:/i, "").split(":")[0].trim();
if (hasProofRecipe && /^\d+$/.test(rawTmdbRouteId)) {
  if (!proofMeta) {
    proofMeta = {title:"", aliases:[], year:"", tmdbId:rawTmdbRouteId, imdbId:"", externalIds:{}};
  } else if (!_text(proofMeta.tmdbId)) {
    proofMeta = Object.assign({}, proofMeta, {tmdbId:rawTmdbRouteId});
  }
}
if (hasProofValue && proofMeta && proofMeta.title) {
  const valuePrimary = await _resolveProviderValuePlan(proofMeta, type, season, episode);
  if (Array.isArray(valuePrimary) && valuePrimary.length) return valuePrimary;
}
if (hasProofRecipe) {
  const typedRecipeNeedsTmdb = NIAKVIO_PROVIDER_MODEL.apiRecipe.recipeKind === "typed-resolver-api";
  if (typedRecipeNeedsTmdb && (!proofMeta || !_text(proofMeta.tmdbId))) {
    if (NIAKVIO_PROVIDER_MODEL.apiRecipe.allowGenericFallback !== true) return [];
  } else {
    const recipePrimary = await _resolveApiRecipe(proofMeta, type, season, episode);
    if (Array.isArray(recipePrimary) && recipePrimary.length) return recipePrimary;
    if (NIAKVIO_PROVIDER_MODEL.apiRecipe.allowGenericFallback !== true) {
      /* NIAKVIO_PROVIDER_PROOF_SIBLING_FALLBACK_V21
         Recipe strictness blocks generic guesses, not independent evidence-backed
         SearchRequestPlan/ExternalIdentityPlan authorities. Never browse arbitrary routes. */
      if (hasProofSearch && proofMeta && proofMeta.title) {
        const siblingSearch = await _resolveSearchRequestPlan(proofMeta, type, season, episode);
        if (Array.isArray(siblingSearch) && siblingSearch.length) return siblingSearch;
      }
      if (hasProofExternal && proofMeta && proofMeta.imdbId) {
        const siblingExternal = await _resolveExternalIdentityPlan(proofMeta, type, season, episode);
        if (Array.isArray(siblingExternal) && siblingExternal.length) return siblingExternal;
      }
      return [];
    }
  }
}
if (hasProofSearch && proofMeta && proofMeta.title) {
  const searchPrimary = await _resolveSearchRequestPlan(proofMeta, type, season, episode);
  if (Array.isArray(searchPrimary) && searchPrimary.length) return searchPrimary;
}
if (family === "stremio-json") {
const stremio = await _spv5Stremio(tmdbId, type, season, episode);
if (stremio.length) return stremio;
}
if (family && family !== "unknown") {
const meta = await _tmdb(tmdbId, type);
// Known source families execute their typed source plan before the generic
// fallback. This prevents broad catalogue/API guesses from spending the
// provider budget on category pages, dead aliases and placeholder routes.
if (meta && meta.title) {
if (family === "dle-film-api" && type !== "movie") {
const tv = await _spv7DleTv(tmdbId, type, season, episode);
if (tv.length) return tv;
}
const details = family === "dle-film-api"
? await _spv7DleFindDetails(meta, type, season, episode)
: await _spv4FindDetails(meta, type, season, episode, family);
const familyStreams = [];
for (const detail of details.slice(0, 8)) {
const streams = await _spv4ResolveDetail(detail, meta, type, season, episode, family);
if (streams.length) familyStreams.push(...streams);
if (_dedupeStreamRows(familyStreams).length >= 40) break;
}
if (familyStreams.length) return _dedupeStreamRows(familyStreams).slice(0, 40);
}
}
const primary = await getStreams(tmdbId, type, season, episode);
if (Array.isArray(primary) && primary.length) return primary;
return [];
}
module.exports = {
  getStreams: _spv4GetStreams,
  get __niakvioProviderBase(){ return NIAKVIO_PROVIDER_MODEL; }
};

/* STARTFIX:PROVIDER.SHUTTLETV.CONFIG.V1 */
/* FIXDATA:PROVIDER.SHUTTLETV.CONFIG.V1:eyJhcGlSZWNpcGUiOm51bGwsImF1dGhvcmluZyI6Im5pYWt2aW8tb3duZWQtdjMiLCJkaXNwbGF5TmFtZSI6IvCfk7ogU2h1dHRsZVRWIiwiZG9tYWluU3Vic3RpdHV0aW9ucyI6e30sImV4dGVybmFsSWRlbnRpdHlQbGFuIjpbXSwiZml4ZWRBcGkiOm51bGwsImlkZW50aXR5SW5wdXQiOnsibW9kZSI6ImNhdGFsb2dfc2VhcmNoIiwicmVxdWlyZWRGaWVsZHMiOlsidGl0bGUiLCJtZWRpYVR5cGUiXSwicmVxdWlyZXNUbWRiQmVmb3JlUnVuIjp0cnVlfSwia25vd25TaXRlIjoiaHR0cHM6Ly9zaHV0dGxldHYucGsiLCJtb2RlbFNjaGVtYVZlcnNpb24iOjQsIm9ic2VydmVkVXJscyI6WyJodHRwczovL3NodXR0bGV0di5wayJdLCJvZmZpY2lhbEFwaSI6bnVsbCwib2ZmaWNpYWxIdWIiOm51bGwsIm9mZmljaWFsU2l0ZSI6Imh0dHBzOi8vc2h1dHRsZXR2LnBrIiwib3JpZ2lucyI6WyJodHRwczovL3NodXR0bGV0di5wayJdLCJvdXRwdXRMYW5ndWFnZVJ1bGVzIjpbXSwib3V0cHV0VXJsSG9zdFJld3JpdGVzIjpbXSwicHJvb2ZEZXRhaWxCYXNlcyI6W10sInByb29mUHJvdGVjdGVkSG9zdHMiOltdLCJwcm9vZlNlYXJjaEJhc2VzIjpbXSwicHJvdmlkZXJJZCI6InNodXR0bGV0diIsInByb3ZpZGVyVmFsdWVQbGFuIjpbeyJwcm9vZk1vZGVsVmVyc2lvbiI6Niwic2VhcmNoQmFzZSI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkIiwic2VhcmNoUmVxdWVzdFNwZWMiOnsiaGVhZGVycyI6eyJBY2NlcHQiOiJ0ZXh0L2h0bWwsYXBwbGljYXRpb24veGh0bWwreG1sLGFwcGxpY2F0aW9uL2pzb24sKi8qIiwiVXNlci1BZ2VudCI6Ik1vemlsbGEvNS4wIChMaW51eDsgQW5kcm9pZCAxNDsgTnV2aW8pIEFwcGxlV2ViS2l0LzUzNy4zNiAoS0hUTUwsIGxpa2UgR2Vja28pIENocm9tZS8xMzEuMC4wLjAgTW9iaWxlIFNhZmFyaS81MzcuMzYifSwibWV0aG9kIjoiR0VUIn0sInNlYXJjaFJvdXRlIjoiL3JlY2hlcmNoZT9xPXtxdWVyeX0iLCJzZW1hbnRpY1R5cGVzIjpbIm1vdmllIl0sInNvdXJjZVJvbGUiOiJicmFpbi1hY2NlcHRlZC1wcm92aWRlci12YWx1ZS1jb3JyZWxhdGlvbiIsInN0ZXBzIjpbeyJiYXNlIjoiaHR0cHM6Ly9zaHV0dGxldHYuZ2QiLCJyZXF1ZXN0U3BlYyI6eyJoZWFkZXJzIjp7IkFjY2VwdCI6InRleHQvaHRtbCxhcHBsaWNhdGlvbi94aHRtbCt4bWwsYXBwbGljYXRpb24vanNvbiwqLyoiLCJBY2NlcHQtTGFuZ3VhZ2UiOiJmci1GUixmcjtxPTAuOSxlbjtxPTAuNSIsIk9yaWdpbiI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkIiwiUmVmZXJlciI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkLyIsIlVzZXItQWdlbnQiOiJNb3ppbGxhLzUuMCAoTGludXg7IEFuZHJvaWQgMTQ7IE51dmlvKSBBcHBsZVdlYktpdC81MzcuMzYgKEtIVE1MLCBsaWtlIEdlY2tvKSBDaHJvbWUvMTMxLjAuMC4wIE1vYmlsZSBTYWZhcmkvNTM3LjM2In0sIm1ldGhvZCI6IkdFVCJ9LCJyb2xlIjoicGxheWVyIiwicm91dGUiOiIvd2F0Y2gve21lZGlhVHlwZX0ve2lkfSJ9XX0seyJwcm9vZk1vZGVsVmVyc2lvbiI6Niwic2VhcmNoQmFzZSI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkIiwic2VhcmNoUmVxdWVzdFNwZWMiOnsiaGVhZGVycyI6eyJBY2NlcHQiOiJ0ZXh0L2h0bWwsYXBwbGljYXRpb24veGh0bWwreG1sLGFwcGxpY2F0aW9uL2pzb24sKi8qIiwiVXNlci1BZ2VudCI6Ik1vemlsbGEvNS4wIChMaW51eDsgQW5kcm9pZCAxNDsgTnV2aW8pIEFwcGxlV2ViS2l0LzUzNy4zNiAoS0hUTUwsIGxpa2UgR2Vja28pIENocm9tZS8xMzEuMC4wLjAgTW9iaWxlIFNhZmFyaS81MzcuMzYifSwibWV0aG9kIjoiR0VUIn0sInNlYXJjaFJvdXRlIjoiL3JlY2hlcmNoZT9xdWVyeT17cXVlcnl9Iiwic2VtYW50aWNUeXBlcyI6WyJtb3ZpZSJdLCJzb3VyY2VSb2xlIjoiYnJhaW4tYWNjZXB0ZWQtcHJvdmlkZXItdmFsdWUtY29ycmVsYXRpb24iLCJzdGVwcyI6W3siYmFzZSI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkIiwicmVxdWVzdFNwZWMiOnsiaGVhZGVycyI6eyJBY2NlcHQiOiJ0ZXh0L2h0bWwsYXBwbGljYXRpb24veGh0bWwreG1sLGFwcGxpY2F0aW9uL2pzb24sKi8qIiwiQWNjZXB0LUxhbmd1YWdlIjoiZnItRlIsZnI7cT0wLjksZW47cT0wLjUiLCJPcmlnaW4iOiJodHRwczovL3NodXR0bGV0di5nZCIsIlJlZmVyZXIiOiJodHRwczovL3NodXR0bGV0di5nZC8iLCJVc2VyLUFnZW50IjoiTW96aWxsYS81LjAgKExpbnV4OyBBbmRyb2lkIDE0OyBOdXZpbykgQXBwbGVXZWJLaXQvNTM3LjM2IChLSFRNTCwgbGlrZSBHZWNrbykgQ2hyb21lLzEzMS4wLjAuMCBNb2JpbGUgU2FmYXJpLzUzNy4zNiJ9LCJtZXRob2QiOiJHRVQifSwicm9sZSI6InBsYXllciIsInJvdXRlIjoiL3dhdGNoL3ttZWRpYVR5cGV9L3tpZH0ifV19LHsicHJvb2ZNb2RlbFZlcnNpb24iOjYsInNlYXJjaEJhc2UiOiJodHRwczovL3NodXR0bGV0di5nZCIsInNlYXJjaFJlcXVlc3RTcGVjIjp7ImhlYWRlcnMiOnsiQWNjZXB0IjoidGV4dC9odG1sLGFwcGxpY2F0aW9uL3hodG1sK3htbCxhcHBsaWNhdGlvbi9qc29uLCovKiIsIlVzZXItQWdlbnQiOiJNb3ppbGxhLzUuMCAoTGludXg7IEFuZHJvaWQgMTQ7IE51dmlvKSBBcHBsZVdlYktpdC81MzcuMzYgKEtIVE1MLCBsaWtlIEdlY2tvKSBDaHJvbWUvMTMxLjAuMC4wIE1vYmlsZSBTYWZhcmkvNTM3LjM2In0sIm1ldGhvZCI6IkdFVCJ9LCJzZWFyY2hSb3V0ZSI6Ii93YXRjaC97bWVkaWFUeXBlfS97dG1kYklkfSIsInNlbWFudGljVHlwZXMiOlsibW92aWUiXSwic291cmNlUm9sZSI6ImJyYWluLWFjY2VwdGVkLXByb3ZpZGVyLXZhbHVlLWNvcnJlbGF0aW9uIiwic3RlcHMiOlt7ImJhc2UiOiJodHRwczovL3NodXR0bGV0di5nZCIsInJlcXVlc3RTcGVjIjp7ImhlYWRlcnMiOnsiQWNjZXB0IjoidGV4dC9odG1sLGFwcGxpY2F0aW9uL3hodG1sK3htbCxhcHBsaWNhdGlvbi9qc29uLCovKiIsIkFjY2VwdC1MYW5ndWFnZSI6ImZyLUZSLGZyO3E9MC45LGVuO3E9MC41IiwiT3JpZ2luIjoiaHR0cHM6Ly9zaHV0dGxldHYuZ2QiLCJSZWZlcmVyIjoiaHR0cHM6Ly9zaHV0dGxldHYuZ2QvIiwiVXNlci1BZ2VudCI6Ik1vemlsbGEvNS4wIChMaW51eDsgQW5kcm9pZCAxNDsgTnV2aW8pIEFwcGxlV2ViS2l0LzUzNy4zNiAoS0hUTUwsIGxpa2UgR2Vja28pIENocm9tZS8xMzEuMC4wLjAgTW9iaWxlIFNhZmFyaS81MzcuMzYifSwibWV0aG9kIjoiR0VUIn0sInJvbGUiOiJwbGF5ZXIiLCJyb3V0ZSI6Ii93YXRjaC97bWVkaWFUeXBlfS97aWR9In1dfSx7InByb29mTW9kZWxWZXJzaW9uIjo2LCJzZWFyY2hCYXNlIjoiaHR0cHM6Ly9zaHV0dGxldHYuZ2QiLCJzZWFyY2hSZXF1ZXN0U3BlYyI6eyJoZWFkZXJzIjp7IkFjY2VwdCI6InRleHQvaHRtbCxhcHBsaWNhdGlvbi94aHRtbCt4bWwsYXBwbGljYXRpb24vanNvbiwqLyoiLCJVc2VyLUFnZW50IjoiTW96aWxsYS81LjAgKExpbnV4OyBBbmRyb2lkIDE0OyBOdXZpbykgQXBwbGVXZWJLaXQvNTM3LjM2IChLSFRNTCwgbGlrZSBHZWNrbykgQ2hyb21lLzEzMS4wLjAuMCBNb2JpbGUgU2FmYXJpLzUzNy4zNiJ9LCJtZXRob2QiOiJHRVQifSwic2VhcmNoUm91dGUiOiIvcmVjaGVyY2hlP3E9e3F1ZXJ5fSIsInNlbWFudGljVHlwZXMiOlsidHYiXSwic291cmNlUm9sZSI6ImJyYWluLWFjY2VwdGVkLXByb3ZpZGVyLXZhbHVlLWNvcnJlbGF0aW9uIiwic3RlcHMiOlt7ImJhc2UiOiJodHRwczovL3NodXR0bGV0di5nZCIsInJlcXVlc3RTcGVjIjp7ImhlYWRlcnMiOnsiQWNjZXB0IjoidGV4dC9odG1sLGFwcGxpY2F0aW9uL3hodG1sK3htbCxhcHBsaWNhdGlvbi9qc29uLCovKiIsIlVzZXItQWdlbnQiOiJNb3ppbGxhLzUuMCAoTGludXg7IEFuZHJvaWQgMTQ7IE51dmlvKSBBcHBsZVdlYktpdC81MzcuMzYgKEtIVE1MLCBsaWtlIEdlY2tvKSBDaHJvbWUvMTMxLjAuMC4wIE1vYmlsZSBTYWZhcmkvNTM3LjM2In0sIm1ldGhvZCI6IkdFVCJ9LCJyb2xlIjoiZGV0YWlsIiwicm91dGUiOiIve21lZGlhVHlwZX0ve2lkfSJ9XX0seyJwcm9vZk1vZGVsVmVyc2lvbiI6Niwic2VhcmNoQmFzZSI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkIiwic2VhcmNoUmVxdWVzdFNwZWMiOnsiaGVhZGVycyI6eyJBY2NlcHQiOiJ0ZXh0L2h0bWwsYXBwbGljYXRpb24veGh0bWwreG1sLGFwcGxpY2F0aW9uL2pzb24sKi8qIiwiVXNlci1BZ2VudCI6Ik1vemlsbGEvNS4wIChMaW51eDsgQW5kcm9pZCAxNDsgTnV2aW8pIEFwcGxlV2ViS2l0LzUzNy4zNiAoS0hUTUwsIGxpa2UgR2Vja28pIENocm9tZS8xMzEuMC4wLjAgTW9iaWxlIFNhZmFyaS81MzcuMzYifSwibWV0aG9kIjoiR0VUIn0sInNlYXJjaFJvdXRlIjoiL3ttZWRpYVR5cGV9L3t0bWRiSWR9Iiwic2VtYW50aWNUeXBlcyI6WyJ0diJdLCJzb3VyY2VSb2xlIjoiYnJhaW4tYWNjZXB0ZWQtcHJvdmlkZXItdmFsdWUtY29ycmVsYXRpb24iLCJzdGVwcyI6W3siYmFzZSI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkIiwicmVxdWVzdFNwZWMiOnsiaGVhZGVycyI6eyJBY2NlcHQiOiJ0ZXh0L2h0bWwsYXBwbGljYXRpb24veGh0bWwreG1sLGFwcGxpY2F0aW9uL2pzb24sKi8qIiwiVXNlci1BZ2VudCI6Ik1vemlsbGEvNS4wIChMaW51eDsgQW5kcm9pZCAxNDsgTnV2aW8pIEFwcGxlV2ViS2l0LzUzNy4zNiAoS0hUTUwsIGxpa2UgR2Vja28pIENocm9tZS8xMzEuMC4wLjAgTW9iaWxlIFNhZmFyaS81MzcuMzYifSwibWV0aG9kIjoiR0VUIn0sInJvbGUiOiJkZXRhaWwiLCJyb3V0ZSI6Ii97bWVkaWFUeXBlfS97aWR9In1dfSx7InByb29mTW9kZWxWZXJzaW9uIjo2LCJzZWFyY2hCYXNlIjoiaHR0cHM6Ly9zaHV0dGxldHYuZ2QiLCJzZWFyY2hSZXF1ZXN0U3BlYyI6eyJoZWFkZXJzIjp7IkFjY2VwdCI6InRleHQvaHRtbCxhcHBsaWNhdGlvbi94aHRtbCt4bWwsYXBwbGljYXRpb24vanNvbiwqLyoiLCJBY2NlcHQtTGFuZ3VhZ2UiOiJmci1GUixmcjtxPTAuOSxlbjtxPTAuNSIsIk9yaWdpbiI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkIiwiUmVmZXJlciI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkLyIsIlVzZXItQWdlbnQiOiJNb3ppbGxhLzUuMCAoTGludXg7IEFuZHJvaWQgMTQ7IE51dmlvKSBBcHBsZVdlYktpdC81MzcuMzYgKEtIVE1MLCBsaWtlIEdlY2tvKSBDaHJvbWUvMTMxLjAuMC4wIE1vYmlsZSBTYWZhcmkvNTM3LjM2In0sIm1ldGhvZCI6IkdFVCJ9LCJzZWFyY2hSb3V0ZSI6Ii97bWVkaWFUeXBlfS97dG1kYklkfSIsInNlbWFudGljVHlwZXMiOlsidHYiXSwic291cmNlUm9sZSI6ImJyYWluLWFjY2VwdGVkLXByb3ZpZGVyLXZhbHVlLWNvcnJlbGF0aW9uIiwic3RlcHMiOlt7ImJhc2UiOiJodHRwczovL3NodXR0bGV0di5nZCIsInJlcXVlc3RTcGVjIjp7ImhlYWRlcnMiOnsiQWNjZXB0IjoidGV4dC9odG1sLGFwcGxpY2F0aW9uL3hodG1sK3htbCxhcHBsaWNhdGlvbi9qc29uLCovKiIsIlVzZXItQWdlbnQiOiJNb3ppbGxhLzUuMCAoTGludXg7IEFuZHJvaWQgMTQ7IE51dmlvKSBBcHBsZVdlYktpdC81MzcuMzYgKEtIVE1MLCBsaWtlIEdlY2tvKSBDaHJvbWUvMTMxLjAuMC4wIE1vYmlsZSBTYWZhcmkvNTM3LjM2In0sIm1ldGhvZCI6IkdFVCJ9LCJyb2xlIjoiZGV0YWlsIiwicm91dGUiOiIve21lZGlhVHlwZX0ve2lkfSJ9XX0seyJwcm9vZk1vZGVsVmVyc2lvbiI6Niwic2VhcmNoQmFzZSI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkIiwic2VhcmNoUmVxdWVzdFNwZWMiOnsiaGVhZGVycyI6eyJBY2NlcHQiOiJ0ZXh0L2h0bWwsYXBwbGljYXRpb24veGh0bWwreG1sLGFwcGxpY2F0aW9uL2pzb24sKi8qIiwiUmVmZXJlciI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkLyIsIlVzZXItQWdlbnQiOiJNb3ppbGxhLzUuMCAoTGludXg7IEFuZHJvaWQgMTQ7IE51dmlvKSBBcHBsZVdlYktpdC81MzcuMzYgKEtIVE1MLCBsaWtlIEdlY2tvKSBDaHJvbWUvMTMxLjAuMC4wIE1vYmlsZSBTYWZhcmkvNTM3LjM2In0sIm1ldGhvZCI6IkdFVCJ9LCJzZWFyY2hSb3V0ZSI6Ii93YXRjaC97bWVkaWFUeXBlfS97dG1kYklkfSIsInNlbWFudGljVHlwZXMiOlsidHYiXSwic291cmNlUm9sZSI6ImJyYWluLWFjY2VwdGVkLXByb3ZpZGVyLXZhbHVlLWNvcnJlbGF0aW9uIiwic3RlcHMiOlt7ImJhc2UiOiJodHRwczovL3NodXR0bGV0di5nZCIsInJlcXVlc3RTcGVjIjp7ImhlYWRlcnMiOnsiQWNjZXB0IjoidGV4dC9odG1sLGFwcGxpY2F0aW9uL3hodG1sK3htbCxhcHBsaWNhdGlvbi9qc29uLCovKiIsIlVzZXItQWdlbnQiOiJNb3ppbGxhLzUuMCAoTGludXg7IEFuZHJvaWQgMTQ7IE51dmlvKSBBcHBsZVdlYktpdC81MzcuMzYgKEtIVE1MLCBsaWtlIEdlY2tvKSBDaHJvbWUvMTMxLjAuMC4wIE1vYmlsZSBTYWZhcmkvNTM3LjM2In0sIm1ldGhvZCI6IkdFVCJ9LCJyb2xlIjoiZGV0YWlsIiwicm91dGUiOiIve21lZGlhVHlwZX0ve2lkfSJ9XX0seyJwcm9vZk1vZGVsVmVyc2lvbiI6Niwic2VhcmNoQmFzZSI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkIiwic2VhcmNoUmVxdWVzdFNwZWMiOnsiaGVhZGVycyI6eyJBY2NlcHQiOiJ0ZXh0L2h0bWwsYXBwbGljYXRpb24veGh0bWwreG1sLGFwcGxpY2F0aW9uL2pzb24sKi8qIiwiVXNlci1BZ2VudCI6Ik1vemlsbGEvNS4wIChMaW51eDsgQW5kcm9pZCAxNDsgTnV2aW8pIEFwcGxlV2ViS2l0LzUzNy4zNiAoS0hUTUwsIGxpa2UgR2Vja28pIENocm9tZS8xMzEuMC4wLjAgTW9iaWxlIFNhZmFyaS81MzcuMzYifSwibWV0aG9kIjoiR0VUIn0sInNlYXJjaFJvdXRlIjoiL3JlY2hlcmNoZT9xdWVyeT17cXVlcnl9Iiwic2VtYW50aWNUeXBlcyI6WyJ0diJdLCJzb3VyY2VSb2xlIjoiYnJhaW4tYWNjZXB0ZWQtcHJvdmlkZXItdmFsdWUtY29ycmVsYXRpb24iLCJzdGVwcyI6W3siYmFzZSI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkIiwicmVxdWVzdFNwZWMiOnsiaGVhZGVycyI6eyJBY2NlcHQiOiJ0ZXh0L2h0bWwsYXBwbGljYXRpb24veGh0bWwreG1sLGFwcGxpY2F0aW9uL2pzb24sKi8qIiwiVXNlci1BZ2VudCI6Ik1vemlsbGEvNS4wIChMaW51eDsgQW5kcm9pZCAxNDsgTnV2aW8pIEFwcGxlV2ViS2l0LzUzNy4zNiAoS0hUTUwsIGxpa2UgR2Vja28pIENocm9tZS8xMzEuMC4wLjAgTW9iaWxlIFNhZmFyaS81MzcuMzYifSwibWV0aG9kIjoiR0VUIn0sInJvbGUiOiJkZXRhaWwiLCJyb3V0ZSI6Ii97bWVkaWFUeXBlfS97aWR9In1dfV0sInJlY29uc3RydWN0aW9uU3RhdGUiOiJsZWFybmluZy1jbGVhbi1zZWVkIiwicm91dGVQbGFuVmVyc2lvbiI6Mywicm91dGVQcm9vZlZlcnNpb24iOjUsInJvdXRlcyI6WyIvcmVjaGVyY2hlP3E9e3F1ZXJ5fSIsIi9yZWNoZXJjaGU_cXVlcnk9e3F1ZXJ5fSIsIi8_cz17cXVlcnl9IiwiL3NlYXJjaD9xPXtxdWVyeX0iLCIvaW5kZXgucGhwP2RvPXNlYXJjaCZzdWJhY3Rpb249c2VhcmNoJnN0b3J5PXtxdWVyeX0iLCIvd2F0Y2gvbW92aWUve3RtZGJJZH0iLCIvd2F0Y2gvdHYve3RtZGJJZH0ve3NlYXNvbn0ve2VwaXNvZGV9IiwiL3tzbHVnfSIsIi9maWxtL3tzbHVnfSIsIi9hbmltZS97c2x1Z30iLCIvZmlsbXMve3NsdWd9IiwiL3NlcmllL3tzbHVnfSIsIi9zZXJpZXMve3NsdWd9IiwiL3dhdGNoL3ttZWRpYVR5cGV9L3t0bWRiSWR9IiwiL3dhdGNoL3ttZWRpYVR5cGV9L3tiaW5kaW5nOmlkfSIsIi97bWVkaWFUeXBlfS97dG1kYklkfSIsIi93YXRjaC8iLCIve21lZGlhVHlwZX0ve2JpbmRpbmc6aWR9Il0sInJ1bnRpbWVEaXNjb3ZlcnkiOmZhbHNlLCJydW50aW1lUm9sZSI6InJlYWRlciIsInNlYXJjaFJlcXVlc3RQbGFuIjpbeyJiYXNlIjoiaHR0cHM6Ly9zaHV0dGxldHYuZ2QiLCJwcm9vZk1vZGVsVmVyc2lvbiI6NiwicmVxdWVzdFNwZWMiOnsiaGVhZGVycyI6eyJBY2NlcHQiOiJ0ZXh0L2h0bWwsYXBwbGljYXRpb24veGh0bWwreG1sLGFwcGxpY2F0aW9uL2pzb24sKi8qIiwiVXNlci1BZ2VudCI6Ik1vemlsbGEvNS4wIChMaW51eDsgQW5kcm9pZCAxNDsgTnV2aW8pIEFwcGxlV2ViS2l0LzUzNy4zNiAoS0hUTUwsIGxpa2UgR2Vja28pIENocm9tZS8xMzEuMC4wLjAgTW9iaWxlIFNhZmFyaS81MzcuMzYifSwibWV0aG9kIjoiR0VUIn0sInJvdXRlIjoiL3JlY2hlcmNoZT9xPXtxdWVyeX0iLCJzZW1hbnRpY1R5cGVzIjpbIm1vdmllIl0sInNvdXJjZVJvbGUiOiJicmFpbi1hY2NlcHRlZC1ydW50aW1lIn0seyJiYXNlIjoiaHR0cHM6Ly9zaHV0dGxldHYuZ2QiLCJwcm9vZk1vZGVsVmVyc2lvbiI6NiwicmVxdWVzdFNwZWMiOnsiaGVhZGVycyI6eyJBY2NlcHQiOiJ0ZXh0L2h0bWwsYXBwbGljYXRpb24veGh0bWwreG1sLGFwcGxpY2F0aW9uL2pzb24sKi8qIiwiVXNlci1BZ2VudCI6Ik1vemlsbGEvNS4wIChMaW51eDsgQW5kcm9pZCAxNDsgTnV2aW8pIEFwcGxlV2ViS2l0LzUzNy4zNiAoS0hUTUwsIGxpa2UgR2Vja28pIENocm9tZS8xMzEuMC4wLjAgTW9iaWxlIFNhZmFyaS81MzcuMzYifSwibWV0aG9kIjoiR0VUIn0sInJvdXRlIjoiL3JlY2hlcmNoZT9xdWVyeT17cXVlcnl9Iiwic2VtYW50aWNUeXBlcyI6WyJtb3ZpZSJdLCJzb3VyY2VSb2xlIjoiYnJhaW4tYWNjZXB0ZWQtcnVudGltZSJ9LHsiYmFzZSI6Imh0dHBzOi8vc2h1dHRsZXR2LmdkIiwicHJvb2ZNb2RlbFZlcnNpb24iOjYsInJlcXVlc3RTcGVjIjp7ImhlYWRlcnMiOnsiQWNjZXB0IjoidGV4dC9odG1sLGFwcGxpY2F0aW9uL3hodG1sK3htbCxhcHBsaWNhdGlvbi9qc29uLCovKiIsIlVzZXItQWdlbnQiOiJNb3ppbGxhLzUuMCAoTGludXg7IEFuZHJvaWQgMTQ7IE51dmlvKSBBcHBsZVdlYktpdC81MzcuMzYgKEtIVE1MLCBsaWtlIEdlY2tvKSBDaHJvbWUvMTMxLjAuMC4wIE1vYmlsZSBTYWZhcmkvNTM3LjM2In0sIm1ldGhvZCI6IkdFVCJ9LCJyb3V0ZSI6Ii93YXRjaC97bWVkaWFUeXBlfS97dG1kYklkfSIsInNlbWFudGljVHlwZXMiOlsibW92aWUiXSwic291cmNlUm9sZSI6ImJyYWluLWFjY2VwdGVkLXJ1bnRpbWUifSx7ImJhc2UiOiJodHRwczovL3NodXR0bGV0di5nZCIsInByb29mTW9kZWxWZXJzaW9uIjo2LCJyZXF1ZXN0U3BlYyI6eyJoZWFkZXJzIjp7IkFjY2VwdCI6InRleHQvaHRtbCxhcHBsaWNhdGlvbi94aHRtbCt4bWwsYXBwbGljYXRpb24vanNvbiwqLyoiLCJVc2VyLUFnZW50IjoiTW96aWxsYS81LjAgKExpbnV4OyBBbmRyb2lkIDE0OyBOdXZpbykgQXBwbGVXZWJLaXQvNTM3LjM2IChLSFRNTCwgbGlrZSBHZWNrbykgQ2hyb21lLzEzMS4wLjAuMCBNb2JpbGUgU2FmYXJpLzUzNy4zNiJ9LCJtZXRob2QiOiJHRVQifSwicm91dGUiOiIvcmVjaGVyY2hlP3E9e3F1ZXJ5fSIsInNlbWFudGljVHlwZXMiOlsidHYiXSwic291cmNlUm9sZSI6ImJyYWluLWFjY2VwdGVkLXJ1bnRpbWUifSx7ImJhc2UiOiJodHRwczovL3NodXR0bGV0di5nZCIsInByb29mTW9kZWxWZXJzaW9uIjo2LCJyZXF1ZXN0U3BlYyI6eyJoZWFkZXJzIjp7IkFjY2VwdCI6InRleHQvaHRtbCxhcHBsaWNhdGlvbi94aHRtbCt4bWwsYXBwbGljYXRpb24vanNvbiwqLyoiLCJVc2VyLUFnZW50IjoiTW96aWxsYS81LjAgKExpbnV4OyBBbmRyb2lkIDE0OyBOdXZpbykgQXBwbGVXZWJLaXQvNTM3LjM2IChLSFRNTCwgbGlrZSBHZWNrbykgQ2hyb21lLzEzMS4wLjAuMCBNb2JpbGUgU2FmYXJpLzUzNy4zNiJ9LCJtZXRob2QiOiJHRVQifSwicm91dGUiOiIve21lZGlhVHlwZX0ve3RtZGJJZH0iLCJzZW1hbnRpY1R5cGVzIjpbInR2Il0sInNvdXJjZVJvbGUiOiJicmFpbi1hY2NlcHRlZC1ydW50aW1lIn0seyJiYXNlIjoiaHR0cHM6Ly9zaHV0dGxldHYuZ2QiLCJwcm9vZk1vZGVsVmVyc2lvbiI6NiwicmVxdWVzdFNwZWMiOnsiaGVhZGVycyI6eyJBY2NlcHQiOiJ0ZXh0L2h0bWwsYXBwbGljYXRpb24veGh0bWwreG1sLGFwcGxpY2F0aW9uL2pzb24sKi8qIiwiQWNjZXB0LUxhbmd1YWdlIjoiZnItRlIsZnI7cT0wLjksZW47cT0wLjUiLCJPcmlnaW4iOiJodHRwczovL3NodXR0bGV0di5nZCIsIlJlZmVyZXIiOiJodHRwczovL3NodXR0bGV0di5nZC8iLCJVc2VyLUFnZW50IjoiTW96aWxsYS81LjAgKExpbnV4OyBBbmRyb2lkIDE0OyBOdXZpbykgQXBwbGVXZWJLaXQvNTM3LjM2IChLSFRNTCwgbGlrZSBHZWNrbykgQ2hyb21lLzEzMS4wLjAuMCBNb2JpbGUgU2FmYXJpLzUzNy4zNiJ9LCJtZXRob2QiOiJHRVQifSwicm91dGUiOiIve21lZGlhVHlwZX0ve3RtZGJJZH0iLCJzZW1hbnRpY1R5cGVzIjpbInR2Il0sInNvdXJjZVJvbGUiOiJicmFpbi1hY2NlcHRlZC1ydW50aW1lIn1dLCJzb3VyY2VSdW50aW1lRmFtaWx5IjoiY2F0YWxvZ3VlLWh0bWwtZW1iZWQiLCJzdHJhdGVneSI6Im1peGVkX2VtYmVkX3Jlc29sdmVyIiwic3RyaWN0SHRtbElkZW50aXR5IjpmYWxzZSwic3RyaWN0SWRlbnRpdHkiOmZhbHNlLCJzdXBwb3J0ZWRUeXBlcyI6WyJtb3ZpZSIsInR2IiwiYW5pbWUiXSwidXBzdHJlYW1Db2RlRW1iZWRkZWQiOmZhbHNlLCJ1cHN0cmVhbUNvZGVFeGVjdXRlZCI6ZmFsc2V9 */
const NIAKVIO_PROVIDER_MODEL = Object.freeze({"apiRecipe":null,"authoring":"niakvio-owned-v3","displayName":"📺 ShuttleTV","domainSubstitutions":{},"externalIdentityPlan":[],"fixedApi":null,"identityInput":{"mode":"catalog_search","requiredFields":["title","mediaType"],"requiresTmdbBeforeRun":true},"knownSite":"https://shuttletv.pk","modelSchemaVersion":4,"observedUrls":["https://shuttletv.pk"],"officialApi":null,"officialHub":null,"officialSite":"https://shuttletv.pk","origins":["https://shuttletv.pk"],"outputLanguageRules":[],"outputUrlHostRewrites":[],"proofDetailBases":[],"proofProtectedHosts":[],"proofSearchBases":[],"providerId":"shuttletv","providerValuePlan":[{"proofModelVersion":6,"searchBase":"https://shuttletv.gd","searchRequestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"searchRoute":"/recherche?q={query}","semanticTypes":["movie"],"sourceRole":"brain-accepted-provider-value-correlation","steps":[{"base":"https://shuttletv.gd","requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.5","Origin":"https://shuttletv.gd","Referer":"https://shuttletv.gd/","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"role":"player","route":"/watch/{mediaType}/{id}"}]},{"proofModelVersion":6,"searchBase":"https://shuttletv.gd","searchRequestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"searchRoute":"/recherche?query={query}","semanticTypes":["movie"],"sourceRole":"brain-accepted-provider-value-correlation","steps":[{"base":"https://shuttletv.gd","requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.5","Origin":"https://shuttletv.gd","Referer":"https://shuttletv.gd/","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"role":"player","route":"/watch/{mediaType}/{id}"}]},{"proofModelVersion":6,"searchBase":"https://shuttletv.gd","searchRequestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"searchRoute":"/watch/{mediaType}/{tmdbId}","semanticTypes":["movie"],"sourceRole":"brain-accepted-provider-value-correlation","steps":[{"base":"https://shuttletv.gd","requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.5","Origin":"https://shuttletv.gd","Referer":"https://shuttletv.gd/","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"role":"player","route":"/watch/{mediaType}/{id}"}]},{"proofModelVersion":6,"searchBase":"https://shuttletv.gd","searchRequestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"searchRoute":"/recherche?q={query}","semanticTypes":["tv"],"sourceRole":"brain-accepted-provider-value-correlation","steps":[{"base":"https://shuttletv.gd","requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"role":"detail","route":"/{mediaType}/{id}"}]},{"proofModelVersion":6,"searchBase":"https://shuttletv.gd","searchRequestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"searchRoute":"/{mediaType}/{tmdbId}","semanticTypes":["tv"],"sourceRole":"brain-accepted-provider-value-correlation","steps":[{"base":"https://shuttletv.gd","requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"role":"detail","route":"/{mediaType}/{id}"}]},{"proofModelVersion":6,"searchBase":"https://shuttletv.gd","searchRequestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.5","Origin":"https://shuttletv.gd","Referer":"https://shuttletv.gd/","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"searchRoute":"/{mediaType}/{tmdbId}","semanticTypes":["tv"],"sourceRole":"brain-accepted-provider-value-correlation","steps":[{"base":"https://shuttletv.gd","requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"role":"detail","route":"/{mediaType}/{id}"}]},{"proofModelVersion":6,"searchBase":"https://shuttletv.gd","searchRequestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","Referer":"https://shuttletv.gd/","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"searchRoute":"/watch/{mediaType}/{tmdbId}","semanticTypes":["tv"],"sourceRole":"brain-accepted-provider-value-correlation","steps":[{"base":"https://shuttletv.gd","requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"role":"detail","route":"/{mediaType}/{id}"}]},{"proofModelVersion":6,"searchBase":"https://shuttletv.gd","searchRequestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"searchRoute":"/recherche?query={query}","semanticTypes":["tv"],"sourceRole":"brain-accepted-provider-value-correlation","steps":[{"base":"https://shuttletv.gd","requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"role":"detail","route":"/{mediaType}/{id}"}]}],"reconstructionState":"learning-clean-seed","routePlanVersion":3,"routeProofVersion":5,"routes":["/recherche?q={query}","/recherche?query={query}","/?s={query}","/search?q={query}","/index.php?do=search&subaction=search&story={query}","/watch/movie/{tmdbId}","/watch/tv/{tmdbId}/{season}/{episode}","/{slug}","/film/{slug}","/anime/{slug}","/films/{slug}","/serie/{slug}","/series/{slug}","/watch/{mediaType}/{tmdbId}","/watch/{mediaType}/{binding:id}","/{mediaType}/{tmdbId}","/watch/","/{mediaType}/{binding:id}"],"runtimeDiscovery":false,"runtimeRole":"reader","searchRequestPlan":[{"base":"https://shuttletv.gd","proofModelVersion":6,"requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"route":"/recherche?q={query}","semanticTypes":["movie"],"sourceRole":"brain-accepted-runtime"},{"base":"https://shuttletv.gd","proofModelVersion":6,"requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"route":"/recherche?query={query}","semanticTypes":["movie"],"sourceRole":"brain-accepted-runtime"},{"base":"https://shuttletv.gd","proofModelVersion":6,"requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"route":"/watch/{mediaType}/{tmdbId}","semanticTypes":["movie"],"sourceRole":"brain-accepted-runtime"},{"base":"https://shuttletv.gd","proofModelVersion":6,"requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"route":"/recherche?q={query}","semanticTypes":["tv"],"sourceRole":"brain-accepted-runtime"},{"base":"https://shuttletv.gd","proofModelVersion":6,"requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"route":"/{mediaType}/{tmdbId}","semanticTypes":["tv"],"sourceRole":"brain-accepted-runtime"},{"base":"https://shuttletv.gd","proofModelVersion":6,"requestSpec":{"headers":{"Accept":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.5","Origin":"https://shuttletv.gd","Referer":"https://shuttletv.gd/","User-Agent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36"},"method":"GET"},"route":"/{mediaType}/{tmdbId}","semanticTypes":["tv"],"sourceRole":"brain-accepted-runtime"}],"sourceRuntimeFamily":"catalogue-html-embed","strategy":"mixed_embed_resolver","strictHtmlIdentity":false,"strictIdentity":false,"supportedTypes":["movie","tv","anime"],"upstreamCodeEmbedded":false,"upstreamCodeExecuted":false});
/* CLOSEFIX:PROVIDER.SHUTTLETV.CONFIG.V1 */
/* STARTFIX:PROVIDER.GENERIC.ACCEPTED_PROGRAM.RUNTIME.V1 */
/* FIXDATA:PROVIDER.GENERIC.ACCEPTED_PROGRAM.RUNTIME.V1:eyJnZW5lcmljUmV1c2FibGUiOnRydWUsImxlZ2FjeUV4ZWN1dGFibGVTZWVkIjpmYWxzZSwicnVudGltZUZhbWlseSI6ImJyYWluLWFjY2VwdGVkLWFkYXB0aXZlLXJ1bnRpbWUtdjEiLCJzb3VyY2UiOiJzdHJpY3QtYnJhaW4tYWNjZXB0ZWQtcnVudGltZS1wcm9ncmFtIiwidGVybWluYWxQcm9vZlJlcXVpcmVkIjp0cnVlLCJ1cHN0cmVhbUpzRXhlY3V0ZWQiOmZhbHNlfQ== */
/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:657cb4ea5853 */
;(function(g,c){"use strict";
var K=(g&&g.TMDB_API_KEY)?String(g.TMDB_API_KEY).trim():"";
var J={},C={},U={},P={},W={},BS={},BQ=0,__DL=0;
function s(v){return String(v==null?"":v).replace(/&amp;|&#038;/gi,"&").replace(/\\\//g,"/").trim()}
function n(v){try{return s(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim()}catch(_){return s(v).toLowerCase()}}
function slug(v){return n(v).replace(/\s+/g,"-")}
function abs(v,b){try{var u=new URL(s(v),b).toString();if(/\/home-v1(?:\?|$)/i.test(u)){var i=u.indexOf("?"),q=i>=0?u.slice(i+1):"";if(!/(?:^|&)to=[^&]+/i.test(q))return ""}return u}catch(_){return""}}
function origin(v){try{return new URL(v).origin}catch(_){return""}}
function inputUrl(v){try{return typeof v==="string"?v:s(v&&v.url||v)}catch(_){return""}}
function suffix2(h){var p=s(h).toLowerCase().split(".").filter(Boolean);return p.length>=2?p.slice(-2).join("."):p.join(".")}
function alphaStem(h){var p=s(h).toLowerCase().split(".").filter(Boolean);if(p.length>2)p=p.slice(0,-2);return p.join("").replace(/[^a-z]/g,"")}
function commonPrefix(a,b){var n=Math.min(a.length,b.length),i=0;while(i<n&&a[i]===b[i])i++;return i}
function endpointFamily(a,b){try{var ah=new URL(a).hostname.toLowerCase(),bh=new URL(b).hostname.toLowerCase(),as=suffix2(ah),bs=suffix2(bh);if(!as||as!==bs)return false;if(!/^(?:workers\.dev|pages\.dev|vercel\.app|onrender\.com|railway\.app|hf\.space)$/.test(as))return true;var ap=alphaStem(ah),bp=alphaStem(bh);return commonPrefix(ap,bp)>=6||(ap.length>=6&&bp.indexOf(ap)>=0)||(bp.length>=6&&ap.indexOf(bp)>=0)}catch(_){return false}}
function peerUrls(u){var out=[],seen={};try{var src=new URL(u);for(var i=0;i<c.endpointOrigins.length;i++){var o=s(c.endpointOrigins[i]);if(!o||o===src.origin||!endpointFamily(src.origin,o))continue;try{var target=new URL(o);target.pathname=src.pathname;target.search=src.search;target.hash=src.hash;var v=target.toString();if(!seen[v]){seen[v]=1;out.push(v)}}catch(_e){}}}catch(_e){}return out}
function bad(u){try{var x=new URL(u),h=x.hostname.toLowerCase(),p=x.pathname.toLowerCase();if(!/^https?:$/.test(x.protocol))return true;/* One shared URL boundary must protect every fallback, not only typed hosters. URL() canonicalizes numeric/hex IPv4. Block non-public literals and sensitive local suffixes before all media probes. */if(x.username||x.password||h.charAt(0)==="["||/(?:^localhost$|\.localhost$|\.local$|\.internal$|\.invalid$)/i.test(h))return true;var ip=h.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/);if(ip){var a=+ip[1],b=+ip[2],d=+ip[3];if(a===0||a===10||a===127||a>=224||a===169&&b===254||a===172&&b>=16&&b<=31||a===192&&(b===168||b===0&&d===0||b===0&&d===2)||a===100&&b>=64&&b<=127||a===198&&(b===18||b===19||b===51&&d===100)||a===203&&b===0&&d===113)return true}for(var i=0;i<c.blockedHosts.length;i++)if(h===c.blockedHosts[i]||h.endsWith("."+c.blockedHosts[i]))return true;for(var j=0;j<c.blockedPaths.length;j++)if(p.indexOf(c.blockedPaths[j])>=0)return true;return /(?:google-analytics|googletagmanager|cloudflareinsights|telegram\.org\/img|datatracker\.ietf\.org)/i.test(u)||/\.(?:js|css|woff2?|ttf|png|jpe?g|gif|svg)(?:[?#]|$)/i.test(p)}catch(_){return true}}
function mediaExt(u){var raw=s(u),path=raw;try{path=new URL(raw,c.baseUrl+"/").pathname||""}catch(_e){path=raw.split(/[?#]/,1)[0]}return /\.(?:m3u8?|mpd|mp4|m4v|mov|mkv|webm|ts|m2ts|mpeg|mpg|ogv)$/i.test(path)||/\/manifest\/?$/i.test(path)}
function mediaType(t){return /(?:application\/(?:vnd\.apple\.mpegurl|x-mpegurl|dash\+xml|mp4|x-matroska|ogg)|audio\/(?:mpegurl|x-mpegurl)|video\/)/i.test(s(t))}
function mediaBody(b){var v=s(b);return /^#EXTM3U/i.test(v)||/^<\?xml[\s\S]{0,300}<MPD[\s>]/i.test(v)||/^<MPD[\s>]/i.test(v)}
function mediaDisposition(d){return /filename\*?=(?:UTF-8''|["']?)[^;\r\n]*\.(?:m3u8?|mpd|mp4|m4v|mov|mkv|webm|ts|m2ts|mpeg|mpg|ogv)(?:["';\r\n]|$)/i.test(s(d))}
function binaryProof(bytes){if(!bytes||!bytes.length)return"";if(bytes.length>=8&&String.fromCharCode(bytes[4],bytes[5],bytes[6],bytes[7])==="ftyp")return"mp4-signature";if(bytes.length>=4&&bytes[0]===0x1a&&bytes[1]===0x45&&bytes[2]===0xdf&&bytes[3]===0xa3)return"ebml-signature";if(bytes.length>=4&&bytes[0]===0x4f&&bytes[1]===0x67&&bytes[2]===0x67&&bytes[3]===0x53)return"ogg-signature";var end=Math.min(bytes.length,16384),t="";for(var i=0;i<end;i++)t+=String.fromCharCode(bytes[i]);if(/^\s*#EXTM3U/i.test(t))return"hls-prefix";if(/^\s*(?:<\?xml[\s\S]{0,300})?<MPD[\s>]/i.test(t))return"dash-prefix";return""}
async function prefixBytes(r,a){if(r&&r.body&&typeof r.body.getReader==="function"){var reader=r.body.getReader(),chunks=[],total=0;try{while(total<16384){var row=await reader.read();if(!row||row.done)break;if(row.value&&row.value.length){chunks.push(row.value);total+=row.value.length}}}finally{try{await reader.cancel()}catch(_e){};try{a.abort()}catch(_e){}}var out=new Uint8Array(Math.min(total,16384)),off=0;for(var i=0;i<chunks.length&&off<out.length;i++){var chunk=chunks[i],take=Math.min(chunk.length,out.length-off);out.set(chunk.slice(0,take),off);off+=take}return out}var len=Number(r&&r.headers&&typeof r.headers.get==="function"?r.headers.get("content-length")||0:0);if(!len||len>65536||!r||typeof r.arrayBuffer!=="function")return new Uint8Array(0);var buf=await r.arrayBuffer();try{a.abort()}catch(_e){}return new Uint8Array(buf.slice(0,16384))}
function mediaProof(u,t,b,d){if(bad(u))return"";if(mediaExt(u))return"extension";if(mediaType(t))return"mime";if(mediaDisposition(d))return"disposition";if(mediaBody(b))return"body";return""}
function media(u,t,b,d){return !!mediaProof(u,t,b,d)}
function parseCookies(values){var out={};for(var i=0;i<values.length;i++){var line=s(values[i]),pair=line.split(";",1)[0],p=pair.indexOf("=");if(p>0)out[pair.slice(0,p).trim()]=pair.slice(p+1).trim()}return out}
function saveCookies(u,h){try{var o=origin(u),values=[];if(h&&typeof h.getSetCookie==="function")values=h.getSetCookie()||[];if(!values.length&&h&&typeof h.get==="function"){var one=h.get("set-cookie");if(one)values=[one]}var next=parseCookies(values),cur=J[o]||{};Object.keys(next).forEach(function(k){cur[k]=next[k]});J[o]=cur}catch(_){}}
function cookieHeader(u,ref){/* Referer is not cookie authority for another origin. Keep each session on its own response origin. */var bag=J[origin(u)]||{},parts=[];Object.keys(bag).forEach(function(k){parts.push(k+"="+bag[k])});return parts.join("; ")}
function hdr(ref,target){var h={Referer:ref,"Accept-Language":"fr-FR,fr;q=0.9,en;q=0.5","sec-ch-ua":"\"Chromium\";v=\"145\", \"Not-A.Brand\";v=\"24\"","sec-ch-ua-mobile":"?0","sec-ch-ua-platform":"\"Windows\""};if(c.userAgent)h["User-Agent"]=c.userAgent;try{h.Origin=new URL(ref).origin}catch(_){}var ck=cookieHeader(target||ref,ref);if(ck)h.Cookie=ck;return h}
function challengeKind(body,h){try{if(h&&typeof h.get==="function"&&s(h.get("cf-mitigated")).toLowerCase()==="challenge")return "cloudflare";var clipped=s(body).slice(0,50000);if(/<title[^>]*>[\s\S]{0,200}?(?:just a moment|checking your browser|verify you are human|attention required|security check)/i.test(clipped))return "cloudflare";if(/\bcf-chl-[a-z0-9_-]+\b|\bcf-browser-verification\b|id=["']challenge-form["']|\/cdn-cgi\/challenge-platform\//i.test(clipped))return "cloudflare";return ""}catch(_){return ""}}
async function warmOrigin(u){var o=origin(u);if(!o||W[o])return false;W[o]=1;try{var home=c.baseUrl&&origin(c.baseUrl)===o?c.baseUrl+"/":o+"/",headers=hdr(home,home);headers.Accept="text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8";headers["Upgrade-Insecure-Requests"]="1";headers["Sec-Fetch-Dest"]="document";headers["Sec-Fetch-Mode"]="navigate";headers["Sec-Fetch-Site"]="none";headers["Sec-Fetch-User"]="?1";var r=await g.fetch(home,{redirect:"follow",headers:headers});if(r&&r.ok){var before=cookieHeader(home,home);saveCookies(r.url||home,r.headers);var after=cookieHeader(home,home);if(after)return true}}catch(_){}return false}
function quickCheck(body){var t=s(body);return /__hvtok=1/i.test(t)&&(/(?:Quick check|Checking your browser|hv2=1|location\.pathname\s*\+\s*"\?__hvtok=1")/i.test(t))}
function decodeEscapedUrl(v){return s(v).split(String.fromCharCode(92)+"/").join("/").replace(/&amp;/gi,"&").replace(/\\u0026/gi,"&").replace(/\\u003d/gi,"=")}
function documentRedirect(body,page){try{var source=s(body).slice(0,12000);if(!source||source.length>11999)return "";var next="",meta=source.match(/<meta[^>]+http-equiv=["']?refresh["']?[^>]+content=["'][^"']*?url=([^"']+)["']/i);if(meta)next=decodeEscapedUrl(meta[1]);if(!next){var loc=source.match(/(?:window\.)?location\.(?:replace|assign)\s*\(\s*["']([^"']+)["']\s*\)/i)||source.match(/(?:window\.)?location(?:\.href)?\s*=\s*["']([^"']+)["']/i);if(loc)next=decodeEscapedUrl(loc[1])}if(!next)return "";var u=abs(next,page);if(!u||bad(u)||u===s(page))return "";return u}catch(_){return ""}}
function sha256First32(str){var K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2],H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];function rotr(x,n){return (x>>>n)|(x<<(32-n))}var bytes=[],len=str.length;for(var i=0;i<len;i++)bytes.push(str.charCodeAt(i)&255);var bitLen=len*8;bytes.push(128);while(bytes.length%64!==56)bytes.push(0);bytes.push(0,0,0,0);bytes.push((bitLen>>>24)&255,(bitLen>>>16)&255,(bitLen>>>8)&255,bitLen&255);var W=new Array(64);for(var off=0;off<bytes.length;off+=64){for(var i=0;i<16;i++){var j=off+i*4;W[i]=((bytes[j]<<24)|(bytes[j+1]<<16)|(bytes[j+2]<<8)|bytes[j+3])|0}for(i=16;i<64;i++){var s0=rotr(W[i-15],7)^rotr(W[i-15],18)^(W[i-15]>>>3),s1=rotr(W[i-2],17)^rotr(W[i-2],19)^(W[i-2]>>>10);W[i]=(W[i-16]+s0+W[i-7]+s1)|0}var a=H[0],b=H[1],c=H[2],d=H[3],e=H[4],f=H[5],g=H[6],h=H[7];for(i=0;i<64;i++){var S1=rotr(e,6)^rotr(e,11)^rotr(e,25),ch=(e&f)^(~e&g),t1=(h+S1+ch+K[i]+W[i])|0,S0=rotr(a,2)^rotr(a,13)^rotr(a,22),maj=(a&b)^(a&c)^(b&c),t2=(S0+maj)|0;h=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a;a=(t1+t2)|0}H[0]=(H[0]+a)|0;H[1]=(H[1]+b)|0;H[2]=(H[2]+c)|0;H[3]=(H[3]+d)|0;H[4]=(H[4]+e)|0;H[5]=(H[5]+f)|0;H[6]=(H[6]+g)|0;H[7]=(H[7]+h)|0}return H[0]>>>0}
async function solveQuickCheck(u){try{var o=origin(u);if(!o)return false;var path=new URL(u).pathname||"/",bag=J[o]||(J[o]={});bag.hv="1";bag.hv2="1";var ep=o+path+"?__hvtok=1";function rnd(){return Math.random().toString(36).slice(2)+Math.random().toString(36).slice(2)}for(var round=0;round<3;round++){var h=hdr(ep,ep);h.Accept="application/json,text/plain,*/*";var r=await g.fetch(ep+"&s=1&r=0&z="+rnd(),{redirect:"follow",headers:h});if(!r||!r.ok)return false;saveCookies(r.url||ep,r.headers);var j=null;try{j=await r.json()}catch(_e){return false}if(!j||typeof j!=="object")return false;if(j.stop){await wait(Math.min(3000,Math.max(200,Number(j.wait)||600)));continue}var seed=s(j.seed),bits=Number(j.bits)||0;if(!seed||seed.length>256||bits<=0||bits>24)return false;var target=Math.pow(2,32-bits),max=Math.min(4000000,Math.max(50000,target*6)),n=0;for(n=1;n<=max;n++){if(sha256First32(seed+":"+n)<target)break}if(n>max)return false;var h2=hdr(ep,ep);h2.Accept="*/*";var r2=await g.fetch(ep+"&seed="+encodeURIComponent(seed)+"&n="+n+"&r=0&z="+rnd(),{redirect:"follow",headers:h2});if(!r2||!r2.ok)return false;saveCookies(r2.url||ep,r2.headers);var t=await r2.text();return /^[0-9a-f]{32}/i.test(s(t))}return false}catch(_e){return false}}
function wait(ms){return new Promise(function(resolve){setTimeout(resolve,ms)})}
function opaqueProbeCandidate(u,ref){if(mediaExt(u))return false;try{var x=new URL(u),p=(x.pathname+x.search).toLowerCase();if(/(?:\/|^)(?:api|ajax|sources?|episodes?|servers?|links?|load)(?:[\/?#._-]|$)/i.test(p))return false;if(/(?:embed|player|watch|\/e\/|\/v\/)/i.test(p))return false;var ro=ref?origin(ref):"";return (!!ro&&x.origin!==ro)||/(?:media|video|stream|file|download|token|cdn|hls|manifest)/i.test(p)}catch(_){return false}}
async function probeOpaque(u,ref){var left=__DL?Math.max(0,__DL-Date.now()):c.timeoutMs;if(left<=0)return null;var a=typeof AbortController!=="undefined"?new AbortController():{signal:void 0,abort:function(){}},timer=setTimeout(function(){try{a.abort()}catch(_e){}},Math.min(c.timeoutMs,left));try{var headers=Object.assign({Accept:"application/vnd.apple.mpegurl,application/dash+xml,video/*,application/octet-stream,*/*;q=0.5",Range:"bytes=0-16383"},ref?hdr(ref,u):{}),r=await g.fetch(u,{method:"GET",redirect:"follow",headers:headers,signal:a.signal});if(!r||!r.ok)return null;saveCookies(r.url||u,r.headers);var finalUrl=s(r.url||u),type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",disposition=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-disposition")):"",proof=mediaProof(finalUrl,type,"",disposition);if(proof==="extension"){if(mediaType(type))proof="mime";else if(mediaDisposition(disposition))proof="disposition"}if(proof&&proof!=="extension")return{url:finalUrl,proof:proof};if(/(?:text\/html|application\/(?:json|javascript|xml)|text\/(?:xml|javascript))/i.test(type))return null;var bytes=await prefixBytes(r,a),binary=binaryProof(bytes);if(binary)return{url:finalUrl,proof:binary};if(/application\/(?:octet-stream|binary)/i.test(type)){U[u]=true;U[finalUrl]=true}return null}catch(_){return null}finally{clearTimeout(timer);try{a.abort()}catch(_e){}}}
async function req(u,json,ref,attempt){attempt=attempt||0;var key=(json?"j":"t")+"|"+u+"|"+s(ref);/* A cached anonymous response is not authoritative after a session cookie appears. */if(C[key]&&!cookieHeader(u,ref))return C[key];var left=__DL?Math.max(0,__DL-Date.now()):c.timeoutMs;if(left<=0)return null;var a=new AbortController(),t=setTimeout(function(){a.abort()},Math.min(c.timeoutMs,left)),headers=Object.assign({Accept:json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,application/vnd.apple.mpegurl,application/dash+xml,video/*,application/octet-stream,*/*"},ref?hdr(ref,u):{});if(!json){try{var same=origin(u)===origin(ref||c.baseUrl);headers["Sec-Fetch-Dest"]="document";headers["Sec-Fetch-Mode"]="navigate";headers["Sec-Fetch-Site"]=same?"same-origin":"cross-site";headers["Sec-Fetch-User"]="?1";headers["Upgrade-Insecure-Requests"]="1"}catch(_){}}var r=null;try{try{r=await g.fetch(u,{redirect:"follow",headers:headers,signal:a.signal})}catch(e){if(headers.Cookie){delete headers.Cookie;r=await g.fetch(u,{redirect:"follow",headers:headers,signal:a.signal})}else throw e}if(!r)return null;saveCookies(r.url||u,r.headers);if(r.status===429&&attempt<1){clearTimeout(t);var ra=Number((r.headers&&typeof r.headers.get==="function"?r.headers.get("retry-after"):"")||0);var raMs=Math.max(1000,Math.min(30000,ra>0?ra*1000:2500));if(__DL&&Date.now()+raMs>=__DL)return null;await wait(raMs+Math.floor(Math.random()*1200));return req(u,json,ref,attempt+1)}if(!r.ok&&r.status===404&&headers["Sec-Fetch-Dest"]==="document"){delete headers["Sec-Fetch-Dest"];delete headers["Sec-Fetch-Mode"];delete headers["Sec-Fetch-Site"];delete headers["Sec-Fetch-User"];delete headers["Upgrade-Insecure-Requests"];clearTimeout(t);var left404=__DL?Math.max(1,__DL-Date.now()):c.timeoutMs;if(left404<=1)return null;t=setTimeout(function(){a.abort()},Math.min(c.timeoutMs,left404));r=await g.fetch(u,{redirect:"follow",headers:headers,signal:a.signal});if(!r)return null;saveCookies(r.url||u,r.headers)}if(!r.ok){var ch=r.headers&&typeof r.headers.get==="function"&&s(r.headers.get("cf-mitigated")).toLowerCase()==="challenge";if((ch||r.status===403||r.status===503)&&attempt<4){clearTimeout(t);if(await warmOrigin(u))return req(u,json,ref,attempt+1)}return null}var finalUrl=s(r.url||u),type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",disposition=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-disposition")):"",contentRange=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-range")):"",body=null,proof=mediaProof(finalUrl,type,"",disposition);if(proof==="extension"){if(mediaType(type))proof="mime";else if(mediaDisposition(disposition))proof="disposition";else proof=""}if(json){body=await r.json()}else if(proof){body=""}else if((Number(r.status)===206||contentRange)&&!/(?:text\/|application\/(?:json|javascript|xml))/i.test(type)){proof="range";body=""}else if(/application\/(?:octet-stream|binary)/i.test(type)){var bytes=await prefixBytes(r,a),binary=binaryProof(bytes);if(binary){proof=binary;body=""}else{U[u]=true;U[finalUrl]=true;body=""}}else{body=await r.text()}var result={body:body,url:finalUrl,type:type,disposition:disposition,contentRange:contentRange,status:r.status,proof:proof};if(!json){var challenged=challengeKind(body,r.headers);if(challenged){if(attempt<4){clearTimeout(t);if(await warmOrigin(u))return req(u,json,ref,attempt+1)}return null}if(quickCheck(body)){if(attempt<4&&await solveQuickCheck(finalUrl||u)){clearTimeout(t);return req(finalUrl||u,json,ref,attempt+1)}return null}if(body&&body.length<12000){var nav=documentRedirect(body,finalUrl||u);if(nav&&attempt<4){clearTimeout(t);return req(nav,json,finalUrl||u,attempt+1)}}}/* Do not cache session-scoped bodies under the anonymous request key. */if(!cookieHeader(u,ref))C[key]=result;return result}catch(_){return null}finally{clearTimeout(t)}}
function args(a){var q=a[0]&&typeof a[0]==="object"?Object.assign({},a[0]):{tmdbId:a[0],mediaType:a[1],season:a[2],episode:a[3],settings:a[4]||{}};q.tmdbId=s(q.tmdbId||q.id);q.mediaType=s(q.mediaType||q.type||"movie").toLowerCase();return q}
async function meta(q){var title=s(q.title||q.name||q.label),year=Number(q.year)||0,aliases=[],b=null,k=(q.mediaType==="tv"||q.mediaType==="anime")?"tv":"movie";function add(v){v=s(v).replace(/\s*\(\d{4}\)\s*$/,"");if(!v)return;var key=n(v);for(var ai=0;ai<aliases.length;ai++)if(n(aliases[ai])===key)return;aliases.push(v)}function project(r){if(r&&r.state==="ok"&&r.metadata&&typeof r.metadata==="object")return r.metadata;if(r&&r.metadata&&typeof r.metadata==="object")return r.metadata;return r&&typeof r==="object"?r:null}function applyMeta(m){if(!m||typeof m!=="object")return;title=title||s(m.title||m.name);year=Number(s(m.release_date||m.first_air_date).slice(0,4))||year;add(title);add(m.title);add(m.name);add(m.original_title);add(m.original_name);var alt=m.alternative_titles&&(m.alternative_titles.titles||m.alternative_titles.results)||[];for(var i=0;i<alt.length&&aliases.length<12;i++)add(alt[i]&&(alt[i].title||alt[i].name));var imdb=s(m.external_ids&&m.external_ids.imdb_id||m.imdb_id);if(imdb&&!q.imdbId)q.imdbId=imdb}add(title);if(q.tmdbId){if(!b){try{if(q.tmdbMetadata)b=project(q.tmdbMetadata);else if(q.metadata)b=project(q.metadata)}catch(_e){}}if(!b){try{var ctx=g.__nuvioMediaContext;if(ctx&&ctx.tmdbMetadata&&(!ctx.tmdbId||String(ctx.tmdbId)===String(q.tmdbId)))b=project(ctx.tmdbMetadata)}catch(_e){}}if(!b){try{var cache=g.__nuvioTmdbMetadataCacheV1,raw=cache&&(cache[k+":"+q.tmdbId]||cache[k+":"+q.tmdbId+":fr-FR"]);if(raw&&typeof raw.then==="function")raw=await raw;b=project(raw)}catch(_e){}}if(!b){try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function")b=project(await getter({tmdbId:String(q.tmdbId),mediaType:k,tmdbNamespace:k,season:q.season,episode:q.episode}))}catch(_e){}}if(b)applyMeta(b)}title=s(title).replace(/\s*\(\d{4}\)\s*$/,"");add(title);return{title:title,year:year,aliases:aliases.slice(0,12)}}
function jsLiteral(raw){raw=s(raw);if(raw.length<2)return"";var q=raw[0];if((q!=='"'&&q!=="'")||raw[raw.length-1]!==q)return"";var body=raw.slice(1,-1);return body.replace(/\\u([0-9a-f]{4})/gi,function(_m,h){return String.fromCharCode(parseInt(h,16))}).replace(/\\x([0-9a-f]{2})/gi,function(_m,h){return String.fromCharCode(parseInt(h,16))}).replace(/\\(["'\\\/bfnrt])/g,function(_m,ch){return ch==="b"?"\b":ch==="f"?"\f":ch==="n"?"\n":ch==="r"?"\r":ch==="t"?"\t":ch})}
function jsStaticUnwrap(expr){var value=s(expr).trim();for(var pass=0;pass<3;pass++){if(value[0]!=="("||value[value.length-1]!==")")break;var depth=0,quote="",escaped=false,whole=true;for(var i=0;i<value.length;i++){var ch=value[i];if(escaped){escaped=false;continue}if(quote){if(ch==="\\"){escaped=true;continue}if(ch===quote)quote="";continue}if(ch==="\""||ch==="'"||ch==="\`"){quote=ch;continue}if(ch==="(")depth++;else if(ch===")"){depth--;if(depth===0&&i<value.length-1){whole=false;break}if(depth<0){whole=false;break}}}if(!whole||depth!==0)break;value=value.slice(1,-1).trim()}return value}
function staticExpr(expr,vars){expr=jsStaticUnwrap(expr);if(!expr||expr.length>800)return"";if(c.newStrategyId==="player_response_continuation_v1"){var joined=jsLiteralArrayJoin(expr,vars);if(joined)return joined}var token=/\s*(?:(["'])(?:\\.|(?!\1)[^\\])*\1|[A-Za-z_$][A-Za-z0-9_$]*)\s*/gy,out="",pos=0,count=0;while(pos<expr.length&&count<16){token.lastIndex=pos;var m=token.exec(expr);if(!m||m.index!==pos)return"";var raw=m[0].trim(),value="";if(raw[0]==='"'||raw[0]==="'")value=jsLiteral(raw);else if(Object.prototype.hasOwnProperty.call(vars,raw))value=s(vars[raw]);else return"";out+=value;if(out.length>1600)return"";pos=token.lastIndex;while(pos<expr.length&&/\s/.test(expr[pos]))pos++;if(pos>=expr.length)break;if(expr[pos]!=="+")return"";pos++;count++}return pos>=expr.length?out:""}
function deterministicJsUrls(text,base){var t=s(text),vars={},out=[],seen={};function add(v){v=s(v);if(!v||v.length>1600)return;var u=abs(v,base);if(!u||bad(u)||seen[u])return;if(!/^(?:https?:\/\/|\/)/i.test(v)&&!/(?:embed|player|watch|stream|source|server|playlist|manifest|media|video|\.m3u8|\.mpd|\.mp4)/i.test(v))return;seen[u]=1;out.push(u)}var decl=/(?:^|[;{}>])\s*(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*([^;\n]{1,800})/g;for(var pass=0;pass<4;pass++){decl.lastIndex=0;var changed=false,m;while((m=decl.exec(t))!==null&&Object.keys(vars).length<96){var value=staticExpr(m[2],vars);if(value&&vars[m[1]]!==value){vars[m[1]]=value;changed=true}}if(!changed)break}Object.keys(vars).forEach(function(k){if(/(?:url|src|file|source|stream|hls|dash|media|video|player|embed|endpoint|api|manifest|playlist)/i.test(k))add(vars[k])});var assign=/["']?(?:file|source|sources?|url|src|stream|hls|dash|media|video|playlist|manifest|endpoint|embedUrl|embed_url|contentUrl|content_url|apiUrl|api_url|ajaxUrl|ajax_url)["']?\s*[:=]\s*([^,;\n}]{1,800})/gi,m;while((m=assign.exec(t))!==null)add(staticExpr(m[1],vars));var tick=String.fromCharCode(96),tpl=new RegExp(tick+"([^"+tick+"$]{1,1600})"+tick,"g");while((m=tpl.exec(t))!==null)add(m[1]);var atobRe=/\batob\s*\(\s*(["'])([A-Za-z0-9+/]{8,}={0,2})\1\s*\)/gi;while((m=atobRe.exec(t))!==null){try{if(g&&typeof g.atob==="function")add(g.atob(m[2]))}catch(_e){}}return out}
function unpackPackedPlayer(code){var source=s(code);if(source.indexOf("p,a,c,k,e,d")<0)return source;try{function blocks(input){var out=[],pos=0;while(true){var start=input.indexOf("eval(function(p,a,c,k,e,d)",pos);if(start<0)break;var depth=0,single=false,double=false,escaped=false,i=start;for(;i<input.length;i++){var ch=input[i];if(escaped){escaped=false;continue}if(ch==="\\"){escaped=true;continue}if(!double&&ch==="'")single=!single;else if(!single&&ch==='"')double=!double;if(single||double)continue;if(ch==="(")depth++;else if(ch===")"){depth--;if(depth===0){i++;break}}}if(i>start)out.push(input.slice(start,i));pos=Math.max(i,start+1);if(out.length>=8)break}return out}function decodeString(src,start){var quote=src[start];if(quote!=="'"&&quote!=='"')return null;var out="",escaped=false,i=start+1;for(;i<src.length;i++){var ch=src[i];if(escaped){if(ch==="n")out+="\n";else if(ch==="r")out+="\r";else if(ch==="t")out+="\t";else out+=ch;escaped=false;continue}if(ch==="\\"){escaped=true;continue}if(ch===quote)return{value:out,end:i+1};out+=ch;if(out.length>262144)return null}return null}function ws(src,i){while(i<src.length&&/\s/.test(src[i]))i++;return i}function integer(src,i){i=ws(src,i);var m=src.slice(i).match(/^\d+/);return m?{value:parseInt(m[0],10),end:i+m[0].length}:null}function decodeBlock(block){var call=block.indexOf("}(");if(call<0)return null;var i=ws(block,call+2),payload=decodeString(block,i);if(!payload)return null;i=ws(block,payload.end);if(block[i]!==",")return null;var radixRow=integer(block,i+1);if(!radixRow||radixRow.value<2||radixRow.value>62)return null;var radix=radixRow.value;i=ws(block,radixRow.end);if(block[i]!==",")return null;var countRow=integer(block,i+1);if(!countRow||countRow.value>10000)return null;var count=countRow.value;i=ws(block,countRow.end);if(block[i]!==",")return null;var wordsRow=decodeString(block,ws(block,i+1));if(!wordsRow||!/^\s*\.split\(\s*['"]\|['"]\s*\)/.test(block.slice(wordsRow.end,wordsRow.end+32)))return null;var words=wordsRow.value.split("|").slice(0,10000);function key(value){return(value<radix?"":key(parseInt(value/radix,10)))+((value=value%radix)>35?String.fromCharCode(value+29):value.toString(36))}var dictionary={};while(count-->0)dictionary[key(count)]=words[count]||key(count);return payload.value.replace(/\b\w+\b/g,function(word){return dictionary[word]||word})}var result=source,bs=blocks(source);for(var bi=0;bi<bs.length;bi++){var decoded=decodeBlock(bs[bi]);if(decoded)result=result.replace(bs[bi],decoded)}return result}catch(_e){return source}}
function jsCallArgs(source,open){if(source[open]!=="(")return[];var out=[],start=open+1,round=0,curly=0,square=0,quote="",escaped=false;for(var i=open;i<source.length&&i-open<12000;i++){var ch=source[i];if(escaped){escaped=false;continue}if(quote){if(ch==="\\"){escaped=true;continue}if(ch===quote)quote="";continue}if(ch==="\""||ch==="'"){quote=ch;continue}if(ch==="(")round++;else if(ch===")")round--;else if(ch==="{")curly++;else if(ch==="}")curly--;else if(ch==="[")square++;else if(ch==="]")square--;if(ch===","&&round===1&&curly===0&&square===0){out.push(source.slice(start,i).trim());start=i+1;continue}if(ch===")"&&round===0){out.push(source.slice(start,i).trim());return out.filter(function(v){return!!v})}}return[]}
function jsObjectParts(expr){expr=s(expr).trim();if(expr[0]!=="{"||expr[expr.length-1]!=="}")return{};var raw=expr.slice(1,-1),parts=[],start=0,round=0,curly=0,square=0,quote="",escaped=false;for(var i=0;i<raw.length;i++){var ch=raw[i];if(escaped){escaped=false;continue}if(quote){if(ch==="\\"){escaped=true;continue}if(ch===quote)quote="";continue}if(ch==="\""||ch==="'"){quote=ch;continue}if(ch==="(")round++;else if(ch===")")round--;else if(ch==="{")curly++;else if(ch==="}")curly--;else if(ch==="[")square++;else if(ch==="]")square--;if(ch===","&&round===0&&curly===0&&square===0){parts.push(raw.slice(start,i));start=i+1}}parts.push(raw.slice(start));var out={};for(var p=0;p<parts.length&&p<32;p++){var part=parts[p],colon=-1,qr="",esc=false,r=0,cx=0,sq=0;for(var j=0;j<part.length;j++){var cc=part[j];if(esc){esc=false;continue}if(qr){if(cc==="\\"){esc=true;continue}if(cc===qr)qr="";continue}if(cc==="\""||cc==="'"){qr=cc;continue}if(cc==="(")r++;else if(cc===")")r--;else if(cc==="{")cx++;else if(cc==="}")cx--;else if(cc==="[")sq++;else if(cc==="]")sq--;else if(cc===":"&&r===0&&cx===0&&sq===0){colon=j;break}}if(colon<1)continue;var key=s(part.slice(0,colon)).trim().replace(/^["']|["']$/g,"");if(!/^[A-Za-z_$][A-Za-z0-9_$-]{0,63}$/.test(key))continue;out[key]=part.slice(colon+1).trim()}return out}
function jsStaticDeclarationRows(text){var out=[],re=/(?:^|[;{}>])\s*(?:const|let|var)\s+([^;\n]{1,4000})/g,m,groups=0;while((m=re.exec(text))!==null&&groups++<128&&out.length<256){var raw=m[1],parts=[],start=0,round=0,curly=0,square=0,quote="",escaped=false;for(var i=0;i<raw.length;i++){var ch=raw[i];if(escaped){escaped=false;continue}if(quote){if(ch==="\\"){escaped=true;continue}if(ch===quote)quote="";continue}if(ch==="\""||ch==="'"){quote=ch;continue}if(ch==="(")round++;else if(ch===")")round--;else if(ch==="{")curly++;else if(ch==="}")curly--;else if(ch==="[")square++;else if(ch==="]")square--;if(ch===","&&round===0&&curly===0&&square===0){parts.push(raw.slice(start,i));start=i+1}}parts.push(raw.slice(start));for(var p=0;p<parts.length&&out.length<256;p++){var row=parts[p].match(/^\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*([\s\S]{1,1000})\s*$/);if(row)out.push([row[1],row[2]])}}return out}
function jsStaticVars(text){var vars={},rows=jsStaticDeclarationRows(text);for(var pass=0;pass<4;pass++){var changed=false;for(var i=0;i<rows.length&&Object.keys(vars).length<128;i++){var v=staticExpr(rows[i][1],vars);if(v&&vars[rows[i][0]]!==v){vars[rows[i][0]]=v;changed=true}}if(!changed)break}return vars}
function jsStaticScalar(expr,vars){expr=s(expr).trim();var e=expr.match(/^encodeURIComponent\s*\(([\s\S]{1,1000})\)$/);if(e)expr=e[1].trim();var v=staticExpr(expr,vars);if(v)return v;if(/^-?\d+(?:\.\d+)?$/.test(expr))return Number(expr);if(expr==="true")return true;if(expr==="false")return false;if(expr==="null")return null;return void 0}
function jsStaticObject(expr,vars){var fields=jsObjectParts(expr),keys=Object.keys(fields);if(!keys.length||keys.length>24)return null;var out={};for(var i=0;i<keys.length;i++){var v=jsStaticScalar(fields[keys[i]],vars);if(v===void 0)return null;out[keys[i]]=v}return out}
function jsStaticUrl(expr,vars,page){var v=jsStaticScalar(expr,vars);if(typeof v!=="string"||!v||v.length>1600)return"";var u=abs(v,page);if(!u||bad(u))return"";try{var a=new URL(u),b=new URL(page);return a.origin===b.origin?a.toString():""}catch(_e){return""}}
function jsStaticConditionalParts(expr){expr=jsStaticUnwrap(expr);if(!expr||expr.length>1000)return null;var quote="",escaped=false,round=0,curly=0,square=0,q=-1,nested=0;for(var i=0;i<expr.length;i++){var ch=expr[i];if(escaped){escaped=false;continue}if(quote){if(ch==="\\"){escaped=true;continue}if(ch===quote)quote="";continue}if(ch==="\""||ch==="'"||ch==="\`"){quote=ch;continue}if(ch==="(")round++;else if(ch===")")round--;else if(ch==="{")curly++;else if(ch==="}")curly--;else if(ch==="[")square++;else if(ch==="]")square--;if(round||curly||square)continue;if(ch==="?"&&expr[i+1]!=="?"&&expr[i+1]!=="."){if(q<0){q=i;nested=0}else nested++;continue}if(ch===":"&&q>=0){if(nested>0){nested--;continue}var condition=expr.slice(0,q).trim(),yes=expr.slice(q+1,i).trim(),no=expr.slice(i+1).trim();return condition&&yes&&no?[condition,yes,no]:null}}return null}
function jsStaticConditionalValues(expr,vars,depth,decls,source){depth=Number(depth||0);if(depth>2)return[];var parts=jsStaticConditionalParts(expr);if(!parts)return[];var out=[],seen={};for(var i=1;i<=2&&out.length<2;i++){var branch=jsStaticUnwrap(parts[i]),value=staticExpr(branch,vars);if(!value&&c.newStrategyId==="player_response_continuation_v1")value=jsStaticLiteralMember(branch,vars,decls,source);if(value&&!seen[value]){seen[value]=1;out.push(value);continue}var nested=jsStaticConditionalValues(branch,vars,depth+1,decls,source);for(var j=0;j<nested.length&&out.length<2;j++)if(nested[j]&&!seen[nested[j]]){seen[nested[j]]=1;out.push(nested[j])}}return out}
/* NIAKVIO_PLAYER_SAFE_DOCUMENT_ATTRIBUTE_BINDING_V1 */
function jsStaticDomUrl(expr,pageHtml,page){if(c.newStrategyId!=="player_response_continuation_v1"||!s(pageHtml))return"";var raw=jsStaticUnwrap(expr);if(!raw||raw.length>256)return"";var m=raw.match(/^document\.(getElementById|querySelector)\s*\(\s*(["'])([A-Za-z0-9_-]{1,64}|#[A-Za-z0-9_-]{1,64})\2\s*\)\s*\.\s*(.+)$/);if(!m)return"";var id=m[1]==="querySelector"?m[3].slice(1):m[3];if(!/^[A-Za-z0-9_-]{1,64}$/.test(id))return"";var tail=s(m[4]).trim(),dm=tail.match(/^dataset\.([A-Za-z][A-Za-z0-9]{0,40})$/),attr="";if(dm)attr="data-"+dm[1].replace(/[A-Z]/g,function(ch){return"-"+ch.toLowerCase()});else{var am=tail.match(/^getAttribute\s*\(\s*(["'])(data-[A-Za-z0-9_-]{1,40})\1\s*\)$/);if(am)attr=am[2]}if(!attr)return"";function attrOf(tag,name){if(!/^[a-z][a-z0-9-]{0,70}$/i.test(name))return"";var m=tag.match(new RegExp("(?:^|\\s)"+name+"\\s*=\\s*([\"'])([\\s\\S]{1,1600}?)\\1","i"));return m?m[2].replace(/&quot;/gi,"\"").replace(/&#39;/gi,"'").replace(/&amp;/gi,"&"):""}var tags=s(pageHtml).slice(0,262144).match(/<[a-z][a-z0-9:-]*\b[^>]{0,2048}>/gi)||[];for(var i=0;i<tags.length&&i<160;i++){if(attrOf(tags[i],"id")!==id)continue;var value=attrOf(tags[i],attr);if(!value||value.length>1600)return"";var resolved=jsStaticUrl(JSON.stringify(value),{},page);if(resolved){brainCausal("continuation_external_dom_binding");return resolved}return""}return""}
function jsStaticUrlCandidates(expr,vars,decls,page,source,pageHtml){var direct=jsStaticUrl(expr,vars,page);if(direct)return[direct];var raw=jsStaticUnwrap(expr),rhs=raw;/* NIAKVIO_DIRECT_LITERAL_MEMBER_START */if(c.newStrategyId==="player_response_continuation_v1"){var directMember=jsStaticLiteralMember(raw,vars,decls,source);if(directMember){var memberTarget=jsStaticUrl(JSON.stringify(directMember),vars,page);if(memberTarget){brainCausal("continuation_external_direct_literal_member_resolved");return[memberTarget]}}}/* NIAKVIO_DIRECT_LITERAL_MEMBER_END */if(/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(raw)){for(var i=0;i<(decls||[]).length;i++)if(decls[i][0]===raw){rhs=decls[i][1];break}/* NIAKVIO_PLAYER_RESPONSE_LITERAL_RHS_START */if(c.newStrategyId==="player_response_continuation_v1"){var member=jsStaticLiteralMember(raw,vars,decls,source);if(!member&&rhs!==raw)member=jsStaticLiteralMember(rhs,vars,decls,source);if(member){var memberUrl=jsStaticUrl(JSON.stringify(member),vars,page);if(memberUrl)return[memberUrl]}var joined=jsLiteralArrayJoin(rhs,vars);if(joined){var resolved=jsStaticUrl(JSON.stringify(joined),vars,page);if(resolved)return[resolved]}}/* NIAKVIO_PLAYER_RESPONSE_LITERAL_RHS_END */}var dom=jsStaticDomUrl(rhs,pageHtml,page);if(dom)return[dom];var values=jsStaticConditionalValues(rhs,vars,0,decls,source),out=[],seen={};for(var j=0;j<values.length&&out.length<2;j++){var u=abs(values[j],page);if(!u||bad(u)||seen[u])continue;try{var a=new URL(u),b=new URL(page);if(a.origin!==b.origin)continue;seen[u]=1;out.push(a.toString())}catch(_e){}}return out}
function jsStaticBody(expr,vars,preferred){expr=s(expr).trim();if(!expr)return{kind:"none",value:""};var m=expr.match(/^JSON\.stringify\s*\(([\s\S]{1,5000})\)$/);if(m){var obj=jsStaticObject(m[1],vars);return obj?{kind:"json",value:obj}:null}m=expr.match(/^(?:new\s+)?URLSearchParams\s*\(([\s\S]{1,5000})\)(?:\.toString\s*\(\s*\))?$/);if(m){var obj=jsStaticObject(m[1],vars);return obj?{kind:"form",value:obj}:null}var obj=jsStaticObject(expr,vars);if(obj)return{kind:preferred==="form"?"form":"json",value:obj};var v=jsStaticScalar(expr,vars);return typeof v==="string"&&v.length<=4096?{kind:"raw",value:v}:null}
function bootstrapPlayerPathIntent(path){return /(?:^|[\/._-])(?:watch|embed|play)(?:[\/?#._-]|$)/i.test(s(path))}
function bootstrapMediaIntent(url,body){try{var parsed=new URL(url),path=(parsed.pathname+parsed.search).toLowerCase();if(/(?:login|logout|auth|account|profile|payment|purchase|checkout|delete|remove|comment|report|vote|subscribe|register|password)/i.test(path))return false;if(/(?:api|ajax|source|stream|player|video|link|server|load|resolve|episode|file|media|manifest|playlist)/i.test(path)||bootstrapPlayerPathIntent(path))return true;var keys=body&&body.value&&typeof body.value==="object"?Object.keys(body.value).join(" ").toLowerCase():"";return /(?:source|stream|player|video|link|server|episode|file|media|manifest|playlist)/i.test(keys)}catch(_e){return false}}
function bootstrapRows(html,page,documentHtml){var source=unpackPackedPlayer(s(html).slice(0,1048576)),vars=jsStaticVars(source),decls=jsStaticDeclarationRows(source),out=[],seen={};function add(urlExpr,method,body){method=s(method||"GET").toUpperCase();if(method!=="GET"&&method!=="POST")return;body=body||{kind:"none",value:""};if(method==="GET"&&body.kind!=="none")return;var urls=jsStaticUrlCandidates(urlExpr,vars,decls,page,source,documentHtml||html);for(var ui=0;ui<urls.length&&out.length<8;ui++){var url=urls[ui];if(!bootstrapMediaIntent(url,body))continue;var fp=method+"|"+url+"|"+body.kind+"|"+JSON.stringify(body.value);if(seen[fp])continue;seen[fp]=1;out.push({url:url,method:method,bodyKind:body.kind,body:body.value})}}var re=/\bfetch\s*\(/gi,m,n=0;while((m=re.exec(source))!==null&&n++<24&&out.length<8){var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var f=args[1]?jsObjectParts(args[1]):{},method=f.method?jsStaticScalar(f.method,vars):"GET",body=f.body?jsStaticBody(f.body,vars,s(f.headers).toLowerCase().indexOf("application/x-www-form-urlencoded")>=0?"form":"json"):{kind:"none",value:""};if(body)add(args[0],method,body)}var ax=/\baxios\s*\.\s*(get|post)\s*\(/gi;n=0;while((m=ax.exec(source))!==null&&n++<16&&out.length<8){var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var method=s(m[1]).toUpperCase(),body=method==="POST"&&args[1]?jsStaticBody(args[1],vars,"json"):{kind:"none",value:""};if(body)add(args[0],method,body)}var member=/\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\.\s*(get|post)\s*\(/gi;n=0;while((m=member.exec(source))!==null&&n++<32&&out.length<8){var owner=s(m[1]),method=s(m[2]).toUpperCase();if(owner.toLowerCase()==="axios")continue;var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var body=method==="POST"&&args[1]?jsStaticBody(args[1],vars,"json"):{kind:"none",value:""};if(body)add(args[0],method,body)}var jq=/\$\s*\.\s*ajax\s*\(/gi;n=0;while((m=jq.exec(source))!==null&&n++<16&&out.length<8){var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var f=jsObjectParts(args[0]),method=jsStaticScalar(f.method||f.type||"'GET'",vars),body=f.data?jsStaticBody(f.data,vars,"form"):{kind:"none",value:""};if(body)add(f.url||f.endpoint||"",method,body)}var xhr=/\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\.\s*open\s*\(/gi,nx=0;while((m=xhr.exec(source))!==null&&nx++<16&&out.length<8){var open=source.indexOf("(",m.index),args=jsCallArgs(source,open);if(args.length<2)continue;var method=jsStaticScalar(args[0],vars),body={kind:"none",value:""},tail=source.slice(open,Math.min(source.length,open+3000)),xhrName=m[1].split("$").join("\\$"),send=new RegExp("\\b"+xhrName+"\\s*\\.\\s*send\\s*\\(").exec(tail);if(send&&s(method).toUpperCase()==="POST"){var sendArgs=jsCallArgs(tail,tail.indexOf("(",send.index));if(sendArgs.length){body=jsStaticBody(sendArgs[0],vars,"raw");if(!body)continue}}add(args[1],method,body)}return out}
async function executeBootstrap(row,page){if(!row||!row.url)return null;var bkT=s(row.method||"GET")+"|"+s(row.url);if(BS[bkT])return null;var bL=Number(c.maxBootstrapRequests)>0?Number(c.maxBootstrapRequests):8;if(BQ>=bL)return null;BS[bkT]=1;BQ++;var a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs),headers=Object.assign({Accept:"application/json,text/plain,text/html,*/*"},hdr(page,row.url)),init={method:row.method,redirect:(c.newStrategyId==="external_player_script_request_bootstrap_v1"||c.newStrategyId==="player_response_continuation_v1")?"manual":"follow",headers:headers,signal:a.signal};if(row.method==="POST"){if(row.bodyKind==="json"){headers["Content-Type"]="application/json";init.body=JSON.stringify(row.body)}else if(row.bodyKind==="form"){headers["Content-Type"]="application/x-www-form-urlencoded";var pairs=[];Object.keys(row.body||{}).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(s(row.body[k]))) });init.body=pairs.join("&")}else if(row.bodyKind==="raw")init.body=s(row.body)}try{var r=await g.fetch(row.url,init);if(!r||!r.ok)return null;saveCookies(r.url||row.url,r.headers);var finalUrl=s(r.url||row.url),type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",disposition=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-disposition")):"",bootProof=mediaProof(finalUrl,type,"",disposition),body=null;if(bootProof==="extension"){if(mediaType(type))bootProof="mime";else if(mediaDisposition(disposition))bootProof="disposition";else bootProof=""}if(bootProof)body="";else if(/application\/(?:[^;]+\+)?json/i.test(type)){try{body=await r.json()}catch(_e){body=await r.text()}}else body=await r.text();return{body:body,url:finalUrl,type:type,disposition:disposition,status:r.status,proof:bootProof,documentBootstrap:true}}catch(_e){return null}finally{clearTimeout(timer);try{a.abort()}catch(_e){}}}
/* NIAKVIO_EXTERNAL_PLAYER_SCRIPT_START */
function externalScriptOwned(u,page){try{var a=new URL(u),b=new URL(page),h=a.hostname.toLowerCase();if(a.origin!==b.origin||!/^https?:$/.test(a.protocol)||a.username||a.password||/(?:^localhost$|\.localhost$|\.local$|\.internal$)/i.test(h)||/^(?:0\.|10\.|127\.|169\.254\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)/.test(h))return false;for(var i=0;i<c.blockedHosts.length;i++)if(h===c.blockedHosts[i]||h.endsWith("."+c.blockedHosts[i]))return false;for(var j=0;j<c.blockedPaths.length;j++)if(a.pathname.toLowerCase().indexOf(c.blockedPaths[j])>=0)return false;return true}catch(_e){return false}}
/* NIAKVIO_PLAYER_SCRIPT_ROLE_RANK_V1: select at most four source-owned
   external scripts from a bounded DOM scan; do not assume the first four
   <script> tags contain the reader. A script URL only orders a static probe
   and never grants identity, request, media or playback authority. */
/* NIAKVIO_SOURCE_OWNED_INLINE_MODULE_IMPORTS_V1:
   Network response_structure exposes src_attribute AND inline_import;
   runtime bootstrap must consume statically literal module imports too.
   Neither module JS nor its imported code is ever evaluated. */
function staticModuleImportLiterals(code){
 var source=s(code).slice(0,65536),tokens=[],pos=0;
 while(pos<source.length&&tokens.length<8192){
  var ch=source[pos],next=source[pos+1];
  if(/\s/.test(ch)){pos++;continue}
  if(ch==="/"&&next==="/"){var e=source.indexOf("\n",pos+2);pos=e<0?source.length:e+1;continue}
  if(ch==="/"&&next==="*"){var e=source.indexOf("*/",pos+2);pos=e<0?source.length:e+2;continue}
  if(ch==="'"||ch==='"'||ch===String.fromCharCode(96)){
   var quote=ch,value="",safe=ch!==String.fromCharCode(96),closed=false;pos++;
   while(pos<source.length){
    var current=source[pos++];
    if(current===quote){closed=true;break}
    if(current==="\\"){safe=false;pos++;continue}
    value+=current;
   }
   tokens.push({type:closed&&safe?"str":"opaque",value:closed&&safe?value:""});
   continue;
  }
  var previous=tokens[tokens.length-1];
  var regexStart=!previous||previous.value==="="||previous.value==="("||previous.value===":"||
   previous.value===","||previous.value==="["||previous.value==="!"||previous.value===";"||
   previous.value==="{"||previous.value==="return"||previous.value==="throw";
  if(ch==="/"&&regexStart){
   var inClass=false;pos++;
   while(pos<source.length){
    var current=source[pos++];
    if(current==="\\"){pos++;continue}
    if(current==="[")inClass=true;
    else if(current==="]")inClass=false;
    else if(current==="/"&&!inClass)break;
    else if(current==="\n"||current==="\r")break;
   }
   while(pos<source.length&&/[a-z]/i.test(source[pos]))pos++;
   tokens.push({type:"opaque",value:""});
   continue;
  }
  var name=source.slice(pos,pos+128).match(/^[A-Za-z_$][\w$]*/);
  if(name){tokens.push({type:"id",value:name[0]});pos+=name[0].length;continue}
  tokens.push({type:"punct",value:ch});pos++;
 }
 var out=[],seen={};
 function add(value){
  if(typeof value!=="string"||!value||value.length>1024||seen[value])return;
  seen[value]=1;out.push(value);
 }
 for(var i=0;i<tokens.length&&out.length<16;i++){
  if(tokens[i].type!=="id"||tokens[i].value!=="import"||(i&&tokens[i-1].value==="."))continue;
  var next=tokens[i+1];
  if(next&&next.type==="str"){add(next.value);continue}
  if(next&&next.value==="("&&tokens[i+2]&&tokens[i+2].type==="str"&&tokens[i+3]&&tokens[i+3].value===")"){
   add(tokens[i+2].value);continue;
  }
  if(next&&next.value===".")continue;
  for(var j=i+1;j<tokens.length&&j<i+65;j++){
   if(tokens[j].value===";"||tokens[j].value==="import")break;
   if(tokens[j].value==="from"&&tokens[j+1]&&tokens[j+1].type==="str"){add(tokens[j+1].value);break}
  }
 }
 return out;
}
function externalScriptUrls(html,page,diagnostics){
 var source=s(html).slice(0,262144),rows=[],seen={},
  re=/<!--[\s\S]*?(?:-->|$)|<script\b((?:"[^"]*"|'[^']*'|[^'">]){0,8192})>([\s\S]*?)(?:<\/script\b[^>]*>|$)/gi,
  m,scanned=0;
 function add(raw,order,fromImport){
  if(!raw||raw.length>1024)return;
  var u=abs(raw,page);if(!u){if(diagnostics)diagnostics.urlInvalid++;return}
  if(seen[u]){if(diagnostics)diagnostics.duplicates++;return}
  if(!externalScriptOwned(u,page)){if(diagnostics)diagnostics.originRejected++;return}
  var path="";try{path=new URL(u).pathname.toLowerCase()}catch(_e){return}
  if(fromImport&&!(/\.m?js$/i.test(path)||/(?:\/_app\/|\/assets\/|\/chunks\/)/i.test(path)))return;
  seen[u]=1;
  if(diagnostics&&fromImport)diagnostics.inlineImportSeen=(diagnostics.inlineImportSeen||0)+1;
  var score=0;
  if(/(?:^|[\/._-])(?:player|video|stream|source|embed|hls|media|resolver|watch|episode|reader)(?:[\/._-]|$)/.test(path))score+=8;
  if(/(?:^|[\/._-])(?:app|main|bundle|site|frontend)(?:[\/._-]|$)/.test(path))score+=3;
  if(/(?:^|[\/._-])(?:analytics|gtag|recaptcha|ads?|cookie|consent|tracking|monitor|vendor|runtime|polyfill)(?:[\/._-]|$)/.test(path))score-=4;
  rows.push({url:u,score:score,order:order});
 }
 while((m=re.exec(source))!==null&&scanned<96){
  if(m[1]===undefined)continue;
  scanned++;if(diagnostics)diagnostics.tags++;
  var raw=htmlAttr(m[1],"src");
  if(raw&&raw.length<=1024){if(diagnostics)diagnostics.srcSeen++;add(raw,scanned,false);continue}
  if(diagnostics)diagnostics.srcMissing++;
  var imports=staticModuleImportLiterals(m[2]||"");
  for(var j=0;j<imports.length&&j<16;j++)add(imports[j],scanned,true);
 }
 rows.sort(function(a,b){return b.score-a.score||a.order-b.order});
 return rows.slice(0,4).map(function(row){return row.url});
}
async function externalPlayerScriptBootstrap(html,page){
 var diag={tags:0,srcMissing:0,srcSeen:0,urlInvalid:0,duplicates:0,originRejected:0},scripts=externalScriptUrls(html,page,diag),docs=[];for(var dk=0;dk<Math.min(16,diag.tags);dk++)brainCausal("external_script_tags_seen");for(var dk=0;dk<Math.min(16,diag.srcMissing);dk++)brainCausal("external_script_src_missing");for(var dk=0;dk<Math.min(16,diag.srcSeen);dk++)brainCausal("external_script_src_seen");for(var dk=0;dk<Math.min(16,diag.urlInvalid);dk++)brainCausal("external_script_url_invalid");for(var dk=0;dk<Math.min(16,diag.originRejected);dk++)brainCausal("external_script_origin_rejected");for(var dk=0;dk<Math.min(16,diag.duplicates);dk++)brainCausal("external_script_duplicate");
 brainCausal(scripts.length?"external_script_candidates_found":"external_script_candidates_empty");
 for(var i=0;i<scripts.length&&i<4&&docs.length<6;i++){
  brainCausal("external_script_fetch_attempted");
  var u=scripts[i],a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs);
  try{
   var headers=Object.assign({Accept:"text/javascript,application/javascript,*/*;q=0.2"},hdr(page,u));
   var r=await g.fetch(u,{method:"GET",redirect:"manual",headers:headers,signal:a.signal});
   if(!r){brainCausal("external_script_response_missing");continue}
   if(!r.ok){
    var status=Number(r.status||0);
    brainCausal(status>=400&&status<500?"external_script_response_4xx":status>=500&&status<600?"external_script_response_5xx":"external_script_response_other");
    continue;
   }
   if(!externalScriptOwned(s(r.url||u),page)){brainCausal("external_script_redirect_rejected");continue}
   brainCausal("external_script_response_2xx");
   var type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"";
   var length=r.headers&&typeof r.headers.get==="function"?Number(r.headers.get("content-length")||0):0;
   if(type&&!/(?:javascript|ecmascript|text\/plain)/i.test(type)){brainCausal("external_script_type_rejected");continue}
   // Share the existing strictly verified 206-prefix reader with the next
   // causal stage. An overlarge 200 body is NEVER mined unless the server
   // independently honors Range with exact Content-Range and decoded bytes.
   var code="";
   if(length>131072){
    code=await continuationRangedScriptPrefix(u,page,headers,a.signal);
    if(!code){brainCausal("external_script_length_rejected");continue}
    brainCausal("external_script_ranged_prefix_accepted");
   }else{
    code=await r.text();
    if(typeof code!=="string"){brainCausal("external_script_length_rejected");continue}
    if(code.length>131072){
     code=await continuationRangedScriptPrefix(u,page,headers,a.signal);
     if(!code){brainCausal("external_script_length_rejected");continue}
     brainCausal("external_script_ranged_prefix_accepted");
    }
   }
   if(/^\s*<(?:!doctype|html)\b/i.test(code)){brainCausal("external_script_html_rejected");continue}
   brainCausal("external_script_code_accepted");
   var rows=bootstrapRows(code,page);
   if(!rows.length)brainCausal("external_script_static_requests_empty");
   for(var j=0;j<rows.length&&j<4&&docs.length<6;j++){
    brainCausal("external_script_request_candidate");
    if(!externalScriptOwned(rows[j].url,page)){brainCausal("external_script_request_origin_rejected");continue}
    brainCausal("external_script_request_executed");
    var doc=await executeBootstrap(rows[j],page);
    if(doc&&externalScriptOwned(doc.url,page)){brainCausal("external_script_request_response_accepted");docs.push(doc)}
    else brainCausal("external_script_request_response_missing");
   }
  }catch(_e){brainCausal("external_script_fetch_or_parse_error")}
  finally{clearTimeout(timer);try{a.abort()}catch(_e){}}
 }
 return docs
}
/* NIAKVIO_EXTERNAL_PLAYER_SCRIPT_END */
/* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_START */
function jsStaticLiteralMember(expr,vars,decls,source){if(c.newStrategyId!=="player_response_continuation_v1")return"";var raw=jsStaticUnwrap(expr),seen={},count=0;function declaration(name){if(!/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(name))return"";var matches=[],rhs="";for(var i=0;i<decls.length;i++)if(decls[i][0]===name)matches.push(decls[i][1]);if(matches.length!==1)return"";var esc=name.replace(/[.*+?^${}()|[\]\\]/g,"\\$&"),assign=new RegExp("\\b"+esc+"\\s*=","g"),uses=source.match(assign)||[];return uses.length===1?matches[0]:""}for(var depth=0;depth<4;depth++){if(!raw||raw.length>1000||seen[raw])return"";seen[raw]=1;var member=raw.replace(/\[\s*(["'])([A-Za-z_$][A-Za-z0-9_$]*)\1\s*\]/g,".$2").replace(/\s*\.\s*/g,".");if(/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(member)){raw=declaration(member);if(!raw)return"";var scalar=staticExpr(raw,vars);if(scalar&&typeof scalar==="string")return scalar;continue}if(!/^[A-Za-z_$][A-Za-z0-9_$]*(?:\.[A-Za-z_$][A-Za-z0-9_$]*){1,3}$/.test(member))return"";var parts=member.split("."),value=declaration(parts.shift());if(!value)return"";for(var i=0;i<parts.length;i++){if(/^(?:__proto__|prototype|constructor)$/.test(parts[i]))return"";var fields=jsObjectParts(value);if(!Object.prototype.hasOwnProperty.call(fields,parts[i]))return"";value=fields[parts[i]]}var resolved=staticExpr(value,vars);if(resolved&&typeof resolved==="string")return resolved;raw=jsStaticUnwrap(value)}return""}
function jsLiteralArrayJoin(expr,vars){var m=s(expr).trim().match(/^\[\s*([\s\S]{1,600}?)\s*\]\s*\.join\s*\(\s*(["'])([\/_.-]{0,2})\2\s*\)$/);if(!m)return"";var args=jsCallArgs("("+m[1]+")",0),parts=[];if(args.length<2||args.length>8||/^\s*,|,\s*$|,\s*,/.test(m[1]))return"";for(var i=0;i<args.length;i++){var raw=s(args[i]).trim(),value="";if(/^"(?:\\.|[^"\\])*"$/.test(raw)||/^'(?:\\.|[^'\\])*'$/.test(raw))value=jsLiteral(raw);else if(/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(raw)&&Object.prototype.hasOwnProperty.call(vars,raw))value=s(vars[raw]);else return"";parts.push(value)}var joined=parts.join(m[3]);return joined.length<=1600?joined:""}
function brainCausal(k){try{var f=g&&g.__nuvioBrainCausalEvent;if(typeof f==="function")f(k)}catch(_e){}}
function continuationRow404Path(url){try{var u=new URL(url),path=s(u.pathname||"/"),lower=path.toLowerCase(),query=!!u.search;brainCausal(query?"continuation_external_row_404_query_present":"continuation_external_row_404_query_absent");if(/^\/(?:watch|embed|play)\/?$/.test(lower)){brainCausal("continuation_external_row_404_path_player_root_bare");return}var single=path.match(/^\/(?:watch|embed|play)\/+(?:([^/]+))\/?$/i);if(single){var tail=s(single[1]);if(/^\d+$/.test(tail))brainCausal("continuation_external_row_404_path_player_root_single_numeric");else if(/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(tail)||/^[A-Za-z0-9_-]{20,}$/.test(tail))brainCausal("continuation_external_row_404_path_player_root_single_idlike");else brainCausal("continuation_external_row_404_path_player_root_single_slug");return}if(/^\/(?:watch|embed|play)\/+.+/i.test(path)){brainCausal("continuation_external_row_404_path_player_root_multi");return}if(/(?:^|\/)(?:watch|embed|play)(?:\/|$)/i.test(path)){brainCausal("continuation_external_row_404_path_player_nested");return}brainCausal("continuation_external_row_404_path_other")}catch(_e){brainCausal("continuation_external_row_404_query_absent");brainCausal("continuation_external_row_404_path_other")}}
async function continuationExecuteBootstrap(row,page){if(!row||!row.url)return null;var a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs),headers=Object.assign({Accept:"application/json,text/plain,text/html,*/*"},hdr(page,row.url)),init={method:row.method,redirect:"manual",headers:headers,signal:a.signal};if(row.method==="POST"){if(row.bodyKind==="json"){headers["Content-Type"]="application/json";init.body=JSON.stringify(row.body)}else if(row.bodyKind==="form"){headers["Content-Type"]="application/x-www-form-urlencoded";var pairs=[];Object.keys(row.body||{}).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(s(row.body[k]))) });init.body=pairs.join("&")}else if(row.bodyKind==="raw")init.body=s(row.body)}brainCausal(row.method==="POST"?"continuation_external_row_method_post":"continuation_external_row_method_get");var bodyKind=s(row.bodyKind||"none").toLowerCase();brainCausal(bodyKind==="json"?"continuation_external_row_body_json":bodyKind==="form"?"continuation_external_row_body_form":bodyKind==="raw"?"continuation_external_row_body_raw":bodyKind==="none"?"continuation_external_row_body_none":"continuation_external_row_body_other");brainCausal(headers.Cookie?"continuation_external_row_cookie_present":"continuation_external_row_cookie_absent");try{var r=await g.fetch(row.url,init);if(!r){brainCausal("continuation_external_row_network_error");return null}var status=Number(r.status||0);if(status>=200&&status<300)brainCausal("continuation_external_row_response_2xx");else if(status>=300&&status<400){brainCausal("continuation_external_row_response_3xx");var location=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("location")):"";if(!location)brainCausal("continuation_external_row_redirect_invalid");else try{var ra=new URL(location,s(r.url||row.url)),rb=new URL(row.url);brainCausal(ra.origin===rb.origin?"continuation_external_row_redirect_same_origin":"continuation_external_row_redirect_cross_origin")}catch(_re){brainCausal("continuation_external_row_redirect_invalid")}}else if(status>=400&&status<500){brainCausal("continuation_external_row_response_4xx");brainCausal(status===401?"continuation_external_row_response_401":status===403?"continuation_external_row_response_403":status===404?"continuation_external_row_response_404":status===405?"continuation_external_row_response_405":status===409?"continuation_external_row_response_409":status===422?"continuation_external_row_response_422":status===429?"continuation_external_row_response_429":"continuation_external_row_response_4xx_other");if(status===404)continuationRow404Path(row.url)}else if(status>=500&&status<600)brainCausal("continuation_external_row_response_5xx");else brainCausal("continuation_external_row_response_other");if(!r.ok)return null;saveCookies(r.url||row.url,r.headers);var finalUrl=s(r.url||row.url),type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",disposition=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-disposition")):"",bootProof=mediaProof(finalUrl,type,"",disposition),body=null;if(bootProof==="extension"){if(mediaType(type))bootProof="mime";else if(mediaDisposition(disposition))bootProof="disposition";else bootProof=""}if(bootProof)body="";else if(/application\/(?:[^;]+\+)?json/i.test(type)){try{body=await r.json()}catch(_je){body=await r.text()}}else body=await r.text();return{body:body,url:finalUrl,type:type,disposition:disposition,status:r.status,proof:bootProof,documentBootstrap:true}}catch(_e){brainCausal("continuation_external_row_network_error");return null}finally{clearTimeout(timer);try{a.abort()}catch(_e){}}}
function continuationIntentRejected(url){try{var path=(new URL(url)).pathname.toLowerCase();if(/(?:login|logout|auth|account|profile|payment|purchase|checkout|delete|remove|comment|report|vote|subscribe|register|password)/i.test(path)){brainCausal("continuation_external_intent_sensitive_rejected");return}if(/(?:^|[\/._-])(?:watch|embed|play)(?:[\/?#._-]|$)/i.test(path)){brainCausal("continuation_external_intent_player_path_rejected");return}brainCausal("continuation_external_intent_other_rejected")}catch(_e){brainCausal("continuation_external_intent_other_rejected")}}
function continuationUrlShape(expr){expr=s(expr).trim();if(!expr)return"other";if(expr[0]==="`")return"template";if(expr.indexOf("?")>=0&&expr.indexOf(":")>expr.indexOf("?"))return"conditional";if(expr.indexOf("+")>=0)return"concat";if(/^[A-Za-z_$][A-Za-z0-9_$]*(?:\s*\.\s*[A-Za-z_$][A-Za-z0-9_$]*)*\s*\(/.test(expr))return"call";if(/^[A-Za-z_$][A-Za-z0-9_$]*\s*(?:\.|\[)/.test(expr))return"member";if(/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(expr))return"identifier";return"other"}
function continuationIdentifierBinding(name,source){if(!/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(name))return;var rows=jsStaticDeclarationRows(source),rhs="";for(var i=0;i<rows.length;i++)if(rows[i][0]===name){rhs=rows[i][1];break}if(rhs){brainCausal("continuation_external_url_identifier_collected_unresolved");brainCausal("continuation_external_url_identifier_rhs_"+continuationUrlShape(rhs));return}var esc=name.replace(/[.*+?^${}()|[\]\\]/g,"\\$&"),loose=new RegExp("\\b(?:const|let|var)\\b[^;\\n]{0,4000}\\b"+esc+"\\s*=");brainCausal(loose.test(source)?"continuation_external_url_identifier_declaration_uncollected":"continuation_external_url_identifier_no_declaration")}
function continuationUrlRejected(urlExpr,vars,page,source){var raw=s(urlExpr).trim(),value=jsStaticScalar(raw,vars);if(typeof value!=="string"||!value){brainCausal("continuation_external_url_value_unresolved");var shape=continuationUrlShape(raw);brainCausal("continuation_external_url_shape_"+shape);if(shape==="identifier")continuationIdentifierBinding(raw,source);return}var u=abs(value,page);if(!u||bad(u)){brainCausal("continuation_external_url_address_rejected");return}try{var a=new URL(u),b=new URL(page);if(a.origin!==b.origin){brainCausal("continuation_external_url_origin_rejected");return}}catch(_e){brainCausal("continuation_external_url_address_rejected");return}brainCausal("continuation_external_url_address_rejected")}
function continuationBootstrapDiagnostics(html,page,documentHtml){var source=unpackPackedPlayer(s(html).slice(0,1048576)),vars=jsStaticVars(source),decls=jsStaticDeclarationRows(source);function inspect(urlExpr,method,body,bodyRequired){brainCausal("continuation_external_call_seen");method=s(method||"GET").toUpperCase();var urls=jsStaticUrlCandidates(urlExpr,vars,decls,page,source,documentHtml||html);if(!urls.length){brainCausal("continuation_external_static_url_rejected");continuationUrlRejected(urlExpr,vars,page,source);return}if(bodyRequired&&!body){brainCausal("continuation_external_body_rejected");return}body=body||{kind:"none",value:""};if(method!=="GET"&&method!=="POST"){brainCausal("continuation_external_body_rejected");return}if(method==="GET"&&body.kind!=="none"){brainCausal("continuation_external_body_rejected");return}for(var ui=0;ui<urls.length;ui++){if(!bootstrapMediaIntent(urls[ui],body)){brainCausal("continuation_external_intent_rejected");continuationIntentRejected(urls[ui]);continue}brainCausal("continuation_external_static_candidate_accepted")}}var m,n=0,re=/\bfetch\s*\(/gi;while((m=re.exec(source))!==null&&n++<24){brainCausal("continuation_external_fetch_call_seen");var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var f=args[1]?jsObjectParts(args[1]):{},method=f.method?jsStaticScalar(f.method,vars):"GET",body=f.body?jsStaticBody(f.body,vars,s(f.headers).toLowerCase().indexOf("application/x-www-form-urlencoded")>=0?"form":"json"):{kind:"none",value:""};inspect(args[0],method,body,!!f.body)}var member=/\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\.\s*(get|post)\s*\(/gi;n=0;while((m=member.exec(source))!==null&&n++<32){brainCausal("continuation_external_member_call_seen");var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var method=s(m[2]).toUpperCase(),hasBody=method==="POST"&&!!args[1],body=hasBody?jsStaticBody(args[1],vars,"json"):{kind:"none",value:""};inspect(args[0],method,body,hasBody)}var jq=/\$\s*\.\s*ajax\s*\(/gi;n=0;while((m=jq.exec(source))!==null&&n++<16){brainCausal("continuation_external_ajax_call_seen");var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var f=jsObjectParts(args[0]),method=jsStaticScalar(f.method||f.type||"'GET'",vars),hasBody=!!f.data,body=hasBody?jsStaticBody(f.data,vars,"form"):{kind:"none",value:""};inspect(f.url||f.endpoint||"",method,body,hasBody)}var xhr=/\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\.\s*open\s*\(/gi,nx=0;while((m=xhr.exec(source))!==null&&nx++<16){brainCausal("continuation_external_xhr_call_seen");var open=source.indexOf("(",m.index),args=jsCallArgs(source,open);if(args.length<2)continue;var method=jsStaticScalar(args[0],vars),body={kind:"none",value:""},hasBody=false,tail=source.slice(open,Math.min(source.length,open+3000)),xhrName=m[1].split("$").join("\\$"),send=new RegExp("\\b"+xhrName+"\\s*\\.\\s*send\\s*\\(").exec(tail);if(send&&s(method).toUpperCase()==="POST"){var sendArgs=jsCallArgs(tail,tail.indexOf("(",send.index));if(sendArgs.length){hasBody=true;body=jsStaticBody(sendArgs[0],vars,"raw")}}inspect(args[1],method,body,hasBody)}}
/* Large JavaScript bundles remain untrusted. Only a source-owned 206 prefix
   with a bounded Content-Range is eligible for the existing static compiler.
   Never execute the downloaded script or accept an ignored Range request. */
/* Validate actual decoded script prefix bytes against the exact advertised
   byte range.  JS .length is UTF-16 code units, not HTTP bytes.  Stop counting
   at the bounded received range; no remote script is evaluated. */
function continuationUtf8ByteLength(code,limit){var bytes=0;for(var i=0;i<code.length;i++){var cp=code.charCodeAt(i);if(cp<128)bytes++;else if(cp<2048)bytes+=2;else if(cp>=55296&&cp<=56319&&i+1<code.length&&code.charCodeAt(i+1)>=56320&&code.charCodeAt(i+1)<=57343){bytes+=4;i++}else bytes+=3;if(bytes>limit)return -1}return bytes}
async function continuationRangedScriptPrefix(u,page,headers,signal){try{var rangedHeaders=Object.assign({},headers,{Range:"bytes=0-131071"}),r=await g.fetch(u,{method:"GET",redirect:"manual",headers:rangedHeaders,signal:signal});if(!r||Number(r.status)!==206||!externalScriptOwned(s(r.url||u),page))return"";var type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"";if(type&&!/(?:javascript|ecmascript|text\/plain)/i.test(type))return"";var range=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-range")):"",m=range.match(/^bytes\s+0-([0-9]+)\/([0-9]+)$/i);if(!m)return"";var end=Number(m[1]),total=Number(m[2]);if(!Number.isSafeInteger(end)||end<0||end>=131072||!Number.isSafeInteger(total)||total<=131072||total<=end)return"";var len=r.headers&&typeof r.headers.get==="function"?Number(r.headers.get("content-length")||0):0;if(!Number.isSafeInteger(len)||len<0||len>131072||(len>0&&len!==end+1))return"";var code=await r.text();if(typeof code!=="string"||!code||code.length>131072||/^\s*<(?:!doctype|html)\b/i.test(code))return"";if(continuationUtf8ByteLength(code,end+1)!==end+1)return"";return code}catch(_e){return""}}
async function continuationExternalPlayerScriptBootstrap(html,page){var scripts=externalScriptUrls(html,page),docs=[];for(var i=0;i<scripts.length&&i<4&&docs.length<6;i++){brainCausal("continuation_external_script_seen");var u=scripts[i],a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs);try{var headers=Object.assign({Accept:"text/javascript,application/javascript,*/*;q=0.2"},hdr(page,u)),r=await g.fetch(u,{method:"GET",redirect:"manual",headers:headers,signal:a.signal});if(!r||!r.ok||!externalScriptOwned(s(r.url||u),page))continue;brainCausal("continuation_external_fetch_accepted");var type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",length=r.headers&&typeof r.headers.get==="function"?Number(r.headers.get("content-length")||0):0;if(type&&!/(?:javascript|ecmascript|text\/plain)/i.test(type)){brainCausal("continuation_external_type_rejected");continue}var code="";if(length>131072){code=await continuationRangedScriptPrefix(u,page,headers,a.signal);if(!code){brainCausal("continuation_external_length_rejected");continue}}else{code=await r.text();if(typeof code!=="string")continue;if(code.length>131072){code=await continuationRangedScriptPrefix(u,page,headers,a.signal);if(!code){brainCausal("continuation_external_length_rejected");continue}}}if(/^\s*<(?:!doctype|html)\b/i.test(code)){brainCausal("continuation_external_html_rejected");continue}brainCausal("continuation_external_code_accepted");continuationBootstrapDiagnostics(code,page,html);var rows=bootstrapRows(code,page,html);for(var j=0;j<rows.length&&j<6&&docs.length<6;j++){brainCausal("continuation_external_row_extracted");if(!externalScriptOwned(rows[j].url,page)){brainCausal("continuation_external_row_origin_rejected");continue}brainCausal("continuation_external_row_executed");var doc=await continuationExecuteBootstrap(rows[j],page);if(doc&&externalScriptOwned(doc.url,page)){brainCausal("continuation_external_doc_produced");docs.push(doc)}}}catch(_e){}finally{clearTimeout(timer);try{a.abort()}catch(_e){}}}return docs}
function playerResponseContinuationRows(doc){if(!doc||!doc.url||doc.proof)return[];var body=doc.body,source="";if(typeof body==="string")source=body;else if(body&&typeof body==="object"){var candidates=[body.html,body.script,body.nextScript,body.template,body.data&&body.data.html];for(var k=0;k<candidates.length;k++){if(typeof candidates[k]==="string"&&candidates[k].length<=131072){source=candidates[k];break}}}if(!source||source.length>131072)return[];var rows=bootstrapRows(source,doc.url,source),allowed=[];for(var i=0;i<rows.length&&allowed.length<4;i++){brainCausal("continuation_row_extracted");if(externalScriptOwned(rows[i].url,doc.url))allowed.push(rows[i]);else brainCausal("continuation_row_origin_rejected")}return allowed}
async function playerResponseContinuation(docs,page){brainCausal("continuation_invoked");var out=[],seen={},seenUrl={},queue=[],qi=0;for(var di=0;di<docs.length&&queue.length<8;di++){var doc=docs[di];if(!doc||!externalScriptOwned(doc.url,page))continue;brainCausal("continuation_doc_seen");seenUrl[s(doc.url)]=1;queue.push({doc:doc,depth:0})}while(qi<queue.length&&qi<12&&out.length<8){var current=queue[qi++],source=current.doc,rows=playerResponseContinuationRows(source);for(var ri=0;ri<rows.length&&ri<4&&out.length<8;ri++){var row=rows[ri],fp=row.method+"|"+row.url+"|"+row.bodyKind+"|"+JSON.stringify(row.body);if(seen[fp]){brainCausal("continuation_row_duplicate_fingerprint");continue}if(seenUrl[s(row.url)]){brainCausal("continuation_row_duplicate_url");continue}seen[fp]=1;seenUrl[s(row.url)]=1;brainCausal("continuation_row_executed");var next=await executeBootstrap(row,source.url);if(!next||!externalScriptOwned(next.url,source.url))continue;out.push(next);seenUrl[s(next.url)]=1;if(current.depth<1&&queue.length<12)queue.push({doc:next,depth:current.depth+1})}}return out}
/* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_END */
/* NIAKVIO_RESOLVED_PLAYER_SCRIPT_ATTESTATION_V1
   The actual player page is fetched by the bounded source-attested resolve()
   traversal, rather than the old native getStreams request. Its upstream
   Referer may be a previous player host, not the original provider origin.
   Player-specific path intent plus a same-origin static script is sufficient
   to inspect it, but never to confer media or identity proof. */
function resolvedPlayerScriptScope(html,page,ref){
 try{
  if(!ref||!externalScriptOwned(page,page)||!/^https?:\/\//.test(s(ref)))return false;
  var a=new URL(page),r=new URL(ref),base=new URL(c.baseUrl);
  /* Never elevate an arbitrary Referer into provider authority. */
  if(r.origin!==base.origin&&c.endpointOrigins.indexOf(r.origin)<0)return false;
  var p=a.pathname.toLowerCase(),body=s(html).slice(0,131072);
  if(!/(?:^|\/)(?:e|v|embed|watch|player|video|stream)(?:\/|$)/i.test(p)&&
     playerScore(page,ref)<160)return false;
  var assets=externalScriptUrls(body,page);
  return assets.some(function(url){try{
   return /(?:^|[\/._-])(?:player|source|stream|video|hls|media|reader|resolver|embed)(?:[\/._-]|$)/i.test(new URL(url).pathname)
  }catch(_e){return false}})
 }catch(_e){return false}
}
async function documentRequestBootstrap(html,page,q,ref,runtimeResolved){if(!c.scriptedRequestMining)return[];var rows=bootstrapRows(html,page),docs=[],bFam={};for(var i=0;i<rows.length&&docs.length<6;i++){var bRow=rows[i]||{},bKey="";try{var bUrl=new URL(bRow.url);bKey=bUrl.origin+bUrl.pathname}catch(_e){bKey=s(bRow.url)}if((bFam[bKey]||0)>=2)continue;bFam[bKey]=(bFam[bKey]||0)+1;var doc=await executeBootstrap(bRow,page);if(doc)docs.push(doc)}/* NIAKVIO_EXTERNAL_PLAYER_SCRIPT_START */if(c.newStrategyId==="external_player_script_request_bootstrap_v1"&&docs.length<6&&(observedReaderHtmlOwned(page,ref||"",html)||(runtimeResolved===true&&resolvedPlayerScriptScope(html,page,ref)))){var external=await externalPlayerScriptBootstrap(html,page);for(var ei=0;ei<external.length&&docs.length<6;ei++)docs.push(external[ei])}/* NIAKVIO_EXTERNAL_PLAYER_SCRIPT_END *//* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_START */if(c.newStrategyId==="player_response_continuation_v1"){var scripts=await continuationExternalPlayerScriptBootstrap(html,page);var continuation=await playerResponseContinuation(scripts.concat(docs),page);docs=continuation.concat(scripts,docs).slice(0,12)}/* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_END */return docs}
function explicitPlayerPayloadUrls(text,base){var source=s(text).slice(0,524288),out=[],seen={},re=/(?:showVideo|loadVideo|setVideo|playVideo)\s*\(\s*["']([A-Za-z0-9+/_=-]{12,4096})["']\s*(?:,\s*["']?\d{1,4}["']?)?\s*\)/gi,m,scanned=0;function add(v){var u=abs(s(v),base);if(!u||bad(u)||seen[u])return;seen[u]=1;out.push(u)}while((m=re.exec(source))!==null&&scanned++<24){var encoded=s(m[1]).replace(/-/g,"+").replace(/_/g,"/");while(encoded.length%4)encoded+="=";var decoded="";try{if(g&&typeof g.atob==="function")decoded=g.atob(encoded)}catch(_e){continue}if(!decoded||decoded.length>16384)continue;add(decoded.trim());var nested=urlsBasic(decoded,base);for(var i=0;i<nested.length;i++)add(nested[i]);if(out.length>=48)break}return out.slice(0,48)}
function decodedObfuscatedHls(html,pageUrl){var source=s(html).slice(0,1048576);if(!source||!/^https?:\/\//i.test(s(pageUrl)))return"";var hostname="";try{hostname=new URL(pageUrl).hostname||""}catch(_e){return""}var videoUrl="",dynamic=source.match(/\}\)\(["']([A-Za-z0-9+/=_-]{50,})["']\)/);if(dynamic&&source.indexOf("reverse().join")>=0){var encoded=dynamic[1].replace(/-/g,"+").replace(/_/g,"/"),binary="";try{if(g&&typeof g.atob==="function")binary=g.atob(encoded)}catch(_e){}if(binary){var hostHash=0;for(var hi=0;hi<hostname.length;hi++)hostHash=(hostHash+hostname.charCodeAt(hi))&255;var reversed=binary.split("").reverse().join(""),decoded="";for(var di=0;di<reversed.length;di++){var key=(0x3d+di*89+hostHash)&255;decoded+=String.fromCharCode(reversed.charCodeAt(di)^key)}if(/^https?:\/\//i.test(decoded)&&/\.m3u8(?:[?#]|$)/i.test(decoded)&&!/\/troll\//i.test(decoded))videoUrl=decoded}}if(!videoUrl){var legacy=/(?:var|let|const)\s+k=\[([0-9,\s]+)\],b=atob\(s\)[\s\S]*?return\s+\w+\}\)\(["']([A-Za-z0-9+/=_-]+)["']\)/g,match,scanned=0;while((match=legacy.exec(source))!==null&&scanned++<8){var keys=match[1].split(",").map(function(value){return parseInt(value.trim(),10)}).filter(function(value){return Number.isFinite(value)}).slice(0,64);if(!keys.length)continue;var enc=match[2].replace(/-/g,"+").replace(/_/g,"/"),bin="";try{if(g&&typeof g.atob==="function")bin=g.atob(enc)}catch(_e){continue}var dec="";for(var li=0;li<bin.length;li++)dec+=String.fromCharCode(bin.charCodeAt(li)^keys[li%keys.length]);if(/^https?:\/\//i.test(dec)&&/\.m3u8(?:[?#]|$)/i.test(dec)&&!/\/troll\//i.test(dec)){videoUrl=dec;break}}}return videoUrl}
function atobDecodedUrls(html,base){var t=s(html),out=[],seen={},re=/atob\s*\(\s*["']([A-Za-z0-9+/_=-]{24,20000})["']\s*\)/gi,m,count=0;while((m=re.exec(t))!==null&&count++<8){try{var raw=m[1].replace(/-/g,"+").replace(/_/g,"/");while(raw.length%4)raw+="=";var dec=g&&typeof g.atob==="function"?g.atob(raw):"";if(!dec||dec.length>65536)continue;var re2=/(?:src|href|data-src|data-url|data-api)=["']([^"']+)["']|(https?:\/\/[^"'<>\s]+)/gi,u,uc=0;while((u=re2.exec(dec))!==null&&uc++<32){var raw2=decodeEscapedUrl(u[1]||u[2]).replace(/[),;]+$/g,""),u2=abs(raw2,base);if(u2&&!bad(u2)&&!seen[u2]){seen[u2]=1;out.push(u2)}}}catch(_e){}}return out}
function serverUrls(html,base){var t=s(html).slice(0,524288),out=[],seen={};function add(raw){var v=decodeEscapedUrl(raw).replace(/\\\//g,"/").replace(/&amp;/gi,"&");if(!/^https?:\/\//i.test(v))return;var u=abs(v,base);if(!u||bad(u)||seen[u])return;seen[u]=1;out.push(u)}var block=t.match(/\b(?:SRV_MAP|srvMap|serverMap)\s*=\s*\{([\s\S]{0,60000}?)\}\s*[,;]/i);if(block){var re=/["'][^"']{1,80}["']\s*:\s*["']([^"']{1,1500})["']/g,m,count=0;while((m=re.exec(block[1]))!==null&&count++<80)add(m[1])}var attrs=/\bdata-srv-url\s*=\s*["']([^"']{1,1500})["']/gi,am,ac=0;while((am=attrs.exec(t))!==null&&ac++<40)add(am[1]);return out.slice(0,80)}
function urlsBasic(html,base){var out=[],seen={};function add(v){v=decodeEscapedUrl(v);var u=abs(v,base);if(!u||bad(u)||seen[u]||/\/troll\/master\.m3u8(?:[?#]|$)/i.test(u))return;seen[u]=1;out.push(u)}var t=htmlEntityJson(s(html)).split(String.fromCharCode(92)+"/").join("/"),res=[/(?:onclick|onmousedown)\s*=\s*["'][^"']{0,200}?(?:location\.href\s*=|location\.replace\(\s*|window\.open\(\s*)["']([^"']{1,600})["']/gi,/(?:href|src|data-src|data-url|data-api|data-file|data-stream|data-hls|data-m3u8|data-source|data-servers?|data-embed|data-player|data-video|data-link)=["']([^"']+)["']/gi, /["']?(?:file|src|source|sources?|url|metaApi|playerUrl|embedUrl|embed_url|streamUrl|stream_url|videoUrl|video_url|contentUrl|content_url|playlist|endpoint|apiUrl|api_url|ajaxUrl|ajax_url|hls|link|links|embed|embeds|iframe|iframeSrc|fileUrl|file_url)["']?\s*[:=]\s*["']([^"']+)["']/gi,/(?:fetch|axios\.get|\$\.get|\$\.getJSON)\s*\(\s*["']([^"']+)["']/gi,/(https?:\/\/[^"'<>\s]+(?:m3u8?|mpd|mp4|m4v|mov|mkv|webm|ts|m2ts|mpeg|mpg|ogv)(?=[?#"'<>\s]|$)(?:[?#][^"'<>\s]*)?)/gi],m;for(var i=0;i<res.length;i++)while((m=res[i].exec(t))!==null)add(m[1]);var deterministic=deterministicJsUrls(t,base);for(var j=0;j<deterministic.length;j++)add(deterministic[j]);var srv=serverUrls(t,base);for(var sv=0;sv<srv.length;sv++)add(srv[sv]);var decoded=atobDecodedUrls(t,base);for(var ad=0;ad<decoded.length;ad++)add(decoded[ad]);return out}
function urls(html,base){var out=[],seen={};function add(v){var u=abs(v,base);if(!u||bad(u)||seen[u]||/\/troll\/master\.m3u8(?:[?#]|$)/i.test(u))return;seen[u]=1;out.push(u)}var original=s(html),t=unpackPackedPlayer(original);if(t!==original){var packedRe=/https?:\/\/[^"'<>\s]+/gi,pm,packedSeen=0;while((pm=packedRe.exec(t))!==null&&packedSeen++<48){var pv=pm[0].replace(/[),;]+$/g,"");if(mediaExt(pv))add(pv)}}var obfuscated=decodedObfuscatedHls(t,base);if(obfuscated)add(obfuscated);var explicit=explicitPlayerPayloadUrls(t,base);if(explicit.length){for(var j=0;j<explicit.length;j++)add(explicit[j]);var transitionsEarly=transitionUrls(t,base);for(var te=0;te<transitionsEarly.length;te++)add(transitionsEarly[te]);return out}var basic=urlsBasic(t,base);for(var i=0;i<basic.length;i++)add(basic[i]);var transitions=transitionUrls(t,base);for(var ti=0;ti<transitions.length;ti++)add(transitions[ti]);return out}
function contextualSearchUrls(html,base,m,q){var src=s(html).slice(0,262144),re=/<a\b([^>]{1,2048})>([\s\S]{1,2048}?)<\/a\s*>/gi,out=[],seen={},scanned=0,contradicted=false,titles=[s(m&&m.title)].concat(Array.isArray(m&&m.aliases)?m.aliases:[]);while(scanned<400&&out.length<24){var hit=re.exec(src);if(!hit)break;scanned++;var href=hit[1].match(/\bhref\s*=\s*(["'])([^"']{1,1000})\1/i);if(!href)continue;var attrLabels=(hit[1].match(/\b(?:alt|title|aria-label)\s*=\s*["'][^"']{1,300}["']/gi)||[]).map(function(x){return x.replace(/^\w[\w-]*\s*=\s*["']|["']$/g," ")}).join(" ");var label=n(s(hit[2]).replace(/<[^>]{0,256}>/g," ")+" "+attrLabels);if(!label)continue;var u=abs(href[2],base);if(!u||bad(u)||seen[u])continue;var matched=false;for(var i=0;i<titles.length;i++){var term=n(titles[i]);if(term.length>=4&&(" "+label+" ").indexOf(" "+term+" ")>=0){matched=true;break}}var years=label.match(/\b(?:19|20)\d{2}\b/g)||[];if(years.length&&/\/(?:watch|movie|film|series|anime|episode)\//i.test(u)&&(!matched||(m&&m.year&&years.indexOf(String(m.year))<0)))contradicted=true;if(!matched)continue;if(q&&/^(?:tv|anime)$/.test(s(q.mediaType).toLowerCase())){var seasonLabel=label.match(/\b(?:saison|season)\s*0*(\d{1,3})\b/);if(seasonLabel&&Number(seasonLabel[1])!==Math.max(1,Number(q.season)||1))continue}if(m&&m.year&&years.length&&years.indexOf(String(m.year))<0)continue;seen[u]=1;out.push(u)}var filtered=episodeFilter(out,q);filtered.identityContradiction=contradicted;return filtered}
function episodeMarker(raw,q){var lane=s(q&&q.mediaType).toLowerCase(),wantedSeason=Math.max(1,Number(q&&q.season)||1),wantedEpisode=Math.max(1,Number(q&&q.episode)||1);if(lane!=="tv"&&lane!=="anime")return{marked:false,matches:true,strength:0};var value="";try{var parsed=new URL(s(raw),c.baseUrl+"/");value=decodeURIComponent((parsed.pathname||"")+(parsed.search||"")).toLowerCase()}catch(_e){return{marked:false,matches:true,strength:0}}var patterns=[{re:/[?&](?:season|s)=0*(\d{1,3})[^#]{0,120}?[&](?:episode|ep|e)=0*(\d{1,4})(?:[&#]|$)/i,strength:5},{re:/[?&](?:episode|ep|e)=0*(\d{1,4})[^#]{0,120}?[&](?:season|s)=0*(\d{1,3})(?:[&#]|$)/i,strength:5,reversed:true},{re:/(?:^|[-_/])s(?:eason|aison)?[-_ ]*0*(\d{1,3})[-_ /]*(?:e|ep|episode)[-_ ]*0*(\d{1,4})(?:[-_/.]|$)/i,strength:4},{re:/(?:season|saison)[-_ /]*0*(\d{1,3})[^?#]{0,80}?(?:episode|ep)[-_ /]*0*(\d{1,4})(?:[-_/.]|$)/i,strength:4},{re:/(?:^|[-_/])0*(\d{1,3})x0*(\d{1,4})(?:[-_/.]|$)/i,strength:4}];for(var i=0;i<patterns.length;i++){var row=patterns[i],match=value.match(row.re);if(!match)continue;var actualSeason=row.reversed?Number(match[2]):Number(match[1]),actualEpisode=row.reversed?Number(match[1]):Number(match[2]);return{marked:true,matches:actualSeason===wantedSeason&&actualEpisode===wantedEpisode,strength:row.strength}}var ep=value.match(/(?:^|[-_/])(?:episode|ep)[-_ ]*0*(\d{1,4})(?:[-_/.]|$)/i);if(ep)return{marked:true,matches:wantedSeason===1&&Number(ep[1])===wantedEpisode,strength:2};return{marked:false,matches:true,strength:0}}
function episodeFilter(rows,q){var out=[];for(var i=0;i<rows.length;i++){var marker=episodeMarker(rows[i],q);if(marker.marked&&!marker.matches)continue;out.push(rows[i])}return out}
function score(u,m,q){var z=n(u),titles=[s(m&&m.title)].concat(Array.isArray(m&&m.aliases)?m.aliases:[]),best=0;for(var ti=0;ti<titles.length;ti++){var w=n(titles[ti]),v=0;if(!w)continue;if(z.indexOf(w)>=0)v+=80;w.split(" ").filter(function(x){return x.length>2}).forEach(function(x){if(z.indexOf(x)>=0)v+=8});if(v>best)best=v}if(m.year&&z.indexOf(String(m.year))>=0)best+=20;var marker=episodeMarker(u,q);if(marker.marked&&marker.matches)best+=60+marker.strength*10;return best}
function unwrapTerminalUrl(u){var current=s(u);for(var pass=0;pass<3;pass++){var next="";try{var z=new URL(current),host=z.hostname.toLowerCase(),path=z.pathname;if(/(?:^|\.)pixeldrain\.(?:net|dev)$/.test(host)){var pm=path.match(/^\/u\/([A-Za-z0-9_-]{2,160})(?:\/|$)/i);if(pm){next="https://pixeldrain.net/api/file/"+pm[1]}}if(!next){var keys=["link","url","target","dest","destination","redirect","redirect_url"];for(var i=0;i<keys.length;i++){var raw=z.searchParams.get(keys[i]);if(!raw)continue;var candidate=s(raw);for(var d=0;d<2;d++){try{var decoded=decodeURIComponent(candidate);if(decoded===candidate)break;candidate=decoded}catch(_e){break}}if(/^https?:\/\//i.test(candidate)&&!bad(candidate)){next=candidate;break}}}}catch(_e){}if(!next||next===current)break;current=next}return current}
function transitionMatch(u,parent){if(!Array.isArray(c.transitionPrefixes)||!c.transitionPrefixes.length)return false;try{var a=new URL(u),b=new URL(parent);if(a.origin!==b.origin)return false;var value=(a.pathname||"/")+(a.search||"");for(var i=0;i<c.transitionPrefixes.length;i++){var prefix=s(c.transitionPrefixes[i]);if(prefix&&prefix!=="/"&&value.indexOf(prefix)===0)return true}return false}catch(_e){return false}}
function transitionUrls(html,base){if(!Array.isArray(c.transitionPrefixes)||!c.transitionPrefixes.length)return[];var source=s(html).replace(/&quot;|&#34;/gi,'"').replace(/&#39;|&apos;/gi,"'").replace(/&#47;|&#x2f;/gi,"/").replace(/\\\//g,"/"),out=[],seen={};function add(raw,prefix){raw=s(raw).replace(/[),;]+$/g,"");if(!raw)return;if(raw.charAt(0)!=="/"&&prefix.charAt(0)==="/")raw="/"+raw;var u=abs(raw,base);if(!u||seen[u]||!transitionMatch(u,base))return;seen[u]=1;out.push(u)}for(var pi=0;pi<c.transitionPrefixes.length&&out.length<48;pi++){var prefix=s(c.transitionPrefixes[pi]);if(!prefix||prefix==="/")continue;var needles=[prefix];if(prefix.charAt(0)==="/"&&prefix.length>1)needles.push(prefix.slice(1));for(var ni=0;ni<needles.length&&out.length<48;ni++){var needle=needles[ni],pos=0,hits=0;while(pos<source.length&&hits<24&&out.length<48){var at=source.indexOf(needle,pos);if(at<0)break;var end=at+needle.length;while(end<source.length&&end-at<1200&&/[A-Za-z0-9._~!$&'()*+,;=:@%/?#-]/.test(source[end]))end++;add(source.slice(at,end),prefix);pos=Math.max(end,at+needle.length);hits++}}}return out}
function playerScore(u,parent){if(media(u,"",""))return 1000;try{var a=new URL(u),b=new URL(parent),v=0,path=a.pathname+a.search;if(transitionMatch(u,parent))v+=140;var crossPlay=/(?:^|\/)(?:embed|player|video|watch|stream|playlist|movie|movies|film|films|series|episode|episodes|tv|anime|handoff|play|swish|media|token|file|source|sources|cdn|api|e|v)(?:[\/?#._-]|$)/i.test(path)||/(?:^|\.)(?:cdn|media|video|stream|player|embed|hls|token)/i.test(a.hostname);if(a.origin!==b.origin&&crossPlay)v+=80;if(/(?:^|[\/._-])(?:embed|player|video|watch|stream|playlist)(?:[\/?#._-]|$)|\/e\/|\/v\//i.test(path)&&a.pathname!=="/watchlist"&&a.pathname!=="/most-watched")v+=160;if(/(?:\/|^)(?:movie|movies|film|films|series|episode|episodes|tv|anime|shows?)(?:[\/?#._-]|$)/i.test(path))v+=120;if(/(?:\/|^)[^\/?#]*(?:src|source|player|embed)[^\/?#]*\.(?:php|json|html?)(?:[?#]|$)/i.test(path))v+=110;if(/(?:\/|^)(?:api|ajax|sources?|episodes?|servers?|links?|load|play)(?:[\/?#._-]|$)/i.test(path))v+=110;if(/[?&](?:id|vid|tmdb|imdb|key|token)=/i.test(a.search))v+=70;if(/[?&](?:to|next|dest|destination|redirect|redirect_url|target)=/i.test(a.search)){try{for(var qk of ["to","next","dest","destination","redirect","redirect_url","target"]){var qv=a.searchParams.get(qk);if(!qv)continue;var dec=s(qv);for(var qd=0;qd<2;qd++){try{var nx=decodeURIComponent(dec);if(nx===dec)break;dec=nx}catch(_e){break}}if(/^(?:https?:\/\/|\/)/i.test(dec)&&/(?:^|\/)(?:embed|player|video|watch|stream|playlist|movie|movies|film|films|series|episode|episodes|tv|anime|play|handoff|e|v)(?:[\/?#._-]|$)/i.test(dec)){v+=140;break}}}catch(_e){}}for(var key of a.searchParams.keys())if(/^(?:video|videoid|video_id|file|fileid|file_id|embed|embedid|embed_id|player|playerid|player_id|stream|streamid|stream_id|source|sourceid|source_id|playback)$/i.test(key)){v+=140;break}if(/(?:dailymotion|lecteurvideo|sharecloudy|sibnet|vidmoly|vidzy|streamtape|sendvid|vidoza|uqload|voe)/i.test(a.hostname))v+=220;if(a.pathname==="/movies"||a.pathname==="/tv"||a.pathname==="/watchlist"||a.pathname==="/most-watched")v=0;return v}catch(_){return-1}}
function htmlAttr(tag,name){var source=s(tag),key=s(name);if(!/^[A-Za-z][A-Za-z0-9_-]*$/.test(key))return"";var quoted=source.match(new RegExp("\\b"+key+"\\s*=\\s*([\\\"'])([\\s\\S]*?)\\1","i"));if(quoted)return quoted[2].replace(/&quot;/gi,'"').replace(/&#39;/gi,"'").replace(/&amp;/gi,"&");var bare=source.match(new RegExp("\\b"+key+"\\s*=\\s*([^\\s>]+)","i"));return bare?bare[1]:""}
function playerForm(html,pageUrl){var source=s(html).slice(0,524288);if(!source||!/^https?:\/\//i.test(s(pageUrl)))return null;var forms=/<form\b([^>]*)>([\s\S]*?)<\/form\s*>/gi,m,scanned=0;while((m=forms.exec(source))!==null&&scanned++<8){var attrs=m[1]||"";if(htmlAttr(attrs,"id").toUpperCase()!=="F1")continue;var method=htmlAttr(attrs,"method").toUpperCase();if(method&&method!=="POST")continue;var page,target;try{page=new URL(pageUrl);target=new URL(htmlAttr(attrs,"action")||page.toString(),page.toString())}catch(_e){return null}if(!/^https?:$/i.test(target.protocol)||target.origin!==page.origin)return null;var pairs=[],inputs=m[2].match(/<input\b[^>]*>/gi)||[],hasFile=false;for(var i=0;i<inputs.length&&i<32;i++){var type=htmlAttr(inputs[i],"type").toLowerCase();if(type&&type!=="hidden")continue;var name=htmlAttr(inputs[i],"name");if(!/^[A-Za-z0-9_.:-]{1,64}$/.test(name))continue;var value=htmlAttr(inputs[i],"value").slice(0,2048);if(name==="file_code")hasFile=true;pairs.push(encodeURIComponent(name)+"="+encodeURIComponent(value))}if(!hasFile){var code=page.pathname.split("/").filter(Boolean).pop()||"";if(/^[A-Za-z0-9_-]{3,160}$/.test(code))pairs.push("file_code="+encodeURIComponent(code))}if(!pairs.length)return null;target.hash="";return{url:target.toString(),body:pairs.join("&")}}return null}
function documentForms(html,pageUrl){var source=htmlEntityJson(s(html)).slice(0,786432),out=[],seen={};if(!source||!/^https?:\/\//i.test(s(pageUrl)))return out;var forms=/<form\b([^>]*)>([\s\S]*?)<\/form\s*>/gi,m,scanned=0;while((m=forms.exec(source))!==null&&scanned++<20&&out.length<8){var attrs=m[1]||"",method=(htmlAttr(attrs,"method")||"GET").toUpperCase();if(method!=="GET"&&method!=="POST")continue;var page,target;try{page=new URL(pageUrl);target=new URL(htmlAttr(attrs,"action")||page.toString(),page.toString())}catch(_e){continue}if(!/^https?:$/i.test(target.protocol)||target.origin!==page.origin)continue;var pairs=[],signals=0,inputs=m[2].match(/<input\b[^>]*>/gi)||[];for(var i=0;i<inputs.length&&i<40;i++){var type=htmlAttr(inputs[i],"type").toLowerCase();if(type&&type!=="hidden"&&type!=="submit")continue;var name=htmlAttr(inputs[i],"name");if(!/^[A-Za-z0-9_.:-]{1,64}$/.test(name))continue;var value=htmlAttr(inputs[i],"value").slice(0,2048);if(/(?:id|token|hash|key|file|source|stream|episode|server|link|player|movie|series|show|type|tmdb|bd|x)/i.test(name))signals++;if(type!=="submit")pairs.push(encodeURIComponent(name)+"="+encodeURIComponent(value))}var signature=(target.pathname+" "+htmlAttr(attrs,"id")+" "+htmlAttr(attrs,"class")).toLowerCase();if(/(?:api|ajax|source|stream|player|embed|link|server|cache|load|episode|video|\/go(?:[/?#]|$))/i.test(signature))signals+=2;if(signals<2||!pairs.length)continue;target.hash="";var params=pairs.join("&");if(method==="GET")target.search=target.search?target.search+"&"+params:params;var key=target.toString()+"|"+method;if(seen[key])continue;seen[key]=1;out.push({url:target.toString(),body:method==="POST"?params:"",method:method})}return out}
async function postPlayerForm(form,ref){if(!form||!form.url)return null;var method=s(form.method||"POST").toUpperCase();if(method!=="GET"&&method!=="POST")return null;var a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs);try{var headers=Object.assign({Accept:"text/html,application/xhtml+xml,*/*;q=0.8"},hdr(ref,form.url)),init={method:method,headers:headers,redirect:"follow",signal:a.signal};if(method==="POST"){headers["Content-Type"]="application/x-www-form-urlencoded";init.body=form.body||""}var r=await g.fetch(form.url,init);if(!r||!r.ok)return null;saveCookies(r.url||form.url,r.headers);var finalUrl=s(r.url||form.url),type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",disposition=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-disposition")):"",contentRange=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-range")):"",proof=mediaProof(finalUrl,type,"",disposition),body="";if(proof)body="";else if((Number(r.status)===206||contentRange)&&!/(?:text\/|application\/(?:json|javascript|xml))/i.test(type)){proof="range"}else body=await r.text();if(!proof&&typeof body==="string"&&body.length<12000){var nav=documentRedirect(body,finalUrl);if(nav){var followed=await req(nav,false,ref||finalUrl,0);if(followed)return followed}}return{body:body,url:finalUrl,type:type,disposition:disposition,contentRange:contentRange,status:r.status,proof:proof}}catch(_e){return null}finally{clearTimeout(timer)}}
function playerRouteVariants(raw){var out=[];try{var parsed=new URL(s(raw)),original=parsed.toString(),next=s(parsed.pathname).replace(/^\/(?:embed|e|f|d|file|download)\/([^/?#]+)\/?$/i,"/v/$1");if(!next||next===parsed.pathname)return out;parsed.pathname=next;parsed.hash="";var value=parsed.toString();if(value!==original&&!bad(value))out.push(value)}catch(_e){}return out}
function htmlEntityJson(raw){return s(raw).replace(/&quot;|&#34;/gi,'"').replace(/&#39;|&apos;|&#x27;/gi,"'").replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function contractScalar(v){if(typeof v!=="string"&&typeof v!=="number"&&typeof v!=="boolean")return null;var x=s(v);if(!x||x.length>160||/<redacted>/i.test(x))return null;return x}
function contractTargetMatches(raw,probe,page){try{var got=new URL(s(raw),page),origin=s(probe&&probe.origin).replace(/\/$/,""),wanted=new URL(s(probe&&probe.route),origin+"/");return got.origin===wanted.origin&&got.pathname===wanted.pathname}catch(_e){return false}}
function contractFixtureCompatible(params,q){if(!params||typeof params!=="object"||Array.isArray(params))return false;function val(names){for(var i=0;i<names.length;i++){var k=names[i];if(Object.prototype.hasOwnProperty.call(params,k))return s(params[k])}return""}var tmdb=val(["tmdb","tmdbId","tmdb_id"]),want=s(q&&q.tmdbId||q&&q.id);if(tmdb&&want&&tmdb!==want)return false;var type=val(["type","mediaType","media_type"]).toLowerCase(),lane=s(q&&q.mediaType||q&&q.type||"movie").toLowerCase();if(type&&lane){if(lane==="anime"){if(type!=="anime"&&type!=="tv")return false}else if(type!==lane)return false}var year=val(["year"]),wantYear=s(q&&q.year);if(year&&wantYear&&year!==wantYear)return false;var season=val(["season"]),wantSeason=s(q&&q.season);if(season&&wantSeason&&season!==wantSeason)return false;var episode=val(["episode","ep"]),wantEpisode=s(q&&q.episode);if(episode&&wantEpisode&&episode!==wantEpisode)return false;return true}
function collectContractPayloads(value,probe,page,q,out,depth){if(depth>5||!value||typeof value!=="object"||out.length>=12)return;var keys=Object.keys(value).slice(0,80),endpoint="";for(var i=0;i<keys.length;i++){var lk=keys[i].toLowerCase();if(!/^(?:rest|url|endpoint|api|route|resolver)$/.test(lk))continue;var candidate=contractScalar(value[keys[i]]);if(candidate&&contractTargetMatches(candidate,probe,page)){endpoint=candidate;break}}if(endpoint){var containers=["params","body","data","query","payload","request"],params=null;for(var ci=0;ci<containers.length;ci++){var row=value[containers[ci]];if(row&&typeof row==="object"&&!Array.isArray(row)){params=row;break}}if(params){var wanted=Array.isArray(probe.requestKeys)?probe.requestKeys:[],safe={},ok=wanted.length>0;for(var wi=0;wi<wanted.length;wi++){var name=s(wanted[wi]);if(!/^[A-Za-z][A-Za-z0-9_-]{0,47}$/.test(name)||/(?:api[_-]?key|token|auth|signature|secret|password|cookie|session|nonce|hash)/i.test(name)||!Object.prototype.hasOwnProperty.call(params,name)){ok=false;break}var scalar=contractScalar(params[name]);if(scalar==null){ok=false;break}safe[name]=scalar}if(ok&&contractFixtureCompatible(safe,q))out.push({endpoint:endpoint,params:safe})}}for(var j=0;j<keys.length&&out.length<12;j++){var child=value[keys[j]];if(child&&typeof child==="object")collectContractPayloads(child,probe,page,q,out,depth+1)}}
function contractConfigs(html,page,probe,q){var source=s(html).slice(0,786432),out=[],seen={},re=/\bdata-[A-Za-z0-9_-]+\s*=\s*(["'])([\s\S]*?)\1/gi,m,scanned=0;while((m=re.exec(source))!==null&&scanned++<80&&out.length<12){var decoded=htmlEntityJson(m[2]);if(!decoded||decoded[0]!=="{"&&decoded[0]!=="[")continue;try{var parsed=JSON.parse(decoded),rows=[];collectContractPayloads(parsed,probe,page,q,rows,0);for(var i=0;i<rows.length;i++){var fp=rows[i].endpoint+"|"+JSON.stringify(rows[i].params);if(!seen[fp]){seen[fp]=1;out.push(rows[i])}}}catch(_e){}}return out}
async function contractRequest(probe,row,mode,page){if(!probe||!row||!row.endpoint)return null;var originBase=s(probe.origin).replace(/\/$/,""),u=abs(row.endpoint,originBase+"/");if(!u||bad(u)||!contractTargetMatches(u,probe,page))return null;var method=mode==="GET"?"GET":"POST",bodyKind=mode==="POST_JSON"?"json":mode==="POST_FORM"?"form":"none",headers=Object.assign({Accept:"application/json,text/plain,text/html,*/*"},hdr(page,u)),init={method:method,redirect:"follow",headers:headers},params=row.params||{};if(method==="GET"){var target=String(u),hash="",hi=target.indexOf("#");if(hi>=0){hash=target.slice(hi);target=target.slice(0,hi)}var qi=target.indexOf("?"),root=qi>=0?target.slice(0,qi):target,baseQ=qi>=0?target.slice(qi+1):"",pairs=[];if(baseQ)pairs.push(baseQ);Object.keys(params).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(s(params[k])))});u=root+(pairs.length?"?"+pairs.join("&"):"")+hash}else if(bodyKind==="json"){headers["Content-Type"]="application/json";init.body=JSON.stringify(params)}else if(bodyKind==="form"){headers["Content-Type"]="application/x-www-form-urlencoded";var pairs=[];Object.keys(params).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(s(params[k]))) });init.body=pairs.join("&")}else return null;var fp=method+"|"+u+"|"+s(init.body);if(P[fp])return null;P[fp]=1;var a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs);init.signal=a.signal;try{var response=await g.fetch(u,init);if(!response||!response.ok)return null;saveCookies(response.url||u,response.headers);var finalUrl=s(response.url||u),type=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-type")):"",disposition=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-disposition")):"",proof=mediaProof(finalUrl,type,"",disposition),body=null;if(proof==="extension"){if(mediaType(type))proof="mime";else if(mediaDisposition(disposition))proof="disposition";else proof=""}if(proof)body="";else if(/application\/(?:[^;]+\+)?json/i.test(type)){try{body=await response.json()}catch(_e){body=await response.text()}}else body=await response.text();return{body:body,url:finalUrl,type:type,disposition:disposition,status:response.status,proof:proof,contractProbe:true}}catch(_e){return null}finally{clearTimeout(timer);try{a.abort()}catch(_e){}}}
async function probeCurrentContracts(html,page,q){var probes=Array.isArray(c.contractProbes)?c.contractProbes:[],docs=[];for(var pi=0;pi<probes.length&&docs.length<6;pi++){var probe=probes[pi];if(!probe||probe.executable===true||probe.proofAuthority!==false||probe.executionAuthority!==false)continue;var rows=contractConfigs(html,page,probe,q);for(var ri=0;ri<rows.length&&docs.length<6;ri++){var methods=Array.isArray(probe.methodCandidates)?probe.methodCandidates:[],modes=[];if(methods.indexOf("POST")>=0){var kinds=Array.isArray(probe.bodyKindCandidates)?probe.bodyKindCandidates:[];if(kinds.indexOf("form")>=0)modes.push("POST_FORM");if(kinds.indexOf("json")>=0)modes.push("POST_JSON")}if(methods.indexOf("GET")>=0)modes.push("GET");for(var mi=0;mi<modes.length&&docs.length<6;mi++){var doc=await contractRequest(probe,rows[ri],modes[mi],page);if(doc)docs.push(doc)}}}return docs}
function isMissingPage(u,body){try{var x=new URL(s(u)),path=s(x.pathname).toLowerCase(),search=s(x.search).toLowerCase();if(/(?:^|\/)(?:not-?found|page-?not-?found|page-?introuvable|introuvable|404)(?:\.php|\/|$)/i.test(path))return true;if(/[?&](?:p|page|error|code|status)=404(?:&|$)/i.test(search))return true}catch(_e){}var source=s(body).slice(0,262144),title=(source.match(/<title[^>]*>([\s\S]{0,200}?)<\/title>/i)||[])[1]||"";return /(?:^|\W)(?:404(?:\W|$)|page\s+not\s+found|not\s+found|page\s+introuvable|introuvable|aucun\s+r[eé]sultat|no\s+results?)/i.test(title)}
function followable(u,parent){if(bad(u))return false;if(media(u,"",""))return true;try{var a=new URL(u),b=new URL(parent),host=a.hostname.toLowerCase(),path=(a.pathname+a.search).toLowerCase();if(/(?:^|\.)(?:t\.me|telegram\.me|telegram\.org|facebook\.com|fb\.com|instagram\.com|twitter\.com|x\.com|youtube\.com|youtu\.be|whatsapp\.com|whatsapp\.net|pinterest\.com|reddit\.com|linkedin\.com|tumblr\.com|vk\.com|discord\.com|discord\.gg|play\.google\.com|apps\.apple\.com|itunes\.apple\.com|github\.com|githubusercontent\.com|gitlab\.com|bitbucket\.org|cinextream\.cc|embedbandit\.com|multiembed\.mov|embed\.vidrift\.net|stellarconductornexus\.com|googleapis\.com|gstatic\.com|google-analytics\.com|googletagmanager\.com|cloudflareinsights\.com|jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare\.com|bootstrapcdn\.com|jquery\.com|w3\.org|schema\.org|creativecommons\.org|gnu\.org|mozilla\.org|wikipedia\.org|wordpress\.org)$/i.test(host))return false;if(a.origin!==b.origin&&/(?:^|\/)(?:send|sharer|share|intent|download|redirect|out|signup|register|login|signin|sign-in|logout|privacy|terms|dmca|contact|about|help|docs?|licen[cs]e|cookies?|legal|pricing)(?:[/?#._-]|$)/i.test(path))return false;if(/\/(?:feed|comments?\/feed|wp-json\/oembed|assets?|static|images?|icons?|fonts?)(?:[/?#.-]|$)/i.test(path))return false;if(/\.(?:css|js|jpe?g|png|gif|webp|svg|avif|ico|woff2?|ttf)(?:[?#]|$)/i.test(path))return false;var rootOnly=(a.pathname==="/"||a.pathname==="")&&!a.search&&!a.hash;if(rootOnly&&a.origin!==b.origin)return false;return playerScore(u,parent)>=80}catch(_){return false}}
/* Named source-owned reader budget must not be consumed by unrelated
   anchors merely because their URL contains /video/ or /watch/. A reader
   can advertise documentation/ad links as well as a genuinely nested player.
   Follow only structural player/video attributes and explicitly declared
   playback links. This is a traversal priority, never an identity/media
   proof, and the general provider resolver is deliberately unchanged. */
function namedReaderEvidenceUrls(body,page){
 var source=s(body).slice(0,262144),out=[],seen={};
 function add(value){
  var u=abs(s(value),page);if(!u||bad(u)||seen[u])return;
  seen[u]=1;out.push(u);
 }
 var tags=/<(?:iframe|video|source|embed)\b[^>]{0,2048}>/gi,tag,m,scanned=0;
 while((m=tags.exec(source))!==null&&scanned++<72){
  tag=m[0];add(htmlAttr(tag,"src"));add(htmlAttr(tag,"data-src"));
  add(htmlAttr(tag,"data-url"));add(htmlAttr(tag,"data-file"));
 }
 /* A deliberate player/server link, rather than an arbitrary article or
    external documentation anchor, may transition into a player iframe. */
 var anchors=/<a\b[^>]{0,2048}>/gi,anchor,checked=0;
 while((m=anchors.exec(source))!==null&&checked++<100){
  anchor=m[0];
  var role=[htmlAttr(anchor,"class"),htmlAttr(anchor,"id"),
    htmlAttr(anchor,"role"),htmlAttr(anchor,"data-player"),
    htmlAttr(anchor,"data-server")].join(" ");
  if(/(?:player|stream|server|source|embed|lecteur|play-button)/i.test(role))
   add(htmlAttr(anchor,"href")||htmlAttr(anchor,"data-href"));
  /* Inline server-menu handlers such as onclick="go('https://host/embed/...')"
     expose deliberate player alternatives. Only player/embed/stream/watch
     routes qualify; arbitrary inline URLs stay ignored. */
  var handler=htmlAttr(anchor,"onclick");
  if(handler&&out.length<64){
   var handlerUrl=/\bhttps?:\/\/[^"'()<>\s]{6,1200}/gi,hu,handlerCount=0;
   while((hu=handlerUrl.exec(handler))!==null&&handlerCount++<4){
    var candidate=s(hu[0]).replace(/[),;]+$/g,"");
    if(/(?:\/(?:embed|player|stream|watch|playlist|e|v)\/|\/(?:embed|player|stream|watch)(?:[?#/]|$))/i.test(candidate))add(candidate);
   }
  }
 }
 /* Literal player-API URLs and direct media remain provisional candidates.
    HTTP and segment bytes are still checked by terminal verification. */
 var scripted=/(?:\b(?:file|source|stream|videoUrl|video_url|playUrl|iframeUrl|embedUrl)\s*[:=]\s*)(["'])(https?:\/\/[^"'<>\s]{6,1200})\1/gi;
 while((m=scripted.exec(source))!==null&&out.length<64)add(m[2]);
 var redirects=/(?:\b(?:window\.)?location(?:\.href)?\s*=\s*)(["'])(https?:\/\/[^"'<>\s]{6,1200})\1/gi;
 while((m=redirects.exec(source))!==null&&out.length<64)add(m[2]);
 var srv=serverUrls(source,page);
 for(var si=0;si<srv.length&&si<64;si++)add(srv[si]);
 var all=urls(source,page).concat(normalizedPlayers(source,page)),ignored=0;
 for(var i=0;i<all.length&&i<200;i++){
  if(mediaExt(all[i]))add(all[i]);
  else if(!seen[all[i]])ignored++;
 }
 /* A single bounded causal event per document, no URL or host persisted.
    "Unowned" means no page-level player declaration, not host OFF. */
 if(ignored>0)brainCausal("source_owned_named_reader_unowned_links_ignored");
 return out.slice(0,64);
}
function unique(rows){var out=[],seen={};for(var i=0;i<rows.length;i++){var row=rows[i],u=s(row&&row.url);if(!u)continue;if(seen[u]!=null){if(row&&row.direct===true)out[seen[u]].direct=true;continue}seen[u]=out.length;out.push(row)}return out}
/* NIAKVIO_TYPED_HOST_PLAYER_LEGO_V1
   Static Video.js player.src() contracts only. An advertised type is a probe
   hint, never a playable/direct claim. No remote JavaScript is evaluated. */
function typedHosterSources(html,page,q){
 var source=s(html).slice(0,262144),scripts=[],scriptRe=/<script\b[^>]{0,2048}>([\s\S]{0,65536}?)<\/script\b[^>]*>/gi,match,count=0;
 while((match=scriptRe.exec(source))!==null&&count++<24)scripts.push(match[1]);
 if(!scripts.length&&source.indexOf("<")<0)scripts.push(source.slice(0,65536));
 var out=[],seen={};
 function codeMask(code){
  var chars=code.split(""),quote="",escaped=false,line=false,block=false;
  for(var i=0;i<chars.length;i++){
   var ch=code[i],next=code[i+1];
   if(line){chars[i]=" ";if(ch==="\n"||ch==="\r")line=false;continue}
   if(block){chars[i]=" ";if(ch==="*"&&next==="/"){chars[i+1]=" ";i++;block=false}continue}
   if(quote){chars[i]=" ";if(escaped)escaped=false;else if(ch==="\\")escaped=true;else if(ch===quote)quote="";continue}
   if(ch==="/"&&next==="/"){chars[i]=" ";chars[++i]=" ";line=true;continue}
   if(ch==="/"&&next==="*"){chars[i]=" ";chars[++i]=" ";block=true;continue}
   if(ch==='"'||ch==="'"||ch==="\`"){quote=ch;chars[i]=" "}
  }
  return chars.join("");
 }
 for(var si=0;si<scripts.length&&out.length<6;si++){
  var code=scripts[si],mask=codeMask(code),calls=/\b[A-Za-z_$][A-Za-z0-9_$]*\s*\.\s*src\s*\(/g,m,scanned=0;
  while((m=calls.exec(mask))!==null&&scanned++<16&&out.length<6){
   var open=m.index+m[0].lastIndexOf("("),args=jsCallArgs(code,open);
   if(args.length!==1)continue;
   var arg=s(args[0]),objects=[];
   if(arg[0]==="{"&&arg[arg.length-1]==="}")objects=[arg];
   else if(arg[0]==="["&&arg[arg.length-1]==="]"){
    var objRe=/\{[^{}]{1,640}\}/g,hit;
    while((hit=objRe.exec(arg))!==null&&objects.length<12)objects.push(hit[0]);
   }
   for(var oi=0;oi<objects.length&&out.length<6;oi++){
    var row=objects[oi],
     srcMatch=row.match(/(?:^|[,{\s])(?:["']?src["']?)\s*:\s*(["'])([^"'<>]{1,1600})\1/i),
     typeMatch=row.match(/(?:^|[,{\s])(?:["']?type["']?)\s*:\s*(["'])([^"'<>]{1,100})\1/i);
    if(!srcMatch||!typeMatch||!(/^(?:video\/(?:mp4|webm|ogg)|application\/(?:vnd\.apple\.mpegurl|x-mpegurl|dash\+xml))$/i.test(s(typeMatch[2]))))continue;
    var u=abs(srcMatch[2],page);if(!u||bad(u)||seen[u]||!externalScriptOwned(u,u))continue;/* Never fetch literal IPv6 private/link-local targets through a media hint. */try{if(new URL(u).hostname.charAt(0)==="[")continue}catch(_e){continue}
    var marker=episodeMarker(u,q);if(marker.marked&&!marker.matches)continue;
    seen[u]=1;out.push(u);
   }
  }
 }
 return out;
}
function normalizedPlayers(body,page){var out=[],seen={};function add(u){u=abs(u,page);if(!u||bad(u)||seen[u])return;seen[u]=1;out.push(u)}var h="";try{h=new URL(page).hostname.toLowerCase()}catch(_){}if(/(?:^|\.)dailymotion\.com$/.test(h)){var t=s(body),res=[/(?:videoId|video_id|video)\s*["']?\s*[:=]\s*["']([a-zA-Z0-9]+)["']/g,/\/video\/([a-zA-Z0-9]+)/g],m;for(var i=0;i<res.length;i++)while((m=res[i].exec(t))!==null)add("https://www.dailymotion.com/embed/video/"+m[1])}return out}
/* NIAKVIO_SOURCE_OWNED_READER_PLAY_API_V1
   Some named readers keep only a short-lived token and a server list in the
   document, then mint a media URL from their own same-origin play endpoint.
   Read that declared contract statically, call the same-origin endpoint for a
   bounded set of named servers, and keep every result provisional until the
   ordinary manifest/segment byte proof accepts it. No remote JS runs. */
function readerPlaySpace(ch){var code=ch.charCodeAt(0);return code===32||code===9||code===10||code===13}
function readerPlayConfig(source){
 if(source.indexOf("api.php?a=play&ref=")<0||source.indexOf("encodeURIComponent(Q.t)")<0)return null;
 var at=-1,search=0;
 while(search<source.length){
  var p=source.indexOf("Q",search);if(p<0)break;search=p+1;
  if(p>0&&/[A-Za-z0-9_$]/.test(source.charAt(p-1)))continue;
  var k=p+1;while(k<source.length&&readerPlaySpace(source.charAt(k)))k++;
  if(source.charAt(k)!=="=")continue;
  k++;while(k<source.length&&readerPlaySpace(source.charAt(k)))k++;
  if(source.charAt(k)==="{"){at=k;break}
 }
 if(at<0)return null;
 var depth=0,inString=false,escaped=false,end=-1;
 for(var i=at;i<source.length&&i<at+300000;i++){
  var code=source.charCodeAt(i);
  if(inString){
   if(escaped)escaped=false;
   else if(code===92)escaped=true;
   else if(code===34)inString=false;
   continue;
  }
  if(code===34)inString=true;
  else if(code===123)depth++;
  else if(code===125){depth--;if(depth===0){end=i;break}}
 }
 if(end<0)return null;
 var parsed=null;try{parsed=JSON.parse(source.slice(at,end+1))}catch(_e){return null}
 if(!parsed||typeof parsed!=="object"||typeof parsed.t!=="string"||!parsed.t||parsed.t.length>4096)return null;
 var servers=parsed.ssr&&Array.isArray(parsed.ssr.servers)?parsed.ssr.servers:(Array.isArray(parsed.servers)?parsed.servers:[]);
 return{token:parsed.t,servers:servers};
}
async function namedReaderPlayApiRows(body,page,firstOnly){
 var source=s(body).slice(0,262144),config=readerPlayConfig(source);
 if(!config)return[];
 var lower=source.toLowerCase(),baseAt=lower.indexOf("<base"),baseTag="";
 if(baseAt>=0){var baseEnd=source.indexOf(">",baseAt);if(baseEnd>baseAt&&baseEnd-baseAt<600)baseTag=source.slice(baseAt,baseEnd+1)}
 var baseHref=baseTag?htmlAttr(baseTag,"href"):"";
 var base=baseHref?abs(baseHref,page):page;
 var api=base?abs("api.php",base):"";
 if(!api||bad(api)||origin(api)!==origin(page))return[];
 var rows=[],seen={},tokens=[],seenToken={};
 for(var ti=0;ti<config.servers.length&&tokens.length<4;ti++){
  var tk=s((config.servers[ti]||{}).ref);
  if(!tk||tk.length>4096||seenToken[tk])continue;
  seenToken[tk]=1;tokens.push(tk);
 }
 var attempt=async function(token){
  var target=api+"?a=play&ref="+encodeURIComponent(token)+"&t="+encodeURIComponent(config.token);
  var abort=new AbortController(),timer=setTimeout(function(){try{abort.abort()}catch(_e){}},Math.max(Number(c.timeoutMs)||9000,14000));
  try{
   var headers=Object.assign({Accept:"application/json,text/plain,*/*","X-Requested-With":"XMLHttpRequest","Sec-Fetch-Dest":"empty","Sec-Fetch-Mode":"cors","Sec-Fetch-Site":"same-origin"},hdr(page,target));
   var response=await g.fetch(target,{method:"GET",redirect:"follow",headers:headers,signal:abort.signal});
   if(!response||!response.ok)return[];
   saveCookies(response.url||target,response.headers);
   var type=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-type")):"";
   var lowerType=type.toLowerCase();
   if(lowerType&&lowerType.indexOf("json")<0&&lowerType.indexOf("text/plain")<0)return[];
   var raw=await response.text();
   if(!raw||raw.length>200000)return[];
   var payload=null;try{payload=JSON.parse(raw)}catch(_e){return[]}
   if(!payload||typeof payload!=="object")return[];
   var values=[payload.url,payload.file,payload.src,payload.stream,payload.source].filter(function(v){return typeof v==="string"&&v.length>=2&&v.length<=1600});
   if(Array.isArray(payload.sources))for(var si=0;si<payload.sources.length&&si<8;si++){
    var item=payload.sources[si];
    if(typeof item==="string")values.push(item);
    else if(item&&typeof item.url==="string")values.push(item.url);
    else if(item&&typeof item.file==="string")values.push(item.file);
   }
   var got=[];
   for(var vi=0;vi<values.length;vi++){
    var candidate=abs(values[vi],page);
    if(!candidate||bad(candidate)||got.indexOf(candidate)>=0)continue;
    got.push(candidate);
    if(firstOnly&&got.length)break;
   }
   return got;
  }catch(_e){return[]}finally{clearTimeout(timer);try{abort.abort()}catch(_e){}}
 };
 if(firstOnly&&tokens.length){
  rows=await new Promise(function(resolveFirst){
   var pending=Math.min(tokens.length,2),settled=false;
   var done=function(got){
    if(settled)return;
    if(got&&got.length){settled=true;resolveFirst(got);return}
    pending--;
    if(pending<=0){settled=true;resolveFirst([])}
   };
   for(var fi=0;fi<pending;fi++)(function(token){attempt(token).then(done,function(){done([])})})(tokens[fi]);
  });
 }else{
  for(var i=0;i<tokens.length&&rows.length<6;i++){
   var got=await attempt(tokens[i]);
   for(var gi=0;gi<got.length&&rows.length<6;gi++){
    if(seen[got[gi]])continue;
    seen[got[gi]]=1;rows.push(got[gi]);
   }
  }
 }
 if(rows.length)brainCausal("source_owned_named_reader_play_api");
 return rows;
}

async function dleLiveSearchUrls(title){
 var api=abs("/engine/ajax/search.php",c.baseUrl+"/");if(!api||bad(api))return[];
 var h=Object.assign({},hdr(c.baseUrl+"/",api),{"Content-Type":"application/x-www-form-urlencoded; charset=UTF-8","X-Requested-With":"XMLHttpRequest","Accept":"text/html, */*; q=0.01"});
 try{var r=await g.fetch(api,{method:"POST",redirect:"follow",headers:h,body:"query="+encodeURIComponent(title)+"&page=1"});if(!r||!r.ok)return[];saveCookies(r.url||api,r.headers);var raw=await r.text();if(!raw||raw.length>300000)return[];return urls(raw,r.url||api)}catch(_e){return[]}
}
async function dleEpisodesApiUrls(page,body,q){
 var lane=s(q&&q.mediaType).toLowerCase();if(lane!=="tv"&&lane!=="anime")return[];
 if(!/manga_episodes_api/i.test(body))return[];
 var idm=body.match(/data-(?:news|post)[-_]?id\s*=\s*["']?(\d{1,12})/i)||body.match(/[?&](?:newsid|id)=(\d{1,12})/i);if(!idm)return[];
 var api=abs("/engine/ajax/manga_episodes_api.php?id="+encodeURIComponent(idm[1]),c.baseUrl+"/");if(!api||bad(api))return[];
 var h=Object.assign({},hdr(page,api),{"X-Requested-With":"XMLHttpRequest","Accept":"application/json, text/javascript, */*; q=0.01"});
 try{
  var r=await g.fetch(api,{method:"GET",redirect:"follow",headers:h});if(!r||!r.ok)return[];saveCookies(r.url||api,r.headers);
  var payload=null;try{payload=JSON.parse(await r.text())}catch(_e){return[]}
  var ep=String(Math.max(1,Number(q.episode)||1)),season=String(Math.max(1,Number(q.season)||1));
  var pick=function(node,depth){if(!node||typeof node!=="object"||depth>4)return null;if(Object.prototype.hasOwnProperty.call(node,ep)&&node[ep]&&typeof node[ep]==="object")return node[ep];var ks=["vf","vostfr","VF","VOSTFR","data","episodes",season,"season-"+season,"s"+season];for(var i=0;i<ks.length;i++)if(Object.prototype.hasOwnProperty.call(node,ks[i])){var got=pick(node[ks[i]],depth+1);if(got)return got}return null};
  var chosen=pick(payload,0);if(!chosen)return[];
  var rows=[];try{rows=jsonUrls(chosen,api,0,[],{})}catch(_e){rows=[]}
  if(!rows.length)rows=urls(JSON.stringify(chosen),api);
  return rows;
 }catch(_e){return[]}
}
function packerDecodeTexts(raw){
 var src=s(raw).slice(0,262144),out=[],re=/eval\(function\(p,a,c,k,e,d\)\{[\s\S]{0,600}?\}\('([\s\S]*?)',([0-9]+),([0-9]+),'([\s\S]*?)'\.split\('\|'\)/gi,m;
 while((m=re.exec(src))!==null){
  var p=m[1],radix=parseInt(m[2],10),count=parseInt(m[3],10),keys=m[4].split('|');
  if(!(radix>=2&&radix<=62)||!(count>0&&count<=4096))continue;
  for(var c=count-1;c>=0;c--){var token=c.toString(radix);if(!keys[c])continue;try{p=p.replace(new RegExp('\\b'+token+'\\b','g'),keys[c])}catch(_e){}}
  p=p.replace(/\\'/g,"'").replace(/\\"/g,'"').replace(/\\\//g,'/').replace(/&amp;/g,'&');
  out.push(p);
 }
 return out.slice(0,4);
}
function decodedMediaUrls(raw,base){
 var source=s(raw).slice(0,262144),texts=[source.replace(/\\\//g,'/').replace(/&amp;/g,'&')].concat(packerDecodeTexts(source)),out=[],seen={};
 for(var ti=0;ti<texts.length;ti++){
  var re=/https?:\/\/[^\s"'<>\\]+/gi,m;
  while((m=re.exec(texts[ti]))!==null){
   var u=m[0].replace(/[),;\]}]+$/,'');if(!mediaExt(u))continue;var a=abs(u,base);if(!a||seen[a]||bad(a))continue;seen[a]=1;out.push(a);
  }
 }
 return out.slice(0,6);
}
async function dleFilmApiMediaRows(body,page,q){
 var lane=s(q&&q.mediaType).toLowerCase();if(lane!=="movie"&&lane!=="tv"&&lane!=="anime")return[];
 var episodic=lane!=="movie";
 var html=s(body);if(!(episodic?/id=["']serie-data["']/i:/id=["']film-data["']/i).test(html))return[];
 var tagMatch=html.match(episodic?/<[^>]*\bid=["']serie-data["'][^>]*>/i:/<[^>]*\bid=["']film-data["'][^>]*>/i);var tag=tagMatch?tagMatch[0]:"";
 var dataTitle=(tag.match(/\bdata-title\s*=\s*["']([^"']{1,300})["']/i)||[])[1]||"";
 dataTitle=s(dataTitle).replace(/&#0?39;|&apos;|&#x27;/g,"'").replace(/&quot;/g,'"').replace(/&#x2f;/gi,'/').replace(/&amp;/g,'&');
 var newsid=(tag.match(/\bdata-newsid\s*=\s*["']?([0-9]{1,12})/i)||[])[1]||"";
 if(!newsid){var nm=s(page).match(/[?&]newsid=([0-9]{1,12})/i);if(nm)newsid=nm[1]}
 if(!newsid)return [];
 var m=q.__meta||await meta(q);if(!m||!m.title)return [];
 if(responseIdentityStrictLabelScore({title:dataTitle},m,q)<100)return [];
 var wanted=s(q.tmdbId);if(!/^[1-9][0-9]{0,14}$/.test(wanted))return [];
 var wantedSeason=Math.max(1,Math.floor(Number(q.season)||1)),wantedEpisode=Number(q.episode);
 if(episodic&&(!Number.isInteger(wantedEpisode)||wantedEpisode<1))return [];
 var api=abs('/engine/ajax/film_api.php?id='+encodeURIComponent(newsid),page);if(!api||bad(api))return [];
 var apiDoc=await req(api,false,page);if(!apiDoc||!apiDoc.body)return [];
 var parsed=null;try{parsed=JSON.parse(s(apiDoc.body))}catch(_e){return []}
 if(!parsed||typeof parsed!=="object")return [];
 var meta=parsed.meta&&typeof parsed.meta==="object"?parsed.meta:{};
 var ids=[],tagz=s(meta.tagz),links=[],identity="";
 if(episodic){
  if(tagz!==('s-'+wanted))return [];
  var pageTag=(html.match(/sd-tagz[\s\S]{0,800}?\bs-([0-9]{1,15})\b/i)||[])[1]||"";
  if(pageTag&&pageTag!==wanted)return [];
  ["tmdb_id","tmdbId"].forEach(function(k){var v=s(meta[k]||parsed[k]);if(/^[1-9][0-9]{0,14}$/.test(v))ids.push(v)});
  if(ids.some(function(id){return id!==wanted}))return [];
  var epsDoc=await req(abs('/static/series/'+encodeURIComponent(newsid)+'.js',page),false,page);
  var eps=null;if(epsDoc&&epsDoc.body){try{eps=JSON.parse(s(epsDoc.body))}catch(_e){eps=null}}
  if(!eps||typeof eps!=="object"){var altDoc=await req(abs('/ep-data.php?id='+encodeURIComponent(newsid)+'&format=js',page),false,page);if(altDoc&&altDoc.body){try{eps=JSON.parse(s(altDoc.body))}catch(_e2){eps=null}}}
  if(!eps||typeof eps!=="object")return [];
  var epKey=String(wantedEpisode),vers=["vf","vostfr","vo"],players=["uqload","vidzy","mov","voe","netu","premium"];
  for(var vi=0;vi<vers.length;vi++){
   var vrow=eps[vers[vi]]&&typeof eps[vers[vi]]==="object"?eps[vers[vi]]:null;if(!vrow)continue;
   var erow=vrow[epKey]&&typeof vrow[epKey]==="object"?vrow[epKey]:null;if(!erow)continue;
   for(var pi=0;pi<players.length;pi++){var val=s(erow[players[pi]]).replace(/&amp;/g,"&");if(/^https?:\/\//i.test(val)&&val.length<=800&&!bad(val))links.push(val)}
  }
  identity={tmdbId:wanted,mediaType:lane==="anime"?"anime":"tv",season:wantedSeason,episode:wantedEpisode};
 } else {
  if(/^f-[0-9]{1,15}$/.test(tagz))ids.push(tagz.slice(2));
  var mov=s(parsed.players&&parsed.players.mov&&(parsed.players.mov.default||parsed.players.mov.vff||parsed.players.mov.vostfr)||"");
  var movId=mov.match(/(?:moviez\.ac|tmdb\.org|themoviedb\.org)[^0-9]{0,24}([1-9][0-9]{0,14})/i);
  if(movId)ids.push(movId[1]);
  ["tmdb_id","tmdbId"].forEach(function(k){var v=s(meta[k]||parsed[k]);if(/^[1-9][0-9]{0,14}$/.test(v))ids.push(v)});
  ids=Array.from(new Set(ids.filter(Boolean)));
  if(!ids.length||ids.some(function(id){return id!==wanted}))return [];
  identity={tmdbId:wanted,mediaType:"movie"};
  var pobj=parsed.players&&typeof parsed.players==="object"?parsed.players:{};Object.keys(pobj).slice(0,16).forEach(function(k){var row=pobj[k],pick="";if(typeof row==="string")pick=row;else if(row&&typeof row==="object"){var order=["default","vff","vf","vfq","vostfr","vfq"];for(var oi=0;oi<order.length&&!pick;oi++){var val=s(row[order[oi]]).replace(/&amp;/g,"&");if(/^https?:\/\//i.test(val))pick=val}if(!pick){var ks=Object.keys(row).slice(0,8);for(var ki=0;ki<ks.length&&!pick;ki++){var av=s(row[ks[ki]]).replace(/&amp;/g,"&");if(/^https?:\/\//i.test(av))pick=av}}}pick=s(pick).replace(/&amp;/g,"&");if(pick&&/^https?:\/\//i.test(pick)&&pick.length<=800&&!bad(pick))links.push(pick)});
 }
 links=Array.from(new Set(links)).filter(function(u){return /(?:embed|player|\/e\/|\/v\/|\/serie\/|\/movie\/)/i.test(u)&&!/\.(?:jpg|jpeg|png|gif|webp|css|js)(?:[?#]|$)/i.test(u)});
 var out=[];
 for(var li=0;li<links.length&&li<8&&!out.length;li++){
  var embed=links[li];
  var edoc=await req(embed,false,page);if(!edoc)continue;
  var ePage=edoc.url||embed;if(isMissingPage(ePage,edoc.body))continue;
  var eProof=s(edoc.proof)||mediaProof(ePage,edoc.type,edoc.body,edoc.disposition);
  if(eProof&&eProof!=="extension"){out.push({url:ePage,referer:page,direct:true,proof:eProof,dleIdentity:identity});break}
  var hints=decodedMediaUrls(edoc.body,ePage);
  for(var hi=0;hi<hints.length&&hi<4;hi++){var probed=await probeOpaque(hints[hi],ePage);if(probed){out.push({url:probed.url,referer:ePage,direct:true,proof:probed.proof,dleIdentity:identity});break}}
 }
 return out;
}
function titleScopedLink(u,q){try{var a=new URL(u),raw=(a.pathname+a.search).toLowerCase();try{raw=decodeURIComponent(raw)}catch(_e){}var norm=raw.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,'-');var names=[s(q&&q.title)].concat(Array.isArray(q&&q.aliases)?q.aliases:[],Array.isArray(q&&q.alternativeTitles)?q.alternativeTitles:[]);for(var i=0;i<names.length;i++){var slug=s(names[i]).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'');if(slug.length>=2&&norm.indexOf(slug)>=0)return true}return false}catch(_e){return false}}
function localPlayerEndpoint(u){try{var a=new URL(u);if(/(?:^|\/)(?:embed|player|play|watch|api|ajax|sources?|streams?|videos?|hls|playlist|files?|load)(?:\/|\.|$)/i.test(a.pathname))return true;for(var k of ["to","next","dest","destination","redirect","redirect_url","target"]){var raw=a.searchParams.get(k);if(!raw)continue;var dec=s(raw);for(var d=0;d<2;d++){try{var nx=decodeURIComponent(dec);if(nx===dec)break;dec=nx}catch(_e){break}}if(/^\/(?!\/)/.test(dec)&&/(?:^|\/)(?:embed|player|video|watch|stream|playlist|movie|movies|film|films|series|episode|episodes|tv|anime|play|handoff|e|v)(?:\/|[?#._-]|$)/i.test(dec))return true}return false}catch(_e){return false}}
async function resolve(u,ref,depth,seen,q,seedDoc){if(depth>c.maxDepth||bad(u))return[];seen=seen||{};if(seen.__niakDeadline&&Date.now()>seen.__niakDeadline)return[];
/* Named source-owned readers are probed once as a fair first pass. Their
   already-observed GET result (even null/OFF) is passed into depth-zero
   traversal. Do not spend a duplicate Range/HTML probe on each root embed. */
var seededNamedReader=depth===0&&arguments.length>=6;
/* Only the source-owned named-reader cohort passes this scoped budget.
   Stop per-reader recursive fanout, not enumeration of other reader names.
   Deep Repair may increase the budget explicitly; regular replay is bounded. */
var namedBudget=seen.__niakNamedReaderRouteBudget;
if(namedBudget){
 if(namedBudget.remaining<=0){
  if(!namedBudget.reported){namedBudget.reported=true;brainCausal("source_owned_named_reader_route_budget_exhausted")}
  return[];
 }
 namedBudget.remaining--;
}
var requested=u,unwrapped=unwrapTerminalUrl(requested);if(unwrapped&&unwrapped!==requested){if(seen[requested])return[];seen[requested]=1;return await resolve(unwrapped,ref,depth,seen,q)}if(seen[requested])return[];seen[requested]=1;var staticProof=mediaProof(requested,"","","");if(staticProof&&staticProof!=="extension")return[{url:requested,referer:ref||requested,direct:true,proof:staticProof}];if(staticProof==="extension"){var staticProbe=await probeOpaque(requested,ref);if(staticProbe)return[{url:staticProbe.url,referer:ref||requested,direct:true,proof:staticProbe.proof}]}if(!seededNamedReader&&opaqueProbeCandidate(requested,ref)){var probed=await probeOpaque(requested,ref);if(probed)return[{url:probed.url,referer:ref||requested,direct:true,proof:probed.proof}];if(U[requested])return[]}var doc=seededNamedReader?seedDoc:await req(requested,false,ref);if(!doc){var peerFallback=[],peers=peerUrls(requested);for(var pi=0;pi<peers.length&&peerFallback.length<c.maxEmbeds;pi++)peerFallback=peerFallback.concat(await resolve(peers[pi],ref,depth+1,seen,q));return unique(peerFallback).slice(0,c.maxEmbeds)}var page=doc.url||requested;if(seen[page]&&page!==requested)return[];seen[page]=1;if(isMissingPage(page,doc.body))return[];var proof=s(doc.proof)||mediaProof(page,doc.type,doc.body,doc.disposition);if(proof==="extension"){if(mediaType(doc.type))proof="mime";else if(mediaDisposition(doc.disposition))proof="disposition";else if(mediaBody(doc.body))proof="body";else proof=""}if(proof)return[{url:page,referer:ref||requested,direct:true,proof:proof}];var body=s(doc.body),out=[],typedHints=typedHosterSources(body,page,q);var dleFilmApi=await dleFilmApiMediaRows(body,page,q);if(dleFilmApi.length)return unique(dleFilmApi).slice(0,c.maxEmbeds);var scopedRows=await resolvedResponseIdentityRows(doc.body,page,q);if(scopedRows!==null&&(scopedRows.length||/["'](?:title|name|original_title|release_date|year|tmdbId|tmdb_id|imdb_id)["']\s*:/i.test(body)||!/["'](?:src|file|source|stream|hls|m3u8|url|playlist|manifest)["']\s*:/i.test(body))){var scopedOut=[];for(var si=0;si<scopedRows.length&&scopedOut.length<c.maxEmbeds;si++)scopedOut=scopedOut.concat(await resolve(scopedRows[si],page,depth+1,seen,q));return unique(scopedOut).slice(0,c.maxEmbeds)}
if(c.dleLiveSearch){var dleRows=await dleEpisodesApiUrls(page,body,q);for(var dlei=0;dlei<dleRows.length&&dlei<4&&!out.length;dlei++){var dleU=s(dleRows[dlei]);if(!dleU||bad(dleU)||!mediaExt(dleU)&&!/(?:^|\/)(?:embed|e|player|watch)\b/i.test(dleU))continue;out=out.concat(await resolve(dleU,page,depth+1,seen,q))}if(out.length)return unique(out).slice(0,c.maxEmbeds)}
for(var thi=0;thi<typedHints.length&&thi<4&&!out.length;thi++){
 var typedProbe=await probeOpaque(typedHints[thi],page);
 if(typedProbe){out.push({url:typedProbe.url,referer:page,direct:true,proof:typedProbe.proof});brainCausal("typed_hoster_terminal_media_probed")}
}
if(out.length)return unique(out).slice(0,c.maxEmbeds);
var contractDocs=await probeCurrentContracts(body,page,q);for(var cp=0;cp<contractDocs.length&&!out.length;cp++){var contractDoc=contractDocs[cp]||{},contractPage=contractDoc.url||page,contractProof=s(contractDoc.proof)||mediaProof(contractPage,contractDoc.type,contractDoc.body,contractDoc.disposition);if(contractProof==="extension"){if(mediaType(contractDoc.type))contractProof="mime";else if(mediaDisposition(contractDoc.disposition))contractProof="disposition";else if(mediaBody(contractDoc.body))contractProof="body";else contractProof=""}if(contractProof){out.push({url:contractPage,referer:page,direct:true,proof:contractProof});continue}var contractRows=[];if(contractDoc.body&&typeof contractDoc.body==="object")contractRows=jsonUrls(contractDoc.body,contractPage,0,[],{});else{var contractRaw=s(contractDoc.body);try{contractRows=jsonUrls(JSON.parse(contractRaw),contractPage,0,[],{})}catch(_e){contractRows=urls(contractRaw,contractPage)}}contractRows=episodeFilter(Array.from(new Set(contractRows)),q);for(var cpi=0;cpi<contractRows.length&&!out.length;cpi++){var cpr=await resolve(contractRows[cpi],contractPage,depth+1,seen,q);out=out.concat(cpr)}}if(out.length)return unique(out).slice(0,c.maxEmbeds);var form=playerForm(body,page);if(form){var handed=await postPlayerForm(form,page);if(handed){var handPage=handed.url||form.url,handProof=s(handed.proof)||mediaProof(handPage,handed.type,handed.body,handed.disposition);if(handProof==="extension"){if(mediaType(handed.type))handProof="mime";else if(mediaDisposition(handed.disposition))handProof="disposition";else if(mediaBody(handed.body))handProof="body";else handProof=""}if(handProof)return[{url:handPage,referer:page,direct:true,proof:handProof}];var handXs=urls(s(handed.body),handPage).concat(normalizedPlayers(s(handed.body),handPage)).concat(serverUrls(body,page));handXs=episodeFilter(Array.from(new Set(handXs)),q).sort(function(a,b){return playerScore(b,handPage)-playerScore(a,handPage)});for(var hd=0;hd<handXs.length;hd++){var hp=mediaProof(handXs[hd],"","","");if(hp&&hp!=="extension")out.push({url:handXs[hd],referer:handPage,direct:true,proof:hp})}for(var hi=0;hi<handXs.length&&hi<c.maxEmbeds&&!out.length;hi++){var handInlineProof=mediaProof(handXs[hi],"","","");if(handInlineProof&&handInlineProof!=="extension")continue;var handEpisode=episodeMarker(handXs[hi],q);if(!(handEpisode.marked&&handEpisode.matches)&&!followable(handXs[hi],handPage))continue;var hr=await resolve(handXs[hi],handPage,depth+1,seen,q);out=out.concat(hr)}if(out.length)return unique(out).slice(0,c.maxEmbeds)}}if(c.scriptedRequestMining&&!out.length){var bootDocs=await documentRequestBootstrap(body,page,q,ref||c.baseUrl+"/",true);for(var bd=0;bd<bootDocs.length&&out.length<c.maxEmbeds;bd++){var boot=bootDocs[bd]||{},bootPage=boot.url||page,bootProof=s(boot.proof)||mediaProof(bootPage,boot.type,boot.body,boot.disposition);if(bootProof){out.push({url:bootPage,referer:page,direct:true,proof:bootProof});continue}var bootRows=[];if(boot.body&&typeof boot.body==="object")bootRows=jsonUrls(boot.body,bootPage,0,[],{});else{var bootRaw=s(boot.body);try{bootRows=jsonUrls(JSON.parse(bootRaw),bootPage,0,[],{})}catch(_e){bootRows=urls(bootRaw,bootPage)}}bootRows=episodeFilter(Array.from(new Set(bootRows)),q);for(var bi=0;bi<bootRows.length&&!out.length;bi++){var candidateUrl=bootRows[bi];if(c.newStrategyId==="player_response_continuation_v1"&&/(?:text\/html|application\/xhtml\+xml)/i.test(s(boot.type))){var alreadyExecuted=bootDocs.some(function(row){return s(row&&row.url)===s(candidateUrl)});if(alreadyExecuted)continue;var candidatePath="";try{candidatePath=new URL(candidateUrl).pathname.toLowerCase()}catch(_e){continue}if(/\/(?:login|signin|sign-in|signup|register|logout|account|auth)(?:\/|$)/i.test(candidatePath))continue;if(!externalScriptOwned(candidateUrl,bootPage)&&!mediaProof(candidateUrl,"","",""))continue}out=out.concat(await resolve(candidateUrl,bootPage,depth+1,seen,q))}}if(out.length)return unique(out).slice(0,c.maxEmbeds)}if(!out.length){var mined=documentForms(body,page);for(var mf=0;mf<mined.length&&out.length<c.maxEmbeds;mf++){var minedDoc=await postPlayerForm(mined[mf],page);if(!minedDoc)continue;var minedPage=minedDoc.url||mined[mf].url,minedProof=s(minedDoc.proof)||mediaProof(minedPage,minedDoc.type,minedDoc.body,minedDoc.disposition);if(minedProof){out.push({url:minedPage,referer:page,direct:true,proof:minedProof});continue}var minedXs=episodeFilter(Array.from(new Set(urls(s(minedDoc.body),minedPage).concat(serverUrls(body,page)))),q).sort(function(a,b){return playerScore(b,minedPage)-playerScore(a,minedPage)});for(var mx=0;mx<minedXs.length&&!out.length;mx++){var mr=await resolve(minedXs[mx],minedPage,depth+1,seen,q);out=out.concat(mr)}}if(out.length)return unique(out).slice(0,c.maxEmbeds)}if(!out.length){var playXs=await namedReaderPlayApiRows(body,page,!namedBudget);for(var px=0;px<playXs.length&&(namedBudget?out.length<c.maxEmbeds:!out.length);px++){out=out.concat(await resolve(playXs[px],page,depth+1,seen,q))}if(out.length)return unique(out).slice(0,c.maxEmbeds)}var xs=namedBudget?namedReaderEvidenceUrls(body,page):urls(body,page).concat(normalizedPlayers(body,page)).concat(serverUrls(body,page));xs=episodeFilter(Array.from(new Set(xs)),q).sort(function(a,b){return playerScore(b,page)-playerScore(a,page)});for(var d=0;d<xs.length;d++){var directProof=mediaProof(xs[d],"","","");if(directProof&&directProof!=="extension")out.push({url:xs[d],referer:page,direct:true,proof:directProof})}var famCount=seen.__niakFam||(seen.__niakFam={});for(var i=0;i<xs.length&&i<c.maxEmbeds&&out.length<c.maxEmbeds;i++){var inlineProof=mediaProof(xs[i],"","","");if(inlineProof&&inlineProof!=="extension")continue;var nestedEpisode=episodeMarker(xs[i],q),ps=playerScore(xs[i],page);var famKey=xs[i];try{var famUrl=new URL(xs[i]);famKey=famUrl.origin+famUrl.pathname}catch(_e){}if((famCount[famKey]||0)>=3)continue;var sameOrigin=false;try{sameOrigin=new URL(xs[i]).origin===new URL(page).origin}catch(_e){sameOrigin=true}if(sameOrigin&&!titleScopedLink(xs[i],q)&&!localPlayerEndpoint(xs[i]))continue;famCount[famKey]=(famCount[famKey]||0)+1;if(!(nestedEpisode.marked&&nestedEpisode.matches)){if(!followable(xs[i],page)||ps<80)continue}var r=await resolve(xs[i],page,depth+1,seen,q);out=out.concat(r)}if(!out.length){var variants=playerRouteVariants(page);for(var vi=0;vi<variants.length&&out.length<c.maxEmbeds;vi++)if(!seen[variants[vi]])out=out.concat(await resolve(variants[vi],page,depth,seen,q))}if(!out.length){var peers=peerUrls(requested);for(var pi=0;pi<peers.length&&out.length<c.maxEmbeds;pi++)out=out.concat(await resolve(peers[pi],ref,depth+1,seen,q))}return unique(out).slice(0,c.maxEmbeds)}
async function normalizeNative(rows,q){if(!Array.isArray(rows)||!rows.length)return[];var resolved=[];for(var i=0;i<rows.length&&i<c.maxEmbeds;i++){var row=rows[i];if(!row||!s(row.url))continue;var url=s(row.url),ref=s(row.headers&&(row.headers.Referer||row.headers.referer))||c.baseUrl+"/";var directProof=mediaProof(url,s(row.mimeType||row.contentType||row.type||row.format),"","");if(directProof&&directProof!=="extension"){var directRow=Object.assign({},row,{isDirect:true});resolved.push(directRow);continue}var mediaRows=await resolve(url,ref,0,{},q);for(var j=0;j<mediaRows.length&&resolved.length<c.maxEmbeds;j++){var target=mediaRows[j],copy=Object.assign({},row,{url:target.url,isDirect:true});copy.headers=Object.assign({},row.headers||{},hdr(target.referer||ref,target.url));resolved.push(copy)}}return unique(resolved).slice(0,c.maxEmbeds)}
function bindingValue(bound,key){return s(bound&&bound[s(key).toLowerCase()])}
function expandRoute(p,q,m,sl,bound){var out=s(p),query=encodeURIComponent(m.title||"");out=out.replace(/\{binding:([A-Za-z0-9_.-]+)\}/gi,function(_m,key){return encodeURIComponent(bindingValue(bound,key))});return out.replace(/\{query\}/gi,query).replace(/\{slug\}/gi,sl).replace(/\{(?:id|tmdbId)\}/gi,s(q.tmdbId||q.id)).replace(/\{imdbId\}/gi,s(q.imdbId||q.imdb_id)).replace(/\{year\}/gi,String(m.year||"")).replace(/\{season\}/gi,String(Number(q.season)||1)).replace(/\{episode\}/gi,String(Number(q.episode)||1)).replace(/\{(?:mediaType|type)\}/gi,s(q.mediaType||"movie"))}
function expandValue(v,q,m,sl,bound){var out=s(v),title=s(m.title||""),dots=title.replace(/\s+/g,".");out=out.replace(/\{binding:([A-Za-z0-9_.-]+)\}/gi,function(_m,key){return bindingValue(bound,key)});return out.replace(/\{queryDots\}/gi,dots).replace(/\{query\}/gi,title).replace(/\{slug\}/gi,sl).replace(/\{(?:id|tmdbId)\}/gi,s(q.tmdbId||q.id)).replace(/\{imdbId\}/gi,s(q.imdbId||q.imdb_id)).replace(/\{year\}/gi,String(m.year||"")).replace(/\{season\}/gi,String(Number(q.season)||1)).replace(/\{episode\}/gi,String(Number(q.episode)||1)).replace(/\{(?:mediaType|type)\}/gi,s(q.mediaType||"movie"))}
function recipeBody(recipe,q,m,sl,bound){var src=recipe&&recipe.body&&typeof recipe.body==="object"?recipe.body:{},out={};Object.keys(src).forEach(function(k){out[k]=expandValue(src[k],q,m,sl,bound)});return out}
function bindingsReady(recipe,bound){var names=Array.isArray(recipe&&recipe.requiredBindings)?recipe.requiredBindings:[];for(var i=0;i<names.length;i++)if(!bindingValue(bound,names[i]))return false;return true}
function addBinding(grouped,key,value){key=s(key).toLowerCase().replace(/-/g,"_");value=s(value);if(!/^(?:id|_id|pid|media_id|mediaid|post_id|postid|content_id|contentid|movie_id|movieid|series_id|seriesid|show_id|showid|slug)$/.test(key)||!value||value.length>160)return;if(!grouped[key])grouped[key]={};grouped[key][value]=1}
function collectBindingJson(value,grouped,depth){if(depth>5||value==null)return;if(Array.isArray(value)){for(var i=0;i<value.length&&i<40;i++)collectBindingJson(value[i],grouped,depth+1);return}if(typeof value!=="object")return;var keys=Object.keys(value);for(var j=0;j<keys.length&&j<80;j++){var key=keys[j],child=value[key];if(typeof child==="string"||typeof child==="number")addBinding(grouped,key,child);if(child&&typeof child==="object")collectBindingJson(child,grouped,depth+1)}}
function identityLabelScore(label,m){var got=n(label);if(!got)return-1;var year=Number(m&&m.year)||0,years=s(label).match(/\b(?:19|20)\d{2}\b/g)||[];if(year&&years.length&&years.every(function(v){return Number(v)!==year}))return-1;var titles=[s(m&&m.title)].concat(Array.isArray(m&&m.aliases)?m.aliases:[]),best=-1;for(var ti=0;ti<titles.length;ti++){var want=n(titles[ti]);if(!want)continue;if(got===want){best=Math.max(best,140);continue}if(got.indexOf(want)>=0){best=Math.max(best,120);continue}var tokens=want.split(" ").filter(function(v){return v.length>2}),hits=0;for(var i=0;i<tokens.length;i++)if((" "+got+" ").indexOf(" "+tokens[i]+" ")>=0)hits++;if(tokens.length>=2&&hits===tokens.length)best=Math.max(best,105)}return best}
function bindableName(key){key=s(key).toLowerCase().replace(/-/g,"_");return /^(?:id|_id|pid|media_id|mediaid|post_id|postid|content_id|contentid|movie_id|movieid|series_id|seriesid|show_id|showid|slug)$/.test(key)?key:""}
function bindingChoice(best,key,value,scoreValue){key=bindableName(key);value=s(value);if(!key||!value||value.length>160||!/^[A-Za-z0-9._~-]+$/.test(value))return;var prior=best[key];if(!prior||scoreValue>prior.score){best[key]={value:value,score:scoreValue,ambiguous:false};return}if(scoreValue===prior.score&&value!==prior.value)prior.ambiguous=true}
function correlatedJson(value,m,best,depth){if(depth>5||value==null)return;if(Array.isArray(value)){for(var i=0;i<value.length&&i<80;i++)correlatedJson(value[i],m,best,depth+1);return}if(typeof value!=="object")return;var label=s(value.title||value.name||value.label||value.original_title||value.originalTitle||value.original_name||value.originalName),identity=identityLabelScore(label,m),keys=Object.keys(value);if(identity>=100){for(var j=0;j<keys.length;j++){var child=value[keys[j]];if(typeof child==="string"||typeof child==="number")bindingChoice(best,keys[j],child,identity)}}for(var k=0;k<keys.length&&k<80;k++){var nested=value[keys[k]];if(nested&&typeof nested==="object")correlatedJson(nested,m,best,depth+1)}}
/* HTML search anchors must be source-correlated work labels, not arbitrary title substrings. */
function correlatedHtml(text,m,best){var source=s(text).slice(0,786432),re=/<a\b([^>]*)>([\s\S]*?)<\/a>/gi,match,scanned=0;while((match=re.exec(source))!==null&&scanned++<400){var label=s((function(raw){var out="",tag=false;raw=String(raw==null?"":raw);for(var i=0;i<raw.length;i++){var c=raw.charAt(i);if(tag){if(c===">")tag=false;continue}if(c==="<"){tag=true;continue}out+=c}return out})(match[2])).replace(/\s+/g," ").trim(),identity=responseIdentityStrictLabelScore({title:label.replace(/^(?:watch|regarder)\s+/i,'')},m,null);if(identity<100)continue;var attrs=s(match[1]),idMatch=attrs.match(/\bdata-(?:id|post-id|media-id|anime-id|movie-id|series-id|show-id)\s*=\s*["']?([A-Za-z0-9._~-]{1,160})/i);if(idMatch)bindingChoice(best,"id",idMatch[1],identity);var hrefMatch=attrs.match(/\bhref\s*=\s*(["'])([^"']{1,900})\1/i);if(!hrefMatch)continue;try{var parsed=new URL(hrefMatch[2],"https://invalid.local/"),raw=parsed.pathname.split("/").filter(Boolean).pop()||"",segment=decodeURIComponent(raw).replace(/\.html?$/i,"");if(/^[A-Za-z0-9._~-]{2,160}$/.test(segment)){bindingChoice(best,"slug",segment,identity);var numeric=segment.match(/^(\d{2,})[-_.]/);if(numeric)bindingChoice(best,"id",numeric[1],identity)}}catch(_e){}}}
function correlatedBindings(body,m){var best={};if(body&&typeof body==="object")correlatedJson(body,m,best,0);else{var text=s(body);if(text){try{correlatedJson(JSON.parse(text),m,best,0)}catch(_e){}correlatedHtml(text,m,best)}}var out={};Object.keys(best).forEach(function(key){var row=best[key];if(row&&!row.ambiguous&&row.score>=100)out[key]=row.value});return out}
/* NIAKVIO_RECIPE_BINDING_IDENTITY_GATE: never bind IDs from labelled unrelated work or episode. */
/* HTML documents with labelled anchors may contribute IDs only via correlatedHtml, not generic raw data-id scraping. */
function collectRecipeBindings(doc,bound,m,q){if(!doc)return;var grouped={},body=doc.body,parsed=body;if(typeof parsed==="string"){try{parsed=JSON.parse(parsed)}catch(_e){}}if(parsed&&typeof parsed==="object"){var scoped=responseIdentityScope(parsed,m,q,0);if(scoped.explicit){if(!scoped.matched||scoped.value==null)return;body=scoped.value}}if(body&&typeof body==="object")collectBindingJson(body,grouped,0);else{var text=s(body);if(text){try{collectBindingJson(JSON.parse(text),grouped,0)}catch(_e){}if(!/<a\b[^>]*>[\s\S]*?<\/a>/i.test(text)){var re=/(?:data[-_])?(id|media[-_]id|post[-_]id|content[-_]id|movie[-_]id|series[-_]id|show[-_]id|slug)[\s"'=:\-]+([A-Za-z0-9._~-]{2,160})/gi,match;while((match=re.exec(text))!==null)addBinding(grouped,match[1],match[2])}}}Object.keys(grouped).forEach(function(key){var values=Object.keys(grouped[key]);if(values.length===1&&!bound[key])bound[key]=values[0]});var correlated=correlatedBindings(body,m);Object.keys(correlated).forEach(function(key){if(!bound[key])bound[key]=correlated[key]})}
function recipeHeaders(recipe,ref,target){var base=hdr(ref,target),names=Array.isArray(recipe&&recipe.headerNames)?recipe.headerNames:[],allowed={};for(var i=0;i<names.length;i++){var key=s(names[i]).toLowerCase();if(key==="accept")allowed.Accept=recipe.response==="json"?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*";else if(key==="accept-language")allowed["Accept-Language"]=base["Accept-Language"]||"fr-FR,fr;q=0.9,en;q=0.5";else if(key==="user-agent"&&base["User-Agent"])allowed["User-Agent"]=base["User-Agent"];else if(key==="referer"&&base.Referer)allowed.Referer=base.Referer;else if(key==="origin"&&base.Origin)allowed.Origin=base.Origin;else if(key==="content-type")allowed["Content-Type"]=recipe.bodyKind==="json"?"application/json":"application/x-www-form-urlencoded"}if(base.Cookie)allowed.Cookie=base.Cookie;return allowed}
async function requestRecipe(recipe,q,m,sl,bound){if(!recipe||recipe.executable!==true||!bindingsReady(recipe,bound))return null;var method=s(recipe.method||"GET").toUpperCase();if(method!=="GET"&&method!=="POST")return null;if(recipe.semanticType&&s(recipe.semanticType).toLowerCase()!==q.mediaType)return null;var base=s(recipe.origin||c.baseUrl).replace(/\/$/,""),route=expandRoute(s(recipe.route||""),q,m,sl,bound),u=abs(route,base+"/");if(!u||bad(u)||/\{binding:/i.test(u))return null;var a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs),ref=base+"/",headers=recipeHeaders(recipe,ref,u),init={method:method,redirect:"follow",headers:headers,signal:a.signal};if(method==="POST"){var body=recipeBody(recipe,q,m,sl,bound);if(!Object.keys(body).length)return null;if(recipe.bodyKind==="json")init.body=JSON.stringify(body);else if(recipe.bodyKind==="form"){var pairs=[];Object.keys(body).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(body[k]))});init.body=pairs.join("&")}else return null}try{var response=await g.fetch(u,init);if(!response||!response.ok)return null;saveCookies(response.url||u,response.headers);var finalUrl=s(response.url||u),type=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-type")):"",disposition=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-disposition")):"",body=null;if(media(finalUrl,type,"",disposition)){body=""}else if(recipe.response==="json"||/application\/(?:[^;]+\+)?json/i.test(type)){try{body=await response.json()}catch(_e){body=await response.text()}}else body=await response.text();return{body:body,url:finalUrl,type:type,disposition:disposition,status:response.status,recipe:true}}catch(_e){return null}finally{clearTimeout(timer)}}
function episodeNumber(row){if(!row||typeof row!=="object"||Array.isArray(row))return 0;var keys=["episode","episode_number","episodeNumber","ep","number","num"];for(var i=0;i<keys.length;i++){var value=Number(row[keys[i]]);if(Number.isFinite(value)&&value>0&&value<=10000)return Math.floor(value)}return 0}
function seasonNumber(row){if(!row||typeof row!=="object"||Array.isArray(row))return 0;var keys=["season","season_number","seasonNumber"];for(var i=0;i<keys.length;i++){var value=Number(row[keys[i]]);if(Number.isFinite(value)&&value>0&&value<=1000)return Math.floor(value)}return 0}
function episodeScopedValue(value,q,depth){var lane=s(q&&q.mediaType).toLowerCase(),wantedEpisode=Math.floor(Number(q&&q.episode)||0),wantedSeason=Math.max(1,Math.floor(Number(q&&q.season)||1));depth=Number(depth)||0;if((lane!=="tv"&&lane!=="anime")||wantedEpisode<=0||depth>10||value==null)return value;if(Array.isArray(value)){var tagged=value.filter(function(row){return episodeNumber(row)>0});if(tagged.length){var exact=tagged.filter(function(row){var ep=episodeNumber(row),season=seasonNumber(row);return ep===wantedEpisode&&(!season||season===wantedSeason)});return exact.length?exact:null}return value.map(function(row){return episodeScopedValue(row,q,depth+1)}).filter(function(row){return row!=null})}if(typeof value!=="object")return value;var rowEpisode=episodeNumber(value),rowSeason=seasonNumber(value);if(rowEpisode>0&&rowEpisode!==wantedEpisode)return null;if(rowSeason>0&&rowSeason!==wantedSeason)return null;var out={},keys=Object.keys(value).slice(0,256);for(var i=0;i<keys.length;i++){var scoped=episodeScopedValue(value[keys[i]],q,depth+1);if(scoped!=null)out[keys[i]]=scoped}return out}
/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_START */
function responseIdentityLabel(row){if(!row||typeof row!=="object"||Array.isArray(row))return"";return s(row.title||row.name||row.label||row.original_title||row.originalTitle||row.original_name||row.originalName||row.movie_title||row.movieTitle||row.series_title||row.seriesTitle||row.display_title||row.displayTitle)}
function responseIdentityYear(row){if(!row||typeof row!=="object"||Array.isArray(row))return 0;var direct=[row.year,row.release_year,row.releaseYear,row.first_air_year,row.firstAirYear];for(var i=0;i<direct.length;i++){var n=Number(direct[i]);if(Number.isFinite(n)&&n>=1880&&n<=2200)return Math.floor(n)}var dated=[row.release_date,row.releaseDate,row.first_air_date,row.firstAirDate];for(var j=0;j<dated.length;j++){var m=s(dated[j]).match(/\b(19|20)\d{2}\b/);if(m)return Number(m[0])}return 0}
/* NIAKVIO_STRUCTURED_WORK_LABEL_GATE: explicit title must match a whole work alias, not a sequel substring. */
function responseIdentityStrictLabelScore(row,m,q){var label=responseIdentityLabel(row),got=n(label),titles=[s(m&&m.title)].concat(Array.isArray(m&&m.aliases)?m.aliases:[]),wantedYear=Number(m&&m.year)||0;if(!got)return-1;for(var i=0;i<titles.length;i++){var want=n(titles[i]);if(!want)continue;if(got===want)return 140;if(got.indexOf(want+" ")!==0)continue;var rest=got.slice(want.length+1),parts=rest.split(" ").filter(Boolean),acceptable=parts.length>0&&parts.length<=6;for(var j=0;j<parts.length&&acceptable;j++){var token=parts[j];if(/^(?:vf|vostfr|vost|fr|french|multi|hd|full|uhd|fhd|sd|720p|1080p|2160p|4k|8k|webrip|webdl|bluray|bdrip|hdr|dv)$/.test(token))continue;if(/^(?:19|20)\d{2}$/.test(token)&&wantedYear&&Number(token)===wantedYear)continue;acceptable=false}if(acceptable)return 120;if(q&&/^(?:tv|anime)$/.test(s(q.mediaType).toLowerCase())){var episode=rest.match(/^(?:season|saison)\s+([0-9]{1,3})(?:\s+(?:episode|ep)\s+([0-9]{1,4}))?$/);if(episode&&Number(episode[1])===Number(q.season||1)&&(!episode[2]||Number(episode[2])===Number(q.episode||0)))return 120}}return-1}
/* Explicit movie catalogue coordinates can contradict a title match. Local
   provider IDs and ambiguous TV episode IDs are not TMDB/IMDb coordinates.
   This veto is not a positive identity proof and never promotes a stream. */
function responseCatalogueId(value,kind){if(kind==="tmdb"){if(typeof value!=="string"&&typeof value!=="number")return"";var text=String(value).trim();return /^[1-9][0-9]{0,14}$/.test(text)?text:""}if(typeof value!=="string")return"";var text=value.trim().toLowerCase();return /^tt[0-9]{7,12}$/.test(text)?text:""}
function responseIdentityCatalogueRelation(row,q){if(!row||typeof row!=="object"||Array.isArray(row)||!q||!/^(?:movie|anime_movie)$/.test(s(q.mediaType).toLowerCase()))return 0;var matched=false,pairs=[["tmdb",q.tmdbId,["tmdbId","tmdb_id"]],["imdb",q.imdbId,["imdbId","imdb_id"]]];for(var i=0;i<pairs.length;i++){var pair=pairs[i],want=responseCatalogueId(pair[1],pair[0]);if(!want)continue;for(var j=0;j<pair[2].length;j++){var field=pair[2][j];if(!Object.prototype.hasOwnProperty.call(row,field))continue;var actual=responseCatalogueId(row[field],pair[0]);if(actual&&actual!==want)return -1;if(actual===want)matched=true}}return matched?1:0}
function responseIdentityCatalogueConflict(row,q){return responseIdentityCatalogueRelation(row,q)<0}
function responseIdentityCatalogueMatch(row,q){return responseIdentityCatalogueRelation(row,q)>0}
function responseIdentityScore(row,m,q){if(responseIdentityCatalogueConflict(row,q))return-1;var identity=responseIdentityCatalogueMatch(row,q)?160:responseIdentityStrictLabelScore(row,m,q);if(identity<100)return identity;var wanted=Number(m&&m.year)||0,actual=responseIdentityYear(row);if(wanted&&actual&&actual!==wanted)return-1;if(wanted&&actual===wanted)identity+=15;return identity}
/* Prune nested other-work recommendations and labelled work mismatches before URL/ID extraction. */
function responseIdentityPruneNestedAux(value,m,q,depth){depth=depth||0;if(depth>10||value==null)return value;if(Array.isArray(value)){var arr=[];for(var i=0;i<value.length&&i<120;i++){var part=responseIdentityPruneNestedAux(value[i],m,q,depth+1);if(part!=null)arr.push(part)}return arr}if(typeof value!=="object")return value;if(responseIdentityCatalogueConflict(value,q))return null;if(depth>0){var labelled=responseIdentityLabel(value),workMarked=Object.prototype.hasOwnProperty.call(value,"year")||Object.prototype.hasOwnProperty.call(value,"releaseYear")||Object.prototype.hasOwnProperty.call(value,"release_year")||Object.prototype.hasOwnProperty.call(value,"imdbId")||Object.prototype.hasOwnProperty.call(value,"imdb_id")||Object.prototype.hasOwnProperty.call(value,"tmdbId")||Object.prototype.hasOwnProperty.call(value,"tmdb_id");var sequelWithoutYear=false;if(labelled&&(!q||s(q.mediaType).toLowerCase()==="movie")&&responseIdentityStrictLabelScore(value,m,q)<100){var got=n(labelled),titles=[s(m&&m.title)].concat(Array.isArray(m&&m.aliases)?m.aliases:[]);for(var ti=0;ti<titles.length;ti++){var want=n(titles[ti]);if(want&&got.indexOf(want+" ")===0){sequelWithoutYear=true;break}}}if(labelled&&(workMarked||sequelWithoutYear)&&responseIdentityScore(value,m,q)<100)return null}var out={},keys=Object.keys(value).slice(0,256);for(var j=0;j<keys.length;j++){var key=keys[j];if(responseMediaAuxKey(key))continue;var child=responseIdentityPruneNestedAux(value[key],m,q,depth+1);if(child!=null)out[key]=child}return out}
function responseIdentityScope(value,m,q,depth){depth=Number(depth)||0;var miss={matched:false,explicit:false,value:null};if(depth>8||value==null)return miss;if(Array.isArray(value)){var out=[],matched=false,explicit=false;for(var i=0;i<value.length&&i<120;i++){var row=value[i],label=responseIdentityLabel(row);if(label||responseIdentityCatalogueMatch(row,q)){explicit=true;if(responseIdentityScore(row,m,q)>=100){var exact=episodeScopedValue(row,q,0);if(exact!=null&&q&&/^(?:movie|anime_movie)$/.test(s(q.mediaType).toLowerCase()))exact=responseIdentityPruneNestedAux(exact,m,q,0);if(exact!=null){matched=true;out.push(exact)}}continue}var child=responseIdentityScope(row,m,q,depth+1);explicit=explicit||child.explicit;if(child.matched&&child.value!=null){matched=true;out.push(child.value)}}return{matched:matched,explicit:explicit,value:matched?out:null}}if(typeof value!=="object")return miss;if(responseIdentityCatalogueConflict(value,q))return{matched:false,explicit:true,value:null};var label=responseIdentityLabel(value);if(label||responseIdentityCatalogueMatch(value,q)){if(responseIdentityScore(value,m,q)<100)return{matched:false,explicit:true,value:null};var exact=episodeScopedValue(value,q,0);if(exact!=null)exact=responseIdentityPruneNestedAux(exact,m,q,0);return{matched:exact!=null,explicit:true,value:exact}}var obj={},keys=Object.keys(value).slice(0,256),matched=false,explicit=false;for(var j=0;j<keys.length;j++){var child=responseIdentityScope(value[keys[j]],m,q,depth+1);explicit=explicit||child.explicit;if(child.matched&&child.value!=null){matched=true;obj[keys[j]]=child.value}}return{matched:matched,explicit:explicit,value:matched?obj:null}}
function responseMediaAuxKey(key){key=s(key).toLowerCase().replace(/[-_ ]/g,"");return /(?:poster|backdrop|image|img|thumb|thumbnail|logo|artwork|fanart|subtitle|caption|trailer|teaser|preview|avatar|icon|cover|related|recommend|similar|suggest|morelikethis|youmightlike|sponsor|advert|banner)/.test(key)}
function responseMediaFieldKey(key){key=s(key).toLowerCase().replace(/[-_ ]/g,"");return /(?:stream|source|src|file|player|embed|server|playlist|hls|dash|media|video|iframe)/.test(key)}
function responseMediaGenericKey(key){key=s(key).toLowerCase().replace(/[-_ ]/g,"");return /^(?:url|uri|link|href)$/.test(key)}
function responseMediaValue(value){var v=s(value);if(!v||v.length>1200)return false;return /^(?:https?:\/\/|\/)/i.test(v)||/(?:embed|player|watch|stream|source|server|\.m3u8(?:[?#]|$)|\.mpd(?:[?#]|$)|\.mp4(?:[?#]|$))/i.test(v)}
function responseMediaRows(value,base,depth,out,seen,mediaContext,key){depth=depth||0;out=out||[];seen=seen||{};mediaContext=mediaContext===true;key=s(key);if(depth>7||out.length>=c.maxPages*3||value==null||responseMediaAuxKey(key)||/^(?:title|name|label|description|id|year|language|quality|resolution|codec|format|size)$/i.test(key))return out;if(typeof value==="string"){var explicit=responseMediaFieldKey(key),generic=responseMediaGenericKey(key);if(!(explicit||mediaContext||(generic&&/(?:embed|player|watch|stream|source|server|\.m3u8(?:[?#]|$)|\.mpd(?:[?#]|$)|\.mp4(?:[?#]|$))/i.test(value))))return out;if(!responseMediaValue(value))return out;var u=abs(value,base);if(u&&!bad(u)&&!seen[u]){seen[u]=1;out.push(u)}return out}if(Array.isArray(value)){for(var i=0;i<value.length&&out.length<c.maxPages*3;i++)responseMediaRows(value[i],base,depth+1,out,seen,mediaContext,key);return out}if(typeof value==="object"){var keys=Object.keys(value).slice(0,256);for(var j=0;j<keys.length&&out.length<c.maxPages*3;j++){var childKey=keys[j];if(responseMediaAuxKey(childKey))continue;var childContext=mediaContext||responseMediaFieldKey(childKey);responseMediaRows(value[childKey],base,depth+1,out,seen,childContext,childKey)}return out}return out}
function responseShapeRows(body,base,m,q){var parsed=body,structured=!!body&&typeof body==="object";if(!structured){var raw=s(body);if(!raw)return[];try{parsed=JSON.parse(raw);structured=!!parsed&&typeof parsed==="object"}catch(_e){structured=false}}if(!structured)return[];var scoped=responseIdentityScope(parsed,m,q,0);if(!scoped.matched||scoped.value==null)return[];var rows=responseMediaRows(scoped.value,base,0,[],{},false,"");return episodeFilter(rows,q).sort(function(a,b){return score(b,m,q)-score(a,m,q)})}
function identityScopedSalvageRows(body,base,m,q){var parsed=body,structured=!!body&&typeof body==="object";if(!structured){var raw=s(body);if(!raw)return null;try{parsed=JSON.parse(raw);structured=!!parsed&&typeof parsed==="object"}catch(_e){return null}}if(!structured)return null;var scoped=responseIdentityScope(parsed,m,q,0);if(!scoped.explicit)return null;if(!scoped.matched||scoped.value==null)return[];return episodeFilter(responseMediaRows(scoped.value,base,0,[],{},false,""),q)}
/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_END */
/* Do not reopen an explicitly scoped movie response through generic URL
   scraping. A catalogue contradiction must remain a rejection. */
function responseHasMovieCoordinates(value,q,depth,budget){if(!value||typeof value!=="object"||depth>8||budget.left--<=0)return false;if(responseIdentityCatalogueRelation(value,q)!==0)return true;var keys=Object.keys(value).slice(0,120);for(var i=0;i<keys.length;i++){if(responseMediaAuxKey(keys[i]))continue;if(responseHasMovieCoordinates(value[keys[i]],q,depth+1,budget))return true}return false}
async function resolvedResponseIdentityRows(body,base,q){if(!q||!/^(?:movie|anime_movie)$/.test(s(q.mediaType).toLowerCase()))return null;var parsed=body;if(typeof parsed==="string"){if(parsed.length>786432)return null;try{parsed=JSON.parse(parsed)}catch(_e){return null}}if(!parsed||typeof parsed!=="object"||!responseHasMovieCoordinates(parsed,q,0,{left:1500}))return null;return identityScopedSalvageRows(parsed,base,await meta(q),q)}
function jsonUrls(value,base,depth,out,seen){depth=depth||0;out=out||[];seen=seen||{};if(depth>4||out.length>=c.maxPages*3)return out;if(typeof value==="string"){var v=s(value);if(!v||v.length>1200)return out;if(/^(?:https?:\/\/|\/)/i.test(v)||/(?:embed|player|watch|stream|source|server|episode|movie|film|anime|\.m3u8|\.mpd|\.mp4)/i.test(v)){var u=abs(v,base);if(u&&!bad(u)&&!seen[u]){seen[u]=1;out.push(u)}}return out}if(Array.isArray(value)){for(var i=0;i<value.length&&out.length<c.maxPages*3;i++)jsonUrls(value[i],base,depth+1,out,seen);return out}if(value&&typeof value==="object"){var keys=Object.keys(value);for(var j=0;j<keys.length&&out.length<c.maxPages*3;j++)jsonUrls(value[keys[j]],base,depth+1,out,seen)}return out}
/* NIAKVIO_RECIPE_RESPONSE_IDENTITY_GATE: reuse captured JSON work/episode scope; preserve unlabelled/HTML fallback. */
function recipeCandidates(doc,m,q){if(!doc)return[];var base=doc.url||c.baseUrl+"/",rows=[],scopedRows=identityScopedSalvageRows(doc.body,base,m,q);if(scopedRows!==null){rows=scopedRows}else{var body=episodeScopedValue(doc.body,q,0);if(body&&typeof body==="object")rows=jsonUrls(body,base,0,[],{});else if(body)rows=urls(body,base)}rows=episodeFilter(Array.from(new Set(rows)),q);return rows.sort(function(a,b){return score(b,m,q)-score(a,m,q)}).slice(0,c.maxPages)}

/* NIAKVIO_SOURCE_OWNED_NAMED_READER_FANOUT_V1
   A React/Next.js provider's source selectors may exist only in the public
   shared app-layout chunk, not its server-rendered detail HTML. The curated
   current terminal is read from the Brain's address registry, never guessed
   from a media-host domain or a similarly named directory.
   Parse bounded URL constructors only; no remote code is evaluated and no
   iframe/HTTP 200 is a terminal-media success. All source-owned candidates
   are probed, up to 24, with max four concurrent network traversals. */
function sourceOwnedNamedReaderRows(code,q){
 var source=s(code).slice(0,262144),out=[],seen={};
 if(source.indexOf("streamingProvider:")<0||
    source.indexOf(',source:"tv"!==')<0)return [];
 var vars=source.match(/\bmedia_type:([A-Za-z_$][\w$]*),id:([A-Za-z_$][\w$]*),imdb_id:([A-Za-z_$][\w$]*)(?:,season:([A-Za-z_$][\w$]*),episode:([A-Za-z_$][\w$]*))?/);
 if(!vars)return[];
 var typeVar=vars[1],idVar=vars[2],imdbVar=vars[3],seasonVar=vars[4],episodeVar=vars[5];
 var lane=s(q.mediaType).toLowerCase(),episodic=lane==="tv"||lane==="anime";
 if(episodic&&(!seasonVar||!episodeVar))return[];
 var season=Number(q.season),episode=Number(q.episode);
 if(episodic&&(!Number.isInteger(season)||season<1||!Number.isInteger(episode)||episode<1))return[];
 function readString(text,pos){
  if(text.charAt(pos)!=='"')return null;
  var i=pos+1,value="";
  while(i<text.length){
   var ch=text.charAt(i);
   if(ch==="\\"){i+=2;continue}
   if(ch==='"')return{value:value,next:i+1};
   value+=ch;i++;
  }
  return null;
 }
 function readExpr(text,pos,stops){
  var i=pos,parts=[],first=readString(text,i);
  if(!first)return null;
  parts.push({literal:first.value});i=first.next;
  while(text.slice(i,i+8)===".concat("){
   i+=8;
   while(true){
    while(/\s/.test(text.charAt(i)))i++;
    var arg=readString(text,i);
    if(arg){parts.push({literal:arg.value});i=arg.next}
    else{
     var id=/^[A-Za-z_$][\w$]*/.exec(text.slice(i,i+80));
     if(!id)return null;
     parts.push({variable:id[0]});i+=id[0].length;
    }
    while(/\s/.test(text.charAt(i)))i++;
    var sep=text.charAt(i);
    if(sep===","){i++;continue}
    if(sep===")"){i++;break}
    return null;
   }
  }
  while(/\s/.test(text.charAt(i)))i++;
  if(stops.indexOf(text.charAt(i))<0)return null;
  return{parts:parts,next:i};
 }
 function render(parts){
  var value="";
  for(var i=0;i<parts.length;i++){
   var part=parts[i];
   if(part.literal!=null){value+=part.literal;continue}
   var name=part.variable,sub="";
   if(name===idVar){sub=s(q.tmdbId);if(!/^[1-9][0-9]{0,13}$/.test(sub))return ""}
   else if(name===imdbVar){sub=s(q.imdbId);if(!/^tt[0-9]{7,12}$/i.test(sub))return ""}
   else if(episodic&&name===seasonVar)sub=String(season);
   else if(episodic&&name===episodeVar)sub=String(episode);
   else return "";
   value+=sub;
  }
  return value;
 }
 var marker='source:"tv"!==',at=0;
 while((at=source.indexOf(marker,at))>=0&&out.length<48){
  var start=at;at+=marker.length;
  var typeMatch=/^([A-Za-z_$][\w$]*)\?/.exec(source.slice(at,at+80));
  if(!typeMatch)continue;
  var typeName=typeMatch[1];
  var titleStart=source.lastIndexOf('{title:"',start);
  if(titleStart<0||start-titleStart>140)continue;
  var titleRead=readString(source,titleStart+7);
  if(!titleRead||source.slice(titleRead.next,start)!==",")continue;
  var label=titleRead.value;
  if(!label||label.length>100||typeName!==typeVar||seen[label])continue;
  var movieExpr=readExpr(source,at+typeMatch[0].length,[":","}"]);
  if(!movieExpr)continue;
  var tvStart=movieExpr.next;
  if(source.charAt(tvStart)!==":")continue;
  var tvExpr=readExpr(source,tvStart+1,[",","}"]);
  if(!tvExpr)continue;
  var chosen=episodic?tvExpr:movieExpr;
  var url=render(chosen.parts);
  if(!url||bad(url))continue;
  try{var parsed=new URL(url);if(!parsed.hostname||parsed.username||parsed.password)continue}catch(_e){continue}
  seen[label]=1;
  out.push({label:label,url:url});
 }
 return out.length>=2?out:[];
}
/* A template, player iframe, .mp4 filename and 200 HTML are not proof.
   Every named-reader success needs a SECOND real media-response observation.
   Probe only 16 KiB, retaining no body, signed URL or cookie in memory. */
/* A source-owned MIME playlist is not a playable media terminal until
   an actual bounded child segment prefix has been fetched. */
async function namedReaderBytes(target,referer){
 if(!target||bad(target))return null;
 var abort=new AbortController(),timer=setTimeout(function(){try{abort.abort()}catch(_){}},c.timeoutMs);
 try{
  var headers=Object.assign({Range:"bytes=0-16383",Accept:"application/vnd.apple.mpegurl,application/dash+xml,video/*,application/octet-stream,*/*"},
   hdr(referer,target)),r=await g.fetch(target,{method:"GET",redirect:"follow",headers:headers,signal:abort.signal});
  if(!r||!r.ok||bad(s(r.url||target)))return null;
  var type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"";
  if(/text\/html|application\/(?:json|javascript)/i.test(type))return null;
  return{url:s(r.url||target),type:type,bytes:await prefixBytes(r,abort)};
 }catch(_e){return null}
 finally{clearTimeout(timer);try{abort.abort()}catch(_e){}}
}
function namedReaderSegmentBytes(bytes,kind){
 if(!bytes||bytes.length<12)return false;
 var tag=String.fromCharCode(bytes[4],bytes[5],bytes[6],bytes[7]);
 /* DASH WebM SegmentTemplate media chunks start with an EBML Cluster ID,
    unlike the separate initialization that starts with an EBML header.
    A Cluster is not a valid standalone initialization and is only accepted
    when a separately proved init segment has already been fetched. */
 if(kind==="dash-media"&&bytes[0]===0x1f&&bytes[1]===0x43&&bytes[2]===0xb6&&bytes[3]===0x75)return true;
 if(/^(?:ftyp|moof|moov|styp|mdat)$/.test(tag))return true;
 if(bytes.length>=377&&bytes[0]===71&&bytes[188]===71&&bytes[376]===71)return true;
 return /^(?:mp4-signature|ebml-signature|ogg-signature)$/.test(binaryProof(bytes));
}
function namedReaderSourceText(bytes){
 var out="";if(!bytes)return out;
 for(var i=0;i<bytes.length&&i<16384;i++)out+=String.fromCharCode(bytes[i]);
 return out;
}
function namedReaderManifestAttr(tag,name){
 var escaped=name.replace(/[^A-Za-z0-9_-]/g,""),m=s(tag).match(new RegExp("\\b"+escaped+"\\s*=\\s*([\"'])([^\"']{1,1000})\\1","i"));
 return m?s(m[2]):"";
}
function namedReaderManifestUrl(raw,base){
 raw=s(raw).replace(/&amp;/gi,"&");if(!raw||raw.length>1000||raw.indexOf("$")>=0)return"";
 var target=abs(raw,base);return target&&!bad(target)?target:"";
}
async function namedReaderManifestProof(mediaUrl,referer,type,firstBytes){
 var initial=namedReaderSourceText(firstBytes);
 if(/(?:mpegurl|\.m3u8?(?:[?#]|$))/i.test(type+" "+mediaUrl)){
  var text=initial,url=mediaUrl;
  for(var hop=0;hop<3;hop++){
   if(!/^\s*#EXTM3U/i.test(text))return"";
   var lines=text.split(/\r?\n/).map(function(x){return x.trim()}).filter(Boolean),next="";
   for(var i=0;i<lines.length;i++)if(/^#EXT-X-STREAM-INF:/i.test(lines[i])){
    for(var j=i+1;j<lines.length;j++)if(lines[j][0]!=="#"){next=lines[j];break}
    if(next)break;
   }
   if(next){
    var childUrl=namedReaderManifestUrl(next,url);
    if(!childUrl)return"";
    var child=await namedReaderBytes(childUrl,referer);if(!child)return"";
    url=child.url;text=namedReaderSourceText(child.bytes);continue;
   }
   var media="";
   for(var k=0;k<lines.length;k++)if(/^#EXTINF:/i.test(lines[k])){
    for(var m=k+1;m<lines.length;m++)if(lines[m][0]!=="#"){media=lines[m];break}
    if(media)break;
   }
   if(!media)return"";
   var segmentUrl=namedReaderManifestUrl(media,url);if(!segmentUrl)return"";
   var segment=await namedReaderBytes(segmentUrl,referer);
   return segment&&namedReaderSegmentBytes(segment.bytes)?"hls-segment-prefix":"";
  }
  return"";
 }
 if(/(?:dash\+xml|\.mpd(?:[?#]|$))/i.test(type+" "+mediaUrl)){
  if(!/(?:<MPD[\s>]|<\?xml[\s\S]{0,500}<MPD[\s>])/i.test(initial))return"";
  var template=(initial.match(/<SegmentTemplate\b[^>]{0,2000}>/i)||[])[0]||"",
      representation=(initial.match(/<Representation\b[^>]{0,2000}>/i)||[])[0]||"";
  if(!template)return"";
  var init=namedReaderManifestAttr(template,"initialization"),media=namedReaderManifestAttr(template,"media"),
      repId=namedReaderManifestAttr(representation,"id");
  if(!init||!media)return"";
  var num=Number(namedReaderManifestAttr(template,"startNumber")||1),time=(initial.match(/<S\b[^>]*\bt="(\d{1,15})"/)||[])[1]||"0";
  if(!Number.isSafeInteger(num)||num<0)return"";
  function expand(value){
   var v=value.replace(/\$RepresentationID\$/g,repId).replace(/\$Number(?:%0(\d+)d)?\$/g,function(_match,width){return width?String(num).padStart(Math.min(10,Number(width)),"0"):String(num)}).replace(/\$Time\$/g,time);
   return namedReaderManifestUrl(v,mediaUrl);
  }
  var initUrl=expand(init),mediaSegment=expand(media);
  if(!initUrl||!mediaSegment)return"";
  var initResponse=await namedReaderBytes(initUrl,referer),mediaResponse=await namedReaderBytes(mediaSegment,referer);
  return initResponse&&mediaResponse&&namedReaderSegmentBytes(initResponse.bytes)&&namedReaderSegmentBytes(mediaResponse.bytes,"dash-media")?"dash-segment-prefix":"";
 }
 return"";
}
async function verifyNamedReaderTerminal(row){
 var u=s(row&&row.url),ref=s(row&&row.referer)||c.baseUrl+"/";
 if(!u||bad(u))return null;
 var abort=new AbortController(),timer=setTimeout(function(){try{abort.abort()}catch(_e){}},Math.max(Number(c.timeoutMs)||9000,14000));
 try{
  var headers=Object.assign({Accept:"application/vnd.apple.mpegurl,application/dash+xml,video/*,application/octet-stream,*/*;q=0.5",
    Range:"bytes=0-16383"},hdr(ref,u));
  var response=await g.fetch(u,{method:"GET",redirect:"follow",headers:headers,signal:abort.signal});
  if(!response||!response.ok)return null;
  var resultUrl=s(response.url||u),type=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-type")):"";
  var disposition=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-disposition")):"";
  if(bad(resultUrl)||/(?:text\/html|application\/(?:json|javascript))/i.test(type))return null;
  /* HLS/DASH MIME alone cannot prove a reachable segment. Require a real
     segment prefix only on Brain-generated candidate readers; native rows
     remain untouched. */
  if(/(?:mpegurl|dash\+xml|\.m3u8?(?:[?#]|$)|\.mpd(?:[?#]|$))/i.test(type+" "+resultUrl)){
   var manifestBytes=await prefixBytes(response,abort);
   var terminal=await namedReaderManifestProof(resultUrl,ref,type,manifestBytes);
   if(!terminal){brainCausal("source_owned_named_reader_manifest_segment_unverified");return null}
   brainCausal("source_owned_named_reader_manifest_segment_verified");
   return{url:resultUrl,referer:ref,direct:true,proof:terminal};
  }
  /* A server-declared video MIME, filename or HTTP 206 is not playable
     authority by itself. A separate bounded byte prefix must identify an
     actual container or transport payload, never HTML with video/mp4 headers.
     HLS/DASH manifests were checked above, including the first segment. */
  var bytes=await prefixBytes(response,abort);
  if(!namedReaderSegmentBytes(bytes))return null;
  var signature=binaryProof(bytes)||"observed-transport-prefix";
  return{url:resultUrl,referer:ref,direct:true,proof:signature};
 }catch(_e){return null}
 finally{clearTimeout(timer);try{abort.abort()}catch(_e){}}
}
/* Work identity belongs to the provider-owned page that offers readers,
   NOT to the independent CDN/video host. The request TMDB ID and an IMDb
   crosswalk are verified against the page's own Next.js movie record, never
   merely a route parameter, image, title, player label or stream URL. */
function sourceOwnedMoviePageIdentity(page,root,q,m){
 if(!page||origin(s(page.url))!==root||!/text\/html/i.test(s(page.type)))return null;
 var lane=s(q.mediaType).toLowerCase(),episodic=lane==="tv"||lane==="anime";
 var route;
 try{route=new URL(s(page.url)).pathname.match(episodic?/^\/tv\/([1-9][0-9]{0,14})(?:-[a-z0-9-]+)?\/?$/i:/^\/movies\/([1-9][0-9]{0,14})(?:-[a-z0-9-]+)?\/?$/i)}catch(_e){return null}
 if(!route||route[1]!==s(q.tmdbId))return null;
 var raw=s(page.body);
 if(raw.length<150||raw.length>1572864)return null;
 /* An independently serialized source record is required. A reflected URL
    segment and a suggested link are not authority. */
 if(!/<script\b[^>]{0,600}type=["']application\/ld\+json["'][^>]*>[\s\S]{0,10000}"@type"\s*:\s*"Movie"/i.test(raw))return null;
 var decoded=raw.replace(/\\(["'])/g,"$1");
 if(!episodic){
  var record=/"id"\s*:\s*([1-9][0-9]{0,14})\s*,\s*"imdb_id"\s*:\s*(?:"(tt[0-9]{7,12})"|null)/gi,found;
  while((found=record.exec(decoded))!==null){
   if(found[1]!==s(q.tmdbId))continue;
   if(s(q.imdbId)&&(!found[2]||found[2].toLowerCase()!==s(q.imdbId).toLowerCase()))continue;
   return{tmdbId:found[1],imdbId:s(found[2]).toLowerCase(),mediaType:"movie"};
  }
  return null;
 }
 var season=Number(q.season),episode=Number(q.episode);
 if(!Number.isInteger(season)||season<1||!Number.isInteger(episode)||episode<1)return null;
 var labels=[],seen={};
 function addLabel(v){v=s(v).replace(/\s*\(\d{4}\)\s*$/,"");if(!v)return;var key=n(v);if(!key||seen[key])return;seen[key]=1;labels.push(key)}
 addLabel(q.title);addLabel(q.name);addLabel(q.label);
 if(m){addLabel(m.title);for(var ai=0;ai<(m.aliases||[]).length;ai++)addLabel(m.aliases[ai])}
 if(!labels.length)return null;
 var idRe=new RegExp('"id"\\s*:\\s*'+s(q.tmdbId)+'(?![0-9])','g'),hit;
 while((hit=idRe.exec(decoded))!==null){
  var window=decoded.slice(hit.index,hit.index+1400);
  if(!/"first_air_date"\s*:/.test(window)&&!/"number_of_seasons"\s*:/.test(window))continue;
  var nameMatch=/"name"\s*:\s*"([^"]{1,300})"/.exec(window);
  if(!nameMatch)continue;
  var sourceName=s(nameMatch[1]);
  if(!sourceName||labels.indexOf(n(sourceName))<0)continue;
  return{tmdbId:s(q.tmdbId),imdbId:"",mediaType:lane,season:season,episode:episode};
 }
 return null;
}
async function sourceOwnedMoviePage(root,q){
 if(!/^[1-9][0-9]{0,13}$/.test(s(q.tmdbId)))return null;
 /* Prefer the source site's actual TMDB-only route when supported. Official
    Nuvio requests can contain only the catalogue ID; a title/slug fetched
    from third-party metadata must NOT be required to reach readers. The HTTP
    route itself is never identity proof; the same verified page record gate
    applies to both the short route and slug fallbacks. Resolve the
    independently known IMDb crosswalk FIRST when possible: accepting a source
    page before a reachable TMDB/IMDb contradiction is checked would
    incorrectly authorize the wrong film's reader templates. */
 var lane=s(q.mediaType).toLowerCase(),episodic=lane==="tv"||lane==="anime";
 var routeName=episodic?"tv":"movies";
 var pageStarted=Date.now(),pageBudget=Math.max(8000,Math.min(16000,Number(c.timeoutMs||9000)*2));
 var m=await meta(q);
 var shortUrl=root+"/"+routeName+"/"+encodeURIComponent(q.tmdbId)+"?streaming=true";
 var direct=await req(shortUrl,false,root+"/");
 var shortProof=sourceOwnedMoviePageIdentity(direct,root,q,m);
 if(shortProof)return{page:direct,identity:shortProof};
 var labels=[m.title].concat(Array.isArray(m.aliases)?m.aliases:[]),seen={},count=0;
 for(var i=0;i<labels.length&&count<4;i++){
  if(Date.now()-pageStarted>pageBudget)break;
  var part=slug(labels[i]);if(!part||seen[part]||part.length>140)continue;
  seen[part]=1;count++;
  var url=root+"/"+routeName+"/"+encodeURIComponent(q.tmdbId)+"-"+part+"?streaming=true";
  var page=await req(url,false,root+"/");
  var siteProof=sourceOwnedMoviePageIdentity(page,root,q,m);
  if(siteProof)return{page:page,identity:siteProof};
 }
 return null;
}
/* An observed page identity proof travels with a working media row; a
   third-party player never has to provide or assert the film catalogue ID. */
function namedReaderStream(row,work){
 var value={name:c.providerName+" - "+s(row.readerLabel),
   title:c.providerName+" - "+s(work&&work.title),url:row.url,quality:"HD",
   headers:hdr(row.referer||c.baseUrl+"/",row.url),isDirect:true};
 var identity=row&&row.sourceOwnedPageIdentity;
 if(identity&&/^[1-9][0-9]{0,14}$/.test(s(identity.tmdbId))){
  var mediaType=s(identity.mediaType||"movie").toLowerCase();
  if(mediaType!=="movie"&&mediaType!=="tv"&&mediaType!=="anime")mediaType="movie";
  value.niakvioIdentityAuthority="source-owned-reader-page-tmdb-v1";
  value.niakvioIdentityMediaType=mediaType;
  value.niakvioIdentityTmdbId=s(identity.tmdbId);
  value.niakvioIdentitySourcePageMatched=true;
  if(/^tt[0-9]{7,12}$/i.test(s(identity.imdbId)))
   value.niakvioIdentityImdbId=s(identity.imdbId).toLowerCase();
  if(mediaType!=="movie"){
   value.niakvioIdentitySeason=Number(identity.season);
   value.niakvioIdentityEpisode=Number(identity.episode);
  }
  value.niakvioPresentationOnly=true;
 }
 return value;
}
async function sourceOwnedNamedReaderRecovery(q){
 var lane=s(q.mediaType).toLowerCase();
 if(!c.scriptedRequestMining||(lane!=="movie"&&lane!=="tv"&&lane!=="anime")||!Array.isArray(c.sourceReaderOrigins)||
    !c.sourceReaderOrigins.length)return[];
 if(lane!=="movie"){
  var season=Number(q.season),episode=Number(q.episode);
  if(!Number.isInteger(season)||season<1||!Number.isInteger(episode)||episode<1)return[];
 }
 var started=Date.now(),budget=Math.max(12000,Math.min(26000,Number(c.timeoutMs||9000)*3));
 function outOfTime(extra){return Date.now()-started>budget+Number(extra||0)}
 var rootsSeen={},roots=c.sourceReaderOrigins.slice(0,3),results=[];
 for(var ri=0;ri<roots.length;ri++){
  var root=origin(s(roots[ri]));if(!root||root==="null"||rootsSeen[root]||bad(root+"/"))continue;
  rootsSeen[root]=1;
  var sourcePage=await sourceOwnedMoviePage(root,q);
  if(!sourcePage){brainCausal("source_owned_named_reader_page_identity_unverified");continue}
  brainCausal("source_owned_named_reader_page_identity_verified");
  if(outOfTime(0))break;
  /* A source-owned movie record can carry its independently resolved IMDb
     crosswalk. Use it to construct IMDb-addressed named reader URLs when the
     optional TMDB external_ids call failed; never infer it from a player or
     overwrite a conflicting request IMDb (the page verifier rejects that). */
  if(!s(q.imdbId)&&/^tt[0-9]{7,12}$/i.test(s(sourcePage.identity.imdbId)))
   q.imdbId=s(sourcePage.identity.imdbId).toLowerCase();
  var landing=await req(root+"/",false,root+"/");
  if(!landing||origin(landing.url)!==root||!/text\/html/i.test(s(landing.type)))continue;
  var html=s(landing.body).slice(0,262144),assetUrls=[],seenAssets={},match;
  var scripts=/<script\b[^>]{0,1024}\bsrc\s*=\s*(["'])([^"']{1,800})\1/gi,scanned=0;
  while((match=scripts.exec(html))!==null&&scanned++<72&&assetUrls.length<2){
   var asset=abs(match[2],landing.url);
   // Static JS is not a playable media URL; nevertheless a same-origin,
   // explicitly linked script is safe to READ as inert source evidence.
   // bad() intentionally rejects .js for MEDIA traversal, so it must not
   // veto this distinct source-observation capability.
   if(!asset||seenAssets[asset]||origin(asset)!==root||
      !externalScriptOwned(asset,landing.url))continue;
   try{if(!/^\/_next\/static\/chunks\/app\/layout-[A-Za-z0-9._-]{6,120}\.js$/.test(new URL(asset).pathname))continue}
   catch(_e){continue}
   seenAssets[asset]=1;assetUrls.push(asset);
  }
  for(var ai=0;ai<assetUrls.length;ai++){
   if(outOfTime(0))break;
   var scriptDoc=await req(assetUrls[ai],false,landing.url);
   if(!scriptDoc||origin(scriptDoc.url)!==root||!/javascript|text\/plain/i.test(s(scriptDoc.type)))continue;
   var code=s(scriptDoc.body);
   if(code.length<100||code.length>262144)continue;
   var candidates=sourceOwnedNamedReaderRows(code,q);
   if(!candidates.length)continue;
   brainCausal("source_owned_named_reader_candidates");
   var limit=Math.min(candidates.length,c.maxReaderAttempts),ordered=new Array(limit),next=0;
   /* First make ONE bounded source-document request for EVERY named reader,
      before any rich iframe can exhaust the shared worker fetch budget.
      Cache even negative responses for this invocation; OFF players are not
      retried or repaired, but their existing authorized peer fallback remains.
      No media is announced until the ordinary terminal-byte verification. */
   var firstPass=new Array(limit),firstNext=0;
   async function probeReaderHead(){
    while(true){
     var index=firstNext++;if(index>=limit||outOfTime(0))return;
     brainCausal("source_owned_named_reader_attempted");
     var reader=candidates[index];
     firstPass[index]=reader&&!bad(reader.url)?await req(reader.url,false,landing.url):null;
    }
   }
   var firstWorkers=[];
   for(var fi=0;fi<Math.min(4,limit);fi++)firstWorkers.push(probeReaderHead());
   await Promise.all(firstWorkers);
   /* The cheapest reader first: a page with a concrete <video>/<source>
      transport URL must not be starved by early iframe-heavy (possibly OFF)
      siblings. Ranking is only scheduling evidence: no title/identity/media
      proof is promoted until verifyNamedReaderTerminal fetches real bytes. */
   var resolveOrder=[];
   function headMediaPriority(index){
    var doc=firstPass[index];if(!doc)return 0;
    if(doc.proof&&/^(?:mime|range|body|mp4-signature|hls-prefix|dash-prefix)$/.test(s(doc.proof)))return 30;
    var body=s(doc.body).slice(0,20000);
    if(/<(?:video|source)\b[^>]{0,800}\b(?:src|data-src)\s*=/i.test(body))return 20;
    if(/<iframe\b/i.test(body))return 5;
    return 1;
   }
   for(var ro=0;ro<limit;ro++)resolveOrder.push(ro);
   resolveOrder.sort(function(a,b){return headMediaPriority(b)-headMediaPriority(a)||a-b});
   async function worker(){
    while(true){
     var position=next++;
     if(position>=limit||outOfTime(4000))return;
     var index=resolveOrder[position];
     var reader=candidates[index];
     if(firstPass[index]===undefined&&outOfTime(0))continue;
     var readerScope={__niakNamedReaderRouteBudget:{remaining:c.maxReaderRouteVisits,reported:false},__niakDeadline:started+budget+5000};
     var hits=await resolve(reader.url,landing.url,0,readerScope,q,firstPass[index]);
     ordered[index]=[];
     for(var hi=0;hi<hits.length&&ordered[index].length<4;hi++){
      if(!hits[hi]||hits[hi].direct!==true||!hits[hi].proof)continue;
      var independentlyVerified=await verifyNamedReaderTerminal(hits[hi]);
      if(!independentlyVerified)continue;
      var row=Object.assign({},hits[hi],independentlyVerified,
       {readerLabel:reader.label,sourceOwnedPageIdentity:sourcePage.identity});
      ordered[index].push(row);
      brainCausal("source_owned_named_reader_terminal");
     }
    }
   }
   var workers=[];
   for(var wi=0;wi<Math.min(4,limit);wi++)workers.push(worker());
   await Promise.all(workers);
   for(var oi=0;oi<ordered.length;oi++){
    var accepted=ordered[oi]||[];
    for(var pi=0;pi<accepted.length&&results.length<c.maxEmbeds;pi++)results.push(accepted[pi]);
   }
   if(results.length)return unique(results).slice(0,c.maxEmbeds);
  }
 }
 return [];
}
async function recover(q,sourceReaderAlreadyAttempted){if(c.types.indexOf(q.mediaType)<0)return[];var m=await meta(q);if(!m.title)return[];q.__meta=m;if(c.sessionBootstrap)try{await req(c.baseUrl+"/",false,c.baseUrl+"/")}catch(_e){}var cand=[],directRank={},sl=slug(m.title),sharedSeen={},scriptBootstrapped=0;for(var i=0;i<c.directPaths.length;i++){var dp=c.directPaths[i],qm=s(q.mediaType).toLowerCase();if(/\{(?:season|episode)\}/i.test(dp)&&qm==="movie")continue;if(/(?:^|\/)(?:movie|movies|film|films)(?:\/|$)/i.test(dp)&&qm!=="movie")continue;if(/(?:^|\/)(?:tv|series)(?:\/|$)/i.test(dp)&&qm==="movie")continue;var du=abs(expandRoute(dp,q,m,sl,{}),c.baseUrl+"/");if(du){cand.push(du);directRank[du]=/\{(?:tmdbId|imdbId|id)\}/i.test(dp)?2:1}}var recipes=Array.isArray(c.requestRecipes)?c.requestRecipes.slice():[];recipes.sort(function(a,b){var ap=a&&a.streamProof?1:0,bp=b&&b.streamProof?1:0;if(ap!==bp)return bp-ap;var ar=s(a&&a.role),br=s(b&&b.role),order={player:0,source:1,api:2,episode:3,detail:4,search:5};return (order[ar]==null?9:order[ar])-(order[br]==null?9:order[br])});var bound={},executed={};for(var pass=0;pass<c.maxRecipePasses&&cand.length<c.maxPages*2;pass++){var progressed=false;for(var x=0;x<recipes.length&&cand.length<c.maxPages*2;x++){if(executed[x]||!bindingsReady(recipes[x],bound))continue;executed[x]=1;progressed=true;var rd=await requestRecipe(recipes[x],q,m,sl,bound);if(rd){collectRecipeBindings(rd,bound,m,q);cand=cand.concat(recipeCandidates(rd,m,q));
/* NIAKVIO_RECIPE_PLAYER_SCRIPT_BOOTSTRAP_V1
  A successful, explicitly owned player recipe can return its HTML directly.
  Its <script src> assets are otherwise treated as navigation candidates
  and never enter the static request miner (which only ran from resolve()).
  Inspect at most TWO response documents, only while the profile explicitly
  enables script mining. No foreign redirect receives script authority.
  Media is still verified by the ordinary resolve/probe and identity gates. */
if(scriptBootstrapped<2&&c.scriptedRequestMining&&
   (c.newStrategyId==="external_player_script_request_bootstrap_v1"||
    c.newStrategyId==="player_response_continuation_v1")&&
   typeof rd.body==="string"&&rd.body.length<=262144&&/<script\b/i.test(rd.body)){
  var playerRecipeOrigin=false;
  try{
    var currentPage=new URL(s(rd.url)),recipeOrigin=new URL(s(recipes[x].origin||c.baseUrl));
    playerRecipeOrigin=(
      currentPage.origin===recipeOrigin.origin||
      c.endpointOrigins.indexOf(currentPage.origin)>=0
    )&&externalScriptOwned(currentPage.toString(),currentPage.toString())
  }catch(_e){}
  if(playerRecipeOrigin){
    scriptBootstrapped++;
    var scriptDocs=await documentRequestBootstrap(rd.body,rd.url,q,recipes[x].origin||c.baseUrl+"/");
    for(var sd=0;sd<scriptDocs.length&&sd<6;sd++){
      var scriptDoc=scriptDocs[sd];
      if(!scriptDoc||!scriptDoc.url)continue;
      if(scriptDoc.proof&&mediaProof(scriptDoc.url,scriptDoc.type,"",scriptDoc.disposition))
        cand.push(scriptDoc.url);
      else cand=cand.concat(recipeCandidates(scriptDoc,m,q));
    }
  }
}
}}if(!progressed)break}var searchPaths=(c.searchPaths||[]).slice().sort(function(a,b){function r(p){p=s(p).toLowerCase();return /do=search|engine\/ajax\/search/.test(p)?0:/\/search\/|\/recherche\//.test(p)?2:1}return r(a)-r(b)});var searchTitles=c.aliasSearch&&Array.isArray(m.aliases)&&m.aliases.length?m.aliases.slice(0,6):[m.title],searchAttempts=0,searchLimit=Math.min(12,Math.max(1,c.maxPages));for(var st=0;st<searchTitles.length&&searchAttempts<searchLimit;st++){var searchTitle=s(searchTitles[st]);if(!searchTitle)continue;var searchMeta={title:searchTitle,year:m.year,aliases:m.aliases};var remaining=searchLimit-searchAttempts,reserved=Math.min(searchTitles.length-st-1,remaining-1),titleBudget=Math.max(1,remaining-reserved);for(var j=0;j<searchPaths.length&&j<titleBudget&&searchAttempts<searchLimit;j++){searchAttempts++;var u=abs(expandRoute(searchPaths[j],q,searchMeta,slug(searchTitle),bound),c.baseUrl+"/"),doc=await req(u,false,c.baseUrl+"/");if(doc&&doc.body){var titleScoped=contextualSearchUrls(doc.body,doc.url||u,m,q);if(titleScoped.length){for(var tsi=0;tsi<titleScoped.length;tsi++)directRank[titleScoped[tsi]]=Math.max(directRank[titleScoped[tsi]]||0,2)}var searchRows=titleScoped.length?titleScoped:titleScoped.identityContradiction?[]:episodeFilter(urls(doc.body,doc.url||u),q);cand=cand.concat(searchRows.sort(function(a,b){return score(b,m,q)-score(a,m,q)}).slice(0,c.maxPages));if(titleScoped.length)break;}}}if(c.dleLiveSearch&&!cand.length){for(var ds=0;ds<searchTitles.length&&ds<4;ds++){var dq=s(searchTitles[ds]);if(!dq)continue;var drows=episodeFilter(await dleLiveSearchUrls(dq),q).sort(function(a,b){return score(b,m,q)-score(a,m,q)});var dkept=0;for(var di=0;di<drows.length&&di<c.maxPages;di++){if(score(drows[di],m,q)>0){cand.push(drows[di]);dkept++}}if(dkept)break}}cand=Array.from(new Set(cand)).filter(Boolean).sort(function(a,b){return (directRank[b]||0)-(directRank[a]||0)||score(b,m,q)-score(a,m,q)}).slice(0,c.maxPages);var found=[];for(var k=0;k<cand.length&&found.length<c.maxEmbeds;k++){var r=await resolve(cand[k],c.baseUrl+"/",0,sharedSeen,q);found=found.concat(r)}if(!found.length&&!sourceReaderAlreadyAttempted&&c.scriptedRequestMining&&c.sourceReaderOrigins.length){var sourceReaders=await sourceOwnedNamedReaderRecovery(q);found=found.concat(sourceReaders)}return unique(found).slice(0,c.maxEmbeds).map(function(row,i){if(row.readerLabel)return namedReaderStream(row,m);var rowOut={name:c.providerName+(i?" #"+(i+1):""),title:c.providerName+" - "+m.title,url:row.url,quality:"HD",headers:hdr(row.referer||c.baseUrl+"/",row.url),isDirect:row.direct===true||media(row.url,"","")};if(row.dleIdentity&&/^[1-9][0-9]{0,14}$/.test(s(row.dleIdentity.tmdbId))){var dIdentityType=s(row.dleIdentity.mediaType).toLowerCase();if(dIdentityType==="movie"){rowOut.niakvioIdentityAuthority="source-owned-reader-page-tmdb-v1";rowOut.niakvioIdentityMediaType="movie";rowOut.niakvioIdentityTmdbId=s(row.dleIdentity.tmdbId);rowOut.niakvioIdentitySourcePageMatched=true;rowOut.niakvioPresentationOnly=true}else if((dIdentityType==="tv"||dIdentityType==="anime")&&Number.isInteger(Number(row.dleIdentity.season))&&Number(row.dleIdentity.season)>=0&&Number.isInteger(Number(row.dleIdentity.episode))&&Number(row.dleIdentity.episode)>=1){rowOut.niakvioIdentityAuthority="source-owned-reader-page-tmdb-v1";rowOut.niakvioIdentityMediaType=dIdentityType;rowOut.niakvioIdentityTmdbId=s(row.dleIdentity.tmdbId);rowOut.niakvioIdentitySeason=Number(row.dleIdentity.season);rowOut.niakvioIdentityEpisode=Number(row.dleIdentity.episode);rowOut.niakvioIdentitySourcePageMatched=true;rowOut.niakvioPresentationOnly=true}}return rowOut})}
function captureCandidate(u){if(!u||bad(u))return false;return playerScore(u,c.baseUrl+"/")>=120}
function requestHeader(init,name){var h=init&&init.headers;if(!h)return"";name=s(name).toLowerCase();try{if(typeof h.get==="function")return s(h.get(name)||h.get(name[0].toUpperCase()+name.slice(1)))}catch(_e){}if(Array.isArray(h)){for(var i=0;i<h.length;i++){var row=h[i];if(Array.isArray(row)&&s(row[0]).toLowerCase()===name)return s(row[1])}return""}if(typeof h==="object"){var keys=Object.keys(h);for(var j=0;j<keys.length;j++)if(s(keys[j]).toLowerCase()===name)return s(h[keys[j]])}return""}
function capturedRows(rows){return unique(rows).slice(0,c.maxEmbeds).map(function(row,i){return{name:c.providerName+" Captured"+(i?" #"+(i+1):""),title:c.providerName+" Captured Player",url:row.url,quality:"HD",headers:hdr(row.referer||c.baseUrl+"/",row.url),isDirect:row.direct===true||media(row.url,"","")}})}
async function salvageRuntimeResponses(docs,q){if(!Array.isArray(docs)||!docs.length)return[];var m=await meta(q),cand=[],seen={},out=[];for(var i=0;i<docs.length&&i<12;i++){var doc=docs[i]||{},body=doc.body,base=s(doc.url)||c.baseUrl+"/",rows=[];
/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_START */
if(c.newStrategyId==="media_response_shape_inference_v1"){rows=responseShapeRows(body,base,m,q)}
else
/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_END */
{var scopedIdentityRows=identityScopedSalvageRows(body,base,m,q);if(scopedIdentityRows!==null){rows=scopedIdentityRows}else if(body&&typeof body==="object"){rows=jsonUrls(body,base,0,[],{})}else{var raw=s(body);try{rows=jsonUrls(JSON.parse(raw),base,0,[],{})}catch(_e){rows=urls(raw,base)}}}rows=episodeFilter(rows,q).sort(function(a,b){return score(b,m,q)-score(a,m,q)});for(var j=0;j<rows.length&&cand.length<c.maxPages*2;j++){var u=s(rows[j]);if(!u||seen[u])continue;seen[u]=1;cand.push({url:u,referer:base})}}for(var k=0;k<cand.length&&out.length<c.maxEmbeds;k++)out=out.concat(await resolve(cand[k].url,cand[k].referer,0,{},q));return unique(out).slice(0,c.maxEmbeds)}
/* NIAKVIO_OBSERVED_READER_HTML_SCRIPT_CAPTURE_V1
   The provider's *native* reader may fetch an opaque owned player page before
   returning zero rows. Route recovery never sees this response: captureCandidate
   requires lexical URL intent and requestRecipe does not own native fetches.
   Capture only bounded HTML via clone() during the original getStreams call,
   and compile same-origin static requests after the native reader has failed.
   No remote script is evaluated and no page body survives this invocation. */
/* Bounded reader HTML prefix: unlike rejecting >128 KiB pages outright,
   inspect the same first 128 KiB that the worker's responseStructure sees.
   Do not evaluate remote scripts, persist response bodies or consume the
   original response stream. Stream reading is bounded even for huge pages. */
/* NIAKVIO_OBSERVED_READER_INDEPENDENT_TAIL_SAMPLES_V1
   The structure observer checks both HTML head/tail. The executable reader
   must have the same bounded opportunity to inspect late script src tags.
   Independent fragments NEVER get concatenated: doing so could fabricate
   tags/imports across an unobserved gap. No address or HTML is persisted. */
async function observedReaderHtmlSamples(response){
 var clone=response.clone(),headLimit=131072,tailLimit=65536,readCap=524288;
 if(clone.body&&typeof clone.body.getReader==="function"&&typeof TextDecoder==="function"){
  var reader=clone.body.getReader(),decoder=new TextDecoder(),head="",tail="",chars=0,bytes=0,complete=false;
  try{
   while(bytes<readCap){
    var part=await reader.read();
    if(!part||part.done){complete=true;break}
    var chunk=part.value;if(!chunk||!chunk.byteLength)continue;
    var take=Math.min(chunk.byteLength,readCap-bytes);
    var piece=decoder.decode(chunk.subarray(0,take),{stream:true});
    bytes+=take;chars+=piece.length;
    if(head.length<headLimit)head+=(piece.slice(0,headLimit-head.length));
    tail=(tail+piece).slice(-tailLimit);
    if(take<chunk.byteLength)break;
   }
   if(complete){
    var last=decoder.decode();chars+=last.length;
    if(head.length<headLimit)head+=last.slice(0,headLimit-head.length);
    tail=(tail+last).slice(-tailLimit);
   }
  }finally{
   try{var cancelled=reader.cancel();if(cancelled&&typeof cancelled.catch==="function")cancelled.catch(function(){})}catch(_e){}
   try{reader.releaseLock()}catch(_e){}
  }
  if(!complete)return[head];
  return chars>131072?[head.slice(0,65536),tail]:[head];
 }
 var body=await clone.text();
 if(typeof body!=="string")return[];
 if(body.length>readCap)return[body.slice(0,headLimit)];
 return body.length>131072?[body.slice(0,65536),body.slice(-tailLimit)]:[body];
}
/* Separate ephemeral navigational player trust from provider ownership:
   a provider-owned Referer and explicit player path may authorize bounded
   same-origin script inspection on a reached third-party player page.
   This NEVER marks the external host provider-owned or grants media proof. */
/* An external player URL can be opaque; its lack of /embed or /watch
   is not evidence that the actual observed HTML is unrelated.
   Require a REAL explicit provider-owned request Referer and a source-owned
   static player/reader script in that precise HTML response before allowing
   third-party script mining. No foreign URL gains provider authority. */
function observedReaderHtmlProviderRefAnchored(u,ref){try{
 var a=new URL(s(u)),r=new URL(s(ref)),b=new URL(c.baseUrl);
 return a.origin!==b.origin&&c.endpointOrigins.indexOf(a.origin)<0&&
  (r.origin===b.origin||c.endpointOrigins.indexOf(r.origin)>=0)&&
  externalScriptOwned(a.toString(),a.toString())
}catch(_e){return false}}
function observedReaderHtmlOwned(u,ref,html){try{
 var a=new URL(s(u)),b=new URL(c.baseUrl);
 if(!externalScriptOwned(a.toString(),a.toString()))return false;
 if(a.origin===b.origin||c.endpointOrigins.indexOf(a.origin)>=0)return true;
 if(!observedReaderHtmlProviderRefAnchored(u,ref))return false;
 if(bootstrapPlayerPathIntent(a.pathname)||
    /(?:^|[\/._-])(?:player|stream|video|reader)(?:[\/._-]|$)/i.test(a.pathname))
   return true;
 /* Generic third-party HTML documents can contain a reader-named asset.
    Without a player path marker, require an opaque *instance* identifier
    rather than granting all /page or generic content URLs reader authority. */
 var leaf=a.pathname.split("/").filter(Boolean).pop()||"";
 if(!/^[A-Za-z0-9_-]{4,80}$/.test(leaf)||!/[0-9]/.test(leaf))return false;
 var body=typeof html==="string"&&html.length<=131072?html:"";
 if(!body)return false;
 var scripts=externalScriptUrls(body,a.toString());
 var strong=scripts.some(function(url){try{
  return /(?:^|[\/._-])(?:player|source|stream|video|hls|media|reader|resolver|embed)(?:[\/._-]|$)/i.test(new URL(url).pathname)
 }catch(_e){return false}});
 var markup=/<(?:video|source|iframe)\b/i.test(body)&&scripts.length>0;
 return strong||markup
}catch(_e){return false}}
/* NIAKVIO_OBSERVED_READER_STATIC_EMBED_HANDOFF_V1:
   Static DOM from the actually reached native reader, not unrelated script
   hints. Never evaluate scripts or treat an iframe URL as media proof. */
function readerStaticEmbeds(html,page){
 var source=s(html).slice(0,131072)
  .replace(/<!--[\s\S]*?(?:-->|$)/g,"")
  .replace(/<script\b[\s\S]*?(?:<\/script\b[^>]*>|$)/gi,""),
  re=/<(iframe|video|source)\b((?:"[^"]*"|'[^']*'|[^'">]){0,2048})>/gi,
  m,out=[],seen={},scanned=0;
 while((m=re.exec(source))!==null&&scanned++<24&&out.length<4){
  var raw=htmlAttr(m[2],"src")||htmlAttr(m[2],"data-src");
  if(!raw||raw.length>1024)continue;
  var url=abs(raw,page);if(!url||seen[url]||bad(url)||!externalScriptOwned(url,url))continue;
  try{
   var path=new URL(url).pathname+new URL(url).search;
   if(m[1].toLowerCase()==="iframe"&&!/(?:^|[\/._-])(?:embed|player|watch|play|stream|video|reader|source|e|v)(?:[\/?#._-]|$)/i.test(path))continue;
   seen[url]=1;out.push(url);
  }catch(_e){}
 }
 return out;
}
async function observedReaderScriptReplay(docs,q){
  var out=[],seen={},metaRow=null; for(var i=0;i<docs.length&&out.length<c.maxEmbeds;i++){
  var entry=docs[i];if(!entry||!observedReaderHtmlOwned(entry.url,entry.ref,entry.body))continue;brainCausal("observed_reader_html_selected");if(externalScriptUrls(entry.body,entry.url).length)brainCausal("observed_reader_script_candidates");else brainCausal("observed_reader_script_empty");
  /* Reader-owned Video.js source objects may contain opaque CDN paths.
     Probe the exact observed bytes, never accept a type label alone. */
  if(!out.length){
   var ownedTyped=typedHosterSources(entry.body,entry.url,q);
   for(var ti=0;ti<ownedTyped.length&&out.length<c.maxEmbeds;ti++){
    var witnessed=await probeOpaque(ownedTyped[ti],entry.url);
    if(!witnessed)continue;
    out.push({url:witnessed.url,referer:entry.url,direct:true,proof:witnessed.proof});
    brainCausal("typed_hoster_reader_terminal_probed");
   }
  }
  var responses=await documentRequestBootstrap(entry.body,entry.url,q,entry.ref);if(responses.length)brainCausal("observed_reader_bootstrap_docs");
  for(var j=0;j<responses.length&&out.length<c.maxEmbeds;j++){
   var response=responses[j];if(!response||!response.url)continue;
   var proof=s(response.proof)||mediaProof(response.url,response.type,response.body,response.disposition);
   if(proof&&proof!=="extension"){
    out.push({url:response.url,referer:entry.url,direct:true,proof:proof});
    continue;
   }
   if(metaRow===null)metaRow=await meta(q);
   var urlsToTry=recipeCandidates(response,metaRow,q);
   for(var k=0;k<urlsToTry.length&&out.length<c.maxEmbeds;k++){
    var url=urlsToTry[k];if(seen[url])continue;seen[url]=1;
    out=out.concat(await resolve(url,response.url,0,{},q));
   }
  }
  /* A source-owned iframe may lead to a terminal response without a script
     src. Require independently observed MIME/body proof, not URL extension. */
  if(!out.length&&c.newStrategyId==="external_player_script_request_bootstrap_v1"){
   var embeds=episodeFilter(readerStaticEmbeds(entry.body,entry.url),q);
   for(var ei=0;ei<embeds.length&&out.length<c.maxEmbeds;ei++){
    brainCausal("observed_reader_embedded_candidate");
    var reached=await resolve(embeds[ei],entry.url,0,{},q);
    for(var ri=0;ri<reached.length&&out.length<c.maxEmbeds;ri++){
     var hit=reached[ri];
     if(!hit||hit.direct!==true||!hit.proof||hit.proof==="extension")continue;
     out.push(hit);brainCausal("observed_reader_embedded_terminal");
    }
   }
  }
 }
 return unique(out).slice(0,c.maxEmbeds)
}
function install(o,k){if(!o||typeof o[k]!=="function")return false;var depth=o[k].__nuvioAdaptive?Number(o[k].__nuvioAdaptiveDepth||1):0;if(depth&&(!c.retainVerifiedPredecessor||depth!==1))return false;var old=o[k];var w=async function(){__DL=Date.now()+Math.max(2000,Math.min(45000,Number(c.callBudgetMs||30000)));BS={};BQ=0;var native=[],captured=[],capturedSeen={},runtimeDocs=[],observedReaderHtml=[],observedReaderHtmlSeen={},observedReaderHtmlInspected=0,originalFetch=g.fetch,self=this,callArgs=arguments,sourceFirstRows=null,sourceFirstQuery=null;
 /* Source-owned reader discovery must precede legacy Core delegates that may
    asynchronously supersede their own request token. Keep the results for
    this call and NEVER retry an OFF host just to gain an identity label. */
 if(c.scriptedRequestMining&&c.sourceReaderOrigins.length){
  var firstQuery=args(callArgs);
  if(/^(?:movie|tv|anime)$/.test(firstQuery.mediaType)){
   sourceFirstQuery=firstQuery;
   try{sourceFirstRows=await sourceOwnedNamedReaderRecovery(firstQuery)}catch(_e){sourceFirstRows=[]}
  }
 }
 if(typeof originalFetch==="function")g.fetch=async function(input,init){var requestRef=requestHeader(init,"referer"),u=inputUrl(input),ref=requestRef||c.baseUrl+"/",captureKey=u+"|"+ref;if(captureCandidate(u)&&!capturedSeen[captureKey]){capturedSeen[captureKey]=1;captured.push({url:u,referer:ref})}var response=await originalFetch.apply(this,arguments);
if(c.scriptedRequestMining&&response&&response.ok&&typeof response.clone==="function"&&observedReaderHtmlInspected<32){
 try{
  var observedUrl=s(response.url||u),observedType=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-type")):"";

  if((observedReaderHtmlOwned(observedUrl,requestRef)||observedReaderHtmlProviderRefAnchored(observedUrl,requestRef))&&!observedReaderHtmlSeen[observedUrl]&&
     (!observedType||/(?:text\/html|application\/xhtml\+xml|text\/plain)/i.test(observedType))){
    observedReaderHtmlInspected++;
   var observedTexts=await observedReaderHtmlSamples(response),observedAccepted=false;
   for(var oi=0;oi<observedTexts.length&&oi<2;oi++){
   var observedText=observedTexts[oi];
   if(typeof observedText==="string"&&observedText.length<=131072&&/<script\b/i.test(observedText)&&observedReaderHtmlOwned(observedUrl,requestRef,observedText)){
    observedAccepted=true;

    /* NIAKVIO_OBSERVED_READER_PAGE_PRIORITY_V1:
       Keep just the three strongest same-origin HTML response documents.
       Native readers commonly fetch several generic pages before their
       actual player. A first-three queue loses the only useful script.
       Score only static, source-owned script URLs and generic path intent.
       The score does not confer any terminal-media or identity proof. */
    var knownScripts=externalScriptUrls(observedText,observedUrl),pageScore=0;
    for(var pi=0;pi<knownScripts.length&&pi<4;pi++){
     var scriptPath="";
     try{scriptPath=new URL(knownScripts[pi]).pathname.toLowerCase()}catch(_e){}
     pageScore+=2;
     if(/(?:^|[\/._-])(?:player|source|stream|video|hls|media|reader|resolver|embed)(?:[\/._-]|$)/.test(scriptPath))pageScore+=12;
     else if(/(?:^|[\/._-])(?:app|main|bundle|chunk|chunks)(?:[\/._-]|$)/.test(scriptPath))pageScore+=3;
     if(/(?:^|[\/._-])(?:analytics|vendor|ads?|cookie|tracking|polyfill)(?:[\/._-]|$)/.test(scriptPath))pageScore-=5;
    }
    try{if(bootstrapPlayerPathIntent(new URL(observedUrl).pathname))pageScore+=10}catch(_e){}
    observedReaderHtml.push({url:observedUrl,body:observedText,score:pageScore,ref:requestRef||""});
    observedReaderHtml.sort(function(a,b){return b.score-a.score});
    if(observedReaderHtml.length>3)observedReaderHtml.pop();
   }
   }
   if(observedAccepted)observedReaderHtmlSeen[observedUrl]=1;
  }
 }catch(_e){}
}
if(c.runtimeResponseSalvage&&response&&response.ok&&runtimeDocs.length<12&&typeof response.clone==="function"){try{var copy=response.clone(),type=copy.headers&&typeof copy.headers.get==="function"?s(copy.headers.get("content-type")):"";if(/(?:json|text|javascript|xml|html)/i.test(type)||!type){var body=await copy.text();if(body&&body.length<=786432)runtimeDocs.push({url:s(copy.url||u),type:type,body:body,referer:ref})}}catch(_e){}}return response};var nativeTimedOut=false;try{native=[]}catch(_){}finally{if(typeof originalFetch==="function")g.fetch=originalFetch}var query=sourceFirstQuery||args(callArgs),normalized=await normalizeNative(native,query);
 /* An already-observed native source must not prevent enumerating other
    source-owned named readers. Preserve native result order/identity and only
    append independently terminal-verified readers, within the shared cap.
    Restrict this added fanout to explicitly curated movie origins. */
 if(normalized.length){
  if(c.scriptedRequestMining&&c.sourceReaderOrigins.length&&
     /^(?:movie|tv|anime)$/.test(query.mediaType)&&normalized.length<c.maxEmbeds){
   // The existing-native path did not previously call meta(), so its IMDb
   // coordinate must be populated before the 18-reader source fanout.
   var work=await meta(query),extras=sourceFirstRows!==null?sourceFirstRows:await sourceOwnedNamedReaderRecovery(query);
   if(extras.length){
    var named=extras.map(function(row){return namedReaderStream(row,work)});
    return unique(normalized.concat(named)).slice(0,c.maxEmbeds);
   }
  }
  return normalized;
 }
 if(sourceFirstRows&&sourceFirstRows.length){
  var earlyWork=await meta(query),earlyNamed=sourceFirstRows.map(function(row){return namedReaderStream(row,earlyWork)});
  return unique(earlyNamed).slice(0,c.maxEmbeds);
 }
 if(c.scriptedRequestMining&&observedReaderHtml.length){var observed=await observedReaderScriptReplay(observedReaderHtml,query);if(observed.length)return capturedRows(observed)}if(c.runtimeResponseSalvage&&runtimeDocs.length){var salvaged=await salvageRuntimeResponses(runtimeDocs,query);if(salvaged.length)return capturedRows(salvaged)}if(captured.length){var resolved=[];for(var ci=0;ci<captured.length&&resolved.length<c.maxEmbeds;ci++){var cap=captured[ci]||{};resolved=resolved.concat(await resolve(s(cap.url),s(cap.referer)||c.baseUrl+"/",0,{},query))}if(resolved.length)return capturedRows(resolved)}var r=nativeTimedOut?[]:await recover(query,sourceFirstRows!==null);var safeNative=Array.isArray(native)?native.filter(function(row){var u=row&&s(row.url),p=mediaProof(u,s(row&&(row.mimeType||row.contentType||row.type||row.format)),"","");return !!u&&!!p&&p!=="extension"&&!U[u]&&!bad(u)}):[];return r.length?r:safeNative};w.__nuvioAdaptive=true;w.__nuvioAdaptiveDepth=depth+1;o[k]=w;return true}
/* Keep the published Core global entrypoint untouched when CommonJS is
    available. Earlier Core layers may deliberately make both entrypoints the
    SAME function: replacing global with the new decorator reenters the Core
    request-token owner and aborts its in-flight source discovery. */
 var ok=false;
 try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")}catch(_){}
 try{if(!ok&&g&&typeof g.getStreams==="function")install(g,"getStreams")}catch(_){}
})(typeof globalThis!=="undefined"?globalThis:this,{"providerName":"📺 ShuttleTV","baseUrl":"https://shuttletv.gd","runtimeRevision":"generic-core-v3","repairFocus":"lane:anime,movie,tv","censusStatus":"CHAIN REACHED","experimentVariant":0,"experimentGeneration":1,"newStrategyId":"","experimentFailureClass":"transport_blocked","negativeMemoryMatches":0,"aliasSearch":false,"runtimeResponseSalvage":false,"skipLegacyBaseRuntime":false,"documentRequestMining":false,"scriptedRequestMining":false,"dleLiveSearch":false,"sessionBootstrap":false,"endpointOrigins":["https://shuttletv.gd"],"sourceReaderOrigins":[],"maxReaderAttempts":24,"maxReaderRouteVisits":12,"types":["anime","movie","tv"],"searchPaths":["/recherche?q={query}","/recherche?query={query}","/?s={query}","/search?q={query}","/index.php?do=search&subaction=search&story={query}"],"directPaths":["/home-v1?to=/watch/movie/{tmdbId}?dv1=1","/home-v1?to=/watch/tv/{tmdbId}/{season}/{episode}?dv1=1","/watch/movie/{tmdbId}","/watch/tv/{tmdbId}/{season}/{episode}","/{slug}","/film/{slug}","/anime/{slug}","/films/{slug}","/serie/{slug}","/series/{slug}","/watch/{mediaType}/{tmdbId}","/{mediaType}/{tmdbId}","/index.php?do=search&subaction=search&story={query}"],"transitionPrefixes":[],"requestRecipes":[{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"search","route":"/recherche?q={query}","semanticType":"movie","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"search","route":"/recherche?query={query}","semanticType":"movie","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"player","route":"/watch/{mediaType}/{tmdbId}","semanticType":"movie","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","accept-language","origin","referer","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":["id"],"response":"html-or-text","role":"player","route":"/watch/{mediaType}/{binding:id}","semanticType":"movie","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"search","route":"/recherche?q={query}","semanticType":"tv","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"detail","route":"/{mediaType}/{tmdbId}","semanticType":"tv","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","referer","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"player","route":"/watch/","semanticType":"tv","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","accept-language","origin","referer","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"detail","route":"/{mediaType}/{tmdbId}","semanticType":"tv","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","referer","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"player","route":"/watch/{mediaType}/{tmdbId}","semanticType":"tv","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"search","route":"/recherche?query={query}","semanticType":"tv","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":["id"],"response":"html-or-text","role":"detail","route":"/{mediaType}/{binding:id}","semanticType":"tv","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"search","route":"/recherche?q={query}","semanticType":"anime","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"search","route":"/recherche?query={query}","semanticType":"anime","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","accept-language","origin","referer","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"detail","route":"/index.php?do=search&subaction=search&story={query}","semanticType":"anime","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","accept-language","origin","referer","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"search","route":"/recherche?q={query}","semanticType":"anime","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","accept-language","origin","referer","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"search","route":"/recherche?query={query}","semanticType":"anime","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","accept-language","origin","referer","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"detail","route":"/?s={query}","semanticType":"anime","source":"current-observation","streamProof":false},{"body":{},"bodyKind":"none","executable":true,"headerNames":["accept","accept-language","origin","referer","user-agent"],"method":"GET","origin":"https://shuttletv.gd","requiredBindings":[],"response":"html-or-text","role":"search","route":"/search?q={query}","semanticType":"anime","source":"current-observation","streamProof":false}],"contractProbes":[],"maxPages":16,"maxEmbeds":40,"maxDepth":4,"maxRecipePasses":3,"timeoutMs":9000,"callBudgetMs":30000,"userAgent":"Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36","blockedHosts":["api.themoviedb.org","arm.haglund.dev","bing.com","cloudflareinsights.com","connect.facebook.net","doubleclick.net","duckduckgo.com","fstream.top","github.com","google-analytics.com","google.co.in","google.com","googlesyndication.com","googletagmanager.com","graphql.anilist.co","gstatic.com","html.duckduckgo.com","kitsu.io","lodash.com","npms.io","openjsf.org","raw.githubusercontent.com","static.cloudflareinsights.com","support.google.com","underscorejs.org","v3-cinemeta.strem.io","www.bing.com","www.google.co.in","www.google.com","www.gstatic.com","www.yandex.com","yandex.com","cinextream.cc","embedbandit.com","multiembed.mov","embed.vidrift.net","stellarconductornexus.com"],"blockedPaths":["/beacon.min.js","/cdn-cgi/rum","/gtag/js","/troll/"]});

/* NIAKVIO_ACCEPTED_HANDOFF_PROTOCOL_V1 */
;(function(g,c){
  "use strict";
  var CFG=c||{};
  var U=CFG.ua||"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36";
  var TIMEOUT=Number(CFG.timeoutMs||9000)||9000;
  function s(v){return String(v==null?"":v).trim()}
  function pad2(n){return (Number(n)<10?"0":"")+Number(n)}
  function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
  function htmlText(html){
    var src=s(html),out="",tag=false,quote="";
    for(var i=0;i<src.length;i++){
      var ch=src.charAt(i);
      if(tag){ if(quote){if(ch===quote)quote="";} else if(ch==="\""||ch==="'")quote=ch; else if(ch===">"){tag=false;out+=" ";} continue; }
      if(ch==="<"){tag=true;quote="";continue;}
      out+=ch;
    }
    return out.replace(/&quot;|&#34;/gi,"\"").replace(/&#0?39;|&#39;|&apos;/gi,"'").replace(/&nbsp;|&#160;/gi," ").replace(/&amp;/gi,"&").replace(/\s+/g," ").trim();
  }
  function aliasHit(text,aliases){
    var n=norm(text);if(!n)return "";
    for(var i=0;i<aliases.length;i++){var a=norm(aliases[i]);if(!a)continue;if(n.indexOf(a)>=0)return s(aliases[i]);if(n.length>=4&&a.indexOf(n)>=0)return s(aliases[i]);}
    return "";
  }
  function episodeMarker(text,season,episode){
    var t=s(text).toLowerCase(),ss=String(Number(season)),ee=String(Number(episode));
    var re=new RegExp("(?:^|[^a-z0-9])s0*"+ss+"[^a-z0-9]?e0*"+ee+"(?=[^a-z0-9]|$)","i");
    if(re.test(t))return true;
    var re2=new RegExp("(?:^|[^a-z0-9])"+ss+"x0*"+ee+"(?=[^a-z0-9]|$)","i");
    return re2.test(t);
  }
  function stripSuffixTitle(v){
    var x=s(v);
    var i=x.indexOf(" - "); if(i>1)x=x.slice(0,i);
    var j=x.indexOf(" | "); if(j>1)x=x.slice(0,j);
    return s(x);
  }
  function rand(){return Math.random().toString(36).slice(2)+Date.now().toString(36)}
  async function getRes(url,opt){
    opt=opt||{};
    var h={"User-Agent":U,"Accept":opt.accept||"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"en-US,en;q=0.9,fr-FR;q=0.8"};
    if(opt.referer)h["Referer"]=opt.referer;
    if(opt.origin)h["Origin"]=opt.origin;
    if(opt.cookie)h["Cookie"]=opt.cookie;
    var ctrl=null,tid=null;
    try{
      if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(e){}},Math.min(TIMEOUT,opt.timeout||TIMEOUT));}
      var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:h,signal:ctrl?ctrl.signal:undefined});
      var text="";try{text=await r.text()}catch(e){text=""}
      return {ok:!!r.ok,status:Number(r.status)||0,url:s(r.url||url),text:s(text)};
    }catch(e){return null}
    finally{if(tid)clearTimeout(tid)}
  }
  var K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  var W=new Array(64);
  function rotr(x,n){return (x>>>n)|(x<<(32-n))}
  function shaFirst32(seed,n){
    var str=seed+":"+n,len=str.length;
    if(len>55)return -1;
    var i;for(i=0;i<16;i++)W[i]=0;
    for(i=0;i<len;i++)W[i>>2]|=str.charCodeAt(i)<<(24-((i&3)<<3));
    W[len>>2]|=0x80<<(24-((len&3)<<3));
    W[15]=len*8;
    for(i=16;i<64;i++){var x=W[i-15],y=W[i-2];var s0=rotr(x,7)^rotr(x,18)^(x>>>3);var s1=rotr(y,17)^rotr(y,19)^(y>>>10);W[i]=(W[i-16]+s0+W[i-7]+s1)|0;}
    var a=0x6a09e667,b=0xbb67ae85,c=0x3c6ef372,d=0xa54ff53a,e=0x510e527f,f=0x9b05688c,g=0x1f83d9ab,h=0x5be0cd19;
    for(var j=0;j<64;j++){
      var S1=rotr(e,6)^rotr(e,11)^rotr(e,25),ch=(e&f)^((~e)&g),t1=(h+S1+ch+K[j]+W[j])|0;
      var S0=rotr(a,2)^rotr(a,13)^rotr(a,22),maj=(a&b)^(a&c)^(b&c),t2=(S0+maj)|0;
      h=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a;a=(t1+t2)|0;
    }
    return (0x6a09e667+a)>>>0;
  }
  function solvePow(seed,bits){
    if(bits<=0)return 0;
    if(bits>=32)bits=31;
    var target=Math.pow(2,32-bits),start=Date.now(),n=0,limit=bits<=18?2000000:5000000;
    while(n<limit){
      n++;
      if(shaFirst32(seed,n)<target)return n;
      if((n&4095)===0&&Date.now()-start>6500)return 0;
    }
    return 0;
  }
  function requestInfo(args){
    var first=args&&args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};
    try{ctx=g&&g.__nuvioMediaContext||{}}catch(e){}
    var raw=s((o&&(o.nuvioInputMediaType||o.mediaType||o.type||o.canonicalMediaType||o.semanticType))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"tv").toLowerCase();
    if(raw==="series"||raw==="show")raw="tv";
    if(raw==="movie")return null;
    var semantic=raw==="anime"?"anime":"tv";
    var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
    if(!/^\d{1,12}$/.test(id))return null;
    var sr=(o&&o.season!=null?o.season:(args[2]!=null?args[2]:ctx.season)),er=(o&&o.episode!=null?o.episode:(args[3]!=null?args[3]:ctx.episode));
    var season=(sr!=null&&s(sr)!==""&&Number.isInteger(Number(sr))&&Number(sr)>=0)?Number(sr):1;
    var episode=(er!=null&&s(er)!==""&&Number.isInteger(Number(er))&&Number(er)>=1)?Number(er):1;
    var md=(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||{};
    var aliases=[];
    function add(v){v=stripSuffixTitle(v);if(v&&aliases.indexOf(v)<0)aliases.push(v);}
    add(md.title);add(md.name);add(md.original_title);add(md.original_name);add(md.english_title);
    add(o&&o.title);add(o&&o.name);add(ctx.title);
    try{var alts=md.alternative_titles&&(md.alternative_titles.titles||md.alternative_titles.results)||[];for(var i=0;i<alts.length&&aliases.length<12;i++)add(alts[i]&&(alts[i].title||alts[i].name));}catch(e){}
    try{var xs=[];if(Array.isArray(o&&o.aliases))xs=o.aliases;else if(Array.isArray(ctx.aliases))xs=ctx.aliases;else if(Array.isArray(md.aliases))xs=md.aliases;for(var j=0;j<xs.length&&aliases.length<16;j++)add(xs[j]);}catch(e){}
    if(!aliases.length)return null;
    return {id:id,semantic:semantic,season:season,episode:episode,aliases:aliases,md:md};
  }
  async function resolveHandoff(args){
    var q=requestInfo(args);if(!q)return null;
    var base=s(CFG.base).replace(/\/+$/,"");
    if(!/^https?:\/\//i.test(base))return null;
    var watchPath="/watch/tv/"+q.id+"/"+q.season+"/"+q.episode;
    // Worker transport follows the provider's dv1 loader + signed handoff and solves Quick check.
    var page=await getRes(base+"/home-v1?to="+watchPath+"?dv1=1",{referer:base+"/",accept:"text/html,application/xhtml+xml,*/*"});
    var decoded=page&&page.ok?page.text.replace(/\\\//g,"/"):"";
    var km=/https?:\/\/keepfast\.st\/embed\/tv\/(\d+)\/(\d+)\/(\d+)/i.exec(decoded);
    if(!km){
      var origin=base;
      if(page&&page.url){try{origin=new URL(page.url).origin}catch(e){}}
      if(page&&page.text){
        var ht=page.text.replace(/\\\//g,"/");
        var m=/window\.location\.replace\(\s*["'](https?:\/\/[^"'\\\s]+)/i.exec(ht)||/href=["'](https?:\/\/[^"']*\/__handoff[^"']*)/i.exec(ht)||/(https?:\/\/[a-z0-9.-]+\/__handoff[^"'\\\s<]*)/i.exec(ht);
        if(m){try{origin=new URL(m[1]).origin}catch(e){}}
      }
      var direct=await getRes(origin+watchPath,{referer:origin+"/",accept:"text/html,application/xhtml+xml,*/*",cookie:"hv=1; hv2=1"});
      var ddec=direct&&direct.ok?direct.text.replace(/\\\//g,"/"):"";
      km=/https?:\/\/keepfast\.st\/embed\/tv\/(\d+)\/(\d+)\/(\d+)/i.exec(ddec);
      if(km){page=direct;decoded=ddec;}
      else if(ddec&&/Quick check/i.test(ddec)){
        var seedRes=await getRes(origin+watchPath+"?__hvtok=1&s=1&r=0&z="+rand(),{referer:origin+watchPath,accept:"application/json,text/plain,*/*",cookie:"hv=1; hv2=1"});
        var sj=null;try{sj=JSON.parse(seedRes&&seedRes.text||"")}catch(e){}
        if(sj&&!sj.stop){
          var seed=s(sj.seed),bits=Number(sj.bits||0),n=0;
          if(seed&&bits>0)n=solvePow(seed,bits);
          if(n||!(seed&&bits>0)){
            var tokUrl=origin+watchPath+"?__hvtok=1"+(n?("&seed="+encodeURIComponent(seed)+"&n="+n):"&nc=1")+"&r=0&z="+rand();
            var tr=await getRes(tokUrl,{referer:origin+watchPath,accept:"*/*",cookie:"hv=1; hv2=1"});
            var tok=tr&&tr.ok?s(tr.text):"";
            if(/^[0-9a-f]{32}/i.test(tok)){
              var fr=await getRes(origin+watchPath,{referer:origin+"/",accept:"text/html,application/xhtml+xml,*/*",cookie:"hv=1; hv2=1; hv3="+tok.slice(0,32)});
              if(fr&&fr.ok){ddec=fr.text.replace(/\\\//g,"/");km=/https?:\/\/keepfast\.st\/embed\/tv\/(\d+)\/(\d+)\/(\d+)/i.exec(ddec);if(km){page=fr;decoded=ddec;}}
            }
          }
        }
      }
    }
    if(!km||km[1]!==q.id||Number(km[2])!==q.season||Number(km[3])!==q.episode)return null;
    var keepfastEmbed=km[0];
    var tm=/<title[^>]*>([\s\S]{1,300}?)<\/title>/i.exec(decoded);
    var pageTitle=tm?htmlText(tm[1]):"";
    var h1m=/<h1[^>]*>([\s\S]{1,400}?)<\/h1>/i.exec(decoded);
    var h1=h1m?htmlText(h1m[1]):"";
    var sourceTitle="";
    if(h1&&aliasHit(h1,q.aliases)){
      var clean=h1.replace(/\s+season\s*\d+\s*$/i,"").replace(/\s+s\d+\s*e\d+\s*$/i,"").replace(/\s+s\d+e\d+\s*$/i,"").replace(/\s*[-|].*$/,"").trim();
      sourceTitle=aliasHit(clean,q.aliases)?clean:aliasHit(h1,q.aliases);
    }
    if(!sourceTitle){
      var om=/<meta[^>]+property=["']og:title["'][^>]+content=["']([^"']+)/i.exec(decoded);
      var og=om?htmlText(om[1]):"";
      if(og&&aliasHit(og,q.aliases)){
        var clean2=og.replace(/^Watch\s+/i,"").replace(/\s*-\s*s\d+\s*e\d+\s*$/i,"");
        clean2=stripSuffixTitle(clean2);
        sourceTitle=aliasHit(clean2,q.aliases)?clean2:aliasHit(og,q.aliases);
      }
    }
    if(!sourceTitle&&pageTitle&&aliasHit(pageTitle,q.aliases)){
      var clean3=pageTitle.replace(/^Watch\s+/i,"").replace(/\s*-\s*s\d+\s*e\d+\s*$/i,"");
      clean3=stripSuffixTitle(clean3);
      sourceTitle=aliasHit(clean3,q.aliases)?clean3:aliasHit(pageTitle,q.aliases);
    }
    if(!sourceTitle||!aliasHit(sourceTitle,q.aliases))return null;
    if(!episodeMarker(h1+" "+pageTitle,q.season,q.episode))return null;
    // Resolve the provider's own KeepFast player -> signed LightServ player -> edge HLS.
    var dataUrl="https://data.keepfast.st/embed/src?type=tv&id="+encodeURIComponent(q.id)+"&s="+q.season+"&e="+q.episode;
    var kj=await getRes(dataUrl,{referer:keepfastEmbed,accept:"application/json,text/plain,*/*"});
    if(!kj||!kj.ok||!kj.text)return null;
    var kd=null;try{kd=JSON.parse(kj.text)}catch(e){kd=null}
    if(!kd||!kd.src)return null;
    if(kd.meta&&s(kd.meta.title)&&!aliasHit(s(kd.meta.title),q.aliases))return null;
    var srcUrl=s(kd.src);
    if(!/^https?:\/\//i.test(srcUrl))return null;
    var embed=await getRes(srcUrl,{referer:keepfastEmbed,accept:"text/html,application/xhtml+xml,*/*"});
    if(!embed||!embed.ok||!embed.text)return null;
    var etm=/<title[^>]*>([\s\S]{1,300}?)<\/title>/i.exec(embed.text);
    var embedTitle=etm?htmlText(etm[1]):"";
    if(!aliasHit(embedTitle,q.aliases)||!episodeMarker(embedTitle,q.season,q.episode))return null;
    var lsvm=/window\.__LSV=(\[[\s\S]*?\]);<\/script>/i.exec(embed.text);
    if(!lsvm)return null;
    var lsv=null;try{lsv=JSON.parse(lsvm[1])}catch(e){lsv=null}
    if(!Array.isArray(lsv)||!Array.isArray(lsv[0])||!lsv[1]||typeof lsv[1]!=="object")return null;
    var metaMap={};
    for(var mk in lsv[1])if(Object.prototype.hasOwnProperty.call(lsv[1],mk))metaMap[s(mk).toUpperCase()]=lsv[1][mk];
    var srcOrigin="https://stellardraftnexus.com";try{srcOrigin=new URL(srcUrl).origin}catch(e){}
    var out=[];
    for(var si=0;si<lsv[0].length&&out.length<2;si++){
      var entry=lsv[0][si]||{},magnet=s(entry.m);
      var ihm=/btih:([0-9a-f]{40})/i.exec(magnet);
      if(!ihm)continue;
      var infohash=ihm[1].toUpperCase(),meta=metaMap[infohash]||lsv[1][infohash]||null;
      var pkey=s(meta&&meta.k);
      if(!pkey)continue;
      var edge=await getRes(srcOrigin+"/lightserv/edge?h="+encodeURIComponent(infohash)+"&p="+encodeURIComponent(pkey),{referer:srcUrl,accept:"application/json,text/plain,*/*"});
      if(!edge||!edge.ok||!edge.text)continue;
      var ej=null;try{ej=JSON.parse(edge.text)}catch(e){ej=null}
      var urls=ej&&Array.isArray(ej.u)?ej.u:[];
      for(var ui=0;ui<urls.length;ui++){
        var cand=s(urls[ui]);
        if(!/^https?:\/\//i.test(cand))continue;
        var pr=await getRes(cand,{referer:srcUrl,accept:"application/vnd.apple.mpegurl,*/*"});
        if(!pr||!pr.ok||!/^\s*#EXTM3U/i.test(pr.text))continue;
        var rm=/RESOLUTION=\d+x(\d+)/i.exec(pr.text);
        var quality=rm?(rm[1]+"p"):(s(entry.q||entry.label)||"HD");
        var lang=/LANGUAGE=["']fre?["']/i.test(pr.text)?"VOSTFR":"VO";
        out.push({
          name:(s(CFG.brand)||q.semantic)+" - "+quality,
          title:sourceTitle+" S"+pad2(q.season)+"E"+pad2(q.episode)+" ["+quality+"]",
          url:cand,
          quality:quality,
          language:lang,
          provider:s(CFG.provider)||"",
          isDirect:true,
          headers:{"User-Agent":U,"Referer":srcUrl,"Accept":"*/*"},
          niakvioIdentityAuthority:"provider-source-coordinate-v1",
          niakvioIdentitySourceTitle:sourceTitle,
          niakvioIdentityMediaType:q.semantic,
          niakvioIdentitySeason:q.season,
          niakvioIdentityEpisode:q.episode,
          niakvioPresentationOnly:true
        });
        break;
      }
    }
    return out.length?out:null;
  }
  function install(container,key){
    if(!container||typeof container[key]!=="function"||container[key].__niakvioAcceptedHandoffProtocolV1)return false;
    var native=container[key];
    var wrapped=async function(){
      try{
        var rows=await resolveHandoff(arguments);
        if(rows&&rows.length)return rows;
      }catch(e){}
      return await native.apply(this,arguments);
    };
    wrapped.__niakvioAcceptedHandoffProtocolV1=true;
    container[key]=wrapped;
    return true;
  }
  var ok=false;
  try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")||install(module.exports,"streams")}catch(e){}
  try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(e){}
})(typeof globalThis!=="undefined"?globalThis:this,{"provider":"shuttletv","base":"https://shuttletv.gd","brand":"📺 ShuttleTV","ua":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36","timeoutMs":9000});
/* CLOSEFIX:PROVIDER.GENERIC.ACCEPTED_PROGRAM.RUNTIME.V1 */
/* NUVIO_GLOBAL_CORE_START_BOUNDARY_V1 */
/* STARTFIX:CORE.RUNTIME_COMPAT.V1 */
/* FIXDATA:CORE.RUNTIME_COMPAT.V1:eyJyZXZpc2lvbiI6M30= */
/* NUVIO_GLOBAL_RUNTIME_COMPAT_V1 */
;(function(g){
  "use strict";
  if(!g||g.__nuvioGlobalRuntimeCompatV1)return;
  g.__nuvioGlobalRuntimeCompatV1={revision:2};

  // NuvioDesktop's current URL polyfill stores href independently from hostname,
  // host, pathname, search and hash. Replacing hostname therefore leaves
  // URL#toString() stale. Keep the official parser, but return instances whose
  // string form is reconstructed from their current public URL fields.
  var NativeURL=g.URL;
  if(typeof NativeURL==="function"){
    function renderUrl(u){
      try{
        var protocol=String(u.protocol||"");
        var host=String(u.host||"");
        if(!host){
          host=String(u.hostname||"");
          var port=String(u.port||"");
          if(port&&host.indexOf(":")<0)host+=":"+port;
        }else if(u.hostname&&String(u.hostname)!==host.split(":")[0]){
          host=String(u.hostname||"")+(u.port?":"+String(u.port):"");
        }
        var hierarchical=protocol&&host?protocol+"//"+host:"";
        var pathname=String(u.pathname||"");
        var search=String(u.search||"");
        var hash=String(u.hash||"");
        var rendered=hierarchical+pathname+search+hash;
        if(rendered)return rendered;
        // Some official QuickJS URL polyfills expose a correct href for
        // new URL(relative, base) while leaving protocol/host/pathname empty.
        // Fall back to href only when there is nothing mutable to reconstruct.
        return String(u.href||"");
      }catch(_error){
        try{return String(u.href||"");}catch(_ignored){return "";}
      }
    }
    var staleMutableUrl=false;
    try{
      var probe=new NativeURL("https://old.invalid/a?b=1#c");
      probe.hostname="new.invalid";
      staleMutableUrl=String(probe).indexOf("new.invalid")<0;
    }catch(_error){}
    if(staleMutableUrl){
      var CompatURL=function(input,base){
        var u=arguments.length>1?new NativeURL(input,base):new NativeURL(input);
        try{
          u.toString=function(){return renderUrl(u);};
          u.toJSON=function(){return renderUrl(u);};
        }catch(_error){}
        return u;
      };
      try{CompatURL.prototype=NativeURL.prototype;}catch(_error){}
      try{
        Object.getOwnPropertyNames(NativeURL).forEach(function(name){
          if(name==="length"||name==="name"||name==="prototype")return;
          try{CompatURL[name]=NativeURL[name];}catch(_ignored){}
        });
      }catch(_error){}
      g.URL=CompatURL;
    }
  }

  // Normalize URL/Request-like inputs before the official Desktop fetch bridge.
  // QuickJS host bindings stringify arbitrary objects differently across clients;
  // the network bridge itself expects one concrete URL string.
  if(typeof g.fetch==="function"&&!g.fetch.__nuvioGlobalRuntimeCompatV1){
    var nativeFetch=g.fetch.bind(g);
    function providerTimedOut(){
      try{
        var deadline=Number(g&&g.__nuvioProviderDeadlineMs)||0;
        return deadline>0&&Date.now()>deadline;
      }catch(_error){return false;}
    }
    function providerTimeoutError(){
      var error=new Error("NiakVIO provider execution budget exceeded");
      error.name="NuvioProviderTimeoutError";
      error.code="NUVIO_PROVIDER_TIMEOUT";
      error.__nuvioProviderTimeout=true;
      return error;
    }
    var compatFetch=function(input,init){
      if(providerTimedOut())return Promise.reject(providerTimeoutError());
      var next=input;
      try{
        if(input&&typeof input==="object"){
          if(typeof input.url==="string")next=input.url;
          else if(typeof input.href==="string"||typeof input.toString==="function")next=String(input);
        }
      }catch(_error){next=input;}
      var pending;
      try{pending=nativeFetch(next,init);}catch(error){return Promise.reject(error);}
      return Promise.resolve(pending).then(function(value){
        if(providerTimedOut())throw providerTimeoutError();
        return value;
      });
    };
    compatFetch.__nuvioGlobalRuntimeCompatV1=true;
    compatFetch.__nuvioOriginal=nativeFetch;
    g.fetch=compatFetch;
  }

  // Some provider helpers install abort timeouts even though NuvioDesktop QuickJS
  // currently exposes no timer API. A positive delay is intentionally a no-op:
  // firing an abort immediately is worse than allowing the native request budget
  // to govern the request. Zero-delay callbacks keep microtask semantics.
  if(typeof g.setTimeout!=="function"){
    g.setTimeout=function(callback,delay){
      if((Number(delay)||0)<=0&&typeof callback==="function"&&typeof Promise!=="undefined"){
        Promise.resolve().then(callback).catch(function(){});
      }
      return 0;
    };
    try{g.__nuvioGlobalRuntimeCompatV1.timerShim=true}catch(_e){}
  }
  if(typeof g.clearTimeout!=="function")g.clearTimeout=function(){};
  if(typeof g.setInterval!=="function")g.setInterval=function(){return 0;};
  if(typeof g.clearInterval!=="function")g.clearInterval=function(){};

  // NuvioMobile QuickJS backs setTimeout with a host __plugin_sleep coroutine
  // job. QuickJS-kt waits for every active host job before evaluation returns,
  // so a cleared 25s deadline timer still keeps a provider call open until the
  // full delay and exhausts the 25s budget. Rebuild timers on short host slices
  // so real delays work, clearTimeout stops the sleep promptly and the captured
  // result releases any remaining deadline timers.
  var __nuvioLeakyTimer=false;
  try{
    __nuvioLeakyTimer=typeof g.setTimeout==="function"&&String(g.setTimeout).indexOf("__plugin_sleep")>=0;
  }catch(_timerError){}
  if(__nuvioLeakyTimer&&typeof __plugin_sleep==="function"){
    var __nuvioTimers=Object.create(null);
    var __nuvioTimerSeq=0;
    var __nuvioTimerActive=false;
    function __nuvioTimerNext(){
      var now=Date.now();
      var min=null;
      for(var id in __nuvioTimers){
        var entry=__nuvioTimers[id];
        if(!entry)continue;
        var due=entry.due-now;
        if(min===null||due<min)min=due;
      }
      if(min===null)return null;
      return Math.max(0,Math.min(50,Math.ceil(min)));
    }
    function __nuvioTimerPump(){
      var wait=__nuvioTimerNext();
      if(wait===null){__nuvioTimerActive=false;return;}
      __plugin_sleep(wait).then(function(){
        var now=Date.now();
        for(var id in __nuvioTimers){
          var entry=__nuvioTimers[id];
          if(!entry||entry.due>now)continue;
          if(entry.interval){entry.due=now+Math.max(1,entry.delay);}
          else{delete __nuvioTimers[id];}
          try{entry.callback.apply(g,entry.args);}catch(_callbackError){}
        }
        __nuvioTimerPump();
      },function(){__nuvioTimerActive=false;});
    }
    function __nuvioTimerSchedule(callback,delay,args,interval){
      if(typeof callback!=="function")throw new TypeError("Timer callback must be a function");
      var id=++__nuvioTimerSeq;
      var duration=Number(delay);
      if(!isFinite(duration)||duration<0)duration=0;
      duration=Math.min(Math.floor(duration),60000);
      if(interval&&duration<1)duration=1;
      __nuvioTimers[id]={callback:callback,args:args,due:Date.now()+duration,delay:duration,interval:interval};
      if(!__nuvioTimerActive){__nuvioTimerActive=true;__nuvioTimerPump();}
      return id;
    }
    function __nuvioTimerClear(id){delete __nuvioTimers[id];}
    g.setTimeout=function(callback,delay){
      return __nuvioTimerSchedule(callback,delay,Array.prototype.slice.call(arguments,2),false);
    };
    g.setInterval=function(callback,delay){
      return __nuvioTimerSchedule(callback,delay,Array.prototype.slice.call(arguments,2),true);
    };
    g.clearTimeout=__nuvioTimerClear;
    g.clearInterval=__nuvioTimerClear;
    try{g.__nuvioGlobalRuntimeCompatV1.mobileTimerShim=true}catch(_timerMarkError){}
    if(typeof g.__capture_result==="function"&&!g.__capture_result.__nuvioMobileTimerCaptureV1){
      var __nuvioOriginalCapture=g.__capture_result;
      var __nuvioCapture=function(){
        for(var id in __nuvioTimers)delete __nuvioTimers[id];
        return __nuvioOriginalCapture.apply(this,arguments);
      };
      __nuvioCapture.__nuvioMobileTimerCaptureV1=true;
      try{g.__capture_result=__nuvioCapture;}catch(_captureError){}
    }
  }
})(typeof globalThis!=="undefined"?globalThis:this);
/* CLOSEFIX:CORE.RUNTIME_COMPAT.V1 */
/* STARTFIX:CORE.CATALOGUE_ALIAS_RECOVERY.V2 */
/* FIXDATA:CORE.CATALOGUE_ALIAS_RECOVERY.V2:eyJhdXRob3JpdGF0aXZlIjpmYWxzZSwiYmFzZVVybCI6IiIsImJ1ZGdldE1zIjo0NTAwMCwiZGV0YWlsSWRBdHRyaWJ1dGVzIjpbXSwiZGlyZWN0UGF0aHMiOlsiL3tzbHVnfSJdLCJpbXBsZW1lbnRhdGlvblJldmlzaW9uIjoiYXV0aG9yaXRhdGl2ZS1yZWNvdmVyeS12MTQtZXhhY3Qtc291cmNlLWlkcyIsImxhbmd1YWdlSGludCI6IiIsIm1heEFsaWFzZXMiOjE2LCJtYXhDYW5kaWRhdGVzIjo0MCwibWF4UGxheWVycyI6NDAsIm1pcnJvckFsbG93RXBpc29kaWMiOmZhbHNlLCJtaXJyb3JSb3V0ZXMiOltdLCJtaXJyb3JUeXBlcyI6WyJtb3ZpZSJdLCJwcm92aWRlck5hbWUiOiJzaHV0dGxldHYiLCJzZWFyY2hQYXRocyI6WyIvP3M9e3F1ZXJ5fSIsIi9zZWFyY2g_cT17cXVlcnl9IiwiL3NlYXJjaD9xdWVyeT17cXVlcnl9Il0sInRpbWVvdXRNcyI6NzAwMH0= */
/* NUVIO_GLOBAL_CATALOGUE_ALIAS_RECOVERY_V2:6675668e5d06 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).replace(/&amp;|&#038;/gi,"&").split("\\/").join("/").trim()}
function baseUrl(){try{var m=typeof NIAKVIO_PROVIDER_MODEL!=="undefined"&&NIAKVIO_PROVIDER_MODEL;return s(m&&(m.officialSite||m.knownSite)||c["baseUrl"]).replace(/\/$/,"")}catch(_){return s(c["baseUrl"]).replace(/\/$/,"")}}
function norm(v){try{return s(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim()}catch(_){return s(v).toLowerCase()}}
function slug(v){return norm(v).replace(/\s+/g,"-")}
function abs(v,b){try{return new URL(s(v),b).toString()}catch(_){return""}}
function unique(values){var out=[],seen={};(values||[]).forEach(function(v){v=s(v).replace(/\s*\(\d{4}\)\s*$/,"");var k=norm(v);if(v&&k&&!seen[k]){seen[k]=1;out.push(v)}});return out}
function args(a){var first=a[0],q=first&&typeof first==="object"&&!Array.isArray(first)?Object.assign({},first):{id:first,mediaType:a[1],season:a[2],episode:a[3],settings:a[4]||{}},ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_){}q.tmdbMetadata=q.tmdbMetadata||q.tmdb_metadata||ctx.tmdbMetadata||null;q.tmdbId=s(q.tmdbId||q.tmdb_id||ctx.tmdbId);q.imdbId=s(q.imdbId||q.imdb_id||ctx.imdbId).toLowerCase();q.mediaType=s(q.canonicalMediaType||q.mediaType||q.type||q.category||ctx.canonicalMediaType||"movie").toLowerCase();q.season=Number(q.season)||0;q.episode=Number(q.episode)||0;var raw=s(q.tmdbId||q.imdbId||q.id||first),m=/^(?:imdb:)?(tt\d+)(?::(\d+):(?:(\d+)))?$/i.exec(raw);if(m){q.imdbId=q.imdbId||m[1].toLowerCase();if(!q.season&&m[2])q.season=Number(m[2])||0;if(!q.episode&&m[3])q.episode=Number(m[3])||0}else{raw=raw.replace(/^tmdb:/i,"");m=/^(\d+)(?::(\d+):(?:(\d+)))?$/.exec(raw);if(m){q.tmdbId=q.tmdbId||m[1];if(!q.season&&m[2])q.season=Number(m[2])||0;if(!q.episode&&m[3])q.episode=Number(m[3])||0}}return q}
function timeout(){try{return typeof AbortSignal!=="undefined"&&AbortSignal.timeout?AbortSignal.timeout(c.timeoutMs):undefined}catch(_){return undefined}}
function providerDeadline(){try{var d=Number(g&&g.__nuvioProviderDeadlineMs);return Number.isFinite(d)&&d>0?d:0}catch(_){return 0}}
function deadlineExpired(){var d=providerDeadline();return d>0&&Date.now()>=d}
function workDeadline(){var local=Date.now()+c.budgetMs,d=providerDeadline();return d>0?Math.min(local,d):local}
function nativeRecoveryHost(){try{return typeof g.__native_fetch==="function"}catch(_){return false}}
function nativeRecoverySearchPlan(values,cap){var out=[],routes=Math.max(1,c.searchPaths.length),aliases=Math.max(1,Math.ceil((values||[]).length/routes)),step=0,max=Math.max((values||[]).length*2,cap*routes);while(out.length<cap&&step<max){var alias=step%aliases,route=Math.floor(step/aliases)%routes,idx=alias*routes+route,u=values[idx];if(u&&out.indexOf(u)<0)out.push(u);step++}return out}
function nativeRecoveryCandidatePlan(found,guessed,cap){var out=[],f=unique(found||[]),g2=unique(guessed||[]),i=0;while(out.length<cap&&(i<f.length||i<g2.length)){if(i<f.length&&out.indexOf(f[i])<0)out.push(f[i]);if(out.length>=cap)break;if(i<g2.length&&out.indexOf(g2[i])<0)out.push(g2[i]);i++}return out.slice(0,cap)}
async function request(url,json,referer){if(deadlineExpired())return null;try{var h={Accept:json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7"};if(referer){h.Referer=referer;try{h.Origin=new URL(referer).origin}catch(_){}}var r=await g.fetch(url,{headers:h,redirect:"follow",signal:timeout()});if(!r||!r.ok)return null;return{url:s(r.url||url),body:json?await r.json():await r.text(),type:r.headers&&r.headers.get?r.headers.get("content-type"):""}}catch(_){return null}}
function altTitles(d){var a=d&&d.alternative_titles,rows=a&&(a.titles||a.results)||[];return Array.isArray(rows)?rows.map(function(x){return s(x&&x.title||x&&x.name)}).filter(Boolean):[]}
async function meta(q){var titles=unique([q.title,q.name,q.label,q.settings&&q.settings.title]),year=Number(q.year||q.settings&&q.settings.year)||0,d=q.tmdbMetadata||q.tmdb_metadata||null;try{if(!d){var ctx=g&&g.__nuvioMediaContext;d=ctx&&ctx.tmdbMetadata||null}if(d&&d.state==="ok"&&d.metadata)d=d.metadata}catch(_){}if(d){titles=unique(titles.concat([d.title,d.name,d.original_title,d.original_name]).concat(altTitles(d)));var date=s(d.release_date||d.first_air_date);year=year||Number(date.slice(0,4))||0}var tmdbId=s(q.tmdbId||d&&d.__nuvioTmdbId||d&&d.id),imdbId=s(q.imdbId||d&&d.external_ids&&d.external_ids.imdb_id).toLowerCase();return{titles:titles.slice(0,c.maxAliases),year:year,tmdbId:tmdbId,imdbId:imdbId}}
function tokens(v){var noise={the:1,a:1,an:1,le:1,la:1,les:1,un:1,une:1,de:1,des:1,du:1,and:1,et:1,film:1,movie:1,streaming:1,watch:1,voir:1,regarder:1};return norm(v).split(" ").filter(function(x){return x.length>1&&!noise[x]&&!/^\d{4}$/.test(x)})}
function aliasScore(text,m){var n=norm(text),best=-1;(m.titles||[]).forEach(function(t){var nt=norm(t),want=tokens(t);if(!want.length)return;var score=n.indexOf(nt)>=0?120:0;if(!score&&want.every(function(x){return n.indexOf(x)>=0}))score=90;if(score>best)best=score});if(best<0)return-1;var years=n.match(/\b(?:19|20)\d{2}\b/g)||[];if(m.year&&years.length&&years.indexOf(String(m.year))<0)return-1;if(m.year&&n.indexOf(String(m.year))>=0)best+=15;return best}
function plainHtml(v){var src=String(v||""),out="",i=0;while(i<src.length){if(src.charAt(i)!=="<"){out+=src.charAt(i);i++;continue}var end=src.indexOf(">",i+1);if(end<0){out+=src.slice(i);break}out+=" ";i=end+1}return out}
function links(html,base,m){var rows=[],seen={},re=/<a\b([^>]*)href=["']([^"']+)["']([^>]*)>([\s\S]*?)<\/a>/gi,x;while((x=re.exec(String(html||"")))!==null){var u=abs(x[2],base),label=s(x[1])+" "+s(x[3])+" "+plainHtml(x[4]);if(!u||seen[u])continue;seen[u]=1;var score=aliasScore(label+" "+u,m);if(score>=90)rows.push({url:u,score:score})}return rows.sort(function(a,b){return b.score-a.score}).slice(0,c.maxCandidates)}
function mediaish(u){return/(?:\.m3u8|\.mpd|\.mp4|\.mkv|\.webm)(?:[?#]|$)|\/(?:embed|player|watch|stream|video)(?:[/?#.-]|$)|\/e\//i.test(u)}
function dataAttr(el,name){var key=String(name||"").replace(/[^a-zA-Z0-9_-]/g,"");if(!key)return"";var m=new RegExp("\\b"+key+"=[\"']([^\"']*)[\"']","i").exec(String(el||""));return m?s(m[1]):""}
function extractPlayers(html,base,q){var text=String(html||"").split("\\/").join("/"),out=[],seen={};function add(v){var u=abs(v,base);if(!u||seen[u]||!/^https?:\/\//i.test(u)||!mediaish(u))return;seen[u]=1;out.push(u)}var scoped=text;if((q.mediaType==="tv"||q.mediaType==="anime")&&q.season&&q.episode){var exact=[],tags=text.match(/<[^>]+\bdata-(?:ep|episode)=["'][^"']+["'][^>]*>/gi)||[];for(var ti=0;ti<tags.length;ti++){var tag=tags[ti],ep=Number(dataAttr(tag,"data-ep")||dataAttr(tag,"data-episode"))||0,ss=Number(dataAttr(tag,"data-season"))||0;if(ep===Number(q.episode)&&(!ss||ss===Number(q.season)))exact.push(tag)}if(exact.length)scoped=exact.join("\n");else{var patterns=[new RegExp("s(?:aison|eason)?[ ._-]*0?"+q.season+"[ ._-]*e(?:p(?:isode)?)?[ ._-]*0?"+q.episode,"i"),new RegExp("(?:episode|ep)[ ._-]*0?"+q.episode,"i")],chunks=text.split(/(?=<[^>]+(?:episode|season|saison|data-ep))/i).filter(function(x){return patterns.some(function(p){return p.test(x)})});if(chunks.length)scoped=chunks.join("\n");else return[]}}var patterns2=[/(?:src|href|data-src|data-url|data-embed|data-player|data-video|data-file)=["']([^"']+)["']/gi,/(?:file|source|src|url|playlist|embedUrl|embed_url|contentUrl)\s*[:=]\s*["'](https?:\/\/[^"']+)["']/gi],m;for(var pi=0;pi<patterns2.length;pi++){patterns2[pi].lastIndex=0;while((m=patterns2[pi].exec(scoped))!==null){add(m[1]);if(out.length>=c.maxPlayers)return out}}return out}
function detailId(html){var text=String(html||""),attrs=c.detailIdAttributes||[];for(var i=0;i<attrs.length;i++){var key=String(attrs[i]||"").replace(/[^a-zA-Z0-9_-]/g,"");if(!key)continue;var re=new RegExp("\\b"+key+"=[\"']([^\"']+)[\"']","i"),m=re.exec(text);if(m&&s(m[1]))return s(m[1])}return""}
function collectMedia(value,base,out,seen){out=out||[];seen=seen||{};if(value==null)return out;if(typeof value==="string"){var u=abs(value,base);if(u&&mediaish(u)&&!seen[u]){seen[u]=1;out.push(u)}return out}if(Array.isArray(value)){value.forEach(function(v){collectMedia(v,base,out,seen)});return out}if(typeof value==="object"){Object.keys(value).forEach(function(k){collectMedia(value[k],base,out,seen)})}return out}
function route(tpl,id,q){return String(tpl||"").replace(/\{id\}/g,encodeURIComponent(id)).replace(/\{tmdbId\}/g,encodeURIComponent(q.tmdbId||"")).replace(/\{season\}/g,String(q.season||1)).replace(/\{episode\}/g,String(q.episode||1))}
async function mirrorPlayers(id,page,q){if(!id||!c.mirrorRoutes.length||c.mirrorTypes.indexOf(q.mediaType)<0)return[];if(!c.mirrorAllowEpisodic&&(q.mediaType==="tv"||q.mediaType==="anime")&&q.season&&q.episode)return[];var out=[];for(var i=0;i<c.mirrorRoutes.length&&out.length<c.maxPlayers;i++){var endpoint=abs(route(c.mirrorRoutes[i],id,q),baseUrl()+"/"),r=await request(endpoint,true,page);if(r)collectMedia(r.body,baseUrl()+"/",out,{})}return unique(out).slice(0,c.maxPlayers)}
function rows(urls,m,page){return urls.slice(0,c.maxPlayers).map(function(u,i){var out={name:c.providerName+(urls.length>1?" #"+(i+1):""),title:c.providerName+" - "+(m.titles[0]||"Media"),url:u,quality:"Unknown",headers:{Referer:page,Origin:(function(){try{return new URL(page).origin}catch(_){return baseUrl()}})()}};if(c.languageHint)out.language=c.languageHint;if(/\.(?:m3u8|mpd|mp4|mkv|webm)(?:[?#]|$)/i.test(u))out.isDirect=true;return out})}
function idEvidence(body,m){var text=String(body||"").slice(0,262144),tmdb=String(m&&m.tmdbId||""),imdb=String(m&&m.imdbId||"").toLowerCase();if(/^[0-9]{1,12}$/.test(tmdb)&&new RegExp("(?:^|[^a-z0-9])tmdb[^0-9]{0,24}"+tmdb+"(?=[^a-z0-9]|$)","i").test(text))return true;if(/^tt[0-9]{5,12}$/.test(imdb)&&new RegExp("(?:^|[^a-z0-9])imdb(?:[_ -]?id)?[^a-z0-9]{0,24}"+imdb+"(?=[^a-z0-9]|$)","i").test(text))return true;return false}
async function recover(q,knownMeta,deadline){var nativeRuntime=nativeRecoveryHost(),searchCap=c.maxCandidates*4,candidateCap=c.maxCandidates;if(["movie","tv","anime"].indexOf(q.mediaType)<0||Date.now()>=deadline)return[];var m=knownMeta||await meta(q);if(!m.titles.length||Date.now()>=deadline)return[];var guessed=[],found=[],searches=[];m.titles.forEach(function(t){for(var d=0;d<c.directPaths.length;d++)guessed.push(abs(String(c.directPaths[d]).replace(/\{slug\}/g,slug(t)).replace(/\{query\}/g,encodeURIComponent(t)).replace(/\{tmdbId\}/g,encodeURIComponent(m.tmdbId||"")),baseUrl()+"/"));for(var sp=0;sp<c.searchPaths.length;sp++)searches.push(abs(String(c.searchPaths[sp]).replace(/\{slug\}/g,slug(t)).replace(/\{query\}/g,encodeURIComponent(t)).replace(/\{tmdbId\}/g,encodeURIComponent(m.tmdbId||"")),baseUrl()+"/"))});if(nativeRuntime)searches=nativeRecoverySearchPlan(searches,searchCap);for(var i=0;i<searches.length&&i<searchCap&&found.length<c.maxCandidates*4&&Date.now()<deadline;i++){var sr=await request(searches[i],false,baseUrl()+"/");if(sr)found=found.concat(links(sr.body,sr.url,m).map(function(x){return x.url}));if(nativeRuntime&&found.length)break}var candidates=nativeRuntime?nativeRecoveryCandidatePlan(found,guessed,candidateCap):unique(found.concat(guessed)).slice(0,candidateCap);for(var j=0;j<candidates.length&&Date.now()<deadline;j++){var page=await request(candidates[j],false,baseUrl()+"/");if(!page)continue;var identity=aliasScore(page.url+" "+String(page.body||"").slice(0,180000),m);if(identity<90&&!idEvidence(page.body,m))continue;var p=extractPlayers(page.body,page.url,q);if(!p.length){var did=detailId(page.body);if(did)p=await mirrorPlayers(did,page.url,q)}if(p.length)return rows(p,m,page.url)}return[]}
function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
function identityLabel(row){var label=s(row&&((row.title||row.description||row.filename||row.name)||"")),base="";try{base=decodeURIComponent(new URL(s(row&&row.url)).pathname.split("/").filter(Boolean).pop()||"").replace(/\.(?:m3u8|mpd|mp4|mkv|webm|m4v|ts)$/i,"")}catch(_){}var human=tokens(base).filter(function(x){return/^[a-z]{3,}$/i.test(x)});return label+(human.length>=2?" "+base:"")}
function nativeIdentityReject(row,q,m){var idTitle=norm(row&&row.niakvioIdentitySourceTitle),idType=s(row&&row.niakvioIdentityMediaType).toLowerCase(),idSeason=Number(row&&row.niakvioIdentitySeason),idEpisode=Number(row&&row.niakvioIdentityEpisode);if(idTitle&&Number.isInteger(idSeason)&&idSeason>=0&&Number.isInteger(idEpisode)&&idEpisode>=1&&((idType==="anime"||idType==="tv"||idType==="series")&&(q.mediaType==="anime"||q.mediaType==="tv"||q.mediaType==="series")||idType==="movie"&&q.mediaType==="movie")&&idSeason===q.season&&idEpisode===q.episode){for(var ti=0;ti<(m.titles||[]).length;ti++)if(norm(m.titles[ti])===idTitle)return false}var label=identityLabel(row);if(!label)return false;var se=/(?:^|\D)s(?:eason|aison)?\s*0*(\d{1,3})\s*[-_. ]*e(?:p(?:isode)?)?\s*0*(\d{1,4})(?:\D|$)/i.exec(label)||/(?:season|saison)\s*0*(\d{1,3})[^\d]{0,12}(?:episode|ep)\s*0*(\d{1,4})/i.exec(label);if(q.mediaType==="movie"&&se)return true;if(se&&(q.mediaType==="tv"||q.mediaType==="anime")){var ss=Number(se[1])||0,ee=Number(se[2])||0;if((q.season&&ss&&ss!==q.season)||(q.episode&&ee&&ee!==q.episode))return true}if(aliasScore(label,m)>=90)return false;var tech={server:1,serveur:1,stream:1,streaming:1,source:1,mirror:1,direct:1,download:1,telecharger:1,play:1,player:1,embed:1,iframe:1,html:1,vcloud:1,hubcloud:1,file:1,fichier:1,original:1,video:1,quality:1,web:1,dl:1,webrip:1,webdl:1,bluray:1,remux:1,hdr:1,dv:1,dolby:1,atmos:1,aac:1,ac3:1,eac3:1,ddp:1,x264:1,x265:1,h264:1,h265:1,hevc:1,av1:1,multi:1,vf:1,vff:1,vostfr:1,vo:1,french:1,english:1,truefrench:1,hd:1,uhd:1,fhd:1,sd:1};var providerTokens=tokens(c.providerName),expected={};(m.titles||[]).forEach(function(t){tokens(t).forEach(function(x){expected[x]=1})});var words=tokens(label).filter(function(x){return !tech[x]&&providerTokens.indexOf(x)<0&&!/^\d{3,4}p$/.test(x)});if(words.length<2)return false;for(var i=0;i<words.length;i++)if(expected[words[i]])return false;return true}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalCatalogueAliasV2)return false;var native=o[k];var wrap=async function(){var q=args(arguments),m=null;try{m=await meta(q)}catch(_){m=null}if(c.authoritative){if(!m||!m.titles||!m.titles.length)return[];var first=[];try{first=await recover(q,m,workDeadline())}catch(_){first=[]}return first&&first.length?first:[]}var v;try{v=await native.apply(this,arguments)}catch(_){v=[]}var x=slot(v);if(x&&x.list.length){if(!m||!m.titles||!m.titles.length)return v;var kept=x.list.filter(function(row){return !nativeIdentityReject(row,q,m)});return rebuild(v,x,kept)}return v};wrap.__nuvioGlobalCatalogueAliasV2=true;o[k]=wrap;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")}catch(_){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_){}
})(typeof globalThis!=="undefined"?globalThis:this,{"baseUrl":"","providerName":"shuttletv","maxAliases":16,"maxCandidates":40,"maxPlayers":40,"timeoutMs":7000,"budgetMs":45000,"languageHint":"","searchPaths":["/?s={query}","/search?q={query}","/search?query={query}"],"directPaths":["/{slug}"],"detailIdAttributes":[],"mirrorRoutes":[],"mirrorTypes":["movie"],"mirrorAllowEpisodic":false,"authoritative":false,"implementationRevision":"authoritative-recovery-v14-exact-source-ids"});
/* CLOSEFIX:CORE.CATALOGUE_ALIAS_RECOVERY.V2 */
/* STARTFIX:CORE.MEDIA_ENRICHMENT.V1 */
/* FIXDATA:CORE.MEDIA_ENRICHMENT.V1:eyJkZWZhdWx0VXNlckFnZW50IjoiTW96aWxsYS81LjAgKFdpbmRvd3MgTlQgMTAuMDsgV2luNjQ7IHg2NCkgQXBwbGVXZWJLaXQvNTM3LjM2IChLSFRNTCwgbGlrZSBHZWNrbykgQ2hyb21lLzE0NS4wLjAuMCBTYWZhcmkvNTM3LjM2IiwiaW1wbGVtZW50YXRpb25SZXZpc2lvbiI6InNjb3BlZC1wbGF5YmFjay1jb250ZXh0LXYxMS1obHMtcHJvb2YtaGFuZG9mZiIsIm1heENhbmRpZGF0ZXMiOjQwLCJtYXhEZXB0aCI6NCwibWF4Um93cyI6NDAsInByZXNlcnZlT3JpZ2luYWwiOnRydWUsInRpbWVvdXRNcyI6NjUwMH0= */
/* NUVIO_GLOBAL_MEDIA_ENRICHMENT_V1:2961c934bbdf */
;(function(g,c){"use strict";

/* NIAKVIO_MULTIHOST_PLAYER_RESOLUTION_V1 */
function mhS(v){return String(v==null?"":v).trim()}
function mhHost(u){try{return new URL(u).hostname.toLowerCase()}catch(_e){return""}}
function mhHeaders(accept,ref,extra){var h={"User-Agent":(typeof c!=="undefined"&&c&&(c.ua||c.userAgent||c.user_agent))||"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/145 Safari/537.36","Accept":accept||"*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7"};if(ref)h.Referer=ref;if(extra)for(var k in extra)if(Object.prototype.hasOwnProperty.call(extra,k))h[k]=extra[k];return h}
function mhAbort(timeout){var ctrl=typeof AbortController!=="undefined"?new AbortController():null,tid=ctrl?setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||8000):null;return{ctrl:ctrl,tid:tid}}
function mhDec(v){return mhS(v).replace(/\\\//g,"/").replace(/\\u002f/gi,"/").replace(/\\x2f/gi,"/").replace(/\\u003d/gi,"=").replace(/\\x3d/gi,"=").replace(/&quot;/gi,'"').replace(/&#0?39;|&#x27;/gi,"'").replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;|\\u0026|\\x26/gi,"&")}
function mhRot13(v){return String(v||"").replace(/[a-zA-Z]/g,function(ch){var c=ch.charCodeAt(0),b=c<91?65:97;return String.fromCharCode(((c-b+13)%26)+b)})}
function mhB64(v){var x=mhS(v).replace(/-/g,"+").replace(/_/g,"/").replace(/[^A-Za-z0-9+/=]/g,"");var pad=x.length%4;if(pad)x+="=".repeat(4-pad);try{if(typeof atob==="function")return atob(x);if(typeof Buffer!=="undefined")return Buffer.from(x,"base64").toString("binary")}catch(_e){}return""}
function mhToBase(n,a){var d="0123456789abcdefghijklmnopqrstuvwxyz",o="";while(true){o=d.charAt(n%a)+o;n=Math.floor(n/a);if(n<=0)break}return o}
function mhSkipWs(src,pos){while(pos<src.length&&/\s/.test(src.charAt(pos)))pos++;return pos}
function mhReadQuote(src,pos){pos=mhSkipWs(src,pos);var q=src.charAt(pos);if(q!=="'"&&q!=='"')return null;var out="",i=pos+1;for(;i<src.length&&i-pos<262144;i++){var ch=src.charAt(i);if(ch==="\\"){out+=ch;if(i+1<src.length)out+=src.charAt(++i);continue}if(ch===q)return{value:out,next:i+1};out+=ch}return null}
function mhReadInt(src,pos){pos=mhSkipWs(src,pos);var st=pos;while(pos<src.length&&/[0-9]/.test(src.charAt(pos)))pos++;return pos>st?{value:src.slice(st,pos),next:pos}:null}
function mhUnpackOne(text){
  try{
    var full=String(text||"").slice(0,262144),hm=/eval\s*\(\s*function\s*\(\s*p\s*,\s*a\s*,\s*c\s*,\s*k\s*,\s*e\s*,\s*d\s*\)\s*\{/.exec(full);
    if(!hm)return"";
    var call=-1,scan=hm.index+hm[0].length;while(scan<full.length){var close=full.indexOf("}",scan);if(close<0)break;var after=mhSkipWs(full,close+1);if(full.charAt(after)==="("){call=after;break}scan=close+1}
    if(call<0)return"";
    var i=call+1,payload=mhReadQuote(full,i);if(!payload)return"";i=mhSkipWs(full,payload.next);if(full.charAt(i)!==",")return"";i++;
    var radix=mhReadInt(full,i);if(!radix)return"";i=mhSkipWs(full,radix.next);if(full.charAt(i)!==",")return"";i++;
    var count=mhReadInt(full,i);if(!count)return"";i=mhSkipWs(full,count.next);if(full.charAt(i)!==",")return"";i++;
    var words=mhReadQuote(full,i);if(!words)return"";i=mhSkipWs(full,words.next);if(full.slice(i,i+6)!==".split")return"";i=mhSkipWs(full,i+6);if(full.charAt(i)!=="(")return"";i=mhSkipWs(full,i+1);
    var sep=mhReadQuote(full,i);if(!sep||sep.value!=="|")return"";
    var p=payload.value.replace(/\\'/g,"'").replace(/\\\\/g,"\\"),a=parseInt(radix.value,10)||36,c=parseInt(count.value,10)||0,k=words.value.split("|");
    if(!a||!c||!k.length||c>10000)return"";
    while(c>0){c--;if(k[c]){try{p=p.replace(new RegExp("\\b"+mhToBase(c,a).replace(/[.*+?^${}()|[\]\\]/g,"\\$&")+"\\b","g"),function(){return k[c]})}catch(_e){}}}
    return p;
  }catch(_e2){return""}
}
function mhUnpack(text){
  var full=mhS(text),out=full,cur=full;
  for(var i=0;i<4;i++){var dec=mhUnpackOne(cur);if(!dec)break;out+="\n"+dec;cur=dec}
  return out===full?"":out.slice(full.length);
}
function mhRejected(u){return !u||!/^https?:\/\//i.test(u)||/test-videos\.co\.uk|big_buck_bunny|\/troll\/|troll\.m3u8|_fsvHls|doubleclick|googlesyndication|googleadservices|googletagmanager|facebook\.com\/plugins|cloudflareinsights|\.js(?:[?#]|$)|\.mjs(?:[?#]|$)|\.css(?:[?#]|$)|\.map(?:[?#]|$)|\.(?:png|jpe?g|gif|svg|ico|webp|woff2?|ttf|otf|eot|vtt|srt|ass|ssa|json|xml|txt|html?)(?:[?#]|$)/i.test(u)}
function mhAbs(u,base){var x=mhDec(u).replace(/^\/\//,"https://").replace(/[),;\]'"<>]+$/g,"");if(!x)return"";try{var b=base||"https://localhost/",r=new URL(x,b).toString();if(!/^(?:[a-z][a-z0-9+.-]*:)?\/\//i.test(x)){var bu=new URL(b),ru=new URL(r);if(bu.search&&!ru.search&&ru.origin===bu.origin)ru.search=bu.search;r=ru.toString()}return r}catch(_e){return""}}
function mhAdd(out,seen,u,base){var x=mhAbs(u,base);if(mhRejected(x)||seen[x])return;seen[x]=1;out.push(x)}
function mhPatternUrls(text,base){
  var full=mhDec(text||""),out=[],seen={},i=0,m,regs=[
    /https?:\/\/[^\s"'<>\\]+\.(?:m3u8|mp4|m4v|mkv|webm|mov)(?:[?#][^\s"'<>\\]*)?/gi,
    /(?:file|source|src|url|playlist|hls|dash|stream|contentUrl|content_url|video_url|videoUrl|stream_url|streamUrl|link|wurl|path)\s*[:=]\s*["']((?:https?:)?\/\/[^"']+)["']/gi,
    /(?:data-src|data-url|data-file|data-embed|data-player|data-hls)\s*=\s*["']([^"']+)["']/gi,
    /["']((?:https?:)?\/\/[^"']+\.(?:m3u8|mp4|m4v|mkv|webm|mov)(?:[?#][^"']*)?)["']/gi,
    /["'](\/[^"']*(?:\.m3u8|\.mp4|\.m4v|\.mkv|\.webm|\/hls2?\/|\/master\.m3u8)[^"']*)["']/gi
  ];
  for(i=0;i<regs.length;i++){regs[i].lastIndex=0;while((m=regs[i].exec(full))!==null){mhAdd(out,seen,m[1]||m[0],base)}}
  return out;
}
function mhPctUrls(text,base){
  var out=[],seen={},re=/(https?%3A%2F%2F[^"'<>]+)/gi,m,n=0;
  while((m=re.exec(text||""))!==null&&n<40){
    var d="";try{d=decodeURIComponent(m[1])}catch(_e){continue}
    if(d.length>5000)continue;
    var urls=mhPatternUrls(d,base);for(var i=0;i<urls.length;i++)mhAdd(out,seen,urls[i],base);
    n++;
  }
  return out;
}
function mhB64Urls(text,base){
  var out=[],seen={},full=mhS(text),reB=/["']([A-Za-z0-9+/=_-]{28,})["']/g,m,n=0;
  while((m=reB.exec(full))!==null&&n<40){
    var s=m[1],d=mhB64(s);if(!d||d.length<16)continue;
    var variants=[d,d.split("").reverse().join("")];
    for(var v=0;v<variants.length;v++){
      var cur=variants[v];
      if(!/https?:|\.m3u8|\.mp4|file|source|src/i.test(cur))continue;
      var urls=mhPatternUrls(cur,base);for(var i=0;i<urls.length;i++)mhAdd(out,seen,urls[i],base);
      try{var obj=JSON.parse(cur);var stack=[obj];while(stack.length&&out.length<40){var x=stack.pop();if(!x)continue;if(Array.isArray(x)){for(var a=0;a<x.length;a++)stack.push(x[a]);continue}if(typeof x==="object"){for(var k in x)if(Object.prototype.hasOwnProperty.call(x,k))stack.push(x[k]);continue}if(typeof x==="string"){var z=mhAbs(x,base);if(z&&/\.(?:m3u8|mp4|m4v|mkv|webm|mov)(?:[?#]|$)/i.test(z))mhAdd(out,seen,z,base)}}      }catch(_e){}
    }
    n++;
  }
  return out;
}
function mhVoeDecode(html){
  try{
    var m=/<script[^>]*type=["']application\/json["'][^>]*>([\s\S]*?)<\/script>/i.exec(html||"");if(!m)return null;
    var raw=JSON.parse(m[1]),payload=Array.isArray(raw)?raw[0]:(typeof raw==="string"?raw:null);if(!payload)return null;
    var s1=mhRot13(String(payload)),bin=mhB64(s1),shifted="",i;
    for(i=0;i<bin.length;i++)shifted+=String.fromCharCode((bin.charCodeAt(i)-3)&255);
    var dec=mhB64(shifted.split("").reverse().join(""));if(!dec)return null;
    var obj=null;try{obj=JSON.parse(dec)}catch(_e){}
    if(obj&&typeof obj==="object")return obj;
    if(/^https?:\/\//i.test(dec))return{source:dec};
  }catch(_e2){}
  return null;
}
function mhXorDecode(text,hostname){
  var out=[],txt=mhS(text||"");
  var host=mhS(hostname).toLowerCase(),H=0,i,j;for(i=0;i<host.length;i++)H=(H+host.charCodeAt(i))&255;
  var b64re=/["']([A-Za-z0-9+/=_-]{32,})["']/g,m,cands=[];
  if(/reverse\(\)\.join|atob\s*\(/.test(txt)){while((m=b64re.exec(txt))!==null)cands.push(m[1])}
  var kres=/(?:var|let|const)\s*k\s*=\s*\[([0-9,\s]+)\][\s\S]{0,1600}?["']([A-Za-z0-9+/=_-]{32,})["']/g;
  while((m=kres.exec(txt))!==null){
    var key=m[1].split(",").map(function(x){return parseInt(x,10)||0}),bin=mhB64(m[2]),dec="";
    for(i=0;i<bin.length;i++)dec+=String.fromCharCode(bin.charCodeAt(i)^key[i%key.length]);
    if(/^https?:\/\//i.test(dec)&&!mhRejected(dec)&&/\.(?:m3u8|mp4|m4v|mkv|webm)/i.test(dec))out.push(dec);
  }
  for(j=0;j<cands.length&&j<40;j++){
    var b=mhB64(cands[j]);if(b.length<16)continue;
    var rev=b.split("").reverse().join("");
    for(var bc=0;bc<256;bc++){
      var r="";
      for(i=0;i<rev.length;i++){var kk=(0x3d+i*89+H+bc)&255;r+=String.fromCharCode(rev.charCodeAt(i)^kk)}
      if(/^https?:\/\//i.test(r)&&!mhRejected(r)&&/\.(?:m3u8|mp4|m4v|mkv|webm)/i.test(r)){out.push(r);break}
    }
  }
  return out;
}
async function mhGetText(url,ref,accept,timeout,extra){
  var ab=mhAbort(timeout),ctrl=ab.ctrl,tid=ab.tid;
  try{
    var h=mhHeaders(accept,ref,extra);
    var cur=url,r=null,st=0,hops=0;
    while(true){
      r=await g.fetch(cur,{method:"GET",redirect:"manual",headers:h,signal:ctrl?ctrl.signal:undefined});
      if(!r)return null;
      st=Number(r.status)||0;
      if(st>=301&&st<=308){
        var loc="";try{loc=r.headers&&typeof r.headers.get==="function"?mhS(r.headers.get("location")):""}catch(_e){}
        try{await r.text()}catch(_e2){}
        var nx=mhAbs(loc,cur);
        if(!nx||nx===cur||hops>=28)return null;
        cur=nx;hops++;continue;
      }
      break;
    }
    var text=await r.text();
    return{ok:!!r.ok,status:st,url:mhS(r.url)||cur,text:text||"",headers:r.headers||null};
  }catch(_e2){return null}finally{if(tid)clearTimeout(tid)}
}
async function mhPostJson(url,body,ref,timeout){
  var ab=mhAbort(timeout),ctrl=ab.ctrl,tid=ab.tid;
  try{
    var h=mhHeaders("application/json,text/plain,*/*",ref,{"Content-Type":"application/json"});
    if(ref){try{h.Origin=new URL(ref).origin}catch(_e){}}
    var r=await g.fetch(url,{method:"POST",redirect:"follow",headers:h,body:JSON.stringify(body||{}),signal:ctrl?ctrl.signal:undefined});
    if(!r||!r.ok)return null;
    var text=await r.text(),data=null;try{data=JSON.parse(text)}catch(_e2){}
    return{ok:true,status:Number(r.status)||0,url:mhS(r.url)||url,text:text||"",data:data};
  }catch(_e3){return null}finally{if(tid)clearTimeout(tid)}
}
async function mhVidaraStream(html,finalUrl,timeout){
  if(!/\/api\/stream|abouttext:\s*["']Vidara["']|globalFilecode/i.test(html||""))return"";
  var u;try{u=new URL(finalUrl)}catch(_e){return""}
  var parts=u.pathname.split("/").filter(Boolean),i=parts.indexOf("e");
  if(i<0||i+1>=parts.length)return"";
  var code=parts[i+1];if(!/^[A-Za-z0-9_-]{4,64}$/.test(code))return"";
  var api=new URL("/api/stream",u.origin);
  u.searchParams.forEach(function(v,k){if(k!=="filecode")api.searchParams.append(k,v)});
  var res=await mhPostJson(api.toString(),{filecode:code,device:"web",codecs:[]},finalUrl,timeout);
  if(!res||!res.data)return"";
  var stream=mhS(res.data.streaming_url||res.data.streamingUrl||res.data.url||"");
  if(!stream)return"";
  var abs=mhAbs(stream,finalUrl);if(!abs||mhRejected(abs))return"";
  return abs;
}
async function mhCheckPlayable(url,ref,timeout){
  var low=mhS(url).toLowerCase(),nameHls=low.indexOf(".m3u8")>=0;
  var refs=[ref,""],i,budget=Math.min(timeout||8000,7000),started=Date.now();
  for(i=0;i<refs.length;i++){
    var remaining=budget-(Date.now()-started);if(remaining<=0)break;
    var slice=i===0&&refs.length>1?Math.max(1200,Math.floor(remaining*0.6)):remaining;
    var r=await mhGetText(url,refs[i],nameHls?"application/vnd.apple.mpegurl,application/x-mpegURL,*/*":"video/*,*/*",slice,nameHls?{}:{"Range":"bytes=0-2047"});
    if(!r||!r.ok)continue;
    var ct="";try{if(r.headers&&typeof r.headers.get==="function")ct=mhS(r.headers.get("content-type")).toLowerCase()}catch(_e){}
    var head=(r.text||"").slice(0,4096);
    if(/^\s*#EXTM3U/i.test(head))return{url:r.url||url,text:r.text||"",referer:refs[i]||"",kind:"hls"};
    if(/<(!doctype|html|head|body)\b/i.test(head)||mhRejected(url))continue;
    var namedMedia=/\.(?:mp4|m4v|webm|mkv|mov)(?:[?#]|$)/i.test(low)||/\/hls2?\//i.test(low);
    if(ct.indexOf("video/")===0||/ftyp|webm|matroska/i.test(head.slice(0,64))||((r.status===206||r.status===200)&&namedMedia&&ct.indexOf("text/")!==0&&ct.indexOf("json")<0))return{url:r.url||url,text:head,referer:refs[i]||"",kind:"mp4"};
  }
  return null;
}
async function mhDoodDirect(html,finalUrl,timeout){
  var txt=mhS(html||"");
  var m=/pass_md5\/([^"'\s<>]+)/i.exec(txt);if(!m)return"";
  var u;try{u=new URL(finalUrl)}catch(_e){return""}
  if(/turnstile\.render|captcha-player|Just a moment|cf-browser-verification/i.test(txt))return"";
  var pr=await mhGetText(u.origin+"/pass_md5/"+m[1],finalUrl,"*/*",timeout);
  if(!pr||!pr.ok||!pr.text)return"";
  var part=mhS(pr.text);if(!/^https?:\/\//i.test(part))return"";
  var tok="";var tm=/[?&]token=([A-Za-z0-9_-]+)/i.exec(txt);if(tm)tok=tm[1];
  return part+Math.random().toString(36).slice(2,12)+"?token="+tok+"&expiry="+Date.now();
}
function mhNestedLinks(html,base){
  var out=[],seen={},re=/<iframe\b[^>]*(?:src|data-src)\s*=\s*["']([^"']+)["']/gi,m,b=null;
  try{b=new URL(base||"https://localhost/")}catch(_e){}
  while((m=re.exec(html||""))!==null){
    var u=mhAbs(m[1],base);if(!u||mhRejected(u)||seen[u])continue;
    try{
      var a=new URL(u);
      if((b&&a.origin===b.origin)||/(?:vidzy|uqload|voe|mixdrop|filemoon|filmoon|vidara|fsvid|netu|multiup|dood|playmogo|kokoflix|trakx|streamtape|vidmoly|sibnet|sendvid|vidoza|lulustream|streamwish|filelions|vidhide|ok\.ru|vk\.com|dailymotion|vidsrc|embed|player|\/e\/)/i.test(a.hostname+a.pathname)){seen[u]=1;out.push(u)}
    }catch(_e){}
    if(out.length>=40)break;
  }
  return out;
}
async function mhResolveEmbedAll(url,ref,opts){
  opts=opts||{};
  var depth=Number(opts._depth)||0;
  var maxResults=Math.max(1,Math.min(Number(opts.maxResults||opts.limit||40),40));
  var low=mhS(url).toLowerCase(),host=mhHost(url),out=[],seen={},verifiedSeen={};
  if(/\.(?:m3u8|mp4|m4v|mkv|webm|mov)(?:[?#]|$)/i.test(low)&&low.indexOf("embed")<0&&low.indexOf("/e/")<0){
    var direct=await mhCheckPlayable(url,ref,opts.timeout);
    if(direct){direct.host=opts.host||host;direct.pageUrl=url;return[direct]}
  }
  var hostRef=ref||("https://"+host+"/");
  var isFsvid=/vidzy|fsvid|premium/i.test(host+(opts.host||"")),isUq=/uqload/i.test(host+(opts.host||""));
  var page=await mhGetText(url,isFsvid?(opts.parentRef||hostRef):hostRef,"text/html,application/xhtml+xml,*/*",opts.timeout);
  if(isUq&&page&&page.text&&page.text.length<260&&/restricted for this domain/i.test(page.text))page=await mhGetText(url,"","text/html,*/*",opts.timeout);
  if(!page||!page.ok||!page.text)return[];
  if(/we can't find the video|video not found|video record missing|file is no longer available|expired or has been deleted|file no longer exists/i.test(page.text)&&page.text.length<200000)return[];
  if(/<title>\s*Just a moment\.\.\.|cf-browser-verification|challenge-platform|turnstile\.render|commentsmodule\.com\/js\/js\.load/i.test(page.text))return[];
  var finalUrl=page.url||url,html=page.text;
  var hop,m;
  for(hop=0;hop<4;hop++){
    m=/window\.location\.(?:href|replace)\s*(?:=|\()\s*["']([^"']+)["']/i.exec(html);
    if(!m)m=/location\.(?:href|replace)\s*(?:=|\()\s*["']([^"']+)["']/i.exec(html);
    if(!m)break;
    var nxt=mhAbs(m[1],finalUrl);if(!nxt||nxt===finalUrl)break;
    var np=await mhGetText(nxt,finalUrl,"text/html,*/*",opts.timeout);if(!np||!np.ok)break;
    finalUrl=np.url||nxt;html=np.text||"";page=np;
    host=mhHost(finalUrl)||host;
  }
  var full=mhDec(html),un=mhUnpack(full),all=un?full+"\n"+un:full;
  var vidara=await mhVidaraStream(html,finalUrl,opts.timeout);if(vidara)mhAdd(out,seen,vidara,finalUrl);
  var directList=mhPatternUrls(all,finalUrl),i;
  for(i=0;i<directList.length;i++)mhAdd(out,seen,directList[i],finalUrl);
  var pctList=mhPctUrls(all,finalUrl);for(i=0;i<pctList.length;i++)mhAdd(out,seen,pctList[i],finalUrl);
  var b64List=mhB64Urls(all,finalUrl);for(i=0;i<b64List.length;i++)mhAdd(out,seen,b64List[i],finalUrl);
  var voe=mhVoeDecode(html);
  if(voe){if(voe.source)mhAdd(out,seen,voe.source,finalUrl);if(voe.direct_access_url)mhAdd(out,seen,voe.direct_access_url,finalUrl);if(voe.file)mhAdd(out,seen,voe.file,finalUrl)}
  var xorList=mhXorDecode(all,host);for(i=0;i<xorList.length;i++)mhAdd(out,seen,xorList[i],finalUrl);
  if(/dood|playmogo|ds2play|kokoflix|bigwar5|filemoon/i.test(host+(opts.host||""))||/pass_md5\//i.test(all)){
    var dd=await mhDoodDirect(all,finalUrl,opts.timeout);if(dd)mhAdd(out,seen,dd,finalUrl);
  }
  function rank(u){var x=u.toLowerCase();if(/master\.m3u8\?/.test(x))return 0;if(/master\.m3u8/.test(x))return 1;if(/\.m3u8/.test(x))return 2;if(/\.(?:mp4|m4v|webm|mkv)/.test(x))return 3;return 4}
  out.sort(function(a,b){return rank(a)-rank(b)});
  var playRef=finalUrl,verified=[];
  for(i=0;i<out.length&&verified.length<maxResults&&i<Math.max(maxResults*2,8);i++){
    var got=await mhCheckPlayable(out[i],playRef,opts.timeout);
    if(!got||!got.url||verifiedSeen[got.url])continue;
    verifiedSeen[got.url]=1;got.host=opts.host||host;got.pageUrl=finalUrl;if(!got.referer&&playRef)got.referer=playRef;verified.push(got);
  }
  if(depth<2&&verified.length<maxResults){
    var nested=mhNestedLinks(all,finalUrl),nestedCap=verified.length?8:nested.length;
    for(i=0;i<nested.length&&i<nestedCap&&verified.length<maxResults;i++){
      var sub=await mhResolveEmbedAll(nested[i],finalUrl,{host:mhHost(nested[i])||opts.host,timeout:opts.timeout,parentRef:finalUrl,maxResults:maxResults-verified.length,_depth:depth+1});
      for(var j=0;j<sub.length&&verified.length<maxResults;j++){var x=sub[j];if(!x||!x.url||verifiedSeen[x.url])continue;verifiedSeen[x.url]=1;verified.push(x)}
    }
  }
  return verified;
}

var ASSET=/\.(?:css|js|mjs|map|png|jpe?g|gif|svg|ico|woff2?|ttf|otf|eot|json|xml|vtt|srt)(?:[?#]|$)/i;
var NONMEDIA_NAV=/(?:\/cdn-cgi\/l\/email-protection(?:[?#]|$)|\/(?:about(?:-us)?|privacy(?:-policy)?|terms(?:-conditions)?|contact(?:-us)?)\/?(?:[?#]|$))/i;
var BADHOST=/(?:^|\.)(?:youtube\.com|youtu\.be|twitter\.com|x\.com|twimg\.com|facebook\.com|instagram\.com|googletagmanager\.com|google-analytics\.com|doubleclick\.net)$/i;
var DEFAULT_UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36";
function s(v){return String(v==null?"":v).replace(/\\\//g,"/").trim()}
function urlOf(row){var v=row&&row.url;if(v&&typeof v==="object")v=v.url||v.href||v.src;return s(v||(row&&(row.streamUrl||row.stream||row.link||row.file)))}
function abs(v,b){try{return new URL(s(v),b).toString()}catch(_){return""}}
function host(v){try{return new URL(v).hostname.toLowerCase()}catch(_){return""}}
function rejected(v){var h=host(v);return !/^https?:\/\//i.test(v)||!h||BADHOST.test(h)||ASSET.test(v)||NONMEDIA_NAV.test(v)||/(?:trailer|bande-annonce|big[_-]?buck[_-]?bunny|sample[-_]?video|\/troll\/master\.m3u8)/i.test(v)}
function directByName(v){return /\.(?:m3u8|mpd|mp4|m4v|mkv|webm|ts)(?:[?#]|$)|\/hls2?\//i.test(v)}
function declaredDirect(row,v){var t=s(row&&(row.type||row.format||row.mimeType||row.contentType)).toLowerCase();return !!(row&&row.isDirect===true)||directByName(v)||/hls|mpegurl|m3u8|dash|mpd|mp4|m4v|matroska|mkv|webm|mpegts|mp2t|video\//i.test(t)}
function timeout(){try{return typeof AbortSignal!=="undefined"&&AbortSignal.timeout?AbortSignal.timeout(c.timeoutMs):undefined}catch(_){return undefined}}
function providerDeadlineExpired(){try{var d=Number(g&&g.__nuvioProviderDeadlineMs);return Number.isFinite(d)&&d>0&&Date.now()>=d}catch(_){return false}}
function keyOf(o,name){var keys=Object.keys(o||{}),want=String(name||"").toLowerCase();for(var i=0;i<keys.length;i++)if(String(keys[i]).toLowerCase()===want)return keys[i];return""}
function setHeader(o,name,value){if(!value)return;var k=keyOf(o,name);if(k&&k!==name)delete o[k];o[name]=String(value)}
function responseHeader(r,name){try{return r&&r.headers&&typeof r.headers.get==="function"?s(r.headers.get(name)):""}catch(_e){return""}}
function baseHeaders(row){
  var out={};
  function merge(src){if(src&&typeof src==="object")Object.keys(src).forEach(function(k){if(String(k).toLowerCase()!=="range"&&s(src[k]))out[k]=s(src[k])})}
  try{merge(row&&row.url&&typeof row.url==="object"&&row.url.headers)}catch(_e){}
  try{merge(row&&row.headers)}catch(_e){}
  try{merge(row&&row.requestHeaders)}catch(_e){}
  try{merge(row&&row.behaviorHints&&row.behaviorHints.proxyHeaders&&row.behaviorHints.proxyHeaders.request)}catch(_e){}
  return out;
}
function normalizeRow(row){var u=urlOf(row);if(!u)return row;return Object.assign({},row,{url:u,headers:baseHeaders(row)})}
function splitSetCookie(value){
  var raw=s(value);if(!raw)return[];
  return raw.split(/,(?=\s*[^;,=\s]+\s*=)/g).map(function(x){return x.trim()}).filter(Boolean);
}
function defaultPath(url){try{var p=new URL(url).pathname||"/";if(p.charAt(0)!=="/")return"/";var i=p.lastIndexOf("/");return i<=0?"/":p.slice(0,i+1)}catch(_e){return"/"}}
function rememberCookie(jar,setCookie,url){
  if(!jar||!setCookie)return;
  var parsed;try{parsed=new URL(url)}catch(_e){return}
  splitSetCookie(setCookie).forEach(function(line){
    var parts=line.split(";"),first=s(parts.shift()),eq=first.indexOf("=");if(eq<=0)return;
    var name=s(first.slice(0,eq)),value=s(first.slice(eq+1));if(!name)return;
    var item={name:name,value:value,domain:parsed.hostname.toLowerCase(),hostOnly:true,path:defaultPath(url),secure:false,expired:false};
    parts.forEach(function(part){var x=s(part),i=x.indexOf("="),ak=(i>=0?x.slice(0,i):x).trim().toLowerCase(),av=i>=0?s(x.slice(i+1)):"";
      if(ak==="domain"&&av){item.domain=av.replace(/^\./,"").toLowerCase();item.hostOnly=false}
      else if(ak==="path"&&av.charAt(0)==="/")item.path=av;
      else if(ak==="secure")item.secure=true;
      else if(ak==="max-age"&&Number(av)<=0)item.expired=true;
      else if(ak==="expires"){var ts=Date.parse(av);if(Number.isFinite(ts)&&ts<=Date.now())item.expired=true}
    });
    var id=item.name.toLowerCase()+"|"+item.domain+"|"+item.path;
    for(var i=jar.length-1;i>=0;i--){var old=jar[i],oldId=old.name.toLowerCase()+"|"+old.domain+"|"+old.path;if(oldId===id)jar.splice(i,1)}
    if(!item.expired&&item.value)jar.push(item);
  });
}
function captureCookies(jar,response,url){
  try{if(!response||!response.headers||typeof response.headers.get!=="function")return;var v=response.headers.get("set-cookie")||response.headers.get("Set-Cookie");if(v)rememberCookie(jar,v,url)}catch(_e){}
}
function cookieHeader(jar,target){
  var u;try{u=new URL(target)}catch(_e){return""}
  var h=u.hostname.toLowerCase(),p=u.pathname||"/",secure=u.protocol==="https:",out=[];
  (jar||[]).forEach(function(x){var domainOk=x.hostOnly?h===x.domain:(h===x.domain||h.endsWith("."+x.domain));if(!domainOk)return;if(x.secure&&!secure)return;if(p.indexOf(x.path)!==0)return;out.push(x.name+"="+x.value)});
  return out.join("; ");
}
function mergeCookies(a,b){
  var order=[],map={};function add(raw){s(raw).split(";").forEach(function(part){var x=s(part),i=x.indexOf("=");if(i<=0)return;var n=s(x.slice(0,i)),v=s(x.slice(i+1)),k=n.toLowerCase();if(!map[k])order.push(k);map[k]={n:n,v:v}})}add(a);add(b);return order.map(function(k){return map[k].n+"="+map[k].v}).join("; ")
}
function headers(row,referer,target,jar){
  var out=baseHeaders(row);
  if(referer){setHeader(out,"Referer",referer);try{setHeader(out,"Origin",new URL(referer).origin)}catch(_e){}}
  if(c.defaultUserAgent&&!keyOf(out,"User-Agent"))setHeader(out,"User-Agent",c.defaultUserAgent);
  var scoped=cookieHeader(jar,target),existing=keyOf(out,"Cookie");if(scoped)setHeader(out,"Cookie",mergeCookies(existing?out[existing]:"",scoped));
  if(!directByName(target)&&!keyOf(out,"Range"))out.Range="bytes=0-262143";
  return out;
}
function kindBytes(bytes){if(!bytes||bytes.length<4)return null;if(bytes.length>=12&&String.fromCharCode(bytes[4],bytes[5],bytes[6],bytes[7])==="ftyp")return"mp4";if(bytes[0]===26&&bytes[1]===69&&bytes[2]===223&&bytes[3]===163)return"mkv";if(bytes[0]===71&&(bytes.length<189||bytes[188]===71))return"mpegts";return null}
function extensionKind(value){var m=s(value).toLowerCase().match(/\.(m3u8|mpd|mp4|m4v|mkv|webm|ts)(?:[?&#"'\s;]|$)/);if(!m)return null;return m[1]==="m3u8"?"hls":m[1]==="mpd"?"dash":m[1]==="m4v"?"mp4":m[1]==="ts"?"mpegts":m[1]}
function metadataKind(type,disposition,url){
  var ct=s(type).toLowerCase(),byName=extensionKind(s(disposition)+" "+s(url));
  if(/application\/(?:vnd\.apple\.mpegurl|x-mpegurl)|audio\/(?:mpegurl|x-mpegurl)/i.test(ct))return"hls";
  if(/application\/dash\+xml/i.test(ct))return"dash";
  if(/video\/(?:x-)?matroska|application\/(?:x-)?matroska/i.test(ct))return"mkv";
  if(/video\/(?:mp4|x-m4v|quicktime)/i.test(ct))return"mp4";
  if(/video\/webm/i.test(ct))return"webm";
  if(/video\/(?:mp2t|mpegts)/i.test(ct))return"mpegts";
  if(/^video\//i.test(ct))return byName||"video";
  if(/application\/(?:octet-stream|force-download)/i.test(ct)&&byName&&byName!=="hls"&&byName!=="dash")return byName;
  return byName&&byName!=="hls"&&byName!=="dash"?byName:null;
}
function decode(bytes){try{return new TextDecoder("utf-8").decode(bytes)}catch(_){var x="";for(var i=0;i<Math.min(bytes.length,262144);i++)x+=String.fromCharCode(bytes[i]);return x}}
async function fetchResource(url,row,referer,jar){if(providerDeadlineExpired())return null;try{
  var requestHeaders=headers(row,referer,url,jar),r=await g.fetch(url,{headers:requestHeaders,redirect:"follow",signal:timeout()});if(!r)return null;
  var finalUrl=s(r.url||url);captureCookies(jar,r,finalUrl);
  var type=responseHeader(r,"content-type"),disposition=responseHeader(r,"content-disposition"),bytes=null,text="",meta=metadataKind(type,disposition,finalUrl);
  if(r.ok&&meta&&meta!=="hls"&&meta!=="dash")return{ok:true,status:r.status,url:finalUrl,type:type,disposition:disposition,bytes:null,text:"",metadataKind:meta,headers:headers(row,referer,finalUrl,jar)};
  if(typeof r.arrayBuffer==="function"){var buf=await r.arrayBuffer();bytes=new Uint8Array(buf);text=decode(bytes.slice(0,300000))}
  else if(typeof r.text==="function"){text=String(await r.text()||"").slice(0,300000)}
  return{ok:!!r.ok,status:r.status,url:finalUrl,type:type,disposition:disposition,bytes:bytes,text:text,metadataKind:meta,headers:headers(row,referer,finalUrl,jar)}
}catch(_){return null}}
function proof(r){if(!r||!r.ok)return null;var t=s(r.text).trimStart();if(t.indexOf("#EXTM3U")===0)return"hls";if(/<MPD[\s>]/i.test(t.slice(0,4096))||/application\/dash\+xml/i.test(r.type))return"dash";var b=kindBytes(r.bytes);if(b)return b;if(r.metadataKind)return r.metadataKind;if(/^video\//i.test(r.type)&&r.bytes&&r.bytes.length>12)return"video";return null}
function candidates(text,base){var out=[],seen={};function add(v){var u=abs(v,base);if(!u||rejected(u)||seen[u])return;seen[u]=1;out.push(u)}var body=s(text),patterns=[/(https?:\/\/[^"'<>\s\\]+\.(?:m3u8|mpd|mp4|m4v|mkv|webm|ts)(?:[?#][^"'<>\s\\]*)?)/gi,/(?:file|source|src|url|playlist|hls|stream|contentUrl)\s*[:=]\s*["'](https?:\/\/[^"']+)["']/gi,/(?:data-src|data-url|data-embed|data-player|data-file|src)=["']([^"']+)["']/gi,/(?:href)=["']([^"']*(?:\.m3u8|\.mpd|\.mp4|\.m4v|\.mkv|\.webm|\.ts|\/embed(?:[\/?#.-]|$)|\/player(?:[\/?#.-]|$)|\/e\/|\/hls2?\/)[^"']*)["']/gi,/(https?:\/\/[^"'<>\s\\]+(?:embed|player|\/e\/|\/hls2?\/)[^"'<>\s\\]*)/gi],m;for(var i=0;i<patterns.length;i++){patterns[i].lastIndex=0;while((m=patterns[i].exec(body))!==null){add(m[1]);if(out.length>=c.maxCandidates)return out}}return out}
async function resolve(url,row,referer,depth,seen,jar){if(providerDeadlineExpired()||depth>c.maxDepth||rejected(url))return[];seen=seen||{};if(seen[url])return[];seen[url]=1;var r=await fetchResource(url,row,referer,jar);if(!r)return[];var k=proof(r);if(k)return[{url:r.url||url,kind:k,headers:r.headers,proofBody:k==="hls"?s(r.text):""}];if(!/html|text|json|javascript|xml/i.test(r.type)&&!/[<>{}\[\]"']/.test(r.text||""))return[];var next=candidates(r.text,r.url||url),out=[];for(var i=0;i<next.length&&out.length<c.maxCandidates;i++){var found=await resolve(next[i],row,r.url||url,depth+1,seen,jar);for(var j=0;j<found.length;j++)if(!out.some(function(x){return x.url===found[j].url}))out.push(found[j])}return out}
function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
function clone(row,media){var proof={url:media.url,kind:media.kind};if(media.kind==="hls"&&s(media.proofBody).indexOf("#EXTM3U")===0)proof.body=s(media.proofBody);var out=Object.assign({},normalizeRow(row),{url:media.url,headers:media.headers||baseHeaders(row),isDirect:true,type:media.kind,__nuvioCoreMediaProofV1:proof});if(media.kind==="hls"&&"format" in out)out.format="m3u8";if(media.kind==="dash"&&"format" in out)out.format="mpd";return out}
function refererOf(row,u){var h=baseHeaders(row),k=keyOf(h,"Referer");return s(k?h[k]:(row&&(row.referer||row.referrer||row.playerUrl||row.embedUrl||row.pageUrl))||u)}
async function enrich(list){if(providerDeadlineExpired())return[];var out=[],seen={},results=new Array(list.length),next=0;function add(row){row=normalizeRow(row);var u=urlOf(row);if(!u||seen[u])return;seen[u]=1;out.push(row)}async function one(i){var row=list[i];if(!row||typeof row!=="object")return[];var u=urlOf(row);if(!u||rejected(u))return[];if(declaredDirect(row,u))return[normalizeRow(row)];if(i>=c.maxRows||providerDeadlineExpired())return[];var ref=refererOf(row,u),found=[];if(typeof mhResolveEmbedAll==="function"){var mhGot=await mhResolveEmbedAll(u,ref,{host:s(row.host||row.hoster||row.player||row.embedHost||""),timeout:Math.min(c.timeoutMs,7000),parentRef:ref,maxResults:c.maxRows});for(var mi=0;mhGot&&mi<mhGot.length;mi++){var g=mhGot[mi];if(!g||!g.url)continue;var kh=g.kind==="hls"?"hls":(g.kind==="mp4"?"mp4":"video");var hh=Object.assign({},baseHeaders(row));hh["Referer"]=g.referer||ref;if(!keyOf(hh,"User-Agent")&&c.defaultUserAgent)hh["User-Agent"]=c.defaultUserAgent;found.push({url:g.url,kind:kh,headers:hh,proofBody:kh==="hls"?s(g.text):""})}}if(!found.length){var jar=[];found=await resolve(u,row,ref,0,{},jar)}var rows=[];for(var j=0;j<found.length;j++)rows.push(clone(row,found[j]));return rows}async function worker(){while(true){var i=next++;if(i>=list.length)return;try{results[i]=await one(i)}catch(_e){results[i]=[]}}}var workers=[],conc=Math.min(4,list.length||1);for(var w=0;w<conc;w++)workers.push(worker());await Promise.all(workers);for(var r=0;r<list.length;r++){var rows=results[r]||[];for(var k=0;k<rows.length;k++)add(rows[k])}/* Unresolved player/download pages are not playable streams. */return out}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalMediaEnrichmentV1)return false;var native=o[k];var wrap=async function(){var v=await native.apply(this,arguments),x=slot(v);if(!x||!x.list.length)return v;var list=await enrich(x.list);return rebuild(v,x,list)};wrap.__nuvioGlobalMediaEnrichmentV1=true;o[k]=wrap;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")}catch(_){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_){}
})(typeof globalThis!=="undefined"?globalThis:this,{"maxRows":40,"maxDepth":4,"maxCandidates":40,"timeoutMs":6500,"preserveOriginal":true,"defaultUserAgent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36","implementationRevision":"scoped-playback-context-v11-hls-proof-handoff"});
/* CLOSEFIX:CORE.MEDIA_ENRICHMENT.V1 */
/* STARTFIX:CORE.HLS_RUNTIME_INTEGRITY.V1 */
/* FIXDATA:CORE.HLS_RUNTIME_INTEGRITY.V1:eyJkcm9wVW5wcm9iZWRIbHNBZnRlckJ1ZGdldCI6dHJ1ZSwiaW1wbGVtZW50YXRpb25SZXZpc2lvbiI6InZhcmlhbnQtY29oZXJlbmNlLXYxOS1jb3JlLXByb29mLWhhbmRvZmYiLCJpbnNwZWN0TWFzdGVyRmFjdHMiOnRydWUsIm1heENoaWxkcmVuIjoyLCJtYXhSZWNvdmVyeUNhbmRpZGF0ZXMiOjEyLCJtYXhSZWNvdmVyeVBhZ2VzIjo0LCJtaW5pbXVtVm9kRHVyYXRpb25TZWNvbmRzIjo5MCwibmF0aXZlUHJvYmVNYXhSb3dzIjo4LCJuYXRpdmVQcm9iZVRpbWVvdXRNcyI6MjUwMCwibmV0d29ya1NhbXBsZUJ5dGVzIjo2NTUzNiwicHJvYmVGaXJzdFNlZ21lbnROYXRpdmUiOnRydWUsInNob3J0U3RhdGljTWVkaWFTZWNvbmRzIjozMCwidGltZW91dE1zIjo2NTAwfQ== */
/* NUVIO_HLS_RUNTIME_INTEGRITY_V1:3fdf8ed70ba0 */
;(function(g,config){
  "use strict";
  function nativeHlsHost(){try{return typeof g.__native_fetch==="function"}catch(_e){return false}}
  function clean(v){return String(v==null?"":v).replace(/^\uFEFF/,"").replace(/^ï»¿/,"").trim()}
  function hlsHint(stream){
    if(!stream||typeof stream!=="object")return false;
    var raw=String(stream.url||""),u=raw.toLowerCase(),t=String(stream.type||stream.format||"").toLowerCase(),mt=String(stream.mimeType||stream.mime_type||"").toLowerCase();
    try{u=decodeURIComponent(raw).toLowerCase()}catch(_e){}
    return /\.m3u8(?:[?#]|$)/i.test(u)||u.indexOf("/hls/")>=0||u.indexOf("/hls2/")>=0||u.indexOf("/mhls")>=0||t==="hls"||t==="m3u8"||t.indexOf("mpegurl")>=0||mt.indexOf("mpegurl")>=0||mt.indexOf("m3u8")>=0;
  }
  function coreHlsProof(stream){
    var proof=stream&&stream.__nuvioCoreMediaProofV1;
    if(!proof||typeof proof!=="object"||String(proof.kind||"").toLowerCase()!=="hls")return null;
    if(String(proof.url||"")!==String(stream&&stream.url||""))return null;
    var body=clean(proof.body||"");
    if(body.indexOf("#EXTM3U")!==0)return null;
    return {state:"ok",url:String(proof.url||stream.url||""),contentType:"application/vnd.apple.mpegurl",body:body};
  }
  function stripCoreHlsProofBody(stream){
    try{
      var proof=stream&&stream.__nuvioCoreMediaProofV1;
      if(proof&&typeof proof==="object"&&Object.prototype.hasOwnProperty.call(proof,"body"))delete proof.body;
    }catch(_e){}
    return stream;
  }
  function absolute(raw,base){
    var value=clean(raw);if(!value)return"";
    try{
      var resolved=new URL(value,base).toString();
      if(!/^(?:[a-z][a-z0-9+.-]*:)?\/\//i.test(value)){
        var b=new URL(String(base||"")),u=new URL(resolved);
        if(b.search&&!u.search&&u.origin===b.origin)u.search=b.search;
        resolved=u.toString();
      }
      return resolved;
    }catch(_e){return ""}
  }
  function headerValue(stream,name){
    var src=stream&&stream.headers&&typeof stream.headers==="object"?stream.headers:{};
    var wanted=String(name||"").toLowerCase(),keys=Object.keys(src);
    for(var i=0;i<keys.length;i++)if(String(keys[i]).toLowerCase()===wanted)return clean(src[keys[i]]);
    return "";
  }
  function requestHeaders(stream,referer,range){
    var src=stream&&stream.headers&&typeof stream.headers==="object"?stream.headers:{};
    var out={};Object.keys(src).forEach(function(k){out[k]=String(src[k])});
    if(referer){
      var refKey=Object.keys(out).find(function(k){return k.toLowerCase()==="referer"}),currentRef=refKey?clean(out[refKey]):"";
      if(!currentRef||currentRef!==clean(referer)){
        Object.keys(out).forEach(function(k){var lower=k.toLowerCase();if(lower==="referer"||lower==="origin")delete out[k]});
        out.Referer=referer;try{out.Origin=new URL(referer).origin}catch(_e){}
      }
    }
    if(range&&!Object.keys(out).some(function(k){return k.toLowerCase()==="range"})){var cap=typeof range==="number"?Math.max(188,Math.floor(range)):4096;out.Range="bytes=0-"+String(cap-1)}
    if(!out.Accept)out.Accept="application/vnd.apple.mpegurl,application/x-mpegURL,application/dash+xml,video/*,text/plain,*/*";
    return out;
  }
  async function fetchBounded(url,stream,referer,range,timeoutOverride){
    if(!g||typeof g.fetch!=="function")return {state:"unknown",reason:"fetch_unavailable"};
    var controller=typeof AbortController!=="undefined"?new AbortController():null;
    var timer=null,timeoutMs=Number(timeoutOverride||config.timeoutMs)||config.timeoutMs;
    if(controller&&typeof setTimeout==="function")timer=setTimeout(function(){try{controller.abort()}catch(_e){}},timeoutMs);
    try{
      var response=await g.fetch(url,{method:"GET",redirect:"follow",headers:requestHeaders(stream,referer,range),signal:controller?controller.signal:void 0});
      if(!response)return {state:"unknown",reason:"no_response"};
      if(response.status===404||response.status===410)return {state:"invalid",reason:"http_"+response.status};
      if(!response.ok)return {state:"unknown",reason:"http_"+response.status};
      var contentType=String(response.headers&&response.headers.get?response.headers.get("content-type")||"":"").toLowerCase();
      return {state:"ok",response:response,url:String(response.url||url),contentType:contentType};
    }catch(error){return {state:"unknown",reason:error&&error.name==="AbortError"?"timeout":"network_error"}}
    finally{if(timer!==null&&typeof clearTimeout==="function")try{clearTimeout(timer)}catch(_e){}}
  }
  async function responseText(result){
    var response=result&&result.response;if(!response)return "";
    try{if(typeof response.text==="function")return clean(await response.text())}catch(_e){}
    try{if(typeof response.arrayBuffer==="function"){var ab=await response.arrayBuffer();return clean(new TextDecoder("utf-8").decode(ab))}}catch(_e){}
    try{if(response.body&&typeof response.body.getReader==="function"){var reader=response.body.getReader(),chunks=[],total=0;while(total<131072){var part=await reader.read();if(part&&part.value){chunks.push(part.value);total+=part.value.byteLength||part.value.length||0}if(!part||part.done)break}try{if(typeof reader.cancel==="function")await reader.cancel()}catch(_e){}var merged=new Uint8Array(total),offset=0;for(var i=0;i<chunks.length;i++){var value=chunks[i],take=Math.min(value.byteLength||value.length||0,total-offset);merged.set(value.subarray?value.subarray(0,take):value,offset);offset+=take;if(offset>=total)break}return clean(new TextDecoder("utf-8").decode(merged))}}catch(_e){}
    return "";
  }
  async function responseBytes(result,cap){
    var response=result&&result.response,limit=Math.max(188,Number(cap||4096)||4096);if(!response)return new Uint8Array(0);
    try{
      if(response.body&&typeof response.body.getReader==="function"){
        var reader=response.body.getReader(),chunks=[],total=0;
        while(total<limit){var part=await reader.read();if(part&&part.value){var take=Math.min(part.value.byteLength||part.value.length||0,limit-total);chunks.push(part.value.subarray?part.value.subarray(0,take):part.value);total+=take}if(!part||part.done||total>=limit)break}
        try{if(typeof reader.cancel==="function")await reader.cancel()}catch(_e){}
        var merged=new Uint8Array(total),offset=0;for(var i=0;i<chunks.length;i++){var value=chunks[i],len=value.byteLength||value.length||0;merged.set(value,offset);offset+=len}return merged;
      }
    }catch(_e){}
    try{if(typeof response.arrayBuffer==="function"){var ab=await response.arrayBuffer(),bytes=new Uint8Array(ab);return bytes.length>limit?bytes.slice(0,limit):bytes}}catch(_e){}
    return new Uint8Array(0);
  }
  function asciiPrefix(bytes,cap){var out="",n=Math.min(bytes&&bytes.length||0,Number(cap||96)||96);for(var i=0;i<n;i++){var b=bytes[i];out+=b>=32&&b<=126?String.fromCharCode(b):" "}return out.trim().toLowerCase()}
  function tsPacketStart(bytes){var n=bytes&&bytes.length||0;if(n<=0)return-1;if(n<188)return bytes[0]===0x47?0:-1;var max=Math.min(187,n-1);for(var o=0;o<=max;o++){if(bytes[o]!==0x47)continue;if(o+188<n&&bytes[o+188]!==0x47)continue;if(o+376<n&&bytes[o+376]!==0x47)continue;return o}return-1}
  function hasTsSync(bytes){return tsPacketStart(bytes)>=0}
  function tsPayloadOffset(bytes,o){if(!bytes||o<0||o+4>bytes.length||bytes[o]!==0x47)return-1;var afc=(bytes[o+3]>>4)&3;if(afc===0||afc===2)return-1;var p=o+4;if(afc===3){if(p>=bytes.length)return-1;p+=1+Number(bytes[p]||0)}return p<o+188&&p<bytes.length?p:-1}
  function tsPid(bytes,o){return ((bytes[o+1]&31)<<8)|bytes[o+2]}
  function tsPsiSection(bytes,pid,tableId){var base=tsPacketStart(bytes),n=bytes&&bytes.length||0;if(base<0)return null;var acc=[],started=false,expected=0;for(var o=base;o+188<=n;o+=188){if(bytes[o]!==0x47)break;if(tsPid(bytes,o)!==pid)continue;var p=tsPayloadOffset(bytes,o);if(p<0)continue;var pusi=(bytes[o+1]&64)!==0;if(pusi){var pointer=Number(bytes[p]||0);p+=1+pointer;acc=[];started=true;expected=0}if(!started||p>=o+188)continue;for(var i=p;i<o+188&&i<n;i++)acc.push(bytes[i]);if(!expected&&acc.length>=3)expected=3+(((acc[1]&15)<<8)|acc[2]);if(expected&&acc.length>=expected){var sec=new Uint8Array(acc.slice(0,expected));if(sec[0]===tableId)return sec;started=false;acc=[];expected=0}}return null}
  function tsElementaryProof(bytes,allowVideoOnly){var pat=tsPsiSection(bytes,0,0);if(!pat)return{state:"unknown",reason:"ts_pat_unavailable"};var patEnd=Math.max(8,pat.length-4),pmtPid=-1;for(var i=8;i+3<patEnd;i+=4){var program=(pat[i]<<8)|pat[i+1];if(program!==0){pmtPid=((pat[i+2]&31)<<8)|pat[i+3];break}}if(pmtPid<0)return{state:"unknown",reason:"ts_pmt_pid_unavailable"};var pmt=tsPsiSection(bytes,pmtPid,2);if(!pmt||pmt.length<16)return{state:"unknown",reason:"ts_pmt_unavailable"};var infoLen=((pmt[10]&15)<<8)|pmt[11],end=Math.max(12,pmt.length-4),pos=12+infoLen,hasVideo=false,hasAudio=false,hasPrivate=false;while(pos+4<end){var type=pmt[pos],esLen=((pmt[pos+3]&15)<<8)|pmt[pos+4];if(type===0x01||type===0x02||type===0x10||type===0x1b||type===0x24||type===0x42||type===0xea)hasVideo=true;else if(type===0x03||type===0x04||type===0x0f||type===0x11||type===0x81||type===0x87)hasAudio=true;else if(type===0x06)hasPrivate=true;pos+=5+esLen}if(hasVideo&&!hasAudio&&!hasPrivate&&!allowVideoOnly)return{state:"invalid",reason:"ts_audio_missing"};return{state:"valid",kind:"mpegts",audioPresent:hasAudio||null,videoPresent:hasVideo||null}}
  function hasAdtsSync(bytes){var n=Math.min(bytes&&bytes.length||0,128);for(var i=0;i+1<n;i++)if(bytes[i]===0xff&&(bytes[i+1]&0xf0)===0xf0&&(bytes[i+1]&0x06)===0)return true;return false}
  function hasMp4Box(bytes){if(!bytes||bytes.length<8)return false;for(var o=0;o+8<=bytes.length&&o<64;o+=4){var a=String.fromCharCode(bytes[o+4]||0,bytes[o+5]||0,bytes[o+6]||0,bytes[o+7]||0);if(a==="ftyp"||a==="styp"||a==="moof"||a==="moov")return true}return false}
  function nonMediaPayload(bytes,contentType){var ct=String(contentType||"").toLowerCase(),p=asciiPrefix(bytes,160);if(/text\/html|application\/(?:json|problem\+json)|text\/plain|application\/xhtml\+xml/.test(ct))return true;return /^<!doctype\s+html|^<html\b|^<\?xml\b|^\{|^\[/.test(p)}
  function mapUri(body,base){var m=clean(body).match(/#EXT-X-MAP\s*:[^\n\r]*\bURI\s*=\s*"([^"]+)"/i)||clean(body).match(/#EXT-X-MAP\s*:[^\n\r]*\bURI\s*=\s*([^,\s]+)/i);return m?absolute(m[1],base):""}
  function mediaUris(body,base,limit){var lines=clean(body).split(/\r?\n/),out=[],cap=Math.max(1,Number(limit||2)||2);for(var i=0;i<lines.length;i++){var v=clean(lines[i]);if(!v||v.charAt(0)==="#")continue;var u=absolute(v,base);if(u&&out.indexOf(u)<0)out.push(u);if(out.length>=cap)break}return out}
  function firstMediaUri(body,base){var rows=mediaUris(body,base,1);return rows.length?rows[0]:""}
  function playlistEncrypted(body){var lines=clean(body).match(/#EXT-X-KEY\s*:[^\n\r]*/gi)||[];for(var i=0;i<lines.length;i++){var m=lines[i].match(/METHOD\s*=\s*([^,\s]+)/i),method=clean(m&&m[1]).toUpperCase();if(method&&method!=="NONE")return true}return false}
  function segmentProof(bytes,contentType,url,hasMap,encrypted,allowVideoOnly){
    if(nonMediaPayload(bytes,contentType))return {state:"invalid",reason:"segment_non_media_payload"};
    if(!bytes||!bytes.length)return {state:"unknown",reason:"segment_bytes_unavailable"};
    if(encrypted)return {state:"unknown",reason:"encrypted_segment"};
    var u=String(url||"").toLowerCase(),ct=String(contentType||"").toLowerCase();
    var aac=/\.aac(?:[?#]|$)/i.test(u)||/audio\/(?:aac|aacp)/i.test(ct);
    /* NIAKVIO_HLS_TS_WRAPPED_AAC_RENDITION_V20 */
    // The URL suffix/MIME hint can say .aac while the server returns a
    // packetized MPEG-TS audio rendition. Never equate that to corrupt AAC.
    // Require PAT/PMT evidence of an actual audio elementary stream before
    // accepting TS-wrapped audio; a mere 0x47 sync or video-only PMT is not
    // sufficient. Preserve strict raw ADTS validation and encryption gating.
    if(aac){
      if(hasAdtsSync(bytes))return {state:"valid",kind:"aac",audioPresent:true};
      if(hasTsSync(bytes)){
        var tsAudio=tsElementaryProof(bytes);
        if(tsAudio.state==="valid"&&tsAudio.audioPresent===true)
          return {state:"valid",kind:"mpegts-audio",audioPresent:true,videoPresent:tsAudio.videoPresent};
        if(tsAudio.state==="unknown")
          return {state:"unknown",reason:"aac_ts_audio_unverified"};
        return {state:"invalid",reason:tsAudio.reason||"aac_ts_audio_missing"};
      }
      return {state:"invalid",reason:"aac_sync_missing"};
    }
    var ts=/\.ts(?:[?#]|$)/i.test(u)||/video\/(?:mp2t|mpegts)|application\/(?:mp2t|mpegts)/i.test(ct);
    if(ts){if(!hasTsSync(bytes))return{state:"invalid",reason:"ts_sync_missing"};var elementary=tsElementaryProof(bytes,allowVideoOnly);return elementary.state==="invalid"?elementary:{state:"valid",kind:"mpegts",audioPresent:elementary.audioPresent,videoPresent:elementary.videoPresent}}
    var fragmented=hasMap||/\.(?:m4s|mp4)(?:[?#]|$)/i.test(u)||/video\/mp4|application\/mp4/i.test(ct);
    if(fragmented)return hasMp4Box(bytes)?{state:"valid",kind:"fmp4"}:{state:"invalid",reason:"fmp4_signature_missing"};
    return {state:"unknown",reason:"segment_container_unknown"};
  }
  async function aesKeyProof(body,playlistUrl,stream,referer){
    var lines=clean(body).match(/#EXT-X-KEY\s*:[^\n\r]*/gi)||[],checked=0;
    for(var i=0;i<lines.length;i++){
      var line=lines[i],mm=line.match(/METHOD\s*=\s*([^,\s]+)/i),method=clean(mm&&mm[1]).toUpperCase();
      if(!method||method==="NONE")continue;
      var um=line.match(/URI\s*=\s*"([^"]+)"|URI\s*=\s*'([^']+)'|URI\s*=\s*([^,\s]+)/i),raw=clean(um&&(um[1]||um[2]||um[3]));
      if(!raw)return {state:"invalid",reason:"key_uri_missing"};
      if(/^skd:/i.test(raw))return {state:"invalid",reason:"key_drm_unsupported"};
      var keyUrl=absolute(raw,playlistUrl);if(!/^https?:\/\//i.test(keyUrl))return {state:"invalid",reason:"key_url_invalid"};
      var controller=typeof AbortController!=="undefined"?new AbortController():null,timer=null,timeoutMs=Number(config.nativeProbeTimeoutMs||config.timeoutMs)||config.timeoutMs;
      if(controller&&typeof setTimeout==="function")timer=setTimeout(function(){try{controller.abort()}catch(_e){}},timeoutMs);
      try{
        var response=await g.fetch(keyUrl,{method:"GET",redirect:"follow",headers:requestHeaders(stream,referer,"bytes=0-255"),signal:controller?controller.signal:void 0});
        if(!response)return {state:"unknown",reason:"key_no_response"};
        if(!response.ok)return {state:"invalid",reason:"key_http_"+response.status};
        var ct=String(response.headers&&response.headers.get?response.headers.get("content-type")||"":"").toLowerCase();
        var bytes=await responseBytes({response:response},256);
        if(!bytes||!bytes.length)return {state:"invalid",reason:"key_empty"};
        var txt="";try{txt=new TextDecoder("utf-8").decode(bytes.slice(0,64))}catch(_e){}
        if(/text\/html|application\/(?:json|xml)/i.test(ct)||/^\s*(?:<!doctype|<html|\{|\[)/i.test(txt))return {state:"invalid",reason:"key_non_media_payload"};
        checked++;
      }catch(error){return {state:"unknown",reason:error&&error.name==="AbortError"?"key_timeout":"key_network_error"}}
      finally{if(timer!==null&&typeof clearTimeout==="function")try{clearTimeout(timer)}catch(_e){}}
    }
    return checked?{state:"valid",reason:"aes_key_proved"}:{state:"none",reason:"no_key"};
  }
  async function proveMediaPlaylist(body,playlistUrl,stream,referer,allowVideoOnly){
    var keyProof=await aesKeyProof(body,playlistUrl,stream,referer);
    if(keyProof.state==="invalid")return keyProof;
    var encrypted=playlistEncrypted(body),init=mapUri(body,playlistUrl),targets=mediaUris(body,playlistUrl,2),initProof=null;
    if(init){
      var initResult=await fetchBounded(init,stream,referer,4096,config.nativeProbeTimeoutMs||config.timeoutMs);
      if(initResult.state==="invalid")return initResult;if(initResult.state!=="ok")return {state:"unknown",reason:initResult.reason||"init_fetch_unknown"};
      var initBytes=await responseBytes(initResult,4096);initProof=segmentProof(initBytes,initResult.contentType,initResult.url||init,true,encrypted,allowVideoOnly);
      if(initProof.state==="invalid")return initProof;
    }
    if(!targets.length)return initProof||{state:"unknown",reason:"segment_uri_missing"};
    var sampleCap=Math.max(16384,Number(config.networkSampleBytes||65536)||65536),success=0,totalBytes=0,totalElapsed=0,firstProof=null,attempts=Math.min(2,targets.length);
    for(var i=0;i<attempts;i++){
      var started=(typeof Date!=="undefined"&&Date.now)?Date.now():0;
      var result=await fetchBounded(targets[i],stream,referer,sampleCap,config.nativeProbeTimeoutMs||config.timeoutMs);
      if(result.state==="invalid"){if(i===0)return result;continue}
      if(result.state!=="ok"){if(i===0)return {state:"unknown",reason:result.reason||"segment_fetch_unknown"};continue}
      var bytes=await responseBytes(result,sampleCap),ended=(typeof Date!=="undefined"&&Date.now)?Date.now():started,elapsed=Math.max(1,Number(ended-started)||1);
      var proof=segmentProof(bytes,result.contentType,result.url||targets[i],!!init,encrypted,allowVideoOnly);
      if(i===0)firstProof=proof;
      if(proof.state==="invalid"){if(i===0)return proof;continue}
      if(proof.state==="valid"){success+=1;totalBytes+=Number(bytes&&bytes.length||0)||0;totalElapsed+=elapsed}
    }
    var base=firstProof||initProof||{state:"unknown",reason:"segment_container_unknown"};
    if(base.state==="valid"){
      var ratio=attempts?success/attempts:1,sampleMbps=totalBytes>0&&totalElapsed>0?totalBytes*8/totalElapsed/1000:null;
      base.networkEvidence={success:true,latencyMs:success?Math.round(totalElapsed/success):null,sampleBytes:totalBytes,sampleMbps:sampleMbps,sampleConfidence:totalBytes>=131072?.75:totalBytes>=65536?.65:totalBytes>=32768?.55:.4,segmentSuccessRatio:ratio,sampleKind:"hls-segment-prefix",source:"hls-first-segment-probe-v13"};
    }
    return base;
  }
  async function proveAudioRenditions(urls,stream,referer){
    if(!urls||!urls.length)return{state:"valid",reason:"no_external_audio_rendition"};
    var firstUnknown=null;
    for(var i=0;i<urls.length;i++){
      var result=await fetchBounded(urls[i],stream,referer,false,config.nativeProbeTimeoutMs||config.timeoutMs);
      if(result.state==="invalid")return{state:"invalid",reason:result.reason||"audio_playlist_invalid"};
      if(result.state!=="ok"){if(!firstUnknown)firstUnknown={state:"unknown",reason:result.reason||"audio_playlist_fetch_unknown"};continue}
      var body=await responseText(result),kind=playlistKind(body),base=result.url||urls[i];
      if(kind==="invalid"||kind==="header_only")return{state:"invalid",reason:"audio_playlist_"+kind};
      if(kind==="master"){if(!firstUnknown)firstUnknown={state:"unknown",reason:"nested_audio_master"};continue}
      var tiny=shortMediaDuration(body);if(tiny)return{state:"invalid",reason:"audio_vod_duration_too_short",durationSeconds:tiny};
      var proof=await proveMediaPlaylist(body,base,stream,referer);
      if(proof.state==="invalid")return Object.assign({audioRendition:true},proof);
      if(proof.state!=="valid"&&!firstUnknown)firstUnknown=proof;
    }
    return firstUnknown||{state:"valid",reason:"audio_renditions_verified"};
  }
  async function nativeFirstSegmentProof(stream){
    var referer=headerValue(stream,"referer"),cached=coreHlsProof(stream),root=cached||await fetchBounded(String(stream.url||""),stream,referer,false,config.nativeProbeTimeoutMs||config.timeoutMs);
    if(root.state==="invalid")return root;if(root.state!=="ok")return {state:"unknown",reason:root.reason||"playlist_fetch_unknown"};
    var body=cached?cached.body:await responseText(root),kind=playlistKind(body),base=root.url||String(stream.url||""),facts=null;
    if(kind==="invalid"||kind==="header_only")return {state:"invalid",reason:"playlist_"+kind};
    if(kind==="master"){
      if(config.inspectMasterFacts)facts=masterFacts(body,base);
      var variants=variantUris(body,base),audio=audioUris(body,base);if(!variants.length)return {state:"invalid",reason:"master_without_variants"};
      var firstUnknown=null,firstInvalid=null;
      for(var vi=0;vi<variants.length;vi++){
        var child=await fetchBounded(variants[vi],stream,referer,false,config.nativeProbeTimeoutMs||config.timeoutMs);
        if(child.state==="invalid"){if(!firstInvalid)firstInvalid=child;continue}
        if(child.state!=="ok"){if(!firstUnknown)firstUnknown={state:"unknown",reason:child.reason||"variant_fetch_unknown"};continue}
        var childBody=await responseText(child),childKind=playlistKind(childBody),childBase=child.url||variants[vi];
        if(childKind==="invalid"||childKind==="header_only"){
          if(!firstInvalid)firstInvalid={state:"invalid",reason:"variant_"+childKind};
          continue;
        }
        if(childKind==="master"){
          if(!firstUnknown)firstUnknown={state:"unknown",reason:"nested_master"};
          continue;
        }
        var childTiny=shortMediaDuration(childBody);
        if(childTiny){
          if(!firstInvalid)firstInvalid={state:"invalid",reason:"vod_duration_too_short",durationSeconds:childTiny};
          continue;
        }
        // A master that declares separate AUDIO renditions carries video-only
        // MPEG-TS variants; audio is proved by proveAudioRenditions below.
        var childProof=await proveMediaPlaylist(childBody,childBase,stream,referer,audio.length>0);
        if(childProof.state==="valid"){
          var audioProof=await proveAudioRenditions(audio,stream,base);
          if(audioProof.state==="invalid")return audioProof;
          if(audioProof.state==="unknown"&&config.failClosedUnknown)return audioProof;
          if(facts){childProof.facts=facts;childProof.masterBody=body;childProof.masterBase=base}return childProof
        }
        if(childProof.state==="invalid"){if(!firstInvalid)firstInvalid=childProof}
        else if(!firstUnknown)firstUnknown=childProof;
      }
      var masterFailure=firstUnknown||firstInvalid||{state:"unknown",reason:"variants_unverified"};
      if(facts)masterFailure.facts=facts;
      return masterFailure;
    }
    var tiny=shortMediaDuration(body);if(tiny)return {state:"invalid",reason:"vod_duration_too_short",durationSeconds:tiny};
    var proof=await proveMediaPlaylist(body,base,stream,referer);if(facts)proof.facts=facts;return proof;
  }
  async function nativeFactsOnly(stream){
    var referer=headerValue(stream,"referer"),cached=coreHlsProof(stream),root=cached||await fetchBounded(String(stream.url||""),stream,referer,false,config.nativeProbeTimeoutMs||config.timeoutMs);
    if(root.state==="invalid")return null;
    if(root.state!=="ok")return config.failClosedUnknown?null:stripCoreHlsProofBody(stream);
    var body=cached?cached.body:await responseText(root),kind=playlistKind(body);
    if(kind==="invalid"||kind==="header_only")return null;
    if(kind==="media"){
      var tiny=shortMediaDuration(body);return tiny?null:stripCoreHlsProofBody(stream);
    }
    if(kind==="master"){
      var facts=config.inspectMasterFacts?masterFacts(body,root.url||String(stream.url||"")):null;
      return stripCoreHlsProofBody(facts?enrichMasterFacts(stream,facts,body,root.url||String(stream.url||"")):stream);
    }
    return stripCoreHlsProofBody(stream);
  }
  function segmentDuration(body){
    var text=clean(body),re=/#EXTINF\s*:\s*([0-9]+(?:\.[0-9]+)?)/gi,m,total=0,count=0;
    while((m=re.exec(text))!==null){var value=Number(m[1]);if(Number.isFinite(value)&&value>0){total+=value;count++}}
    return {total:total,count:count};
  }
  function finiteVodDurationSeconds(body){
    var text=clean(body);if(!/#EXT-X-ENDLIST(?:\s|$)/i.test(text)&&!/#EXT-X-PLAYLIST-TYPE\s*:\s*VOD\b/i.test(text))return 0;
    var stats=segmentDuration(text);return stats.count?stats.total:0;
  }
  function shortFiniteVod(body){var d=finiteVodDurationSeconds(body),floor=Number(config.minimumVodDurationSeconds||90)||90;return d>0&&d<floor?d:0}
  function shortStaticMedia(body){
    var text=clean(body);if(!text||/#EXT-X-ENDLIST(?:\s|$)/i.test(text)||/#EXT-X-PLAYLIST-TYPE\s*:\s*(?:VOD|EVENT)\b/i.test(text))return 0;
    // MEDIA-SEQUENCE alone is not sufficient live proof for NiakVIO's VOD catalogue:
    // short offline/maintenance placeholders commonly expose it. Preserve only
    // strong live/LL-HLS timing/control evidence.
    if(/#EXT-X-(?:PROGRAM-DATE-TIME|SERVER-CONTROL|PART|SKIP)\s*:/i.test(text))return 0;
    var stats=segmentDuration(text),cap=Number(config.shortStaticMediaSeconds||30)||30;
    return stats.count>0&&stats.count<=3&&stats.total>0&&stats.total<cap?stats.total:0;
  }
  function shortMediaDuration(body){return shortFiniteVod(body)||shortStaticMedia(body)}
  function playlistKind(body){
    var text=clean(body);if(!/^#EXTM3U(?:\s|$)/i.test(text))return "invalid";
    if(/#EXT-X-STREAM-INF\s*:/i.test(text))return "master";
    if(/#EXTINF\s*:/i.test(text)||/#EXT-X-PART\s*:/i.test(text)||/#EXT-X-MAP\s*:/i.test(text)){
      var lines=text.split(/\r?\n/).map(function(v){return v.trim()}).filter(Boolean);
      if(lines.some(function(v){return v.charAt(0)!=="#"}))return "media";
    }
    return "header_only";
  }
  function variantUris(body,base){
    var lines=clean(body).split(/\r?\n/),out=[];
    for(var i=0;i<lines.length;i++){
      if(!/^#EXT-X-STREAM-INF\s*:/i.test(lines[i]))continue;
      for(var j=i+1;j<lines.length;j++){
        var candidate=clean(lines[j]);if(!candidate)continue;if(candidate.charAt(0)==="#")continue;
        var u=absolute(candidate,base);if(u&&out.indexOf(u)<0)out.push(u);break;
      }
      if(out.length>=config.maxChildren)break;
    }
    return out;
  }
  function audioUris(body,base){
    var out=[],lines=clean(body).split(/\r?\n/);
    lines.forEach(function(line){
      if(!/^#EXT-X-MEDIA\s*:/i.test(line)||!/TYPE\s*=\s*AUDIO/i.test(line))return;
      var m=line.match(/URI\s*=\s*"([^"]+)"/i)||line.match(/URI\s*=\s*([^,\s]+)/i);
      var u=m&&absolute(m[1],base);if(u&&out.indexOf(u)<0)out.push(u);
    });
    return out.slice(0,config.maxChildren);
  }
  function masterQuality(height,width){var h=Number(height||0),w=Number(width||0);if(h>=4000||w>=7600)return"4320p";if(h>=2000||w>=3600)return"2160p";if(h>=1350)return"1440p";if(h>=900||w>=1800)return"1080p";if(h>=650||w>=1150)return"720p";if(h>=550)return"576p";if(h>=450||w>=800)return"480p";if(h>=330||w>=600)return"360p";if(h>=220||w>=400)return"240p";return""}
  function hlsAttr(line,name){var key=String(name||""),q=new RegExp("(?:^|[:,])\\s*"+key+"\\s*=\\s*\\\"([^\\\"]*)\\\"","i").exec(String(line||""));if(q)return clean(q[1]);var b=new RegExp("(?:^|[:,])\\s*"+key+"\\s*=\\s*([^,\\s]+)","i").exec(String(line||""));return clean(b&&b[1])}
  function hlsLang(value){var raw=clean(value).toLowerCase().replace(/_/g,"-"),first=raw.split("-")[0],a={eng:"en",english:"en",fra:"fr",fre:"fr",french:"fr",hin:"hi",hindi:"hi",jpn:"ja",japanese:"ja",tam:"ta",tamil:"ta",tel:"te",telugu:"te",ben:"bn",bengali:"bn",mal:"ml",malayalam:"ml",kan:"kn",kannada:"kn",pan:"pa",punjabi:"pa",guj:"gu",gujarati:"gu",mar:"mr",marathi:"mr",urd:"ur",urdu:"ur",kor:"ko",korean:"ko",spa:"es",spanish:"es",deu:"de",ger:"de",german:"de",ita:"it",italian:"it",por:"pt",portuguese:"pt",ara:"ar",arabic:"ar",tur:"tr",turkish:"tr",rus:"ru",russian:"ru",zho:"zh",chi:"zh",chinese:"zh",bul:"bg",bulgarian:"bg",fin:"fi",finnish:"fi",ell:"el",gre:"el",greek:"el",hun:"hu",hungarian:"hu",ind:"id",indonesian:"id",fas:"fa",per:"fa",persian:"fa",heb:"he",hebrew:"he",kur:"ku",kurdish:"ku",uzb:"uz",uzbek:"uz",pol:"pl",polish:"pl",ron:"ro",rum:"ro",romanian:"ro",slk:"sk",slo:"sk",slovak:"sk",swe:"sv",swedish:"sv",ces:"cs",cze:"cs",czech:"cs",vie:"vi",vietnamese:"vi"};if(a[raw])return a[raw];if(a[first])return a[first];return /^[a-z]{2,3}$/.test(first)?first:""}
  function codecFacts(value){var parts=clean(value).split(",").map(function(v){return clean(v).toLowerCase()}).filter(Boolean),video="",audio="",hdr="";for(var i=0;i<parts.length;i++){var p=parts[i];if(/^(?:dvhe|dvh1)/.test(p)){video="HEVC";hdr="Dolby Vision"}else if(!video&&/^(?:hvc1|hev1)/.test(p))video="HEVC";else if(!video&&/^(?:avc1|avc3)/.test(p))video="AVC";else if(!video&&/^av01/.test(p))video="AV1";else if(!video&&/^vp09/.test(p))video="VP9";if(!audio&&/^mp4a/.test(p))audio="AAC";else if(!audio&&/^ec-3/.test(p))audio="E-AC3";else if(!audio&&/^ac-3/.test(p))audio="AC3";else if(!audio&&/^opus/.test(p))audio="Opus";else if(!audio&&/^flac/.test(p))audio="FLAC";else if(!audio&&/^alac/.test(p))audio="ALAC"}return{video:video,audio:audio,hdr:hdr}}
  function channelLabel(value){var v=clean(value).split("/")[0];if(v==="1")return"1.0";if(v==="2")return"2.0";if(v==="6")return"5.1";if(v==="8")return"7.1";return/^(?:1\.0|2\.0|2\.1|5\.1|7\.1)$/.test(v)?v:""}
  function bandwidthLabel(value){var n=Number(value||0);if(!Number.isFinite(n)||n<=0)return"";if(n>=1000000){var mb=Math.round(n/100000)/10;return String(mb).replace(/\.0$/,"")+" Mbps max"}var kb=Math.round(n/1000);return kb?kb+" kbps max":""}
  function frameLabel(value){var n=Number(String(value||"").replace(",","."));if(!Number.isFinite(n)||n<=0)return"";var rounded=Math.round(n*1000)/1000;return String(rounded).replace(/\.0+$/,"")+" fps"}
  function rangeLabel(value){var v=clean(value).toUpperCase();return v==="HLG"?"HLG":v==="PQ"?"HDR":v==="SDR"?"SDR":""}
  function fixedVariantPlaylistUrl(body,baseUrl,chosenIndex){
    var text=clean(body);if(!text||!/#EXT-X-MEDIA\s*:/i.test(text))return "";
    var lines=text.split(/\r?\n/),out=["#EXTM3U"],index=-1,chosenLine="",chosenUri="",sawMedia=false;
    function absoluteUriAttrs(line){
      return line.replace(/URI=(["'])([^"']+)\1/gi,function(all,quote,uri){
        var abs=absolute(clean(uri),baseUrl);
        return abs?("URI="+quote+abs+quote):all;
      });
    }
    for(var i=0;i<lines.length;i++){
      var line=clean(lines[i]);if(!line||/^#EXTM3U/i.test(line))continue;
      if(/^#EXT-X-I-FRAME-STREAM-INF\s*:/i.test(line))continue;
      if(/^#EXT-X-STREAM-INF\s*:/i.test(line)){
        index++;
        var uri="";
        for(var j=i+1;j<lines.length;j++){
          var next=clean(lines[j]);if(!next)continue;if(next.charAt(0)==="#")continue;
          uri=absolute(next,baseUrl);break;
        }
        if(index===chosenIndex){chosenLine=line;chosenUri=uri}
        continue;
      }
      if(line.charAt(0)==="#")continue; // variant URI lines are handled with their STREAM-INF
      // Collect tags separately below; bare lines never belong in the mini-master.
      lines[i]="";
    }
    if(!chosenLine||!chosenUri)return "";
    for(var k=0;k<lines.length;k++){
      var tag=clean(lines[k]);if(!tag)continue;
      if(/^#EXT-X-MEDIA\s*:/i.test(tag)){sawMedia=true;out.push(absoluteUriAttrs(tag));continue}
      if(/^#EXT-X-(?:VERSION|INDEPENDENT-SEGMENTS|SESSION-KEY|SESSION-DATA|KEY|START)\b/i.test(tag)){out.push(absoluteUriAttrs(tag));continue}
    }
    if(!sawMedia)return "";
    out.push(chosenLine);
    out.push(chosenUri);
    /* Nuvio TV only detects HLS on http(s) URLs. Split variant rows keep the absolute child playlist URL instead of a data: URI. */
    return "";
  }
  function masterFacts(body,baseUrl){
    var lines=clean(body).split(/\r?\n/),variants=[],audioTracks=[],subtitleTracks=[],audioGroups={},subtitleGroups={},audioSeen={},subSeen={};
    function pushGroup(map,group,track){var key=clean(group);if(!key)return;if(!Array.isArray(map[key]))map[key]=[];map[key].push(track)}
    for(var i=0;i<lines.length;i++){
      var line=lines[i];
      if(/^#EXT-X-STREAM-INF\s*:/i.test(line)){
        var rm=/\bRESOLUTION\s*=\s*(\d{2,5})\s*[xX]\s*(\d{2,5})/i.exec(line),width=Number(rm&&rm[1]||0),height=Number(rm&&rm[2]||0);
        var bandwidth=Number(hlsAttr(line,"AVERAGE-BANDWIDTH")||hlsAttr(line,"BANDWIDTH")||0)||0,next="";
        for(var j=i+1;j<lines.length;j++){var candidate=clean(lines[j]);if(!candidate)continue;if(candidate.charAt(0)==="#")continue;next=absolute(candidate,baseUrl);break}
        variants.push({width:width,height:height,bandwidth:bandwidth,codecs:hlsAttr(line,"CODECS"),frameRate:hlsAttr(line,"FRAME-RATE"),videoRange:hlsAttr(line,"VIDEO-RANGE"),audioGroup:hlsAttr(line,"AUDIO"),subtitleGroup:hlsAttr(line,"SUBTITLES"),url:next});
        continue;
      }
      if(!/^#EXT-X-MEDIA\s*:/i.test(line))continue;
      var type=clean(hlsAttr(line,"TYPE")).toUpperCase(),groupId=hlsAttr(line,"GROUP-ID"),code=hlsLang(hlsAttr(line,"LANGUAGE")),name=hlsAttr(line,"NAME"),channels=channelLabel(hlsAttr(line,"CHANNELS")),uri=absolute(hlsAttr(line,"URI"),baseUrl),isDefault=clean(hlsAttr(line,"DEFAULT")).toUpperCase()==="YES",autoSelect=clean(hlsAttr(line,"AUTOSELECT")).toUpperCase()==="YES";
      if(!code)code=hlsLang(name);
      if(type==="AUDIO"&&code){
        var akey=groupId+"|"+code+"|"+channels+"|"+uri,atrack={language:code,name:name||code.toUpperCase(),channels:channels,groupId:groupId,uri:uri,default:isDefault,autoSelect:autoSelect};
        if(!audioSeen[akey]){audioSeen[akey]=1;audioTracks.push(atrack);pushGroup(audioGroups,groupId,atrack)}
      }
      if(type==="SUBTITLES"&&code){
        var skey=groupId+"|"+code+"|"+uri,strack={language:code,name:name||code.toUpperCase(),groupId:groupId,uri:uri,default:isDefault,autoSelect:autoSelect,source:"integrated",sourceName:"Intégré"};
        if(!subSeen[skey]){subSeen[skey]=1;subtitleTracks.push(strack);pushGroup(subtitleGroups,groupId,strack)}
      }
    }
    var best={width:0,height:0,bandwidth:0,codecs:"",frameRate:"",videoRange:""};
    variants.forEach(function(v){var vq=parseInt(masterQuality(v.height,v.width),10)||0,bq=parseInt(masterQuality(best.height,best.width),10)||0;if(vq>bq||(vq===bq&&v.bandwidth>best.bandwidth))best=v});
    function uniq(values){var seen={},out=[];values.forEach(function(v){v=clean(v);if(v&&!seen[v]){seen[v]=1;out.push(v)}});return out}
    function trackKey(rows){return (rows||[]).map(function(t){return clean(t.language)+"|"+clean(t.channels)}).sort().join(",")}
    function groupRows(map,id){return clean(id)&&Array.isArray(map[clean(id)])?map[clean(id)]:[]}
    var resolutions=uniq(variants.map(function(v){return v.width&&v.height?v.width+"x"+v.height:""})),qualities=uniq(variants.map(function(v){return masterQuality(v.height,v.width)}));
    var externalAudio=variants.some(function(v){return groupRows(audioGroups,v.audioGroup).some(function(t){return !!t.uri})});
    var fixedResolution=resolutions.length===1,variantAudioKeys=variants.map(function(v){return trackKey(groupRows(audioGroups,v.audioGroup))}),variantSubtitleKeys=variants.map(function(v){return trackKey(groupRows(subtitleGroups,v.subtitleGroup))});
    var stableAudio=variantAudioKeys.length>0&&variantAudioKeys.every(function(v){return v===variantAudioKeys[0]})&&!!variantAudioKeys[0],stableSubs=variantSubtitleKeys.length>0&&variantSubtitleKeys.every(function(v){return v===variantSubtitleKeys[0]})&&!!variantSubtitleKeys[0];
    var stableAudioTracks=stableAudio?groupRows(audioGroups,variants[0].audioGroup):[],stableSubtitleTracks=stableSubs?groupRows(subtitleGroups,variants[0].subtitleGroup):[];
    var videoCodecs=uniq(variants.map(function(v){return codecFacts(v.codecs).video})),audioCodecs=uniq(variants.map(function(v){return codecFacts(v.codecs).audio})),hdrValues=uniq(variants.map(function(v){var c=codecFacts(v.codecs);return c.hdr||rangeLabel(v.videoRange)})),frameRates=uniq(variants.map(function(v){return frameLabel(v.frameRate)}));
    var matrix=variants.map(function(v){return{url:v.url,quality:masterQuality(v.height,v.width),resolution:v.width&&v.height?v.width+"x"+v.height:"",width:v.width,height:v.height,bandwidth:v.bandwidth,audioGroup:clean(v.audioGroup),audioLanguages:groupRows(audioGroups,v.audioGroup).map(function(t){return t.language}),subtitleGroup:clean(v.subtitleGroup),subtitleLanguages:groupRows(subtitleGroups,v.subtitleGroup).map(function(t){return t.language})}});
    var channelValues=stableAudioTracks.map(function(t){return t.channels}).filter(Boolean),audioChannels=channelValues.length&&channelValues.every(function(v){return v===channelValues[0]})?channelValues[0]:"";
    return{variantCount:variants.length,adaptiveResolution:resolutions.length>1,qualities:qualities,resolutions:resolutions,maxWidth:best.width,maxHeight:best.height,maxResolution:best.width&&best.height?best.width+"x"+best.height:"",maxQuality:masterQuality(best.height,best.width),maxBandwidth:best.bandwidth,fixedWidth:fixedResolution?best.width:0,fixedHeight:fixedResolution?best.height:0,fixedResolution:fixedResolution&&best.width&&best.height?best.width+"x"+best.height:"",fixedQuality:fixedResolution?masterQuality(best.height,best.width):"",externalAudio:externalAudio,bitrate:variants.length===1?bandwidthLabel(best.bandwidth):"",codec:videoCodecs.length===1?videoCodecs[0]:"",audioCodec:audioCodecs.length===1?audioCodecs[0]:"",frameRate:frameRates.length===1?frameRates[0]:"",hdr:hdrValues.length===1?hdrValues[0]:"",audioChannels:audioChannels,audioTracks:stableAudioTracks,subtitleTracks:stableSubtitleTracks,allAudioTracks:audioTracks,allSubtitleTracks:subtitleTracks,variantMatrix:matrix,rawCodecs:best.codecs};
  }
  function weakFact(value){return !clean(value)||/^(?:unknown|inconnu(?:e)?|n\/?a|none|null|undefined|auto|-+)$/i.test(clean(value))}
  function enrichMasterFacts(stream,facts,masterBody,masterBaseUrl){
    if(!stream||!facts)return stream;
    var row=Object.assign({},stream),tracks=Array.isArray(facts.audioTracks)?facts.audioTracks:[],allTracks=Array.isArray(facts.allAudioTracks)?facts.allAudioTracks:[],subs=Array.isArray(facts.allSubtitleTracks)?facts.allSubtitleTracks:[];
    row.hlsMasterVariantCount=Number(facts.variantCount)||0;row.hlsMasterQualities=Array.isArray(facts.qualities)?facts.qualities:[];row.hlsMasterResolutions=Array.isArray(facts.resolutions)?facts.resolutions:[];row.hlsMasterExternalAudio=facts.externalAudio===true;
    var variantMatrix=Array.isArray(facts.variantMatrix)?facts.variantMatrix:[];
    row.hlsMasterVariantMatrix=variantMatrix.map(function(entry,index){
      var copy=Object.assign({},entry||{});
      if(masterBody){
        var fixed=fixedVariantPlaylistUrl(masterBody,masterBaseUrl||row.url||"",index);
        if(fixed)copy.__nuvioFixedVariantMasterUrlV1=fixed;
      }
      return copy;
    });
    if(facts.maxQuality)row.hlsMasterMaxQuality=facts.maxQuality;if(facts.maxResolution)row.hlsMasterMaxResolution=facts.maxResolution;if(Number(facts.maxBandwidth)>0)row.hlsMasterMaxBandwidth=Number(facts.maxBandwidth);
    if(facts.adaptiveResolution){
      if(!weakFact(row.quality)&&!clean(row.sourceQuality))row.sourceQuality=clean(row.quality);
      if(!weakFact(row.resolution)&&!clean(row.sourceResolution))row.sourceResolution=clean(row.resolution);
      row.quality="Adaptive";row.resolution=null;delete row.width;delete row.height;
    }else{
      if(facts.fixedQuality){if(!weakFact(row.quality)&&!clean(row.sourceQuality))row.sourceQuality=clean(row.quality);row.quality=facts.fixedQuality}
      if(facts.fixedResolution){if(!weakFact(row.resolution)&&!clean(row.sourceResolution))row.sourceResolution=clean(row.resolution);row.resolution=facts.fixedResolution}
      if(facts.fixedWidth)row.width=Number(facts.fixedWidth)||row.width;if(facts.fixedHeight)row.height=Number(facts.fixedHeight)||row.height;
    }
    if(facts.bitrate&&weakFact(row.bitrate))row.bitrate=facts.bitrate;if(Number(facts.maxBandwidth)>0&&Number(facts.variantCount)===1)row.bitrateMbps=Math.round((Number(facts.maxBandwidth)/1000000)*1000)/1000;
    if(facts.codec&&weakFact(row.codec)){row.codec=facts.codec;row.hlsMasterCodecs=facts.rawCodecs||""}
    if(facts.audioCodec&&weakFact(row.audioCodec))row.audioCodec=facts.audioCodec;
    if(facts.audioChannels&&weakFact(row.audioChannels))row.audioChannels=facts.audioChannels;
    if(facts.frameRate&&weakFact(row.frameRate))row.frameRate=facts.frameRate;
    if(facts.hdr&&weakFact(row.hdr))row.hdr=facts.hdr;
    row.hlsMasterAudioTracks=allTracks.map(function(t){return{language:t.language,name:t.name,channels:t.channels||"",groupId:t.groupId||"",source:"integrated"}});
    if(tracks.length){
      row.audioTracks=tracks.map(function(t){return{language:t.language,name:t.name,channels:t.channels||"",groupId:t.groupId||"",source:"integrated"}});
      if(!weakFact(row.language)&&!clean(row.sourceLanguage))row.sourceLanguage=clean(row.language);
      row.language=tracks.length>1?"MULTI":tracks[0].language;
    }else if(allTracks.length){
      if(!weakFact(row.language)&&!clean(row.sourceLanguage))row.sourceLanguage=clean(row.language);
      row.language=null;delete row.audioTracks;
    }
    // Integrated HLS subtitle renditions are media-internal. Keep them distinct
    // from provider/addon subtitles; clients should present their source as
    // "Intégré" and must not inject them into the external subtitle-addon list.
    if(subs.length){row.hlsMasterSubtitleTracks=subs.map(function(t){return{language:t.language,name:t.name,groupId:t.groupId||"",source:"integrated",sourceName:"Intégré"}});row.integratedSubtitleCount=row.hlsMasterSubtitleTracks.length}
    return row;
  }
  async function validateChild(url,stream,referer){
    var result=await fetchBounded(url,stream,referer,false);if(result.state!=="ok")return result.state;
    var body=await responseText(result),kind=playlistKind(body);if(kind==="media"&&shortMediaDuration(body))return"invalid";return kind==="media"||kind==="master"?"valid":"invalid";
  }
  async function inspectHls(url,stream,referer){
    var result=await fetchBounded(url,stream,referer,false);
    if(result.state!=="ok")return {state:result.state,reason:result.reason||"fetch_failed",result:result};
    var ct=result.contentType||"";
    if(/^video\//i.test(ct))return {state:"direct",format:ct.indexOf("webm")>=0?"webm":"mp4",url:result.url,result:result};
    var body=await responseText(result),kind=playlistKind(body);
    if(kind==="invalid"||kind==="header_only")return {state:"invalid",kind:kind,body:body,result:result};
    if(kind==="media"){var tiny=shortMediaDuration(body);if(tiny)return {state:"invalid",kind:"vod_duration_too_short",durationSeconds:tiny,body:body,result:result};return {state:"valid",kind:kind,url:result.url,body:body,result:result}}

    var facts=config.inspectMasterFacts?masterFacts(body,result.url||url):null,variants=variantUris(body,result.url||url),audio=audioUris(body,result.url||url);
    if(!variants.length)return {state:"invalid",kind:"master_without_variants",body:body,result:result};
    var childReferer=headerValue(stream,"referer")||result.url||referer,variantState="invalid";
    for(var i=0;i<variants.length;i++){
      var s=await validateChild(variants[i],stream,childReferer);if(s==="valid"){variantState="valid";break}if(s==="unknown")variantState="unknown";
    }
    if(variantState!=="valid")return {state:variantState,kind:"master_child_"+variantState,body:body,result:result};
    if(audio.length){
      var audioProof=await proveAudioRenditions(audio,stream,childReferer);
      if(audioProof.state==="invalid"||(audioProof.state==="unknown"&&config.failClosedUnknown))return {state:audioProof.state,kind:"audio_child_"+audioProof.state,reason:audioProof.reason,body:body,result:result};
    }
    return {state:"valid",kind:"master",url:result.url,body:body,result:result,facts:facts};
  }
  function normalizedText(text){
    return clean(text).replace(/\\u002[fF]/g,"/").replace(/\\\//g,"/").replace(/&amp;/g,"&");
  }
  function candidateUrls(text,base){
    var body=normalizedText(text),out=[],seen={};
    function add(raw){
      var value=clean(raw).replace(/^['"]|['"]$/g,"");if(!value||/^javascript:|^data:/i.test(value))return;
      var u=absolute(value,base);if(!/^https?:\/\//i.test(u)||seen[u])return;seen[u]=1;out.push(u);
    }
    var patterns=[
      /(?:src|href|data-src|data-url|data-file|data-player|data-embed|file|source|url|playlist|hls|stream|embedUrl|embed_url)\s*[:=]\s*["']([^"']+)["']/gi,
      /(https?:\/\/[^"'<>\s\\]+)/gi,
      /["']([^"']+\.(?:m3u8|mpd|mp4|mkv|webm)(?:[?#][^"']*)?)["']/gi
    ],m;
    for(var i=0;i<patterns.length&&out.length<config.maxRecoveryCandidates;i++){
      patterns[i].lastIndex=0;while((m=patterns[i].exec(body))!==null&&out.length<config.maxRecoveryCandidates)add(m[1]);
    }
    return out;
  }
  function mediaHint(url){return /\.m3u8(?:[?#]|$)|\/hls2?\//i.test(url)?"hls":/\.mpd(?:[?#]|$)/i.test(url)?"dash":/\.(?:mp4|mkv|webm)(?:[?#]|$)/i.test(url)?"direct":"page"}
  function cloneRecovered(stream,url,format,referer){
    var row=Object.assign({},stream,{url:url}),headers={};
    var src=stream&&stream.headers&&typeof stream.headers==="object"?stream.headers:{};Object.keys(src).forEach(function(k){headers[k]=String(src[k])});
    if(referer){
      var refKey=Object.keys(headers).find(function(k){return k.toLowerCase()==="referer"}),currentRef=refKey?clean(headers[refKey]):"";
      if(!currentRef||currentRef!==clean(referer)){
        Object.keys(headers).forEach(function(k){var lower=k.toLowerCase();if(lower==="referer"||lower==="origin")delete headers[k]});
        headers.Referer=referer;try{headers.Origin=new URL(referer).origin}catch(_e){}
      }
    }
    if(Object.keys(headers).length)row.headers=headers;
    if(format==="hls"){row.type="hls";if("format" in row)row.format="m3u8"}
    else if(format==="dash"){row.type="dash";if("format" in row)row.format="mpd"}
    else if(format){row.type=format;if("format" in row)row.format=format}
    return row;
  }
  async function probeDirect(url,stream,referer){
    var result=await fetchBounded(url,stream,referer,true);if(result.state!=="ok")return null;
    var ct=result.contentType||"";
    if(/^video\//i.test(ct))return cloneRecovered(stream,result.url,ct.indexOf("webm")>=0?"webm":"mp4",referer);
    if(/(?:application\/dash\+xml|application\/xml|text\/xml)/i.test(ct)||/\.mpd(?:[?#]|$)/i.test(result.url)){
      var dash=await responseText(result);if(/<MPD(?:\s|>)/i.test(dash))return cloneRecovered(stream,result.url,"dash",referer);
    }
    if(/mpegurl/i.test(ct)||/\.m3u8(?:[?#]|$)/i.test(result.url)){
      var hls=await inspectHls(result.url,stream,referer);if(hls.state==="valid")return cloneRecovered(stream,hls.url||result.url,"hls",referer);
    }
    return null;
  }
  async function recover(stream,inspection){
    var queue=[],seen={},pages=0;
    function enqueue(url,referer){var u=absolute(url,referer||String(stream.url||""));if(!/^https?:\/\//i.test(u)||seen[u]||u===String(stream.url||""))return;seen[u]=1;queue.push({url:u,referer:referer||""})}
    var base=inspection&&inspection.result&&inspection.result.url||String(stream.url||"");
    candidateUrls(inspection&&inspection.body||"",base).forEach(function(u){enqueue(u,base)});
    var outerReferer=headerValue(stream,"referer");
    [stream&&stream.playerUrl,stream&&stream.embedUrl,stream&&stream.pageUrl,stream&&stream.sourceUrl,stream&&stream.referrer,stream&&stream.referer].forEach(function(u){if(u)enqueue(u,outerReferer||base)});
    if(outerReferer)enqueue(outerReferer,"");
    while(queue.length&&pages<config.maxRecoveryPages){
      var item=queue.shift(),kind=mediaHint(item.url);
      if(kind==="hls"){
        var hls=await inspectHls(item.url,stream,item.referer);if(hls.state==="valid")return cloneRecovered(stream,hls.url||item.url,"hls",item.referer);if(hls.state==="direct")return cloneRecovered(stream,hls.url||item.url,hls.format||"mp4",item.referer);
        candidateUrls(hls.body||"",hls.result&&hls.result.url||item.url).forEach(function(u){enqueue(u,hls.result&&hls.result.url||item.url)});continue;
      }
      if(kind==="direct"||kind==="dash"){
        var direct=await probeDirect(item.url,stream,item.referer);if(direct)return direct;continue;
      }
      pages++;
      var page=await fetchBounded(item.url,stream,item.referer,false);if(page.state!=="ok")continue;
      var ct=page.contentType||"";
      if(/^video\//i.test(ct))return cloneRecovered(stream,page.url,page.contentType.indexOf("webm")>=0?"webm":"mp4",item.referer);
      var body=await responseText(page);
      if(/^#EXTM3U(?:\s|$)/i.test(body)){
        var pageHls=await inspectHls(page.url,stream,item.referer);if(pageHls.state==="valid")return cloneRecovered(stream,pageHls.url||page.url,"hls",item.referer);
      }
      if(/<MPD(?:\s|>)/i.test(body))return cloneRecovered(stream,page.url,"dash",item.referer);
      candidateUrls(body,page.url||item.url).forEach(function(u){enqueue(u,page.url||item.url)});
    }
    return null;
  }
  async function validateOrRecover(stream){
    var inspection=await inspectHls(String(stream.url||""),stream,headerValue(stream,"referer"));
    if(inspection.state==="valid")return config.inspectMasterFacts&&inspection.facts?enrichMasterFacts(stream,inspection.facts,inspection.body,inspection.url||String(stream.url||"")):stream;
    if(inspection.state==="unknown"&&!config.failClosedUnknown)return stream;
    if(inspection.state==="direct")return cloneRecovered(stream,inspection.url||String(stream.url||""),inspection.format||"mp4",headerValue(stream,"referer"));
    var recovered=await recover(stream,inspection);if(recovered)return recovered;
    return null;
  }
  async function filterRows(value){
    var rows=Array.isArray(value)?value:value&&Array.isArray(value.streams)?value.streams:null;
    if(nativeHlsHost()){
      if(!config.probeFirstSegmentNative||!rows||!rows.length)return value;
      var remaining=Math.max(1,Number(config.nativeProbeMaxRows||1)||1);
      var checks=await Promise.all(rows.map(async function(stream){
        if(remaining<=0){if(!hlsHint(stream))return stream;if(config.dropUnprobedHlsAfterBudget)return null;return await nativeFactsOnly(stream);}
        if(!hlsHint(stream)){
          if(!config.probeAllUrls)return stream;
          remaining-=1;
          return await validateOrRecover(stream);
        }
        remaining-=1;
        var proof=await nativeFirstSegmentProof(stream);
        if(proof.state==="invalid"||(proof.state==="unknown"&&config.failClosedUnknown)){
          return null;
        }
        var output=config.inspectMasterFacts&&proof.facts?enrichMasterFacts(stream,proof.facts,proof.masterBody,proof.masterBase):stream;output=stripCoreHlsProofBody(output);if(proof.networkEvidence&&output&&typeof output==="object"){output=Object.assign({},output);output.__nuvioStreamNetworkEvidenceV1=proof.networkEvidence}return output;
      }));
      var nativeFiltered=checks.filter(Boolean);
      if(Array.isArray(value))return nativeFiltered;
      var nativeCopy=Object.assign({},value);nativeCopy.streams=nativeFiltered;return nativeCopy;
    }
    if(!rows||!rows.length)return value;
    var checks=await Promise.all(rows.map(async function(stream){
      if(!config.probeAllUrls&&!hlsHint(stream))return stream;
      var output=await validateOrRecover(stream);
      if(!output){
      }
      return output;
    }));
    var filtered=checks.filter(Boolean);
    if(Array.isArray(value))return filtered;
    var copy=Object.assign({},value);copy.streams=filtered;return copy;
  }
  function wrap(target,key){
    if(!target||typeof target[key]!=="function"||target[key].__nuvioHlsIntegrityV1)return false;
    var native=target[key];
    var wrapped=async function(){return filterRows(await native.apply(this,arguments))};
    try{Object.defineProperty(wrapped,"__nuvioHlsIntegrityV1",{value:true})}catch(_e){wrapped.__nuvioHlsIntegrityV1=true}
    target[key]=wrapped;return true;
  }
  function install(){
    var done=false;
    try{done=wrap(g,"getStreams")||done}catch(_e){}
    try{if(typeof module!=="undefined"&&module&&module.exports){done=wrap(module.exports,"getStreams")||done;done=wrap(module.exports,"streams")||done}}catch(_e){}
    try{if(typeof exports!=="undefined")done=wrap(exports,"getStreams")||done}catch(_e){}
    return done;
  }
  install();
})(typeof globalThis!=="undefined"?globalThis:this,{"timeoutMs":6500,"maxChildren":2,"maxRecoveryPages":4,"maxRecoveryCandidates":12,"implementationRevision":"variant-coherence-v19-core-proof-handoff","probeFirstSegmentNative":true,"nativeProbeMaxRows":8,"nativeProbeTimeoutMs":2500,"minimumVodDurationSeconds":90,"dropUnprobedHlsAfterBudget":true,"shortStaticMediaSeconds":30,"networkSampleBytes":65536,"inspectMasterFacts":true});
/* CLOSEFIX:CORE.HLS_RUNTIME_INTEGRITY.V1 */
/* STARTFIX:CORE.PROVIDER_SECURITY_BOUNDARY.V1 */
/* FIXDATA:CORE.PROVIDER_SECURITY_BOUNDARY.V1:eyJwb3N0QnVpbGRNdXRhdGlvbiI6ZmFsc2UsInByb3ZpZGVyTXV0YXRpb24iOmZhbHNlLCJyZXZpc2lvbiI6InByZXZlbnRpdmUtY29yZS1zZWN1cml0eS12NCJ9 */
/* NUVIO_GLOBAL_PROVIDER_SECURITY_HOOK_V1 */
globalThis.__nuvioGlobalProviderSecurityBoundaryV1=true;
/* CLOSEFIX:CORE.PROVIDER_SECURITY_BOUNDARY.V1 */
/* STARTFIX:CORE.STREAM_FACTS.V1 */
/* FIXDATA:CORE.STREAM_FACTS.V1:eyJyZXZpc2lvbiI6Imdsb2JhbC1mYWN0cy12Mi1tZWFzdXJlZC1oZWlnaHQifQ== */
/* NUVIO_GLOBAL_STREAM_FACTS_V1:3f39765bf864 */
;(function(g){"use strict";
function s(v){return String(v==null?"":v).trim()}
function meaningful(v){var x=s(v);return x&&!/^(?:unknown|inconnue?|n\/?a|null|undefined|none|-+)$/i.test(x)}
function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
/* NUVIO_STREAM_QUALITY_RECOVERY_V2 */
/* NUVIO_STREAM_SOURCE_METADATA_PRESERVATION_V2 */
function urlFacts(row){var u=s(row&&row.url);if(!u)return"";try{u=decodeURIComponent(u)}catch(_e){}return u.replace(/[?#&=/_\.\-]+/g," ")}
function blob(row){return [row&&row.name,row&&row.title,row&&row.size,row&&row.description,row&&row.quality,row&&row.resolution,row&&row.height,row&&row.width,row&&row.label,row&&row.language,row&&row.codec,row&&row.audio,row&&row.sourceType,row&&row.releaseType,row&&row.format,row&&row.hdr,row&&row.videoTech,row&&row.bitDepth,row&&row.subtitles,row&&row.sourceLabel,row&&row.filename,urlFacts(row)].map(s).join(" ")}
function qualityFromHeight(height){var h=Number(height||0);if(h>=4000)return"4320p";if(h>=2000)return"2160p";if(h>=1350)return"1440p";if(h>=900)return"1080p";if(h>=650)return"720p";if(h>=550)return"576p";if(h>=450)return"480p";if(h>=330)return"360p";if(h>=220)return"240p";return""}
function measuredQuality(row){
  if(row&&row.adaptive===true)return"Adaptive";
  var raw=row&&(row.measuredHeight||row.actualHeight||row.probeHeight||row.videoHeight||row.height);
  if(Number(raw)>0){var q=qualityFromHeight(raw);if(q)return q}
  var res=s(row&&(row.measuredResolution||row.actualResolution||row.resolution)),rm=res.match(/(\d{2,5})\s*[xX×]\s*(\d{2,5})/);
  if(rm){var rq=qualityFromHeight(rm[2]);if(rq)return rq}
  return"";
}
function quality(row,b){
  var measured=measuredQuality(row);if(measured)return measured;
  if(meaningful(row&&row.quality)){
    var v=s(row.quality);
    if(/^adaptive$/i.test(v))return"Adaptive";
    if(/^540p$/i.test(v))return"480p";
    if(/^(?:4k|2160p)$/i.test(v))return"2160p";
    if(/^4320p$/i.test(v))return"4320p";
    if(/^(?:1440|1080|1080i|720|576|480|360|240)p?$/i.test(v))return v.toLowerCase();
    return"";
  }
  return"";
}
function language(row,b){if(meaningful(row.language))return s(row.language);var u=b.toUpperCase();if(/\bMULTI(?:[- ]?AUDIO|LANG(?:UE)?S?)?\b/.test(u))return"Multi";if(/\bDUAL(?:[- ]?AUDIO)?\b/.test(u))return"Dual Audio";if(/\bVOSTFR\b/.test(u))return"VOSTFR";if(/\bVFQ\b/.test(u))return"VFQ";if(/\bVFF\b/.test(u))return"VFF";if(/\bVF\b/.test(u))return"VF";if(/\bVO\b/.test(u))return"VO";return""}
function codec(row,b){if(meaningful(row.codec))return s(row.codec);var u=b.toUpperCase();if(/\b(?:HEVC|H[ ._-]?265|X265)\b/.test(u))return"HEVC";if(/\bAV1\b/.test(u))return"AV1";if(/\bVP9\b/.test(u))return"VP9";if(/\b(?:AVC|H[ ._-]?264|X264)\b/.test(u))return"AVC";return""}
function audio(row,b){if(meaningful(row.audio))return s(row.audio);var u=b.toUpperCase(),ch="",m=u.match(/\b(7\.1|5\.1|2\.1|2\.0)\b/);if(m)ch=" "+m[1];if(/\b(?:ATMOS|DOLBY ATMOS)\b/.test(u))return"Dolby Atmos"+ch;if(/\bTRUE[ ._-]?HD\b/.test(u))return"TrueHD"+ch;if(/\b(?:E-?AC-?3|DDP|DD\+)\b/.test(u))return"E-AC3"+ch;if(/\bAC-?3\b/.test(u))return"AC3"+ch;if(/\bDTS[: ._-]?X\b/.test(u))return"DTS:X"+ch;if(/\bDTS[- ]?HD\b/.test(u))return"DTS-HD"+ch;if(/\bDTS\b/.test(u))return"DTS"+ch;if(/\bAAC\b/.test(u))return"AAC"+ch;return""}
function duration(row,b){if(typeof row.duration==="number"&&Number.isFinite(row.duration)&&row.duration>0)return row.duration>600?Math.round(row.duration/60):Math.round(row.duration);var direct=s(row.duration),m=direct.match(/(\d{1,4})\s*(?:min|minutes?)\b/i);if(m)return Number(m[1]);var x=b.match(/\b(\d{1,3})\s*(?:min|minutes?)\b/i);return x?Number(x[1]):0}
function sourceType(row,b){if(meaningful(row.sourceType))return s(row.sourceType);var u=b.toUpperCase();if(/\b(?:BLU[- ]?RAY|BDRIP|BRRIP|BDREMUX)\b/.test(u))return"BLU-RAY";if(/\bWEB[- .]?DL\b/.test(u))return"WEB-DL";if(/\bWEB[- .]?RIP\b/.test(u))return"WEBRIP";if(/\bHDTV\b/.test(u))return"HDTV";if(/\bDVD[- .]?RIP\b/.test(u))return"DVD RIP";return""}
function releaseType(row,b){if(meaningful(row.releaseType))return s(row.releaseType);return /\bREMUX\b/i.test(b)?"REMUX":""}
function formatType(row){if(meaningful(row.format))return s(row.format);var u=s(row.url).split(/[?#]/)[0].toLowerCase();if(/\.m3u8$/.test(u))return"HLS";if(/\.mpd$/.test(u))return"DASH";if(/\.mp4$/.test(u))return"MP4";if(/\.mkv$/.test(u))return"MKV";return""}
function keep(out,key,value,limit){if(meaningful(value)&&!meaningful(out[key]))out[key]=s(value).slice(0,limit);return out}
function preserveSource(row,out){keep(out,"sourceName",row.name,512);keep(out,"sourceTitle",row.title,512);keep(out,"sourceDescription",row.description,4096);keep(out,"sourceSize",row.size,256);keep(out,"sourceQuality",row.quality,128);keep(out,"sourceResolution",row.resolution,128);keep(out,"sourceLanguage",row.language,128);keep(out,"sourceCodec",row.codec,128);keep(out,"sourceAudio",row.audio,256);keep(out,"sourceTypeRaw",row.sourceType,128);keep(out,"releaseTypeRaw",row.releaseType,128);keep(out,"sourceFormat",row.format,128);return out}
function facts(row){if(!row||typeof row!=="object")return row;var out=preserveSource(row,Object.assign({},row)),b=blob(row),q=quality(row,b),l=language(row,b),c=codec(row,b),a=audio(row,b),d=duration(row,b),st=sourceType(row,b),rt=releaseType(row,b),f=formatType(row);if(q)out.quality=q;else if("quality" in out)try{delete out.quality}catch(_e){out.quality=""};if(measuredQuality(row)){var mh=Number(row.measuredHeight||row.actualHeight||row.probeHeight||row.videoHeight||row.height||0);if(mh>0){out.measuredHeight=mh;out.height=mh}if(row.resolution)out.resolution=s(row.resolution)}if(l)out.language=l;if(c)out.codec=c;if(a)out.audio=a;if(d)out.duration=d;if(st)out.sourceType=st;if(rt)out.releaseType=rt;if(f)out.format=f;return out}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalStreamFactsV1)return false;var native=o[k];var wrap=async function(){var v=await native.apply(this,arguments),x=slot(v);return x?rebuild(v,x,x.list.map(facts)):v};wrap.__nuvioGlobalStreamFactsV1=true;o[k]=wrap;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports){ok=install(module.exports,"getStreams")||install(module.exports,"streams")}}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this);
/* CLOSEFIX:CORE.STREAM_FACTS.V1 */
/* STARTFIX:CORE.STREAM_SANITIZER.V6 */
/* FIXDATA:CORE.STREAM_SANITIZER.V6:eyJpbXBsZW1lbnRhdGlvblJldmlzaW9uIjoidGVybWluYWwtc2luZ2xlLW93bmVyLXY2IiwibWF4UHJvYmVzIjo0MCwibWluVm9kRHVyYXRpb25TZWNvbmRzIjo2MCwicHJvYmVBbGxVcmxzIjp0cnVlLCJwcm9iZVRpbWVvdXRNcyI6NjUwMH0= */
/* NUVIO_STREAM_OUTPUT_SANITIZER_V4:c65bbfaa1f2e */
;(function(g,config){
  "use strict";
  function nativeHost(){try{return typeof g.__native_fetch==="function"}catch(_e){return false}}
  function providerDeadlineExpired(){try{var d=Number(g&&g.__nuvioProviderDeadlineMs);return Number.isFinite(d)&&d>0&&Date.now()>=d}catch(_e){return false}}
  function hostOf(raw){try{return new URL(String(raw)).hostname.toLowerCase()}catch(_e){return ""}}
  function blocked(raw){
    var host=hostOf(raw);
    if(!host)return true;
    for(var i=0;i<config.blockedHosts.length;i++){
      var rule=config.blockedHosts[i];
      if(host===rule||host.endsWith("."+rule))return true;
    }
    try{
      var parsed=new URL(String(raw)),path=parsed.pathname.toLowerCase();
      for(var j=0;j<config.blockedPathPatterns.length;j++){
        if(path.indexOf(config.blockedPathPatterns[j])>=0)return true;
      }
      // NUVIO_EMBED_HTML_ALLOWLIST_V1
      // External-player pages often legitimately end in .html. Preserve them
      // only when their path has an explicit player/embed/watch role.
      var embedLike=/\/(?:embed|e|player|watch)(?:[-/]|$)/i.test(path);
      if(/\.(?:js|mjs|css|json|xml|txt|map|woff2?|ttf|otf|ico|jpe?g|png|gif|webp|svg)(?:$|[?#])/i.test(path))return true;
      if(/\.html?(?:$|[?#])/i.test(path)&&!embedLike)return true;
    }catch(_e){}
    return false;
  }
  function streamSlot(value){if(Array.isArray(value))return {key:null,list:value};if(value&&typeof value==="object"){for(var i=0;i<3;i++){var key=["streams","results","data"][i];if(Array.isArray(value[key]))return {key:key,list:value[key]}}}return null}
  function rebuild(value,slot,list){if(slot.key===null)return list;var out=Object.assign({},value);out[slot.key]=list;return out}
  function urlOf(stream){return stream&&typeof stream.url==="string"?stream.url.trim():""}
  /* NUVIO_STREAM_PLAYBACK_IDENTITY_V11 */
  function playbackKey(stream,url){
    var headers={},legacy=stream&&stream.headers,proxy=null;
    try{proxy=stream&&stream.behaviorHints&&stream.behaviorHints.proxyHeaders&&stream.behaviorHints.proxyHeaders.request}catch(_e){}
    function merge(source){if(!source||typeof source!=="object")return;try{Object.keys(source).forEach(function(key){if(source[key]!=null)headers[String(key).toLowerCase()]=String(source[key])})}catch(_e){}}
    merge(legacy);merge(proxy);
    var keys=Object.keys(headers).sort(),parts=[];
    for(var i=0;i<keys.length;i++)parts.push(keys[i]+":"+headers[keys[i]]);
    return String(url||"")+"|"+parts.join("|");
  }
  function directExtension(url){return /(?:\.m3u8?|\.mpd|\.mp4|\.m4v|\.mov|\.mkv|\.webm|\.mpeg|\.mpg|\.ogv)(?:[?#]|$)/i.test(String(url||""))}
  function isDirect(stream,url){
    var hint=String((stream&&(stream.type||stream.format||stream.mimeType||stream.contentType))||"").toLowerCase();
    return directExtension(url)||/(?:hls|mpegurl|dash|mp4|matroska|webm|video\/)/.test(hint);
  }
  function markDirect(stream,url){
    if(!stream||typeof stream!=="object")return;
    if(url&&!blocked(url))stream.url=String(url);
    stream.isDirect=true;
  }
  function rank(stream,url){
    if(isDirect(stream,url))return 0;
    try{
      var path=new URL(String(url)).pathname.toLowerCase();
      if(/\/(?:embed|e|player|watch)(?:[-/]|$)/i.test(path))return 1;
    }catch(_e){}
    if(stream&&stream.headers&&typeof stream.headers==="object"&&Object.keys(stream.headers).length)return 2;
    return 3;
  }
  function hasHeader(headers,name){
    if(!headers||typeof headers!=="object")return false;
    var wanted=String(name||"").toLowerCase(),keys=[];
    try{keys=Object.keys(headers)}catch(_e){}
    for(var i=0;i<keys.length;i++)if(String(keys[i]).toLowerCase()===wanted)return true;
    return false;
  }
  function proxyRequestHeaders(stream){
    try{
      var hints=stream&&stream.behaviorHints;
      var proxy=hints&&hints.proxyHeaders;
      return proxy&&proxy.request&&typeof proxy.request==="object"?proxy.request:null;
    }catch(_e){return null}
  }
  function ensureProxyRequest(stream){
    if(!stream||typeof stream!=="object")return null;
    if(!stream.behaviorHints||typeof stream.behaviorHints!=="object")stream.behaviorHints={};
    if(!stream.behaviorHints.proxyHeaders||typeof stream.behaviorHints.proxyHeaders!=="object")stream.behaviorHints.proxyHeaders={};
    if(!stream.behaviorHints.proxyHeaders.request||typeof stream.behaviorHints.proxyHeaders.request!=="object")stream.behaviorHints.proxyHeaders.request={};
    stream.behaviorHints.notWebReady=true;
    return stream.behaviorHints.proxyHeaders.request;
  }
  function setHeaderIfMissing(headers,key,value){
    if(!headers||value==null||String(value).trim()===""||hasHeader(headers,key))return;
    headers[key]=String(value);
  }
  function syncPlaybackHeaders(stream){
    if(!stream||typeof stream!=="object")return;
    var legacy=stream.headers&&typeof stream.headers==="object"?stream.headers:null;
    if(!legacy)return;
    var request=ensureProxyRequest(stream);
    try{Object.keys(legacy).forEach(function(key){if(legacy[key]!=null)setHeaderIfMissing(request,key,legacy[key])})}catch(_e){}
  }
  function ensurePlaybackHeaders(stream,referer){
    if(!stream||typeof stream!=="object"||!referer)return;
    var request=ensureProxyRequest(stream);
    if(!stream.headers||typeof stream.headers!=="object")stream.headers={};
    setHeaderIfMissing(request,"Referer",referer);
    setHeaderIfMissing(stream.headers,"Referer",referer);
    try{
      var origin=new URL(String(referer)).origin;
      setHeaderIfMissing(request,"Origin",origin);
      setHeaderIfMissing(stream.headers,"Origin",origin);
    }catch(_e){}
  }
  function headersFor(stream,referer){
    var output={"Accept":"application/vnd.apple.mpegurl,application/x-mpegURL,application/dash+xml,video/*,*/*;q=0.8","Range":"bytes=0-32767","User-Agent":"Mozilla/5.0"};
    var legacy=stream&&stream.headers;
    if(legacy&&typeof legacy==="object"){
      try{Object.keys(legacy).forEach(function(key){if(legacy[key]!=null)output[key]=String(legacy[key])})}catch(_e){}
    }
    var proxy=proxyRequestHeaders(stream);
    if(proxy){try{Object.keys(proxy).forEach(function(key){if(proxy[key]!=null)output[key]=String(proxy[key])})}catch(_e){}}
    if(referer){
      setHeaderIfMissing(output,"Referer",referer);
      try{setHeaderIfMissing(output,"Origin",new URL(String(referer)).origin)}catch(_e){}
    }
    return output;
  }
  async function prefixBytes(response,controller){
    if(response.body&&typeof response.body.getReader==="function"){
      var reader=response.body.getReader(),chunks=[],total=0;
      try{
        while(total<32768){
          var chunk=await reader.read();
          if(!chunk||chunk.done)break;
          var value=chunk.value||new Uint8Array(0);
          if(!value.length)continue;
          if(total+value.length>32768)value=value.slice(0,32768-total);
          chunks.push(value);total+=value.length;
        }
        var output=new Uint8Array(total),offset=0;
        for(var i=0;i<chunks.length;i++){output.set(chunks[i],offset);offset+=chunks[i].length}
        return output;
      }finally{try{await reader.cancel()}catch(_e){};try{controller.abort()}catch(_e){}}
    }
    if(typeof response.arrayBuffer==="function"){
      var buffer=await response.arrayBuffer();
      try{controller.abort()}catch(_e){}
      return new Uint8Array(buffer.slice(0,32768));
    }
    // NuvioTV's QuickJS fetch Response is text/json-only. Preserve strict HLS
    // validation there without requiring TextEncoder (also absent on TV).
    if(typeof response.text==="function"){
      var text=String(await response.text()||""),length=Math.min(text.length,32768);
      var output=new Uint8Array(length);
      for(var i=0;i<length;i++)output[i]=text.charCodeAt(i)&255;
      try{controller.abort()}catch(_e){}
      return output;
    }
    try{controller.abort()}catch(_e){}
    return new Uint8Array(0);
  }
  function ascii(bytes){
    var end=Math.min(bytes.length,32768),out="";
    for(var i=0;i<end;i++)out+=String.fromCharCode(bytes[i]);
    return out;
  }
  function absoluteMediaUri(raw,baseUrl){
    var value=String(raw||"").trim();
    if(!value||value.charAt(0)==="#")return value;
    if(/^(?:data:|blob:|skd:|urn:)/i.test(value))return value;
    try{
      var base=String(baseUrl||""),resolved=new URL(value,base).toString();
      if(!/^(?:[a-z][a-z0-9+.-]*:)?\/\//i.test(value)){
        var b=new URL(base),u=new URL(resolved);
        if(b.search&&!u.search&&u.origin===b.origin)u.search=b.search;
        resolved=u.toString();
      }
      return resolved;
    }catch(_e){return value}
  }
  function normalizeHlsText(text,baseUrl){
    var value=String(text||"").replace(/^(?:\uFEFF|\u00EF\u00BB\u00BF)/,"").trimStart();
    if(/^\s*(?:<!doctype|<html|<body|\{|\[)/i.test(value))return null;
    var hadHeader=value.indexOf("#EXTM3U")===0;
    if(!hadHeader){
      if(!/(?:^|\n)#EXT-(?:X-[A-Z0-9-]+|INF)\s*[:]/i.test(value))return null;
      value="#EXTM3U\n"+value;
    }
    if(!validHls(value))return null;
    var lines=value.split(/\r?\n/);
    for(var i=0;i<lines.length;i++){
      var line=String(lines[i]||"");
      if(line.charAt(0)==="#"){
        lines[i]=line.replace(/URI=(["'])([^"']+)\1/gi,function(_all,quote,uri){return "URI="+quote+absoluteMediaUri(uri,baseUrl)+quote});
      }else if(line.trim()){
        lines[i]=absoluteMediaUri(line.trim(),baseUrl);
      }
    }
    return {text:lines.join("\n"),repaired:!hadHeader};
  }
  /* NUVIO_STREAM_QUALITY_RECOVERY_V2 */
  function meaningfulQuality(value){return !/^(?:|unknown|inconnue?|n\/?a|null|undefined|none|-+)$/i.test(String(value==null?"":value).trim())}
  function qualityFromHeight(height,width){var h=Number(height||0),w=Number(width||0);if(h>=4000||w>=7600)return"4320p";if(h>=2000||w>=3600)return"2160p";if(h>=1350)return"1440p";if(h>=900||w>=1800)return"1080p";if(h>=650||w>=1150)return"720p";if(h>=550)return"576p";if(h>=450||w>=800)return"480p";if(h>=330||w>=600)return"360p";if(h>=220||w>=400)return"240p";return""}

function _mhU16(b,i){return (b[i]<<8)|b[i+1]}
function _mhU32(b,i){return ((b[i]<<24)|(b[i+1]<<16)|(b[i+2]<<8)|b[i+3])>>>0}
function _mhRbsp(src){
  var out=[];
  for(var i=0;i<src.length;i++){
    if(i+2<src.length&&src[i]===0&&src[i+1]===0&&src[i+2]===3){out.push(0,0);i+=2}
    else out.push(src[i]);
  }
  return out;
}
function _mhBits(arr){
  var pos=0;
  return {
    u:function(n){
      var v=0;
      for(var i=0;i<n;i++){
        var byte=arr[pos>>3];
        var bit=byte==null?0:(byte>>(7-(pos&7)))&1;
        v=(v<<1)|bit;pos++;
      }
      return v>>>0;
    },
    ue:function(){
      var z=0;
      while(this.u(1)===0&&z<32)z++;
      if(z===0)return 0;
      if(z>=32)return 0;
      return ((1<<z)-1)+this.u(z);
    },
    se:function(){var v=this.ue();return (v&1)?-((v+1)>>1):(v>>1)},
    skip:function(n){pos+=n}
  };
}
function _mhH264Height(nal){
  try{
    var rb=_mhBits(_mhRbsp(nal));
    var profile=rb.u(8);rb.u(8);rb.u(8);rb.ue();
    var chroma=1;
    var high=[100,110,122,244,44,83,86,118,128,138,139,134,135];
    if(high.indexOf(profile)>=0){
      chroma=rb.ue();
      if(chroma===3)rb.u(1);
      rb.ue();rb.ue();rb.u(1);
      if(rb.u(1)){
        var cnt=chroma!==3?8:12;
        for(var i=0;i<cnt;i++){
          if(rb.u(1)){
            var last=8,next=8,sz=(i<6?16:64);
            for(var j=0;j<sz;j++){
              if(next!==0)next=(last+rb.se()+256)%256;
              last=next!==0?next:last;
            }
          }
        }
      }
    }
    rb.ue();
    var poc=rb.ue();
    if(poc===0)rb.ue();
    else if(poc===1){
      rb.u(1);rb.se();rb.se();
      var n=rb.ue();
      for(var k=0;k<n;k++)rb.se();
    }
    rb.ue();rb.u(1);
    var wMbs=rb.ue()+1,hMap=rb.ue()+1;
    var frameMbsOnly=rb.u(1);
    if(!frameMbsOnly)rb.u(1);
    rb.u(1);
    var cropL=0,cropR=0,cropT=0,cropB=0;
    if(rb.u(1)){cropL=rb.ue();cropR=rb.ue();cropT=rb.ue();cropB=rb.ue()}
    var subW=chroma===3?1:(chroma===0?1:2);
    var subH=chroma===1?2:(chroma===3?1:2);
    var width=wMbs*16-(cropL+cropR)*subW;
    var height=(2-frameMbsOnly)*hMap*16-(cropT+cropB)*subH;
    if(width>0&&height>0)return {width:width,height:height};
  }catch(_e){}
  return null;
}
function _mhHevcHeight(nal){
  try{
    var rb=_mhBits(_mhRbsp(nal));
    rb.u(4);
    var maxSub=rb.u(3);
    rb.u(1);
    rb.u(2);rb.u(1);rb.u(5);rb.u(32);rb.u(4);rb.u(44);rb.u(8);
    var prof=[],lvl=[];
    for(var i=0;i<maxSub;i++){prof.push(rb.u(1));lvl.push(rb.u(1))}
    if(maxSub>0)for(var j=maxSub;j<8;j++)rb.u(2);
    for(var k=0;k<maxSub;k++){
      if(prof[k])rb.skip(88);
      if(lvl[k])rb.u(8);
    }
    rb.ue();
    var chroma=rb.ue();
    if(chroma===3)rb.u(1);
    var width=rb.ue(),height=rb.ue();
    var cropL=0,cropR=0,cropT=0,cropB=0;
    if(rb.u(1)){cropL=rb.ue();cropR=rb.ue();cropT=rb.ue();cropB=rb.ue()}
    var subW=chroma===3?1:(chroma===2?2:2);
    var subH=chroma===1?2:(chroma===3?1:2);
    width-=cropL*subW+cropR*subW;
    height-=cropT*subH+cropB*subH;
    if(width>0&&height>0)return {width:width,height:height};
  }catch(_e){}
  return null;
}
function _mhMp4Height(b){
  try{
    function boxes(start,end,depth){
      var out=[],p=start;
      while(p+8<=end&&out.length<256){
        var size=_mhU32(b,p),type=String.fromCharCode(b[p+4],b[p+5],b[p+6],b[p+7]),hdr=8;
        if(size===1){size=_mhU32(b,p+8)*4294967296+_mhU32(b,p+12);hdr=16}
        else if(size===0)size=end-p;
        if(size<8)break;
        if(p+size>end){out.push({type:type,payload:p+hdr,end:end});break}
        out.push({type:type,payload:p+hdr,end:p+size});
        p+=size;
        if(depth>4)break;
      }
      return out;
    }
    var moov=null,top=boxes(0,b.length,0);
    for(var m=0;m<top.length;m++)if(top[m].type==="moov"){moov=top[m];break}
    if(!moov)return null;
    var traks=boxes(moov.payload,moov.end,1);
    for(var ti=0;ti<traks.length;ti++){
      if(traks[ti].type!=="trak")continue;
      var kids=boxes(traks[ti].payload,traks[ti].end,2);
      for(var ki=0;ki<kids.length;ki++){
        if(kids[ki].type!=="tkhd")continue;
        var ver=b[kids[ki].payload];
        var off=kids[ki].payload+4+(ver===1?16:8)+4+4+(ver===1?8:4)+8+2+2+2+2+36;
        if(off+8<=kids[ki].end){
          var w=_mhU32(b,off)>>>16,h=_mhU32(b,off+4)>>>16;
          if(w>0&&h>0)return {width:w,height:h,source:"mp4"};
        }
      }
    }
  }catch(_e){}
  return null;
}
function probeMediaDimensions(bytes){
  if(!bytes||!bytes.length)return {width:0,height:0,source:"",video:false,image:false};
  var b=bytes instanceof Uint8Array?bytes:new Uint8Array(bytes);
  if(b.length>=3&&b[0]===0xff&&b[1]===0xd8&&b[2]===0xff)return {width:0,height:0,source:"jpeg",video:false,image:true};
  if(b.length>=8&&b[0]===0x89&&b[1]===0x50&&b[2]===0x4e&&b[3]===0x47)return {width:0,height:0,source:"png",video:false,image:true};
  if(b.length>=6&&b[0]===0x47&&b[1]===0x49&&b[2]===0x46)return {width:0,height:0,source:"gif",video:false,image:true};
  var tsStart=-1;
  for(var i=0;i<Math.min(b.length,2048);i++){
    if(b[i]===0x47&&(i+188>=b.length||b[i+188]===0x47)){tsStart=i;break}
  }
  if(tsStart>=0){
    var pmtPid=-1,videoPid=-1,streamType=0;
    for(var off=tsStart;off+188<=b.length;off+=188){
      if(b[off]!==0x47)continue;
      var pusi=(b[off+1]&0x40)!==0,pid=((b[off+1]&0x1f)<<8)|b[off+2],afc=(b[off+3]>>4)&3;
      var p=off+4;
      if(afc===2)continue;
      if(afc===3){var al=b[p];p+=1+al}
      if(p>=off+188||!pusi)continue;
      if(pid===0&&pmtPid<0){
        var ptr=b[p],q0=p+1+ptr;
        if(q0+8<off+188&&b[q0]===0){
          var len=_mhU16(b,q0+1)&0xfff;
          for(var r=q0+8;r+4<=q0+3+len&&r<off+188;r+=4){
            var prog=_mhU16(b,r),mp=_mhU16(b,r+2)&0x1fff;
            if(prog!==0&&mp>0&&mp<0x1fff){pmtPid=mp;break}
          }
        }
      }
      if(pid===pmtPid&&pmtPid>=0){
        var ptr2=b[p],q=p+1+ptr2;
        if(q+12<off+188&&b[q]===2){
          var secLen=_mhU16(b,q+1)&0xfff,infoLen=_mhU16(b,q+10)&0xfff;
          var rr=q+12+infoLen,end=Math.min(q+3+secLen,off+188);
          while(rr+5<=end){
            var st=b[rr],epid=_mhU16(b,rr+1)&0x1fff,esLen=_mhU16(b,rr+3)&0xfff;
            if(st===0x1b||st===0x24||st===0x02){videoPid=epid;streamType=st;break}
            rr+=5+esLen;
          }
        }
      }
    }
    if(videoPid>=0){
      var es=[];
      for(var off2=tsStart;off2+188<=b.length&&es.length<900000;off2+=188){
        if(b[off2]!==0x47)continue;
        var pusi2=(b[off2+1]&0x40)!==0,pid2=((b[off2+1]&0x1f)<<8)|b[off2+2],afc2=(b[off2+3]>>4)&3;
        if(pid2!==videoPid||afc2===2)continue;
        var p2=off2+4;
        if(afc2===3){var al2=b[p2];p2+=1+al2}
        if(p2>=off2+188)continue;
        if(pusi2&&p2+9<=off2+188&&b[p2]===0&&b[p2+1]===0&&b[p2+2]===1){
          var hdrLen=b[p2+8];p2+=9+hdrLen;
        }
        if(p2>=off2+188)continue;
        for(var ei=p2;ei<off2+188;ei++)es.push(b[ei]);
      }
      var esb=new Uint8Array(es),idx=0;
      while(idx+4<esb.length){
        if(esb[idx]===0&&esb[idx+1]===0&&esb[idx+2]===1){
          var j=idx+3,k=j+1;
          while(k+3<esb.length&&!(esb[k]===0&&esb[k+1]===0&&(esb[k+2]===1||(esb[k+2]===0&&esb[k+3]===1))))k++;
          var endN=k;
          while(endN>j&&esb[endN-1]===0)endN--;
          var dims=null;
          if(streamType===0x1b&&(esb[j]&0x1f)===7)dims=_mhH264Height(esb.subarray(j+1,endN));
          else if(streamType===0x24&&((esb[j]>>1)&0x3f)===33)dims=_mhHevcHeight(esb.subarray(j+2,endN));
          if(dims&&dims.width>0&&dims.height>0)return {width:dims.width,height:dims.height,source:streamType===0x1b?"ts-h264":"ts-hevc",video:true,image:false,ts:true};
          idx=k;
        }else idx++;
      }
    }
    return {width:0,height:0,source:"ts",video:true,image:false,ts:true};
  }
  if(b.length>=12){
    var brand=String.fromCharCode(b[4],b[5],b[6],b[7]);
    if(brand==="ftyp"||brand==="styp"||brand==="moov"){
      var mp4=_mhMp4Height(b);
      return {width:mp4&&mp4.width||0,height:mp4&&mp4.height||0,source:mp4?mp4.source:"mp4",video:true,image:false};
    }
  }
  if(b.length>=4&&(b[0]===0x1a&&b[1]===0x45&&b[2]===0xdf&&b[3]===0xa3))return {width:0,height:0,source:"webm",video:true,image:false};
  if(b.length>=4&&(b[0]===0x49&&b[1]===0x44&&b[2]===0x33))return {width:0,height:0,source:"id3",video:false,image:false};
  return {width:0,height:0,source:"",video:false,image:false};
}
function mediaQualityFromHeight(height){
  var h=Number(height||0);
  if(h>=4000)return "4320p";
  if(h>=2000)return "2160p";
  if(h>=1350)return "1440p";
  if(h>=900)return "1080p";
  if(h>=650)return "720p";
  if(h>=550)return "576p";
  if(h>=450)return "480p";
  if(h>=330)return "360p";
  if(h>=220)return "240p";
  return "";
}

  function hlsResolutions(text){
    var out={},arr=[],re=/RESOLUTION\s*=\s*(\d{2,5})\s*[xX]\s*(\d{2,5})/gi,m;
    while((m=re.exec(String(text||"")))!==null){var h=Number(m[2])||0;if(h&&!out[h]){out[h]=1;arr.push(h)}}
    return arr;
  }
  function hlsDimensions(text){
    var out=[],seen={},re=/RESOLUTION\s*=\s*(\d{2,5})\s*[xX]\s*(\d{2,5})/gi,m;
    while((m=re.exec(String(text||"")))!==null){var w=Number(m[1])||0,h=Number(m[2])||0,key=w+"x"+h;if(h&&!seen[key]){seen[key]=1;out.push({width:w,height:h})}}
    return out;
  }
  function dashDimensions(text){
    var best=null,re=/<Representation\b[^>]*>/gi,m;
    while((m=re.exec(String(text||"")))!==null){
      var tag=m[0],w=/\bwidth\s*=\s*["']?(\d{2,5})/i.exec(tag),h=/\bheight\s*=\s*["']?(\d{2,5})/i.exec(tag);
      var ww=w?Number(w[1])||0:0,hh=h?Number(h[1])||0:0;if(hh<=0)continue;
      var q=qualityFromHeight(hh,ww),rank=parseInt(q,10)||0,brank=best?parseInt(best.q,10)||0:-1;
      if(!best||rank>brank)best={width:ww,height:hh,q:q};
    }
    return best;
  }
  function qualityFromHls(text,url){
    var hs=hlsDimensions(text);
    if(hs.length>1)return"Adaptive";
    if(hs.length===1)return qualityFromHeight(hs[0].height,hs[0].width);
    if(/#EXT-X-STREAM-INF\s*:/i.test(String(text||"")))return"Adaptive";
    return"";
  }
  function recoverQuality(stream,text,url){
    if(!stream||typeof stream!=="object")return;
    var hs=hlsDimensions(text),q=qualityFromHls(text,url);
    if(hs.length>1||q==="Adaptive"){stream.quality="Adaptive";stream.adaptive=true;stream.qualityMeasured=true;return}
    if(q){stream.quality=q;return}
    if(!meaningfulQuality(stream.quality))try{delete stream.quality}catch(_e){}
  }
  function hlsPlayableUrl(raw){
    var u=String(raw||"");if(!u)return u;
    try{
      var x=new URL(u),p=x.pathname;
      if(!/(?:^|\.)goodstream\.cc$/i.test(x.hostname))return u;
      if(!/^\/(?:streamsvr|pl)\//i.test(p))return u;
      if(/\.[a-z0-9]{2,5}$/i.test(p))return u;
      x.pathname=p.replace(/\/+$/,"")+".m3u8";
      return x.toString();
    }catch(_e){return u}
  }
  async function fetchWithBudget(url,headers,limit,textMode,timeoutMs){
    if(typeof g.fetch!=="function")return null;
    var controller=typeof AbortController!=="undefined"?new AbortController():null;
    var timer=controller?setTimeout(function(){try{controller.abort()}catch(_e){}},timeoutMs||3500):null;
    try{
      var requestHeaders=Object.assign({},headers||{});
      if(!textMode)requestHeaders.Range="bytes=0-"+String(Math.max(1,limit)-1);
      var response=await g.fetch(url,{method:"GET",headers:requestHeaders,redirect:"follow",signal:controller?controller.signal:void 0});
      if(!response||!response.ok)return null;
      var contentType=String(response.headers&&response.headers.get?response.headers.get("content-type")||"":"").toLowerCase();
      var finalUrl=String(response.url||url||"");
      if(textMode){
        if(typeof response.text!=="function")return null;
        var text=String(await response.text()||"");
        if(!/^#EXTM3U/m.test(text))return null;
        return{text:text,url:finalUrl,contentType:contentType};
      }
      var bytes=null;
      if(typeof response.arrayBuffer==="function"){
        var raw=new Uint8Array(await response.arrayBuffer());
        bytes=raw.length>limit?raw.slice(0,limit):raw;
      }else if(typeof response.text==="function"){
        var value=String(await response.text()||""),n=Math.min(value.length,limit);
        bytes=new Uint8Array(n);for(var i=0;i<n;i++)bytes[i]=value.charCodeAt(i)&255;
      }
      return{bytes:bytes,url:finalUrl,contentType:contentType,image:false};
    }catch(_e){return null}
    finally{if(timer)clearTimeout(timer);try{if(controller)controller.abort()}catch(_e){}}
  }
  function firstHlsSegment(text,baseUrl){
    var lines=String(text||"").split(/\r?\n/);
    for(var i=0;i<lines.length;i++){var line=String(lines[i]||"").trim();if(line&&line.charAt(0)!=="#")return absoluteMediaUri(line,baseUrl)}
    return"";
  }
  function hlsVariants(text,baseUrl){
    var lines=String(text||"").split(/\r?\n/),out=[],pending=null;
    for(var i=0;i<lines.length;i++){
      var line=String(lines[i]||"").trim();
      if(/^#EXT-X-STREAM-INF\s*:/i.test(line)){var m=/RESOLUTION\s*=\s*(\d{2,5})\s*[xX]\s*(\d{2,5})/i.exec(line),bm=/AVERAGE-BANDWIDTH\s*=\s*(\d+)/i.exec(line)||/BANDWIDTH\s*=\s*(\d+)/i.exec(line);pending={width:m?Number(m[1])||0:0,height:m?Number(m[2])||0:0,bandwidth:bm?Number(bm[1])||0:0};continue}
      if(!line||line.charAt(0)==="#"||!pending)continue;
      out.push({url:absoluteMediaUri(line,baseUrl),width:pending.width,height:pending.height,bandwidth:pending.bandwidth});pending=null;
    }
    out.sort(function(a,b){var aq=parseInt(qualityFromHeight(a.height,a.width),10)||0,bq=parseInt(qualityFromHeight(b.height,b.width),10)||0;return (bq-aq)||((b.bandwidth||0)-(a.bandwidth||0))});return out;
  }
  function shortPlaylistPlaceholder(text){
    var value=String(text||"").replace(/^[\s\uFEFF]+/,"");
    if(!/^#EXTM3U/i.test(value))return false;
    var durations=[],re=/#EXTINF\s*:\s*([0-9]+(?:\.[0-9]+)?)/gi,m,total=0;
    while((m=re.exec(value))!==null){var n=Number(m[1]);if(Number.isFinite(n)&&n>0){durations.push(n);total+=n}}
    if(!durations.length)return false;
    var finite=/#EXT-X-ENDLIST(?:\s|$)/i.test(value)||/#EXT-X-PLAYLIST-TYPE\s*:\s*VOD\b/i.test(value);
    var configured=Number(config.minVodDurationSeconds),minimum=Number.isFinite(configured)&&configured>=0?configured:60;
    if(minimum<=0)return false;
    if(finite)return total>0&&total<minimum;
    if(/#EXT-X-(?:PROGRAM-DATE-TIME|SERVER-CONTROL|PART|SKIP)\s*:/i.test(value))return false;
    return durations.length<=3&&total>0&&total<Math.min(minimum,30);
  }
  async function hlsKeyProof(text,baseUrl,headers){
    var lines=String(text||"").match(/#EXT-X-KEY\s*:[^\r\n]*/gi)||[],proved=0;
    for(var i=0;i<lines.length;i++){
      var line=lines[i],mm=line.match(/METHOD\s*=\s*([^,\s]+)/i),method=String(mm&&mm[1]||"").trim().toUpperCase();
      if(!method||method==="NONE")continue;
      var um=line.match(/URI\s*=\s*"([^"]+)"|URI\s*=\s*'([^']+)'|URI\s*=\s*([^,\s]+)/i),raw=String(um&&(um[1]||um[2]||um[3])||"").trim();
      if(!raw||/^skd:/i.test(raw))return"invalid";
      var keyUrl=absoluteMediaUri(raw,baseUrl);if(!/^https?:\/\//i.test(keyUrl))return"invalid";
      if(typeof g.fetch!=="function")return"unknown";
      var controller=typeof AbortController!=="undefined"?new AbortController():null,timer=controller?setTimeout(function(){try{controller.abort()}catch(_e){}},3000):null;
      try{
        var keyHeaders=Object.assign({},headers||{});keyHeaders.Range="bytes=0-255";
        var response=await g.fetch(keyUrl,{method:"GET",headers:keyHeaders,redirect:"follow",signal:controller?controller.signal:void 0});
        if(!response)return"unknown";
        if(!response.ok)return"invalid";
        var ct=String(response.headers&&response.headers.get?response.headers.get("content-type")||"":"").toLowerCase();
        if(/text\/html|application\/(?:json|xml)/i.test(ct))return"invalid";
        var bytes=null;
        if(typeof response.arrayBuffer==="function")bytes=new Uint8Array(await response.arrayBuffer());
        else if(typeof response.text==="function")bytes=new TextEncoder().encode(String(await response.text()||""));
        if(!bytes||!bytes.length)return"invalid";
        var head="";try{head=new TextDecoder("utf-8").decode(bytes.slice(0,48))}catch(_e){}
        if(/^\s*(?:<!doctype|<html|\{|\[)/i.test(head))return"invalid";
        proved++;
      }catch(_e){return"unknown"}
      finally{if(timer)clearTimeout(timer);try{if(controller)controller.abort()}catch(_e){}}
    }
    return proved?"valid":"none";
  }
  async function measureMediaPlaylist(stream,text,baseUrl,headers){
    if(shortPlaylistPlaceholder(text))return false;
    var keyState=await hlsKeyProof(text,baseUrl,headers);if(keyState==="invalid")return false;
    if(!/#EXTINF\s*:|#EXT-X-PART\s*:|#EXT-X-MAP\s*:/i.test(String(text||"")))return true;
    var dim={width:0,height:0},sawImage=false;
    function applyDim(d){
      if(!d)return false;
      if(d.image&&!d.video){sawImage=true;return false}
      if(Number(d.height)>0){
        dim=d;stream.height=Number(d.height);stream.measuredHeight=Number(d.height);
        if(Number(d.width)>0){stream.width=Number(d.width);stream.measuredWidth=Number(d.width);stream.resolution=Number(d.width)+"x"+Number(d.height)}
        stream.qualityMeasured=true;
        if(!stream.adaptive){var mq=qualityFromHeight(Number(d.height),Number(d.width));if(mq)stream.quality=mq}
        return true;
      }
      return false;
    }
    var mapRe=/#EXT-X-MAP\s*:[^\r\n]*/gi,mapLine,initUrl="";
    while((mapLine=mapRe.exec(String(text||"")))!==null){
      var um=mapLine[0].match(/URI\s*=\s*"([^"]+)"|URI\s*=\s*'([^']+)'|URI\s*=\s*([^,\s]+)/i);
      if(um&&(um[1]||um[2]||um[3])){initUrl=absoluteMediaUri(um[1]||um[2]||um[3],baseUrl);break}
    }
    if(initUrl){
      var initGot=await fetchWithBudget(initUrl,headers,65536,false,3500);
      if(initGot&&initGot.bytes&&initGot.bytes.length)applyDim(probeMediaDimensions(initGot.bytes));
    }
    if(!(Number(dim.height)>0)){
      var segment=firstHlsSegment(text,baseUrl);
      if(segment){
        var got=await fetchWithBudget(segment,headers,65536,false,3500);
        if(got){
          if(!got.bytes||!got.bytes.length){if(/^image\//i.test(String(got.contentType||"")))sawImage=true}
          else applyDim(probeMediaDimensions(got.bytes));
        }
      }
    }
    if(Number(dim.height)>0)return true;
    if(sawImage)return false;
    return true;
  }
  async function measureHlsPlaylist(stream,text,baseUrl,headers){
    var variants=hlsVariants(text,baseUrl),externalAudio=false,mediaRe=/#EXT-X-MEDIA\s*:[^\r\n]*/gi,mediaLine;
    while((mediaLine=mediaRe.exec(String(text||"")))!==null){if(/\bTYPE\s*=\s*["']?AUDIO["']?(?:\s*,|$)/i.test(mediaLine[0])&&/\bURI\s*=\s*["'][^"']+/i.test(mediaLine[0]))externalAudio=true}
    var audioGroup=/^#EXT-X-MEDIA\s*:[^\n]*TYPE\s*=\s*AUDIO/im.test(String(text||"")),adaptive=variants.length>1||audioGroup;
    if(variants.length){
      var resolutions=[],qualities=[],matrix=[],best=null,seenQ={},seenR={};
      for(var vi=0;vi<variants.length;vi++){
        var v=variants[vi];if(!v||!v.url)continue;
        var vq=qualityFromHeight(v.height,v.width),vres=v.width&&v.height?v.width+"x"+v.height:"",vrank=parseInt(vq,10)||0,brank=best?parseInt(best.q,10)||0:-1;
        if(vq&&!seenQ[vq]){seenQ[vq]=1;qualities.push(vq)}
        if(vres&&!seenR[vres]){seenR[vres]=1;resolutions.push(vres)}
        matrix.push({url:v.url,quality:vq,resolution:vres,width:v.width||0,height:v.height||0,bandwidth:v.bandwidth||0});
        if(!best||vrank>brank||(vrank===brank&&(v.bandwidth||0)>(best.bandwidth||0)))best={q:vq,res:vres,width:v.width||0,height:v.height||0,bandwidth:v.bandwidth||0};
      }
      stream.hlsMasterVariantCount=variants.length;stream.hlsMasterQualities=qualities;stream.hlsMasterResolutions=resolutions;stream.hlsMasterVariantMatrix=matrix;stream.hlsMasterExternalAudio=externalAudio;
      if(best){if(best.q)stream.hlsMasterMaxQuality=best.q;if(best.res)stream.hlsMasterMaxResolution=best.res;if(best.bandwidth)stream.hlsMasterMaxBandwidth=best.bandwidth}
      stream.adaptive=adaptive;
      if(adaptive){stream.quality="Adaptive";stream.qualityMeasured=true}
      var chosen=variants[0];if(!chosen||!chosen.url)return true;
      var sub=await fetchWithBudget(chosen.url,headers,32768,true,3500);
      if(!sub)return true;
      var subOk=await measureMediaPlaylist(stream,sub.text,sub.url,headers);
      if(subOk===false)return false;
      if(adaptive){stream.quality="Adaptive";stream.adaptive=true;stream.qualityMeasured=true}
      else{
        var q=Number(stream.measuredHeight)>0?qualityFromHeight(stream.measuredHeight,stream.measuredWidth||(best&&best.width)):qualityFromHeight(chosen.height,chosen.width);
        if(q){stream.quality=q;stream.qualityMeasured=Number(stream.measuredHeight)>0}
      }
      return true;
    }
    var mediaOk=await measureMediaPlaylist(stream,text,baseUrl,headers);
    if(mediaOk===false)return false;
    if(adaptive){stream.quality="Adaptive";stream.adaptive=true;stream.qualityMeasured=true}
    return true;
  }
  function repairedHlsUrl(text){
    return "data:application/vnd.apple.mpegurl;charset=utf-8,"+encodeURIComponent(String(text||""));
  }
  function looksHtml(text,contentType){
    return /text\/html|application\/xhtml\+xml/i.test(String(contentType||""))||/^\s*(?:<!doctype|<html|<head|<body)/i.test(String(text||""));
  }
  function looksJson(text,contentType){
    return /application\/(?:json|[^;]+\+json)/i.test(String(contentType||""))||/^\s*[\[{]/.test(String(text||""));
  }
  function mediaCandidatesFromPayload(text,baseUrl){
    var value=String(text||"").replace(/\\\//g,"/").replace(/&amp;/gi,"&").replace(/\\u0026/gi,"&"),rows=[],seen=Object.create(null);
    function push(raw,allowOpaque){
      var candidate=String(raw||"").trim().replace(/^['"]|['"]$/g,"");
      if(!candidate||candidate.length>4096)return;
      candidate=absoluteMediaUri(candidate,baseUrl);
      if(!candidate||candidate===baseUrl||blocked(candidate)||seen[candidate])return;
      var path="";try{path=new URL(candidate).pathname.toLowerCase()}catch(_e){}
      var embedLike=/\/(?:embed|e|player|watch)(?:[-/]|$)/i.test(path);
      if(!allowOpaque&&!directExtension(candidate)&&!embedLike)return;
      seen[candidate]=1;rows.push({url:candidate,direct:isDirect(null,candidate)?0:1});
    }
    var match,re=/<(?:video|source|iframe)\b[^>]*?\b(?:src|data-src)\s*=\s*["']([^"']+)["']/gi;
    while((match=re.exec(value))!==null)push(match[1],true);
    re=/(?:["']?(?:file|src|source|url)["']?\s*[:=]\s*)["']([^"']+)["']/gi;
    while((match=re.exec(value))!==null)push(match[1],true);
    re=/https?:\/\/[^\s"'<>\\]+/gi;
    while((match=re.exec(value))!==null)push(match[0],false);
    rows.sort(function(a,b){return a.direct-b.direct});
    return rows.slice(0,16).map(function(row){return row.url});
  }
  /* NUVIO_STREAM_OUTPUT_HLS_MASTER_PREFERENCE_V11 */
  function validHls(text){
    var value=String(text||"").replace(/^(?:\uFEFF|\u00EF\u00BB\u00BF)/,"").trimStart();
    if(value.indexOf("#EXTM3U")!==0)return false;
    var lines=value.split(/\r?\n/),hasVariantTag=false,hasVariantUri=false;
    for(var i=0;i<lines.length;i++){
      if(!/^#EXT-X-STREAM-INF\s*:/i.test(lines[i].trim()))continue;
      hasVariantTag=true;
      for(var j=i+1;j<lines.length;j++){
        var child=String(lines[j]||"").trim();
        if(!child)continue;
        if(child.charAt(0)==="#")continue;
        hasVariantUri=true;break;
      }
      if(hasVariantUri)break;
    }
    if(hasVariantTag&&!hasVariantUri)return false;
    var hasMedia=/#EXTINF\s*:/i.test(value)||/#EXT-X-PART\s*:/i.test(value)||/#EXT-X-MAP\s*:/i.test(value);
    if(!hasMedia&&!hasVariantUri)return false;
    var isVod=/#EXT-X-ENDLIST(?:\r?\n|$)/i.test(value);
    var durations=[],match,re=/#EXTINF:([0-9]+(?:\.[0-9]+)?)/gi;
    while((match=re.exec(value))!==null)durations.push(Number(match[1])||0);
    if(isVod&&durations.length&&config.minVodDurationSeconds>0){
      var total=durations.reduce(function(sum,item){return sum+item},0);
      if(total<config.minVodDurationSeconds)return false;
    }
    return true;
  }
  function validDash(text){
    var value=String(text||"").trimStart();
    return /<MPD[\s>]/i.test(value)&&/<(?:Representation|AdaptationSet)\b/i.test(value);
  }
  function dispositionMedia(value){
    return /filename\*?=(?:UTF-8''|["']?)[^;\r\n]*\.(?:m3u8?|mpd|mp4|m4v|mov|mkv|webm|mpeg|mpg|ogv)(?:["';\r\n]|$)/i.test(String(value||""));
  }
  function isEbml(bytes){return bytes.length>=4&&bytes[0]===0x1a&&bytes[1]===0x45&&bytes[2]===0xdf&&bytes[3]===0xa3}
  function u32(bytes,o){if(!bytes||o<0||o+4>bytes.length)return null;return bytes[o]*16777216+bytes[o+1]*65536+bytes[o+2]*256+bytes[o+3]}
  function u64(bytes,o){var hi=u32(bytes,o),lo=u32(bytes,o+4);if(hi==null||lo==null)return null;var v=hi*4294967296+lo;return Number.isSafeInteger(v)?v:null}
  function mp4DurationSeconds(bytes){if(!bytes||bytes.length<40)return null;for(var i=4;i+36<=bytes.length;i++){if(bytes[i]!==0x6d||bytes[i+1]!==0x76||bytes[i+2]!==0x68||bytes[i+3]!==0x64)continue;var start=i-4,size=u32(bytes,start);if(!size||size<32)continue;var version=bytes[start+8],timescale=null,duration=null;if(version===0&&start+28<=bytes.length){timescale=u32(bytes,start+20);duration=u32(bytes,start+24)}else if(version===1&&start+40<=bytes.length){timescale=u32(bytes,start+28);duration=u64(bytes,start+32)}if(timescale&&duration){var sec=duration/timescale;if(Number.isFinite(sec)&&sec>=1&&sec<=1209600)return sec}}return null}
  async function probeResolved(stream,url,depth,referer){
    if(providerDeadlineExpired())return null;
    if(typeof g.fetch!=="function")return true;
    var controller=typeof AbortController!=="undefined"?new AbortController():{signal:void 0,abort:function(){}};
    var timer=setTimeout(function(){try{controller.abort()}catch(_e){}},config.timeoutMs);
    try{
      var response=await g.fetch(url,{method:"GET",headers:headersFor(stream,referer),redirect:"follow",signal:controller.signal});
      var finalUrl=response&&response.url?String(response.url):url;
      if(!response)return null;
      if(blocked(finalUrl))return false;
      if(!response.ok){
        var status=Number(response.status||0);
        if(status===403||status===404||status===410)return false;
        return null;
      }
      var contentType=String(response.headers&&response.headers.get?response.headers.get("content-type")||"":"").toLowerCase();
      var disposition=String(response.headers&&response.headers.get?response.headers.get("content-disposition")||"":"");
      var bytes=await prefixBytes(response,controller),text=ascii(bytes);try{if(stream&&typeof stream==="object")stream.__nuvioProbeBytesV1=Number(bytes&&bytes.length||0)||0}catch(_e){}
      if(/(?:\.m3u8?)(?:[?#]|$)/i.test(url)||/(?:\.m3u8?)(?:[?#]|$)/i.test(finalUrl)||/(?:mpegurl|vnd\.apple)/.test(contentType)||/^\s*#EXT(?:M3U|-(?:X-[A-Z0-9-]+|INF)\s*:)/i.test(text)){
        var hls=normalizeHlsText(text,finalUrl);
        if(!hls)return false;
        recoverQuality(stream,hls.text,finalUrl);
        var master=/#EXT-X-STREAM-INF\s*:/i.test(hls.text),audioCount=0,am,reAudio=/#EXT-X-MEDIA\s*:[^\r\n]*TYPE\s*=\s*["']?AUDIO["']?[^\r\n]*/gi;
        while((am=reAudio.exec(hls.text))!==null)audioCount++;
        var masterAudioTracks=[],mediaLineMatch,mediaLineRe=/#EXT-X-MEDIA\s*:[^\r\n]*/gi;
        function hlsAttr(line,key){
          var body=String(line||"").replace(/^#EXT-X-MEDIA\s*:/i,"");
          var re=new RegExp("(?:^|,)\\s*"+key+"\\s*=\\s*(?:\\\"([^\\\"]*)\\\"|'([^']*)'|([^,\\r\\n]+))","i"),m=body.match(re);
          return m?String(m[1]||m[2]||m[3]||"").trim():"";
        }
        while((mediaLineMatch=mediaLineRe.exec(hls.text))!==null){
          var mediaLine=mediaLineMatch[0];
          if(!/\bTYPE\s*=\s*["']?AUDIO["']?(?:\s*,|$)/i.test(mediaLine))continue;
          var trackLanguage=hlsAttr(mediaLine,"LANGUAGE"),trackName=hlsAttr(mediaLine,"NAME"),trackChannels=hlsAttr(mediaLine,"CHANNELS");
          if(!trackLanguage&&!trackName)continue;
          var terminalTrack={};
          if(trackLanguage)terminalTrack.language=trackLanguage;
          if(trackName)terminalTrack.name=trackName;
          if(trackChannels)terminalTrack.channels=trackChannels;
          terminalTrack.source="HLS master";
          masterAudioTracks.push(terminalTrack);
          if(masterAudioTracks.length>=16)break;
        }
        if(master&&masterAudioTracks.length)stream.audioTracks=masterAudioTracks;
        if(depth>0){
          stream.__nuvioHlsMasterV1=master;
          stream.__nuvioHlsMasterAudioCountV1=master?audioCount:0;
        }
        if(depth>0&&referer)try{stream.playerHost=hostOf(referer)}catch(_e){}
        try{stream.terminalHost=hostOf(finalUrl)}catch(_e){}
        var delimited=await measureHlsPlaylist(stream,hls.text,finalUrl,headersFor(stream,referer));
        if(delimited===false)return false;
        if(hls.repaired){
          stream.url=repairedHlsUrl(hls.text);
          if(!stream.type)stream.type="hls";
          if(!stream.mimeType)stream.mimeType="application/vnd.apple.mpegurl";
          stream.isDirect=true;
        }else{
          var playable=hlsPlayableUrl(finalUrl);
          markDirect(stream,playable);
          if(playable!==finalUrl){if(!stream.type)stream.type="hls";if(!stream.mimeType)stream.mimeType="application/vnd.apple.mpegurl";stream.isDirect=true}
        }
        syncPlaybackHeaders(stream);
        return true;
      }
      if(looksHtml(text,contentType)||looksJson(text,contentType)){
        var candidates=mediaCandidatesFromPayload(text,finalUrl);
        if(depth<2&&candidates.length){
          ensurePlaybackHeaders(stream,finalUrl);
          var bestPlayable=null,bestRank=-1,probeLimit=Math.min(candidates.length,16);
          for(var candidateIndex=0;candidateIndex<probeLimit;candidateIndex++){
            var candidateStream=Object.assign({},stream);
            if(stream&&stream.headers&&typeof stream.headers==="object")candidateStream.headers=Object.assign({},stream.headers);
            if(stream&&stream.behaviorHints&&typeof stream.behaviorHints==="object")candidateStream.behaviorHints=Object.assign({},stream.behaviorHints);
            try{candidateStream.playerHost=hostOf(finalUrl)}catch(_e){}
            if(await probeResolved(candidateStream,candidates[candidateIndex],depth+1,finalUrl)){
              try{candidateStream.terminalHost=hostOf(candidateStream.url)}catch(_e){}
              var candidateRank=Number(candidateStream.__nuvioHlsMasterAudioCountV1||0)>1?3:(candidateStream.__nuvioHlsMasterV1?2:1);
              if(candidateRank>bestRank){bestPlayable=candidateStream;bestRank=candidateRank}
              if(candidateRank>=3)break;
            }
          }
          if(bestPlayable){
            Object.keys(bestPlayable).forEach(function(k){stream[k]=bestPlayable[k]});
            try{delete stream.__nuvioHlsMasterV1}catch(_e){}
            try{delete stream.__nuvioHlsMasterAudioCountV1}catch(_e){}
            return true;
          }
        }
        return false;
      }
      var directDim=probeMediaDimensions(bytes);
      if(directDim&&!directDim.image&&Number(directDim.height)>0&&(directDim.video||directDim.ts||Number(directDim.width)>0)){
        stream.height=Number(directDim.height);stream.measuredHeight=Number(directDim.height);stream.qualityMeasured=true;
        if(Number(directDim.width)>0)stream.resolution=Number(directDim.width)+"x"+Number(directDim.height);
        var directQ=qualityFromHeight(Number(directDim.height));if(directQ)stream.quality=directQ;
      }
      if(/(?:\.mpd)(?:[?#]|$)/i.test(url)||/(?:\.mpd)(?:[?#]|$)/i.test(finalUrl)||/application\/dash\+xml/.test(contentType)||/^\s*(?:<\?xml[\s\S]{0,300})?<MPD[\s>]/i.test(text)){
        if(!validDash(text))return false;
        var dashQ=dashDimensions(text);
        if(dashQ&&Number(dashQ.height)>0){
          stream.height=Number(dashQ.height);stream.measuredHeight=Number(dashQ.height);stream.qualityMeasured=true;
          if(Number(dashQ.width)>0){stream.width=Number(dashQ.width);stream.measuredWidth=Number(dashQ.width);stream.resolution=Number(dashQ.width)+"x"+Number(dashQ.height)}
          var dq=qualityFromHeight(Number(dashQ.height),Number(dashQ.width));if(dq)stream.quality=dq;
        }
        markDirect(stream,finalUrl);
        return true;
      }
      var hasFtyp=bytes.length>=8&&ascii(bytes.slice(4,8))==="ftyp";
      if(/(?:\.mp4|\.m4v|\.mov)(?:[?#]|$)/i.test(url)||/(?:\.mp4|\.m4v|\.mov)(?:[?#]|$)/i.test(finalUrl)||/video\/mp4/.test(contentType)||hasFtyp){
        if(!(/video\/mp4/.test(contentType)||hasFtyp||bytes.length>0))return false;
        var mp4Duration=mp4DurationSeconds(bytes);
        if(mp4Duration!=null&&config.minVodDurationSeconds>0&&mp4Duration<config.minVodDurationSeconds)return false;
        markDirect(stream,finalUrl);
        return true;
      }
      if(/(?:video\/(?:webm|x-matroska|mpeg|ogg)|application\/(?:x-matroska|ogg))/.test(contentType)||isEbml(bytes)||dispositionMedia(disposition)){
        if(!bytes.length)return false;
        markDirect(stream,finalUrl);
        return true;
      }
      if(/^video\//.test(contentType)&&bytes.length){
        markDirect(stream,finalUrl);
        return true;
      }
      if(/^text\//i.test(contentType))return false;
      return bytes.length>0;
    }catch(_error){return null}
    finally{clearTimeout(timer);try{controller.abort()}catch(_e){}}
  }
  /* NUVIO_STREAM_OUTPUT_CORRELATED_PLAYER_FALLBACK_V7 */
  function genericAppShellMedia(url){
    try{
      var parsed=new URL(String(url||""));
      var host=String(parsed.hostname||"").toLowerCase();
      var path=String(parsed.pathname||"").toLowerCase().replace(/\/+$/,"");
      if(host==="web.telegram.org"&&(path==="/a/nojs.mp4"||path==="/k/nojs.mp4"))return true;
    }catch(_e){}
    return false;
  }
  function correlatedPlayerFallback(stream,url){
    if(!stream||typeof stream!=="object"||isDirect(stream,url))return false;
    var proof=stream.__nuvioCorrelatedPlayerFallbackV1;
    if(!proof||typeof proof!=="object"||String(proof.url||"")!==String(url||""))return false;
    try{
      var parsed=new URL(String(url||"")),path=String(parsed.pathname||"").toLowerCase();
      if(/\/(?:embed|e|player|watch)(?:[-/]|$)/i.test(path))return true;
      if(/\/(?:shell|video|stream)(?:\.php|[/?#.-]|$)/i.test(path)){
        var keys=[];try{parsed.searchParams.forEach(function(_v,k){keys.push(String(k).toLowerCase())})}catch(_e){}
        return keys.some(function(k){return /^(?:videoid|video|vid|file|embed|player|stream|source)$/.test(k)});
      }
    }catch(_e){}
    return false;
  }
  /* NUVIO_STREAM_OUTPUT_STRICT_PROBE_V8 */
  /* NUVIO_STREAM_OUTPUT_NETWORK_EVIDENCE_V10 */
  function clearPrivateProofs(stream){
    if(stream&&typeof stream==="object"){
      try{delete stream.__nuvioCorrelatedPlayerFallbackV1}catch(_e){}
      try{delete stream.__nuvioCoreMediaProofV1}catch(_e){}
    }
    return stream;
  }
  function concreteStreamQuality(stream){
    try{
      if(!stream||typeof stream!=="object")return false;
      var q=String(stream.quality||"").trim().toLowerCase();
      if(/^(?:4320|2160|1440|1080i?|720|576|480|360|240)p$/.test(q)||q==="4k"||q==="8k")return true;
      if(stream.qualityMeasured===true&&Number(stream.measuredHeight)>0)return true;
      if(Array.isArray(stream.hlsMasterQualities)&&stream.hlsMasterQualities.length)return true;
      if(String(stream.hlsMasterMaxResolution||"").trim()||String(stream.hlsMasterMaxQuality||"").trim())return true;
      var w=Number(stream.width||stream.videoWidth||0),h=Number(stream.height||stream.videoHeight||stream.probeHeight||0);
      if(h>=220)return true;
      if(/\d{2,5}\s*[xX×]\s*\d{2,5}/.test(String(stream.resolution||stream.measuredResolution||stream.actualResolution||"")))return true;
      return false;
    }catch(_e){return false}
  }
  /* NUVIO_STREAM_OUTPUT_MULTI_AUDIO_FRONTIER_V12 */
  function coreMediaProof(stream,url){
    var proof=stream&&stream.__nuvioCoreMediaProofV1;
    if(!proof||typeof proof!=="object")return false;
    var kind=String(proof.kind||"").toLowerCase();
    return String(proof.url||"")===String(url||"")&&/^(?:hls|dash|mp4|mkv|webm|mpegts|video)$/.test(kind);
  }
  function clearCoreMediaProof(stream){
    if(stream&&typeof stream==="object")try{delete stream.__nuvioCoreMediaProofV1}catch(_e){}
    return stream;
  }
  async function probe(stream,url){return await probeResolved(stream,url,0,"")}
  function install(container,key){
    if(!container||typeof container[key]!=="function"||container[key].__nuvioSanitized)return false;
    var original=container[key];
    var wrapped=async function(){
      var result=await original.apply(this,arguments);
      var slot=streamSlot(result);
      if(!slot)return [];
      if(!slot.list.length)return result;
      var rows=slot.list,seen=Object.create(null),candidates=[],probeCount=0;
      for(var i=0;i<rows.length;i++){
        var stream=rows[i];syncPlaybackHeaders(stream);var url=urlOf(stream),identity=playbackKey(stream,url);
        if(!url||blocked(url)||!identity||seen[identity])continue;
        seen[identity]=true;
        candidates.push({stream:stream,url:url,rank:rank(stream,url),index:i,identity:identity});
      }
      candidates.sort(function(a,b){return a.rank-b.rank||a.index-b.index});
      for(var c=0;c<candidates.length;c++){
        candidates[c].probe=(config.probeAllUrls||(config.probeDirectMedia&&isDirect(candidates[c].stream,candidates[c].url)))&&probeCount++<config.maxProbes;
      }
      async function checkItem(item){
        if(genericAppShellMedia(item.url))return null;if(correlatedPlayerFallback(item.stream,item.url))return clearPrivateProofs(item.stream);if(coreMediaProof(item.stream,item.url)){if(concreteStreamQuality(item.stream)||!item.probe)return clearPrivateProofs(item.stream);try{await probe(item.stream,item.url)}catch(_e){}return clearPrivateProofs(item.stream);}if(!item.probe)return config.probeAllUrls?null:clearPrivateProofs(item.stream);
        var probeStarted=(typeof Date!=="undefined"&&Date.now)?Date.now():0;
        var verdict=await probe(item.stream,item.url);
        var probeEnded=(typeof Date!=="undefined"&&Date.now)?Date.now():probeStarted;
        if(verdict===true&&item.stream&&typeof item.stream==="object"){
          try{
            var elapsed=Math.max(1,Number(probeEnded-probeStarted)||1);
            var sampleBytes=Math.max(0,Number(item.stream.__nuvioProbeBytesV1||0)||0);
            var sampledUrl=String(item.stream.url||item.url||"");
            var hint=String(item.stream.type||item.stream.format||item.stream.mimeType||item.stream.contentType||"").toLowerCase();
            var manifest=/(?:\.m3u8?|\.mpd)(?:[?#]|$)/i.test(sampledUrl)||/(?:hls|mpegurl|dash)/i.test(hint);
            var sampleMbps=!manifest&&sampleBytes>0?sampleBytes*8/elapsed/1000:null;
            var prior=item.stream.__nuvioStreamNetworkEvidenceV1&&typeof item.stream.__nuvioStreamNetworkEvidenceV1==="object"?item.stream.__nuvioStreamNetworkEvidenceV1:null;
            var evidence={
              success:true,
              latencyMs:elapsed,
              sampleBytes:sampleBytes,
              sampleMbps:sampleMbps,
              sampleConfidence:sampleMbps!=null?0.55:0,
              sampleKind:manifest?"manifest":"direct-media-prefix",
              source:"terminal-media-probe-v10",
              terminalProbeLatencyMs:elapsed
            };
            if(prior&&prior.success===true)evidence=Object.assign({},evidence,prior,{success:true,terminalProbeLatencyMs:elapsed});
            item.stream.__nuvioStreamNetworkEvidenceV1=evidence;
          }catch(_e){}
        }
        try{if(item.stream&&typeof item.stream==="object")delete item.stream.__nuvioProbeBytesV1}catch(_e){}
        return verdict===true?clearPrivateProofs(item.stream):null;
      }
      var checked=[];
      if(nativeHost()){
        // Native bridges are often serialized internally, but a small bounded
        // batch prevents 20+ valid reader/quality variants from being starved
        // behind the historical eight-probe window. Global provider deadline
        // still wins and unverified remainder stays fail-closed.
        var batchSize=4;
        for(var p=0;p<candidates.length;p+=batchSize){
          if(providerDeadlineExpired())break;
          var batch=await Promise.all(candidates.slice(p,p+batchSize).map(checkItem));
          checked.push.apply(checked,batch);
        }
      }else{
        checked=await Promise.all(candidates.map(checkItem));
      }
      return rebuild(result,slot,checked.filter(Boolean));
    };
    wrapped.__nuvioSanitized=true;
    wrapped.__nuvioOriginal=original;
    container[key]=wrapped;
    return true;
  }
  var installed=false;
  try{if(typeof module!=="undefined"&&module.exports)installed=install(module.exports,"getStreams")||installed}catch(_e){}
  try{if(g&&typeof g.getStreams==="function"){
    if(installed&&typeof module!=="undefined"&&module.exports&&module.exports.getStreams)g.getStreams=module.exports.getStreams;
    else install(g,"getStreams");
  }}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,{"blockedHosts":["analytics.google.com","api.themoviedb.org","arm.haglund.dev","cloudflareinsights.com","connect.facebook.net","doubleclick.net","google-analytics.com","googlesyndication.com","googletagmanager.com","graphql.anilist.co","kitsu.io","lodash.com","npms.io","openjsf.org","pagead2.googlesyndication.com","static.cloudflareinsights.com","underscorejs.org","v3-cinemeta.strem.io"],"probeDirectMedia":true,"probeAllUrls":true,"maxProbes":40,"timeoutMs":6500,"minVodDurationSeconds":60,"blockedPathPatterns":["/analytics","/beacon.min.js","/cdn-cgi/rum","/collect","/gtag/js"],"implementationVersion":10});
/* CLOSEFIX:CORE.STREAM_SANITIZER.V6 */
/* STARTFIX:CORE.STREAM_IDENTITY.V1 */
/* FIXDATA:CORE.STREAM_IDENTITY.V1:eyJjYXRhbG9ndWVZZWFyUG9saWN5IjoibW92aWUtb25seSIsImltcGxlbWVudGF0aW9uUmV2aXNpb24iOiJjcm9zcy1jbGllbnQtcGxheWVyLXBhZ2UtaWRlbnRpdHktdjIwLXVybC1wYXRoLWNvbnNpc3RlbmN5LXYyMS1hbGwtY29vcmRpbmF0ZXMiLCJwbGF5ZXJJZGVudGl0eVByb2JlTGltaXQiOjIsInBsYXllcklkZW50aXR5VGltZW91dE1zIjoyNTAwLCJwbGF5ZXJQYWdlSWRlbnRpdHkiOnRydWUsInByb3ZpZGVySWQiOiJzaHV0dGxldHYiLCJ0bWRiUnVudGltZUtleVJlcXVpcmVkIjp0cnVlLCJ0bWRiVGltZW91dE1zIjoxMjAwfQ== */
/* NUVIO_GLOBAL_STREAM_IDENTITY_V1:c6102ffc668e */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).replace(/\\\//g,"/").trim()}
function norm(v){try{return s(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim()}catch(_e){return s(v).toLowerCase()}}
function uniq(values){var out=[],seen={};(values||[]).forEach(function(v){var x=s(v),k=norm(x);if(x&&k&&!seen[k]){seen[k]=1;out.push(x)}});return out}
function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
function req(a){var f=a[0],q=f&&typeof f==="object"&&!Array.isArray(f)?Object.assign({},f):{tmdbId:f,mediaType:a[1],season:a[2],episode:a[3]};var raw=s(q.tmdbId||q.tmdb_id||q.id||f).replace(/^tmdb:/i,"");q.tmdbId=(raw.match(/^\d+/)||[])[0]||"";q.imdbId=s(q.imdbId||q.imdb_id||"").toLowerCase();q.mediaType=s(q.mediaType||q.type||a[1]||"movie").toLowerCase();q.title=s(q.title||q.name||q.label);q.year=Number(q.year||0)||0;q.hasSeason=(q.season!==undefined&&q.season!==null&&s(q.season)!=="")||(a.length>2&&a[2]!==undefined&&a[2]!==null&&s(a[2])!=="");q.season=Number(q.season!==undefined?q.season:(a[2]||0))||0;q.episode=Number(q.episode||a[3]||0)||0;return q}
function episodic(q){return q.mediaType==="tv"||q.mediaType==="series"||q.mediaType==="anime"}
function providerMedia(v){var x=s(v).toLowerCase();return x==="movie"?"movie":((x==="tv"||x==="series"||x==="show"||x==="anime")?"tv":"")}
function catalogueScore(e){
  e=e&&typeof e==="object"?e:{};
  var title=norm(e.title),expected=uniq(e.expectedTitles||[]).map(norm).filter(Boolean),actualMedia=providerMedia(e.actualMedia),expectedMedia=providerMedia(e.expectedMedia),providerId=s(e.providerId),strict=e.strictIdentity===true;
  var movie=expectedMedia==="movie",year=s(e.year).slice(0,4),expectedYear=s(e.expectedYear).slice(0,4);
  if(actualMedia&&expectedMedia&&actualMedia!==expectedMedia)return-1;
  if(e.requireProviderTypeEvidence===true&&(!actualMedia||!expectedMedia))return-1;
  if(strict){
    if(!providerId||!title||!expected.length||expected.indexOf(title)<0)return-1;
    if(movie&&expectedYear){
      if(!/^\d{4}$/.test(year))return-1;
      if(Math.abs(Number(year)-Number(expectedYear))>1)return-1;
    }
    return 120+(movie&&year===expectedYear?20:0);
  }
  if(movie&&year&&expectedYear&&year!==expectedYear)return-1;
  var score=0,primary=expected[0]||"";
  if(title&&expected.indexOf(title)>=0)score+=200;
  else if(title&&primary&&(title.indexOf(primary)>=0||primary.indexOf(title)>=0))score+=90;
  if(title&&primary){primary.split(" ").filter(function(v){return v.length>=3}).forEach(function(token){if(title.indexOf(token)>=0)score+=10})}
  if(movie&&year&&expectedYear&&year===expectedYear)score+=40;
  if(actualMedia&&expectedMedia&&actualMedia===expectedMedia)score+=60;
  if(providerId)score+=15;
  return score;
}
function htmlIdentityOk(e){
  e=e&&typeof e==="object"?e:{};
  if(e.strictIdentity!==true)return true;
  var visible=norm(e.visibleText),expected=uniq(e.expectedTitles||[]).map(norm).filter(Boolean),media=providerMedia(e.mediaType);
  if(!visible||!expected.length||!expected.some(function(title){return visible.indexOf(title)>=0}))return false;
  if(media==="movie"){
    var expectedYear=s(e.expectedYear).slice(0,4),html=s(e.html),years=html.match(/\b(?:19|20)\d{2}\b/g)||[];
    if(expectedYear&&/^\d{4}$/.test(expectedYear)&&years.length&&years.indexOf(expectedYear)<0)return false;
  }
  return true;
}
try{if(g)g.__nuvioIdentityPolicyV1=Object.freeze({catalogueScore:catalogueScore,htmlIdentityOk:htmlIdentityOk,yearPolicy:"movie-only"})}catch(_e){}
function kind(q){return episodic(q)?"tv":"movie"}
function nativeFetchBridge(){try{return !!(g&&typeof g.__native_fetch==="function")}catch(_e){return false}}
function runtimeTmdbKey(){try{return s(g&&g.TMDB_API_KEY)}catch(_e){return""}}
function runtimeTmdbAllowed(){return !!runtimeTmdbKey()}
async function cachedTmdb(q){try{var cache=g&&g.__nuvioTmdbMetadataCacheV1,key=kind(q)+":"+s(q.tmdbId);if(cache&&Object.prototype.hasOwnProperty.call(cache,key)){var value=await cache[key];if(value&&value.state==="ok"&&value.metadata)return value.metadata}}catch(_e){}return null}
function signal(ms){try{if(typeof AbortSignal!=="undefined"&&typeof AbortSignal.timeout==="function")return AbortSignal.timeout(Number(ms||c.tmdbTimeoutMs)||c.tmdbTimeoutMs)}catch(_e){}return null}
async function jsonFetch(url){if(!g||typeof g.fetch!=="function"||!runtimeTmdbAllowed())return null;var nb=nativeFetchBridge(),sig=nb?null:signal(c.tmdbTimeoutMs);if(!nb&&!sig)return null;var init={headers:{Accept:"application/json"}};if(sig)init.signal=sig;try{var r=await g.fetch(url,init);if(!r||!r.ok)return null;return await r.json()}catch(_e){return null}}
/* NUVIO_IDENTITY_SHARED_TMDB_CAPABILITY_V1 */
async function tmdb(q){var titles=uniq([q.title]),episodeTitles=[],year=q.year,imdb=q.imdbId,key=runtimeTmdbKey();if(!/^\d+$/.test(q.tmdbId||""))return{titles:titles,episodeTitles:episodeTitles,year:year,imdbId:imdb};var k=kind(q),base="https://api.themoviedb.org/3/"+k+"/"+encodeURIComponent(q.tmdbId),d=await cachedTmdb(q),shared=false;if(!d){try{var getter=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){shared=true;var result=await getter({tmdbId:q.tmdbId,mediaType:k,tmdbNamespace:k,season:q.season,episode:q.episode});if(result&&result.state==="ok"&&result.metadata)d=result.metadata}}catch(_e){}}if(!d&&!shared&&key)d=await jsonFetch(base+"?api_key="+encodeURIComponent(key)+"&language=fr-FR&append_to_response=external_ids");if(d){var date=s(d.release_date||d.first_air_date);titles=uniq(titles.concat([d.title,d.name,d.original_title,d.original_name]));var cachedEpisodeTitle=s(d.expectedEpisodeTitle||d.episodeTitle||d.episode_title);if(cachedEpisodeTitle)episodeTitles=uniq(episodeTitles.concat([cachedEpisodeTitle]));year=year||Number((date.match(/(?:19|20)\d{2}/)||[])[0]||0)||0;imdb=imdb||s(d.external_ids&&d.external_ids.imdb_id).toLowerCase()}return{titles:titles,episodeTitles:episodeTitles,year:year,imdbId:imdb}}
async function episodeJson(q,language){if(!episodic(q)||!q.hasSeason||q.season<0||q.episode<=0||!/^\d+$/.test(q.tmdbId||""))return null;var cache=null,cacheKey="episode:tv:"+q.tmdbId+":"+q.season+":"+q.episode+":"+language;try{cache=g&&g.__nuvioTmdbMetadataCacheV1;if(cache&&Object.prototype.hasOwnProperty.call(cache,cacheKey))return await cache[cacheKey]}catch(_e){}var key=runtimeTmdbKey();if(!key)return null;var url="https://api.themoviedb.org/3/tv/"+encodeURIComponent(q.tmdbId)+"/season/"+encodeURIComponent(q.season)+"/episode/"+encodeURIComponent(q.episode)+"?api_key="+encodeURIComponent(key)+"&language="+encodeURIComponent(language),pending=jsonFetch(url);try{if(cache)cache[cacheKey]=pending}catch(_e){}var value=await pending;try{if(cache){if(value)cache[cacheKey]=value;else delete cache[cacheKey]}}catch(_e){}return value}
async function ensureEpisodeTitles(q,m){if(!episodic(q)||!q.hasSeason||q.season<0||q.episode<=0||m.__episodeTitlesLoaded)return m;m.__episodeTitlesLoaded=true;var eps=await Promise.all([episodeJson(q,"fr-FR"),episodeJson(q,"en-US")]);eps.forEach(function(ep){if(ep)m.episodeTitles=uniq((m.episodeTitles||[]).concat([ep.name,ep.original_name]))});return m}
function episodeMarkers(v){
  var text=s(v).slice(0,16384),out=[],patterns=[
    /(?:^|[^a-z0-9])s(?:eason|aison)?\s*0*(\d{1,3})\s*[-_. /]*e(?:p(?:isode)?)?\s*0*(\d{1,4})(?=[^a-z0-9]|$)/gi,
    /(?:^|[^a-z0-9])(?:season|saison)\s*0*(\d{1,3})[^\d]{0,12}(?:episode|ep)\s*0*(\d{1,4})(?=[^a-z0-9]|$)/gi,
    /(?:^|[^a-z0-9])0*(\d{1,2})\s*x\s*0*(\d{1,4})(?=[^a-z0-9]|$)/gi
  ];
  for(var i=0;i<patterns.length;i++){var m;while((m=patterns[i].exec(text))!==null&&out.length<128)out.push(m)}
  return out;
}
function episode(v){return episodeMarkers(v)[0]||null}
function episodeCoordinateContradicts(v,q){
  if(!episodic(q)||q.episode<=0)return false;
  return episodeMarkers(v).some(function(m){return(q.hasSeason&&Number(m[1])!==q.season)||Number(m[2])!==q.episode});
}
function explicitQueryEpisodeContradicts(params,q){
  if(!params||!episodic(q)||q.episode<=0)return false;
  var pairs=[{keys:["season","season_number"],expected:q.season,required:q.hasSeason},{keys:["episode","episode_number"],expected:q.episode,required:true}];
  for(var i=0;i<pairs.length;i++){var p=pairs[i];if(!p.required)continue;for(var j=0;j<p.keys.length;j++){var values=typeof params.getAll==="function"?params.getAll(p.keys[j]):[params.get(p.keys[j])];if(values.some(function(v){return v!=null&&/^\d{1,4}$/.test(s(v))&&Number(v)!==p.expected}))return true}}
  return false;
}
function explicitObjectEpisodeContradicts(row,q){
  if(!row||!episodic(q)||q.episode<=0)return false;
  var pairs=[{keys:["season","seasonNumber","season_number","niakvioIdentitySeason"],expected:q.season,required:q.hasSeason},{keys:["episode","episodeNumber","episode_number","niakvioIdentityEpisode"],expected:q.episode,required:true}];
  return pairs.some(function(p){return p.required&&p.keys.some(function(k){var n=observedEpisodeNumber(row,[k]);return n!==null&&n!==p.expected})});
}
function observedEpisodeNumber(obj,keys){if(!obj||typeof obj!=="object")return null;for(var i=0;i<keys.length;i++){var v=obj[keys[i]];if(v==null||!/^\d{1,4}$/.test(s(v)))continue;var n=Number(v);if(Number.isInteger(n))return n}return null}
function structuredEpisodeMismatch(row,q){if(!episodic(q)||q.episode<=0||!row||typeof row!=="object")return false;if(explicitObjectEpisodeContradicts(row,q))return true;var sources=identitySources(row);for(var i=0;i<sources.length;i++){try{var u=new URL(sources[i]),path=u.pathname;try{path=decodeURIComponent(path)}catch(_e){}if(episodeCoordinateContradicts(path,q)||explicitQueryEpisodeContradicts(u.searchParams,q))return true}catch(_e){}}return false}
function standaloneEpisode(v){return/(?:^|[^a-z0-9])(?:episode|ep)[\s._#:-]*0*(\d{1,4})(?:\D|$)/i.exec(s(v))}
function explicitIds(row){var out={tmdbId:"",imdbId:""};var tv=s(row&&(row.tmdbId||row.tmdb_id||row.tmdb||row.niakvioIdentityTmdbId)).replace(/^tmdb:/i,"").split(":")[0];if(/^\d+$/.test(tv))out.tmdbId=tv;var iv=s(row&&(row.imdbId||row.imdb_id||row.imdb||row.niakvioIdentityImdbId)).toLowerCase();if(/^tt\d+$/.test(iv))out.imdbId=iv;try{var u=new URL(s(row&&row.url)),qp=u.searchParams,t=s(qp.get("tmdbId")||qp.get("tmdb")||"");if(!out.tmdbId&&/^\d+$/.test(t))out.tmdbId=t;var i=s(qp.get("imdbId")||qp.get("imdb")||"").toLowerCase();if(!out.imdbId&&/^tt\d+$/.test(i))out.imdbId=i}catch(_e){}return out}
function tokens(v){var noise={the:1,a:1,an:1,le:1,la:1,les:1,un:1,une:1,de:1,des:1,du:1,and:1,et:1,film:1,movie:1,episode:1,season:1,saison:1,stream:1,streaming:1,source:1,server:1,serveur:1,player:1,video:1,watch:1,play:1,direct:1,download:1,quality:1,unknown:1,inconnu:1,inconnue:1,fallback:1};var tech={vcloud:1,hubcloud:1,file:1,web:1,dl:1,webrip:1,webdl:1,bluray:1,remux:1,hdr:1,dv:1,dolby:1,atmos:1,aac:1,ac3:1,eac3:1,ddp:1,x264:1,x265:1,h264:1,h265:1,hevc:1,av1:1,multi:1,vf:1,vff:1,vfq:1,vostfr:1,vo:1,french:1,english:1,truefrench:1,hd:1,uhd:1,fhd:1,sd:1};var provider=norm(c.providerId).split(" ");return norm(v).split(" ").filter(function(x){return x.length>1&&!noise[x]&&!tech[x]&&provider.indexOf(x)<0&&!/^\d{4}$/.test(x)&&!/^\d{3,4}p$/.test(x)&&!/^s\d+e\d+$/.test(x)})}
function expectedTokens(m){var map={};uniq((m.titles||[]).concat(m.episodeTitles||[])).forEach(function(t){tokens(t).forEach(function(x){map[x]=1})});return map}
function overlapsExpected(text,expected){var w=tokens(text);for(var i=0;i<w.length;i++)if(expected[w[i]])return true;return false}
function pathText(v){return s(v).replace(/%(20|2d|2e|5f)/ig,function(_m,code){code=String(code).toLowerCase();return code==="2d"?"-":code==="2e"?".":code==="5f"?"_":" "})}
function provenanceText(raw){try{var u=new URL(s(raw)),parts=u.pathname.split("/").filter(Boolean).map(pathText),markers={film:1,movie:1,films:1,movies:1,serie:1,series:1,show:1,shows:1,anime:1,title:1,titles:1};for(var i=0;i<parts.length-1;i++){if(!markers[norm(parts[i])])continue;var value=s(parts[i+1]).replace(/\.(?:html?|php)$/i,"").replace(/[-_. ]+(?:vf|vff|vfq|vostfr|truefrench|french)$/i,"").replace(/[-_. ]+(?:s(?:eason|aison)?[-_. ]*\d+[-_. ]*e(?:p(?:isode)?)?[-_. ]*\d+|\d+x\d+)$/i,"");if(tokens(value).length)return value}return""}catch(_e){return""}}
function hostWords(row){var out={};function add(raw){try{new URL(s(raw)).hostname.toLowerCase().split(/[^a-z0-9]+/).forEach(function(part){if(part.length>=3&&part!=="www")out[part]=1})}catch(_e){}}add(row&&row.url);identitySources(row).forEach(add);return out}
function withoutHosts(text,row){var h=hostWords(row);if(!Object.keys(h).length)return s(text);return s(text).split(/\s+/).filter(function(part){return !h[norm(part)]}).join(" ")}
function explicitCandidates(row){var out=[],title=withoutHosts(row&&row.title,row);if(title)out.push({text:title,kind:"title"});var filename=s(row&&row.filename);if(filename)out.push({text:filename,kind:"filename"});try{var base=pathText(new URL(s(row&&row.url)).pathname.split("/").filter(Boolean).pop()||"").replace(/\.(?:m3u8|mpd|mp4|mkv|webm|m4v|ts)$/i,"");if(base)out.push({text:base,kind:"url"})}catch(_e){}var name=withoutHosts(row&&row.name,row);if(name&&norm(name)!==norm(c.providerId))out.push({text:name,kind:"name"});var headers=row&&row.headers&&typeof row.headers==="object"?row.headers:{},sources=[row&&row.pageUrl,row&&row.sourceUrl,row&&row.referrer,row&&row.referer,row&&row.playerUrl,row&&row.embedUrl];Object.keys(headers).forEach(function(k){if(String(k).toLowerCase()==="referer")sources.push(headers[k])});for(var i=0;i<sources.length;i++){var p=provenanceText(sources[i]);if(p)out.push({text:p,kind:"provenance"})}return out}
function contentLike(candidate,q){var w=tokens(candidate.text),se=episode(candidate.text),years=norm(candidate.text).match(/\b(?:19|20)\d{2}\b/g)||[];if(se)return true;if(!episodic(q)&&years.length&&w.length>=1)return true;if((candidate.kind==="title"||candidate.kind==="filename"||candidate.kind==="provenance"||candidate.kind==="player-page")&&w.length>=2)return true;return false}
function identitySources(row){var out=[],seen={},headers=row&&row.headers&&typeof row.headers==="object"?row.headers:{},values=[row&&row.playerUrl,row&&row.embedUrl,row&&row.referrer,row&&row.referer,row&&row.pageUrl,row&&row.sourceUrl];Object.keys(headers).forEach(function(k){if(String(k).toLowerCase()==="referer")values.unshift(headers[k])});for(var i=0;i<values.length;i++){var u=s(values[i]);if(!/^https?:\/\//i.test(u)||seen[u])continue;seen[u]=1;out.push(u)}return out}
function playerLikeUrl(raw){try{var u=new URL(s(raw)),p=u.pathname.toLowerCase();return /\/(?:embed(?:[-./]|$)|player(?:[-./]|$)|watch(?:[-./]|$)|e\/|f\/|video\.php(?:$|\/))/i.test(p)||/[?&](?:id|v|video|file|embed)=/i.test(u.search)}catch(_e){return false}}
function decodeHtml(v){var src=s(v),out="",tag=false,quote="";for(var i=0;i<src.length;i++){var ch=src[i];if(tag){if(quote){if(ch===quote)quote=""}else if(ch==="\\\""||ch==="'")quote=ch;else if(ch===">"){tag=false;out+=" "}continue}if(ch==="<"){tag=true;continue}out+=ch}return out.replace(/&nbsp;|&#160;/gi," ").replace(/&quot;|&#34;/gi,'"').replace(/&#39;|&apos;/gi,"'").replace(/&amp;/gi,"&").replace(/\s+/g," ").trim()}
function explicitPlayerTitle(html){var src=String(html||"").slice(0,220000),patterns=[/<meta\b[^>]*(?:property|name)=["'](?:og:title|twitter:title)["'][^>]*content=["']([^"']+)["'][^>]*>/i,/<meta\b[^>]*content=["']([^"']+)["'][^>]*(?:property|name)=["'](?:og:title|twitter:title)["'][^>]*>/i,/<title\b[^>]*>([\s\S]{1,500}?)<\/title>/i,/<h1\b[^>]*>([\s\S]{1,500}?)<\/h1>/i];for(var i=0;i<patterns.length;i++){var m=patterns[i].exec(src),v=m&&decodeHtml(m[1]);if(v&&tokens(v).length)return v}return""}
async function playerPageTitle(row,state){if(!c.playerPageIdentity||!g||typeof g.fetch!=="function")return"";state=state||{playerProbes:0,playerCache:{}};var sources=identitySources(row);for(var i=0;i<sources.length;i++){var u=sources[i];if(provenanceText(u)||!playerLikeUrl(u))continue;if(Object.prototype.hasOwnProperty.call(state.playerCache,u))return state.playerCache[u]||"";if(state.playerProbes>=Number(c.playerIdentityProbeLimit||2))return"";state.playerProbes++;var nb=nativeFetchBridge(),sig=nb?null:signal(c.playerIdentityTimeoutMs),init={headers:{Accept:"text/html,application/xhtml+xml;q=0.9,*/*;q=0.2"}};if(sig)init.signal=sig;try{var r=await g.fetch(u,init);if(!r||!r.ok||typeof r.text!=="function"){state.playerCache[u]="";continue}var ct=s(r.headers&&r.headers.get&&r.headers.get("content-type")).toLowerCase();if(ct&&!/html|text\//i.test(ct)){state.playerCache[u]="";continue}var title=explicitPlayerTitle(await r.text());state.playerCache[u]=title;return title}catch(_e){state.playerCache[u]=""}}return""}
function queryTitle(text){return tokens(text).join(" ").trim()}
function strongNameMatch(query,result){var a=tokens(query),names=uniq([result&&result.name,result&&result.original_name,result&&result.title,result&&result.original_title]);if(!a.length)return false;for(var n=0;n<names.length;n++){var b=tokens(names[n]);if(!b.length)continue;if(a.length===1&&b.length===1&&a[0]===b[0])return true;var hit=0;a.forEach(function(x){if(b.indexOf(x)>=0)hit++});var ratio=hit/Math.max(a.length,b.length);if(a.length>=2&&ratio>=0.67)return true}return false}
async function confirmOtherTitle(candidate,q){var key=runtimeTmdbKey();if(!key||!/^\d+$/.test(q.tmdbId||""))return false;var query=queryTitle(candidate.text),qt=tokens(query),singleExplicit=(candidate.kind==="player-page"||candidate.kind==="provenance")&&qt.length===1&&qt[0].length>=4;if(qt.length<2&&!singleExplicit)return false;var endpoint=episodic(q)?"tv":"movie",d=await jsonFetch("https://api.themoviedb.org/3/search/"+endpoint+"?api_key="+encodeURIComponent(key)+"&language=fr-FR&query="+encodeURIComponent(query)+"&include_adult=false");if(!d||!Array.isArray(d.results))return false;for(var i=0;i<Math.min(5,d.results.length);i++){var row=d.results[i];if(!strongNameMatch(query,row))continue;var id=s(row&&row.id);if(id===q.tmdbId)return false;return /^\d+$/.test(id)&&id!==q.tmdbId}return false}
async function candidateContradicts(candidate,q,m,expected){var text=candidate.text,se=episode(text),solo=standaloneEpisode(text);if(episodeCoordinateContradicts(text,q))return true;if(episodic(q)&&q.episode>0&&!se&&solo&&Number(solo[1])!==q.episode)return true;if(q.mediaType==="movie"&&se)return true;if(se&&episodic(q)){var ss=Number(se[1])||0,ee=Number(se[2])||0;if((q.hasSeason&&ss!==q.season)||(q.episode&&ee&&ee!==q.episode))return true;if(overlapsExpected(text,expected))return false;m=await ensureEpisodeTitles(q,m);expected=expectedTokens(m);if(overlapsExpected(text,expected))return false;return await confirmOtherTitle(candidate,q)}var years=norm(text).match(/\b(?:19|20)\d{2}\b/g)||[];if(!episodic(q)&&m.year&&years.length&&!years.some(function(y){return Math.abs(Number(y)-Number(m.year))<=1}))return true;if(overlapsExpected(text,expected))return false;var w=tokens(text),explicit=(candidate.kind==="title"||candidate.kind==="filename"||candidate.kind==="provenance"||candidate.kind==="player-page");if(!contentLike(candidate,q)){if(!explicit||!w.length)return false;if(episodic(q)&&q.hasSeason&&q.season>=0&&q.episode>0){m=await ensureEpisodeTitles(q,m);expected=expectedTokens(m);if(overlapsExpected(text,expected))return false}if(w.length===1&&w[0].length>=4){if(await confirmOtherTitle(candidate,q))return true;if(candidate.kind==="title"&&Object.keys(expected).length)return true}return false}if(candidate.kind==="player-page"&&w.length>=1)return await confirmOtherTitle(candidate,q);if(w.length<2)return false;if(explicit&&w.length>=3)return await confirmOtherTitle(candidate,q);return false}
function trustedSpecialRoute(row,q){
  if(!row||typeof row!=="object")return false;
  if(s(row.niakvioIdentityAuthority)!=="tmdb-direct-route-v1")return false;
  if(s(row.niakvioIdentityTmdbId)!==s(q.tmdbId))return false;
  var mt=s(row.niakvioIdentityMediaType).toLowerCase();if(mt==="series")mt="tv";if(mt&&mt!=="tv"&&mt!=="anime")return false;
  if(row.niakvioIdentitySeason==null||row.niakvioIdentityEpisode==null)return false;
  return Number(row.niakvioIdentitySeason)===0&&Number(row.niakvioIdentityEpisode)===Number(q.episode);
}
function exactSpecialEpisodeEvidence(row,q){
  // A provider can manufacture the *display title* "S00E01" from the caller
  // while returning an opaque S03 player. Display labels are NOT independent
  // episode identity evidence, so never promote title/name-only markers.
  if(!episodic(q)||!q.hasSeason||q.season!==0||q.episode<=0)return true;
  if(!row||typeof row!=="object")return false;
  if(trustedSpecialRoute(row,q))return true;
  // An actual source/file URL can carry an explicit episode path or query
  // coordinate. An opaque URL cannot establish S00 identity.
  var sources=identitySources(row).concat([s(row.url)]);
  if(typeof row.filename==="string")sources.push(s(row.filename));
  for(var i=0;i<sources.length;i++){
    try{
      var source=sources[i],url=new URL(source),path=url.pathname;
      var marker=episode(path);
      if(marker&&Number(marker[1])===0&&Number(marker[2])===q.episode)return true;
      var p=url.searchParams;
      var us=observedEpisodeNumber({season:p.get("season"),season_number:p.get("season_number"),seasonId:p.get("seasonId"),seasonNumber:p.get("seasonNumber")},["season","season_number","seasonId","seasonNumber"]);
      var ue=observedEpisodeNumber({episode:p.get("episode"),episode_number:p.get("episode_number"),episodeId:p.get("episodeId"),episodeNumber:p.get("episodeNumber")},["episode","episode_number","episodeId","episodeNumber"]);
      if(us===0&&ue===q.episode)return true;
    }catch(_e){
      // Filename is not always a URL, but an explicit source filename may
      // provide a coordinate. Generic result titles never reach this branch.
      if(i===sources.length-1&&typeof row.filename==="string"){
        var fileMarker=episode(sources[i]);
        if(fileMarker&&Number(fileMarker[1])===0&&Number(fileMarker[2])===q.episode)return true;
      }
    }
  }
  // Provider-declared season/episode fields (including niakvioIdentitySeason)
  // can be copied from the caller. They are NOT independent source proof.
  // Accept a special only when the provider exposes a real source episode
  // title that names the requested TMDB episode (never the series title).
  var expectedLists=Array.isArray(q.__niakvioExpectedEpisodeTokens)?q.__niakvioExpectedEpisodeTokens:[];
  if(!expectedLists.length)return false;
  var fields=["sourceEpisodeTitle","episodeTitle","sourceTitle","sourceName","sourceLabel","player"];
  for(var fi=0;fi<fields.length;fi++){
    var text=withoutHosts(s(row[fields[fi]]),row);if(!text)continue;
    var words=tokens(text);if(!words.length)continue;
    for(var wi=0;wi<expectedLists.length;wi++){
      var wanted=expectedLists[wi];if(!wanted.length)continue;
      var all=true;for(var wj=0;wj<wanted.length;wj++)if(words.indexOf(wanted[wj])<0){all=false;break}
      if(all)return true;
    }
  }
  return false;
}

function subtitleContradictsEpisode(sub,q,m){
  if(!episodic(q)||q.episode<=0||sub==null)return false;
  var fields=[];
  if(typeof sub==="string")fields.push(sub);
  else if(typeof sub==="object"){
    if(structuredEpisodeMismatch(sub,q))return true;
    var ids=explicitIds(sub);
    if(ids.tmdbId&&q.tmdbId&&ids.tmdbId!==q.tmdbId)return true;
    if(ids.imdbId&&(q.imdbId||m.imdbId)&&ids.imdbId!==(q.imdbId||m.imdbId))return true;
    ["filename","title","name","sourceUrl","pageUrl","playerUrl","url"].forEach(function(k){
      var value=sub[k];
      if(k==="url"&&value&&typeof value==="object")value=value.url;
      if(typeof value==="string")fields.push(value);
    });
  }
  for(var i=0;i<fields.length;i++){
    var marker=episode(fields[i]);
    if(episodeCoordinateContradicts(fields[i],q))return true;
    var solo=standaloneEpisode(fields[i]);
    if(!marker&&solo&&Number(solo[1])!==q.episode)return true;
  }
  return false;
}
function keepEpisodeBoundSubtitles(row,q,m){
  // A stream accepted for one episode must not ship explicitly contradictory
  // detached captions. Preserve unknown/opaque captions associated with this
  // stream: only proven contradictions are removed (no fabricated exactness).
  if(!episodic(q)||q.episode<=0||!row||typeof row!=="object")return row;
  var out=row;
  ["subtitles","extCaptions","captions"].forEach(function(key){
    var source=row[key];
    if(!Array.isArray(source)||!source.length)return;
    var kept=source.filter(function(sub){
      if(subtitleContradictsEpisode(sub,q,m))return false;
      // Season-zero specials require positive source-coordinate evidence for
      // detachable subtitles too; an opaque caption URL might belong to S03.
      if(q.hasSeason&&q.season===0&&!exactSpecialEpisodeEvidence(sub,q))return false;
      return true;
    });
    if(kept.length!==source.length){
      if(out===row)out=Object.assign({},row);
      out[key]=kept;
    }
  });
  return out;
}
function mediaUrlEpisodeContradicts(row,q){
  // A catalogue may label a row S00E01 while its terminal media URL is S03E01.
  // Explicit source path/query evidence beats provider metadata and display labels.
  if(!episodic(q)||q.episode<=0||!row||typeof row!=="object")return false;
  var sources=[row.url,row.streamUrl,row.videoUrl,row.fileUrl,row.sourceUrl,row.playerUrl,row.embedUrl,row.pageUrl];
  for(var i=0;i<sources.length;i++){
    var raw=s(sources[i]);if(!raw)continue;
    var url;
    try{url=new URL(raw)}catch(_e){continue}
    if(!/^https?:$/i.test(url.protocol))continue;
    var path=url.pathname||"";
    try{path=decodeURIComponent(path)}catch(_e){}
    if(episodeCoordinateContradicts(path,q)||explicitQueryEpisodeContradicts(url.searchParams,q))return true;
  }
  return false;
}
async function mismatch(row,q,m,state){if(episodic(q)&&q.hasSeason&&q.season===0&&q.episode>0){await ensureEpisodeTitles(q,m);var showWords={},epTokens=[];(m.titles||[]).forEach(function(t){tokens(t).forEach(function(x){showWords[x]=1})});(m.episodeTitles||[]).forEach(function(t){var w=tokens(t).filter(function(x){return !showWords[x]});if(w.length)epTokens.push(w)});try{q.__niakvioExpectedEpisodeTokens=epTokens}catch(_e){}}if(!exactSpecialEpisodeEvidence(row,q))return true;if(structuredEpisodeMismatch(row,q))return true;if(mediaUrlEpisodeContradicts(row,q))return true;if([row.sourceTitle,row.sourceDescription,row.sourceLabel,row.sourceName].some(function(v){return episodeCoordinateContradicts(v,q)}))return true;var ids=explicitIds(row);if(ids.tmdbId&&q.tmdbId&&ids.tmdbId!==q.tmdbId)return true;if(ids.imdbId&&(q.imdbId||m.imdbId)&&ids.imdbId!==(q.imdbId||m.imdbId))return true;var idType=s(row&&row.niakvioIdentityMediaType).toLowerCase(),qType=s(q.mediaType).toLowerCase();if(idType==="series"||idType==="anime")idType="tv";if(qType==="series"||qType==="anime")qType="tv";if(idType&&qType&&idType!==qType)return true;var sourceYear=Number(row&&row.niakvioIdentitySourceYear||0);if(q.mediaType==="movie"&&sourceYear>0&&Number(m.year||0)>0&&Math.abs(sourceYear-Number(m.year))>1)return true;var sourceTitle=s(row&&row.niakvioIdentitySourceTitle);if(sourceTitle){var idCand={text:sourceTitle,kind:"title"};var expected2=expectedTokens(m);if(await candidateContradicts(idCand,q,m,expected2))return true}var expected=expectedTokens(m),cands=explicitCandidates(row);for(var i=0;i<cands.length;i++)if(await candidateContradicts(cands[i],q,m,expected))return true;var pt=await playerPageTitle(row,state);if(pt&&await candidateContradicts({text:pt,kind:"player-page"},q,m,expected))return true;return false}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalStreamIdentityV1)return false;var native=o[k];var wrap=async function(){var q=req(arguments),v=await native.apply(this,arguments),x=slot(v);if(!x||!x.list.length)return v;var m=await tmdb(q),kept=[],state={playerProbes:0,playerCache:{}};for(var i=0;i<x.list.length;i++)if(!(await mismatch(x.list[i],q,m,state)))kept.push(keepEpisodeBoundSubtitles(x.list[i],q,m));return rebuild(v,x,kept)};wrap.__nuvioGlobalStreamIdentityV1=true;o[k]=wrap;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports){ok=install(module.exports,"getStreams")||install(module.exports,"streams")}}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,{"providerId":"shuttletv","tmdbRuntimeKeyRequired":true,"tmdbTimeoutMs":1200,"implementationRevision":"cross-client-player-page-identity-v20-url-path-consistency-v21-all-coordinates","catalogueYearPolicy":"movie-only","playerPageIdentity":true,"playerIdentityProbeLimit":2,"playerIdentityTimeoutMs":2500});
/* CLOSEFIX:CORE.STREAM_IDENTITY.V1 */
/* STARTFIX:CORE.MEDIA_TYPE_RESOLUTION.V1 */
/* FIXDATA:CORE.MEDIA_TYPE_RESOLUTION.V1:eyJmZXRjaFNsaWNlTXMiOjEyMDAwLCJtYXhIYXJkRmFpbHVyZXMiOjMsInByb3ZpZGVyVGltZW91dE1zIjoyNTAwMCwicmVxdWVzdFR5cGVBbGlhc2VzIjp7fSwicmV2aXNpb24iOiJ0bWRiLWRhdGEtY29udHJhY3QtbGF1bmNoLWdhdGUtdjM1LWNhbm9uaWNhbC1hbmltZS1wcm92aWRlci1hYmkiLCJzZW1hbnRpY1R5cGVzIjpbIm1vdmllIiwidHYiLCJhbmltZSJdLCJzdXBlcnNlZGVTZXR0bGVNcyI6MTIwMCwidGltZW91dE1zIjoxODAwLCJ0dlByb3ZpZGVyVGltZW91dE1zIjoyNTAwMH0= */
/* NUVIO_GLOBAL_MEDIA_TYPE_RESOLUTION_V1:56b347b25ab4 */
/* NUVIO_GLOBAL_PROVIDER_EXECUTION_BUDGET_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function normalizeKey(v){var x=s(v);if(x.length===33&&x.charCodeAt(0)===92&&/^[0-9a-fA-F]{32}$/.test(x.slice(1)))x=x.slice(1);return /^[0-9a-fA-F]{32}$/.test(x)?x:""}
function alias(v){var x=s(v||"movie").toLowerCase();if(x==="series"||x==="show"||x==="other")return"tv";if(x==="anime")return"anime";if(x==="movie")return"movie";return"tv"}
function namespaceOf(v){var x=alias(v);return x==="movie"?"movie":"tv"}
function sourceIdentity(v){
  var raw=s(v),x=raw,kind="unknown";
  x=x.replace(/^https?:\/\/(?:www\.)?imdb\.com\/title\//i,"");
  var prefix=/^(tmdb|imdb|movie|tv|series)[:/]/i.exec(x);
  if(prefix){kind=prefix[1].toLowerCase()==="imdb"?"imdb":"tmdb";x=x.slice(prefix[0].length)}
  x=x.split(/[\/?#]/)[0];
  var episodic=/^(tt\d+|\d+):\d+:\d+$/i.exec(x);if(episodic)x=episodic[1];
  if(/^tt\d+$/i.test(x)){kind="imdb";x=x.toLowerCase()}
  else if(/^\d+$/.test(x))kind="tmdb";
  return{raw:raw,id:x,kind:kind};
}
function metadataImdb(m){
  if(!m||typeof m!=="object")return"";
  var x=s(m.imdb_id||m.imdbId||(m.external_ids&&m.external_ids.imdb_id)||"").toLowerCase();
  return /^tt\d+$/.test(x)?x:"";
}
function providerTransport(canonical,namespace){
  var map=c.requestTypeAliases&&typeof c.requestTypeAliases==="object"?c.requestTypeAliases:{};
  var mapped=s(map[canonical]).toLowerCase();
  if(mapped==="tmdb_namespace")return namespace==="movie"?"movie":"tv";
  if(mapped)return alias(mapped);
  /* NUVIO_GLOBAL_CANONICAL_ANIME_PROVIDER_ABI_V35 */
  // Official Nuvio calls providers with canonical anime. Core must preserve
  // that ABI by default. A provider/site that really transports anime as
  // tv/movie must declare requestTypeAliases (or adapt inside ProviderBase);
  // TMDB namespace is identity metadata, never an implicit provider type alias.
  if(canonical==="anime")return"anime";
  return canonical==="movie"?"movie":"tv";
}
function namespaceCandidates(v,season,episode){
  // Client media type is only a lookup hint. Never let it remove the alternate
  // TMDB namespace before canonical identity has been established.
  if(season!=null||episode!=null)return["tv","movie"];
  var hint=alias(v);
  if(hint==="movie")return["movie","tv"];
  return["tv","movie"];
}
function rows(v){return Array.isArray(v)?v:[]}
function keywordRows(m){var k=m&&m.keywords;return rows(k&&((k.results||k.keywords)||k))}
function animeMeta(m){
  if(!m||typeof m!=="object")return false;
  var explicit=s(m.canonicalMediaType||m.canonical_media_type||m.category).toLowerCase();
  if(explicit==="anime")return true;
  var keywords=keywordRows(m).map(function(x){return s(x&&x.name).toLowerCase()});
  if(keywords.indexOf("anime")>=0)return true;
  var genres=rows(m.genres),ids=rows(m.genre_ids||m.genreIds).map(Number);
  for(var i=0;i<genres.length;i++){if(Number(genres[i]&&genres[i].id)===16)ids.push(16)}
  var animation=ids.indexOf(16)>=0||genres.some(function(x){return s(x&&x.name).toLowerCase()==="animation"});
  var lang=s(m.original_language||m.originalLanguage).toLowerCase();
  var countries=rows(m.origin_country||m.originCountry).map(function(x){return s(x).toUpperCase()});
  var prod=rows(m.production_countries||m.productionCountries).map(function(x){return s(x&&x.iso_3166_1).toUpperCase()});
  var japanese=lang==="ja"||countries.indexOf("JP")>=0||prod.indexOf("JP")>=0;
  return animation&&japanese;
}
function timeout(){try{return typeof AbortSignal!=="undefined"&&AbortSignal.timeout?AbortSignal.timeout(c.timeoutMs):undefined}catch(_){return undefined}}
function localKey(){
  var key="";
  try{key=normalizeKey(g&&g.TMDB_API_KEY);if(key)return key}catch(_){}
  try{if(typeof TMDB_API_KEY!=="undefined"){key=normalizeKey(TMDB_API_KEY);if(key)return key}}catch(_){}
  return"";
}
function localToken(){
  try{if(g&&s(g.TMDB_ACCESS_TOKEN))return s(g.TMDB_ACCESS_TOKEN)}catch(_){}
  try{if(typeof TMDB_ACCESS_TOKEN!=="undefined"&&s(TMDB_ACCESS_TOKEN))return s(TMDB_ACCESS_TOKEN)}catch(_){}
  return "";
}
var coreCredentialKey=localKey(),coreCredentialToken=localToken();
var mediaCache=Object.create(null);
try{if(g)g.__nuvioTmdbMetadataCacheV1=mediaCache}catch(_){}
function hasTmdbMetadata(m){
  return !!(m&&typeof m==="object"&&(
    Array.isArray(m.genres)||Array.isArray(m.genre_ids)||Array.isArray(m.genreIds)||
    m.original_language||m.originalLanguage||m.origin_country||m.originCountry||
    m.production_countries||m.productionCountries||m.keywords
  ));
}

async function apiJson(url){
  var key=coreCredentialKey,token=coreCredentialToken;
  if(!g||typeof g.fetch!=="function"||(!key&&!token))return{state:"unavailable",value:null};
  try{
    if(key)url+=(url.indexOf("?")>=0?"&":"?")+"api_key="+encodeURIComponent(key);
    var h={Accept:"application/json"};if(token)h.Authorization="Bearer "+token;
    var api=await g.fetch(url,{headers:h,redirect:"follow",signal:timeout()});
    if(!api)return{state:"unavailable",value:null};
    if(api.status===404)return{state:"not_found",value:null};
    if(!api.ok||typeof api.json!=="function")return{state:"unavailable",value:null};
    var value=await api.json();
    if(!value||typeof value!=="object")return{state:"unavailable",value:null};
    return{state:"ok",value:value};
  }catch(_){return{state:"unavailable",value:null}}
}
async function findTmdb(imdbId,candidates){
  var imdb=s(imdbId).replace(/^imdb:/i,"").toLowerCase(),cacheKey="find:"+imdb;
  if(!/^tt\d+$/.test(imdb))return{state:"not_found",tmdbId:"",namespace:"",metadata:null,imdbId:""};
  if(Object.prototype.hasOwnProperty.call(mediaCache,cacheKey))return await mediaCache[cacheKey];
  var pending=(async function(){
    var probe=await apiJson("https://api.themoviedb.org/3/find/"+encodeURIComponent(imdb)+"?external_source=imdb_id");
    if(!probe||probe.state!=="ok")return{state:probe&&probe.state||"unavailable",tmdbId:"",namespace:"",metadata:null,imdbId:imdb};
    for(var i=0;i<candidates.length;i++){
      var namespace=candidates[i]==="movie"?"movie":"tv";
      var list=namespace==="movie"?rows(probe.value.movie_results):rows(probe.value.tv_results);
      for(var j=0;j<list.length;j++){
        var row=list[j],id=s(row&&row.id);
        if(/^\d+$/.test(id))return{state:"ok",tmdbId:id,namespace:namespace,metadata:row,imdbId:imdb};
      }
    }
    return{state:"not_found",tmdbId:"",namespace:"",metadata:null,imdbId:imdb};
  })();
  mediaCache[cacheKey]=pending;
  var value=await pending;
  if(value&&value.state==="unavailable")delete mediaCache[cacheKey];else mediaCache[cacheKey]=value;
  return value;
}
async function tmdb(namespaceValue,tmdbId){
  var namespace=namespaceValue==="movie"?"movie":"tv",id=s(tmdbId),cacheKey=namespace+":"+id;
  if(!/^\d+$/.test(id))return{state:"unavailable",metadata:null};
  if(Object.prototype.hasOwnProperty.call(mediaCache,cacheKey)){
    var cached=await mediaCache[cacheKey];
    // Native identity bridges may seed a partial cache entry (IMDb id only).
    // It cannot classify anime or supply a catalogue title, so refresh it
    // from TMDB when a runtime credential exists instead of trusting it.
    if(!cached||cached.state!=="ok"||hasTmdbMetadata(cached.metadata))return cached;
    delete mediaCache[cacheKey];
  }
  var pending=(async function(){
    var append=namespace==="movie"?"keywords,alternative_titles,external_ids,release_dates":"keywords,alternative_titles,external_ids,content_ratings";
    var probe=await apiJson("https://api.themoviedb.org/3/"+namespace+"/"+encodeURIComponent(id)+"?append_to_response="+encodeURIComponent(append)+"&language=fr-FR");
    if(!probe||probe.state!=="ok")return{state:probe&&probe.state||"unavailable",metadata:null};
    var value=probe.value;
    if(Number(value.id||0)<=0)return{state:"unavailable",metadata:null};
    value.__nuvioTmdbNamespace=namespace;
    value.__nuvioTmdbId=id;
    return{state:"ok",metadata:value};
  })();
  mediaCache[cacheKey]=pending;
  var value=await pending;
  if(value&&value.state==="unavailable")delete mediaCache[cacheKey];else mediaCache[cacheKey]=value;
  return value;
}
async function coreGetTmdbData(request){
  var q=request&&typeof request==="object"&&!Array.isArray(request)?request:{};
  var source=sourceIdentity(q.tmdbId||q.tmdb_id||q.imdbId||q.imdb_id||q.id),id="",imdbId="";
  var explicit=s(q.tmdbNamespace||q.namespace).toLowerCase();
  var candidates=explicit==="movie"||explicit==="tv"?[explicit]:namespaceCandidates(q.mediaType||q.type,q.season,q.episode);
  if(source.kind==="imdb"){
    imdbId=source.id;
    var found=await findTmdb(imdbId,candidates);
    if(!found||found.state!=="ok"||!/^\d+$/.test(s(found.tmdbId)))return{state:found&&found.state||"unavailable",tmdbId:"",imdbId:imdbId,tmdbNamespace:"",metadata:null,episodeMetadata:null};
    id=s(found.tmdbId);candidates=[found.namespace];
  }else if(source.kind==="tmdb")id=source.id;
  else return{state:"not_found",tmdbId:"",imdbId:"",tmdbNamespace:"",metadata:null,episodeMetadata:null};
  var unavailable=false;
  for(var i=0;i<candidates.length;i++){
    var namespace=candidates[i]==="movie"?"movie":"tv";
    var probe=await tmdb(namespace,id);
    if(!probe||probe.state==="unavailable"){unavailable=true;continue}
    if(probe.state!=="ok"||!probe.metadata)continue;
    imdbId=imdbId||metadataImdb(probe.metadata);
    var episodeMetadata=null;
    var season=Number(q.season||0)||0,episode=Number(q.episode||0)||0;
    if(namespace==="tv"&&season>0&&episode>0){
      var episodeKey="episode:tv:"+id+":"+season+":"+episode+":fr-FR";
      if(Object.prototype.hasOwnProperty.call(mediaCache,episodeKey)){
        var cachedEpisode=await mediaCache[episodeKey];
        episodeMetadata=cachedEpisode&&cachedEpisode.metadata?cachedEpisode.metadata:cachedEpisode&&cachedEpisode.value?cachedEpisode.value:cachedEpisode||null;
      }else{
        var pendingEpisode=(async function(){
          var row=await apiJson("https://api.themoviedb.org/3/tv/"+encodeURIComponent(id)+"/season/"+encodeURIComponent(season)+"/episode/"+encodeURIComponent(episode)+"?language=fr-FR");
          if(!row||row.state!=="ok")return{state:row&&row.state||"unavailable",metadata:null};
          return{state:"ok",metadata:row.value};
        })();
        mediaCache[episodeKey]=pendingEpisode;
        var episodeResult=await pendingEpisode;
        if(episodeResult&&episodeResult.state==="unavailable")delete mediaCache[episodeKey];else mediaCache[episodeKey]=episodeResult;
        episodeMetadata=episodeResult&&episodeResult.metadata||null;
      }
    }
    return{state:"ok",tmdbId:id,imdbId:imdbId,tmdbNamespace:namespace,metadata:probe.metadata,episodeMetadata:episodeMetadata};
  }
  return{state:unavailable?"unavailable":"not_found",tmdbId:id,imdbId:imdbId,tmdbNamespace:"",metadata:null,episodeMetadata:null};
}
try{if(g)g.__nuvioCoreGetTmdbDataV1=coreGetTmdbData}catch(_){}
function fallbackType(input,semantic){
  var raw=s(input||"movie").toLowerCase(),transport=alias(input);
  if(raw==="anime")return"anime";
  if(transport==="tv"&&semantic.indexOf("tv")<0&&semantic.indexOf("anime")>=0)return"anime";
  if(raw==="movie"&&semantic.indexOf("movie")<0&&semantic.indexOf("anime")>=0)return"anime";
  return transport;
}
async function canonicalResolution(id,input,metadata,season,episode,semantic){
  var candidates=namespaceCandidates(input,season,episode);
  var source=sourceIdentity(id),rawId=source.id,tmdbId=source.kind==="tmdb"?source.id:"",imdbId=source.kind==="imdb"?source.id:"",seedMetadata=null;
  if(imdbId){
    var found=await findTmdb(imdbId,candidates);
    if(found&&found.state==="ok"){
      tmdbId=found.tmdbId;
      candidates=[found.namespace];
      seedMetadata=found.metadata||null;
    }else if(found&&found.state==="unavailable"){
      var degradedType=fallbackType(input,semantic),degradedNamespace=namespaceOf(input);
      return{type:degradedType,namespace:degradedNamespace,tmdbId:"",imdbId:imdbId,metadata:null,authoritative:false,degraded:true};
    }else return null;
  }
  if(hasTmdbMetadata(metadata)){
    var declared=s(metadata&&metadata.__nuvioTmdbNamespace).toLowerCase();
    var namespace=declared==="movie"?"movie":declared==="tv"?"tv":candidates[0];
    var declaredId=s(metadata&&metadata.__nuvioTmdbId||metadata&&metadata.id);
    if(/^\d+$/.test(declaredId))tmdbId=declaredId;
    imdbId=imdbId||metadataImdb(metadata);
    var type=animeMeta(metadata)?"anime":namespace;
    return{type:type,namespace:namespace,tmdbId:/^\d+$/.test(tmdbId)?tmdbId:"",imdbId:imdbId,metadata:metadata,authoritative:true,degraded:false};
  }
  var unavailable=false;
  for(var i=0;i<candidates.length;i++){
    var namespace=candidates[i],probe=await tmdb(namespace,tmdbId);
    if(!probe||probe.state==="unavailable"){unavailable=true;continue}
    if(probe.state==="not_found")continue;
    var m=probe.metadata;imdbId=imdbId||metadataImdb(m);var type=animeMeta(m)?"anime":namespace;
    return{type:type,namespace:namespace,tmdbId:tmdbId,imdbId:imdbId,metadata:m,authoritative:true,degraded:false};
  }
  if(unavailable&&seedMetadata){
    var seedNamespace=candidates[0]||namespaceOf(input),seedType=animeMeta(seedMetadata)?"anime":seedNamespace;
    seedMetadata.__nuvioTmdbNamespace=seedNamespace;
    seedMetadata.__nuvioTmdbId=tmdbId;
    return{type:seedType,namespace:seedNamespace,tmdbId:tmdbId,imdbId:imdbId,metadata:seedMetadata,authoritative:true,degraded:true};
  }
  if(unavailable){
    var fallback=fallbackType(input,semantic),fallbackNamespace=namespaceOf(input);
    return{type:fallback,namespace:fallbackNamespace,tmdbId:/^\d+$/.test(tmdbId)?tmdbId:"",imdbId:imdbId,metadata:null,authoritative:false,degraded:true};
  }
  return null;
}
function objectRequest(a){return a&&typeof a==="object"&&!Array.isArray(a)}
function provisional(a){
  var first=a[0],obj=objectRequest(first),q=obj?Object.assign({},first):null;
  var input=obj?s(q.mediaType||q.type||q.category||"movie"):s(a[1]||"movie");
  var raw=s(input).toLowerCase(),namespace=namespaceOf(input);
  var semantic=rows(c.semanticTypes).map(function(x){return s(x).toLowerCase()});
  var type=raw==="anime"?"anime":namespace;
  // Native Nuvio bridges may expose only a non-abortable host fetch. For a
  // numeric TMDB id, let a semantic-anime provider run provisionally even when
  // the client transports the work as tv/movie; authoritative TMDB verification
  // still happens before any positive output can escape.
  if(semantic.length&&semantic.indexOf(type)<0){
    var hasMovie=semantic.indexOf("movie")>=0,hasTv=semantic.indexOf("tv")>=0,hasAnime=semantic.indexOf("anime")>=0;
    // Explicit anime is a semantic request, not a generic TV alias. A provider
    // without anime capability must be rejected before provider/TMDB network.
    if(raw==="anime"&&!hasAnime)return null;
    // movie <-> tv transport mismatch is already conclusive from provider DATA.
    // Do not rewrite a single declared type just to make the provisional call run.
    if(type==="movie"&&!hasMovie&&!hasAnime)return null;
    if(type==="tv"&&!hasTv&&!hasAnime)return null;
    if(semantic.indexOf(namespace)>=0)type=namespace;
    else if(hasAnime&&(namespace==="tv"||namespace==="movie"))type="anime";
    else return null;
  }
  var id=obj?s(q.tmdbId||q.tmdb_id||q.imdbId||q.imdb_id||q.id):s(first),source=sourceIdentity(id);
  var providerType=providerTransport(type,namespace);
  var resolvedTmdbId=source.kind==="tmdb"?source.id:"";
  var resolvedImdbId=s(obj&&(q.imdbId||q.imdb_id)||(source.kind==="imdb"?source.id:"")).toLowerCase();
  var context={
    sourceId:source.id,
    sourceIdType:source.kind,
    tmdbId:resolvedTmdbId,
    imdbId:resolvedImdbId,
    tmdbNamespace:namespace,
    tmdbIdentity:namespace+":"+(resolvedTmdbId||resolvedImdbId||source.id),
    tmdbMetadata:null,
    canonicalMediaType:type,
    tmdbResolutionDegraded:true,
    tmdbVerificationDeferred:true,
    nuvioInputMediaType:input,
    providerMediaType:providerType
  };
  if(obj){
    q.sourceId=source.id;q.sourceIdType=source.kind;
    q.nuvioInputMediaType=input;
    if(resolvedTmdbId)q.tmdbId=resolvedTmdbId;
    if(resolvedImdbId)q.imdbId=resolvedImdbId;
    q.tmdbNamespace=namespace;
    q.tmdbIdentity=namespace+":"+(resolvedTmdbId||resolvedImdbId||source.id);
    q.canonicalMediaType=type;
    q.providerMediaType=providerType;
    q.mediaType=providerType;q.type=providerType;
    if(type==="anime")q.category="anime";else if(!q.category||["series","show","other"].indexOf(s(q.category).toLowerCase())>=0)q.category=type;
    var out=[q];for(var i=1;i<a.length;i++)out.push(a[i]);out.__nuvioContext=context;return out;
  }
  var out=Array.prototype.slice.call(a);out[0]=resolvedTmdbId||resolvedImdbId||source.id||out[0];out[1]=providerType;out.__nuvioContext=context;return out;
}
function hasProviderOutput(value){
  if(Array.isArray(value))return value.length>0;
  if(!value||typeof value!=="object")return false;
  for(var i=0;i<3;i++){
    var key=["streams","results","data"][i];
    if(Array.isArray(value[key]))return value[key].length>0;
  }
  var url=value.url;
  if(typeof url==="string"&&s(url))return true;
  if(url&&typeof url==="object"&&typeof url.url==="string"&&s(url.url))return true;
  return false;
}
function reconcileOutputContext(value,context){
  if(!value||!context)return value;
  function stamp(row){
    if(!row||typeof row!=="object")return;
    try{
      if(Object.prototype.hasOwnProperty.call(row,"canonicalMediaType"))row.canonicalMediaType=context.canonicalMediaType;
      if(Object.prototype.hasOwnProperty.call(row,"providerMediaType"))row.providerMediaType=context.providerMediaType;
      if(Object.prototype.hasOwnProperty.call(row,"tmdbNamespace"))row.tmdbNamespace=context.tmdbNamespace;
      if(Object.prototype.hasOwnProperty.call(row,"tmdbIdentity"))row.tmdbIdentity=context.tmdbIdentity;
      if(Object.prototype.hasOwnProperty.call(row,"tmdbId")&&context.tmdbId)row.tmdbId=context.tmdbId;
      if(Object.prototype.hasOwnProperty.call(row,"degraded"))row.degraded=context.tmdbResolutionDegraded===true;
      if(Object.prototype.hasOwnProperty.call(row,"tmdbResolutionDegraded"))row.tmdbResolutionDegraded=context.tmdbResolutionDegraded===true;
    }catch(_){}
  }
  if(Array.isArray(value)){
    for(var i=0;i<value.length;i++)stamp(value[i]);
    return value;
  }
  if(typeof value==="object"){
    stamp(value);
    for(var j=0;j<3;j++){
      var key=["streams","results","data"][j],list=value[key];
      if(Array.isArray(list))for(var k=0;k<list.length;k++)stamp(list[k]);
    }
  }
  return value;
}
function invocationEvent(a){
  var first=a[0],obj=objectRequest(first),settings=obj?first:(a[4]&&typeof a[4]==="object"?a[4]:null),event="";
  try{event=s(settings&&(settings.providerEvent||settings.event)||"")}catch(_){}
  try{if(!event&&g)event=s(g.__nuvioProviderEvent||g.__nuvioEvent||"")}catch(_){}
  event=event.toLowerCase();
  return event||"launch";
}
function requestHasExternalIdentity(a){
  try{
    var first=a&&a[0],raw=objectRequest(first)?s(first.tmdbId||first.tmdb_id||first.imdbId||first.imdb_id||first.id):s(first);
    return sourceIdentity(raw).kind==="imdb";
  }catch(_){return false}
}
function providerNeedsTmdbBeforeStreams(container){
  try{
    var model=container&&container.__niakvioProviderBase;
    var contract=model&&model.identityInput;
    if(!contract||contract.requiresTmdbBeforeRun!==true)return false;
    var mode=s(contract.mode).toLowerCase();
    return mode==="catalog_search"||mode==="external_id";
  }catch(_){return false}
}
function hasResolvedTmdbMetadata(args){
  try{return !!(args&&args.__nuvioContext&&args.__nuvioContext.tmdbMetadata)}catch(_){return false}
}
function requiresSemanticPreflight(a){
  var first=a[0],obj=objectRequest(first),q=obj?first:null;
  var input=obj?s(q.mediaType||q.type||q.category||"movie"):s(a[1]||"movie");
  var raw=s(input).toLowerCase(),transport=alias(input);
  var semantic=rows(c.semanticTypes).map(function(x){return s(x).toLowerCase()});
  if(!semantic.length||raw==="anime"||semantic.indexOf("anime")<0)return false;
  var namespace=transport==="movie"?"movie":"tv";
  // Anime is a semantic class carried through movie/tv transport. If anime is
  // the only semantic reason this provider could accept this namespace, classify
  // the work before touching provider network. This stops live-action titles
  // from consuming an anime provider's whole execution budget.
  return semantic.indexOf(namespace)<0;
}

async function resolve(a){
  var first=a[0],obj=objectRequest(first),q=obj?Object.assign({},first):null;
  var input=obj?s(q.mediaType||q.type||q.category||"movie"):s(a[1]||"movie");
  var namespace=namespaceOf(input);
  var semantic=rows(c.semanticTypes).map(function(x){return s(x).toLowerCase()});
  // TMDB identity/type resolution is the first provider gate for every request.
  // Provider capability filtering happens only after canonical movie|tv|anime
  // classification so transport aliases can never suppress a valid anime match.
  // Per-request isolation: canonical type/metadata must come only from the
  // current work request (plus TMDB), never from a previous getStreams call.
  var metadata=obj&&(q.tmdbMetadata||q.tmdb_metadata||q.metadata||q);
  var id=obj?s(q.tmdbId||q.tmdb_id||q.imdbId||q.imdb_id||q.id):s(first),source=sourceIdentity(id);
  var season=obj?q.season:a[2],episode=obj?q.episode:a[3];
  var resolved=await canonicalResolution(id,input,metadata,season,episode,semantic);
  if(!resolved)return null;
  var type=resolved.type;namespace=resolved.namespace;
  if(resolved.authoritative&&semantic.length&&semantic.indexOf(type)<0)return null;
  var providerType=providerTransport(type,namespace);
  var resolvedTmdbId=s(resolved.tmdbId||(source.kind==="tmdb"?source.id:""));
  var resolvedImdbId=s(resolved.imdbId||obj&&(q.imdbId||q.imdb_id)||(source.kind==="imdb"?source.id:"")).toLowerCase();
  var context={
    sourceId:source.id,
    sourceIdType:source.kind,
    tmdbId:resolvedTmdbId,
    imdbId:resolvedImdbId,
    tmdbNamespace:namespace,
    tmdbIdentity:namespace+":"+(resolvedTmdbId||resolvedImdbId||source.id),
    tmdbMetadata:resolved.metadata||null,
    canonicalMediaType:type,
    tmdbResolutionDegraded:resolved.degraded===true,
    nuvioInputMediaType:input,
    providerMediaType:providerType
  };
  if(obj){
    q.sourceId=source.id;q.sourceIdType=source.kind;
    q.nuvioInputMediaType=input;
    if(resolvedTmdbId)q.tmdbId=resolvedTmdbId;
    if(resolvedImdbId)q.imdbId=resolvedImdbId;
    q.tmdbNamespace=namespace;
    q.tmdbIdentity=namespace+":"+(resolvedTmdbId||resolvedImdbId||source.id);
    q.tmdbMetadata=resolved.metadata||q.tmdbMetadata||q.tmdb_metadata||null;
    q.canonicalMediaType=type;
    q.providerMediaType=providerType;
    q.mediaType=providerType;q.type=providerType;
    if(type==="anime")q.category="anime";else if(!q.category||["series","show","other"].indexOf(s(q.category).toLowerCase())>=0)q.category=type;
    var out=[q];for(var i=1;i<a.length;i++)out.push(a[i]);out.__nuvioContext=context;return out;
  }
  var out=Array.prototype.slice.call(a);out[0]=resolvedTmdbId||resolvedImdbId||source.id||out[0];out[1]=providerType;out.__nuvioContext=context;return out;
}
/* NUVIO_PROVIDER_LATEST_REQUEST_OWNS_FETCH_V2 */
var requestSerial=0;
function providerTimeoutError(){var e=new Error("nuvio_provider_timeout");e.name="TimeoutError";e.code="NUVIO_PROVIDER_TIMEOUT";e.__nuvioProviderTimeout=true;return e}
function providerFetchTimeoutError(){var e=new Error("nuvio_provider_fetch_timeout");e.name="TimeoutError";e.code="NUVIO_PROVIDER_FETCH_TIMEOUT";e.__nuvioProviderFetchTimeout=true;return e}
function providerFailFastError(status){var e=new Error("nuvio_provider_fail_fast"+(status?"_http_"+status:""));e.name="NetworkError";e.code="NUVIO_PROVIDER_FAIL_FAST";e.__nuvioProviderFailFast=true;return e}
function providerStaleError(){var e=new Error("nuvio_provider_superseded");e.name="AbortError";e.code="NUVIO_PROVIDER_SUPERSEDED";e.__nuvioProviderStale=true;return e}
function tokenOwns(token){try{return !token||!g||g.__nuvioProviderRequestToken===token}catch(_){return false}}
function abortController(controller){try{if(controller&&typeof controller.abort==="function")controller.abort()}catch(_){}}
function requestAbortPromise(controller,requestToken){
  return new Promise(function(_resolve,reject){
    try{
      var signal=controller&&controller.signal;
      if(!signal)return;
      var fail=function(){reject(tokenOwns(requestToken)?providerTimeoutError():providerStaleError())};
      if(signal.aborted){fail();return}
      if(typeof signal.addEventListener==="function")signal.addEventListener("abort",fail,{once:true});
    }catch(_){}
  });
}
async function settlePrior(promise){if(!promise||typeof promise.then!=="function")return;try{if(typeof setTimeout!=="function"){await Promise.resolve();return}await Promise.race([promise,new Promise(function(resolve){setTimeout(resolve,Number(c.supersedeSettleMs||1200))})])}catch(_){}}
function deadlineExpired(deadline){var n=Number(deadline);return Number.isFinite(n)&&n>0&&Date.now()>=n}
function tvRuntime(){try{var ua=s(g&&g.navigator&&g.navigator.userAgent);return /NuvioTV|Android TV/i.test(ua)||(g&&g.__NUVIO_TV_RUNTIME__===true)}catch(_){return false}}
function providerBudgetMs(){return tvRuntime()?Number(c.tvProviderTimeoutMs||25000):Number(c.providerTimeoutMs||25000)}
function providerFetchSliceMs(){var n=Number(c.fetchSliceMs||12000);return Number.isFinite(n)?Math.max(100,Math.min(n,15000)):12000}
function hardHttpStatus(status){var n=Number(status||0);return n===400||n===401||n===403||n===408||n===410||n===425||n===429||n===451||n>=500}
function budgetedFetch(original,deadline,requestToken,requestController){
  if(typeof original!=="function")return original;
  var base=original.__nuvioProviderExecutionBudgetBase||original;
  var hardFailures=0,lastHardStatus=0,failFast=false,failFastHost="";
  function requestHost(value){
    try{
      var raw=value;
      if(raw&&typeof raw==="object")raw=raw.url||raw.href||String(raw);
      return String(new URL(String(raw||"")).hostname||"").toLowerCase();
    }catch(_){return""}
  }
  function publishState(){try{if(g&&tokenOwns(requestToken))g.__nuvioProviderFailureState={hardFailures:hardFailures,lastStatus:lastHardStatus,failFast:failFast===true,failFastHost:failFastHost}}catch(_){}}
  function noteFailure(status,host){if(host&&host===failFastHost)hardFailures+=1;else{hardFailures=1;failFastHost=host||""}lastHardStatus=Number(status||0)||0;if(hardFailures>=Number(c.maxHardFailures||3))failFast=true;publishState()}
  function noteAlive(){hardFailures=0;lastHardStatus=0;failFast=false;failFastHost="";publishState()}
  var wrapped=async function(){
    if(!tokenOwns(requestToken))throw providerStaleError();
    if(deadlineExpired(deadline))throw providerTimeoutError();
    var args=Array.prototype.slice.call(arguments),targetHost=requestHost(args[0]);
    if(failFast&&(!failFastHost||!targetHost||targetHost===failFastHost))throw providerFailFastError(lastHardStatus);
    var remaining=deadline>0?Math.max(1,deadline-Date.now()):0;
    var slice=remaining>0?Math.min(remaining,providerFetchSliceMs()):providerFetchSliceMs();
    var init=args[1]&&typeof args[1]==="object"?Object.assign({},args[1]):{};
    var fetchController=null,parentSignal=null,parentAbort=null;
    try{fetchController=typeof AbortController!=="undefined"?new AbortController():null}catch(_){fetchController=null}
    if(requestController&&requestController.signal&&fetchController){
      parentSignal=requestController.signal;
      parentAbort=function(){abortController(fetchController)};
      try{if(parentSignal.aborted)parentAbort();else if(typeof parentSignal.addEventListener==="function")parentSignal.addEventListener("abort",parentAbort,{once:true})}catch(_){}
    }
    if(!init.signal&&fetchController&&fetchController.signal)init.signal=fetchController.signal;
    if(!init.signal&&requestController&&requestController.signal)init.signal=requestController.signal;
    if(!init.signal){try{if(typeof AbortSignal!=="undefined"&&AbortSignal.timeout)init.signal=AbortSignal.timeout(slice)}catch(_){} }
    if(args.length>=1)args[1]=init;
    if(!tokenOwns(requestToken))throw providerStaleError();
    var timer=null;
    var timeoutPromise=new Promise(function(_resolve,reject){
      if(typeof setTimeout!=="function"||slice<=0)return;
      timer=setTimeout(function(){abortController(fetchController);reject(providerFetchTimeoutError())},slice);
    });
    var value,abortPromise=requestAbortPromise(requestController,requestToken);
    try{
      value=(typeof setTimeout==="function"&&slice>0)
        ? await Promise.race([base.apply(this,args),timeoutPromise,abortPromise])
        : await Promise.race([base.apply(this,args),abortPromise]);
    }catch(error){
      if(error&&(error.__nuvioProviderStale||error.__nuvioProviderTimeout))throw error;
      // A provider-aborted request is a deliberate per-route timeout/reset, not
      // a hard upstream failure. Counting these made concurrent hoster probes
      // trip fail-fast and blocked Core's post-output verification fetches.
      if(error&&error.name==="AbortError"&&!error.__nuvioProviderFetchTimeout)throw error;
      noteFailure(0,targetHost);
      if(failFast)throw providerFailFastError(lastHardStatus);
      throw error;
    }finally{
      try{if(timer!=null&&typeof clearTimeout==="function")clearTimeout(timer)}catch(_){}
      try{if(parentSignal&&parentAbort&&typeof parentSignal.removeEventListener==="function")parentSignal.removeEventListener("abort",parentAbort)}catch(_){}
    }
    if(!tokenOwns(requestToken))throw providerStaleError();
    if(deadlineExpired(deadline))throw providerTimeoutError();
    var status=Number(value&&value.status||0);
    if(status&&hardHttpStatus(status))noteFailure(status,targetHost);else if(status>=200&&status<500)noteAlive();
    return value;
  };
  try{
    Object.defineProperty(wrapped,"__nuvioProviderExecutionBudgetV1",{value:true});
    Object.defineProperty(wrapped,"__nuvioProviderExecutionBudgetBase",{value:base});
  }catch(_){
    wrapped.__nuvioProviderExecutionBudgetV1=true;
    wrapped.__nuvioProviderExecutionBudgetBase=base;
  }
  return wrapped;
}
async function invokeNativeWithBudget(native,self,args,requestController,requestToken){
  var pending=native.apply(self,args);
  pending=Promise.resolve(pending);
  if(!requestController)return await pending;
  return await Promise.race([pending,requestAbortPromise(requestController,requestToken)]);
}
function install(o,k){
  if(!o||typeof o[k]!=="function"||o[k].__nuvioMediaTypeResolutionV1)return false;
  var native=o[k];
  var wrap=async function(){
    var originalArgs=Array.prototype.slice.call(arguments);
    var providerEvent=invocationEvent(originalArgs);
    // Absolute first gate: non-launch invocations do not touch provider runtime state.
    if(providerEvent!=="launch")return [];

    var requestToken=0,requestDeadline=0,hadFetch=false,previousFetch,fetchBase,budgetFetchInstalled=false;
    var requestController=null,priorController=null,priorDone=null,resolveDone=null,invocationDone=null,requestTimer=null;
    try{
      // Capture the prior invocation before claiming the global token/fetch slot.
      // The previous fetch wrapper stays installed during settlement grace, so a
      // stale catch/retry still hits its token-bound wrapper and is rejected.
      if(g){priorController=g.__nuvioProviderAbortController||null;priorDone=g.__nuvioProviderInvocationDone||null}
      if(g&&Object.prototype.hasOwnProperty.call(g,"__nuvioMediaContext"))delete g.__nuvioMediaContext;
      if(g){
        var priorSerial=Number(g.__nuvioProviderRequestSerial||requestSerial);
        requestToken=(Number.isFinite(priorSerial)&&priorSerial>=0?priorSerial:requestSerial)+1;
        requestSerial=requestToken;
        g.__nuvioProviderRequestSerial=requestToken;
        g.__nuvioProviderRequestToken=requestToken;
      }
      invocationDone=new Promise(function(resolve){resolveDone=resolve});
      if(g)g.__nuvioProviderInvocationDone=invocationDone;
      abortController(priorController);
      hadFetch=!!(g&&Object.prototype.hasOwnProperty.call(g,"fetch"));
      previousFetch=g&&g.fetch;
      fetchBase=previousFetch&&previousFetch.__nuvioProviderExecutionBudgetBase||previousFetch;
    }catch(_){}
    try{
      await settlePrior(priorDone);
      if(!tokenOwns(requestToken))return [];
      requestDeadline=Date.now()+providerBudgetMs();
      try{requestController=typeof AbortController!=="undefined"?new AbortController():null}catch(_){requestController=null}
      try{if(requestController&&typeof setTimeout==="function")requestTimer=setTimeout(function(){abortController(requestController)},Math.max(1,requestDeadline-Date.now()))}catch(_){}
      if(g){
        g.__nuvioProviderDeadlineMs=requestDeadline;
        g.__nuvioProviderAbortController=requestController;
        if(typeof fetchBase==="function"){g.fetch=budgetedFetch(fetchBase,requestDeadline,requestToken,requestController);budgetFetchInstalled=g.fetch!==fetchBase;}
      }
      // Gate 2: build request-local provisional transport without TMDB by default.
      // A provider whose declared DATA contract requires a title-based catalogue
      // lookup is the only exception: resolve TMDB once before its first call.
      var a=provisional(originalArgs);
      if(!a||deadlineExpired(requestDeadline))return [];
      if(g&&requestToken&&g.__nuvioProviderRequestToken!==requestToken)return [];
      if(a.__nuvioContext)a.__nuvioContext.requestToken=requestToken;
      if(g)g.__nuvioMediaContext=a.__nuvioContext||null;

      var verified=null,preResolved=null;
      var needsPlanMetadata=providerNeedsTmdbBeforeStreams(o);
      var needsIdNormalization=requestHasExternalIdentity(originalArgs);
      var needsSemanticPreflight=requiresSemanticPreflight(originalArgs);
      if(needsPlanMetadata||needsIdNormalization||needsSemanticPreflight){
        preResolved=await resolve(originalArgs);
        if(g&&requestToken&&g.__nuvioProviderRequestToken!==requestToken)return [];
        // Ambiguous anime-via-tv/movie transport is fail-closed before provider
        // network unless canonical metadata positively classifies the work.
        if(needsSemanticPreflight&&(!preResolved||!hasResolvedTmdbMetadata(preResolved)))return [];
        if(preResolved&&!deadlineExpired(requestDeadline)&&hasResolvedTmdbMetadata(preResolved)){
          verified=preResolved;
          if(verified.__nuvioContext)verified.__nuvioContext.requestToken=requestToken;
          if(g)g.__nuvioMediaContext=verified.__nuvioContext||null;
          a=verified;
        }
      }

      var value=await invokeNativeWithBudget(native,this,a,requestController,requestToken);
      if(deadlineExpired(requestDeadline))return [];
      if(g&&requestToken&&g.__nuvioProviderRequestToken!==requestToken)return [];
      if(!hasProviderOutput(value))return [];

      // Gate 3: ordinary providers pay TMDB/type cost only after positive output.
      // Providers which required TMDB to execute their declared plan already ran
      // with verified context, so the same verified object is reused with no
      // second metadata call.
      if(!verified){
        verified=preResolved||await resolve(originalArgs);
        if(!verified||deadlineExpired(requestDeadline))return [];
        if(g&&requestToken&&g.__nuvioProviderRequestToken!==requestToken)return [];
      }
      var provisionalContext=a.__nuvioContext||{},verifiedContext=verified.__nuvioContext||{};
      var rerun=(
        s(provisionalContext.canonicalMediaType)!==s(verifiedContext.canonicalMediaType)
        || s(provisionalContext.providerMediaType)!==s(verifiedContext.providerMediaType)
        || s(provisionalContext.tmdbNamespace)!==s(verifiedContext.tmdbNamespace)
        || s(provisionalContext.tmdbId)!==s(verifiedContext.tmdbId)
        || s(provisionalContext.tmdbIdentity)!==s(verifiedContext.tmdbIdentity)
      );
      if(rerun){
        if(verified.__nuvioContext)verified.__nuvioContext.requestToken=requestToken;
        if(g)g.__nuvioMediaContext=verified.__nuvioContext||null;
        value=await invokeNativeWithBudget(native,this,verified,requestController,requestToken);
        if(deadlineExpired(requestDeadline))return [];
        if(g&&requestToken&&g.__nuvioProviderRequestToken!==requestToken)return [];
        if(!hasProviderOutput(value))return [];
      }else{
        // Identity/type stayed stable: do not execute the provider twice. Promote
        // the authoritative TMDB context and reconcile only diagnostic fields
        // already exposed by the returned rows.
        if(verified.__nuvioContext)verified.__nuvioContext.requestToken=requestToken;
        if(g)g.__nuvioMediaContext=verified.__nuvioContext||null;
        value=reconcileOutputContext(value,verifiedContext);
      }
      return value;
    }catch(error){
      if(error&&(error.__nuvioProviderTimeout||error.__nuvioProviderStale||error.__nuvioProviderFailFast||error.__nuvioProviderFetchTimeout))return [];
      throw error;
    }finally{
      try{if(requestTimer!=null&&typeof clearTimeout==="function")clearTimeout(requestTimer)}catch(_){}
      try{if(typeof resolveDone==="function")resolveDone()}catch(_){}
      try{
        if(g){
          // An older request must never clean state owned by a newer request.
          var ownsRequest=!requestToken||g.__nuvioProviderRequestToken===requestToken;
          if(ownsRequest){
            if(Object.prototype.hasOwnProperty.call(g,"__nuvioMediaContext"))delete g.__nuvioMediaContext;
            if(budgetFetchInstalled){if(hadFetch&&typeof fetchBase==="function")g.fetch=fetchBase;else if(!hadFetch)delete g.fetch}
            if(Object.prototype.hasOwnProperty.call(g,"__nuvioProviderDeadlineMs"))delete g.__nuvioProviderDeadlineMs;
            if(Object.prototype.hasOwnProperty.call(g,"__nuvioProviderFailureState"))delete g.__nuvioProviderFailureState;
            if(g.__nuvioProviderAbortController===requestController)delete g.__nuvioProviderAbortController;
            if(g.__nuvioProviderInvocationDone===invocationDone)delete g.__nuvioProviderInvocationDone;
            if(Object.prototype.hasOwnProperty.call(g,"__nuvioProviderRequestToken"))delete g.__nuvioProviderRequestToken;
          }
        }
      }catch(_){}
    }
  };
  wrap.__nuvioMediaTypeResolutionV1=true;
  o[k]=wrap;return true;
}
var ok=false;
try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")}catch(_){}
try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_){}
})(typeof globalThis!=="undefined"?globalThis:this,{"timeoutMs":1800,"providerTimeoutMs":25000,"tvProviderTimeoutMs":25000,"supersedeSettleMs":1200,"fetchSliceMs":12000,"maxHardFailures":3,"semanticTypes":["movie","tv","anime"],"requestTypeAliases":{},"revision":"tmdb-data-contract-launch-gate-v35-canonical-anime-provider-abi"});
/* CLOSEFIX:CORE.MEDIA_TYPE_RESOLUTION.V1 */
/* STARTFIX:CORE.STREAM_PRESENTATION.V1 */
/* FIXDATA:CORE.STREAM_PRESENTATION.V1:eyJhZ2VCYWRnZUNhdGFsb2ciOnsiYnlDb3VudHJ5Ijp7IkJSIjp7IjEwIjoiYWdlLWJyLTEwIiwiMTIiOiJhZ2UtYnItMTIiLCIxNCI6ImFnZS1ici0xNCIsIjE2IjoiYWdlLWJyLTE2IiwiMTgiOiJhZ2UtYnItMTgiLCJCUjEwIjoiYWdlLWJyLTEwIiwiQlIxMiI6ImFnZS1ici0xMiIsIkJSMTQiOiJhZ2UtYnItMTQiLCJCUjE2IjoiYWdlLWJyLTE2IiwiQlIxOCI6ImFnZS1ici0xOCIsIkJSTCI6ImFnZS1ici1sIiwiTCI6ImFnZS1ici1sIn0sIkNBIjp7IjEzIjoiYWdlLWNhLXFjLTEzIiwiMTYiOiJhZ2UtY2EtcWMtMTYiLCIxOCI6ImFnZS1jYS1xYy0xOCIsIkciOiJhZ2UtY2EtcWMtZyIsIlFDMTMiOiJhZ2UtY2EtcWMtMTMiLCJRQzE2IjoiYWdlLWNhLXFjLTE2IiwiUUMxOCI6ImFnZS1jYS1xYy0xOCIsIlFDRyI6ImFnZS1jYS1xYy1nIn0sIkNBLVFDIjp7IjEzIjoiYWdlLWNhLXFjLTEzIiwiMTYiOiJhZ2UtY2EtcWMtMTYiLCIxOCI6ImFnZS1jYS1xYy0xOCIsIkciOiJhZ2UtY2EtcWMtZyIsIlFDMTMiOiJhZ2UtY2EtcWMtMTMiLCJRQzE2IjoiYWdlLWNhLXFjLTE2IiwiUUMxOCI6ImFnZS1jYS1xYy0xOCIsIlFDRyI6ImFnZS1jYS1xYy1nIn0sIkRFIjp7IkZTSzAiOiJhZ2UtZGUtZnNrMCIsIkZTSzEyIjoiYWdlLWRlLWZzazEyIiwiRlNLMTYiOiJhZ2UtZGUtZnNrMTYiLCJGU0sxOCI6ImFnZS1kZS1mc2sxOCIsIkZTSzYiOiJhZ2UtZGUtZnNrNiJ9LCJFUyI6eyIxMiI6ImFnZS1lcy0xMiIsIjE2IjoiYWdlLWVzLTE2IiwiMTgiOiJhZ2UtZXMtMTgiLCI3IjoiYWdlLWVzLTciLCJBUFRBIjoiYWdlLWVzLWFwdGEiLCJFUzEyIjoiYWdlLWVzLTEyIiwiRVMxNiI6ImFnZS1lcy0xNiIsIkVTMTgiOiJhZ2UtZXMtMTgiLCJFUzciOiJhZ2UtZXMtNyIsIkVTQVBUQSI6ImFnZS1lcy1hcHRhIiwiRVNYIjoiYWdlLWVzLXgiLCJYIjoiYWdlLWVzLXgifSwiRkkiOnsiRklLMTIiOiJhZ2UtZmktazEyIiwiRklLMTYiOiJhZ2UtZmktazE2IiwiRklLMTgiOiJhZ2UtZmktazE4IiwiRklLNyI6ImFnZS1maS1rNyIsIkZJUyI6ImFnZS1maS1zIiwiSzEyIjoiYWdlLWZpLWsxMiIsIksxNiI6ImFnZS1maS1rMTYiLCJLMTgiOiJhZ2UtZmktazE4IiwiSzciOiJhZ2UtZmktazciLCJTIjoiYWdlLWZpLXMifSwiRlIiOnsiMTAiOiJhZ2UtZnItMTAiLCIxMiI6ImFnZS1mci0xMiIsIjE2IjoiYWdlLWZyLTE2IiwiMTgiOiJhZ2UtZnItMTgiLCJBTEwiOiJhZ2UtZnItYWxsIiwiRlIxMCI6ImFnZS1mci0xMCIsIkZSMTIiOiJhZ2UtZnItMTIiLCJGUjE2IjoiYWdlLWZyLTE2IiwiRlIxOCI6ImFnZS1mci0xOCIsIkZSQUxMIjoiYWdlLWZyLWFsbCJ9LCJHUiI6eyJHUksiOiJhZ2UtZ3ItayIsIkdSSzEyIjoiYWdlLWdyLWsxMiIsIkdSSzE2IjoiYWdlLWdyLWsxNiIsIkdSSzE4IjoiYWdlLWdyLWsxOCIsIkdSSzgiOiJhZ2UtZ3ItazgiLCJLIjoiYWdlLWdyLWsiLCJLMTIiOiJhZ2UtZ3ItazEyIiwiSzE2IjoiYWdlLWdyLWsxNiIsIksxOCI6ImFnZS1nci1rMTgiLCJLOCI6ImFnZS1nci1rOCJ9LCJISyI6eyJIS0kiOiJhZ2UtaGstaSIsIkhLSUlBIjoiYWdlLWhrLWlpYSIsIkhLSUlCIjoiYWdlLWhrLWlpYiIsIkhLSUlJIjoiYWdlLWhrLWlpaSIsIkkiOiJhZ2UtaGstaSIsIklJQSI6ImFnZS1oay1paWEiLCJJSUIiOiJhZ2UtaGstaWliIiwiSUlJIjoiYWdlLWhrLWlpaSJ9LCJJRCI6eyIxMyI6ImFnZS1pZC0xMyIsIjE3IjoiYWdlLWlkLTE3IiwiMjEiOiJhZ2UtaWQtMjEiLCJJRDEzIjoiYWdlLWlkLTEzIiwiSUQxNyI6ImFnZS1pZC0xNyIsIklEMjEiOiJhZ2UtaWQtMjEiLCJJRFNVIjoiYWdlLWlkLXN1IiwiU1UiOiJhZ2UtaWQtc3UifSwiSU4iOnsiQSI6ImFnZS1pbi1hIiwiSU5BIjoiYWdlLWluLWEiLCJJTlMiOiJhZ2UtaW4tcyIsIklOVSI6ImFnZS1pbi11IiwiUyI6ImFnZS1pbi1zIiwiVSI6ImFnZS1pbi11IiwiVUExMyI6ImFnZS1pbi11YTEzIiwiVUExNiI6ImFnZS1pbi11YTE2IiwiVUE3IjoiYWdlLWluLXVhNyJ9LCJKUCI6eyJHIjoiYWdlLWpwLWciLCJKUEciOiJhZ2UtanAtZyIsIkpQUEcxMiI6ImFnZS1qcC1wZzEyIiwiSlBSMTUiOiJhZ2UtanAtcjE1IiwiSlBSMTgiOiJhZ2UtanAtcjE4IiwiUEcxMiI6ImFnZS1qcC1wZzEyIiwiUjE1IjoiYWdlLWpwLXIxNSIsIlIxOCI6ImFnZS1qcC1yMTgifSwiS1IiOnsiMTIiOiJhZ2Uta3IxMiIsIjE1IjoiYWdlLWtyMTUiLCIxOSI6ImFnZS1rcjE5IiwiQUxMIjoiYWdlLWtyLWFsbCIsIktSMTIiOiJhZ2Uta3IxMiIsIktSMTUiOiJhZ2Uta3IxNSIsIktSMTkiOiJhZ2Uta3IxOSIsIktSQUxMIjoiYWdlLWtyLWFsbCJ9LCJMQVRBTSI6eyIxMyI6ImFnZS1sYXRhbS0xMyIsIjE2IjoiYWdlLWxhdGFtLTE2IiwiMTgiOiJhZ2UtbGF0YW0tMTgiLCJBVFAiOiJhZ2UtbGF0YW0tYXRwIiwiTEFUQU0xMyI6ImFnZS1sYXRhbS0xMyIsIkxBVEFNMTYiOiJhZ2UtbGF0YW0tMTYiLCJMQVRBTTE4IjoiYWdlLWxhdGFtLTE4IiwiTEFUQU1BVFAiOiJhZ2UtbGF0YW0tYXRwIn0sIlBIIjp7IkciOiJhZ2UtcGgtZyIsIlBHIjoiYWdlLXBoLXBnIiwiUEhHIjoiYWdlLXBoLWciLCJQSFBHIjoiYWdlLXBoLXBnIiwiUEhSMTMiOiJhZ2UtcGgtcjEzIiwiUEhSMTYiOiJhZ2UtcGgtcjE2IiwiUEhSMTgiOiJhZ2UtcGgtcjE4IiwiUEhYIjoiYWdlLXBoLXgiLCJSMTMiOiJhZ2UtcGgtcjEzIiwiUjE2IjoiYWdlLXBoLXIxNiIsIlIxOCI6ImFnZS1waC1yMTgiLCJYIjoiYWdlLXBoLXgifSwiUEwiOnsiMCI6ImFnZS1wbC0wIiwiMTIiOiJhZ2UtcGwtMTIiLCIxNiI6ImFnZS1wbC0xNiIsIjE4IjoiYWdlLXBsLTE4IiwiNyI6ImFnZS1wbC03IiwiUEwwIjoiYWdlLXBsLTAiLCJQTDEyIjoiYWdlLXBsLTEyIiwiUEwxNiI6ImFnZS1wbC0xNiIsIlBMMTgiOiJhZ2UtcGwtMTgiLCJQTDciOiJhZ2UtcGwtNyJ9LCJQVCI6eyJNMTIiOiJhZ2UtcHQtbTEyIiwiTTE0IjoiYWdlLXB0LW0xNCIsIk0xNiI6ImFnZS1wdC1tMTYiLCJNMTgiOiJhZ2UtcHQtbTE4IiwiTTMiOiJhZ2UtcHQtbTMiLCJNNiI6ImFnZS1wdC1tNiIsIlBUTTEyIjoiYWdlLXB0LW0xMiIsIlBUTTE0IjoiYWdlLXB0LW0xNCIsIlBUTTE2IjoiYWdlLXB0LW0xNiIsIlBUTTE4IjoiYWdlLXB0LW0xOCIsIlBUTTMiOiJhZ2UtcHQtbTMiLCJQVE02IjoiYWdlLXB0LW02In0sIlFDIjp7IjEzIjoiYWdlLWNhLXFjLTEzIiwiMTYiOiJhZ2UtY2EtcWMtMTYiLCIxOCI6ImFnZS1jYS1xYy0xOCIsIkciOiJhZ2UtY2EtcWMtZyIsIlFDMTMiOiJhZ2UtY2EtcWMtMTMiLCJRQzE2IjoiYWdlLWNhLXFjLTE2IiwiUUMxOCI6ImFnZS1jYS1xYy0xOCIsIlFDRyI6ImFnZS1jYS1xYy1nIn0sIlJVIjp7IjAiOiJhZ2UtcnUtMCIsIjEyIjoiYWdlLXJ1LTEyIiwiMTYiOiJhZ2UtcnUtMTYiLCIxOCI6ImFnZS1ydS0xOCIsIjYiOiJhZ2UtcnUtNiIsIlJVMCI6ImFnZS1ydS0wIiwiUlUxMiI6ImFnZS1ydS0xMiIsIlJVMTYiOiJhZ2UtcnUtMTYiLCJSVTE4IjoiYWdlLXJ1LTE4IiwiUlU2IjoiYWdlLXJ1LTYifSwiU0UiOnsiMCI6ImFnZS1zZS0wIiwiMTEiOiJhZ2Utc2UtMTEiLCIxNSI6ImFnZS1zZS0xNSIsIjciOiJhZ2Utc2UtNyIsIlNFMCI6ImFnZS1zZS0wIiwiU0UxMSI6ImFnZS1zZS0xMSIsIlNFMTUiOiJhZ2Utc2UtMTUiLCJTRTciOiJhZ2Utc2UtNyJ9LCJUVyI6eyIwIjoiYWdlLXR3LTAiLCIxMiI6ImFnZS10dy0xMiIsIjE1IjoiYWdlLXR3LTE1IiwiMTgiOiJhZ2UtdHctMTgiLCI2IjoiYWdlLXR3LTYiLCJUVzAiOiJhZ2UtdHctMCIsIlRXMTIiOiJhZ2UtdHctMTIiLCJUVzE1IjoiYWdlLXR3LTE1IiwiVFcxOCI6ImFnZS10dy0xOCIsIlRXNiI6ImFnZS10dy02In0sIlVTIjp7IkciOiJhZ2UtdXMtZyIsIk5DMTciOiJhZ2UtdXMtbmMxNyIsIlBHIjoiYWdlLXVzLXBnIiwiUEcxMyI6ImFnZS11cy1wZzEzIiwiUiI6ImFnZS11cy1yIiwiVFYxNCI6ImFnZS11cy10djE0IiwiVFZHIjoiYWdlLXVzLXR2LWciLCJUVk1BIjoiYWdlLXVzLXR2LW1hIiwiVFZQRyI6ImFnZS11cy10di1wZyIsIlRWWSI6ImFnZS11cy10di15IiwiVFZZNyI6ImFnZS11cy10di15NyIsIlVTRyI6ImFnZS11cy1nIiwiVVNOQzE3IjoiYWdlLXVzLW5jMTciLCJVU1BHIjoiYWdlLXVzLXBnIiwiVVNQRzEzIjoiYWdlLXVzLXBnMTMiLCJVU1IiOiJhZ2UtdXMtciJ9LCJVUyBUViI6eyJUVjE0IjoiYWdlLXVzLXR2MTQiLCJUVkciOiJhZ2UtdXMtdHYtZyIsIlRWTUEiOiJhZ2UtdXMtdHYtbWEiLCJUVlBHIjoiYWdlLXVzLXR2LXBnIiwiVFZZIjoiYWdlLXVzLXR2LXkiLCJUVlk3IjoiYWdlLXVzLXR2LXk3In19LCJjb3VudCI6MTE4LCJnZW5lcmljIjp7IjAiOiJhZ2UtMCIsIjEwIjoiYWdlLTEwIiwiMTIiOiJhZ2UtMTIiLCIxMyI6ImFnZS0xMyIsIjE0IjoiYWdlLTE0IiwiMTUiOiJhZ2UtMTUiLCIxNiI6ImFnZS0xNiIsIjE3IjoiYWdlLTE3IiwiMTgiOiJhZ2UtMTgiLCIxOSI6ImFnZS0xOSIsIjIxIjoiYWdlLTIxIiwiNiI6ImFnZS02IiwiNyI6ImFnZS03IiwiQUxMIjoiYWdlLWFsbCJ9LCJsYWJlbHMiOnsiYWdlLTAiOiIwKyIsImFnZS0xMCI6IjEwKyIsImFnZS0xMiI6IjEyKyIsImFnZS0xMyI6IjEzKyIsImFnZS0xNCI6IjE0KyIsImFnZS0xNSI6IjE1KyIsImFnZS0xNiI6IjE2KyIsImFnZS0xNyI6IjE3KyIsImFnZS0xOCI6IjE4KyIsImFnZS0xOSI6IjE5KyIsImFnZS0yMSI6IjIxKyIsImFnZS02IjoiNisiLCJhZ2UtNyI6IjcrIiwiYWdlLWFsbCI6IkFMTCIsImFnZS1ici0xMCI6IkJSIDEwIiwiYWdlLWJyLTEyIjoiQlIgMTIiLCJhZ2UtYnItMTQiOiJCUiAxNCIsImFnZS1ici0xNiI6IkJSIDE2IiwiYWdlLWJyLTE4IjoiQlIgMTgiLCJhZ2UtYnItbCI6IkJSIEwiLCJhZ2UtY2EtcWMtMTMiOiJRQyAxMysiLCJhZ2UtY2EtcWMtMTYiOiJRQyAxNisiLCJhZ2UtY2EtcWMtMTgiOiJRQyAxOCsiLCJhZ2UtY2EtcWMtZyI6IlFDIEciLCJhZ2UtZGUtZnNrMCI6IkZTSyAwIiwiYWdlLWRlLWZzazEyIjoiRlNLIDEyIiwiYWdlLWRlLWZzazE2IjoiRlNLIDE2IiwiYWdlLWRlLWZzazE4IjoiRlNLIDE4IiwiYWdlLWRlLWZzazYiOiJGU0sgNiIsImFnZS1lcy0xMiI6IkVTIDEyIiwiYWdlLWVzLTE2IjoiRVMgMTYiLCJhZ2UtZXMtMTgiOiJFUyAxOCIsImFnZS1lcy03IjoiRVMgNyIsImFnZS1lcy1hcHRhIjoiRVMgQVBUQSIsImFnZS1lcy14IjoiRVMgWCIsImFnZS1maS1rMTIiOiJGSSBLMTIiLCJhZ2UtZmktazE2IjoiRkkgSzE2IiwiYWdlLWZpLWsxOCI6IkZJIEsxOCIsImFnZS1maS1rNyI6IkZJIEs3IiwiYWdlLWZpLXMiOiJGSSBTIiwiYWdlLWZyLTEwIjoiRlIgMTArIiwiYWdlLWZyLTEyIjoiRlIgMTIrIiwiYWdlLWZyLTE2IjoiRlIgMTYrIiwiYWdlLWZyLTE4IjoiRlIgMTgrIiwiYWdlLWZyLWFsbCI6IkZSIEFMTCIsImFnZS1nci1rIjoiR1IgSyIsImFnZS1nci1rMTIiOiJHUiBLMTIiLCJhZ2UtZ3ItazE2IjoiR1IgSzE2IiwiYWdlLWdyLWsxOCI6IkdSIEsxOCIsImFnZS1nci1rOCI6IkdSIEs4IiwiYWdlLWhrLWkiOiJISyBJIiwiYWdlLWhrLWlpYSI6IkhLIElJQSIsImFnZS1oay1paWIiOiJISyBJSUIiLCJhZ2UtaGstaWlpIjoiSEsgSUlJIiwiYWdlLWlkLTEzIjoiSUQgMTMrIiwiYWdlLWlkLTE3IjoiSUQgMTcrIiwiYWdlLWlkLTIxIjoiSUQgMjErIiwiYWdlLWlkLXN1IjoiSUQgU1UiLCJhZ2UtaW4tYSI6IklOIEEiLCJhZ2UtaW4tcyI6IklOIFMiLCJhZ2UtaW4tdSI6IklOIFUiLCJhZ2UtaW4tdWExMyI6IlVBIDEzKyIsImFnZS1pbi11YTE2IjoiVUEgMTYrIiwiYWdlLWluLXVhNyI6IlVBIDcrIiwiYWdlLWpwLWciOiJKUCBHIiwiYWdlLWpwLXBnMTIiOiJKUCBQRzEyIiwiYWdlLWpwLXIxNSI6IkpQIFIxNSsiLCJhZ2UtanAtcjE4IjoiSlAgUjE4KyIsImFnZS1rci1hbGwiOiJLUiBBTEwiLCJhZ2Uta3IxMiI6IktSIDEyIiwiYWdlLWtyMTUiOiJLUiAxNSIsImFnZS1rcjE5IjoiS1IgMTkiLCJhZ2UtbGF0YW0tMTMiOiJMQVRBTSAxMysiLCJhZ2UtbGF0YW0tMTYiOiJMQVRBTSAxNisiLCJhZ2UtbGF0YW0tMTgiOiJMQVRBTSAxOCsiLCJhZ2UtbGF0YW0tYXRwIjoiTEFUQU0gQVRQIiwiYWdlLXBoLWciOiJQSCBHIiwiYWdlLXBoLXBnIjoiUEggUEciLCJhZ2UtcGgtcjEzIjoiUEggUi0xMyIsImFnZS1waC1yMTYiOiJQSCBSLTE2IiwiYWdlLXBoLXIxOCI6IlBIIFItMTgiLCJhZ2UtcGgteCI6IlBIIFgiLCJhZ2UtcGwtMCI6IlBMIDArIiwiYWdlLXBsLTEyIjoiUEwgMTIrIiwiYWdlLXBsLTE2IjoiUEwgMTYrIiwiYWdlLXBsLTE4IjoiUEwgMTgrIiwiYWdlLXBsLTciOiJQTCA3KyIsImFnZS1wdC1tMTIiOiJQVCBNLzEyIiwiYWdlLXB0LW0xNCI6IlBUIE0vMTQiLCJhZ2UtcHQtbTE2IjoiUFQgTS8xNiIsImFnZS1wdC1tMTgiOiJQVCBNLzE4IiwiYWdlLXB0LW0zIjoiUFQgTS8zIiwiYWdlLXB0LW02IjoiUFQgTS82IiwiYWdlLXJ1LTAiOiJSVSAwKyIsImFnZS1ydS0xMiI6IlJVIDEyKyIsImFnZS1ydS0xNiI6IlJVIDE2KyIsImFnZS1ydS0xOCI6IlJVIDE4KyIsImFnZS1ydS02IjoiUlUgNisiLCJhZ2Utc2UtMCI6IlNFIDArIiwiYWdlLXNlLTExIjoiU0UgMTErIiwiYWdlLXNlLTE1IjoiU0UgMTUrIiwiYWdlLXNlLTciOiJTRSA3KyIsImFnZS10dy0wIjoiVFcgMCsiLCJhZ2UtdHctMTIiOiJUVyAxMisiLCJhZ2UtdHctMTUiOiJUVyAxNSsiLCJhZ2UtdHctMTgiOiJUVyAxOCsiLCJhZ2UtdHctNiI6IlRXIDYrIiwiYWdlLXVzLWciOiJVUyBHIiwiYWdlLXVzLW5jMTciOiJVUyBOQy0xNyIsImFnZS11cy1wZyI6IlVTIFBHIiwiYWdlLXVzLXBnMTMiOiJVUyBQRy0xMyIsImFnZS11cy1yIjoiVVMgUiIsImFnZS11cy10di1nIjoiVFYtRyIsImFnZS11cy10di1tYSI6IlRWLU1BIiwiYWdlLXVzLXR2LXBnIjoiVFYtUEciLCJhZ2UtdXMtdHYteSI6IlRWLVkiLCJhZ2UtdXMtdHYteTciOiJUVi1ZNyIsImFnZS11cy10djE0IjoiVFYtMTQifSwidW5pcXVlIjp7IjExIjoiYWdlLXNlLTExIiwiMTQiOiJhZ2UtYnItMTQiLCIxNyI6ImFnZS1pZC0xNyIsIjE5IjoiYWdlLWtyMTkiLCIyMSI6ImFnZS1pZC0yMSIsIkEiOiJhZ2UtaW4tYSIsIkFQVEEiOiJhZ2UtZXMtYXB0YSIsIkFUUCI6ImFnZS1sYXRhbS1hdHAiLCJCUjEwIjoiYWdlLWJyLTEwIiwiQlIxMiI6ImFnZS1ici0xMiIsIkJSMTQiOiJhZ2UtYnItMTQiLCJCUjE2IjoiYWdlLWJyLTE2IiwiQlIxOCI6ImFnZS1ici0xOCIsIkJSTCI6ImFnZS1ici1sIiwiRVMxMiI6ImFnZS1lcy0xMiIsIkVTMTYiOiJhZ2UtZXMtMTYiLCJFUzE4IjoiYWdlLWVzLTE4IiwiRVM3IjoiYWdlLWVzLTciLCJFU0FQVEEiOiJhZ2UtZXMtYXB0YSIsIkVTWCI6ImFnZS1lcy14IiwiRklLMTIiOiJhZ2UtZmktazEyIiwiRklLMTYiOiJhZ2UtZmktazE2IiwiRklLMTgiOiJhZ2UtZmktazE4IiwiRklLNyI6ImFnZS1maS1rNyIsIkZJUyI6ImFnZS1maS1zIiwiRlIxMCI6ImFnZS1mci0xMCIsIkZSMTIiOiJhZ2UtZnItMTIiLCJGUjE2IjoiYWdlLWZyLTE2IiwiRlIxOCI6ImFnZS1mci0xOCIsIkZSQUxMIjoiYWdlLWZyLWFsbCIsIkZTSzAiOiJhZ2UtZGUtZnNrMCIsIkZTSzEyIjoiYWdlLWRlLWZzazEyIiwiRlNLMTYiOiJhZ2UtZGUtZnNrMTYiLCJGU0sxOCI6ImFnZS1kZS1mc2sxOCIsIkZTSzYiOiJhZ2UtZGUtZnNrNiIsIkdSSyI6ImFnZS1nci1rIiwiR1JLMTIiOiJhZ2UtZ3ItazEyIiwiR1JLMTYiOiJhZ2UtZ3ItazE2IiwiR1JLMTgiOiJhZ2UtZ3ItazE4IiwiR1JLOCI6ImFnZS1nci1rOCIsIkhLSSI6ImFnZS1oay1pIiwiSEtJSUEiOiJhZ2UtaGstaWlhIiwiSEtJSUIiOiJhZ2UtaGstaWliIiwiSEtJSUkiOiJhZ2UtaGstaWlpIiwiSSI6ImFnZS1oay1pIiwiSUQxMyI6ImFnZS1pZC0xMyIsIklEMTciOiJhZ2UtaWQtMTciLCJJRDIxIjoiYWdlLWlkLTIxIiwiSURTVSI6ImFnZS1pZC1zdSIsIklJQSI6ImFnZS1oay1paWEiLCJJSUIiOiJhZ2UtaGstaWliIiwiSUlJIjoiYWdlLWhrLWlpaSIsIklOQSI6ImFnZS1pbi1hIiwiSU5TIjoiYWdlLWluLXMiLCJJTlUiOiJhZ2UtaW4tdSIsIkpQRyI6ImFnZS1qcC1nIiwiSlBQRzEyIjoiYWdlLWpwLXBnMTIiLCJKUFIxNSI6ImFnZS1qcC1yMTUiLCJKUFIxOCI6ImFnZS1qcC1yMTgiLCJLIjoiYWdlLWdyLWsiLCJLNyI6ImFnZS1maS1rNyIsIks4IjoiYWdlLWdyLWs4IiwiS1IxMiI6ImFnZS1rcjEyIiwiS1IxNSI6ImFnZS1rcjE1IiwiS1IxOSI6ImFnZS1rcjE5IiwiS1JBTEwiOiJhZ2Uta3ItYWxsIiwiTCI6ImFnZS1ici1sIiwiTEFUQU0xMyI6ImFnZS1sYXRhbS0xMyIsIkxBVEFNMTYiOiJhZ2UtbGF0YW0tMTYiLCJMQVRBTTE4IjoiYWdlLWxhdGFtLTE4IiwiTEFUQU1BVFAiOiJhZ2UtbGF0YW0tYXRwIiwiTTEyIjoiYWdlLXB0LW0xMiIsIk0xNCI6ImFnZS1wdC1tMTQiLCJNMTYiOiJhZ2UtcHQtbTE2IiwiTTE4IjoiYWdlLXB0LW0xOCIsIk0zIjoiYWdlLXB0LW0zIiwiTTYiOiJhZ2UtcHQtbTYiLCJOQzE3IjoiYWdlLXVzLW5jMTciLCJQRzEyIjoiYWdlLWpwLXBnMTIiLCJQRzEzIjoiYWdlLXVzLXBnMTMiLCJQSEciOiJhZ2UtcGgtZyIsIlBIUEciOiJhZ2UtcGgtcGciLCJQSFIxMyI6ImFnZS1waC1yMTMiLCJQSFIxNiI6ImFnZS1waC1yMTYiLCJQSFIxOCI6ImFnZS1waC1yMTgiLCJQSFgiOiJhZ2UtcGgteCIsIlBMMCI6ImFnZS1wbC0wIiwiUEwxMiI6ImFnZS1wbC0xMiIsIlBMMTYiOiJhZ2UtcGwtMTYiLCJQTDE4IjoiYWdlLXBsLTE4IiwiUEw3IjoiYWdlLXBsLTciLCJQVE0xMiI6ImFnZS1wdC1tMTIiLCJQVE0xNCI6ImFnZS1wdC1tMTQiLCJQVE0xNiI6ImFnZS1wdC1tMTYiLCJQVE0xOCI6ImFnZS1wdC1tMTgiLCJQVE0zIjoiYWdlLXB0LW0zIiwiUFRNNiI6ImFnZS1wdC1tNiIsIlFDMTMiOiJhZ2UtY2EtcWMtMTMiLCJRQzE2IjoiYWdlLWNhLXFjLTE2IiwiUUMxOCI6ImFnZS1jYS1xYy0xOCIsIlFDRyI6ImFnZS1jYS1xYy1nIiwiUiI6ImFnZS11cy1yIiwiUjEzIjoiYWdlLXBoLXIxMyIsIlIxNSI6ImFnZS1qcC1yMTUiLCJSMTYiOiJhZ2UtcGgtcjE2IiwiUlUwIjoiYWdlLXJ1LTAiLCJSVTEyIjoiYWdlLXJ1LTEyIiwiUlUxNiI6ImFnZS1ydS0xNiIsIlJVMTgiOiJhZ2UtcnUtMTgiLCJSVTYiOiJhZ2UtcnUtNiIsIlNFMCI6ImFnZS1zZS0wIiwiU0UxMSI6ImFnZS1zZS0xMSIsIlNFMTUiOiJhZ2Utc2UtMTUiLCJTRTciOiJhZ2Utc2UtNyIsIlNVIjoiYWdlLWlkLXN1IiwiVFYxNCI6ImFnZS11cy10djE0IiwiVFZHIjoiYWdlLXVzLXR2LWciLCJUVk1BIjoiYWdlLXVzLXR2LW1hIiwiVFZQRyI6ImFnZS11cy10di1wZyIsIlRWWSI6ImFnZS11cy10di15IiwiVFZZNyI6ImFnZS11cy10di15NyIsIlRXMCI6ImFnZS10dy0wIiwiVFcxMiI6ImFnZS10dy0xMiIsIlRXMTUiOiJhZ2UtdHctMTUiLCJUVzE4IjoiYWdlLXR3LTE4IiwiVFc2IjoiYWdlLXR3LTYiLCJVIjoiYWdlLWluLXUiLCJVQTEzIjoiYWdlLWluLXVhMTMiLCJVQTE2IjoiYWdlLWluLXVhMTYiLCJVQTciOiJhZ2UtaW4tdWE3IiwiVVNHIjoiYWdlLXVzLWciLCJVU05DMTciOiJhZ2UtdXMtbmMxNyIsIlVTUEciOiJhZ2UtdXMtcGciLCJVU1BHMTMiOiJhZ2UtdXMtcGcxMyIsIlVTUiI6ImFnZS11cy1yIn19LCJpbXBsZW1lbnRhdGlvblJldmlzaW9uIjoiYWxsLXByb3ZpZGVycy1jbGllbnQtcHJvamVjdGlvbi1xdWFsaXR5LWhlaWdodC12MzkiLCJsYW5ndWFnZUZhbGxiYWNrIjoiVk8iLCJsYW5ndWFnZUZhbGxiYWNrQ29kZSI6ImVuIiwicHJvdmlkZXJJZCI6InNodXR0bGV0diIsInByb3ZpZGVyTGFuZ3VhZ2VNb2RlIjoidm8iLCJ0bWRiQ29yZUNhcGFiaWxpdHlSZXF1aXJlZCI6dHJ1ZSwidG1kYlRpbWVvdXRNcyI6MTIwMH0= */
/* NUVIO_GLOBAL_STREAM_PRESENTATION_V1:f9681985bd25 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function meaningful(v){var x=s(v);return x&&!/^(?:unknown|inconnue?|n\/?a|null|undefined|none|-+)$/i.test(x)}
function uniq(a){var o=[];(a||[]).forEach(function(v){if(v&&o.indexOf(v)<0)o.push(v)});return o}
function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
function streamPayload(v){var x=slot(v);if(x&&x.list&&x.list.length){var r=x.list[0];return !!(r&&typeof r==="object"&&(typeof r.url==="string"||r.url&&typeof r.url==="object"))}return false}
function asciiJson(v){var out="",n;for(var i=0;i<v.length;i++){n=v.charCodeAt(i);out+=n>127?"\\u"+("0000"+n.toString(16)).slice(-4):v.charAt(i)}return out}
function installJvmSafeStreamStringify(){try{var j=g&&g.JSON?g.JSON:(typeof JSON!=="undefined"?JSON:null);if(!j||typeof j.stringify!=="function"||j.stringify.__nuvioJvmSafeStreamStringify)return;var native=j.stringify;var wrapped=function(value,replacer,space){var raw=native.call(j,value,replacer,space);return typeof raw==="string"&&streamPayload(value)?asciiJson(raw):raw};wrapped.__nuvioJvmSafeStreamStringify=true;wrapped.__nuvioOriginal=native;j.stringify=wrapped}catch(_e){}}
function req(a){var f=a[0],q=f&&typeof f==="object"&&!Array.isArray(f)?Object.assign({},f):{tmdbId:f,mediaType:a[1],season:a[2],episode:a[3]};q.tmdbId=s(q.tmdbId||q.id||f).replace(/^tmdb:/i,"").split(":")[0];q.mediaType=s(q.mediaType||q.type||a[1]||"movie").toLowerCase();q.title=s(q.title||q.name||q.label);q.year=Number(q.year||0)||0;q.season=Number(q.season||a[2]||0)||0;q.episode=Number(q.episode||a[3]||0)||0;return q}
function urlFacts(r){var u=s(r&&r.url);if(!u)return"";try{u=decodeURIComponent(u)}catch(_e){}return u.replace(/[?#&=/_\\.\-]+/g," ")}
function obj(v){return v&&typeof v==="object"&&!Array.isArray(v)?v:null}
function firstObj(xs){for(var i=0;i<xs.length;i++){var x=obj(xs[i]);if(x)return x}return{}}
function firstArr(xs){for(var i=0;i<xs.length;i++)if(Array.isArray(xs[i])&&xs[i].length)return xs[i];return[]}
function firstVal(rows,keys){for(var i=0;i<rows.length;i++){var row=rows[i];if(!row)continue;for(var j=0;j<keys.length;j++){var v=row[keys[j]];if(v!==undefined&&v!==null&&s(v)!=="")return v}}return null}
function enrichPlayerFacts(r){if(!r||typeof r!=="object")return r;var out=Object.assign({},r),containers=[r.mediaInfo,r.media_info,r.playerInfo,r.player_info,r.playbackInfo,r.playback_info,r.probeInfo,r.probe_info,r.technicalInfo,r.technical_info,r.mediaMetadata,r.media_metadata].map(obj).filter(Boolean),video=firstObj([r.videoInfo,r.video_info,r.video].concat(containers.map(function(x){return x.videoInfo||x.video_info||x.video}))),audioRows=firstArr([r.audioTracks,r.audio_tracks,r.availableAudioTracks,r.available_audio_tracks].concat(containers.map(function(x){return x.audioTracks||x.audio_tracks}))),audio=firstObj([r.audioInfo,r.audio_info,r.audio].concat(containers.map(function(x){return x.audioInfo||x.audio_info||x.audio})).concat([audioRows[0]])),subs=firstArr([r.subtitleTracks,r.subtitle_tracks,r.subtitles,r.extCaptions,r.captions].concat(containers.map(function(x){return x.subtitleTracks||x.subtitle_tracks||x.subtitles})));function set(k,v){if(!meaningful(out[k])&&v!==undefined&&v!==null&&s(v)!=="")out[k]=v}set("codec",firstVal([video],["codec","codecName","videoCodec","video_codec"]));set("width",firstVal([video],["width","videoWidth","video_width","displayWidth"]));set("height",firstVal([video],["height","videoHeight","video_height","displayHeight"]));if(!meaningful(out.resolution)&&Number(out.width)>0&&Number(out.height)>0)out.resolution=Math.round(Number(out.width))+"x"+Math.round(Number(out.height));set("videoBitrate",firstVal([video],["videoBitrate","video_bitrate","bitrate","bitRate","bit_rate","bandwidth"]));set("audioCodec",firstVal([audio],["audioCodec","audio_codec","codec","codecName"]));set("audioChannels",firstVal([audio],["audioChannels","audio_channels","channels","channelCount","channel_count","channelLayout"]));set("audioSampleRate",firstVal([audio],["audioSampleRate","audio_sample_rate","sampleRate","sample_rate","samplingRate","sampling_rate"]));var playerAudioLanguage=firstVal([audio],["language","lang","languageCode","language_code","name","label"]);set("audioLanguage",playerAudioLanguage);if(!Array.isArray(out.audioTracks)&&audioRows.length)out.audioTracks=audioRows;else if(!Array.isArray(out.audioTracks)&&meaningful(playerAudioLanguage))out.audioTracks=[{language:playerAudioLanguage,codec:firstVal([audio],["audioCodec","audio_codec","codec","codecName"]),channels:firstVal([audio],["audioChannels","audio_channels","channels","channelCount","channel_count","channelLayout"]),sampleRate:firstVal([audio],["audioSampleRate","audio_sample_rate","sampleRate","sample_rate","samplingRate","sampling_rate"])}];if(!Array.isArray(out.subtitleTracks)&&subs.length)out.subtitleTracks=subs;return out}
function blob(r){return [r&&r.name,r&&r.title,r&&r.size,r&&r.description,r&&r.quality,r&&r.resolution,r&&r.height,r&&r.width,r&&r.label,r&&r.language,r&&r.codec,r&&r.videoCodec,r&&r.audio,r&&r.audioCodec,r&&r.audioChannels,r&&r.channels,r&&r.audioSampleRate,r&&r.sampleRate,r&&r.frameRate,r&&r.fps,r&&r.sourceType,r&&r.releaseType,r&&r.format,r&&r.type,r&&r.mimeType,r&&r.hdr,r&&r.videoTech,r&&r.bitDepth,r&&r.subtitles,r&&r.sourceLabel,r&&r.filename,r&&r.edition,r&&r.releaseGroup,r&&r.release_group,r&&r.videoBitrate,r&&r.bitrate,r&&r.container,r&&r.encode,r&&r.indexer,r&&r.network,urlFacts(r)].map(s).join(" ")}
/* historical token FULL[ ._-]?HD|FHD is intentionally not used to infer quality anymore */
function qualityFromDimensionsP(w,h){w=Number(w||0);h=Number(h||0);if(h>=4000||w>=7600)return"4320p";if(h>=2000||w>=3600)return"2160p";if(h>=1350)return"1440p";if(h>=900||w>=1800)return"1080p";if(h>=650||w>=1150)return"720p";if(h>=550)return"576p";if(h>=450||w>=800)return"480p";if(h>=330||w>=600)return"360p";if(h>=220||w>=400)return"240p";return""}
function qualityFromHeightP(h,w){return qualityFromDimensionsP(w,h)}
function qualityValueP(v){v=s(v);if(/^adaptive$/i.test(v))return"";if(/^540p$/i.test(v))return"480p";if(/^(?:4k|2160p)$/i.test(v))return"2160p";if(/^(?:4320|1440|1080|1080i|720|576|480|360|240)p?$/i.test(v))return v.toLowerCase();return""}
function quality(r){
  var bestQ="",bestRank=0,sawMaster=false;
  function consider(w,h){w=Number(w||0);h=Number(h||0);if(w<=0&&h<=0)return;var q=qualityFromDimensionsP(w,h),n=parseInt(q,10)||0;if(n>bestRank){bestRank=n;bestQ=q}}
  function considerText(v){v=s(v);if(!v)return;var m=/\d{2,5}\s*[xX×]\s*(\d{2,5})/.exec(v);if(m){consider(Number(m[1])||0,Number(m[2])||0);return}var q=/\b(4320|2160|1440|1080|720|576|540|480|360|240)P?\b/i.exec(v);if(q)consider(0,Number(q[1])||0)}
  var hm=Array.isArray(r&&r.hlsMasterResolutions)?r.hlsMasterResolutions:[],masterCount=0;
  for(var qi=0;qi<hm.length;qi++)if(s(hm[qi])){sawMaster=true;masterCount++}
  for(var qr=0;qr<hm.length;qr++)considerText(hm[qr]);
  var hq=Array.isArray(r&&r.hlsMasterQualities)?r.hlsMasterQualities:[];
  for(var qj=0;qj<hq.length;qj++){if(s(hq[qj]))sawMaster=true;considerText(hq[qj])}
  if(s(r&&r.hlsMasterMaxResolution)||s(r&&r.hlsMasterMaxQuality))sawMaster=true;
  considerText(r&&r.hlsMasterMaxResolution);considerText(r&&r.hlsMasterMaxQuality);
  if(bestQ)return bestQ;
  var measuredQ="",measuredRank=0;
  function considerMeasured(w,h){var q=qualityFromDimensionsP(w,h),n=parseInt(q,10)||0;if(n>measuredRank){measuredRank=n;measuredQ=q}}
  considerMeasured(Number(r&&r.width)||0,Number(r&&r.height)||0);
  var mres=s(r&&(r.measuredResolution||r.actualResolution||r.resolution)),rm=/(\d{2,5})\s*[xX×]\s*(\d{2,5})/.exec(mres);
  if(rm)considerMeasured(Number(rm[1])||0,Number(rm[2])||0);
  var mh=Number(r&&(r.measuredHeight||r.actualHeight||r.probeHeight||r.videoHeight||0))||0;
  if(mh>0){var mq=qualityFromHeightP(mh),mn=parseInt(mq,10)||0;if(mn>measuredRank){measuredRank=mn;measuredQ=mq}}
  if(measuredQ)return measuredQ;
  if(r&&r.adaptive===true||masterCount>1||sawMaster){
    var sq=qualityValueP(r&&(r.hlsMasterMaxQuality||r.sourceQuality||""));
    if(sq)return sq;
    return"";
  }
  if(meaningful(r&&r.quality)){var qv=qualityValueP(r.quality);if(qv)return qv}
  return"";
}
function language(r,meta,tracks){var original=languageCode(meta&&meta.originalLanguage),explicit=meaningful(r&&r.language)?s(r.language):"",u=explicit.toUpperCase();function isMulti(x){return /(?:^|[^A-Z0-9])MULTI(?:[- ]?AUDIO|LANG(?:UE)?S?)?(?:[^A-Z0-9]|$)|(?:^|[^A-Z0-9])DUAL(?:[- ]?AUDIO)?(?:[^A-Z0-9]|$)/.test(x)}function isVost(x){return /(?:^|[^A-Z0-9])VOSTFR(?:[^A-Z0-9]|$)|(?:^|[^A-Z0-9])VOST[ ._-]?FR(?:[^A-Z0-9]|$)|(?:^|[^A-Z0-9])VO[ ._-]?ST[ ._-]?FR(?:[^A-Z0-9]|$)/.test(x)}function isVo(x){return /(?:^|[^A-Z0-9])VO(?:[^A-Z0-9]|$)|(?:^|[^A-Z0-9])ORIGINAL(?:[ ._-]?(?:AUDIO|LANG(?:UAGE)?))?(?:[^A-Z0-9]|$)/.test(x)}if(isVost(u))return original||"";if(isMulti(u))return"";if(isVo(u))return original||"";var rows=Array.isArray(tracks)?tracks:[],audio=[];for(var i=0;i<rows.length;i++){if(String(rows[i]&&rows[i].role||"").toLowerCase()==="sub")continue;var tc=languageCode(rows[i]&&(rows[i].code||rows[i].tag||rows[i].label));if(tc&&audio.indexOf(tc)<0)audio.push(tc)}if(audio.length===1)return audio[0];if(audio.length>1)return"";var code=languageCode(explicit);if(code)return code;var groups=[r&&r.sourceLanguage,r&&r.source_language,r&&r.sourceLanguages,r&&r.source_languages];for(var j=0;j<groups.length;j++){var list=Array.isArray(groups[j])?groups[j]:[groups[j]];for(var z=0;z<list.length;z++){var sc=languageCode(list[z]);if(sc)return sc}}return""}
function detailedLanguage(r,fallback){
  var raw=s(r&&r.language),all=[raw,r&&r.languages,r&&r.languageTracks,r&&r.audioLanguage,r&&r.audioLanguages,r&&r.audioTracks,r&&r.sourceLanguage,r&&r.sourceLanguages,r&&r.sourceName,r&&r.sourceTitle,r&&r.sourceLabel].map(s).join(" ").toLowerCase().replace(/[_-]+/g," ").replace(/\s+/g," ").trim();
  var aliases=[["malayalam","ml"],["kannada","kn"],["bengali","bn"],["punjabi","pa"],["gujarati","gu"],["japanese","ja"],["english","en"],["telugu","te"],["marathi","mr"],["korean","ko"],["hindi","hi"],["tamil","ta"],["urdu","ur"],["portuguese","pt"],["spanish","es"],["german","de"],["italian","it"],["arabic","ar"],["russian","ru"],["turkish","tr"],["ml","ml"],["kn","kn"],["bn","bn"],["pa","pa"],["gu","gu"],["ja","ja"],["jpn","ja"],["en","en"],["eng","en"],["te","te"],["mr","mr"],["ko","ko"],["kor","ko"],["hi","hi"],["ta","ta"],["ur","ur"]];
  for(var i=0;i<aliases.length;i++){var token=aliases[i][0],rx=new RegExp("(?:^|[^a-z])"+token+"(?:[^a-z]|$)","i");if(rx.test(all))return aliases[i][1]}
  var direct=languageCode(raw);if(direct)return direct;
  return fallback||"";
}
function languageCode(v){var raw=s(v);if(/\bVFQ\b/i.test(raw)||/\bFR[-_ ]?CA\b/i.test(raw))return"fr-ca";var embedded=raw.match(/(?:^|[^a-z0-9])(fr[-_ ]?ch|pt[-_ ]?br|pt[-_ ]?pt|es[-_ ]?419|es[-_ ]?mx|zh[-_ ]?hk|zh[-_ ]?tw)(?:[^a-z0-9]|$)/i);if(embedded)return embedded[1].toLowerCase().replace(/[_ ]/g,"-");var k=raw.toLowerCase().replace(/_/g,"-").replace(/\s+/g," ").trim(),loc={"fr-ca":"fr-ca",vfq:"fr-ca","canadian french":"fr-ca","french canada":"fr-ca","fr-ch":"fr-ch","swiss french":"fr-ch","pt-br":"pt-br","brazilian portuguese":"pt-br","pt-pt":"pt-pt","european portuguese":"pt-pt","es-419":"es-419","latam spanish":"es-419","es-mx":"es-mx","mexican spanish":"es-mx","zh-hk":"zh-hk","hong kong chinese":"zh-hk","zh-tw":"zh-tw","traditional chinese":"zh-tw"},x=raw.toLowerCase().replace(/[_-]+/g," ").replace(/\([^)]*\)/g," ").replace(/\s+/g," ").trim(),a={en:"en",eng:"en",english:"en",fr:"fr",fra:"fr",fre:"fr",french:"fr",francais:"fr",français:"fr",vf:"fr",vff:"fr",de:"de",deu:"de",ger:"de",german:"de",es:"es",spa:"es",spanish:"es",bn:"bn",ben:"bn",bengali:"bn",pt:"pt",por:"pt",portuguese:"pt",bg:"bg",bul:"bg",bulgarian:"bg",zh:"zh",zho:"zh",chi:"zh",chinese:"zh",mandarin:"zh",ko:"ko",kor:"ko",korean:"ko",ar:"ar",ara:"ar",arabic:"ar",fi:"fi",fin:"fi",finnish:"fi",el:"el",ell:"el",gre:"el",greek:"el",hu:"hu",hun:"hu",hungarian:"hu",hi:"hi",hin:"hi",hindi:"hi",id:"id",ind:"id",indonesian:"id",fa:"fa",fas:"fa",per:"fa",persian:"fa",farsi:"fa",he:"he",heb:"he",hebrew:"he",it:"it",ita:"it",italian:"it",ja:"ja",jpn:"ja",japanese:"ja",ku:"ku",kur:"ku",kurdish:"ku",uz:"uz",uzb:"uz",uzbek:"uz",fil:"fil",filipino:"fil",tagalog:"fil",tgl:"fil",pl:"pl",pol:"pl",polish:"pl",ro:"ro",ron:"ro",rum:"ro",romanian:"ro",ru:"ru",rus:"ru",russian:"ru",sk:"sk",slk:"sk",slo:"sk",slovak:"sk",sv:"sv",swe:"sv",swedish:"sv",cs:"cs",ces:"cs",cze:"cs",czech:"cs",vi:"vi",vie:"vi",vietnamese:"vi",tr:"tr",tur:"tr",turkish:"tr",ta:"ta",tam:"ta",tamil:"ta",te:"te",tel:"te",telugu:"te",ml:"ml",mal:"ml",malayalam:"ml",kn:"kn",kan:"kn",kannada:"kn",pa:"pa",pan:"pa",punjabi:"pa",gu:"gu",guj:"gu",gujarati:"gu",mr:"mr",mar:"mr",marathi:"mr",ur:"ur",urd:"ur",urdu:"ur",yue:"yue",cantonese:"yue"};if(loc[k])return loc[k];if(a[x])return a[x];var first=x.split(" ")[0];return a[first]||""}
function languageName(code){return({en:"English",fr:"French",de:"German",es:"Spanish",bn:"Bengali",pt:"Portuguese",bg:"Bulgarian",zh:"Chinese",ko:"Korean",ar:"Arabic",fi:"Finnish",el:"Greek",hu:"Hungarian",hi:"Hindi",id:"Indonesian",fa:"Persian",he:"Hebrew",it:"Italian",ja:"Japanese",ku:"Kurdish",uz:"Uzbek",fil:"Filipino",pl:"Polish",ro:"Romanian",ru:"Russian",sk:"Slovak",sv:"Swedish",cs:"Czech",vi:"Vietnamese",tr:"Turkish",ta:"Tamil",te:"Telugu",ml:"Malayalam",kn:"Kannada",pa:"Punjabi",gu:"Gujarati",mr:"Marathi",ur:"Urdu",yue:"Cantonese","fr-ca":"French (Canada)","fr-ch":"French (Switzerland)","pt-br":"Portuguese (Brazil)","pt-pt":"Portuguese (Portugal)","es-419":"Spanish (Latin America)","es-mx":"Spanish (Mexico)","zh-hk":"Chinese (Hong Kong)","zh-tw":"Chinese (Taiwan)"})[code]||String(code||"").toUpperCase()}
function languageRole(v){var x=s(v).toLowerCase();if(/\b(?:original|original audio|native|vo)\b/.test(x))return"Original";if(/\b(?:dub|dubbed|doublage|vf|vff|vfq)\b/.test(x))return"Dub";if(/\b(?:sub|subtitle|subbed|vostfr|sous[- ]?titre)\b/.test(x))return"Sub";return""}
function subtitleSource(row){if(!row||typeof row!=="object")return"";var raw=s(row.source||row.origin||row.sourceType||row.source_type||row.kind);if(row.integrated===true||row.embedded===true||/\b(?:integrated|int[eé]gr[eé]|embedded|internal)\b/i.test(raw))return"Integrated";if(/\bexternal\b/i.test(raw))return"External";return raw}
function languageTracks(r,meta){var original=languageCode(meta&&meta.originalLanguage),out=[];function add(code,role,source){if(!code)return;var row={code:code,tag:code.toUpperCase(),label:languageName(code),role:role||null};if(source)row.source=source;for(var z=0;z<out.length;z++)if(out[z].code===row.code&&out[z].role===row.role&&s(out[z].source)===s(row.source))return;out.push(row)}var candidates=[r&&r.audioTracks,r&&r.audio_tracks,r&&r.audioLanguages,r&&r.audio_languages,r&&r.availableAudioTracks,r&&r.available_audio_tracks,r&&r.languages],rows=[];for(var ci=0;ci<candidates.length;ci++)if(Array.isArray(candidates[ci])&&candidates[ci].length){rows=candidates[ci];break}for(var i=0;i<rows.length;i++){var row=rows[i],value=typeof row==="string"?row:(row&&(row.language||row.lang||row.code||row.name||row.label||row.title)),code=languageCode(value),role=languageRole(typeof row==="string"?row:(row&&(row.role||row.kind||row.type||row.name||row.label)));if(code)add(code,role||(original?(code===original?"Original":"Dub"):""))}var explicit=meaningful(r&&r.language)?s(r.language):"",u=explicit.toUpperCase();if(!rows.length&&explicit){if(/\bVOSTFR\b/.test(u)){if(original)add(original,"Original");add("fr","Sub")}else if(/^(?:VO|ORIGINAL(?:[ ._-]?(?:AUDIO|LANG(?:UAGE)?))?)$/i.test(explicit)){if(original)add(original,"Original")}else if(/^(?:VFQ|FR[ ._-]?CA)$/i.test(explicit)){add("fr-ca",original==="fr-ca"?"Original":"Dub")}else if(/^(?:VF|VFF|FR|FRA|FRE|FRENCH|FRANCAIS|FRANÇAIS)$/i.test(explicit)){add("fr",original==="fr"?"Original":"Dub")}else if(/\bMULTI\b|\bDUAL(?:[- ]?AUDIO)?\b/i.test(explicit)){if(original)add(original,"Original")}else{explicit.split(/\s*(?:\/|,|\+|\||;)\s*/).forEach(function(part){var code=languageCode(part);if(code)add(code,languageRole(part)||(original?(code===original?"Original":"Dub"):""))})}}var subs=[];[r&&r.subtitles,r&&r.extCaptions,r&&r.captions,r&&r.hlsMasterSubtitleTracks,r&&r.subtitleTracks].forEach(function(rows){if(Array.isArray(rows))rows.forEach(function(row){subs.push(row)})});for(var j=0;j<subs.length;j++){var sr=subs[j],sv=typeof sr==="string"?sr:(sr&&(sr.language||sr.lanName||sr.langName||sr.lan||sr.lang||sr.code||sr.name||sr.label)),sc=languageCode(sv);if(sc)add(sc,"Sub",subtitleSource(sr))}if(/\bVOSTFR\b/i.test([r&&r.language,r&&r.description,r&&r.title].map(s).join(" ")))add("fr","Sub");return out}
function compactTrack(t){return t&&t.tag?t.tag+(t.role?" "+t.role:""):""}
function fullTrack(t){return t&&t.label?t.label+(t.role?" · "+t.role:"")+(t.source?" · "+t.source:""):""}
function codec(r){var v=meaningful(r&&(r.codec||r.videoCodec))?s(r.codec||r.videoCodec):blob(r),u=v.toUpperCase();if(/\b(?:HEVC|H[ ._-]?265|X265|HVC1|HEV1)\b/.test(u))return"HEVC";if(/\b(?:AV1|AV01)\b/.test(u))return"AV1";if(/\b(?:VP9|VP09)\b/.test(u))return"VP9";if(/\b(?:AVC|H[ ._-]?264|X264|AVC1)\b/.test(u))return"AVC";if(/\b(?:MPEG[ ._-]?2|MPEG2)\b/.test(u))return"MPEG-2";if(/\b(?:VC[ ._-]?1|WVC1)\b/.test(u))return"VC-1";if(/\b(?:MPEG[ ._-]?4[ ._-]?(?:PART[ ._-]?2|ASP)|XVID|DIVX)\b/.test(u))return"MPEG-4 Part 2";return meaningful(r&&(r.codec||r.videoCodec))?s(r.codec||r.videoCodec):""}
function audioFacts(r){var u=(s(r&&r.audio)+" "+blob(r)).toUpperCase(),tech=[],codec="",ch="",sr="",cm=u.match(/\b(7\.1|5\.1|2\.1|2\.0|1\.0)\b/);if(cm)ch=cm[1];else if(/\b(?:STEREO|2[ ._-]?CH)\b/.test(u))ch="2.0";else if(/\b(?:MONO|1[ ._-]?CH)\b/.test(u))ch="1.0";if(/\b(?:ATMOS|DOLBY ATMOS|E-?AC-?3[ ._-]?JOC)\b/.test(u))tech.push("Dolby Atmos");if(/\bDTS[: ._-]?X\b/.test(u))tech.push("DTS:X");if(/\bTRUE[ ._-]?HD\b/.test(u))codec="TrueHD";else if(/\b(?:E-?AC-?3|DDP|DD\+)\b/.test(u))codec="E-AC3";else if(/\bAC-?3\b/.test(u))codec="AC3";else if(/\bDTS[- ._]?HD[ ._-]?(?:MA|MASTER)\b/.test(u))codec="DTS-HD MA";else if(/\bDTS[- ._]?HD[ ._-]?(?:HRA|HIGH[ ._-]?RES)\b/.test(u))codec="DTS-HD HRA";else if(/\bDTS[- ]?HD\b/.test(u))codec="DTS-HD";else if(/\bDTS\b/.test(u))codec="DTS";else if(/\bAAC\b/.test(u))codec="AAC";else if(/\bFLAC\b/.test(u))codec="FLAC";else if(/\bLPCM\b/.test(u))codec="LPCM";else if(/\bPCM\b/.test(u))codec="PCM";else if(/\bOPUS\b/.test(u))codec="Opus";else if(/\bMP3\b/.test(u))codec="MP3";else if(/\bALAC\b/.test(u))codec="ALAC";var directSr=Number(r&&(r.audioSampleRate||r.audio_sample_rate||r.sampleRate||r.sample_rate)||0);if(directSr>=1000)directSr=directSr/1000;if([44.1,48,88.2,96,192].indexOf(directSr)>=0)sr=directSr+" kHz";else{var sm=u.match(/\b(44\.1|48|88\.2|96|192)\s*K?HZ\b/);if(sm)sr=sm[1]+" kHz";else{var hz=u.match(/\b(44100|48000|88200|96000|192000)\s*HZ\b/);if(hz)sr=(Number(hz[1])/1000)+" kHz"}}return{tech:uniq(tech),codec:codec,channels:ch,sampleRate:sr}}
function duration(r){var raw=r&&r.duration;if(typeof raw==="number"&&Number.isFinite(raw)&&raw>0)return raw>600?Math.round(raw/60):Math.round(raw);var d=s(raw),h=d.match(/(\d{1,2})\s*h(?:eures?)?\s*(\d{1,2})?/i);if(h)return Number(h[1])*60+Number(h[2]||0);var m=d.match(/(\d{1,4})\s*(?:min|minutes?)\b/i);if(m)return Number(m[1]);var x=blob(r).match(/\b(\d{1,3})\s*(?:min|minutes?)\b/i);return x?Number(x[1]):0}
function source(r){var raw=(s(r&&r.sourceType)+" "+s(r&&r.releaseType)+" "+blob(r)),u=raw.toUpperCase(),sourceType="",releaseType="";if(/\b(?:ULTRA[ ._-]?HD[ ._-]?BLU[ ._-]?RAY|UHD[ ._-]?BLU[ ._-]?RAY|UHD[ ._-]?BD)\b/.test(u))sourceType="ULTRA HD BLU-RAY";else if(/\bBDMV\b/.test(u))sourceType="BDMV";else if(/\b(?:BLU[- ]?RAY|BDRIP|BRRIP|BDREMUX)\b/.test(u))sourceType="BLU-RAY";else if(/\bWEB[- .]?DL\b/.test(u))sourceType="WEB-DL";else if(/\bWEB[- .]?RIP\b/.test(u))sourceType="WEBRIP";else if(/\bHDTV\b/.test(u))sourceType="HDTV";else if(/\bDVD[- .]?RIP\b/.test(u))sourceType="DVD RIP";else if(/\bDVD\b/.test(u))sourceType="DVD";else if(/\b(?:HD[ ._-]?CAM|CAMRIP|CAM)\b/.test(u))sourceType="CAM";else if(/\b(?:TELE[ ._-]?SYNC|TSRIP)\b/.test(u))sourceType="TELESYNC";else if(/\b(?:TELECINE|TCRIP)\b/.test(u))sourceType="TELECINE";if(/\bREMUX\b/.test(u))releaseType="REMUX";return{sourceType:sourceType||(meaningful(r&&r.sourceType)?s(r.sourceType):""),releaseType:releaseType||(meaningful(r&&r.releaseType)?s(r.releaseType):"")}}
function formatType(r){var v=meaningful(r&&(r.format||r.container||r.type||r.mimeType||r.contentType))?s(r.format||r.container||r.type||r.mimeType||r.contentType):"",u=v.toUpperCase();if(/(?:M3U8|HLS|MPEGURL)/.test(u))return"HLS";if(/(?:MPD|DASH)/.test(u))return"DASH";if(/\b(?:MATROSKA|MKV)\b/.test(u))return"MKV";if(/\b(?:MP4|M4V)\b/.test(u))return"MP4";if(/\bWEBM\b/.test(u))return"WEBM";if(/\bM2TS\b/.test(u))return"M2TS";if(/(?:MPEG[ ._-]?TS|MPEGTS|MP2T)/.test(u))return"MPEG-TS";var url=s(r&&r.url).split(/[?#]/)[0].toLowerCase();if(/\.m3u8$/.test(url))return"HLS";if(/\.mpd$/.test(url))return"DASH";if(/\.mp4$|\.m4v$/.test(url))return"MP4";if(/\.mkv$/.test(url))return"MKV";if(/\.webm$/.test(url))return"WEBM";if(/\.m2ts$/.test(url))return"M2TS";if(/\.ts$/.test(url))return"MPEG-TS";return v}
function videoFacts(r){var u=blob(r).toUpperCase(),tech=[],bit="";if(/\b(?:DOLBY VISION|DOVI)\b/.test(u))tech.push("Dolby Vision");if(/\bHDR10\+\b|\bHDR10 PLUS\b/.test(u))tech.push("HDR10+");else if(/\bHDR10\b/.test(u))tech.push("HDR10");else if(/\bHDR\b/.test(u))tech.push("HDR");if(/\bHLG\b/.test(u))tech.push("HLG");if(/\bSDR\b/.test(u))tech.push("SDR");if(/\bIMAX[ ._-]?ENHANCED\b/.test(u))tech.push("IMAX Enhanced");else if(/\bIMAX\b/.test(u))tech.push("IMAX");if(/\b3D\b|SBS|TAB/.test(u))tech.push("3D");if(/\b12[ ._-]?BIT\b/.test(u))bit="12bit";else if(/\b10[ ._-]?BIT\b|\bHI10P\b/.test(u))bit="10bit";else if(/\b8[ ._-]?BIT\b/.test(u))bit="8bit";return{tech:uniq(tech),bitDepth:bit}}
function frameRate(r){var u=blob(r).replace(/,/g,"."),m=u.match(/\b(23\.976|24(?:\.0+)?|25(?:\.0+)?|29\.97|30(?:\.0+)?|50(?:\.0+)?|59\.94|60(?:\.0+)?)\s*(?:FPS|HZ)?\b/i);if(!m)return"";var n=Number(m[1]);if(Math.abs(n-23.976)<.01)return"23.976 fps";if(Math.abs(n-29.97)<.01)return"29.97 fps";if(Math.abs(n-59.94)<.01)return"59.94 fps";return[24,25,30,50,60].indexOf(Math.round(n))>=0?Math.round(n)+" fps":""}
function bitrateValue(r){var v=r&&(r.videoBitrate||r.video_bitrate||r.bitrate||r.bitRate||r.bit_rate);if(!meaningful(v))return"";var raw=s(v).replace(",", "."),m=raw.match(/\d+(?:\.\d+)?/),n=m?Number(m[0]):NaN;if(!Number.isFinite(n)||n<=0)return s(v);if(typeof v==="number"||/\b(?:bps|bit\/s)\b/i.test(raw)||n>=100000)n=n/1000000;else if(/\b(?:kbps|kb\/s|kbit)\b/i.test(raw))n=n/1000;return (Math.round(n*10)/10).toFixed(1)+" Mbps"}
function subtitleFacts(r){var u=blob(r),out=[];function add(x){var c=languageCode(x);if(c)out.push("SUB "+c.toUpperCase())}if(/\bVOSTFR\b/i.test(u))out.push("SUB FR");var re=/\bSUB(?:TITLE)?S?[ ._-]?([A-Z]{2,3}(?:-[A-Z0-9]{2,3})?)\b/gi,m;while((m=re.exec(u))!==null)add(m[1]);[r&&r.subtitles,r&&r.extCaptions,r&&r.captions,r&&r.hlsMasterSubtitleTracks,r&&r.subtitleTracks].forEach(function(rows){if(!Array.isArray(rows))return;rows.forEach(function(row){add(typeof row==="string"?row:(row&&(row.language||row.lanName||row.langName||row.lan||row.lang||row.code||row.name||row.label)))})});if(/\bFORCED\b/i.test(u))out.push("FORCED");if(/\bSDH\b|\bCLOSED[ ]?CAPTION\b|\bCC\b/i.test(u))out.push("SDH");return uniq(out)}
function normalizeAgeValue(v){var u=s(v).toUpperCase().replace(/\s+/g," ").trim(),m=u.match(/^(?:AGE[ ._-]*)?(0|6|7|10|12|13|14|15|16|17|18|19|21)\+?$/);if(!u)return"";var fr=u.match(/^(?:-|INTERDIT\s+(?:AUX\s+)?MOINS\s+DE\s+)(10|12|16|18)\b/);if(fr)return fr[1]+"+";if(m)return m[1]+"+";return s(v)}
function age(r){var v=r&&(r.ageRating||r.certification||r.contentRating);return meaningful(v)?normalizeAgeValue(v):""}
function cleanProviderLabel(v){var x=s(v).replace(/\s*(?:[-|•:])\s*(?:unknown|inconnue?|n\/?a|null|undefined|none|-+)\s*$/i,"").trim();return meaningful(x)?x:""}
function providerName(r){var raw=cleanProviderLabel(r&&r.name),n=raw.split(/[|\n]/)[0].trim(),u=n.toUpperCase(),techRe=/(?:\b(?:8K|4K)\b|\b(?:4320|2160|1440|1080|720|576|480|360|240)(?:P|I)?\b|\b(?:VF|VFF|VFQ|VOSTFR|VO|MULTI|DUAL[ -]?AUDIO)\b|\b(?:HEVC|AVC|H[ ._-]?26[45]|X26[45]|AV1|VP9)\b|\b(?:WEB[ ._-]?DL|WEB[ ._-]?RIP|BLU[ ._-]?RAY|REMUX|HDR|DOLBY|DTS)\b)/,looksTechnical=techRe.test(u);var idName="",id=s(c.providerId).replace(/[-_]+/g," ");if(id)idName=id.replace(/\b\w/g,function(x){return x.toUpperCase()});var base=(n&&n.length<=40&&!looksTechnical)?n:(idName||"Source");var source=cleanProviderLabel(r&&(r.sourceLabel||r.server||r.sourceName));if(source&&source!==raw&&!techRe.test(source.toUpperCase())){source=source.replace(/\s*(?:[-|•:]\s*)?(?:Adaptive|4320p|2160p|1440p|1080p|720p|576p|540p|480p|360p|240p)\s*$/i,"").trim()||source;var lowerBase=base.toLowerCase(),lowerSource=source.toLowerCase();if(lowerSource!==lowerBase){if(lowerSource.indexOf(lowerBase)===0){}else base=base+" | "+source}}return base.slice(0,80)}
function fileSize(r){var v=s(r&&r.size);if(!meaningful(v))return"";var m=v.match(/\b\d+(?:[.,]\d+)?\s*(?:KB|MB|GB|TB)\b/i);return m?m[0]:""}
function qualityLabel(v){return v==="4320p"?"8K":v==="2160p"?"4K":s(v)}
function nuvioTvRuntimeCompat(){try{return typeof TextEncoder==="undefined"&&typeof TextDecoder==="undefined"&&typeof WebAssembly==="undefined"}catch(_e){return false}}
function nuvioTvCompatibleQuality(v){var q=s(v);if(!q)return"";if(nuvioTvRuntimeCompat()){if(q==="2160p")return"4K";if(q==="4320p")return"8K"}return q}
function nuvioTvFallbackLabel(f,r){var v=s(f&&f.format).toUpperCase();if(v)return v;var u=s(r&&r.url).split(/[?#]/)[0].toLowerCase();if(/\.m3u8?$/.test(u))return"HLS";if(/\.mpd$/.test(u))return"DASH";if(/\.mp4$|\.m4v$/.test(u))return"MP4";if(/\.mkv$/.test(u))return"MKV";if(/\.webm$/.test(u))return"WEBM";if(/\.ts$/.test(u))return"MPEG-TS";var t=s(r&&(r.type||r.mimeType||r.contentType)).toLowerCase();if(/m3u8|mpegurl|hls/.test(t))return"HLS";if(/dash|mpd/.test(t))return"DASH";if(/video\/mp4/.test(t))return"MP4";if(/matroska|mkv/.test(t))return"MKV";if(/webm/.test(t))return"WEBM";if(/mp2t|mpegts/.test(t))return"MPEG-TS";return"Video"}
function ageKey(v){return s(v).toUpperCase().replace(/[^A-Z0-9]+/g,"")}
function ageBadge(v,country){var cat=c.ageBadgeCatalog&&typeof c.ageBadgeCatalog==="object"?c.ageBadgeCatalog:{},key=ageKey(normalizeAgeValue(v)),ct=ageKey(country),by=cat.byCountry&&typeof cat.byCountry==="object"?cat.byCountry:{},generic=cat.generic&&typeof cat.generic==="object"?cat.generic:{},unique=cat.unique&&typeof cat.unique==="object"?cat.unique:{};if(ct&&by[ct]&&by[ct][key])return by[ct][key];if(unique[key])return unique[key];if(generic[key])return generic[key];return""}
function badgeIds(f){var ids=[],q={"4320p":"8k-ultra-hd","2160p":"4k-ultra-hd","1440p":"1440p","1080i":"1080i","1080p":"1080p-full-hd","720p":"720p-hd","576p":"576p","480p":"480p-sd","360p":"360p","240p":"240p"}[f.quality];if(q)ids.push(q);if(f.sourceType==="ULTRA HD BLU-RAY"&&f.releaseType==="REMUX")ids.push("uhd-remux");else if(f.sourceType==="BLU-RAY"&&f.releaseType==="REMUX")ids.push("blu-ray-remux");else{var src={"ULTRA HD BLU-RAY":"uhd-blu-ray","BLU-RAY":"blu-ray-disc","BDMV":"bdmv","WEB-DL":"webdl","WEBRIP":"webrip","HDTV":"hdtv","DVD RIP":"dvd-rip","DVD":"dvd","CAM":"cam","TELESYNC":"telesync","TELECINE":"telecine"}[f.sourceType];if(src)ids.push(src);if(f.releaseType==="REMUX")ids.push("remux")}var fm={"HLS":"hls","DASH":"dash","MKV":"mkv","MP4":"mp4","WEBM":"webm","MPEG-TS":"mpeg-ts","M2TS":"m2ts"}[f.format];if(fm)ids.push(fm);f.videoTech.forEach(function(v){var id={"Dolby Vision":"dolby-vision","HDR10+":"hdr10-plus","HDR10":"hdr10","HDR":"hdr","HLG":"hlg","SDR":"sdr","IMAX Enhanced":"imax-enhanced","IMAX":"imax","3D":"3d"}[v];if(id)ids.push(id)});var co={"HEVC":"hevc","AVC":"avc","AV1":"av1","VP9":"vp9","MPEG-2":"mpeg2","VC-1":"vc1","MPEG-4 Part 2":"mpeg4-part2"}[f.codec];if(co)ids.push(co);if(/^(?:8|10|12)bit$/.test(f.bitDepth||""))ids.push(f.bitDepth);var fr={"23.976 fps":"23.976fps","24 fps":"24fps","25 fps":"25fps","29.97 fps":"29.97fps","30 fps":"30fps","50 fps":"50fps","59.94 fps":"59.94fps","60 fps":"60fps"}[f.frameRate];if(fr)ids.push(fr);if(f.bitrate)ids.push("video-bitrate");(f.audioTech||[]).forEach(function(v){var id={"Dolby Atmos":"dolby-atmos","DTS:X":"dts-x"}[v];if(id)ids.push(id)});var ac={"TrueHD":"truehd","E-AC3":"dolby-digital-plus","AC3":"dolby-digital","DTS-HD MA":"dts-hd-master-audio","DTS-HD HRA":"dts-hd-hra","DTS-HD":"dts-hd","DTS":"dts","AAC":"aac","FLAC":"flac","LPCM":"lpcm","PCM":"pcm","Opus":"opus","MP3":"mp3","ALAC":"alac"}[f.audioCodec];if(ac)ids.push(ac);var ch={"7.1":"7.1","5.1":"5.1","2.1":"2.1","2.0":"2.0","1.0":"1.0"}[f.audioChannels];if(ch)ids.push(ch);var sr={"44.1 kHz":"44.1khz","48 kHz":"48khz","88.2 kHz":"88.2khz","96 kHz":"96khz","192 kHz":"192khz"}[f.audioSampleRate];if(sr)ids.push(sr);var tracks=Array.isArray(f.languageTracks)?f.languageTracks:[];for(var i=0;i<tracks.length;i++){var code=languageCode(tracks[i]&&(tracks[i].code||tracks[i].tag||tracks[i].label));if(code&&String(tracks[i].role||"").toLowerCase()!=="sub")ids.push("lang-"+code)}if(!tracks.length){var fallback=languageCode(f.language);if(fallback)ids.push("lang-"+fallback)}var ag=ageBadge(f.ageRating,f.ageRatingCountry);if(ag)ids.push(ag);return uniq(ids)}
function badgeLabels(f){var out=[];if(f.quality)out.push(qualityLabel(f.quality));if(f.sourceType==="ULTRA HD BLU-RAY"&&f.releaseType==="REMUX")out.push("UHD REMUX");else if(f.sourceType==="BLU-RAY"&&f.releaseType==="REMUX")out.push("BD REMUX");else{if(f.sourceType)out.push(f.sourceType);if(f.releaseType)out.push(f.releaseType)};if(f.format)out.push(f.format);out=out.concat(f.videoTech);if(f.codec)out.push(f.codec);if(f.bitDepth)out.push(f.bitDepth);if(f.frameRate)out.push(f.frameRate);if(f.bitrate)out.push(f.bitrate);out=out.concat(f.audioTech||[]);if(f.audioCodec)out.push(f.audioCodec);if(f.audioChannels)out.push(f.audioChannels);if(f.audioSampleRate)out.push(f.audioSampleRate);var tb=(f.languageTracks||[]).filter(function(t){return String(t&&t.role||"").toLowerCase()!=="sub"}).map(compactTrack).filter(Boolean);if(tb.length)out=out.concat(tb);else{var c=languageCode(f.language);if(c)out.push(c.toUpperCase())}if(f.duration)out.push(humanDuration(f.duration));if(f.ageRating)out.push(ageBadgeText(f));return uniq(out)}
function humanDuration(v){v=Number(v)||0;if(v<=0)return"";var h=Math.floor(v/60),m=v%60;return h?h+"h"+String(m).padStart(2,"0"):v+"min"}
function technicalLine(f,fs){var groups=[],video=[],audio=[],misc=[],src=f.sourceType==="ULTRA HD BLU-RAY"&&f.releaseType==="REMUX"?"UHD REMUX":f.sourceType==="BLU-RAY"&&f.releaseType==="REMUX"?"BD REMUX":f.sourceType+(f.releaseType?" "+f.releaseType:"");if(src)video.push(src);if(f.edition)video.push(f.edition);if(f.codec)video.push(f.codec+(f.bitDepth?" "+f.bitDepth:""));else if(f.bitDepth)video.push(f.bitDepth);if(f.resolution)video.push(f.resolution+(f.quality?" ("+f.quality+")":""));video=video.concat(f.videoTech||[]);if(f.frameRate)video.push(f.frameRate);if(f.format)video.push(f.format);if(video.length)groups.push("🎞️ "+uniq(video).join(" • "));audio=audio.concat(f.audioTech||[]);if(f.audioCodec)audio.push(f.audioCodec);if(f.audioChannels)audio.push(f.audioChannels);if(f.audioSampleRate)audio.push(f.audioSampleRate);if(audio.length)groups.push("🔊 "+uniq(audio).join(" • "));if(fs)misc.push("💾 "+fs);if(f.bitrate)misc.push("📶 "+f.bitrate);if(f.releaseGroup)misc.push("🏷️ "+f.releaseGroup);if(misc.length)groups.push(misc.join(" • "));return groups.join("  |  ")}
function ageBadgeText(f){var id=ageBadge(f&&f.ageRating,f&&f.ageRatingCountry),labels=c.ageBadgeCatalog&&c.ageBadgeCatalog.labels||{};return id&&labels[id]?s(labels[id]):s(f&&f.ageRating)}
function durationAgeLine(f){var out=[];if(f.duration)out.push("⏱ "+humanDuration(f.duration));if(f.ageRating)out.push("🔞 "+ageBadgeText(f));return out.join(" • ")}
function languageLine(f){var rows=f.languageTracks||[],audio=[],subs=[],subCodes={};for(var i=0;i<rows.length;i++){var row=rows[i]||{},role=String(row.role||"").toLowerCase();if(role==="sub"){var code=languageCode(row.code||row.tag||row.label);if(code)subCodes[code]=1;subs.push(row)}else if(row.label){audio.push(row.label+(row.role?" · "+row.role:""))}}var groups={};function addGroup(kind,label){if(!label)return;if(!groups[kind])groups[kind]=[];if(groups[kind].indexOf(label)<0)groups[kind].push(label)}for(var j=0;j<subs.length;j++){var sr=subs[j],src=s(sr.source).toLowerCase(),kind=/integrated|embedded|internal/.test(src)?"Int. Sub":/external/.test(src)?"Ext. Sub":"Sub";addGroup(kind,sr.label||languageName(languageCode(sr.code||sr.tag)))}(f.subtitles||[]).forEach(function(v){var m=s(v).match(/^SUB\s+([A-Z]{2,3}(?:-[A-Z0-9]{2,3})?)$/i),c=m?languageCode(m[1]):"";if(!c||!subCodes[c])addGroup("Sub",c?languageName(c):s(v))});var blocks=[];Object.keys(groups).forEach(function(k){if(groups[k].length)blocks.push("💬 "+k+" · "+groups[k].join(" · "))});if(audio.length||blocks.length)return"🌐 "+audio.concat(blocks).join(" • ");var code=languageCode(f.language),lang=code?languageName(code):"";return lang?"🌐 "+lang:""}
async function cacheValue(key){try{var cache=g&&g.__nuvioTmdbMetadataCacheV1;if(cache&&Object.prototype.hasOwnProperty.call(cache,key))return await cache[key]}catch(_e){}return null}
function certification(d,kind){var rows=kind==="movie"?(d&&d.release_dates&&d.release_dates.results):(d&&d.content_ratings&&d.content_ratings.results);if(!Array.isArray(rows))return{value:"",country:""};var row=rows.find(function(x){return s(x&&x.iso_3166_1).toUpperCase()==="FR"})||rows.find(function(x){return s(x&&x.iso_3166_1).toUpperCase()==="US"})||rows[0];if(!row)return{value:"",country:""};var country=s(row.iso_3166_1).toUpperCase();if(kind==="movie"){var releases=Array.isArray(row.release_dates)?row.release_dates:[];for(var i=0;i<releases.length;i++){var v=s(releases[i]&&releases[i].certification);if(v)return{value:v,country:country}}return{value:"",country:country}}return{value:s(row.rating),country:country}}
/* NUVIO_PRESENTATION_REUSE_MEDIA_CONTEXT_TMDB_V1 */
function contextTmdb(q,kind){try{var ctx=g&&g.__nuvioMediaContext;if(!ctx||typeof ctx!=="object"||!ctx.tmdbMetadata)return null;if(s(ctx.tmdbId)!==s(q.tmdbId))return null;var ns=s(ctx.tmdbNamespace).toLowerCase();if(ns&&ns!==kind)return null;return ctx.tmdbMetadata}catch(_e){return null}}
async function coreTmdb(q){if(!/^\d+$/.test(q.tmdbId||""))return null;var kind=(q.mediaType==="tv"||q.mediaType==="series"||q.mediaType==="anime")?"tv":"movie",result=null,d=contextTmdb(q,kind),ep=null,needsEpisode=kind==="tv"&&q.season>0&&q.episode>0;if(!d){var cached=await cacheValue(kind+":"+s(q.tmdbId));d=cached&&cached.metadata?cached.metadata:cached&&cached.value?cached.value:cached||null}if(needsEpisode){var cachedEpisode=await cacheValue("episode:tv:"+s(q.tmdbId)+":"+q.season+":"+q.episode+":fr-FR");ep=cachedEpisode&&cachedEpisode.metadata?cachedEpisode.metadata:cachedEpisode&&cachedEpisode.value?cachedEpisode.value:cachedEpisode||null}if(!d||(needsEpisode&&!ep)){try{var getter=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function")result=await getter({tmdbId:q.tmdbId,mediaType:kind,tmdbNamespace:kind,season:q.season,episode:q.episode})}catch(_e){}if(result&&result.state==="ok"){if(!d)d=result.metadata||null;if(!ep)ep=result.episodeMetadata||null}}if(!d)return null;var date=s(d.release_date||d.first_air_date),runtime=Number(d.runtime||0);if(ep&&Number(ep.runtime||0)>0)runtime=Number(ep.runtime||0);else if(!runtime&&Array.isArray(d.episode_run_time)&&d.episode_run_time.length)runtime=Number(d.episode_run_time[0]||0);var cert=certification(d,kind);return{title:s(d.title||d.name||q.title),year:Number((date.match(/(?:19|20)\d{2}/)||[])[0]||q.year||0)||0,runtime:runtime>0?Math.round(runtime):0,age:s(cert&&cert.value),ageCountry:s(cert&&cert.country).toUpperCase(),originalLanguage:s(d.original_language||d.originalLanguage)}}
function mediaLine(meta,q){var mt=meta&&meaningful(meta.title)?s(meta.title):"",qt=meaningful(q&&q.title)?s(q.title):"",title=mt||qt,year=Number((meta&&meta.year)||q.year||0)||0,parts=[];if(title)parts.push(title);if(year)parts.push(String(year));if((q.mediaType==="tv"||q.mediaType==="series"||q.mediaType==="anime")&&(q.season>0||q.episode>0))parts.push("S"+String(q.season||0).padStart(2,"0")+"E"+String(q.episode||0).padStart(2,"0"));return parts.join(" • ")}
function expandHlsVariantRows(r){
  if(!r||typeof r!=="object")return [r];
  if(r.hlsMasterExternalAudio===true)return [r];
  var matrix=Array.isArray(r.hlsMasterVariantMatrix)?r.hlsMasterVariantMatrix:[];
  if(matrix.length<2)return [r];
  var out=[],seen={};
  for(var i=0;i<matrix.length;i++){
    var entry=matrix[i];if(!entry||typeof entry!=="object")continue;
    var url=s(entry.url);
    if(!url||seen[url+"|"+s(entry.quality)+"|"+s(entry.resolution)])continue;
    var q=s(qualityValueP(entry.quality)||qualityFromDimensionsP(entry.width,entry.height)||qualityFromHeightP(entry.height,entry.width))||"HD";
    if(q==="Adaptive")continue;
    seen[url+"|"+s(entry.quality)+"|"+s(entry.resolution)]=1;
    var row=Object.assign({},r);
    delete row.adaptive;delete row.hlsMasterQualities;delete row.hlsMasterResolutions;delete row.hlsMasterVariantMatrix;delete row.hlsMasterVariantCount;
    delete row.hlsMasterMaxQuality;delete row.hlsMasterMaxResolution;delete row.hlsMasterMaxBandwidth;
    delete row.measuredHeight;delete row.actualHeight;delete row.probeHeight;delete row.videoHeight;delete row.measuredResolution;delete row.actualResolution;delete row.qualityMeasured;
    row.url=url;row.quality=q;row.sourceQuality=q;
    if(entry.resolution)row.resolution=s(entry.resolution);else if(Number(entry.width)>0&&Number(entry.height)>0)row.resolution=Number(entry.width)+"x"+Number(entry.height);else delete row.resolution;
    if(Number(entry.width)>0)row.width=Number(entry.width);else delete row.width;
    if(Number(entry.height)>0)row.height=Number(entry.height);else delete row.height;
    if(Number(entry.bandwidth)>0)row.bitrateMbps=Math.round((Number(entry.bandwidth)/1000000)*1000)/1000;
    row.type="hls";row.format="m3u8";row.mimeType="application/vnd.apple.mpegurl";row.isDirect=true;
    row.hlsFixedVariant=true;
    if(/^data:/i.test(url))row.__nuvioFixedVariantHlsV1=true;else delete row.__nuvioFixedVariantHlsV1;
    out.push(row);
  }
  return out.length?out:[r];
}
function present(r,meta,q){if(!r||typeof r!=="object")return r;r=enrichPlayerFacts(r);var out=Object.assign({},r),au=audioFacts(r),so=source(r),vf=videoFacts(r),tracks=languageTracks(r,meta),f={quality:quality(r),language:language(r,meta,tracks),originalLanguage:languageCode(meta&&meta.originalLanguage),languageTracks:tracks,codec:codec(r),audioTech:au.tech,audioCodec:au.codec,audioChannels:au.channels,audioSampleRate:au.sampleRate,frameRate:frameRate(r),duration:duration(r)||(meta&&meta.runtime)||0,sourceType:so.sourceType,releaseType:so.releaseType,format:formatType(r),videoTech:vf.tech,bitDepth:vf.bitDepth,subtitles:subtitleFacts(r),ageRating:normalizeAgeValue(age(r)||(meta&&meta.age)||""),ageRatingCountry:s(r&&(r.ageRatingCountry||r.certificationCountry||r.contentRatingCountry)||(meta&&meta.ageCountry)||"").toUpperCase(),edition:meaningful(r&&r.edition)?s(r.edition):"",releaseGroup:meaningful(r&&(r.releaseGroup||r.release_group))?s(r.releaseGroup||r.release_group):"",bitrate:bitrateValue(r),resolution:meaningful(r&&r.resolution)?s(r.resolution):""};var tvQuality=nuvioTvCompatibleQuality(f.quality),tvFallback="";if(!tvQuality&&nuvioTvRuntimeCompat()){tvFallback=nuvioTvFallbackLabel(f,r);if(tvFallback)tvQuality=tvFallback}if(tvQuality)out.quality=tvQuality;else if("quality" in out)delete out.quality;if(!f.quality&&("resolution" in out)&&!meaningful(out.resolution))delete out.resolution;var audioLanguageCodes=uniq((f.languageTracks||[]).filter(function(track){return track&&s(track.role).toLowerCase()!=="sub"}).map(function(track){return languageCode(track.code||track.language||track.label)}).filter(Boolean)),languageDetailValue=audioLanguageCodes.length>1?"":detailedLanguage(r,f.language);if(audioLanguageCodes.length>1)f.language="";else if(languageDetailValue)f.language=languageDetailValue;out.language=f.language||null;out.originalLanguage=f.originalLanguage||null;out.languageTracks=f.languageTracks||[];if(f.codec)out.codec=f.codec;if(f.resolution)out.resolution=f.resolution;var audioCombined=uniq((f.audioTech||[]).concat([f.audioCodec,f.audioChannels,f.audioSampleRate].filter(Boolean))).join(" ");if(audioCombined)out.audio=audioCombined;if(f.duration)out.duration=f.duration;if(f.sourceType)out.sourceType=f.sourceType;if(f.releaseType)out.releaseType=f.releaseType;if(f.format)out.format=f.format;if(f.ageRating)out.ageRating=f.ageRating;if(f.ageRatingCountry)out.ageRatingCountry=f.ageRatingCountry;out.badgeIds=badgeIds(f);out.displayBadges=badgeLabels(f);out.presentationFacts=f;var provider=providerName(r),media=mediaLine(meta,q),fs=fileSize(r),technical=technicalLine(f,fs),timing=durationAgeLine(f),lang=languageLine(f),lines=[];if(media)lines.push(((q.mediaType==="tv"||q.mediaType==="series"||q.mediaType==="anime")?"📺 ":"🎬 ")+media);if(timing)lines.push(timing);if(lang)lines.push(lang);if(technical)lines.push(technical);out.title=provider+(f.quality?" - "+qualityLabel(f.quality):"");out.name=out.title;if(!f.quality&&tvFallback){out.title=provider+" - "+tvFallback;out.name=out.title}out.description=lines.join("\n");if(out.description)out.size=out.description;else if(fs)out.size=fs;else if("size" in out)delete out.size;return out}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalStreamPresentationV1)return false;var native=o[k];var wrap=async function(){var q=req(arguments),v=await native.apply(this,arguments),x=slot(v);if(!x||!x.list.length)return v;var meta=null;try{meta=await coreTmdb(q)}catch(_e){}var expanded=[];x.list.forEach(function(r){expandHlsVariantRows(r).forEach(function(variant){expanded.push(present(variant,meta,q))})});return rebuild(v,x,expanded)};wrap.__nuvioGlobalStreamPresentationV1=true;o[k]=wrap;return true}
installJvmSafeStreamStringify();
var ok=false;try{if(typeof module!=="undefined"&&module.exports){ok=install(module.exports,"getStreams")||install(module.exports,"streams")}}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,{"providerId":"shuttletv","providerLanguageMode":"vo","languageFallback":"VO","languageFallbackCode":"en","tmdbCoreCapabilityRequired":true,"tmdbTimeoutMs":1200,"ageBadgeCatalog":{"generic":{"0":"age-0","10":"age-10","12":"age-12","13":"age-13","14":"age-14","15":"age-15","16":"age-16","17":"age-17","18":"age-18","19":"age-19","21":"age-21","6":"age-6","7":"age-7","ALL":"age-all"},"byCountry":{"BR":{"10":"age-br-10","12":"age-br-12","14":"age-br-14","16":"age-br-16","18":"age-br-18","BR10":"age-br-10","BR12":"age-br-12","BR14":"age-br-14","BR16":"age-br-16","BR18":"age-br-18","BRL":"age-br-l","L":"age-br-l"},"CA":{"13":"age-ca-qc-13","16":"age-ca-qc-16","18":"age-ca-qc-18","G":"age-ca-qc-g","QC13":"age-ca-qc-13","QC16":"age-ca-qc-16","QC18":"age-ca-qc-18","QCG":"age-ca-qc-g"},"CA-QC":{"13":"age-ca-qc-13","16":"age-ca-qc-16","18":"age-ca-qc-18","G":"age-ca-qc-g","QC13":"age-ca-qc-13","QC16":"age-ca-qc-16","QC18":"age-ca-qc-18","QCG":"age-ca-qc-g"},"DE":{"FSK0":"age-de-fsk0","FSK12":"age-de-fsk12","FSK16":"age-de-fsk16","FSK18":"age-de-fsk18","FSK6":"age-de-fsk6"},"ES":{"12":"age-es-12","16":"age-es-16","18":"age-es-18","7":"age-es-7","APTA":"age-es-apta","ES12":"age-es-12","ES16":"age-es-16","ES18":"age-es-18","ES7":"age-es-7","ESAPTA":"age-es-apta","ESX":"age-es-x","X":"age-es-x"},"FI":{"FIK12":"age-fi-k12","FIK16":"age-fi-k16","FIK18":"age-fi-k18","FIK7":"age-fi-k7","FIS":"age-fi-s","K12":"age-fi-k12","K16":"age-fi-k16","K18":"age-fi-k18","K7":"age-fi-k7","S":"age-fi-s"},"FR":{"10":"age-fr-10","12":"age-fr-12","16":"age-fr-16","18":"age-fr-18","ALL":"age-fr-all","FR10":"age-fr-10","FR12":"age-fr-12","FR16":"age-fr-16","FR18":"age-fr-18","FRALL":"age-fr-all"},"GR":{"GRK":"age-gr-k","GRK12":"age-gr-k12","GRK16":"age-gr-k16","GRK18":"age-gr-k18","GRK8":"age-gr-k8","K":"age-gr-k","K12":"age-gr-k12","K16":"age-gr-k16","K18":"age-gr-k18","K8":"age-gr-k8"},"HK":{"HKI":"age-hk-i","HKIIA":"age-hk-iia","HKIIB":"age-hk-iib","HKIII":"age-hk-iii","I":"age-hk-i","IIA":"age-hk-iia","IIB":"age-hk-iib","III":"age-hk-iii"},"ID":{"13":"age-id-13","17":"age-id-17","21":"age-id-21","ID13":"age-id-13","ID17":"age-id-17","ID21":"age-id-21","IDSU":"age-id-su","SU":"age-id-su"},"IN":{"A":"age-in-a","INA":"age-in-a","INS":"age-in-s","INU":"age-in-u","S":"age-in-s","U":"age-in-u","UA13":"age-in-ua13","UA16":"age-in-ua16","UA7":"age-in-ua7"},"JP":{"G":"age-jp-g","JPG":"age-jp-g","JPPG12":"age-jp-pg12","JPR15":"age-jp-r15","JPR18":"age-jp-r18","PG12":"age-jp-pg12","R15":"age-jp-r15","R18":"age-jp-r18"},"KR":{"12":"age-kr12","15":"age-kr15","19":"age-kr19","ALL":"age-kr-all","KR12":"age-kr12","KR15":"age-kr15","KR19":"age-kr19","KRALL":"age-kr-all"},"LATAM":{"13":"age-latam-13","16":"age-latam-16","18":"age-latam-18","ATP":"age-latam-atp","LATAM13":"age-latam-13","LATAM16":"age-latam-16","LATAM18":"age-latam-18","LATAMATP":"age-latam-atp"},"PH":{"G":"age-ph-g","PG":"age-ph-pg","PHG":"age-ph-g","PHPG":"age-ph-pg","PHR13":"age-ph-r13","PHR16":"age-ph-r16","PHR18":"age-ph-r18","PHX":"age-ph-x","R13":"age-ph-r13","R16":"age-ph-r16","R18":"age-ph-r18","X":"age-ph-x"},"PL":{"0":"age-pl-0","12":"age-pl-12","16":"age-pl-16","18":"age-pl-18","7":"age-pl-7","PL0":"age-pl-0","PL12":"age-pl-12","PL16":"age-pl-16","PL18":"age-pl-18","PL7":"age-pl-7"},"PT":{"M12":"age-pt-m12","M14":"age-pt-m14","M16":"age-pt-m16","M18":"age-pt-m18","M3":"age-pt-m3","M6":"age-pt-m6","PTM12":"age-pt-m12","PTM14":"age-pt-m14","PTM16":"age-pt-m16","PTM18":"age-pt-m18","PTM3":"age-pt-m3","PTM6":"age-pt-m6"},"QC":{"13":"age-ca-qc-13","16":"age-ca-qc-16","18":"age-ca-qc-18","G":"age-ca-qc-g","QC13":"age-ca-qc-13","QC16":"age-ca-qc-16","QC18":"age-ca-qc-18","QCG":"age-ca-qc-g"},"RU":{"0":"age-ru-0","12":"age-ru-12","16":"age-ru-16","18":"age-ru-18","6":"age-ru-6","RU0":"age-ru-0","RU12":"age-ru-12","RU16":"age-ru-16","RU18":"age-ru-18","RU6":"age-ru-6"},"SE":{"0":"age-se-0","11":"age-se-11","15":"age-se-15","7":"age-se-7","SE0":"age-se-0","SE11":"age-se-11","SE15":"age-se-15","SE7":"age-se-7"},"TW":{"0":"age-tw-0","12":"age-tw-12","15":"age-tw-15","18":"age-tw-18","6":"age-tw-6","TW0":"age-tw-0","TW12":"age-tw-12","TW15":"age-tw-15","TW18":"age-tw-18","TW6":"age-tw-6"},"US":{"G":"age-us-g","NC17":"age-us-nc17","PG":"age-us-pg","PG13":"age-us-pg13","R":"age-us-r","TV14":"age-us-tv14","TVG":"age-us-tv-g","TVMA":"age-us-tv-ma","TVPG":"age-us-tv-pg","TVY":"age-us-tv-y","TVY7":"age-us-tv-y7","USG":"age-us-g","USNC17":"age-us-nc17","USPG":"age-us-pg","USPG13":"age-us-pg13","USR":"age-us-r"},"US TV":{"TV14":"age-us-tv14","TVG":"age-us-tv-g","TVMA":"age-us-tv-ma","TVPG":"age-us-tv-pg","TVY":"age-us-tv-y","TVY7":"age-us-tv-y7"}},"unique":{"11":"age-se-11","14":"age-br-14","17":"age-id-17","19":"age-kr19","21":"age-id-21","A":"age-in-a","APTA":"age-es-apta","ATP":"age-latam-atp","BR10":"age-br-10","BR12":"age-br-12","BR14":"age-br-14","BR16":"age-br-16","BR18":"age-br-18","BRL":"age-br-l","ES12":"age-es-12","ES16":"age-es-16","ES18":"age-es-18","ES7":"age-es-7","ESAPTA":"age-es-apta","ESX":"age-es-x","FIK12":"age-fi-k12","FIK16":"age-fi-k16","FIK18":"age-fi-k18","FIK7":"age-fi-k7","FIS":"age-fi-s","FR10":"age-fr-10","FR12":"age-fr-12","FR16":"age-fr-16","FR18":"age-fr-18","FRALL":"age-fr-all","FSK0":"age-de-fsk0","FSK12":"age-de-fsk12","FSK16":"age-de-fsk16","FSK18":"age-de-fsk18","FSK6":"age-de-fsk6","GRK":"age-gr-k","GRK12":"age-gr-k12","GRK16":"age-gr-k16","GRK18":"age-gr-k18","GRK8":"age-gr-k8","HKI":"age-hk-i","HKIIA":"age-hk-iia","HKIIB":"age-hk-iib","HKIII":"age-hk-iii","I":"age-hk-i","ID13":"age-id-13","ID17":"age-id-17","ID21":"age-id-21","IDSU":"age-id-su","IIA":"age-hk-iia","IIB":"age-hk-iib","III":"age-hk-iii","INA":"age-in-a","INS":"age-in-s","INU":"age-in-u","JPG":"age-jp-g","JPPG12":"age-jp-pg12","JPR15":"age-jp-r15","JPR18":"age-jp-r18","K":"age-gr-k","K7":"age-fi-k7","K8":"age-gr-k8","KR12":"age-kr12","KR15":"age-kr15","KR19":"age-kr19","KRALL":"age-kr-all","L":"age-br-l","LATAM13":"age-latam-13","LATAM16":"age-latam-16","LATAM18":"age-latam-18","LATAMATP":"age-latam-atp","M12":"age-pt-m12","M14":"age-pt-m14","M16":"age-pt-m16","M18":"age-pt-m18","M3":"age-pt-m3","M6":"age-pt-m6","NC17":"age-us-nc17","PG12":"age-jp-pg12","PG13":"age-us-pg13","PHG":"age-ph-g","PHPG":"age-ph-pg","PHR13":"age-ph-r13","PHR16":"age-ph-r16","PHR18":"age-ph-r18","PHX":"age-ph-x","PL0":"age-pl-0","PL12":"age-pl-12","PL16":"age-pl-16","PL18":"age-pl-18","PL7":"age-pl-7","PTM12":"age-pt-m12","PTM14":"age-pt-m14","PTM16":"age-pt-m16","PTM18":"age-pt-m18","PTM3":"age-pt-m3","PTM6":"age-pt-m6","QC13":"age-ca-qc-13","QC16":"age-ca-qc-16","QC18":"age-ca-qc-18","QCG":"age-ca-qc-g","R":"age-us-r","R13":"age-ph-r13","R15":"age-jp-r15","R16":"age-ph-r16","RU0":"age-ru-0","RU12":"age-ru-12","RU16":"age-ru-16","RU18":"age-ru-18","RU6":"age-ru-6","SE0":"age-se-0","SE11":"age-se-11","SE15":"age-se-15","SE7":"age-se-7","SU":"age-id-su","TV14":"age-us-tv14","TVG":"age-us-tv-g","TVMA":"age-us-tv-ma","TVPG":"age-us-tv-pg","TVY":"age-us-tv-y","TVY7":"age-us-tv-y7","TW0":"age-tw-0","TW12":"age-tw-12","TW15":"age-tw-15","TW18":"age-tw-18","TW6":"age-tw-6","U":"age-in-u","UA13":"age-in-ua13","UA16":"age-in-ua16","UA7":"age-in-ua7","USG":"age-us-g","USNC17":"age-us-nc17","USPG":"age-us-pg","USPG13":"age-us-pg13","USR":"age-us-r"},"labels":{"age-0":"0+","age-10":"10+","age-12":"12+","age-13":"13+","age-14":"14+","age-15":"15+","age-16":"16+","age-17":"17+","age-18":"18+","age-19":"19+","age-21":"21+","age-6":"6+","age-7":"7+","age-all":"ALL","age-br-10":"BR 10","age-br-12":"BR 12","age-br-14":"BR 14","age-br-16":"BR 16","age-br-18":"BR 18","age-br-l":"BR L","age-ca-qc-13":"QC 13+","age-ca-qc-16":"QC 16+","age-ca-qc-18":"QC 18+","age-ca-qc-g":"QC G","age-de-fsk0":"FSK 0","age-de-fsk12":"FSK 12","age-de-fsk16":"FSK 16","age-de-fsk18":"FSK 18","age-de-fsk6":"FSK 6","age-es-12":"ES 12","age-es-16":"ES 16","age-es-18":"ES 18","age-es-7":"ES 7","age-es-apta":"ES APTA","age-es-x":"ES X","age-fi-k12":"FI K12","age-fi-k16":"FI K16","age-fi-k18":"FI K18","age-fi-k7":"FI K7","age-fi-s":"FI S","age-fr-10":"FR 10+","age-fr-12":"FR 12+","age-fr-16":"FR 16+","age-fr-18":"FR 18+","age-fr-all":"FR ALL","age-gr-k":"GR K","age-gr-k12":"GR K12","age-gr-k16":"GR K16","age-gr-k18":"GR K18","age-gr-k8":"GR K8","age-hk-i":"HK I","age-hk-iia":"HK IIA","age-hk-iib":"HK IIB","age-hk-iii":"HK III","age-id-13":"ID 13+","age-id-17":"ID 17+","age-id-21":"ID 21+","age-id-su":"ID SU","age-in-a":"IN A","age-in-s":"IN S","age-in-u":"IN U","age-in-ua13":"UA 13+","age-in-ua16":"UA 16+","age-in-ua7":"UA 7+","age-jp-g":"JP G","age-jp-pg12":"JP PG12","age-jp-r15":"JP R15+","age-jp-r18":"JP R18+","age-kr-all":"KR ALL","age-kr12":"KR 12","age-kr15":"KR 15","age-kr19":"KR 19","age-latam-13":"LATAM 13+","age-latam-16":"LATAM 16+","age-latam-18":"LATAM 18+","age-latam-atp":"LATAM ATP","age-ph-g":"PH G","age-ph-pg":"PH PG","age-ph-r13":"PH R-13","age-ph-r16":"PH R-16","age-ph-r18":"PH R-18","age-ph-x":"PH X","age-pl-0":"PL 0+","age-pl-12":"PL 12+","age-pl-16":"PL 16+","age-pl-18":"PL 18+","age-pl-7":"PL 7+","age-pt-m12":"PT M/12","age-pt-m14":"PT M/14","age-pt-m16":"PT M/16","age-pt-m18":"PT M/18","age-pt-m3":"PT M/3","age-pt-m6":"PT M/6","age-ru-0":"RU 0+","age-ru-12":"RU 12+","age-ru-16":"RU 16+","age-ru-18":"RU 18+","age-ru-6":"RU 6+","age-se-0":"SE 0+","age-se-11":"SE 11+","age-se-15":"SE 15+","age-se-7":"SE 7+","age-tw-0":"TW 0+","age-tw-12":"TW 12+","age-tw-15":"TW 15+","age-tw-18":"TW 18+","age-tw-6":"TW 6+","age-us-g":"US G","age-us-nc17":"US NC-17","age-us-pg":"US PG","age-us-pg13":"US PG-13","age-us-r":"US R","age-us-tv-g":"TV-G","age-us-tv-ma":"TV-MA","age-us-tv-pg":"TV-PG","age-us-tv-y":"TV-Y","age-us-tv-y7":"TV-Y7","age-us-tv14":"TV-14"},"count":118},"implementationRevision":"all-providers-client-projection-quality-height-v39"});
/* CLOSEFIX:CORE.STREAM_PRESENTATION.V1 */
/* STARTFIX:CORE.RUNTIME_MEDIA_SAFETY.V4 */
/* FIXDATA:CORE.RUNTIME_MEDIA_SAFETY.V4:eyJjYXBhYmlsaXR5U3RyYXRlZ3kiOiJtaXhlZF9lbWJlZF9yZXNvbHZlciIsImR1cmF0aW9uSWRlbnRpdHkiOnRydWUsImltcGxlbWVudGF0aW9uUmV2aXNpb24iOiJmaWVsZC1zYWZldHktdjEwLXNob3J0LXZvZC1hbmQtY29ycmVsYXRlZC1wbGF5ZXIiLCJtYXhEdXJhdGlvblJhdGlvIjoxLjgsIm1heFJvd3MiOjQsIm1pbkR1cmF0aW9uUmF0aW8iOjAuNTUsIm1pblZvZER1cmF0aW9uU2Vjb25kcyI6NjAsInByb3ZpZGVySWQiOiJzaHV0dGxldHYiLCJyZXF1ZXN0VHlwZUFsaWFzZXMiOnt9LCJzMDBNYXhEdXJhdGlvblJhdGlvIjoxLjE1LCJzMDBNaW5EdXJhdGlvblJhdGlvIjowLjg1LCJzdHJpY3RQbGF5YmFjayI6ZmFsc2UsInRpbWVvdXRNcyI6MzAwMCwidG1kYlRpbWVvdXRNcyI6MjUwMH0= */
/* NUVIO_GLOBAL_RUNTIME_MEDIA_SAFETY_V1:7e9d14077389 */
;(function(g,c){
  "use strict";
  function s(v){return String(v==null?"":v).trim()}
  function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
  function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
  function requestInfo(a){var first=a[0],q=first&&typeof first==="object"&&!Array.isArray(first)?Object.assign({},first):{tmdbId:first,mediaType:a[1],season:a[2],episode:a[3]};q.tmdbId=s(q.tmdbId||q.id||first).replace(/^tmdb:/i,"").split(":")[0];q.mediaType=s(q.mediaType||q.type||a[1]||"movie").toLowerCase();q.season=Number(q.season||a[2]||0)||0;q.episode=Number(q.episode||a[3]||0)||0;return q}
  function invocationArgs(a,q){var out=Array.prototype.slice.call(a),aliases=c.requestTypeAliases&&typeof c.requestTypeAliases==="object"?c.requestTypeAliases:{},alias=s(aliases[q.mediaType]).toLowerCase();if(!alias||alias===q.mediaType)return out;var first=out[0];if(first&&typeof first==="object"&&!Array.isArray(first)){var copy=Object.assign({},first);copy.mediaType=alias;if("type" in copy)copy.type=alias;out[0]=copy}else out[1]=alias;return out}
  function nativeHost(){try{return typeof g.__native_fetch==="function"}catch(_e){return false}}
  function isTv(){try{var ua=s(g.navigator&&g.navigator.userAgent);return /NuvioTV|Android TV/i.test(ua)||(g&&g.__NUVIO_TV_RUNTIME__===true)}catch(_e){return false}}
  function p2pReason(row){if(!row||typeof row!=="object")return"";var u=s(row.url).toLowerCase(),t=s(row.type||row.format||row.protocol).toLowerCase();if(/^(?:magnet|torrent|acestream|sop):/i.test(u))return"p2p_protocol";if(row.infoHash||row.infohash||row.magnet||row.torrent||row.peerId||row.peer_id)return"p2p_stream_field";if(/^(?:torrent|p2p|peer-to-peer|magnet|acestream|sopcast)$/i.test(t))return"p2p_stream_type";return""}
  function fixedVariantHls(row){if(!row||row.__nuvioFixedVariantHlsV1!==true)return false;var u=s(row.url);if(!/^data:application\/vnd\.apple\.mpegurl;charset=utf-8,%23EXTM3U(?:%0A|%0D)/i.test(u))return false;var hint=s(row.type||row.format||row.mimeType).toLowerCase();return /hls|mpegurl|m3u8/.test(hint)}
  function obviousNonMedia(row){var p2p=p2pReason(row);if(p2p)return p2p;var u=s(row&&row.url);if(!u)return"missing_url";if(fixedVariantHls(row))return"";if(!/^https?:\/\//i.test(u))return"invalid_url";var lower=u.toLowerCase();if(/(?:youtube\.com|youtube-nocookie\.com)\/(?:embed|watch)(?:\/|\?|$)/i.test(lower))return"video_page_url";if(/\/embed(?:\/|\?|#|$)/i.test(lower))return"embed_page_url";if(/\.(?:html?|php)(?:[?#]|$)/i.test(lower))return"html_page_url";if(/^https?:\/\/[^/]+\/\/www\./i.test(u))return"malformed_nested_url";return""}
  /* NUVIO_RUNTIME_MEDIA_SAFETY_CORRELATED_PLAYER_FALLBACK_V1 */
  function correlatedPlayerFallback(row){
    if(!row||typeof row!=="object")return false;
    var u=s(row.url),proof=row.__nuvioCorrelatedPlayerFallbackV1;
    if(!proof||typeof proof!=="object"||s(proof.url)!==u||!/^https?:\/\//i.test(u))return false;
    try{
      var parsed=new URL(u),path=s(parsed.pathname).toLowerCase();
      if(/\/(?:embed|e|player|watch)(?:[-/]|$)/i.test(path))return true;
      if(/\/(?:shell|video|stream)(?:\.php|[/?#.-]|$)/i.test(path)){
        var keys=[];parsed.searchParams.forEach(function(_v,k){keys.push(s(k).toLowerCase())});
        return keys.some(function(k){return /^(?:videoid|video|vid|file|embed|player|stream|source)$/.test(k)});
      }
    }catch(_e){}
    return false;
  }
  function staticSafety(row){
    if(!row||typeof row!=="object")return{keep:false,reason:"invalid_row"};
    var obvious=obviousNonMedia(row);
    if(!obvious)return{keep:true};
    if((obvious==="embed_page_url"||obvious==="html_page_url")&&correlatedPlayerFallback(row))return{keep:true,reason:"correlated_player_fallback"};
    return{keep:false,reason:obvious};
  }
  function rowHeaders(row,range){var out={},src=row&&row.headers&&typeof row.headers==="object"?row.headers:{};Object.keys(src).forEach(function(k){out[k]=s(src[k])});try{var bh=row&&row.behaviorHints&&row.behaviorHints.proxyHeaders&&row.behaviorHints.proxyHeaders.request;if(bh&&typeof bh==="object")Object.keys(bh).forEach(function(k){if(!(k in out))out[k]=s(bh[k])})}catch(_e){}if(range&&!Object.keys(out).some(function(k){return k.toLowerCase()==="range"}))out.Range="bytes=0-65535";if(!Object.keys(out).some(function(k){return k.toLowerCase()==="accept"}))out.Accept="application/vnd.apple.mpegurl,application/x-mpegURL,video/*,*/*";return out}
  function timeoutSignal(ms){try{if(typeof AbortSignal!=="undefined"&&AbortSignal.timeout)return AbortSignal.timeout(ms)}catch(_e){}return void 0}
  async function responseText(r){if(!r)return"";try{if(typeof r.text==="function")return s(await r.text())}catch(_e){}try{if(typeof r.arrayBuffer==="function"){var ab=await r.arrayBuffer();if(ab&&typeof TextDecoder!=="undefined")return s(new TextDecoder("utf-8").decode(new Uint8Array(ab)))}}catch(_e){}return""}
  async function fetchText(url,row,range){try{var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:rowHeaders(row,range),signal:timeoutSignal(c.timeoutMs)});if(!r)return{state:"unknown",reason:"no_response"};var st=Number(r.status||0),ct=s(r.headers&&r.headers.get?r.headers.get("content-type"):"").toLowerCase();if(st===401||st===403||st===404||st===410||st>=500)return{state:"dead",status:st,contentType:ct};if(!r.ok)return{state:"unknown",status:st,contentType:ct};return{state:"ok",status:st,url:s(r.url||url),contentType:ct,text:await responseText(r)}}catch(e){return{state:"unknown",reason:e&&e.name==="AbortError"?"timeout":"network_error"}}}
  function playlistKind(text){var body=s(text).replace(/^\uFEFF/,"");if(!/^#EXTM3U(?:\s|$)/i.test(body))return"invalid";if(/#EXT-X-STREAM-INF\s*:/i.test(body))return"master";if(/#EXTINF\s*:/i.test(body))return"media";return"unknown"}
  function firstVariant(text,base){var lines=s(text).split(/\r?\n/);for(var i=0;i<lines.length;i++){if(!/^#EXT-X-STREAM-INF\s*:/i.test(lines[i]))continue;for(var j=i+1;j<lines.length;j++){var v=s(lines[j]);if(!v||v.charAt(0)==="#")continue;try{return new URL(v,base).toString()}catch(_e){return""}}}return""}
  function durationSeconds(text){var body=s(text);if(!/#EXT-X-ENDLIST(?:\s|$)/i.test(body)&&!/#EXT-X-PLAYLIST-TYPE\s*:\s*VOD\b/i.test(body))return null;var total=0,count=0,re=/#EXTINF\s*:\s*([0-9]+(?:\.[0-9]+)?)/gi,m;while((m=re.exec(body))!==null){var n=Number(m[1]);if(Number.isFinite(n)&&n>0){total+=n;count++}}return count?total:null}
  async function inspectHls(row,url){var r=await fetchText(url,row,false);if(r.state!=="ok")return r;var kind=playlistKind(r.text);if(kind==="invalid")return{state:"dead",reason:"not_hls",status:r.status};if(kind==="media")return{state:"ok",duration:durationSeconds(r.text)};if(kind==="master"){var child=firstVariant(r.text,r.url||url);if(!child)return{state:"dead",reason:"master_without_variant"};var cr=await fetchText(child,row,false);if(cr.state!=="ok")return cr;var ck=playlistKind(cr.text);if(ck!=="media"&&ck!=="master")return{state:"dead",reason:"invalid_child"};return{state:"ok",duration:durationSeconds(cr.text)}}return{state:"ok",duration:null}}
  function mediaKind(row){var u=s(row&&row.url).toLowerCase(),t=s(row&&(row.type||row.format)).toLowerCase();if(/\.m3u8(?:[?#]|$)|\/hls2?\//i.test(u)||/hls|mpegurl|m3u8/.test(t))return"hls";if(/\.(?:mp4|mkv|webm)(?:[?#]|$)/i.test(u)||/mp4|matroska|webm|video\//.test(t))return"direct";return"other"}
  async function expectedSeconds(q){var tmdbKey=s(g&&g.TMDB_API_KEY),fallback=Number(q&&(q.expectedDurationMinutes||(q.tmdbMetadata&&q.tmdbMetadata.expectedDurationMinutes)||(q.metadata&&q.metadata.expectedDurationMinutes))||0);if(!fallback){try{fallback=Number(g&&g.__nuvioMediaContext&&g.__nuvioMediaContext.tmdbMetadata&&g.__nuvioMediaContext.tmdbMetadata.expectedDurationMinutes)||0}catch(_e){}}if(!c.durationIdentity||!q||!tmdbKey||!/^\d+$/.test(q.tmdbId||""))return fallback>=5?fallback*60:null;var kind=(q.mediaType==="tv"||q.mediaType==="anime"||q.mediaType==="series")?"tv":"movie",url;if(kind==="tv"&&q.season>=0&&q.episode>0)url="https://api.themoviedb.org/3/tv/"+encodeURIComponent(q.tmdbId)+"/season/"+q.season+"/episode/"+q.episode+"?api_key="+encodeURIComponent(tmdbKey);else url="https://api.themoviedb.org/3/"+kind+"/"+encodeURIComponent(q.tmdbId)+"?api_key="+encodeURIComponent(tmdbKey);try{var r=await g.fetch(url,{headers:{Accept:"application/json"},signal:timeoutSignal(c.tmdbTimeoutMs)});if(!r||!r.ok)return null;var d=await r.json(),minutes=Number(d&&d.runtime||0);if(!minutes&&kind==="tv"&&Array.isArray(d&&d.episode_run_time)&&d.episode_run_time.length)minutes=Number(d.episode_run_time[0]||0);return minutes>=5?minutes*60:(fallback>=5?fallback*60:null)}catch(_e){return fallback>=5?fallback*60:null}}
  async function directPlayable(row,url){var r=await fetchText(url,row,true);if(r.state!=="ok")return r;if(/text\/html|application\/xhtml/i.test(r.contentType)||/^<!doctype html|^<html/i.test(r.text||""))return{state:"dead",reason:"html_payload"};return{state:"ok"}}
  async function remoteCheck(row,expected,tv,q){if(fixedVariantHls(row))return{keep:true};var kind=mediaKind(row),result;if(kind==="hls")result=await inspectHls(row,s(row.url));else if(kind==="direct")result=await directPlayable(row,s(row.url));else return{keep:true};if(result.state==="dead")return{keep:false,reason:result.reason||("http_"+result.status)};if(result.state==="unknown"){if(c.strictPlayback||tv)return{keep:false,reason:result.reason||"unverified_media"};return{keep:true}}if(kind==="hls"&&result.duration&&result.duration<Number(c.minVodDurationSeconds||60))return{keep:false,reason:"vod_duration_too_short",duration:result.duration};if(kind==="hls"&&expected&&result.duration){var ratio=result.duration/expected,minRatio=c.minDurationRatio,maxRatio=c.maxDurationRatio;if(q&&q.hasSeason&&q.season===0){minRatio=c.s00MinDurationRatio;maxRatio=c.s00MaxDurationRatio}if(ratio<minRatio||ratio>maxRatio)return{keep:false,reason:"duration_identity_mismatch",ratio:ratio}}return{keep:true}}
  function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioRuntimeCapabilitySafetyV4)return false;var native=o[k];var wrap=async function(){var q=requestInfo(arguments),invoke=invocationArgs(arguments,q),v=await native.apply(this,invoke),x=slot(v);if(!x||!x.list.length)return v;var tv=isTv(),nativeRuntime=nativeHost(),special=q&&q.hasSeason&&Number(q.season)===0;var staticRows=x.list.filter(function(row){return staticSafety(row).keep});if(nativeRuntime&&!special)return rebuild(v,x,staticRows);var expected=await expectedSeconds(q),head=staticRows.slice(0,c.maxRows),tail=staticRows.slice(c.maxRows),checks=await Promise.all(head.map(function(row){return remoteCheck(row,expected,tv,q)})),kept=head.filter(function(_row,i){return checks[i]&&checks[i].keep}).concat(tail);return rebuild(v,x,kept)};wrap.__nuvioRuntimeCapabilitySafetyV4=true;o[k]=wrap;return true}
  var ok=false;try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,{"providerId":"shuttletv","capabilityStrategy":"mixed_embed_resolver","requestTypeAliases":{},"timeoutMs":3000,"tmdbTimeoutMs":2500,"maxRows":4,"minDurationRatio":0.55,"maxDurationRatio":1.8,"s00MinDurationRatio":0.85,"s00MaxDurationRatio":1.15,"minVodDurationSeconds":60,"durationIdentity":true,"strictPlayback":false,"implementationRevision":"field-safety-v10-short-vod-and-correlated-player"});
/* CLOSEFIX:CORE.RUNTIME_MEDIA_SAFETY.V4 */
/* STARTFIX:CORE.PROVIDER_BRANDING.V1 */
/* FIXDATA:CORE.PROVIDER_BRANDING.V1:eyJpbXBsZW1lbnRhdGlvblJldmlzaW9uIjoicHJvdmlkZXItb3duZXItdGVybWluYWwtc291cmNlLWxhYmVsLXYxMyIsInByb3ZpZGVyRW1vamkiOiLwn5O6IiwicHJvdmlkZXJJZCI6InNodXR0bGV0diIsInByb3ZpZGVyTmFtZSI6IlNodXR0bGVUViJ9 */
/* NUVIO_GLOBAL_PROVIDER_BRANDING_V1:044d81cdd5d8 */
;(function(g,c){"use strict";
function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
function s(v){return String(v==null?"":v).replace(/\s+/g," ").trim()}
function label(){return(s(c.providerEmoji)+" "+s(c.providerName||c.providerId||"Source")).trim()}
function placeholder(v){return/^(?:unknown|inconnu(?:e)?|n\/?a|none|null|undefined|unknown\s+(?:quality|language)|qualit(?:e|é)\s+inconnue|langue\s+inconnue|-+)$/i.test(s(v))}
function cleanSource(v){var x=s(v);if(!x)return"";var m=x.match(/^(.*?)(?:\s*[-|•:]\s*)(unknown|inconnu(?:e)?|n\/?a|none|null|undefined|unknown\s+(?:quality|language)|qualit(?:e|é)\s+inconnue|langue\s+inconnue)$/i);if(m)x=s(m[1]);return placeholder(x)?"":x}
function norm(v){return s(v).toLowerCase().replace(/[^a-z0-9à-ÿ]+/g,"")}
function qualityToken(v){v=s(v);var u=v.toUpperCase();if(/(?:\b8K\b|\b4320P?\b)/.test(u))return"8K";if(/(?:\b4K\b|\b2160P?\b|\bUHD\b)/.test(u))return"4K";if(/\b1080I\b/.test(u))return"1080i";var m=u.match(/\b(1440|1080|720|576|540|480|360|240)P?\b/);return m?m[1]+"p":""}
function oldQuality(old){old=s(old);var token=" - ",i=old.lastIndexOf(token);if(i<0)return"";var suffix=s(old.slice(i+token.length));return suffix&&!placeholder(suffix)?qualityToken(suffix)||suffix:""}
function addUnique(out,value){value=cleanSource(value);if(!value)return;var n=norm(value);if(!n)return;for(var i=0;i<out.length;i++){var p=norm(out[i]);if(p===n||p.indexOf(n)>=0)return;if(n.indexOf(p)>=0){out[i]=value;return}}out.push(value)}
function sourceParts(r){var out=[];addUnique(out,r&&r.playerHost);addUnique(out,r&&r.terminalHost);addUnique(out,r&&r.hoster);addUnique(out,r&&r.player);addUnique(out,r&&r.sourceProvider);addUnique(out,r&&r.server);addUnique(out,r&&r.sourceName);addUnique(out,r&&r.sourceTitle);addUnique(out,r&&r.sourceLabel);addUnique(out,r&&r.indexer);addUnique(out,r&&r.network);return out}
function terminalSource(r){var values=[r&&r.playerHost,r&&r.hoster,r&&r.player,r&&r.sourceProvider,r&&r.server],provider=norm(c.providerName||c.providerId);for(var i=0;i<values.length;i++){var value=cleanSource(values[i]),n=norm(value);if(!n||n===provider||provider.indexOf(n)>=0||n.indexOf(provider)>=0)continue;if(/^(?:stream|source|player|server|reader|provider)\d*$/i.test(value))continue;return value}return""}
function containsQuality(parts,q){q=qualityToken(q);if(!q)return false;var aliases=q==="4K"?["4k","2160p","uhd"]:[q.toLowerCase()];var all=(parts||[]).join(" ").toLowerCase();for(var i=0;i<aliases.length;i++)if(all.indexOf(aliases[i])>=0)return true;return false}
function visibleTitle(r,v,old){var q=qualityToken(r&&r.quality)||oldQuality(old);return q?v+" - "+q:v}
function brand(r){if(!r||typeof r!=="object")return r;var o=Object.assign({},r),v=label();if(!v)return o;var rawProvider=s(o.provider),logicalProvider=s(c.providerId);if(rawProvider&&logicalProvider&&norm(rawProvider)!==norm(logicalProvider)&&!s(o.sourceProvider))o.sourceProvider=rawProvider;if(logicalProvider)o.provider=logicalProvider;if(placeholder(o.quality))delete o.quality;var terminal=terminalSource(o),owner=terminal?v+" · "+terminal:v,display=visibleTitle(o,owner,o.title);o.title=display;o.name=display;return o}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalProviderBrandingV1)return false;var native=o[k];var wrap=async function(){var v=await native.apply(this,arguments),x=slot(v);if(!x||!x.list.length)return v;return rebuild(v,x,x.list.map(brand))};wrap.__nuvioGlobalProviderBrandingV1=true;o[k]=wrap;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports){ok=install(module.exports,"getStreams")||install(module.exports,"streams")}}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,{"providerId":"shuttletv","providerName":"ShuttleTV","providerEmoji":"📺","implementationRevision":"provider-owner-terminal-source-label-v13"});
/* CLOSEFIX:CORE.PROVIDER_BRANDING.V1 */
/* STARTFIX:CORE.STREAM_SCORE.V1 */
/* FIXDATA:CORE.STREAM_SCORE.V1:eyJpbXBsZW1lbnRhdGlvblJldmlzaW9uIjoiZXZpZGVuY2Utd2VpZ2h0ZWQtZ2xvYmFsLXNjb3JlLXY0IiwibWluaW11bUNvbmZpZGVuY2UiOjAuNiwibWluaW11bUVzdGltYXRlZENvbmZpZGVuY2UiOjAuMywibmV0d29ya1JlcXVpcmVkIjpmYWxzZSwic2NoZW1hVmVyc2lvbiI6MSwid2VpZ2h0cyI6eyJhdWRpb1F1YWxpdHkiOjEwLCJwbGF5YmFja05ldHdvcmsiOjMwLCJwcm92aWRlclJlbGlhYmlsaXR5Ijo1LCJzb3VyY2VQcm92ZW5hbmNlIjoxMCwidmlkZW9RdWFsaXR5Ijo0NX19 */
/* NUVIO_GLOBAL_STREAM_SCORE_V1:4d204e52bd67 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function n(v){var x=Number(v);return isFinite(x)&&x>=0?x:null}
function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
function curve(v,p){if(v<=p[0][0])return p[0][1];if(v>=p[p.length-1][0])return p[p.length-1][1];for(var i=0;i<p.length-1;i++){var a=p[i],b=p[i+1];if(v>=a[0]&&v<=b[0]){var r=(v-a[0])/(b[0]-a[0]);return a[1]+(b[1]-a[1])*r}}return p[p.length-1][1]}
function height(f,r){var raw=n(r&&r.height);if(raw)return raw;var q=s((f&&f.quality)||(r&&r.quality)||(r&&r.resolution)).toLowerCase();if(/8k|4320/.test(q))return 4320;if(/4k|2160|uhd/.test(q))return 2160;var m=q.match(/(1440|1080|720|576|480|360|240)/);return m?Number(m[1]):null}
function codec(f,r){var x=s((f&&f.codec)||(r&&r.codec)||(r&&r.videoCodec)).toLowerCase();if(/av1/.test(x))return"av1";if(/hevc|h\.?265|x265/.test(x))return"hevc";if(/vp9/.test(x))return"vp9";if(/avc|h\.?264|x264/.test(x))return"avc";if(/mpeg.?2/.test(x))return"mpeg2";if(/vc.?1/.test(x))return"vc1";if(/mpeg.?4/.test(x))return"mpeg4";return""}
function bitrate(f,r){var raw=(f&&f.bitrate)||(r&&r.videoBitrate)||(r&&r.video_bitrate)||(r&&r.bitrate);if(raw==null||raw==="")return null;if(typeof raw==="number"){if(raw>100000)return raw/1000000;if(raw>1000)return raw/1000;return raw}var m=s(raw).replace(",",".").match(/([0-9]+(?:\.[0-9]+)?)\s*(gbps|mbps|kbps|bps)?/i);if(!m)return null;var v=Number(m[1]),u=String(m[2]||"").toLowerCase();if(u==="gbps")return v*1000;if(u==="kbps")return v/1000;if(u==="bps")return v/1000000;if(!u&&v>100000)return v/1000000;if(!u&&v>1000)return v/1000;return v}
function fps(f,r){var m=s((f&&f.frameRate)||(r&&r.frameRate)||(r&&r.fps)).replace(",",".").match(/([0-9]+(?:\.[0-9]+)?)/);return m?Number(m[1]):24}
function video(f,r){var parts=[],h=height(f,r),res={4320:100,2160:96,1440:90,1080:84,720:70,576:54,480:48,360:32,240:20};if(h)parts.push([.30,res[h]||(h>2160?96:h>1080?84:60)]);var co=codec(f,r),eff={av1:100,hevc:94,vp9:88,avc:78,vc1:58,mpeg2:48,mpeg4:45};if(co&&eff[co]!=null)parts.push([.20,eff[co]]);var br=bitrate(f,r);if(br&&h){var base={av1:2.8,hevc:3.5,vp9:4.2,avc:6,vc1:7,mpeg2:10,mpeg4:7.5}[co]||6,target=base*Math.pow(h/1080,2)*Math.max(.75,fps(f,r)/24);parts.push([.35,curve(br/Math.max(.1,target),[[0,0],[.4,25],[.6,50],[.8,72],[1,86],[1.3,94],[1.7,98],[2.2,100]])])}var tech=((f&&f.videoTech)||[]).join(" ").toLowerCase(),bd=parseInt(s((f&&f.bitDepth)||(r&&r.bitDepth)),10),dyn=null;if(/dolby\s*vision/.test(tech))dyn=98;else if(/hdr10\+/.test(tech))dyn=96;else if(/hdr10|\bhdr\b/.test(tech))dyn=92;else if(/hlg/.test(tech))dyn=90;else if(/\bsdr\b/.test(tech))dyn=65;else if(bd>=10)dyn=82;else if(bd===8)dyn=65;if(dyn!=null)parts.push([.15,dyn]);if(!parts.length)return null;var w=0,t=0;for(var i=0;i<parts.length;i++){w+=parts[i][0];t+=parts[i][0]*parts[i][1]}return{score:t/w,confidence:Math.min(1,w),bitrateMbps:br}}
function source(f,r){var x=(s((f&&f.sourceType)||(r&&r.sourceType))+" "+s((f&&f.releaseType)||(r&&r.releaseType))).toLowerCase();if(/uhd.*remux|ultra.*remux/.test(x))return 100;if(/blu.?ray.*remux|bd.*remux/.test(x))return 98;if(/uhd.*blu|ultra.*blu/.test(x))return 100;if(/blu.?ray|bdmv/.test(x))return 92;if(/web.?dl/.test(x))return 84;if(/hdtv/.test(x))return 65;if(/web.?rip/.test(x))return 58;if(/dvd.*rip/.test(x))return 35;if(/\bdvd\b/.test(x))return 35;if(/cam/.test(x))return 8;if(/telesync|\bts\b/.test(x))return 12;if(/telecine|\btc\b/.test(x))return 18;return null}
function audio(f,r){var x=s((f&&f.audioCodec)||(r&&r.audioCodec)||(r&&r.audio)).toLowerCase(),base=null;if(/truehd/.test(x))base=100;else if(/dts.?hd.*(?:ma|master)/.test(x))base=98;else if(/dts.?hd/.test(x))base=94;else if(/lpcm/.test(x))base=100;else if(/\bpcm\b/.test(x))base=98;else if(/flac/.test(x))base=96;else if(/e.?ac.?3|ddp|dd\+/.test(x))base=80;else if(/ac.?3/.test(x))base=68;else if(/opus/.test(x))base=76;else if(/\bdts\b/.test(x))base=72;else if(/aac/.test(x))base=65;else if(/mp3/.test(x))base=45;else if(/alac/.test(x))base=96;if(base==null)return null;var m=s((f&&f.audioChannels)||(r&&r.audioChannels)||(r&&r.channels)).match(/([0-9]+(?:\.[0-9]+)?)/),ch=m?Number(m[1]):2,cs=ch>=7.1?100:ch>=5.1?90:ch>=2?70:50;return .7*base+.3*cs}
function network(r,mediaBr){var e=r&&r.__nuvioStreamNetworkEvidenceV1;if(!e||e.success!==true)return null;var parts=[],detail={source:s(e.source||"terminal-media-probe")},through=n(e.sampleMbps),sampleConf=n(e.sampleConfidence);if(through!=null){detail.sampleMbps=Math.round(through*100)/100;if(mediaBr){var hr=through/Math.max(.1,mediaBr);detail.headroomRatio=Math.round(hr*1000)/1000;parts.push([.50,curve(hr,[[.5,5],[.8,20],[1,40],[1.25,60],[1.5,75],[2.5,90],[4,98],[6,100]]),sampleConf==null?.55:Math.min(1,sampleConf)])}}var latency=n(e.latencyMs);if(latency!=null){detail.latencyMs=Math.round(latency);parts.push([.20,curve(latency,[[0,100],[100,100],[250,95],[500,88],[1000,75],[2000,55],[4000,30],[8000,10],[12000,0]]),1])}var seg=n(e.segmentSuccessRatio);if(seg!=null){seg=Math.max(0,Math.min(1,seg));detail.segmentSuccessRatio=seg;parts.push([.20,seg*100,1])}var terminal=n(e.terminalProbeLatencyMs);if(terminal!=null)detail.terminalProbeLatencyMs=Math.round(terminal);parts.push([.10,100,1]);var w=0,t=0,conf=0;for(var i=0;i<parts.length;i++){w+=parts[i][0];t+=parts[i][0]*parts[i][1];conf+=parts[i][0]*parts[i][2]}return{score:t/w,confidence:Math.min(1,conf),detail:detail}}
function reliability(r){var p=(r&&r.providerReliability&&typeof r.providerReliability==="object")?r.providerReliability:{},ratio=n(p.successRatio!=null?p.successRatio:r&&r.providerSuccessRatio);if(ratio==null)return null;ratio=Math.max(0,Math.min(1,ratio));var samples=n(p.sampleCount!=null?p.sampleCount:r&&r.providerSampleCount)||0,age=n(p.evidenceAgeHours!=null?p.evidenceAgeHours:r&&r.providerEvidenceAgeHours)||0,fresh=age<=24?1:age<=72?.85:age<=168?.65:.4;return{score:ratio*100,confidence:Math.min(1,samples/20)*fresh}}
function grade(v){return v>=95?"S+":v>=90?"S":v>=85?"A+":v>=80?"A":v>=70?"B":v>=60?"C":v>=40?"D":"E"}
function badge(g){return{"S+":"stream-score-s-plus",S:"stream-score-s","A+":"stream-score-a-plus",A:"stream-score-a",B:"stream-score-b",C:"stream-score-c",D:"stream-score-d",E:"stream-score-e"}[g]||""}
function scoreRow(r){if(!r||typeof r!=="object")return r;var out=Object.assign({},r),f=r.presentationFacts&&typeof r.presentationFacts==="object"?r.presentationFacts:{},parts=[],breakdown={},v=video(f,r);if(v){parts.push([45,v.score,v.confidence]);breakdown.videoQuality={weight:45,score:Math.round(v.score*10)/10,confidence:Math.round(v.confidence*1000)/1000}}else{parts.push([45,35,0.30]);breakdown.videoQuality={weight:45,score:35,confidence:0.3,unknown:true}}var so=source(f,r);if(so!=null){parts.push([10,so,1]);breakdown.sourceProvenance={weight:10,score:so,confidence:1}}var au=audio(f,r);if(au!=null){parts.push([10,au,1]);breakdown.audioQuality={weight:10,score:Math.round(au*10)/10,confidence:1}}var net=network(r,v&&v.bitrateMbps);if(net){parts.push([30,net.score,net.confidence]);breakdown.playbackNetwork={weight:30,score:Math.round(net.score*10)/10,confidence:Math.round(net.confidence*1000)/1000}}var rel=reliability(r);if(rel){parts.push([5,rel.score,rel.confidence]);breakdown.providerReliability={weight:5,score:Math.round(rel.score*10)/10,confidence:Math.round(rel.confidence*1000)/1000}}try{delete out.__nuvioStreamNetworkEvidenceV1}catch(_e){}var clean=(out.badgeIds||[]).filter(function(x){return !/^stream-score-/.test(String(x||""))}),cleanDisplay=(out.displayBadges||[]).filter(function(x){return !/^(?:S\+?|A\+?|B|C|D|E)$/.test(String(x||"").trim())});if(!parts.length){out.badgeIds=clean;out.displayBadges=cleanDisplay;out.streamScore={schemaVersion:1,status:"insufficient-evidence",score:null,grade:null,confidence:0,breakdown:breakdown,mode:net?"measured":"technical-estimate"};return out}var active=0,total=0,confidence=0;for(var i=0;i<parts.length;i++){active+=parts[i][0];total+=parts[i][0]*parts[i][1];confidence+=parts[i][0]*parts[i][2]}var raw=total/active,overall=Math.min(1,confidence/Math.max(1,active)),cap=null,hr=net?n(net.detail.headroomRatio):null;if(hr!=null&&hr<.9)cap=39;var measuredSeg=net?n(net.detail.segmentSuccessRatio):null;if(measuredSeg!=null&&measuredSeg<.8)cap=Math.min(cap==null?100:cap,39);var telemetry=r.playbackMetrics&&typeof r.playbackMetrics==="object"?r.playbackMetrics:{},stalls=n(telemetry.stallCount),stallSeconds=n(telemetry.stallSeconds)||0,seg=n(telemetry.segmentSuccessRatio);if(stalls!=null&&stalls>=3&&stallSeconds>=5)cap=Math.min(cap==null?100:cap,39);if(seg!=null&&seg<.8)cap=Math.min(cap==null?100:cap,39);if(cap!=null)raw=Math.min(raw,cap);var value=Math.round(Math.max(0,Math.min(100,raw))*10)/10,estimateThreshold=Number(c.minimumEstimatedConfidence||.3),scoredThreshold=Number(c.minimumConfidence||.6),eligible=overall>=estimateThreshold,status=eligible?((net&&overall>=scoredThreshold)?"scored":"estimated"):"insufficient-evidence",g=eligible?grade(value):null,id=g?badge(g):"";out.badgeIds=id?[id].concat(clean):clean;out.displayBadges=g?[g].concat(cleanDisplay):cleanDisplay;if(g){var token="⭐ Stream Score: "+g,base=s(out.description||out.size);out.description=base?base+"\n"+token:token;out.size=out.description}out.streamScore={schemaVersion:1,status:status,score:eligible?value:null,grade:g,confidence:Math.round(overall*1000)/1000,breakdown:breakdown,networkEvidence:net?net.detail:null,hardCap:cap,mode:net?"measured":"technical-estimate"};return out}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalStreamScoreV1)return false;var native=o[k];var wrap=async function(){var v=await native.apply(this,arguments),x=slot(v);if(!x||!x.list.length)return v;return rebuild(v,x,x.list.map(scoreRow))};wrap.__nuvioGlobalStreamScoreV1=true;o[k]=wrap;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports){ok=install(module.exports,"getStreams")||install(module.exports,"streams")}}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,{"schemaVersion":1,"implementationRevision":"evidence-weighted-global-score-v4","minimumConfidence":0.6,"minimumEstimatedConfidence":0.3,"networkRequired":false,"weights":{"videoQuality":45,"sourceProvenance":10,"audioQuality":10,"playbackNetwork":30,"providerReliability":5}});
/* CLOSEFIX:CORE.STREAM_SCORE.V1 */
/* STARTFIX:CORE.TELEMETRY.V1 */
/* FIXDATA:CORE.TELEMETRY.V1:eyJhY2NvdW50SWRlbnRpdHkiOiJvcHRpb25hbC1ob3N0LXBzZXVkb255bS1vbmx5IiwiYW5vbnltb3VzRmFsbGJhY2siOmZhbHNlLCJicmlkZ2VHbG9iYWwiOiJfX05JQUtWSU9fVEVMRU1FVFJZX1YxX18iLCJjbGllbnRJbnN0YWxsRmFsbGJhY2siOnRydWUsImRlZmF1bHRFbmRwb2ludCI6Imh0dHBzOi8vd3d3LmVpdHR5d2ViLmZyL25pYWt2aW8tdGVsZW1ldHJ5LWNvbGxlY3QucGhwIiwiaW1wbGVtZW50YXRpb25SZXZpc2lvbiI6InByaXZhY3ktbWluaW1hbC12cHMtdGVsZW1ldHJ5LXY0LWNsaWVudC1pbnN0YWxsLWdhdGVkIiwiaXBJZGVudGl0eSI6ZmFsc2UsImxvY2FsSW5zdGFsbEtleSI6Im5pYWt2aW8uaW5zdGFsbElkLnYxIiwicHJvdmlkZXJJZCI6InNodXR0bGV0diIsInJhd01lZGlhSWRlbnRpZmllcnMiOmZhbHNlLCJyYXdTdHJlYW1EYXRhIjpmYWxzZSwicmVxdWlyZXNTdGFibGVJbnN0YWxsSWQiOnRydWUsInJ1bnRpbWVHYXRlIjoicHJvZHVjdGlvbi1vci1ub24tbm9kZS1jbGllbnQiLCJzY2hlbWFWZXJzaW9uIjoxfQ== */
/* NUVIO_GLOBAL_TELEMETRY_V1:df9168485f49 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function bridge(){var x=g&&g.__NIAKVIO_TELEMETRY_V1__;return x&&typeof x==="object"?x:{}}
function uuid(){try{if(g&&g.crypto&&typeof g.crypto.randomUUID==="function")return g.crypto.randomUUID();if(g&&g.crypto&&typeof g.crypto.getRandomValues==="function"){var a=new Uint32Array(4);g.crypto.getRandomValues(a);return"i-"+Array.prototype.map.call(a,function(v){return v.toString(36)}).join("-")}}catch(_e){}return""}
function nodeRuntime(){try{return typeof process!=="undefined"&&process&&process.versions&&process.versions.node?true:false}catch(_e){return false}}
function runtimeClass(){var b=bridge(),direct=s(b.runtimeClass).toLowerCase();if(direct)return direct;return nodeRuntime()?"synthetic":"production"}
function installIdentity(){var b=bridge(),direct=s(b.installId);if(direct)return{id:direct,scope:"host-install"};if(runtimeClass()!=="production")return{id:"",scope:""};try{if(g&&g.localStorage){var k=s(c.localInstallKey)||"niakvio.installId.v1",v=s(g.localStorage.getItem(k));if(!v){v=uuid();g.localStorage.setItem(k,v)}if(v)return{id:v,scope:"client-install"}}}catch(_e){}return{id:"",scope:""}}
function sessionId(){var b=bridge(),direct=s(b.sessionId);if(direct)return direct;try{if(g.__nuvioTelemetrySessionIdV1)return s(g.__nuvioTelemetrySessionIdV1);g.__nuvioTelemetrySessionIdV1=uuid();return s(g.__nuvioTelemetrySessionIdV1)}catch(_e){return uuid()}}
function endpoint(){var u=s(bridge().endpoint)||s(c.defaultEndpoint);return/^https?:\/\//i.test(u)?u:""}
function mediaType(args){for(var i=0;i<args.length;i++){var a=args[i];if(a&&typeof a==="object"){var v=s(a.mediaType||a.type||a.media_type).toLowerCase();if(v==="movie"||v==="tv"||v==="anime")return v}}return""}
function count(v){if(Array.isArray(v))return v.length;if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return v[k].length}}return 0}
function emit(event){try{var url=endpoint(),identity=installIdentity(),iid=s(identity.id),b=bridge(),runtime=runtimeClass();if(!url||!iid||runtime!=="production")return;var body={schemaVersion:1,event:"getStreams",timestamp:new Date().toISOString(),providerId:s(c.providerId),sessionId:sessionId(),installId:iid,identityScope:s(identity.scope),runtimeClass:runtime,ok:event.ok===true,streamCount:Number(event.streamCount||0),latencyMs:Math.max(0,Math.round(Number(event.latencyMs||0))),mediaType:s(event.mediaType)};var account=s(b.accountPseudonym);if(account)body.accountPseudonym=account;var appVersion=s(b.appVersion);if(appVersion)body.appVersion=appVersion;var p=JSON.stringify(body);if(g&&typeof g.fetch==="function"){var r=g.fetch(url,{method:"POST",body:p,headers:{"Content-Type":"text/plain;charset=UTF-8"},keepalive:true});if(r&&typeof r.catch==="function")r.catch(function(){})}}catch(_e){}}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalTelemetryV1)return false;var native=o[k];var wrap=async function(){var start=Date.now(),args=arguments,mt=mediaType(args);try{var v=await native.apply(this,args);emit({ok:true,streamCount:count(v),latencyMs:Date.now()-start,mediaType:mt});return v}catch(e){emit({ok:false,streamCount:0,latencyMs:Date.now()-start,mediaType:mt});throw e}};wrap.__nuvioGlobalTelemetryV1=true;o[k]=wrap;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports){ok=install(module.exports,"getStreams")||install(module.exports,"streams")}}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,{"schemaVersion":1,"implementationRevision":"privacy-minimal-vps-telemetry-v4-client-install-gated","providerId":"shuttletv","bridgeGlobal":"__NIAKVIO_TELEMETRY_V1__","defaultEndpoint":"https://www.eittyweb.fr/niakvio-telemetry-collect.php","localInstallKey":"niakvio.installId.v1","requiresStableInstallId":true,"anonymousFallback":false,"clientInstallFallback":true,"runtimeGate":"production-or-non-node-client","accountIdentity":"optional-host-pseudonym-only","ipIdentity":false,"rawMediaIdentifiers":false,"rawStreamData":false});
/* CLOSEFIX:CORE.TELEMETRY.V1 */
/* END NIAKVIO_PROVIDER */