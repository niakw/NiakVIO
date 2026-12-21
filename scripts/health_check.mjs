#!/usr/bin/env node
// SPDX-License-Identifier: GPL-3.0-only
/**
 * Execute and probe staged Nuvio provider candidates.
 *
 * Quick mode is report-only. Deep mode supplies the evidence used by the
 * publication policy. Complete media files are never downloaded and endpoint
 * URLs are never written to reports or logs.
 */

import { spawn } from 'node:child_process';
import { promises as fs, readFileSync } from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import { fileURLToPath } from 'node:url';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const { inferSupportedTypes, isAnimeFocusedCatalogue, roundRobin } = require('./provider_semantics.cjs');
const { shouldRetryNoRequest } = require('./availability_fallback_policy.cjs');
const { guardedFetch } = require('./network_guard.cjs');
const { boundedDistinctHostsForCandidate, boundedFetchesForCandidate } = require('./source_owned_reader_budget.cjs');
const { streamIdentity, episodicIdentityRequired, WINDOWS_UA } = require('./nuvio_client_lab.cjs');
const {compareCatalogueIdentity}=require('./canonical_media_identity.cjs');
const { safeMediaFacts } = require('./media_observation.cjs');
const { safeHttpFacts } = require('./http_response_observation.cjs');
const { safeReaderProbe } = require('./reader_user_agent_probe.cjs');
const { safeAddressFields } = require('./address_reference.cjs');
const { safeObservedMediaProbe } = require('./observed_media_probe.cjs');
const { decodeVideoSample, planMp4Tail, buildMp4Prefix } = require('./media_sample_decode.cjs');
const { probeHealthHlsPath } = require('./hls_health_path.cjs');

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const STAGE = path.resolve(process.env.NUVIO_STAGE || path.join(ROOT, 'staging'));
const CONFIG_PATH = path.resolve(process.env.NUVIO_HEALTH_CONFIG || path.join(ROOT, 'health-config.json'));
const OUTPUT_DIR = path.resolve(process.env.NUVIO_HEALTH_OUTPUT || STAGE);
const REGISTRY_PATH = path.resolve(process.env.NUVIO_CANDIDATES_PATH || path.join(STAGE, 'candidates.json'));
const RESULTS_FILENAME = String(process.env.NUVIO_HEALTH_RESULTS_FILENAME || 'health-results.json');
const WORKER_PATH = path.join(ROOT, 'scripts', 'provider_worker.cjs');
function compareText(left, right) {
  const a = String(left);
  const b = String(right);
  return a < b ? -1 : a > b ? 1 : 0;
}

function requestedHealthMode(argv) {
  if (argv.includes('--retry')) return 'retry';
  if (argv.includes('--availability')) return 'availability';
  if (argv.includes('--deep')) return 'deep';
  return 'quick';
}

function defaultWorkerMemoryMb(mode) {
  if (mode === 'deep') return 512;
  if (mode === 'quick') return 384;
  return 256;
}

function playbackCategory(playbackVerified, identityStatus, durationIdentityMismatch, shortVodPreview, fallbackCategory) {
  if (playbackVerified) return 'playable';
  if (identityStatus === 'contradiction') return 'content_identity_mismatch';
  if (durationIdentityMismatch) return 'duration_identity_mismatch';
  if (shortVodPreview) return 'short_vod_preview';
  return fallbackCategory;
}

function fixtureRotationPeriod(mode) {
  if (mode === 'retry') return 60 * 60 * 1000;
  if (mode === 'availability') return 4 * 60 * 60 * 1000;
  return 24 * 60 * 60 * 1000;
}

function activationFixtureSelection(primary, fallback) {
  const healthyFallback = fallback.find((item) => item.status === 'healthy');
  if (healthyFallback) return [healthyFallback];
  if (fallback.length) return fallback;
  return primary;
}

function candidateScore(status, healthyAverage, coverageRatio, claims, fixtureResults) {
  if (status === 'healthy') return Math.round(healthyAverage * 0.8 + coverageRatio * 20);
  if (
    status === 'reachable'
    && claims.description_present
    && claims.max_height
    && claims.accepted_languages.length
  ) {
    return 25;
  }
  return Math.max(0, ...fixtureResults.map((item) => Number(item.score || 0)));
}

function ciClassification(status, inconclusiveStatuses) {
  if (inconclusiveStatuses.has(status)) return 'inconclusive';
  if (status === 'excluded' || status === 'unavailable') {
    return 'conclusive_failure';
  }
  if (status === 'healthy') return 'conclusive_success';
  return 'unknown';
}

function formatHealthDiagnosticSuffix(failures, errorSuffix) {
  let suffix = '';
  if (failures) suffix += `; failures=${failures}`;
  if (errorSuffix) suffix += `; error=${errorSuffix}`;
  return suffix;
}

const requestedMode = requestedHealthMode(process.argv);

const registry = JSON.parse(await fs.readFile(REGISTRY_PATH, 'utf8'));
function normalizedProviderFilterId(value) {
  return String(value || '').trim().toLowerCase().replaceAll('_', '-');
}
const requestedProviderFilter = new Set(
  String(process.env.NUVIO_HEALTH_PROVIDER_FILTER || '')
    .split(',')
    .map(normalizedProviderFilterId)
    .filter(Boolean),
);
if (requestedProviderFilter.size > 0) {
  const originalCandidates = Array.isArray(registry.candidates) ? registry.candidates : [];
  const selected = originalCandidates.filter((candidate) =>
    requestedProviderFilter.has(normalizedProviderFilterId(candidate?.canonical_id))
  );
  const selectedIds = new Set(selected.map((candidate) => normalizedProviderFilterId(candidate?.canonical_id)));
  const missing = [...requestedProviderFilter].filter((providerId) => !selectedIds.has(providerId)).sort(compareText);
  if (missing.length > 0) {
    throw new Error(`health provider filter missing staged candidates: ${missing.join(',')}`);
  }
  registry.candidates = selected;
  process.stdout.write(
    `FIELD_HEALTH_PROVIDER_FILTER requested=${requestedProviderFilter.size} selected=${selected.length} ids=${[...selectedIds].sort(compareText).join(',')}\n`,
  );
}
const config = JSON.parse(await fs.readFile(CONFIG_PATH, 'utf8'));
const modeConfig = config.modes?.[requestedMode] || config.modes?.quick || {};

function configuredWorkerMemoryMb() {
  const fallback = defaultWorkerMemoryMb(requestedMode);
  const configured = Number(process.env.NUVIO_WORKER_MEMORY_MB || modeConfig.worker_memory_mb || fallback);
  if (!Number.isFinite(configured)) return fallback;
  return Math.max(128, Math.min(2048, Math.round(configured)));
}

const workerMemoryMb = configuredWorkerMemoryMb();
const activationConfig = config.activation || {};
const executionConfig = config.execution_context || {};
function loadCloudflareClearances() {
  const raw = String(process.env.NUVIO_CLOUDFLARE_CLEARANCE_FILE || '').trim();
  if (!raw) return {};
  try {
    const data = JSON.parse(readFileSync(raw, 'utf8'));
    const rows = data && typeof data.providers === 'object' && data.providers ? data.providers : {};
    return rows && typeof rows === 'object' && !Array.isArray(rows) ? rows : {};
  } catch { return {}; }
}
const cloudflareClearances = loadCloudflareClearances();
function configuredConcurrency() {
  const fallback = Number(config.concurrency || 4);
  const requested = Number(process.env.NUVIO_HEALTH_CONCURRENCY || fallback);
  if (!Number.isFinite(requested)) return Math.max(1, Math.min(8, Math.round(fallback || 4)));
  return Math.max(1, Math.min(8, Math.round(requested)));
}

const concurrency = configuredConcurrency();
const ACCEPTED_AUDIO = new Set(
  (activationConfig.accepted_audio_languages || ['fr', 'en']).map((value) => String(value).toLowerCase()),
);
const ACCEPTED_SUBTITLES = new Set(
  (activationConfig.accepted_subtitle_languages || ['fr', 'en']).map((value) => String(value).toLowerCase()),
);
const ANIME_ORIGINAL_AUDIO = new Set(
  (activationConfig.anime_original_audio_languages || ['ja']).map((value) => String(value).toLowerCase()),
);

function timeoutSignal(milliseconds) {
  return AbortSignal.timeout(Math.max(1000, Number(milliseconds)));
}

