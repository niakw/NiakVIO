'use strict';

// Shared strict direct-media proof used by Mobile/Desktop platform probes.
// A top-level #EXTM3U is not playback proof: master variants, external audio
// renditions and the first media segments are traversed with bounded requests.

function clean(value) {
  return String(value == null ? '' : value).replace(/^\uFEFF/, '').replace(/^ï»¿/, '').trimStart();
}

function sanitize(value, limit = 80) {
  return String(value || '').replace(/(?:https?|magnet|acestream|torrent):[^\s"']+/gi, '[endpoint]').replace(/[\r\n\t]+/g, ' ').slice(0, limit);
}

function absolute(raw, base) {
  try { return new URL(String(raw || '').trim(), base).toString(); } catch { return null; }
}

async function readLimited(response, limit = 196608) {
  if (!response?.body) return Buffer.alloc(0);
  const reader = response.body.getReader();
  const chunks = [];
  let length = 0;
  try {
    while (length < limit) {
      const { done, value } = await reader.read();
      if (done) break;
      const remaining = limit - length;
      const slice = value.byteLength > remaining ? value.slice(0, remaining) : value;
      chunks.push(Buffer.from(slice));
      length += slice.byteLength;
      if (value.byteLength > remaining) break;
    }
  } finally {
    try { await reader.cancel(); } catch {}
  }
  return Buffer.concat(chunks);
}

function parseAttributes(line) {
  const out = {};
  for (const match of String(line || '').matchAll(/([A-Z0-9-]+)=("[^"]*"|[^,]*)/gi)) {
    out[String(match[1]).toUpperCase()] = String(match[2] || '').replace(/^"|"$/g, '');
  }
  return out;
}

function parseHls(text, baseUrl) {
  const value = clean(text);
  const lines = value.split(/\r?\n/).map((line) => line.trim());
  const header = lines.some((line) => line === '#EXTM3U');
  const variants = [];
  const variantRows = [];
  const audio = [];
  const audioRows = [];
  const segments = [];
  const variantSet = new Set();
  const variantRowSet = new Set();
  const audioSet = new Set();
  const segmentSet = new Set();
  let mediaTags = 0;
  let durationSeconds = 0;
  let durationEntries = 0;
  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    if (/^#EXT-X-STREAM-INF\s*:/i.test(line)) {
      const attrs = parseAttributes(line.slice(line.indexOf(':') + 1));
      for (let next = index + 1; next < lines.length; next += 1) {
        if (!lines[next]) continue;
        if (lines[next].startsWith('#')) continue;
        const url = absolute(lines[next], baseUrl);
        if (url) {
          if (!variantSet.has(url)) { variantSet.add(url); variants.push(url); }
          const audioGroup = attrs.AUDIO || null;
          const rowKey = `${url}\u0000${audioGroup ?? ''}`;
          if (!variantRowSet.has(rowKey)) { variantRowSet.add(rowKey); variantRows.push({url, audioGroup}); }
        }
        break;
      }
      continue;
    }
    if (/^#EXT-X-MEDIA\s*:/i.test(line)) {
      const attrs = parseAttributes(line.slice(line.indexOf(':') + 1));
      if (String(attrs.TYPE || '').toUpperCase() === 'AUDIO') {
        const url = attrs.URI ? absolute(attrs.URI, baseUrl) : null;
        if (url && !audioSet.has(url)) { audioSet.add(url); audio.push(url); }
        // Missing URI is a declared in-band rendition, not a failed fetch.
        if (attrs['GROUP-ID'] && (!attrs.URI || url)) audioRows.push({
          group: attrs['GROUP-ID'], url, default: attrs.DEFAULT === 'YES',
        });
      }
      continue;
    }
    if (/^#EXTINF\s*:/i.test(line)) {
      mediaTags += 1;
      const duration = Number(line.slice(line.indexOf(':') + 1).split(',')[0]);
      if (Number.isFinite(duration) && duration >= 0) {
        durationSeconds += duration;
        durationEntries += 1;
      }
    } else if (/^#EXT-X-PART\s*:/i.test(line)) mediaTags += 1;
    if (line && !line.startsWith('#') && index > 0 && /^#EXTINF\s*:/i.test(lines[index - 1])) {
      const url = absolute(line, baseUrl);
      if (url && !segmentSet.has(url)) { segmentSet.add(url); segments.push(url); }
    }
  }
  // An initialization MAP is not a media segment. LL-HLS PART is.
  for (const line of lines) {
    if (!/^#EXT-X-PART\s*:/i.test(line)) continue;
    const attrs = parseAttributes(line.slice(line.indexOf(':') + 1));
    if (attrs.URI) {
      const url = absolute(attrs.URI, baseUrl);
      if (url && !segmentSet.has(url)) { segmentSet.add(url); segments.push(url); }
    }
  }
  return {
    valid: header && (variants.length > 0 || mediaTags > 0),
    master: variants.length > 0,
    variants,
    variantRows,
    audio,
    audioRows,
    segments,
    durationSeconds: durationEntries ? durationSeconds : null,
    complete: lines.some((line) => /^#EXT-X-ENDLIST\s*$/i.test(line)),
  };
}

function binaryKind(buffer) {
  if (buffer.length >= 12 && buffer.subarray(4, 8).toString('ascii') === 'ftyp') return 'mp4';
  if (buffer.length >= 4 && buffer[0] === 0x1a && buffer[1] === 0x45 && buffer[2] === 0xdf && buffer[3] === 0xa3) return 'matroska_webm';
  if (buffer.length >= 376 && buffer[0] === 0x47 && buffer[188] === 0x47) return 'mpegts';
  return null;
}

function inconclusiveError(error) {
  const name = String(error?.name || '');
  const code = String(error?.code || '');
  return /Abort|Timeout|Network|Fetch/i.test(name) || /TIMEOUT|ECONN|ENOTFOUND|EAI_AGAIN|NETWORK/i.test(code);
}

async function boundedFetch(url, headers, options, limit) {
  const remainingMs = options.deadlineMs - Date.now();
  if (options.remainingFetches <= 0 || remainingMs <= 0) {
    const error = new Error('probe budget exhausted');
    error.name = 'TimeoutError';
    throw error;
  }
  options.remainingFetches -= 1;
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), Math.min(options.timeoutMs, remainingMs));
  try {
    const response = await options.guardedFetch(
      options.fetchImpl,
      url,
      { method: 'GET', headers, redirect: 'follow', signal: controller.signal },
      { maxRedirects: options.maxRedirects },
    );
    const body = await readLimited(response, limit);
    return { response, body, text: clean(body.toString('utf8')) };
  } finally {
    clearTimeout(timer);
  }
}

async function probeSegment(url, headers, options) {
  try {
    const { response, body, text } = await boundedFetch(url, headers, options, 65536);
    if (!(response.status === 200 || response.status === 206)) return { playable: false, inconclusive: false, reason: `http_${response.status}` };
    const type = String(response.headers.get('content-type') || '').toLowerCase();
    if (/text\/html|application\/(?:json|xhtml)|^text\/plain/.test(type) || /^<!doctype html|^<html/i.test(text)) {
      return { playable: false, inconclusive: false, reason: 'segment_non_media_document' };
    }
    return { playable: Boolean(binaryKind(body) || body.length > 0), inconclusive: false, reason: body.length ? null : 'empty_segment' };
  } catch (error) {
    return { playable: false, inconclusive: inconclusiveError(error), reason: sanitize(error?.name || error?.code || error?.message || 'segment_error') };
  }
}

// A master is an existential transport graph, not the first listed URL.
// Keep alternative exploration bounded and only join the selected audio group.
// This does not claim video/audio decoding, native playback or content identity.
const MAX_HLS_VARIANTS = 3;
const MAX_HLS_AUDIO_RENDITIONS = 2;

async function probeAudioGroup(parsed, group, headers, options, depth) {
  if (!group) return { playable: true, hls_audio_playable: null };
  const rows = parsed.audioRows.filter(row => row.group === group)
    .sort((a, b) => Number(b.default) - Number(a.default));
  if (!rows.length) return { playable: false, inconclusive: false, kind: 'hls_audio_group_missing', hls_audio_playable: false };
  let failure = { playable: false, kind: 'hls_audio_no_segment', hls_audio_playable: false };
  let uncertain = rows.length > MAX_HLS_AUDIO_RENDITIONS;
  for (const row of rows.slice(0, MAX_HLS_AUDIO_RENDITIONS)) {
    if (!row.url) return { playable: true, hls_audio_playable: null };
    try {
      const audio = await boundedFetch(row.url, headers, options, 196608);
      if (!(audio.response.status === 200 || audio.response.status === 206)) {
        failure = { playable: false, kind: `hls_audio_http_${audio.response.status}`, hls_audio_playable: false };
        continue;
      }
      const result = await probeHlsText(audio.text, audio.response.url || row.url, headers, options, depth + 1);
      if (result.playable) return { playable: true, hls_audio_playable: true };
      uncertain ||= result.inconclusive === true;
      failure = { ...result, playable: false, hls_audio_playable: false };
    } catch (error) {
      uncertain ||= inconclusiveError(error);
      failure = { playable: false, kind: sanitize(error?.name || error?.code || 'hls_audio_error'), hls_audio_playable: false };
    }
  }
  return { ...failure, inconclusive: uncertain };
}

async function probeHlsText(text, baseUrl, headers, options, depth = 0) {
  const parsed = parseHls(text, baseUrl);
  if (!parsed.valid) return { playable: false, inconclusive: false, kind: 'hls_invalid_structure', hls_master: parsed.master };
  if (depth > 2) return { playable: false, inconclusive: true, kind: 'hls_nested_too_deep', hls_master: parsed.master };
  /* NIAKVIO_HLS_DURATION_COMPLETENESS_V1 */
  if (parsed.master) {
    let failure = { playable: false, kind: 'hls_no_variant', hls_variant_playable: false };
    let uncertain = parsed.variantRows.length > MAX_HLS_VARIANTS;
    for (const variant of parsed.variantRows.slice(0, MAX_HLS_VARIANTS)) {
      try {
        const child = await boundedFetch(variant.url, headers, options, 196608);
        if (!(child.response.status === 200 || child.response.status === 206)) {
          failure = { playable: false, kind: `hls_variant_http_${child.response.status}`, hls_variant_playable: false };
          continue;
        }
        const childProbe = await probeHlsText(child.text, child.response.url || variant.url, headers, options, depth + 1);
        if (!childProbe.playable) {
          uncertain ||= childProbe.inconclusive === true;
          failure = { ...childProbe, hls_variant_playable: false };
          continue;
        }
        const audio = await probeAudioGroup(parsed, variant.audioGroup, headers, options, depth);
        if (!audio.playable) {
          uncertain ||= audio.inconclusive === true;
          failure = { ...audio, hls_variant_playable: true };
          continue;
        }
        return {
          ...childProbe, playable: true, inconclusive: false, kind: 'hls',
          hls_master: true, hls_variant_playable: true,
          hls_external_audio_count: parsed.audio.length,
          hls_audio_playable: audio.hls_audio_playable ?? childProbe.hls_audio_playable ?? null,
        };
      } catch (error) {
        uncertain ||= inconclusiveError(error);
        failure = { playable: false, kind: sanitize(error?.name || error?.code || 'hls_variant_error'), hls_variant_playable: false };
      }
    }
    return { ...failure, playable: false, inconclusive: uncertain, hls_master: true, hls_external_audio_count: parsed.audio.length };
  }
  if (!parsed.segments.length) return { playable: false, inconclusive: false, kind: 'hls_no_media_segment', hls_master: false };
  const segment = await probeSegment(parsed.segments[0], headers, options);
  if (!segment.playable) return { playable: false, inconclusive: segment.inconclusive, kind: segment.reason || 'hls_segment_invalid', hls_master: false, hls_segment_playable: false };
  return {
    playable: true, inconclusive: false, kind: 'hls', hls_master: false,
    hls_variant_playable: null, hls_segment_playable: true,
    hls_external_audio_count: parsed.audio.length, hls_audio_playable: null,
    media_duration_seconds: parsed.durationSeconds,
    media_duration_complete: parsed.complete === true,
  };
}

async function probeDirectMedia(stream, supplied = {}) {
  const rawUrl = String(stream?.url || '').trim();
  if (!/^https?:\/\//i.test(rawUrl)) return { playable: false, inconclusive: false, kind: 'unsupported_url', host: null, status: null };
  let host;
  try { host = new URL(rawUrl).hostname.toLowerCase(); } catch { return { playable: false, inconclusive: false, kind: 'invalid_url', host: null, status: null }; }
  const options = {
    guardedFetch: supplied.guardedFetch,
    fetchImpl: supplied.fetchImpl || globalThis.fetch,
    timeoutMs: Math.max(3000, Math.min(Number(supplied.timeoutMs || 18000), 30000)),
    maxRedirects: Math.max(1, Math.min(Number(supplied.maxRedirects || 5), 8)),
  };
  options.remainingFetches = 16;
  options.deadlineMs = Date.now() + Math.min(60000, options.timeoutMs * 2);
  if (typeof options.guardedFetch !== 'function' || typeof options.fetchImpl !== 'function') throw new TypeError('guardedFetch and fetchImpl are required');
  const headers = Object.fromEntries(Object.entries(stream?.headers || {}).map(([key, value]) => [String(key), String(value)]));
  const manifestLike = /\.(?:m3u8|mpd)(?:$|[?#])/i.test(rawUrl);
  if (!manifestLike && !Object.keys(headers).some((key) => key.toLowerCase() === 'range')) headers.Range = 'bytes=0-196607';
  try {
    const top = await boundedFetch(rawUrl, headers, options, 196608);
    const status = top.response.status;
    const type = String(top.response.headers.get('content-type') || '').toLowerCase();
    const finalUrl = top.response.url || rawUrl;
    if (!(status === 200 || status === 206)) return { playable: false, inconclusive: false, kind: `http_${status}`, host, status };
    if (top.text.startsWith('#EXTM3U') || /mpegurl/.test(type) || /\.m3u8(?:$|[?#])/i.test(finalUrl)) {
      return { ...(await probeHlsText(top.text, finalUrl, headers, options)), host, status };
    }
    if (/^<\?xml[\s\S]*?<MPD[\s>]|^<MPD[\s>]/i.test(top.text) || /application\/(?:dash\+xml|mpd)/.test(type)) {
      const valid = /<MPD[\s>]/i.test(top.text) && /<(?:Representation|AdaptationSet)\b/i.test(top.text);
      return { playable: valid, inconclusive: false, kind: valid ? 'dash' : 'dash_invalid_structure', host, status };
    }
    const binary = binaryKind(top.body);
    if (binary) return { playable: true, inconclusive: false, kind: binary, host, status };
    if (/text\/html|application\/(?:json|xhtml)|^text\/plain/.test(type) || /^<!doctype html|^<html/i.test(top.text)) {
      return { playable: false, inconclusive: false, kind: 'non_media_document', host, status };
    }
    if (/^video\//.test(type)) return { playable: true, inconclusive: false, kind: type.split(';')[0], host, status };
    return { playable: false, inconclusive: false, kind: 'unverified_payload', host, status };
  } catch (error) {
    return { playable: false, inconclusive: inconclusiveError(error), kind: sanitize(error?.name || error?.code || error?.message || 'probe_error'), host, status: null };
  }
}

module.exports = { parseHls, probeDirectMedia };