function sanitizeError(value) {
  return String(value || 'unknown error')
    .replace(/(?:https?|magnet|acestream|torrent):[^\s"']+/gi, '[endpoint]')
    .replace(/[\r\n\t]+/g, ' ')
    .slice(0, 700);
}

function sanitizeStructuredError(value) {
  if (!value || typeof value !== 'object') {
    return value ? { name: 'Error', code: null, message: sanitizeError(value), phase: null, invocation: null, settings_profile: null, stack: null } : null;
  }
  return {
    name: sanitizeError(value.name || 'Error').slice(0, 120),
    code: value.code ? sanitizeError(value.code).slice(0, 120) : null,
    message: sanitizeError(value.message || 'unknown error'),
    phase: value.phase ? sanitizeError(value.phase).slice(0, 120) : null,
    invocation: value.invocation ? sanitizeError(value.invocation).slice(0, 120) : null,
    settings_profile: value.settings_profile ? sanitizeError(value.settings_profile).slice(0, 160) : null,
    stack: value.stack ? String(value.stack).replace(/(?:https?|magnet|acestream|torrent):[^\s"']+/gi, '[endpoint]').slice(0, 2400) : null,
  };
}

const BRAIN_CAUSAL_EVENT_KEYS = new Set([
  'external_script_candidates_found',
  'external_script_candidates_empty',
  'observed_reader_html_selected',
  'observed_reader_script_candidates',
  'observed_reader_script_empty',
  'observed_reader_bootstrap_docs',
  'external_script_tags_seen',
  'external_script_src_missing',
  'external_script_src_seen',
  'external_script_url_invalid',
  'external_script_origin_rejected',
  'external_script_duplicate',
  'external_script_fetch_attempted',
  'external_script_response_missing',
  'external_script_response_4xx',
  'external_script_response_5xx',
  'external_script_response_other',
  'external_script_redirect_rejected',
  'external_script_response_2xx',
  'external_script_length_rejected',
  'external_script_type_rejected',
  'external_script_html_rejected',
  'external_script_code_accepted',
  'external_script_static_requests_empty',
  'external_script_request_candidate',
  'external_script_request_origin_rejected',
  'external_script_request_executed',
  'external_script_request_response_accepted',
  'external_script_request_response_missing',
  'external_script_fetch_or_parse_error',
  'continuation_invoked',
  'continuation_doc_seen',
  'continuation_row_extracted',
  'continuation_row_origin_rejected',
  'continuation_row_duplicate_fingerprint',
  'continuation_row_duplicate_url',
  'continuation_row_executed',
  'continuation_external_script_seen',
  'continuation_external_fetch_accepted',
  'continuation_external_length_rejected',
  'continuation_external_type_rejected',
  'continuation_external_html_rejected',
  'continuation_external_code_accepted',
  'continuation_external_row_extracted',
  'continuation_external_row_origin_rejected',
  'continuation_external_row_executed',
  'continuation_external_doc_produced',
  'continuation_external_row_response_2xx',
  'continuation_external_row_response_3xx',
  'continuation_external_row_response_4xx',
  'continuation_external_row_response_401',
  'continuation_external_row_response_403',
  'continuation_external_row_response_404',
  'continuation_external_row_404_path_player_root_bare',
  'continuation_external_row_404_path_player_root_single_numeric',
  'continuation_external_row_404_path_player_root_single_idlike',
  'continuation_external_row_404_path_player_root_single_slug',
  'continuation_external_row_404_path_player_root_multi',
  'continuation_external_row_404_path_player_nested',
  'continuation_external_row_404_path_other',
  'continuation_external_row_404_query_present',
  'continuation_external_row_404_query_absent',
  'continuation_external_row_response_405',
  'continuation_external_row_response_409',
  'continuation_external_row_response_422',
  'continuation_external_row_response_429',
  'continuation_external_row_response_4xx_other',
  'continuation_external_row_method_get',
  'continuation_external_row_method_post',
  'continuation_external_row_body_none',
  'continuation_external_row_body_json',
  'continuation_external_row_body_form',
  'continuation_external_row_body_raw',
  'continuation_external_row_body_other',
  'continuation_external_row_cookie_present',
  'continuation_external_row_cookie_absent',
  'continuation_external_row_response_5xx',
  'continuation_external_row_response_other',
  'continuation_external_row_network_error',
  'continuation_external_row_redirect_same_origin',
  'continuation_external_row_redirect_cross_origin',
  'continuation_external_row_redirect_invalid',
  'continuation_external_call_seen',
  'continuation_external_fetch_call_seen',
  'continuation_external_member_call_seen',
  'continuation_external_ajax_call_seen',
  'continuation_external_xhr_call_seen',
  'continuation_external_static_url_rejected',
  'continuation_external_body_rejected',
  'continuation_external_intent_rejected',
  'continuation_external_intent_sensitive_rejected',
  'continuation_external_intent_player_path_rejected',
  'continuation_external_intent_other_rejected',
  'continuation_external_static_candidate_accepted',
  'continuation_external_url_value_unresolved',
  'continuation_external_url_address_rejected',
  'continuation_external_url_origin_rejected',
  'continuation_external_url_shape_identifier',
  'continuation_external_url_shape_member',
  'continuation_external_url_shape_template',
  'continuation_external_url_shape_concat',
  'continuation_external_url_shape_call',
  'continuation_external_url_shape_conditional',
  'continuation_external_url_shape_other',
  'continuation_external_url_identifier_collected_unresolved',
  'continuation_external_url_identifier_declaration_uncollected',
  'continuation_external_url_identifier_no_declaration',
  'continuation_external_url_identifier_rhs_identifier',
  'continuation_external_url_identifier_rhs_member',
  'continuation_external_url_identifier_rhs_template',
  'continuation_external_url_identifier_rhs_concat',
  'continuation_external_url_identifier_rhs_call',
  'continuation_external_url_identifier_rhs_conditional',
  'continuation_external_url_identifier_rhs_other',
]);

function safeBrainCausalEvents(value) {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return {};
  const out = {};
  for (const key of BRAIN_CAUSAL_EVENT_KEYS) {
    if (!Object.prototype.hasOwnProperty.call(value, key)) continue;
    const number = Number(value[key]);
    out[key] = Number.isFinite(number) ? Math.max(0, Math.min(256, Math.trunc(number))) : 0;
  }
  return out;
}

function median(values) {
  const cleaned = values.filter(Number.isFinite).sort((a, b) => a - b);
  if (!cleaned.length) return null;
  const middle = Math.floor(cleaned.length / 2);
  return cleaned.length % 2
    ? cleaned[middle]
    : Math.round((cleaned[middle - 1] + cleaned[middle]) / 2);
}

function qualityToHeight(value) {
  const text = String(value || '').toLowerCase();
  if (/\b(4k|uhd|2160p?)\b/.test(text)) return 2160;
  if (/\b(2k|1440p?)\b/.test(text)) return 1440;
  const matches = [...text.matchAll(/(?:^|\D)(2160|1440|1080|720|576|540|480|360|240)(?:p|\D|$)/g)];
  return matches.length ? Math.max(...matches.map((match) => Number(match[1]))) : null;
}

function normalizeLanguage(value) {
  if (!value) return null;
  const text = String(value).trim().toLowerCase();
  const aliases = new Map([
    ['english', 'en'], ['eng', 'en'], ['en-us', 'en'], ['en-gb', 'en'],
    ['french', 'fr'], ['français', 'fr'], ['francais', 'fr'], ['fre', 'fr'], ['fra', 'fr'],
    ['japanese', 'ja'], ['jpn', 'ja'], ['jp', 'ja'],
    ['hindi', 'hi'], ['spanish', 'es'], ['german', 'de'], ['italian', 'it'],
    ['portuguese', 'pt'], ['arabic', 'ar'], ['korean', 'ko'], ['chinese', 'zh'],
  ]);
  return aliases.get(text)
    || (text.match(/^[a-z]{2,3}(?:-[a-z]{2})?$/) ? text.slice(0, 2) : text.slice(0, 30));
}

function addLanguage(target, value) {
  const normalized = normalizeLanguage(value);
  if (normalized) target.add(normalized);
}

function inferLanguagesFromText(text, audioLanguages, subtitleLanguages) {
  const value = String(text || '').toLowerCase();
  if (/\b(vf|truefrench|french|français|francais)\b/.test(value)) addLanguage(audioLanguages, 'fr');
  if (/\b(english|eng|dual audio|multi audio)\b/.test(value)) addLanguage(audioLanguages, 'en');
  if (/\b(japanese|japonais|jpn|vo jap)\b/.test(value)) addLanguage(audioLanguages, 'ja');
  if (/\b(vostfr|sub(?:title)?s? fr|french sub)\b/.test(value)) addLanguage(subtitleLanguages, 'fr');
  if (/\b(vosta|english sub|sub(?:title)?s? en)\b/.test(value)) addLanguage(subtitleLanguages, 'en');
}

function parseAttributeList(value) {
  const result = {};
  for (const match of String(value || '').matchAll(/([A-Z0-9-]+)=("[^"]*"|[^,]*)/gi)) {
    result[match[1].toUpperCase()] = match[2].replace(/^"|"$/g, '');
  }
  return result;
}

function parseHls(text, baseUrl) {
  const verifiedHeights = [];
  const audioLanguages = new Set();
  const subtitleLanguages = new Set();
  const subtitleTracks = [];
  const audioTracks = [];
  const audioRenditions = [];
  const codecs = new Set();
  const hdrFormats = new Set();
  const variants = [];
  const segments = [];
  const parts = [];
  let pendingSegment = false;
  let activeInitSegment = null;
  let activeInitInvalid = false;
  let initInvalid = false;
  let firstPartInit = null;
  let firstPartInitInvalid = false;
  let maxBandwidth = null;
  let totalDurationSeconds = 0;
  let durationEntryCount = 0;
  let initSegment = null;
  const lines = String(text || '').split(/\r?\n/);
  const hasHeader = lines.some((line) => line.trim() === '#EXTM3U');
  const isVod = lines.some((line) => line.trim() === '#EXT-X-ENDLIST');

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index].trim();
    if (line.startsWith('#EXTINF:')) {
      const duration = Number(line.slice('#EXTINF:'.length).split(',')[0]);
      if (Number.isFinite(duration) && duration >= 0) {
        totalDurationSeconds += duration;
        durationEntryCount += 1;
        pendingSegment = true;
      }
    } else if (line.startsWith('#EXT-X-MAP:')) {
      const attrs = parseAttributeList(line.slice('#EXT-X-MAP:'.length));
      activeInitSegment = null;
      activeInitInvalid = true;
      if (attrs.URI) {
        try { activeInitSegment = new URL(attrs.URI, baseUrl).href; activeInitInvalid = false; } catch {}
      }
    } else if (line.startsWith('#EXT-X-STREAM-INF:')) {
      const attrs = parseAttributeList(line.slice('#EXT-X-STREAM-INF:'.length));
      const resolution = String(attrs.RESOLUTION || '').match(/(\d+)x(\d+)/i);
      const bandwidth = Number(attrs['AVERAGE-BANDWIDTH'] || attrs.BANDWIDTH || 0) || 0;
      const next = lines.slice(index + 1).find((candidate) => candidate.trim() && !candidate.trim().startsWith('#'));
      if (resolution) verifiedHeights.push(Number(resolution[2]));
      if (bandwidth) maxBandwidth = Math.max(maxBandwidth || 0, bandwidth);
      for (const codec of String(attrs.CODECS || '').split(',').map((item) => item.trim()).filter(Boolean)) {
        codecs.add(codec);
      }
      if (attrs['VIDEO-RANGE']) hdrFormats.add(attrs['VIDEO-RANGE'].toUpperCase());
      if (next) {
        try {
          variants.push({
            url: new URL(next.trim(), baseUrl).href,
            height: resolution ? Number(resolution[2]) : null,
            bandwidth,
            audioGroup: attrs.AUDIO || null,
            codecList: String(attrs.CODECS || '').split(',').map(value => value.trim()).filter(Boolean),
            videoRange: attrs['VIDEO-RANGE'] ? attrs['VIDEO-RANGE'].toUpperCase() : null,
          });
        } catch {}
      }
    } else if (line.startsWith('#EXT-X-MEDIA:')) {
      const attrs = parseAttributeList(line.slice('#EXT-X-MEDIA:'.length));
      const type = String(attrs.TYPE || '').toUpperCase();
      if (type === 'AUDIO') {
        const language = normalizeLanguage(attrs.LANGUAGE || attrs.NAME);
        addLanguage(audioLanguages, language);
        let audioUrl = null;
        if (attrs.URI) {
          try {
            audioUrl = new URL(attrs.URI, baseUrl).href;
            audioTracks.push({
              language,
              name: attrs.NAME || null,
              url: audioUrl,
            });
          } catch {}
        }
        if (attrs['GROUP-ID'] && (!attrs.URI || audioUrl)) {
          audioRenditions.push({group:attrs['GROUP-ID'], url:audioUrl, language, default:attrs.DEFAULT === 'YES'});
        }
      }
      if (type === 'SUBTITLES') {
        const language = normalizeLanguage(attrs.LANGUAGE || attrs.NAME);
        addLanguage(subtitleLanguages, language);
        if (attrs.URI) {
          try {
            subtitleTracks.push({
              language,
              url: new URL(attrs.URI, baseUrl).href,
              headers: {},
            });
          } catch {}
        }
      }
    } else if (line.startsWith('#EXT-X-PART:')) {
      const attrs = parseAttributeList(line.slice('#EXT-X-PART:'.length));
      if (attrs.URI) {
        try {
          if (!parts.length) { firstPartInit = activeInitSegment; firstPartInitInvalid = activeInitInvalid; }
          parts.push(new URL(attrs.URI, baseUrl).href);
        } catch {}
      }
    } else if (line && !line.startsWith('#') && pendingSegment) {
      try {
        if (!segments.length) { initSegment = activeInitSegment; initInvalid = activeInitInvalid; }
        segments.push(new URL(line, baseUrl).href);
      } catch {}
      pendingSegment = false;
    }
  }

  variants.sort((a, b) => (b.height || 0) - (a.height || 0) || b.bandwidth - a.bandwidth);
  const structurallyPlayable = variants.length > 0 || segments.length > 0 || parts.length > 0;
  const valid = hasHeader && structurallyPlayable;
  return {
    valid,
    verifiedHeights,
    audioLanguages,
    subtitleLanguages,
    subtitleTracks,
    audioTracks,
    audioRenditions,
    codecs,
    hdrFormats,
    maxBandwidth,
    variants,
    bestVariant: variants[0] || null,
    firstSegment: segments[0] || parts[0] || null,
    initSegment: segments.length ? initSegment : firstPartInit,
    initInvalid: segments.length ? initInvalid : firstPartInitInvalid,
    isVod,
    totalDurationSeconds: durationEntryCount ? totalDurationSeconds : null,
    durationEntryCount,
  };
}

function parseMpd(text) {
  const value = String(text || '');
  const verifiedHeights = [...value.matchAll(/\bheight=["'](\d+)["']/gi)].map((match) => Number(match[1]));
  const bandwidths = [...value.matchAll(/\bbandwidth=["'](\d+)["']/gi)].map((match) => Number(match[1]));
  const codecs = new Set([...value.matchAll(/\bcodecs=["']([^"']+)["']/gi)].map((match) => match[1]));
  const hdrFormats = new Set();
  if (/dolby\s*vision|dvh1|dvhe/i.test(value)) hdrFormats.add('DOLBY_VISION');
  if (/hdr10|smpte2084|pq/i.test(value)) hdrFormats.add('HDR10');
  if (/hlg/i.test(value)) hdrFormats.add('HLG');
  const audioLanguages = new Set();
  const subtitleLanguages = new Set();
  for (const match of value.matchAll(/<AdaptationSet\b[^>]*\b(?:lang|language)=["']([^"']+)["'][^>]*>/gi)) {
    const tag = match[0].toLowerCase();
    if (/contenttype=["']audio|mimetype=["']audio/i.test(tag)) addLanguage(audioLanguages, match[1]);
    if (/contenttype=["']text|mimetype=["'](?:text|application)/i.test(tag)) addLanguage(subtitleLanguages, match[1]);
  }
  return {
    valid: /<MPD[\s>]/i.test(value) && /<(Representation|AdaptationSet)\b/i.test(value),
    verifiedHeights,
    maxBandwidth: bandwidths.length ? Math.max(...bandwidths) : null,
    codecs,
    hdrFormats,
    audioLanguages,
    subtitleLanguages,
  };
}

async function readLimited(response, byteLimit) {
  if (!response.body) return Buffer.alloc(0);
  const reader = response.body.getReader();
  const chunks = [];
  let length = 0;
  try {
    while (length < byteLimit) {
      const { done, value } = await reader.read();
      if (done) break;
      const remaining = byteLimit - length;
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

function cleanHeaders(input = {}, rangeBytes = 262143) {
  const blocked = new Set(['host', 'content-length', 'connection', 'transfer-encoding']);
  const headers = {};
  for (const [key, value] of Object.entries(input || {})) {
    if (!blocked.has(String(key).toLowerCase()) && value != null) headers[key] = String(value);
  }
  headers.Range = headers.Range || `bytes=0-${Math.max(1023, rangeBytes)}`;
  headers['User-Agent'] = headers['User-Agent'] || String(executionConfig.default_user_agent || WINDOWS_UA);
  return headers;
}

async function fetchProbe(url, headers, timeoutMs, byteLimit, maxRedirects = Number(modeConfig.max_redirects || 5)) {
  const started = Date.now();
  const response = await guardedFetch(fetch, url, {
    method: 'GET',
    headers: cleanHeaders(headers, byteLimit - 1),
    signal: timeoutSignal(timeoutMs),
  }, { maxRedirects });
  const body = await readLimited(response, byteLimit);
  return {
    ok: response.ok || response.status === 206,
    status: response.status,
    contentType: response.headers.get('content-type') || '',
    contentLength: response.headers.get('content-length') || null,
    contentRange: response.headers.get('content-range') || null,
    // Ephemeral representation validators; never copied to evidence.
    etag: response.headers.get('etag') || null,
    contentEncoding: response.headers.get('content-encoding') || null,
    finalUrl: response.url || url,
    body,
    latencyMs: Date.now() - started,
  };
}

function bodyKind(body, contentType) {
  const type = String(contentType || '').toLowerCase();
  const text = body.slice(0, 32768).toString('utf8').trim();
  if (text.startsWith('#EXTM3U')) return 'hls';
  if (/<MPD[\s>]/i.test(text)) return 'dash';
  if (/WEBVTT/i.test(text.slice(0, 100)) || /^\d+\s*\r?\n\d{2}:\d{2}:\d{2}/.test(text)) return 'subtitle';
  if (body.length >= 8 && body.slice(4, 8).toString('ascii') === 'ftyp') return 'mp4';
  if (body.length >= 4 && body[0] === 0x1a && body[1] === 0x45 && body[2] === 0xdf && body[3] === 0xa3) return 'matroska';
  if (body.length >= 376 && body[0] === 0x47 && body[188] === 0x47) return 'mpegts';
  if (type.includes('mpegurl')) return 'hls';
  if (type.includes('dash+xml')) return 'dash';
  if (type.includes('text/vtt') || type.includes('subrip')) return 'subtitle';
  if (type.startsWith('video/') || type.startsWith('audio/') || type.includes('octet-stream')) return 'media';
  if (type.includes('text/html') || /^<!doctype html|^<html/i.test(text)) return 'html';
  if (type.includes('json') || /^[{[]/.test(text)) return 'json';
  return body.length ? 'unknown' : 'empty';
}

function readEbmlSize(body, offset) {
  if (!Buffer.isBuffer(body) || offset < 0 || offset >= body.length) return null;
  const first = body[offset];
  if (!first) return null;
  let length = 1;
  let marker = 0x80;
  while (length <= 8 && !(first & marker)) { marker >>= 1; length += 1; }
  if (length > 8 || offset + length > body.length) return null;
  let value = first & (marker - 1);
  for (let index = 1; index < length; index += 1) value = value * 256 + body[offset + index];
  return { length, value };
}

function readUnsignedBe(body, offset, length) {
  if (!Buffer.isBuffer(body) || length < 1 || length > 6 || offset < 0 || offset + length > body.length) return null;
  let value = 0;
  for (let index = 0; index < length; index += 1) value = value * 256 + body[offset + index];
  return Number.isSafeInteger(value) ? value : null;
}

function readFloatBe(body, offset, length) {
  if (!Buffer.isBuffer(body) || offset < 0 || offset + length > body.length) return null;
  if (length === 4) return body.readFloatBE(offset);
  if (length === 8) return body.readDoubleBE(offset);
  return null;
}

function findEbmlValues(body, idBytes, decoder, limit = 24) {
  const values = [];
  if (!Buffer.isBuffer(body) || !Array.isArray(idBytes) || !idBytes.length) return values;
  outer: for (let offset = 0; offset + idBytes.length + 1 < body.length; offset += 1) {
    for (let index = 0; index < idBytes.length; index += 1) {
      if (body[offset + index] !== idBytes[index]) continue outer;
    }
    const size = readEbmlSize(body, offset + idBytes.length);
    if (!size || size.value < 1 || size.value > 8) continue;
    const valueOffset = offset + idBytes.length + size.length;
    if (valueOffset + size.value > body.length) continue;
    const value = decoder(body, valueOffset, size.value, offset);
    if (value != null && Number.isFinite(value)) values.push({ value, offset });
    if (values.length >= limit) break;
  }
  return values;
}

function parseMatroskaMetadata(body) {
  if (!Buffer.isBuffer(body) || body.length < 64) return { heights: [], durationSeconds: null };
  const widths = findEbmlValues(body, [0xb0], (buffer, offset, length) => readUnsignedBe(buffer, offset, length))
    .filter((row) => row.value >= 64 && row.value <= 16384);
  const heightsRaw = findEbmlValues(body, [0xba], (buffer, offset, length) => readUnsignedBe(buffer, offset, length))
    .filter((row) => row.value >= 64 && row.value <= 16384);
  // PixelWidth (B0) and PixelHeight (BA) live close together inside the same
  // Matroska Video TrackEntry. Requiring a plausible nearby width avoids
  // treating an arbitrary BA byte in media payload as a video dimension.
  const heights = heightsRaw
    .filter((height) => widths.some((width) => Math.abs(width.offset - height.offset) <= 192))
    .map((row) => Math.round(row.value));

  const scales = findEbmlValues(body, [0x2a, 0xd7, 0xb1], (buffer, offset, length) => readUnsignedBe(buffer, offset, length));
  const durations = findEbmlValues(body, [0x44, 0x89], (buffer, offset, length) => readFloatBe(buffer, offset, length))
    .filter((row) => row.value > 0 && row.value < 1e12);
  const timecodeScale = scales.length ? scales[0].value : 1_000_000;
  const durationSeconds = durations.length ? durations[0].value * timecodeScale / 1_000_000_000 : null;
  return {
    heights: [...new Set(heights)].filter((value) => value >= 64 && value <= 16384),
    durationSeconds: Number.isFinite(durationSeconds) && durationSeconds >= 1 && durationSeconds <= 1_209_600 ? durationSeconds : null,
  };
}

function parseMp4TrackHeights(body) {
  const heights = [];
  if (!Buffer.isBuffer(body) || body.length < 96) return heights;
  // Track Header boxes carry width/height as unsigned 16.16 fixed-point
  // values. Searching a bounded Range sample avoids needing a full MP4 parser
  // or downloading the media payload.
  for (let index = 4; index + 100 <= body.length; index += 1) {
    if (body[index] !== 0x74 || body[index + 1] !== 0x6b || body[index + 2] !== 0x68 || body[index + 3] !== 0x64) continue;
    const start = index - 4;
    const size = body.readUInt32BE(start);
    if (size < 92 || start + Math.min(size, 104) > body.length) continue;
    const version = body[start + 8];
    const widthOffset = version === 1 ? start + 96 : start + 84;
    const heightOffset = version === 1 ? start + 100 : start + 88;
    if (heightOffset + 4 > body.length) continue;
    const width = body.readUInt32BE(widthOffset) / 65536;
    const height = body.readUInt32BE(heightOffset) / 65536;
    if (width >= 64 && width <= 16384 && height >= 64 && height <= 16384) {
      heights.push(Math.round(height));
    }
  }
  return heights;
}

function readUInt64BEAsNumber(body, offset) {
  if (!Buffer.isBuffer(body) || offset < 0 || offset + 8 > body.length) return null;
  const high = body.readUInt32BE(offset);
  const low = body.readUInt32BE(offset + 4);
  const value = high * 4294967296 + low;
  return Number.isSafeInteger(value) ? value : null;
}

function parseMp4MovieDurationSeconds(body) {
  if (!Buffer.isBuffer(body) || body.length < 40) return null;
  // Movie Header (mvhd) stores the media timescale and complete movie duration.
  // Scan only the bounded head/tail samples already fetched by the probe.
  for (let index = 4; index + 36 <= body.length; index += 1) {
    if (body[index] !== 0x6d || body[index + 1] !== 0x76 || body[index + 2] !== 0x68 || body[index + 3] !== 0x64) continue;
    const start = index - 4;
    const size = body.readUInt32BE(start);
    if (size < 32 || start + Math.min(size, 40) > body.length) continue;
    const version = body[start + 8];
    let timescale = null;
    let duration = null;
    if (version === 0 && start + 28 <= body.length) {
      timescale = body.readUInt32BE(start + 20);
      duration = body.readUInt32BE(start + 24);
    } else if (version === 1 && start + 40 <= body.length) {
      timescale = body.readUInt32BE(start + 28);
      duration = readUInt64BEAsNumber(body, start + 32);
    }
    if (!Number.isFinite(timescale) || timescale <= 0 || !Number.isFinite(duration) || duration <= 0) continue;
    const seconds = duration / timescale;
    if (Number.isFinite(seconds) && seconds >= 1 && seconds <= 1_209_600) return seconds;
  }
  return null;
}

function contentRangeTotal(value) {
  const match = String(value || '').match(/bytes\s+\d+-\d+\/(\d+)/i);
  return match ? Number(match[1]) : null;
}

function looksLikeChallenge(text) {
  return /cloudflare|attention required|checking your browser|verify you are human|captcha|access denied|just a moment|security check/i
    .test(String(text || ''));
}

function classifyHttp(result) {
  const kind = bodyKind(result.body, result.contentType);
  const text = result.body.slice(0, 65536).toString('utf8');
  if ([401, 403, 429, 451].includes(result.status) || (kind === 'html' && looksLikeChallenge(text))) {
    return { category: 'blocked', kind, endpointReachable: false };
  }
  if ([404, 410].includes(result.status)) return { category: 'not_found', kind, endpointReachable: false };
  if (result.status === 408 || result.status === 425 || result.status >= 500) {
    return { category: 'host_down', kind, endpointReachable: false };
  }
  if (!result.ok) return { category: 'http_error', kind, endpointReachable: false };
  if (kind === 'html' || kind === 'json' || kind === 'empty') {
    return {
      category: kind === 'html' && looksLikeChallenge(text) ? 'blocked' : 'invalid_payload',
      kind,
      endpointReachable: false,
    };
  }
  return { category: 'endpoint_reachable', kind, endpointReachable: true };
}

function classifyNetworkError(error) {
  const message = String(error?.message || error || '').toLowerCase();
  if (/timeout|timed out|aborted|enotfound|eai_again|econnrefused|econnreset|etimedout|network socket|certificate|tls|socket hang up/.test(message)) {
    return 'host_down';
  }
  return 'probe_error';
}

function isDisallowedProtocol(url) {
  try {
    return !['http:', 'https:'].includes(new URL(url).protocol);
  } catch {
    return true;
  }
}

async function probeSubtitle(subtitle, streamHeaders, mode) {
  if (!subtitle?.url || isDisallowedProtocol(subtitle.url)) return null;
  try {
    const response = await fetchProbe(
      subtitle.url,
      { ...(streamHeaders || {}), ...(subtitle.headers || {}) },
      Number(mode.stream_probe_timeout_ms || 12000),
      65536,
    );
    const classification = classifyHttp(response);
    return {
      language: normalizeLanguage(subtitle.language),
      reachable: classification.endpointReachable && ['subtitle', 'unknown'].includes(classification.kind),
      category: classification.category,
      kind: classification.kind,
      latency_ms: response.latencyMs,
    };
  } catch (error) {
    return {
      language: normalizeLanguage(subtitle.language),
      reachable: false,
      category: classifyNetworkError(error),
      kind: null,
      latency_ms: null,
    };
  }
}

async function probeStream(stream, mode, fixture = null) {
  const audioLanguages = new Set();
  const subtitleLanguages = new Set();
  const reportedHeights = [];
  const verifiedHeights = [];
  const codecs = new Set();
  const hdrFormats = new Set();
  const timeoutMs = Number(mode.stream_probe_timeout_ms || 12000);
  const sampleBytes = Number(mode.sample_bytes || 262144);
  const minimumVodDurationSeconds = Math.max(0, Number(mode.minimum_vod_duration_seconds || 60));
  let maxBandwidth = null;
  let mediaDurationSeconds = null;
  let durationIdentityAuthoritative = false;
  let shortVodPreview = false;
  let mediaDecode = null;
  let contentIdentity = compareCatalogueIdentity(stream, fixture || {});

  const reported = qualityToHeight(`${stream.quality || ''} ${stream.title || ''} ${stream.url || ''}`);
  if (reported) reportedHeights.push(reported);
  addLanguage(audioLanguages, stream.language);
  inferLanguagesFromText(`${stream.title || ''} ${stream.name || ''}`, audioLanguages, subtitleLanguages);
  for (const subtitle of stream.subtitles || []) addLanguage(subtitleLanguages, subtitle.language);
  for (const track of stream.audioTracks || []) addLanguage(audioLanguages, track.language);

  const advertisedSubtitleEntries = [...(stream.subtitles || [])];

  let parsedUrl;
  try {
    parsedUrl = new URL(stream.url);
    if (!['http:', 'https:'].includes(parsedUrl.protocol)) {
      throw new Error(`disallowed protocol ${parsedUrl.protocol}`);
    }
  } catch (error) {
    return {
      endpoint_reachable: false,
      reachable: false,
      playback_verified: false,
      payload_verified: false,
      category: 'disallowed_or_invalid_url',
      error: sanitizeError(error),
      reportedHeights,
      verifiedHeights,
      audioLanguages: [...audioLanguages],
      subtitleLanguages: [...subtitleLanguages],
      accepted_audio_languages: [...audioLanguages].filter((value) => ACCEPTED_AUDIO.has(value)),
      accepted_subtitle_languages: [...subtitleLanguages].filter((value) => ACCEPTED_SUBTITLES.has(value)),
      accepted_subtitles_advertised: advertisedSubtitleEntries.filter((subtitle) => {
        const language = normalizeLanguage(subtitle?.language);
        return language && ACCEPTED_SUBTITLES.has(language);
      }).length,
      accepted_subtitles_reachable: 0,
      subtitles_advertised: advertisedSubtitleEntries.length,
      subtitles_reachable: 0,
      content_identity_status: contentIdentity.status,
      content_identity_reason: contentIdentity.reason,
      codecs: [],
      hdrFormats: [],
      host: null,
    };
  }

  try {
    const result = await fetchProbe(parsedUrl.href, stream.headers || {}, timeoutMs, sampleBytes);
    const classification = classifyHttp(result);
    const lowerPath = new URL(result.finalUrl).pathname.toLowerCase();
    const text = result.body.toString('utf8');
    let kind = classification.kind === 'unknown' ? 'direct' : classification.kind;
    let variantReachable = null;
    let segmentReachable = null;
    let audioManifestReachable = null;
    let audioSegmentReachable = null;
    let payloadVerified = false;
    let playbackVerified = false;
    let directSignatureVerified = false;
    let hlsProbeInconclusive = false;
    let hlsVariantsAttempted = 0;
    let hlsQualifiedMaster = false;

    if (classification.endpointReachable && (lowerPath.includes('.m3u8') || kind === 'hls')) {
      kind = 'hls';
      const master = parseHls(text, result.finalUrl);
      mediaDurationSeconds = master.totalDurationSeconds;
      durationIdentityAuthoritative = Boolean(master.isVod);
      shortVodPreview = Boolean(master.isVod && master.totalDurationSeconds != null && master.totalDurationSeconds < minimumVodDurationSeconds);
      payloadVerified = master.valid && !shortVodPreview;
      master.subtitleLanguages.forEach((value) => subtitleLanguages.add(value));
      advertisedSubtitleEntries.push(...(master.subtitleTracks || []));
      if (mode.probe_best_variant || mode.probe_first_segment) {
        hlsQualifiedMaster = master.variants.length > 0;
        // Retain advertised qualities separately from the actually reached path.
        reportedHeights.push(...master.verifiedHeights);
        const qualified = await probeHealthHlsPath(master, stream.headers || {}, mode, timeoutMs, minimumVodDurationSeconds, {
          fetchProbe, classifyHttp, parseHls, decodeVideoSample, acceptedAudio:ACCEPTED_AUDIO,
        });
        hlsProbeInconclusive = qualified.inconclusive;
        hlsVariantsAttempted = qualified.variantsAttempted;
        shortVodPreview = shortVodPreview || qualified.shortVodPreview;
        payloadVerified = payloadVerified && !shortVodPreview;
        variantReachable = qualified.ok;
        segmentReachable = mode.probe_first_segment ? qualified.ok && qualified.segmentReachable === true : null;
        audioManifestReachable = qualified.ok;
        const selectedAudioRequired = qualified.audioRequired === true;
        audioSegmentReachable = selectedAudioRequired && mode.probe_first_segment ? qualified.ok : null;
        mediaDecode = qualified.mediaDecode;
        if (qualified.ok) {
          const parsedVariant = qualified.playlist;
          mediaDurationSeconds = parsedVariant.totalDurationSeconds;
          durationIdentityAuthoritative = Boolean(parsedVariant.isVod);
          if (qualified.variant?.height) verifiedHeights.push(qualified.variant.height);
          parsedVariant.verifiedHeights.forEach(value => verifiedHeights.push(value));
          qualified.audioLanguages.forEach(value => audioLanguages.add(value));
          parsedVariant.audioLanguages.forEach(value => audioLanguages.add(value));
          parsedVariant.subtitleLanguages.forEach(value => subtitleLanguages.add(value));
          if (parsedVariant !== master) advertisedSubtitleEntries.push(...(parsedVariant.subtitleTracks || []));
          parsedVariant.codecs.forEach(value => codecs.add(value));
          parsedVariant.hdrFormats.forEach(value => hdrFormats.add(value));
          for (const codec of qualified.variant?.codecList || []) codecs.add(codec);
          if (qualified.variant?.videoRange) hdrFormats.add(qualified.variant.videoRange);
          maxBandwidth = qualified.variant?.bandwidth || parsedVariant.maxBandwidth || null;
        }
        playbackVerified = payloadVerified && qualified.ok
          && (mode.probe_first_segment ? segmentReachable === true : true)
          && (mode.probe_first_segment && selectedAudioRequired ? audioSegmentReachable === true : true);
      } else {
        // Quick is report-only, so keep announced quality/language metadata;
        // it must not become a terminal segment or decoded-media proof.
        verifiedHeights.push(...master.verifiedHeights);
        master.audioLanguages.forEach(value => audioLanguages.add(value));
        master.codecs.forEach(value => codecs.add(value));
        master.hdrFormats.forEach(value => hdrFormats.add(value));
        maxBandwidth = master.maxBandwidth;
        if (!master.bestVariant) variantReachable = true;
        if (!master.audioTracks.length) audioManifestReachable = true;
        playbackVerified = payloadVerified;
      }
    } else if (classification.endpointReachable && (lowerPath.includes('.mpd') || kind === 'dash')) {
      kind = 'dash';
      const mpd = parseMpd(text);
      payloadVerified = mpd.valid;
      playbackVerified = mpd.valid;
      verifiedHeights.push(...mpd.verifiedHeights);
      mpd.audioLanguages.forEach((value) => audioLanguages.add(value));
      mpd.subtitleLanguages.forEach((value) => subtitleLanguages.add(value));
      mpd.codecs.forEach((value) => codecs.add(value));
      mpd.hdrFormats.forEach((value) => hdrFormats.add(value));
      maxBandwidth = mpd.maxBandwidth;
    } else if (classification.endpointReachable && ['mp4', 'matroska', 'mpegts'].includes(kind)) {
      directSignatureVerified = true;
      payloadVerified = true;
      playbackVerified = true;
      let verifiedMp4Tail = null;
      if (mode.verify_media_decode === true) {
        mediaDecode = await decodeVideoSample(result.body);
        // A non-faststart MP4 has its complete movie index after the media
        // bytes. Only one exact, small, strong-validator range is allowed.
        // No expanded decoder budget, no redirects and no fabricated payload.
        const plan = kind === 'mp4' && mediaDecode.outcome === 'failed' ? planMp4Tail(result) : null;
        if (plan) {
          try {
            const headers = Object.fromEntries(Object.entries(stream.headers || {}).filter(([name]) =>
              !['range','if-range','accept-encoding'].includes(name.toLowerCase())));
            const tail = await fetchProbe(result.finalUrl, {
              ...headers, Range: `bytes=${plan.start}-${plan.end}`,
              'If-Range': result.etag, 'Accept-Encoding': 'identity',
            }, timeoutMs, plan.end - plan.start + 1, 0);
            const reconstructed = buildMp4Prefix(result, tail);
            if (reconstructed) {
              verifiedMp4Tail = tail.body;
              const retry = await decodeVideoSample(reconstructed);
              if (retry.outcome === 'decoded') mediaDecode = retry;
            }
          } catch { /* Missing or inconsistent index remains unproven. */ }
        }
      }
      if (kind === 'mp4' && mode.inspect_direct_dimensions === true) {
        verifiedHeights.push(...parseMp4TrackHeights(result.body));
        mediaDurationSeconds = parseMp4MovieDurationSeconds(result.body);
        if (verifiedMp4Tail) {
          if (!verifiedHeights.length) verifiedHeights.push(...parseMp4TrackHeights(verifiedMp4Tail));
          if (mediaDurationSeconds == null) mediaDurationSeconds = parseMp4MovieDurationSeconds(verifiedMp4Tail);
        }
        if (!verifiedHeights.length || mediaDurationSeconds == null) {
          const total = contentRangeTotal(result.contentRange);
          if (Number.isFinite(total) && total > sampleBytes) {
            try {
              const tailStart = Math.max(0, total - sampleBytes);
              const tail = await fetchProbe(
                result.finalUrl,
                { ...(stream.headers || {}), Range: `bytes=${tailStart}-${total - 1}` },
                timeoutMs,
                sampleBytes,
              );
              if (tail.ok) {
                if (!verifiedHeights.length) verifiedHeights.push(...parseMp4TrackHeights(tail.body));
                if (mediaDurationSeconds == null) mediaDurationSeconds = parseMp4MovieDurationSeconds(tail.body);
              }
            } catch {}
          }
        }
      } else if (kind === 'matroska' && mode.inspect_direct_dimensions === true) {
        let metadata = parseMatroskaMetadata(result.body);
        verifiedHeights.push(...metadata.heights);
        mediaDurationSeconds = metadata.durationSeconds;
        if (!verifiedHeights.length || mediaDurationSeconds == null) {
          const total = contentRangeTotal(result.contentRange);
          if (Number.isFinite(total) && total > sampleBytes) {
            try {
              const tailStart = Math.max(0, total - sampleBytes);
              const tail = await fetchProbe(
                result.finalUrl,
                { ...(stream.headers || {}), Range: `bytes=${tailStart}-${total - 1}` },
                timeoutMs,
                sampleBytes,
              );
              if (tail.ok) {
                metadata = parseMatroskaMetadata(tail.body);
                if (!verifiedHeights.length) verifiedHeights.push(...metadata.heights);
                if (mediaDurationSeconds == null) mediaDurationSeconds = metadata.durationSeconds;
              }
            } catch {}
          }
        }
      }
    }

    let durationIdentityMismatch = false;
    let durationIdentityRatio = null;
    const expectedDurationMinutes = Number(fixture?.expectedDurationMinutes || 0);
    const expectedDurationSeconds = expectedDurationMinutes > 0 ? expectedDurationMinutes * 60 : null;
    if (
      playbackVerified
      && mode.verify_fixture_duration_identity === true
      && expectedDurationSeconds
      && (kind !== 'hls' || durationIdentityAuthoritative)
      && Number.isFinite(mediaDurationSeconds)
      && mediaDurationSeconds > 0
    ) {
      durationIdentityRatio = mediaDurationSeconds / expectedDurationSeconds;
      const minimumRatio = Math.max(0.05, Number(mode.minimum_fixture_duration_ratio || 0.55));
      const maximumRatio = Math.max(minimumRatio, Number(mode.maximum_fixture_duration_ratio || 1.8));
      if (durationIdentityRatio < minimumRatio || durationIdentityRatio > maximumRatio) {
        durationIdentityMismatch = true;
        playbackVerified = false;
        payloadVerified = false;
      }
    }

    // Duration is a plausibility check, never proof of a catalogue identity.
    if (contentIdentity.status === 'contradiction') {
      playbackVerified = false;
      payloadVerified = false;
    }

    const acceptedSubtitleEntries = advertisedSubtitleEntries.filter((subtitle) => {
      const language = normalizeLanguage(subtitle?.language);
      return language && ACCEPTED_SUBTITLES.has(language);
    });
    const subtitlesToProbe = [
      ...acceptedSubtitleEntries,
      ...advertisedSubtitleEntries.filter((subtitle) => !acceptedSubtitleEntries.includes(subtitle)),
    ].slice(0, Math.max(0, Number(mode.max_subtitles_to_probe ?? 1)));

    const subtitleProbes = [];
    if (mode.probe_subtitles) {
      for (const subtitle of subtitlesToProbe) {
        const checked = await probeSubtitle(subtitle, stream.headers || {}, mode);
        if (checked) subtitleProbes.push(checked);
      }
    }
    const subtitlesReachable = subtitleProbes.filter((item) => item.reachable).length;
    const acceptedSubtitlesReachable = subtitleProbes.filter(
      (item) => item.reachable && item.language && ACCEPTED_SUBTITLES.has(item.language),
    ).length;
    const effectiveHeight = Math.max(
      0,
      ...verifiedHeights,
      ...(playbackVerified && !hlsQualifiedMaster ? reportedHeights : []),
    ) || null;

    return {
      endpoint_reachable: classification.endpointReachable,
      reachable: playbackVerified,
      playback_verified: playbackVerified,
      payload_verified: payloadVerified,
      direct_signature_verified: directSignatureVerified,
      media_decode: mediaDecode,
      category: playbackCategory(playbackVerified, contentIdentity.status, durationIdentityMismatch, shortVodPreview, classification.category),
      http_status: result.status,
      kind,
      bytes_sampled: result.body.length,
      latency_ms: result.latencyMs,
      variant_reachable: variantReachable,
      segment_reachable: segmentReachable,
      audio_manifest_reachable: audioManifestReachable,
      audio_segment_reachable: audioSegmentReachable,
      hls_probe_inconclusive: hlsProbeInconclusive,
      hls_variants_attempted: hlsVariantsAttempted,
      media_duration_seconds: mediaDurationSeconds,
      expected_duration_seconds: expectedDurationSeconds,
      duration_identity_ratio: durationIdentityRatio,
      duration_identity_authoritative: kind !== 'hls' || durationIdentityAuthoritative,
      duration_identity_mismatch: durationIdentityMismatch,
      content_identity_status: contentIdentity.status,
      content_identity_reason: contentIdentity.reason,
      minimum_vod_duration_seconds: minimumVodDurationSeconds,
      short_vod_preview: shortVodPreview,
      reportedHeights,
      verifiedHeights,
      effective_height: effectiveHeight,
      maxBandwidth,
      codecs: [...codecs],
      hdrFormats: [...hdrFormats],
      audioLanguages: [...audioLanguages],
      subtitleLanguages: [...subtitleLanguages],
      accepted_audio_languages: [...audioLanguages].filter((value) => ACCEPTED_AUDIO.has(value)),
      accepted_subtitle_languages: [...subtitleLanguages].filter((value) => ACCEPTED_SUBTITLES.has(value)),
      accepted_subtitles_advertised: acceptedSubtitleEntries.length,
      accepted_subtitles_reachable: acceptedSubtitlesReachable,
      subtitles_advertised: advertisedSubtitleEntries.length,
      subtitles_reachable: subtitlesReachable,
      host: parsedUrl.hostname,
    };
  } catch (error) {
    return {
      endpoint_reachable: false,
      reachable: false,
      playback_verified: false,
      payload_verified: false,
      category: classifyNetworkError(error),
      error: sanitizeError(error),
      reportedHeights,
      verifiedHeights,
      effective_height: null,
      maxBandwidth,
      codecs: [...codecs],
      hdrFormats: [...hdrFormats],
      audioLanguages: [...audioLanguages],
      subtitleLanguages: [...subtitleLanguages],
      accepted_audio_languages: [...audioLanguages].filter((value) => ACCEPTED_AUDIO.has(value)),
      accepted_subtitle_languages: [...subtitleLanguages].filter((value) => ACCEPTED_SUBTITLES.has(value)),
      accepted_subtitles_advertised: advertisedSubtitleEntries.filter((subtitle) => {
        const language = normalizeLanguage(subtitle?.language);
        return language && ACCEPTED_SUBTITLES.has(language);
      }).length,
      accepted_subtitles_reachable: 0,
      subtitles_advertised: advertisedSubtitleEntries.length,
      subtitles_reachable: 0,
      content_identity_status: contentIdentity.status,
      content_identity_reason: contentIdentity.reason,
      host: parsedUrl.hostname,
    };
  }
}

function rotateSlice(items, start, count) {
  if (!items.length || count <= 0) return [];
  const output = [];
  const wanted = Math.min(count, items.length);
  for (let offset = 0; offset < wanted; offset += 1) {
    output.push(items[(start + offset) % items.length]);
  }
  return output;
}

function evenlySpacedSlice(items, count) {
  if (!items.length || count <= 0) return [];
  const wanted = Math.min(count, items.length);
  if (wanted === items.length) return [...items];
  if (wanted === 1) return [items[Math.floor(items.length / 2)]];
  const indexes = Array.from({ length: wanted }, (_, index) => (
    Math.round(index * (items.length - 1) / (wanted - 1))
  ));
  return indexes.map((index) => items[index]);
}

function rankedDeepStreamCandidates(items, count) {
  if (!items.length || count <= 0) return [];
  const wanted = Math.min(count, items.length);
  const decorated = items.map((stream, index) => ({
    stream,
    index,
    claimedHeight: qualityToHeight(`${stream?.quality || ''} ${stream?.title || ''} ${stream?.url || ''}`) || 0,
  }));
  // Keep the first mirror in the candidate set because it is often the upstream
  // preferred choice, then spend the remaining bounded budget on the strongest
  // declared HD/4K candidates. Declared quality only selects what to probe; it
  // never passes activation until the media probe itself verifies playback.
  const selected = [decorated[0]];
  const rankedRest = decorated.slice(1).sort((left, right) => (
    right.claimedHeight - left.claimedHeight || left.index - right.index
  ));
  for (const row of rankedRest) {
    if (selected.length >= wanted) break;
    selected.push(row);
  }
  if (selected.length < wanted) {
    for (const stream of evenlySpacedSlice(items, wanted)) {
      if (selected.length >= wanted) break;
      if (!selected.some((row) => row.stream === stream)) {
        selected.push({ stream, index: items.indexOf(stream), claimedHeight: 0 });
      }
    }
  }
  return selected.map((row) => row.stream);
}

function withCategory(items, category) {
  return (items || []).map((item) => ({ ...item, category }));
}

function candidateProfile(candidate) {
  const types = inferSupportedTypes(candidate);
  const animeMovieScope = isAnimeFocusedCatalogue(candidate);
  const movieFixtures = withCategory(
    animeMovieScope ? (config.fixtures.anime_movie || config.fixtures.movie) : config.fixtures.movie,
    'movie',
  ).map((fixture) => (animeMovieScope ? { ...fixture, animeMovie: true } : fixture));
  const tvFixtures = withCategory(config.fixtures.tv, 'tv');
  const animeFixtures = withCategory(config.fixtures.anime, 'anime');
  const fixtureGroups = {
    movie: movieFixtures,
    tv: tvFixtures,
    anime: animeFixtures,
  };
  const requiredCategories = ['movie', 'tv', 'anime'].filter((type) => types.includes(type));
  const pool = roundRobin(requiredCategories.map((type) => fixtureGroups[type] || []));

  if (!pool.length) {
    return {
      types: ['movie', 'tv'],
      anime: false,
      pool: roundRobin([movieFixtures, tvFixtures]),
      requiredCategories: ['movie', 'tv'],
      fixtureGroups,
    };
  }
  return {
    types,
    anime: types.includes('anime'),
    pool,
    requiredCategories,
    fixtureGroups,
  };
}

function fixtureKey(fixture) {
  return [
    fixture.category || fixture.mediaType || 'unknown',
    String(fixture.tmdbId),
    fixture.season ?? '',
    fixture.episode ?? '',
  ].join(':');
}

const fixtureDurationCache = new Map();

async function hydrateFixtureExpectedDuration(fixture) {
  const configured = Number(fixture?.expectedDurationMinutes || 0);
  if (Number.isFinite(configured) && configured > 0) {
    return { ...fixture, expectedDurationSource: fixture.expectedDurationSource || 'configured' };
  }

  const tmdbId = String(fixture?.tmdbId || '').trim();
  const accessToken = String(process.env.TMDB_ACCESS_TOKEN || '').trim();
  const apiKey = String(process.env.TMDB_API_KEY || '').trim();
  if (!tmdbId || (!accessToken && !apiKey)) return { ...fixture };

  const category = String(fixture?.category || fixture?.mediaType || '').toLowerCase();
  const season = Number(fixture?.season);
  const episode = Number(fixture?.episode);
  const episodic = Number.isInteger(season) && season >= 0 && Number.isInteger(episode) && episode > 0;
  const cacheKey = [category, tmdbId, episodic ? season : '', episodic ? episode : ''].join(':');
  if (fixtureDurationCache.has(cacheKey)) {
    const cached = fixtureDurationCache.get(cacheKey);
    return cached ? { ...fixture, expectedDurationMinutes: cached, expectedDurationSource: 'tmdb-runtime' } : { ...fixture };
  }

  try {
    const pathName = category === 'movie' && !episodic
      ? '/3/movie/' + encodeURIComponent(tmdbId)
      : episodic
        ? '/3/tv/' + encodeURIComponent(tmdbId) + '/season/' + season + '/episode/' + episode
        : '/3/tv/' + encodeURIComponent(tmdbId);
    const url = new URL('https://api.themoviedb.org' + pathName);
    const headers = { Accept: 'application/json' };
    if (accessToken) headers.Authorization = 'Bearer ' + accessToken;
    else url.searchParams.set('api_key', apiKey);

    const response = await fetch(url, {
      method: 'GET',
      headers,
      redirect: 'error',
      signal: timeoutSignal(5000),
    });
    if (!response.ok) {
      fixtureDurationCache.set(cacheKey, null);
      return { ...fixture };
    }
    const payload = await response.json();
    let runtime = Number(payload?.runtime || 0);
    if (!(runtime > 0) && Array.isArray(payload?.episode_run_time)) {
      runtime = Number(payload.episode_run_time.find((value) => Number(value) > 0) || 0);
    }
    if (!(runtime > 0)) runtime = Number(payload?.last_episode_to_air?.runtime || 0);
    if (!Number.isFinite(runtime) || runtime <= 0 || runtime > 600) {
      fixtureDurationCache.set(cacheKey, null);
      return { ...fixture };
    }
    const rounded = Math.round(runtime);
    fixtureDurationCache.set(cacheKey, rounded);
    return { ...fixture, expectedDurationMinutes: rounded, expectedDurationSource: 'tmdb-runtime' };
  } catch {
    fixtureDurationCache.set(cacheKey, null);
    return { ...fixture };
  }
}

function fixturesForCandidate(candidate) {
  const profile = candidateProfile(candidate);
  const limit = Math.max(1, Number(modeConfig.fixture_limit || 1));
  const period = fixtureRotationPeriod(requestedMode);
  const slot = Math.floor(Date.now() / period);
  const start = requestedMode === 'deep' ? 0 : slot % profile.pool.length;

  // Deep validation exercises every declared catalogue category. Each category
  // gets one deterministic primary title and its own alternates, so a catalogue
  // miss for one anime/movie/series cannot hide a working provider or replace a
  // last-known-good artifact with a false zero-stream regression.
  const groups = profile.fixtureGroups;
  let fixtures;
  if (requestedMode === 'deep' && modeConfig.fixture_limit_per_category === true) {
    const perCategory = Math.max(1, Math.min(4, Number(modeConfig.primary_fixture_limit_per_category || 1)));
    fixtures = profile.requiredCategories
      .flatMap((category) => (groups[category] || []).slice(0, perCategory))
      .filter(Boolean);
  } else {
    fixtures = rotateSlice(profile.pool, start, limit);
  }
  const selected = new Set(fixtures.map(fixtureKey));
  const fallbackPerCategory = requestedMode === 'deep'
    ? Math.max(0, Number(modeConfig.fallback_fixture_limit_per_category || 0))
    : requestedMode === 'availability' ? 1 : 0;
  const fallbackFixtures = [];
  for (const category of profile.requiredCategories) {
    const alternatives = (groups[category] || [])
      .filter((fixture) => !selected.has(fixtureKey(fixture)))
      .slice(0, fallbackPerCategory);
    fallbackFixtures.push(...alternatives);
  }
  return { profile, fixtures, fallbackFixtures };
}

function providerLocale(candidate) {
  const metadata = candidate.metadata || {};
  const declared = Array.isArray(metadata.contentLanguage)
    ? metadata.contentLanguage.map((value) => normalizeLanguage(value)).filter(Boolean)
    : [];
  const text = `${candidate.canonical_id || ''} ${metadata.name || ''} ${metadata.description || ''}`.toLowerCase();
  let language = null;
  if (declared.includes('fr') && /\b(fr|french|français|francais|vf|vostfr|multi)\b/.test(text)) language = 'fr';
  if (!language) language = declared.find((value) => ACCEPTED_AUDIO.has(value) || ACCEPTED_SUBTITLES.has(value));
  if (!language) language = declared[0] || String(executionConfig.default_locale || 'en-US').split('-')[0];
  const localeMap = {
    fr: 'fr-FR', en: 'en-US', ja: 'ja-JP', hi: 'hi-IN', es: 'es-ES',
    de: 'de-DE', it: 'it-IT', pt: 'pt-BR', ar: 'ar-SA', ko: 'ko-KR', zh: 'zh-CN',
  };
  return localeMap[language] || `${language}-${language.toUpperCase()}`;
}

function executionContextForCandidate(candidate) {
  const locale = executionConfig.derive_locale_from_provider_metadata === false
    ? String(executionConfig.default_locale || 'en-US')
    : providerLocale(candidate);
  const language = locale.split('-')[0];
  const metadata = candidate.metadata || {};
  const clearance = cloudflareClearances[String(candidate.canonical_id || '').trim().toLowerCase()] || null;
  return {
    providerId: candidate.canonical_id,
    source: candidate.source,
    ...(clearance && clearance.status === 'cleared'
      ? { cloudflareClearance: clearance, cloudflareNoAlpnTransport: true }
      : {}),
    locale,
    languages: [...new Set([locale, language])],
    platform: String(executionConfig.default_platform || 'android'),
    userAgent: String(executionConfig.default_user_agent || WINDOWS_UA),
    injectAcceptLanguage: executionConfig.inject_accept_language !== false,
    settings: {},
    storage: {
      nuvio_provider_id: String(candidate.canonical_id || ''),
      nuvio_provider_source: String(candidate.source || ''),
      nuvio_content_language: language,
      nuvio_has_settings: String(Boolean(metadata.hasSettings)),
    },
    maxSettingsProfiles: Math.max(1, Math.min(12, Number(modeConfig.max_settings_profiles || 6))),
    singleProfileZeroStreamPreflight: modeConfig.zero_stream_preflight === true && !Boolean(metadata.hasSettings),
    routeProofTrace: modeConfig.route_proof_trace === true,
    readerUserAgentProbe: modeConfig.reader_user_agent_probe === true,
    observedMediaProbe: modeConfig.observed_media_probe === true,
    networkLimits: {
      maxFetches: boundedFetchesForCandidate(candidate, {
        configuredFetches: Number(modeConfig.max_provider_fetches || 30),
      }),
      maxRedirects: Number(modeConfig.max_redirects || 5),
      maxResponseBytes: Number(modeConfig.max_provider_response_bytes || 5 * 1024 * 1024),
      maxTotalResponseBytes: Number(modeConfig.max_provider_total_response_bytes || 20 * 1024 * 1024),
      maxDistinctHosts: boundedDistinctHostsForCandidate(candidate, {
        maxFetches: boundedFetchesForCandidate(candidate, {
          configuredFetches: Number(modeConfig.max_provider_fetches || 30),
        }),
        configuredDistinctHosts: Number(modeConfig.max_provider_distinct_hosts || 20),
      }),
    },
  };
}

function appendTail(current, chunk, maxBytes) {
  const combined = Buffer.concat([Buffer.from(current), Buffer.from(chunk)]);
  const selected = combined.length <= maxBytes
    ? combined
    : combined.subarray(combined.length - maxBytes);
  return selected.toString('utf8');
}

function runWorker(candidate, fixture) {
  return new Promise((resolve) => {
    const providerPath = path.join(STAGE, candidate.local_path);
    const timeoutMs = Number(modeConfig.provider_timeout_ms || 45000);
    const context = { ...executionContextForCandidate(candidate), fixtureMetadata: fixture };
    if (context.readerUserAgentProbe === true || context.observedMediaProbe === true) context.providerDeadlineAtMs = Date.now() + timeoutMs;
    const nodeMajor = Number(String(process.versions.node || '').split('.')[0]) || 0;
    const permissionArgs = [
      '--permission',
      // Node <25 does not expose a network permission flag; networking remains
      // unrestricted by the permission model there. --allow-net was added in
      // Node 25, so passing it to the Node 24 CI runtime aborts before the worker
      // can emit NUVIO_HEALTH_RESULT.
      ...(nodeMajor >= 25 ? ['--allow-net'] : []),
      `--allow-fs-read=${path.join(ROOT, 'scripts')}`,
      `--allow-fs-read=${path.join(ROOT, 'node_modules')}`,
      `--allow-fs-read=${path.join(ROOT, 'package.json')}`,
      `--allow-fs-read=${STAGE}`,
    ];
    const child = spawn(process.execPath, [
      `--max-old-space-size=${workerMemoryMb}`,
      ...permissionArgs,
      WORKER_PATH,
      providerPath,
      JSON.stringify(fixture),
      JSON.stringify(context),
    ], {
      cwd: ROOT,
      env: {
        PATH: process.env.PATH || '',
        HOME: process.env.HOME || '',
        NODE_PATH: path.join(ROOT, 'node_modules'),
        NODE_NO_WARNINGS: '1',
        // The worker consumes these bootstrap-only names before provider module
        // initialization, removes them from process.env, exposes the canonical
        // TMDB globals only long enough for Core to capture its private closure,
        // then removes those globals before getStreams.
        NIAKVIO_TMDB_BOOTSTRAP_KEY: process.env.TMDB_API_KEY || '',
        NIAKVIO_TMDB_BOOTSTRAP_TOKEN: process.env.TMDB_ACCESS_TOKEN || '',
      },
      stdio: ['ignore', 'pipe', 'pipe'],
    });

    let settled = false;
    let stdout = '';
    let stderr = '';
    const finish = (value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      resolve(value);
    };
    const timer = setTimeout(() => {
      child.kill('SIGKILL');
      finish({
        ok: false,
        timeout: true,
        error: `provider exceeded ${timeoutMs} ms`,
        error_details: { name: 'ProviderTimeoutError', code: 'NUVIO_PROVIDER_TIMEOUT', message: `provider exceeded ${timeoutMs} ms`, phase: 'worker_process' },
        streams: [],
        stream_count: 0,
        worker_exit: { code: null, signal: 'SIGKILL' },
      });
    }, timeoutMs);

    const maxWorkerOutputBytes = 1024 * 1024;
    const maxWorkerErrorBytes = 32 * 1024;
    child.stdout.on('data', (chunk) => {
      // Keep the tail: the protocol marker is emitted after provider logs.
      stdout = appendTail(stdout, chunk, maxWorkerOutputBytes);
    });
    child.stderr.on('data', (chunk) => {
      // V8 writes the decisive heap-exhaustion message near the end.
      stderr = appendTail(stderr, chunk, maxWorkerErrorBytes);
    });
    child.on('error', (error) => finish({
      ok: false,
      error: error.message,
      error_details: { name: error.name || 'WorkerSpawnError', code: error.code || null, message: error.message, phase: 'worker_spawn' },
      streams: [],
      stream_count: 0,
      worker_exit: { code: null, signal: null },
    }));
    child.on('close', (code, signal) => {
      const markers = stdout.split(/\r?\n/).filter((line) => line.startsWith('NUVIO_HEALTH_RESULT='));
      const marker = markers.at(-1);
      if (!marker) {
        const memoryExhausted = /(?:heap out of memory|reached heap limit|allocation failed[^\n]*heap|ineffective mark-compacts)/i.test(stderr);
        const message = memoryExhausted
          ? `worker exceeded its ${workerMemoryMb} MB JavaScript heap limit`
          : `worker returned no result${stderr ? `: ${stderr.slice(-700)}` : ''}`;
        finish({
          ok: false,
          error: message,
          error_details: {
            name: memoryExhausted ? 'WorkerMemoryExhaustedError' : 'WorkerProtocolError',
            code: memoryExhausted ? 'NUVIO_WORKER_MEMORY_EXHAUSTED' : 'NUVIO_WORKER_NO_RESULT',
            message,
            phase: 'worker_process',
          },
          streams: [],
          stream_count: 0,
          worker_memory_mb: workerMemoryMb,
          worker_exit: { code, signal },
        });
        return;
      }
      try {
        const value = JSON.parse(marker.slice('NUVIO_HEALTH_RESULT='.length));
        value.worker_memory_mb = workerMemoryMb;
        value.worker_exit = { code, signal };
        if (code !== 0 && value.ok) {
          value.ok = false;
          value.error = value.error || `worker exited with code ${code}`;
          value.error_details = value.error_details || {
            name: 'WorkerExitError',
            code: 'NUVIO_WORKER_NONZERO_EXIT',
            message: value.error,
            phase: 'worker_process',
          };
        }
        finish(value);
      } catch (error) {
        finish({
          ok: false,
          error: `invalid worker JSON: ${error.message}`,
          error_details: { name: error.name || 'SyntaxError', code: 'NUVIO_WORKER_INVALID_JSON', message: error.message, phase: 'worker_protocol' },
          streams: [],
          stream_count: 0,
          worker_exit: { code, signal },
        });
      }
    });
  });
}

// Only counters, never provider strings, addresses, headers or response data.
function safeWorkerNetworkDiagnostics(value) {
  if (!value || typeof value !== 'object') return null;
  const keys = ['fetch_attempted', 'fetch_denied_budget', 'observations_total', 'observations_retained', 'observations_omitted'];
  if (!keys.every(key => Number.isSafeInteger(value[key]) && value[key] >= 0)) return null;
  if (value.fetch_limit !== null && (!Number.isSafeInteger(value.fetch_limit) || value.fetch_limit < 1)) return null;
  if (value.fetch_denied_budget > value.fetch_attempted ||
      value.observations_total !== value.observations_retained + value.observations_omitted) return null;
  return { fetch_limit: value.fetch_limit, ...Object.fromEntries(keys.map(key => [key, value[key]])) };
}

function providerRows(worker) {
  return (Array.isArray(worker.network_observations) ? worker.network_observations : [])
    .filter((item) => item && !item.infrastructure);
}

function acceptedPlayableProbe(probe) {
  if (!probe?.playback_verified) return false;
  // Stream-scope safety. Rejected siblings remain diagnostics but never enter
  // provider/type capability evidence.
  if (probe.content_identity_status === 'contradiction') return false;
  if (probe.duration_identity_mismatch === true) return false;
  const limit = Number(activationConfig.maximum_stream_median_latency_ms || 12000);
  if (!Number.isFinite(limit) || limit <= 0) return true;
  return !Number.isFinite(Number(probe.latency_ms)) || Number(probe.latency_ms) <= limit;
}

function summarizeIdentityMatchedQuality(playable) {
  // Quality and identity must be witnessed by the SAME accepted probe.
  // Heights describe verified media/playlist metadata, not decoded pixel dimensions.
  const matched = playable.filter(probe => probe.content_identity_status === 'match' && probe.payload_verified === true);
  const height = rows => Math.max(0, ...rows.flatMap(probe => (probe.verifiedHeights || []).filter(h => Number.isInteger(h) && h > 0))) || null;
  const decoded = matched.filter(probe => probe.media_decode?.outcome === 'decoded' && probe.media_decode.framesDecoded > 0);
  return {
    identity_matched_verified_max_height: height(matched),
    identity_matched_decoded_verified_max_height: height(decoded),
  };
}

function statusFrom(worker, probes) {
  // The worker already removes disallowed/invalid raw rows before exposing
  // worker.streams. Keep their count as stream-level diagnostics only.
  if (probes.some(acceptedPlayableProbe)) return { status: 'healthy', failureClass: null };

  const rows = providerRows(worker);
  const streamCount = Number(worker.stream_count || 0);
  const statuses = rows.map((item) => Number(item.status)).filter(Number.isInteger);
  const successfulRows = rows.filter((item) => Number.isInteger(Number(item.status)) && Number(item.status) >= 200 && Number(item.status) < 400);
  const meaningfulSuccess = successfulRows.filter((item) => ['search', 'content_lookup', 'episode', 'player'].includes(String(item.stage || '')));
  const blockedRows = rows.filter((item) => [401, 403, 429, 451].includes(Number(item.status)));
  const unavailableRows = rows.filter((item) => [404, 410].includes(Number(item.status)) || Number(item.status) >= 500);
  const networkFailures = rows.filter((item) => item.status == null && item.error);
  const invalidRequest = rows.some((item) => item.error_code === 'NUVIO_INVALID_REQUEST_ARGUMENT' || /object(?:%20|\s)*object/i.test(String(item.path_pattern || '')))
    || worker.error_details?.code === 'NUVIO_INVALID_REQUEST_ARGUMENT'
    || (worker.invocation_diagnostics || []).some((diag) => diag?.error?.code === 'NUVIO_INVALID_REQUEST_ARGUMENT');

  if (!worker.ok) {
    if (worker.error_details?.code === 'NUVIO_WORKER_MEMORY_EXHAUSTED') {
      return { status: 'runtime_error', failureClass: 'worker_memory_exhausted' };
    }
    if (invalidRequest) return { status: 'runtime_error', failureClass: 'invalid_request_arguments' };
    if (blockedRows.length && meaningfulSuccess.length === 0) return { status: 'blocked', failureClass: 'provider_http_blocked' };
    if (unavailableRows.length && meaningfulSuccess.length === 0) return { status: 'unavailable', failureClass: 'provider_http_unavailable' };
    if (worker.timeout || (networkFailures.length && statuses.length === 0)
      || /timeout|enotfound|eai_again|econnrefused|econnreset|network|fetch failed/i.test(String(worker.error || ''))) {
      return { status: 'provider_unreachable', failureClass: 'network_unreachable' };
    }
    return { status: 'runtime_error', failureClass: worker.error_details?.code || 'provider_runtime_exception' };
  }

  if (streamCount > 0) {
    const probeBlocked = probes.length > 0 && probes.every((probe) => probe.category === 'blocked');
    const probeUnavailable = probes.length > 0 && probes.every((probe) => ['host_down', 'not_found'].includes(probe.category));
    if (probeBlocked) return { status: 'degraded', failureClass: 'stream_http_blocked' };
    if (probeUnavailable) return { status: 'degraded', failureClass: 'stream_endpoint_unavailable' };
    return { status: 'degraded', failureClass: 'stream_not_playback_verified' };
  }

  if (invalidRequest) return { status: 'runtime_error', failureClass: 'invalid_request_arguments' };
  if (blockedRows.length && meaningfulSuccess.length === 0) return { status: 'blocked', failureClass: 'provider_http_blocked' };
  if (meaningfulSuccess.length > 0) return { status: 'no_streams', failureClass: 'content_lookup_completed_no_streams' };
  if (unavailableRows.length && successfulRows.length === 0) return { status: 'unavailable', failureClass: 'provider_http_unavailable' };
  if (networkFailures.length > 0 && statuses.length === 0) return { status: 'provider_unreachable', failureClass: 'network_unreachable' };
  if (successfulRows.length > 0) return { status: 'reachable', failureClass: 'origin_only_reachable' };
  if (statuses.length > 0) return { status: 'unavailable', failureClass: 'provider_http_error' };
  return { status: 'provider_unreachable', failureClass: 'no_provider_request_observed' };
}

function providerStatusFrom(worker) {
  const rows = providerRows(worker);
  const statuses = rows.map((item) => Number(item.status)).filter(Number.isInteger);
  const successfulRows = rows.filter((item) => Number.isInteger(Number(item.status)) && Number(item.status) >= 200 && Number(item.status) < 400);
  const meaningfulSuccess = successfulRows.filter((item) => ['search', 'content_lookup', 'episode', 'player'].includes(String(item.stage || '')));
  const blockedRows = rows.filter((item) => [401, 403, 429, 451].includes(Number(item.status)));
  const unavailableRows = rows.filter((item) => [404, 410].includes(Number(item.status)) || Number(item.status) >= 500);
  const networkFailures = rows.filter((item) => item.status == null && item.error);
  const invalidRequest = rows.some((item) => item.error_code === 'NUVIO_INVALID_REQUEST_ARGUMENT' || /object(?:%20|\s)*object/i.test(String(item.path_pattern || '')))
    || worker.error_details?.code === 'NUVIO_INVALID_REQUEST_ARGUMENT'
    || (worker.invocation_diagnostics || []).some((diag) => diag?.error?.code === 'NUVIO_INVALID_REQUEST_ARGUMENT');

  if (!worker.ok) {
    if (worker.error_details?.code === 'NUVIO_WORKER_MEMORY_EXHAUSTED') return { status: 'runtime_error', failureClass: 'worker_memory_exhausted' };
    if (invalidRequest) return { status: 'runtime_error', failureClass: 'invalid_request_arguments' };
    if (blockedRows.length && meaningfulSuccess.length === 0) return { status: 'blocked', failureClass: 'provider_http_blocked' };
    if (unavailableRows.length && meaningfulSuccess.length === 0) return { status: 'unavailable', failureClass: 'provider_http_unavailable' };
    if (worker.timeout || (networkFailures.length && statuses.length === 0)
      || /timeout|enotfound|eai_again|econnrefused|econnreset|network|fetch failed/i.test(String(worker.error || ''))) {
      return { status: 'provider_unreachable', failureClass: 'network_unreachable' };
    }
    return { status: 'runtime_error', failureClass: worker.error_details?.code || 'provider_runtime_exception' };
  }

  if (worker.provider_server_successful_response || meaningfulSuccess.length > 0 || successfulRows.length > 0) {
    return { status: 'reachable', failureClass: null };
  }
  if (invalidRequest) return { status: 'runtime_error', failureClass: 'invalid_request_arguments' };
  if (blockedRows.length) return { status: 'blocked', failureClass: 'provider_http_blocked' };
  if (unavailableRows.length && successfulRows.length === 0) return { status: 'unavailable', failureClass: 'provider_http_unavailable' };
  if (networkFailures.length > 0 && statuses.length === 0) return { status: 'provider_unreachable', failureClass: 'network_unreachable' };
  if (statuses.length > 0) return { status: 'unavailable', failureClass: 'provider_http_error' };
  return { status: 'provider_unreachable', failureClass: 'no_provider_request_observed' };
}

function providerScore(worker, providerStatus) {
  if (providerStatus === 'provider_unreachable' || providerStatus === 'runtime_error') return 0;
  if (providerStatus === 'unavailable') return 15;
  if (providerStatus === 'blocked') return 30;
  let score = 60;
  if (worker.ok) score += 10;
  if (worker.provider_server_successful_response) score += 15;
  const duration = Number(worker.duration_ms);
  const limit = Number(activationConfig.maximum_provider_median_latency_ms || 15000);
  if (Number.isFinite(duration) && Number.isFinite(limit) && duration <= limit) score += 15;
  return Math.min(100, score);
}

function streamQualityScore(probes, status) {
  if (status === 'no_streams') return 0;
  const playable = probes.filter(acceptedPlayableProbe);
  if (!playable.length) return 0;
  let score = 40;
  if (playable.length > 1) score += 5;
  if (playable.some((probe) => probe.payload_verified)) score += 10;
  if (playable.some((probe) => probe.segment_reachable === true || probe.direct_signature_verified || probe.kind === 'dash')) score += 10;
  const effectiveMax = Math.max(0, ...playable.map((probe) => probe.effective_height || 0));
  if (effectiveMax >= 2160) score += 15;
  else if (effectiveMax >= 1080) score += 12;
  else if (effectiveMax >= 720) score += 8;
  else if (effectiveMax >= 480) score += 4;
  const acceptedAudio = new Set(playable.flatMap((probe) => probe.accepted_audio_languages || []));
  const acceptedSubtitles = new Set(playable.flatMap((probe) => probe.accepted_subtitle_languages || []));
  if (acceptedAudio.size || acceptedSubtitles.size) score += 5;
  if (playable.some((probe) => (probe.accepted_subtitles_reachable || 0) > 0) || acceptedAudio.size) score += 3;
  const hosts = new Set(playable.map((probe) => probe.host).filter(Boolean));
  if (hosts.size >= 2) score += 3;
  if (playable.some((probe) => (probe.codecs || []).length)) score += 2;
  if (playable.some((probe) => (probe.hdrFormats || []).length)) score += 2;
  return Math.min(100, score);
}

function manifestClaims(candidate) {
  const metadata = candidate.metadata || {};
  const canonicalMetadata = candidate.canonical_metadata || {};
  const descriptions = [
    metadata.description,
    ...(Array.isArray(canonicalMetadata.descriptions) ? canonicalMetadata.descriptions : []),
  ].filter(Boolean).map((value) => String(value).trim()).filter(Boolean);
  const description = [...new Set(descriptions)].join(' ');
  const qualityMetadata = [metadata.quality, metadata.qualities, metadata.resolution, metadata.resolutions]
    .flat().filter((value) => value != null).join(' ');
  const text = `${candidate.canonical_id || ''} ${metadata.id || ''} ${metadata.name || ''} ${description} ${qualityMetadata}`
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
  const explicitHeight = qualityToHeight(text)
    || (/\b(?:full[ -]?hd|fhd)\b/.test(text) ? 1080 : null)
    || (/\b(?:high[ -]?quality|good[ -]?quality|bonne qualite|hd quality)\b/.test(text) ? 720 : null);
  const languages = new Set();
  const declaredLanguages = [
    ...(Array.isArray(metadata.contentLanguage) ? metadata.contentLanguage : []),
    ...(Array.isArray(canonicalMetadata.contentLanguage) ? canonicalMetadata.contentLanguage : []),
  ];
  for (const value of declaredLanguages) addLanguage(languages, value);
  if (/\b(vf|truefrench|french|francais|vostfr)\b/.test(text)) languages.add('fr');
  if (/\b(english|eng|dual[ -]?audio|multi[ -]?(?:language|langue))\b/.test(text)) languages.add('en');
  const types = inferSupportedTypes(candidate);
  const formats = [...new Set([
    ...(Array.isArray(metadata.formats) ? metadata.formats : []),
    ...(Array.isArray(canonicalMetadata.formats) ? canonicalMetadata.formats : []),
  ].map((v) => String(v).toLowerCase()))];
  const qualitySignals = [];
  if (explicitHeight) qualitySignals.push(`explicit_height:${explicitHeight}`);
  if (/\b(?:multi[ -]?quality|multiple quality|multi[ -]?resolution|multiple resolution)\b/.test(text)) qualitySignals.push('multiple_quality_options');
  if (/\b(?:direct links?|direct streams?|direct streaming|cdn direct|high[ -]?speed|lightning fast|fast streaming|streams? directs?|tres rapides?)\b/.test(text)) qualitySignals.push('direct_or_fast_delivery');
  if (/\b(?:multi[ -]?servers?|multiple (?:streaming )?servers?|server sources?)\b/.test(text)) qualitySignals.push('multiple_servers');
  if (/\b(?:gros catalogue|large catalogue|large catalog|big catalog|tres actif|very active|sorties du jour|latest .* daily|trending)\b/.test(text)) qualitySignals.push('catalogue_or_freshness');
  const accepted = [...languages].filter((value) => ACCEPTED_AUDIO.has(value) || ACCEPTED_SUBTITLES.has(value));
  const richLanguage = accepted.length >= 2 || /\b(?:vf|vostfr|dual|dubbed|subbed|multi[ -]?(?:language|langue)|multi)\b/.test(text);
  const usableFormat = formats.some((value) => ['mp4', 'mkv', 'm3u8', 'hls', 'dash', 'mpd'].includes(value));
  let curationScore = 0;
  if (explicitHeight || qualitySignals.includes('multiple_quality_options')) curationScore += 3;
  if (qualitySignals.includes('direct_or_fast_delivery') || qualitySignals.includes('multiple_servers')) curationScore += 2;
  if (qualitySignals.includes('catalogue_or_freshness')) curationScore += 1;
  if (accepted.length) curationScore += 2;
  if (richLanguage) curationScore += 1;
  if (usableFormat) curationScore += 1;
  if (description.length >= 8) curationScore += 1;
  return {
    max_height: explicitHeight,
    accepted_languages: [...languages].sort(compareText),
    supported_types: [...new Set(types)].sort(compareText),
    formats: [...new Set(formats)].sort(compareText),
    description_present: description.length >= 8,
    curation_score: curationScore,
    quality_signals: [...new Set(qualitySignals)].sort(compareText),
  };
}

async function testCandidate(candidate) {
  const fixtureResults = [];
  const { profile, fixtures, fallbackFixtures } = fixturesForCandidate(candidate);

  async function executeFixture(fixture, fixturePhase) {
    const hydratedFixture = await hydrateFixtureExpectedDuration(fixture);
    const normalizedFixture = {
      tmdbId: String(hydratedFixture.tmdbId),
      mediaType: hydratedFixture.mediaType,
      season: hydratedFixture.season ?? null,
      episode: hydratedFixture.episode ?? null,
      label: hydratedFixture.label || String(hydratedFixture.tmdbId),
      title: hydratedFixture.title || hydratedFixture.label || null,
      year: hydratedFixture.year ?? null,
      category: hydratedFixture.category || hydratedFixture.mediaType || 'unknown',
      expectedDurationMinutes: hydratedFixture.expectedDurationMinutes ?? null,
      expectedDurationSource: hydratedFixture.expectedDurationSource ?? null,
    };
    const worker = await runWorker(candidate, normalizedFixture);
    const streams = Array.isArray(worker.streams) ? worker.streams : [];
    const returnedQualityHeights = [...new Set(
      streams
        .map((stream) => qualityToHeight(`${stream?.quality || ''} ${stream?.title || ''} ${stream?.name || ''} ${stream?.url || ''}`) || 0)
        .filter((height) => Number(height) > 0),
    )].sort((a, b) => a - b);
    const probes = [];
    const maxStreamsToProbe = Math.max(1, Number(modeConfig.max_streams_to_probe || 1));
    const adaptiveDeepSampling = requestedMode === 'deep' && modeConfig.probe_streams_adaptively === true;
    if (!adaptiveDeepSampling || maxStreamsToProbe <= 1 || streams.length <= 1) {
      for (const stream of streams.slice(0, maxStreamsToProbe)) {
        probes.push(await probeStream(stream, modeConfig, normalizedFixture));
      }
    } else {
      const minimumHeight = Math.max(1, Number(activationConfig.minimum_effective_height || 720));
      const candidates = rankedDeepStreamCandidates(streams, maxStreamsToProbe);
      for (const stream of candidates) {
        const probe = await probeStream(stream, modeConfig, normalizedFixture);
        probes.push(probe);
        // Only a positively identified, acceptable HD result can stop probing.
        // A playable but unverified episode must not hide later exact matches.
        // An explicit read-only quality audit instead tests every selected
        // candidate, including later 1080/4K variants, within the same cap.
        if (
          modeConfig.probe_all_selected_quality_variants !== true
          && probe.playback_verified === true
          && probe.content_identity_status === 'match'
          && acceptedPlayableProbe(probe)
          && Number(probe.effective_height || 0) >= minimumHeight
        ) break;
      }
    }

    const providerClassification = providerStatusFrom(worker);
    const classification = statusFrom(worker, probes);
    const status = classification.status;
    const failureClass = classification.failureClass;
    const providerStatus = providerClassification.status;
    const providerFailureClass = providerClassification.failureClass;
    const providerScoreValue = providerScore(worker, providerStatus);
    const streamQualityScoreValue = streamQualityScore(probes, status);
    const score = providerScoreValue;
    const playable = probes.filter(acceptedPlayableProbe);
    const reachableHosts = [...new Set(playable.map((probe) => probe.host).filter(Boolean))].sort(compareText);
    const verifiedMax = Math.max(0, ...playable.flatMap((probe) => probe.verifiedHeights || [])) || null;
    const reportedMax = Math.max(0, ...playable.flatMap((probe) => probe.reportedHeights || [])) || null;
    const effectiveMax = Math.max(0, ...playable.map((probe) => probe.effective_height || 0)) || null;
    const maxBandwidth = Math.max(0, ...playable.map((probe) => probe.maxBandwidth || 0)) || null;
    const networkRows = Array.isArray(worker.network_observations) ? worker.network_observations : [];
    const announcedPlayerCandidates = Math.max(
      0,
      ...networkRows.map((item) => Number(item?.declared_player_candidate_count || 0)),
    );
    const announcedPlayerHosts = [...new Set(
      networkRows.flatMap((item) => Array.isArray(item?.declared_player_hosts) ? item.declared_player_hosts : []),
    )].map((value) => String(value || '').toLowerCase()).filter(Boolean).sort(compareText);
    const announcedQualityHeights = [...new Set(
      networkRows.flatMap((item) => Array.isArray(item?.declared_quality_heights) ? item.declared_quality_heights : [])
        .map(Number).filter((value) => Number.isFinite(value) && value > 0),
    )].sort((a, b) => a - b);
    const announcedHostSet = new Set(announcedPlayerHosts);
    // Hierarchical fan-out: a provider response may announce only a few player
    // hosts, while each player response announces many terminal variants.
    // Count the strongest observation for each explored player host+route so
    // retries do not inflate the result. Fall back to the historical per-response
    // maximum when no nested player response has been consumed.
    const nestedVariantByRequest = new Map();
    for (const item of networkRows) {
      const itemHost = String(item?.host || '').toLowerCase();
      const count = Math.max(0, Number(item?.declared_player_candidate_count || 0));
      if (!itemHost || count <= 0 || !announcedHostSet.has(itemHost)) continue;
      const key = itemHost + '|' + String(item?.path_pattern || '');
      nestedVariantByRequest.set(key, Math.max(count, Number(nestedVariantByRequest.get(key) || 0)));
    }
    const nestedVariantTotal = [...nestedVariantByRequest.values()]
      .reduce((sum, value) => sum + Math.max(0, Number(value || 0)), 0);
    const announcedVariantCandidates = Math.max(
      announcedPlayerCandidates,
      nestedVariantTotal || 0,
    );
    const exploredPlayerRequests = networkRows.filter(
      (item) => item && item.infrastructure !== true && announcedHostSet.has(String(item.host || '').toLowerCase()),
    ).length;
    const exploredPlayerHosts = [...new Set(
      networkRows
        .filter((item) => item && item.infrastructure !== true && announcedHostSet.has(String(item.host || '').toLowerCase()))
        .map((item) => String(item.host || '').toLowerCase())
        .filter(Boolean),
    )].sort(compareText);
    const returnedStreamHosts = [...new Set(
      streams.map((stream) => {
        try { return new URL(String(stream?.url || '')).hostname.toLowerCase(); } catch { return ''; }
      }).filter(Boolean),
    )].sort(compareText);
    const maxAnnouncedQuality = Math.max(0, ...announcedQualityHeights);
    const maxReturnedQuality = Math.max(0, ...returnedQualityHeights);
    let variantFanoutState = 'not-observed';
    if (announcedVariantCandidates >= 2) {
      if (exploredPlayerRequests <= 1 && streams.length <= 1) variantFanoutState = 'announced-not-explored';
      else if (exploredPlayerRequests >= 2 && streams.length <= 1) variantFanoutState = 'explored-not-resolved';
      else if (streams.length < announcedVariantCandidates) variantFanoutState = 'returned-subset';
      else variantFanoutState = 'fanout-observed';
    }
    if (
      maxAnnouncedQuality > 0
      && (maxReturnedQuality === 0 || maxAnnouncedQuality > maxReturnedQuality)
      && variantFanoutState === 'fanout-observed'
    ) {
      variantFanoutState = 'quality-gap';
    }

    fixtureResults.push({
      fixture: normalizedFixture,
      fixture_phase: fixturePhase,
      status,
      score,
      provider_status: providerStatus,
      provider_score: providerScoreValue,
      provider_failure_class: providerFailureClass,
      stream_status: status,
      stream_quality_score: streamQualityScoreValue,
      provider_duration_ms: worker.duration_ms || null,
      worker_ok: Boolean(worker.ok),
      execution_context: worker.environment_context || null,
      provider_server_accessible: Boolean(worker.provider_server_accessible),
      provider_server_successful_response: Boolean(worker.provider_server_successful_response),
      provider_server_hosts: Array.isArray(worker.provider_server_hosts) ? worker.provider_server_hosts : [],
      provider_server_http_statuses: Array.isArray(worker.provider_server_http_statuses) ? worker.provider_server_http_statuses : [],
      brain_causal_events: safeBrainCausalEvents(worker.brain_causal_events),
      network_diagnostics: safeWorkerNetworkDiagnostics(worker.network_diagnostics),
      network_observations: Array.isArray(worker.network_observations) ? worker.network_observations.map((item) => ({
        ...safeAddressFields(item),
        response_structure: item.response_structure || null,
        media_observation: safeMediaFacts(item.media_observation),
        http_observation: safeHttpFacts(item.http_observation),
        reader_user_agent_probe: safeReaderProbe(item.reader_user_agent_probe),
        observed_media_probe: safeAddressFields(item).address_scope ? safeObservedMediaProbe(item.observed_media_probe) : null,
        provider_function_names: Array.isArray(item.provider_function_names)
          ? item.provider_function_names.filter(name => /^[A-Za-z_$][\w$]{0,63}$/.test(name)).slice(0, 8) : [],
        stage: item.stage || 'provider_fetch',
        host: item.host || null,
        method: item.method || 'GET',
        path_pattern: item.path_pattern || null,
        status: item.status ?? null,
        ok: Boolean(item.ok),
        duration_ms: item.duration_ms ?? null,
        infrastructure: Boolean(item.infrastructure),
        invocation: item.invocation || null,
        settings_profile: item.settings_profile || null,
        error_code: item.error_code || null,
        error: item.error ? sanitizeError(item.error) : null,
        synthetic_fixture_fallback: Boolean(item.synthetic_fixture_fallback),
        // Route-proof fields are already bounded/redacted by provider_worker.cjs.
        // Preserve them only as safe causal evidence; header VALUES are not
        // required by Brain synthesis, so retain names only.
        route_proof_trace: Boolean(item.route_proof_trace),
        proof_url: item.route_proof_trace ? (item.proof_url || null) : null,
        proof_headers: item.route_proof_trace && item.proof_headers && typeof item.proof_headers === 'object'
          ? Object.fromEntries(Object.keys(item.proof_headers).slice(0, 24).map((key) => [key, true]))
          : {},
        proof_body_kind: item.route_proof_trace ? (item.proof_body_kind || 'none') : 'none',
        proof_body_fields: item.route_proof_trace && Array.isArray(item.proof_body_fields)
          ? item.proof_body_fields.slice(0, 40)
          : [],
        proof_body_values: item.route_proof_trace && item.proof_body_values && typeof item.proof_body_values === 'object'
          ? Object.fromEntries(Object.entries(item.proof_body_values).slice(0, 40))
          : {},
        response_value_hints: item.route_proof_trace && Array.isArray(item.response_value_hints)
          ? item.response_value_hints.slice(0, 48)
          : [],
        content_type: item.route_proof_trace ? (item.content_type || null) : null,
        declared_player_candidate_count: Number(item.declared_player_candidate_count || 0),
        declared_player_hosts: Array.isArray(item.declared_player_hosts) ? item.declared_player_hosts.slice(0, 32) : [],
        declared_quality_heights: Array.isArray(item.declared_quality_heights)
          ? item.declared_quality_heights.map(Number).filter((value) => Number.isFinite(value) && value > 0).slice(0, 12)
          : [],
      })) : [],
      settings_diagnostics: Array.isArray(worker.settings_diagnostics)
        ? worker.settings_diagnostics.map((item) => ({
            name: item?.name || 'unknown',
            setting_keys: Array.isArray(item?.setting_keys) ? item.setting_keys : [],
            stream_count: Number(item?.stream_count || 0),
            error: item?.error ? sanitizeStructuredError(item.error) : null,
          }))
        : [],
      raw_stream_count: Number(worker.raw_stream_count ?? streams.length),
      stream_count: streams.length,
      streams_returned: streams.length,
      returned_quality_heights: returnedQualityHeights,
      announced_player_candidates: announcedPlayerCandidates,
      announced_variant_candidates: announcedVariantCandidates,
      announced_player_hosts: announcedPlayerHosts,
      announced_quality_heights: announcedQualityHeights,
      explored_player_requests: exploredPlayerRequests,
      explored_player_hosts: exploredPlayerHosts,
      returned_stream_hosts: returnedStreamHosts,
      variant_fanout_state: variantFanoutState,
      zero_stream_preflight_terminal: Boolean(
        modeConfig.zero_stream_preflight === true
        && worker.ok
        && Number(worker.raw_stream_count ?? streams.length) === 0
      ),
      failure_class: failureClass,
      worker_memory_mb: Number(worker.worker_memory_mb || workerMemoryMb),
      worker_exit: worker.worker_exit || null,
      error_details: sanitizeStructuredError(worker.error_details),
      runtime_errors: Array.isArray(worker.runtime_errors) ? worker.runtime_errors.map(sanitizeStructuredError).filter(Boolean) : [],
      invocation_diagnostics: Array.isArray(worker.invocation_diagnostics) ? worker.invocation_diagnostics.map((item) => ({ ...item, error: item?.error ? sanitizeStructuredError(item.error) : null })) : [],
      disallowed_streams: worker.disallowed_stream_count || 0,
      disallowed_reasons: Array.isArray(worker.disallowed_reasons) ? worker.disallowed_reasons : [],
      streams_rejected_policy: Number(worker.disallowed_stream_count || 0),
      streams_rejected_identity: probes.filter((probe) => probe.content_identity_status === 'contradiction').length,
      streams_rejected_duration: probes.filter((probe) => probe.duration_identity_mismatch === true).length,
      streams_rejected_unreachable: probes.filter((probe) => !probe.playback_verified && probe.endpoint_reachable === false).length,
      streams_rejected_slow: probes.filter((probe) => probe.playback_verified && !acceptedPlayableProbe(probe)).length,
      streams_probed: probes.length,
      endpoints_reachable: probes.filter((probe) => probe.endpoint_reachable).length,
      streams_reachable: playable.length,
      streams_playable: playable.length,
      payload_verified_streams: playable.filter((probe) => probe.payload_verified).length,
      identity_verified_streams: playable.filter((probe) => probe.content_identity_status === 'match').length,
      identity_unverified_streams: playable.filter((probe) => probe.content_identity_status === 'unknown').length,
      identity_contradiction_count: probes.filter((probe) => probe.content_identity_status === 'contradiction').length,
      duration_identity_mismatch_count: probes.filter((probe) => probe.duration_identity_mismatch === true).length,
      playable_identity_contradiction_count: playable.filter((probe) => probe.content_identity_status === 'contradiction').length,
      playable_duration_identity_mismatch_count: playable.filter((probe) => probe.duration_identity_mismatch === true).length,
      segment_or_direct_verified_streams: playable.filter(
        (probe) => probe.segment_reachable === true || probe.direct_signature_verified || probe.kind === 'dash',
      ).length,
      distinct_reachable_hosts: reachableHosts.length,
      reachable_hosts: reachableHosts,
      verified_max_height: verifiedMax,
      ...summarizeIdentityMatchedQuality(playable),
      media_decode_requested: modeConfig.verify_media_decode === true,
      reported_max_height: reportedMax,
      effective_max_height: effectiveMax,
      max_bandwidth: maxBandwidth,
      audio_languages: [...new Set(playable.flatMap((probe) => probe.audioLanguages || []))].sort(compareText),
      subtitle_languages: [...new Set(playable.flatMap((probe) => probe.subtitleLanguages || []))].sort(compareText),
      accepted_audio_languages: [...new Set(playable.flatMap((probe) => probe.accepted_audio_languages || []))].sort(compareText),
      accepted_subtitle_languages: [...new Set(playable.flatMap((probe) => probe.accepted_subtitle_languages || []))].sort(compareText),
      accepted_subtitles_advertised: playable.reduce((sum, probe) => sum + Number(probe.accepted_subtitles_advertised || 0), 0),
      accepted_subtitles_reachable: playable.reduce((sum, probe) => sum + Number(probe.accepted_subtitles_reachable || 0), 0),
      subtitles_advertised: playable.reduce((sum, probe) => sum + Number(probe.subtitles_advertised || 0), 0),
      subtitles_reachable: playable.reduce((sum, probe) => sum + Number(probe.subtitles_reachable || 0), 0),
      codecs: [...new Set(playable.flatMap((probe) => probe.codecs || []))].sort(compareText),
      hdr_formats: [...new Set(playable.flatMap((probe) => probe.hdrFormats || []))].sort(compareText),
      formats: [...new Set(playable.map((probe) => probe.kind).filter(Boolean))].sort(compareText),
      host_results: probes
        .filter((probe) => probe.host)
        .map((probe) => ({
          host: probe.host,
          category: probe.category || null,
          reachable: Boolean(probe.playback_verified),
          endpoint_reachable: Boolean(probe.endpoint_reachable),
          http_status: probe.http_status || null,
          latency_ms: Number.isFinite(probe.latency_ms) ? probe.latency_ms : null,
          kind: probe.kind || null,
          hls_probe_inconclusive: probe.hls_probe_inconclusive === true,
          hls_variants_attempted: Number(probe.hls_variants_attempted || 0),
          payload_verified: Boolean(probe.payload_verified),
          playback_verified: Boolean(probe.playback_verified),
          content_identity_status: probe.content_identity_status || 'unknown',
          content_identity_reason: probe.content_identity_reason || null,
          duration_identity_mismatch: Boolean(probe.duration_identity_mismatch),
          bytes_sampled: Number.isFinite(probe.bytes_sampled) ? probe.bytes_sampled : 0,
          direct_signature_verified: probe.direct_signature_verified === true,
          variant_reachable: probe.variant_reachable ?? null,
          segment_reachable: probe.segment_reachable ?? null,
          audio_manifest_reachable: probe.audio_manifest_reachable ?? null,
          audio_segment_reachable: probe.audio_segment_reachable ?? null,
          media_duration_seconds: Number.isFinite(probe.media_duration_seconds) ? probe.media_duration_seconds : null,
          expected_duration_seconds: Number.isFinite(probe.expected_duration_seconds) ? probe.expected_duration_seconds : null,
          duration_identity_authoritative: probe.duration_identity_authoritative === true,
          short_vod_preview: probe.short_vod_preview === true,
          media_decode: probe.media_decode || null,
        })),
      response_categories: [...new Set(probes.map((probe) => probe.category).filter(Boolean))].sort(compareText),
      median_probe_latency_ms: median(playable.map((probe) => probe.latency_ms)),
      error: worker.ok ? null : sanitizeError(worker.error),
      probe_errors: probes
        .filter((probe) => !probe.playback_verified && probe.error)
        .map((probe) => sanitizeError(probe.error))
        .slice(0, 3),
    });
  }

  for (const fixture of fixtures) await executeFixture(fixture, 'primary');

  const primaryResults = fixtureResults.filter((item) => item.fixture_phase === 'primary');
  const categoriesNeedingFallback = new Set(
    profile.requiredCategories.filter((category) => {
      const rows = primaryResults.filter((item) => item.fixture?.category === category);
      return rows.length > 0
        && !rows.some((item) => item.status === 'healthy')
        && !rows.some((item) => item.status === 'excluded')
        && !rows.some((item) => item.zero_stream_preflight_terminal === true);
    }),
  );
  let fallbackExecuted = false;
  // Deep fallback is a bounded cascade per catalogue category. Stop as soon
  // as one alternate work proves the category healthy. A catalogue miss is not
  // evidence that the provider itself is dead.
  if (requestedMode === 'availability') {
    // A single rotated title giving no provider request is inconclusive.
    // Spend at most ONE additional worker invocation on an independent real
    // TMDB work from the SAME canonical catalogue category. Do not broaden
    // anime-only providers into generic TV, change publication gates, or
    // retry an already observed HTTP/WAF/stream failure.
    for (const category of profile.requiredCategories) {
      if (!shouldRetryNoRequest(primaryResults, category)) continue;
      const alternate = fallbackFixtures.find((row) => row.category === category);
      if (!alternate) continue;
      fallbackExecuted = true;
      await executeFixture(alternate, 'fallback');
      break;
    }
  }
  if (requestedMode === 'deep') {
    for (const category of categoriesNeedingFallback) {
      const categoryFallbacks = fallbackFixtures.filter((fixture) => fixture.category === category);
      for (const fixture of categoryFallbacks) {
        fallbackExecuted = true;
        await executeFixture(fixture, 'fallback');
        const latest = fixtureResults.at(-1);
        if (latest?.fixture?.category === category && latest.status === 'healthy') break;
        if (latest?.status === 'excluded') break;
      }
    }
  }

  let status;
  if (fixtureResults.some((item) => item.status === 'healthy')) status = 'healthy';
  else {
    const priority = ['degraded', 'runtime_error', 'blocked', 'unavailable', 'no_streams', 'provider_unreachable', 'reachable'];
    status = priority.find((candidateStatus) => fixtureResults.some((item) => item.status === candidateStatus)) || 'runtime_error';
  }

  const activationTests = profile.requiredCategories.flatMap((category) => {
    const primary = fixtureResults.filter((item) => item.fixture_phase === 'primary' && item.fixture?.category === category);
    if (primary.some((item) => item.status === 'healthy')) return primary;
    const fallback = fixtureResults.filter((item) => item.fixture_phase === 'fallback' && item.fixture?.category === category);
    // Once an alternate title proves current playback, earlier catalogue misses
    // remain diagnostics and do not dilute the activation coverage ratio.
    return activationFixtureSelection(primary, fallback);
  });
  const healthyTests = fixtureResults.filter((item) => item.status === 'healthy');
  const activationHealthyTests = activationTests.filter((item) => item.status === 'healthy');
  const healthyAverage = activationHealthyTests.length
    ? activationHealthyTests.reduce((sum, item) => sum + Number(item.score || 0), 0) / activationHealthyTests.length
    : 0;
  // When every primary title returned no_streams, the fallback set becomes the
  // activation sample. Otherwise catalogue mismatch would permanently penalise
  // a provider even after several alternate titles proved playable.
  const coverageRatio = activationTests.length
    ? activationHealthyTests.length / activationTests.length
    : 0;
  const claims = manifestClaims(candidate);
  const providerStatuses = fixtureResults.map((item) => item.provider_status).filter(Boolean);
  const providerStatus = providerStatuses.includes('reachable')
    ? 'reachable'
    : ['runtime_error', 'blocked', 'unavailable', 'provider_unreachable'].find((value) => providerStatuses.includes(value))
      || 'provider_unreachable';
  const providerScoreValue = Math.max(0, ...fixtureResults.map((item) => Number(item.provider_score || 0)));
  const streamQualityScoreValue = Math.max(0, ...fixtureResults.map((item) => Number(item.stream_quality_score || 0)));
  const score = providerScoreValue;

  const healthyCategories = [...new Set(activationHealthyTests.map((item) => item.fixture.category).filter(Boolean))].sort(compareText);
  const playableStreams = fixtureResults.reduce((sum, item) => sum + Number(item.streams_playable || 0), 0);
  const payloadVerifiedStreams = fixtureResults.reduce((sum, item) => sum + Number(item.payload_verified_streams || 0), 0);
  const identityVerifiedStreams = fixtureResults.reduce((sum, item) => sum + Number(item.identity_verified_streams || 0), 0);
  const identityUnverifiedStreams = fixtureResults.reduce((sum, item) => sum + Number(item.identity_unverified_streams || 0), 0);
  const identityContradictionCount = fixtureResults.reduce((sum, item) => sum + Number(item.identity_contradiction_count || 0), 0);
  const durationIdentityMismatchCount = fixtureResults.reduce((sum, item) => sum + Number(item.duration_identity_mismatch_count || 0), 0);
  const playableIdentityContradictionCount = fixtureResults.reduce((sum, item) => sum + Number(item.playable_identity_contradiction_count || 0), 0);
  const playableDurationIdentityMismatchCount = fixtureResults.reduce((sum, item) => sum + Number(item.playable_duration_identity_mismatch_count || 0), 0);
  const streamsRejectedPolicy = fixtureResults.reduce((sum, item) => sum + Number(item.streams_rejected_policy || 0), 0);
  const streamsRejectedIdentity = fixtureResults.reduce((sum, item) => sum + Number(item.streams_rejected_identity || 0), 0);
  const streamsRejectedDuration = fixtureResults.reduce((sum, item) => sum + Number(item.streams_rejected_duration || 0), 0);
  const streamsRejectedUnreachable = fixtureResults.reduce((sum, item) => sum + Number(item.streams_rejected_unreachable || 0), 0);
  const streamsRejectedSlow = fixtureResults.reduce((sum, item) => sum + Number(item.streams_rejected_slow || 0), 0);
  const playableFixtures = fixtureResults.filter((item) => Number(item.streams_playable || 0) > 0).length;
  const reachableHosts = [...new Set(healthyTests.flatMap((item) => item.reachable_hosts || []))].sort(compareText);
  const acceptedAudio = [...new Set(healthyTests.flatMap((item) => item.accepted_audio_languages || []))].sort(compareText);
  const acceptedSubtitles = [...new Set(healthyTests.flatMap((item) => item.accepted_subtitle_languages || []))].sort(compareText);
  const inconclusiveStatuses = new Set(activationConfig.inconclusive_statuses || ['no_streams', 'blocked', 'provider_unreachable', 'runtime_error']);
  const settingsProfileAttempts = fixtureResults.flatMap((item) =>
    Array.isArray(item.settings_diagnostics)
      ? item.settings_diagnostics.map((diag) => ({
          fixture: item.fixture?.label || item.fixture?.tmdbId || null,
          fixture_phase: item.fixture_phase,
          profile: diag.name || 'unknown',
          setting_keys: Array.isArray(diag.setting_keys) ? diag.setting_keys : [],
          stream_count: Number(diag.stream_count || 0),
          error: diag.error || null,
        }))
      : [],
  );
  const selectedProfiles = [...new Set(
    fixtureResults.map((item) => item.execution_context?.selected_settings_profile).filter(Boolean),
  )].sort(compareText);
  const selectedSettingKeys = [...new Set(
    fixtureResults.flatMap((item) => item.execution_context?.selected_setting_keys || []),
  )].sort(compareText);
  const settingsProfilesTestedTotal = settingsProfileAttempts.length;
  const settingsProfilesProducingStreams = settingsProfileAttempts.filter((item) => item.stream_count > 0).length;
  const fixtureStatusCounts = Object.fromEntries(
    ['healthy', 'reachable', 'blocked', 'degraded', 'no_streams', 'provider_unreachable', 'runtime_error', 'unavailable', 'excluded']
      .map((fixtureStatus) => [fixtureStatus, fixtureResults.filter((item) => item.status === fixtureStatus).length]),
  );
  const failureClasses = [...new Set(fixtureResults.map((item) => item.failure_class).filter(Boolean))].sort(compareText);
  const runtimeErrorFixtures = fixtureResults
    .filter((item) => item.status === 'runtime_error' || item.error_details)
    .map((item) => ({
      fixture: item.fixture?.label || item.fixture?.tmdbId || null,
      fixture_phase: item.fixture_phase,
      failure_class: item.failure_class || null,
      error: item.error || null,
      error_details: item.error_details || null,
    }));
  const malformedRequestCount = fixtureResults.reduce((sum, item) => sum + (item.network_observations || []).filter(
    (row) => row.error_code === 'NUVIO_INVALID_REQUEST_ARGUMENT' || /object(?:%20|\s)*object/i.test(String(row.path_pattern || '')),
  ).length, 0);

  return {
    key: candidate.key,
    source: candidate.source,
    upstream_id: candidate.upstream_id,
    canonical_id: candidate.canonical_id,
    sha256: candidate.sha256,
    mode: requestedMode,
    status,
    provider_status: providerStatus,
    provider_score: providerScoreValue,
    stream_status: status,
    stream_quality_score: streamQualityScoreValue,
    ci_classification: ciClassification(status, inconclusiveStatuses),
    score,
    candidate_profile: {
      anime: profile.anime,
      supported_types: profile.types,
      required_fixture_categories: profile.requiredCategories,
      derived_locale: providerLocale(candidate),
      has_settings: Boolean(candidate.metadata?.hasSettings),
      manifest_claims: claims,
    },
    evidence: {
      primary_fixtures_tested: fixtureResults.filter((item) => item.fixture_phase === 'primary').length,
      fallback_fixtures_tested: fixtureResults.filter((item) => item.fixture_phase === 'fallback').length,
      fallback_triggered: fallbackExecuted,
      zero_stream_preflight_enabled: modeConfig.zero_stream_preflight === true,
      zero_stream_terminal_types: [...new Set(
        fixtureResults
          .filter((item) => item.zero_stream_preflight_terminal === true)
          .map((item) => item.fixture?.category)
          .filter(Boolean),
      )].sort(compareText),
      fixtures_tested: activationTests.length,
      total_fixtures_executed: fixtureResults.length,
      fixture_status_counts: fixtureStatusCounts,
      failure_classes: failureClasses,
      runtime_error_fixtures: runtimeErrorFixtures,
      malformed_request_count: malformedRequestCount,
      activation_fixture_phase: fallbackExecuted ? 'fallback' : 'primary',
      healthy_fixtures: activationHealthyTests.length,
      healthy_fixture_ratio: coverageRatio,
      playable_fixtures: playableFixtures,
      required_fixture_categories: profile.requiredCategories,
      healthy_fixture_categories: healthyCategories,
      provider_status: providerStatus,
      provider_score: providerScoreValue,
      stream_status: status,
      stream_quality_score: streamQualityScoreValue,
      streams_playable: playableStreams,
      payload_verified_streams: payloadVerifiedStreams,
      identity_verified_streams: identityVerifiedStreams,
      identity_unverified_streams: identityUnverifiedStreams,
      identity_contradiction_count: identityContradictionCount,
      duration_identity_mismatch_count: durationIdentityMismatchCount,
      playable_identity_contradiction_count: playableIdentityContradictionCount,
      playable_duration_identity_mismatch_count: playableDurationIdentityMismatchCount,
      streams_rejected_policy: streamsRejectedPolicy,
      streams_rejected_identity: streamsRejectedIdentity,
      streams_rejected_duration: streamsRejectedDuration,
      streams_rejected_unreachable: streamsRejectedUnreachable,
      streams_rejected_slow: streamsRejectedSlow,
      distinct_reachable_hosts: reachableHosts.length,
      reachable_hosts: reachableHosts,
      verified_max_height: Math.max(0, ...healthyTests.map((item) => item.verified_max_height || 0)) || null,
      reported_max_height: Math.max(0, ...healthyTests.map((item) => item.reported_max_height || 0)) || null,
      effective_max_height: Math.max(0, ...healthyTests.map((item) => item.effective_max_height || 0)) || null,
      max_bandwidth: Math.max(0, ...healthyTests.map((item) => item.max_bandwidth || 0)) || null,
      audio_languages: [...new Set(healthyTests.flatMap((item) => item.audio_languages || []))].sort(compareText),
      subtitle_languages: [...new Set(healthyTests.flatMap((item) => item.subtitle_languages || []))].sort(compareText),
      accepted_audio_languages: acceptedAudio,
      accepted_subtitle_languages: acceptedSubtitles,
      accepted_subtitles_advertised: healthyTests.reduce((sum, item) => sum + Number(item.accepted_subtitles_advertised || 0), 0),
      accepted_subtitles_reachable: healthyTests.reduce((sum, item) => sum + Number(item.accepted_subtitles_reachable || 0), 0),
      provider_median_latency_ms: median(healthyTests.map((item) => item.provider_duration_ms)),
      stream_median_latency_ms: median(healthyTests.map((item) => item.median_probe_latency_ms)),
      disallowed_streams: fixtureResults.reduce((sum, item) => sum + Number(item.disallowed_streams || 0), 0),
      provider_server_accessible: fixtureResults.some((item) => item.provider_server_accessible),
      provider_server_successful_response: fixtureResults.some((item) => item.provider_server_successful_response),
      provider_server_hosts: [...new Set(fixtureResults.flatMap((item) => item.provider_server_hosts || []))].sort(compareText),
      provider_server_http_statuses: [...new Set(fixtureResults.flatMap((item) => item.provider_server_http_statuses || []))].sort((a, b) => a - b),
      manifest_description_present: claims.description_present,
      manifest_supported_types: claims.supported_types,
      manifest_effective_height: claims.max_height,
      manifest_accepted_languages: claims.accepted_languages,
      manifest_formats: claims.formats,
      manifest_curation_score: claims.curation_score,
      manifest_quality_signals: claims.quality_signals,
      settings_profiles_tested: settingsProfilesTestedTotal,
      settings_profiles_producing_streams: settingsProfilesProducingStreams,
      selected_settings_profiles: selectedProfiles,
      selected_setting_keys: selectedSettingKeys,
      settings_diagnostics: settingsProfileAttempts,
    },
    verified_max_height: Math.max(0, ...fixtureResults.map((item) => item.verified_max_height || 0)) || null,
    reported_max_height: Math.max(0, ...fixtureResults.map((item) => item.reported_max_height || 0)) || null,
    max_bandwidth: Math.max(0, ...fixtureResults.map((item) => item.max_bandwidth || 0)) || null,
    audio_languages: [...new Set(fixtureResults.flatMap((item) => item.audio_languages || []))].sort(compareText),
    subtitle_languages: [...new Set(fixtureResults.flatMap((item) => item.subtitle_languages || []))].sort(compareText),
    codecs: [...new Set(fixtureResults.flatMap((item) => item.codecs || []))].sort(compareText),
    hdr_formats: [...new Set(fixtureResults.flatMap((item) => item.hdr_formats || []))].sort(compareText),
    formats: [...new Set(fixtureResults.flatMap((item) => item.formats || []))].sort(compareText),
    hosts: [...new Set(fixtureResults.flatMap((item) => item.reachable_hosts || []))].sort(compareText),
    host_results: fixtureResults.flatMap((item) => item.host_results || []),
    response_categories: [...new Set(fixtureResults.flatMap((item) => item.response_categories || []))].sort(compareText),
    tests: fixtureResults,
  };
}

async function runPool(items, worker, limit) {
  const results = new Array(items.length);
  let nextIndex = 0;
  async function runner() {
    while (true) {
      const index = nextIndex;
      nextIndex += 1;
      if (index >= items.length) return;
      try {
        results[index] = await worker(items[index]);
      } catch (error) {
        const candidate = items[index];
        results[index] = {
          key: candidate.key,
          source: candidate.source,
          upstream_id: candidate.upstream_id,
          canonical_id: candidate.canonical_id,
          sha256: candidate.sha256,
          mode: requestedMode,
          status: 'runtime_error',
          score: 0,
          error: sanitizeError(error),
          evidence: {},
          tests: [],
        };
      }
      const result = results[index];
      const fixtureCount = Number(result.evidence?.total_fixtures_executed || result.tests?.length || 0);
      const returnedStreams = (result.tests || []).reduce((sum, item) => sum + Number(item.streams_returned || item.stream_count || 0), 0);
      const runtimeErrors = Number(result.evidence?.fixture_status_counts?.runtime_error || 0);
      const failures = Array.isArray(result.evidence?.failure_classes) ? result.evidence.failure_classes.join(',') : '';
      const errorSuffix = result.evidence?.runtime_error_fixtures?.[0]?.error_details?.code
        || result.evidence?.runtime_error_fixtures?.[0]?.error_details?.name
        || '';
      process.stdout.write(
        `[${index + 1}/${items.length}] ${result.key}: ${result.status} `
        + `(score=${result.score}; fixtures=${fixtureCount}; streams=${returnedStreams}; runtime_errors=${runtimeErrors}`
        + `${formatHealthDiagnosticSuffix(failures, errorSuffix)})\n`,
      );
    }
  }
  await Promise.all(Array.from({ length: Math.min(limit, items.length) }, () => runner()));
  return results;
}

const startedAt = new Date();
const results = await runPool(registry.candidates, testCandidate, concurrency);
const statuses = ['healthy', 'reachable', 'blocked', 'degraded', 'no_streams', 'provider_unreachable', 'runtime_error', 'unavailable', 'excluded'];
const report = {
  schema_version: 68,
  environment: 'github-actions-node',
  mode: requestedMode,
  generated_at: new Date().toISOString(),
  duration_seconds: Math.round((Date.now() - startedAt.getTime()) / 1000),
  candidate_count: results.length,
  excluded_during_discovery: registry.excluded_count || 0,
  counts: Object.fromEntries(statuses.map((status) => [status, results.filter((item) => item.status === status).length])),
  results,
};
await fs.mkdir(OUTPUT_DIR, { recursive: true });
await fs.writeFile(path.join(OUTPUT_DIR, RESULTS_FILENAME), `${JSON.stringify(report, null, 2)}\n`);
process.stdout.write(`Health check complete (${requestedMode}): ${JSON.stringify(report.counts)}\n`);
