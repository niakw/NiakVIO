'use strict';

const fs = require('node:fs');
const CANONICAL_REQUEST_TYPES = new Set(['movie', 'tv', 'anime']);

function fields(line) {
  const out = {};
  const re = /([A-Za-z0-9_]+)=([^\s]+)/g;
  let match;
  while ((match = re.exec(line)) !== null) out[match[1]] = match[2];
  return out;
}

function decode(value) {
  if (!value) return '';
  let text = String(value).replace(/-/g, '+').replace(/_/g, '/');
  while (text.length % 4) text += '=';
  try { return Buffer.from(text, 'base64').toString('utf8'); } catch { return ''; }
}

function providerName(f) {
  return (decode(f.provider64) || String(f.provider || '')).trim().toLowerCase();
}

function normalizeAudioLanguage(value) {
  const raw = String(value || '').trim().toLowerCase().replace(/_/g, '-');
  if (!raw || raw === 'und') return '';
  const aliases = {
    eng: 'en', english: 'en', anglais: 'en',
    fra: 'fr', fre: 'fr', french: 'fr', francais: 'fr', 'français': 'fr',
    deu: 'de', ger: 'de', german: 'de', deutsch: 'de',
    spa: 'es', spanish: 'es', espanol: 'es', 'español': 'es',
    por: 'pt', portuguese: 'pt', portugues: 'pt', 'português': 'pt',
    ita: 'it', italian: 'it', italiano: 'it',
    jpn: 'ja', japanese: 'ja', japonais: 'ja',
    kor: 'ko', korean: 'ko', coreen: 'ko', 'coréen': 'ko',
    zho: 'zh', chi: 'zh', chinese: 'zh', chinois: 'zh',
  };
  if (aliases[raw]) return aliases[raw];
  const firstWord = raw.split(/[ (]/, 1)[0];
  if (aliases[firstWord]) return aliases[firstWord];
  const parts = raw.split('-').filter(Boolean);
  if (!parts.length) return '';
  parts[0] = aliases[parts[0]] || parts[0];
  return parts.join('-');
}

function audioLanguages(value64) {
  return [...new Set(
    decode(value64)
      .split(',')
      .map(normalizeAudioLanguage)
      .filter(Boolean)
  )];
}

function trackLanguages(value64) { return audioLanguages(value64); }

function parseVariantMatrix(value64) {
  const out = new Map();
  for (const part of decode(value64).split(';')) {
    const [heightRaw, langsRaw = ''] = part.split(':', 2);
    const height = Number(heightRaw);
    if (!Number.isFinite(height) || height <= 0) continue;
    out.set(height, [...new Set(langsRaw.split('|').map(normalizeAudioLanguage).filter(Boolean))]);
  }
  return out;
}

function expectedVariantLanguages(matrix, actualHeight) {
  if (!(matrix instanceof Map) || matrix.size === 0 || !Number.isFinite(actualHeight) || actualHeight <= 0) return null;
  if (matrix.has(actualHeight)) return matrix.get(actualHeight) || [];
  const candidates = [...matrix.keys()]
    .map((height) => ({ height, delta: Math.abs(height - actualHeight) }))
    .sort((a, b) => a.delta - b.delta);
  if (!candidates.length || candidates[0].delta > 16) return null;
  return matrix.get(candidates[0].height) || [];
}

function fixedQualityMinimumHeight(value) {
  const raw = String(value || '').trim().toLowerCase();
  if (!raw || raw === 'adaptive' || raw === 'auto' || raw === 'unknown' || raw === 'inconnue') return null;
  if (/\b(?:2160p|4k|uhd)\b/.test(raw)) return 2000;
  if (/\b1440p\b/.test(raw)) return 1350;
  if (/\b1080p\b/.test(raw)) return 900;
  if (/\b720p\b/.test(raw)) return 650;
  if (/\b576p\b/.test(raw)) return 550;
  if (/\b480p\b/.test(raw)) return 450;
  if (/\b360p\b/.test(raw)) return 300;
  return null;
}

function languageEquivalent(expected, observed) {
  if (expected === observed) return true;
  return expected.split('-', 1)[0] === observed.split('-', 1)[0];
}

function languageCoverage(expected, observed) {
  const used = new Set();
  for (const language of expected) {
    const match = observed.findIndex((candidate, index) =>
      !used.has(index) && languageEquivalent(language, candidate)
    );
    if (match < 0) return false;
    used.add(match);
  }
  return true;
}

function requestType(f) {
  return String(f.request_type || '').trim().toLowerCase();
}

function validRequestType(f) {
  return CANONICAL_REQUEST_TYPES.has(requestType(f));
}

function scopeKey(client, fixture) {
  return `${client}\u0000${fixture}`;
}

function routeKey(client, fixture, provider, requestedType) {
  return `${client}\u0000${fixture}\u0000${provider}\u0000${String(requestedType || 'unknown').toLowerCase()}`;
}

function validNonnegativeInteger(value) {
  return typeof value === 'string' && /^(?:0|[1-9][0-9]*)$/.test(value) && Number.isSafeInteger(Number(value));
}

function playerKey(client, fixture, provider, requestedType, index) {
  return `${routeKey(client, fixture, provider, requestedType)}\u0000${Number(index || 0)}`;
}

function mediaProbeKey(client, fixture, provider, requestedType, index) {
  return playerKey(client, fixture, provider, requestedType, index);
}

function httpKey(client, provider, requestedType, method, endpoint) {
  return `${client}\u0000${provider}\u0000${String(requestedType || 'unknown').toLowerCase()}\u0000${String(method || 'GET').toUpperCase()}\u0000${String(endpoint || '')}`;
}

function repositoryHttpKey(client, kind, method, endpoint) {
  return `${client}\u0000${String(kind || 'repository').toLowerCase()}\u0000${String(method || 'GET').toUpperCase()}\u0000${String(endpoint || '')}`;
}

function ensureScope(scopes, client, fixture) {
  const key = scopeKey(client, fixture);
  if (!scopes.has(key)) {
    scopes.set(key, {
      client,
      fixture,
      expectedProviders: 0,
      ended: false,
      instrumented: false,
      traversed: new Set(),
      frontendPhases: new Set(),
      results: 0,
      httpRequests: 0,
      repositoryHttpRequests: 0,
      repositoryHttpTerminal: 0,
      repositoryCacheHits: 0,
      playerResults: 0,
      providerRoutesBegun: 0,
      repositoryLoadBegun: 0,
      repositoryLoadTerminal: 0,
      repositoryLoadFailed: false,
      repositoryLoadExpected: 0,
      providerLoadObserved: new Set(),
      providerLoadResults: 0,
      providerLoadErrors: 0,
      providerLoadSkipped: 0,
    });
  }
  return scopes.get(key);
}

function increment(map, key) {
  map.set(key, Number(map.get(key) || 0) + 1);
}

function assessNativeEvidence(logPaths) {
  const scopes = new Map();
  const routesBegun = new Map();
  const routesTerminal = new Map();
  const playersBegun = new Map();
  const playersTerminal = new Map();
  const playerAudioTracks = new Map();
  const playerAudioLanguages = new Map();
  const playerSubtitleTracks = new Map();
  const playerSubtitleLanguages = new Map();
  const playerVideoHeights = new Map();
  const playerAdvertisedQuality = new Map();
  const playerStates = new Map();
  const transportAudioTracks = new Map();
  const transportAudioLanguages = new Map();
  const transportSubtitleTracks = new Map();
  const transportSubtitleLanguages = new Map();
  const transportAudioVariantMatrix = new Map();
  const transportSubtitleVariantMatrix = new Map();
  const httpRequests = new Map();
  const httpTerminal = new Map();
  const repositoryHttpRequests = new Map();
  const repositoryHttpTerminal = new Map();
  const problems = [];
  const playerObservations = new Map();
  const transportObservations = new Map();
  const ambiguousMediaKeys = new Set();
  // These are terminal observations, not incremental telemetry. Without an
  // attempt identifier, inconsistent terminal observations cannot be joined.
  const recordObservation = (kind, map, key, f, names) => {
    const signature = JSON.stringify(names.map(name => f[name] ?? null));
    if (map.has(key) && map.get(key) !== signature) {
      ambiguousMediaKeys.add(key);
      problems.push(`conflicting_media_observation:${kind}:${key.replace(/\u0000/g, ':')}`);
    } else {
      map.set(key, signature);
    }
  };
  let readableLogs = 0;
  let frontendErrors = 0;

  const requireRoute = (kind, f, client, fixture, provider) => {
    if (validRequestType(f)) return;
    const raw = requestType(f) || '<missing>';
    problems.push(`invalid_request_type:${kind}:${client}:${fixture}:${provider || '<unknown>'}:${raw}`);
  };

  const requireIndex = (kind, f, client, fixture, provider) => {
    if (!validNonnegativeInteger(f.index)) {
      problems.push(`invalid_stream_index:${kind}:${client}:${fixture}:${provider || '<unknown>'}`);
    }
  };

  for (const file of logPaths) {
    if (!fs.existsSync(file)) {
      problems.push(`missing_log:${file}`);
      continue;
    }
    readableLogs += 1;
    const fileScopeKeys = new Set();
    const fileFrontendByScope = new Map();
    const fileFrontendByClient = new Map();
    const fileInstrumentedClients = new Set();
    const lines = fs.readFileSync(file, 'utf8').split(/\r?\n/);

    for (const raw of lines) {
      const markerAt = raw.indexOf('FIELD_NATIVE_');
      if (markerAt < 0) continue;
      const line = raw.slice(markerAt).trim();
      const f = fields(line);
      const client = f.client || 'unknown';
      const fixture = f.fixture || 'unknown';

      if (line.startsWith('FIELD_NATIVE_CORPUS_BEGIN ')) {
        const scope = ensureScope(scopes, client, fixture);
        if (!validNonnegativeInteger(f.providers) || Number(f.providers) === 0) {
          problems.push(`invalid_corpus_provider_count:${client}:${fixture}`);
        }
        scope.expectedProviders = Number(f.providers || 0);
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_CORPUS_END ')) {
        const scope = ensureScope(scopes, client, fixture);
        scope.ended = true;
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_EVIDENCE_INSTRUMENTED ')) {
        fileInstrumentedClients.add(client);
      } else if (line.startsWith('FIELD_NATIVE_FRONTEND_CAPTURE ')) {
        if (f.phase && f.client) {
          const scoped = Boolean(f.fixture);
          const captures = scoped ? fileFrontendByScope : fileFrontendByClient;
          const key = scoped ? scopeKey(client, fixture) : client;
          if (!captures.has(key)) captures.set(key, new Set());
          captures.get(key).add(f.phase);
        }
      } else if (line.startsWith('FIELD_NATIVE_FRONTEND_ERROR ')) {
        frontendErrors += 1;
      } else if (line.startsWith('FIELD_NATIVE_REPOSITORY_LOAD_BEGIN ')) {
        const scope = ensureScope(scopes, client, fixture);
        scope.repositoryLoadBegun += 1;
        if (Object.prototype.hasOwnProperty.call(f, 'expected') && !validNonnegativeInteger(f.expected)) {
          problems.push(`invalid_repository_provider_count:${client}:${fixture}`);
        }
        scope.repositoryLoadExpected = Math.max(scope.repositoryLoadExpected, Number(f.expected || 0));
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_REPOSITORY_CACHE_HIT ')) {
        const scope = ensureScope(scopes, client, fixture);
        scope.repositoryCacheHits += 1;
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_REPOSITORY_LOAD_RESULT ')) {
        const scope = ensureScope(scopes, client, fixture);
        scope.repositoryLoadTerminal += 1;
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_REPOSITORY_LOAD_ERROR ')) {
        const scope = ensureScope(scopes, client, fixture);
        scope.repositoryLoadTerminal += 1;
        scope.repositoryLoadFailed = true;
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_REPOSITORY_HTTP_REQUEST ')) {
        const key = repositoryHttpKey(client, f.kind, f.method, f.endpoint);
        increment(repositoryHttpRequests, key);
        for (const scopeId of fileScopeKeys) {
          const scope = scopes.get(scopeId);
          if (scope && scope.client === client) scope.repositoryHttpRequests += 1;
        }
      } else if (line.startsWith('FIELD_NATIVE_REPOSITORY_HTTP_RESPONSE ') || line.startsWith('FIELD_NATIVE_REPOSITORY_HTTP_ERROR ')) {
        const key = repositoryHttpKey(client, f.kind, f.method, f.endpoint);
        increment(repositoryHttpTerminal, key);
        for (const scopeId of fileScopeKeys) {
          const scope = scopes.get(scopeId);
          if (scope && scope.client === client) scope.repositoryHttpTerminal += 1;
        }
      } else if (
        line.startsWith('FIELD_NATIVE_PROVIDER_LOAD_RESULT ') ||
        line.startsWith('FIELD_NATIVE_PROVIDER_LOAD_ERROR ') ||
        line.startsWith('FIELD_NATIVE_PROVIDER_LOAD_SKIPPED ')
      ) {
        const scope = ensureScope(scopes, client, fixture);
        const provider = providerName(f);
        if (provider) scope.providerLoadObserved.add(provider);
        if (line.startsWith('FIELD_NATIVE_PROVIDER_LOAD_RESULT ')) scope.providerLoadResults += 1;
        else if (line.startsWith('FIELD_NATIVE_PROVIDER_LOAD_ERROR ')) scope.providerLoadErrors += 1;
        else scope.providerLoadSkipped += 1;
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_PROVIDER_SKIPPED ')) {
        const provider = providerName(f);
        const scope = ensureScope(scopes, client, fixture);
        if (provider) scope.traversed.add(provider);
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_PROVIDER_BEGIN ')) {
        const provider = providerName(f);
        requireRoute('provider_begin', f, client, fixture, provider);
        const scope = ensureScope(scopes, client, fixture);
        scope.providerRoutesBegun += 1;
        const key = routeKey(client, fixture, provider, f.request_type);
        increment(routesBegun, key);
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_RESULT ')) {
        const provider = providerName(f);
        requireRoute('provider_result', f, client, fixture, provider);
        const scope = ensureScope(scopes, client, fixture);
        if (provider) scope.traversed.add(provider);
        scope.results += 1;
        increment(routesTerminal, routeKey(client, fixture, provider, f.request_type));
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_ERROR ')) {
        const provider = providerName(f);
        requireRoute('provider_error', f, client, fixture, provider);
        const scope = ensureScope(scopes, client, fixture);
        if (provider) scope.traversed.add(provider);
        increment(routesTerminal, routeKey(client, fixture, provider, f.request_type));
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_PLAYER_BEGIN ')) {
        const provider = providerName(f);
        requireRoute('player_begin', f, client, fixture, provider);
        requireIndex('player_begin', f, client, fixture, provider);
        increment(playersBegun, playerKey(client, fixture, provider, f.request_type, f.index));
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_PLAYER ')) {
        const provider = providerName(f);
        requireRoute('player_result', f, client, fixture, provider);
        requireIndex('player_result', f, client, fixture, provider);
        increment(playersTerminal, playerKey(client, fixture, provider, f.request_type, f.index));
        if (Object.prototype.hasOwnProperty.call(f, 'audio_track_count')) {
          playerAudioTracks.set(
            mediaProbeKey(client, fixture, provider, requestType(f), f.index),
            Number(f.audio_track_count),
          );
        }
        const mediaKey = mediaProbeKey(client, fixture, provider, requestType(f), f.index);
        recordObservation('player', playerObservations, mediaKey, f, [
          'state', 'failure_stage', 'video_height', 'video_width', 'advertised_quality64',
          'audio_track_count', 'audio_track_languages64', 'subtitle_track_count',
          'subtitle_track_languages64', 'diagnostic_played', 'production_surface',
        ]);
        playerStates.set(mediaKey, String(f.state || '').toLowerCase());
        if (Object.prototype.hasOwnProperty.call(f, 'audio_track_languages64')) playerAudioLanguages.set(mediaKey, audioLanguages(f.audio_track_languages64));
        if (Object.prototype.hasOwnProperty.call(f, 'subtitle_track_count')) playerSubtitleTracks.set(mediaKey, Number(f.subtitle_track_count));
        if (Object.prototype.hasOwnProperty.call(f, 'subtitle_track_languages64')) playerSubtitleLanguages.set(mediaKey, trackLanguages(f.subtitle_track_languages64));
        if (Object.prototype.hasOwnProperty.call(f, 'video_height')) playerVideoHeights.set(mediaKey, Number(f.video_height));
        if (Object.prototype.hasOwnProperty.call(f, 'advertised_quality64')) playerAdvertisedQuality.set(mediaKey, decode(f.advertised_quality64));
        const scope = ensureScope(scopes, client, fixture);
        scope.playerResults += 1;
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_TRANSPORT ')) {
        const provider = providerName(f);
        requireRoute('transport', f, client, fixture, provider);
        requireIndex('transport', f, client, fixture, provider);
        if (Object.prototype.hasOwnProperty.call(f, 'audio_track_count')) {
          transportAudioTracks.set(
            mediaProbeKey(client, fixture, provider, requestType(f), f.index),
            Number(f.audio_track_count),
          );
        }
        const mediaKey = mediaProbeKey(client, fixture, provider, requestType(f), f.index);
        recordObservation('transport', transportObservations, mediaKey, f, [
          'state', 'kind', 'status', 'extm3u', 'audio_track_count', 'audio_track_languages64',
          'subtitle_track_count', 'subtitle_track_languages64', 'audio_variant_matrix64',
          'subtitle_variant_matrix64',
        ]);
        if (Object.prototype.hasOwnProperty.call(f, 'audio_track_languages64')) transportAudioLanguages.set(mediaKey, audioLanguages(f.audio_track_languages64));
        if (Object.prototype.hasOwnProperty.call(f, 'subtitle_track_count')) transportSubtitleTracks.set(mediaKey, Number(f.subtitle_track_count));
        if (Object.prototype.hasOwnProperty.call(f, 'subtitle_track_languages64')) transportSubtitleLanguages.set(mediaKey, trackLanguages(f.subtitle_track_languages64));
        if (Object.prototype.hasOwnProperty.call(f, 'audio_variant_matrix64')) transportAudioVariantMatrix.set(mediaKey, parseVariantMatrix(f.audio_variant_matrix64));
        if (Object.prototype.hasOwnProperty.call(f, 'subtitle_variant_matrix64')) transportSubtitleVariantMatrix.set(mediaKey, parseVariantMatrix(f.subtitle_variant_matrix64));
        fileScopeKeys.add(scopeKey(client, fixture));
      } else if (line.startsWith('FIELD_NATIVE_HTTP_REQUEST ')) {
        const provider = providerName(f);
        requireRoute('http_request', f, client, fixture, provider);
        increment(httpRequests, httpKey(client, provider, f.request_type, f.method, f.endpoint));
        for (const key of fileScopeKeys) {
          const scope = scopes.get(key);
          if (scope && scope.client === client) scope.httpRequests += 1;
        }
      } else if (line.startsWith('FIELD_NATIVE_HTTP_RESPONSE ') || line.startsWith('FIELD_NATIVE_HTTP_ERROR ')) {
        const provider = providerName(f);
        requireRoute('http_terminal', f, client, fixture, provider);
        increment(httpTerminal, httpKey(client, provider, f.request_type, f.method, f.endpoint));
      }
    }

    const scopeCountsByClient = new Map();
    for (const key of fileScopeKeys) {
      const scope = scopes.get(key);
      if (scope) increment(scopeCountsByClient, scope.client);
    }
    for (const key of fileScopeKeys) {
      const scope = scopes.get(key);
      if (!scope) continue;
      if (fileInstrumentedClients.has(scope.client)) scope.instrumented = true;
      for (const phase of fileFrontendByScope.get(key) || []) scope.frontendPhases.add(phase);
      // Older capture producers emit client but not fixture. Only a single
      // scope for that client in this file makes those captures attributable.
      if (scopeCountsByClient.get(scope.client) === 1) {
        for (const phase of fileFrontendByClient.get(scope.client) || []) scope.frontendPhases.add(phase);
      }
    }
  }

  if (readableLogs === 0) problems.push('no_readable_log');
  if (scopes.size === 0) problems.push('missing_corpus_scope');
  if (frontendErrors > 0) problems.push(`frontend_capture_errors:${frontendErrors}`);

  for (const scope of scopes.values()) {
    const label = `${scope.client}:${scope.fixture}`;
    if (scope.expectedProviders <= 0) problems.push(`invalid_expected_provider_count:${label}`);
    if (!scope.ended) problems.push(`missing_corpus_end:${label}`);
    if (!scope.instrumented) problems.push(`missing_runtime_instrumentation:${label}`);
    if (scope.expectedProviders > 0 && scope.traversed.size !== scope.expectedProviders) {
      problems.push(`provider_traversal:${label}:${scope.traversed.size}/${scope.expectedProviders}`);
    }
    const executionProofs = scope.providerRoutesBegun + scope.providerLoadErrors + (scope.repositoryLoadFailed ? 1 : 0);
    if (executionProofs <= 0) problems.push(`missing_provider_execution:${label}`);

    if (scope.repositoryLoadBegun === 0) problems.push(`missing_repository_load:${label}`);
    if (scope.repositoryLoadBegun !== scope.repositoryLoadTerminal) {
      problems.push(`repository_load_terminal:${label}:${scope.repositoryLoadTerminal}/${scope.repositoryLoadBegun}`);
    }
    const expectedLoad = scope.repositoryLoadExpected || scope.expectedProviders;
    if (expectedLoad > 0 && scope.providerLoadObserved.size !== expectedLoad) {
      problems.push(`provider_load_coverage:${label}:${scope.providerLoadObserved.size}/${expectedLoad}`);
    }

    // Repository/provider load markers are the canonical proof. Passive HTTP markers
    // are optional because the human-UX policy forbids patching Nuvio merely to emit
    // them. When passive markers exist, they still have to form complete request /
    // terminal pairs and their frontend phases remain checked below.
    if (scope.repositoryHttpRequests !== scope.repositoryHttpTerminal) {
      problems.push(`repository_http_terminal:${label}:${scope.repositoryHttpTerminal}/${scope.repositoryHttpRequests}`);
    }

    const requiredFrontend = new Set(['ui-launched', 'corpus-begin', 'corpus-end']);
    if (scope.providerRoutesBegun > 0) requiredFrontend.add('provider-loading');
    if (scope.repositoryLoadBegun > 0) {
      requiredFrontend.add('repository-load');
      if (!scope.repositoryLoadFailed) requiredFrontend.add('repository-loaded');
      else requiredFrontend.add('repository-load-error');
    }
    if (scope.repositoryHttpRequests > 0) {
      requiredFrontend.add('repository-http-request');
      requiredFrontend.add('repository-http-terminal');
    }
    if (scope.providerLoadObserved.size > 0) requiredFrontend.add('provider-load-state');
    if (scope.results > 0) requiredFrontend.add('provider-result');
    if (scope.httpRequests > 0) {
      requiredFrontend.add('provider-http-request');
      requiredFrontend.add('provider-http-terminal');
    }
    if (scope.playerResults > 0) {
      requiredFrontend.add('player-start');
      requiredFrontend.add('player-result');
    }
    for (const phase of requiredFrontend) {
      const legacyPhase = phase === 'repository-http-terminal'
        ? 'repository-http-response'
        : phase === 'provider-http-terminal'
          ? 'provider-http-response'
          : null;
      const observed = scope.frontendPhases.has(phase) || (legacyPhase && scope.frontendPhases.has(legacyPhase));
      if (!observed) problems.push(`missing_frontend_phase:${label}:${phase}`);
    }
  }

  for (const [key, begun] of routesBegun) {
    const terminal = Number(routesTerminal.get(key) || 0);
    if (terminal !== begun) problems.push(`provider_route_terminal:${key.replace(/\u0000/g, ':')}:${terminal}/${begun}`);
  }
  for (const [key, terminal] of routesTerminal) {
    const begun = Number(routesBegun.get(key) || 0);
    if (terminal > begun) problems.push(`provider_route_missing_begin:${key.replace(/\u0000/g, ':')}:${terminal}/${begun}`);
  }
  for (const [key, begun] of playersBegun) {
    const terminal = Number(playersTerminal.get(key) || 0);
    if (terminal !== begun) problems.push(`player_terminal:${key.replace(/\u0000/g, ':')}:${terminal}/${begun}`);
  }
  for (const [key, terminal] of playersTerminal) {
    const begun = Number(playersBegun.get(key) || 0);
    if (terminal > begun) problems.push(`player_missing_begin:${key.replace(/\u0000/g, ':')}:${terminal}/${begun}`);
  }
  let multiAudioExpected = 0;
  let multiAudioVerified = 0;
  let multiAudioLanguageExpected = 0;
  let multiAudioLanguageVerified = 0;
  let integratedSubtitleExpected = 0;
  let integratedSubtitleVerified = 0;
  let fixedQualityExpected = 0;
  let fixedQualityVerified = 0;

  const mediaKeys = new Set([
    ...transportAudioTracks.keys(),
    ...transportSubtitleTracks.keys(),
    ...transportAudioLanguages.keys(),
    ...transportSubtitleLanguages.keys(),
    ...transportAudioVariantMatrix.keys(),
    ...transportSubtitleVariantMatrix.keys(),
    ...playerVideoHeights.keys(),
    ...playerAdvertisedQuality.keys(),
  ]);
  for (const key of mediaKeys) {
    // Do not count a hybrid of different observations as verified.
    if (ambiguousMediaKeys.has(key)) continue;
    const label = key.replace(/\u0000/g, ':');
    const state = playerStates.get(key) || '';
    const actualHeight = Number(playerVideoHeights.get(key) || 0);
    const advertisedQuality = playerAdvertisedQuality.get(key) || '';
    const minimumHeight = fixedQualityMinimumHeight(advertisedQuality);
    if (minimumHeight != null && ['ready', 'ended'].includes(state)) {
      fixedQualityExpected += 1;
      if (!Number.isFinite(actualHeight) || actualHeight <= 0) {
        problems.push(`fixed_quality_player_observation_missing:${label}:advertised=${advertisedQuality}`);
      } else if (actualHeight < minimumHeight) {
        problems.push(`fixed_quality_player_mismatch:${label}:advertised=${advertisedQuality}:height=${actualHeight}`);
      } else {
        fixedQualityVerified += 1;
      }
    }

    const variantAudioLanguages = expectedVariantLanguages(transportAudioVariantMatrix.get(key), actualHeight);
    const expectedAudioLanguages = variantAudioLanguages != null
      ? variantAudioLanguages
      : (transportAudioLanguages.get(key) || []);
    const fallbackAudioCount = Number(transportAudioTracks.get(key));
    // A language list is deduplicated; without a matching variant, it
    // cannot replace a known rendition count (e.g. stereo and 5.1 in French).
    const expectedAudioCount = variantAudioLanguages != null
      ? variantAudioLanguages.length
      : Math.max(expectedAudioLanguages.length, Number.isSafeInteger(fallbackAudioCount) && fallbackAudioCount >= 0 ? fallbackAudioCount : 0);
    if (expectedAudioCount >= 2) {
      multiAudioExpected += 1;
      const observed = playerAudioTracks.get(key);
      if (!Number.isFinite(observed) || observed < 0) {
        problems.push(`multi_audio_player_observation_missing:${label}:expected=${expectedAudioCount}:height=${actualHeight || 0}`);
      } else if (label.startsWith('tv:') && observed === 0) {
        problems.push(`multi_audio_player_ui_observation_empty:${label}:expected=${expectedAudioCount}:height=${actualHeight || 0}`);
      } else if (observed < expectedAudioCount) {
        problems.push(`multi_audio_player_collapsed:${label}:expected=${expectedAudioCount}:player=${observed}:height=${actualHeight || 0}`);
      } else {
        multiAudioVerified += 1;
      }
      if (expectedAudioLanguages.length > 0) {
        multiAudioLanguageExpected += 1;
        const observedLanguages = playerAudioLanguages.get(key) || [];
        if (observedLanguages.length < expectedAudioLanguages.length) {
          problems.push(`multi_audio_language_observation_missing:${label}:expected=${expectedAudioLanguages.join(',')}:player=${observedLanguages.join(',') || 'none'}:height=${actualHeight || 0}`);
        } else if (!languageCoverage(expectedAudioLanguages, observedLanguages)) {
          problems.push(`multi_audio_language_collapsed:${label}:expected=${expectedAudioLanguages.join(',')}:player=${observedLanguages.join(',')}:height=${actualHeight || 0}`);
        } else {
          multiAudioLanguageVerified += 1;
        }
      }
    }

    const variantSubtitleLanguages = expectedVariantLanguages(transportSubtitleVariantMatrix.get(key), actualHeight);
    const expectedSubtitleLanguages = variantSubtitleLanguages != null
      ? variantSubtitleLanguages
      : (transportSubtitleLanguages.get(key) || []);
    const fallbackSubtitleCount = Number(transportSubtitleTracks.get(key));
    // A language list is deduplicated; without a matching variant, it
    // cannot replace a known rendition count (e.g. stereo and 5.1 in French).
    const expectedSubtitleCount = variantSubtitleLanguages != null
      ? variantSubtitleLanguages.length
      : Math.max(expectedSubtitleLanguages.length, Number.isSafeInteger(fallbackSubtitleCount) && fallbackSubtitleCount >= 0 ? fallbackSubtitleCount : 0);
    if (expectedSubtitleCount > 0) {
      integratedSubtitleExpected += 1;
      const observedCount = playerSubtitleTracks.get(key);
      const observedLanguages = playerSubtitleLanguages.get(key) || [];
      if (!Number.isFinite(observedCount) || observedCount < 0) {
        problems.push(`integrated_subtitle_player_observation_missing:${label}:expected=${expectedSubtitleCount}`);
      } else if (label.startsWith('tv:') && observedCount === 0) {
        problems.push(`integrated_subtitle_ui_observation_empty:${label}:expected=${expectedSubtitleCount}:height=${actualHeight || 0}`);
      } else if (observedCount < expectedSubtitleCount) {
        problems.push(`integrated_subtitle_player_collapsed:${label}:expected=${expectedSubtitleCount}:player=${observedCount}:height=${actualHeight || 0}`);
      } else if (expectedSubtitleLanguages.length > 0 && observedLanguages.length === 0) {
        problems.push(`integrated_subtitle_language_observation_missing:${label}:expected=${expectedSubtitleLanguages.join(',')}`);
      } else if (expectedSubtitleLanguages.length > 0 && !languageCoverage(expectedSubtitleLanguages, observedLanguages)) {
        problems.push(`integrated_subtitle_language_collapsed:${label}:expected=${expectedSubtitleLanguages.join(',')}:player=${observedLanguages.join(',')}:height=${actualHeight || 0}`);
      } else {
        integratedSubtitleVerified += 1;
      }
    }
  }

  for (const [key, requested] of httpRequests) {
    const terminal = Number(httpTerminal.get(key) || 0);
    if (terminal !== requested) problems.push(`http_terminal:${key.replace(/\u0000/g, ':')}:${terminal}/${requested}`);
  }
  for (const [key, terminal] of httpTerminal) {
    const requested = Number(httpRequests.get(key) || 0);
    if (terminal > requested) problems.push(`http_missing_request:${key.replace(/\u0000/g, ':')}:${terminal}/${requested}`);
  }
  for (const [key, requested] of repositoryHttpRequests) {
    const terminal = Number(repositoryHttpTerminal.get(key) || 0);
    if (terminal !== requested) problems.push(`repository_http_pair:${key.replace(/\u0000/g, ':')}:${terminal}/${requested}`);
  }
  for (const [key, terminal] of repositoryHttpTerminal) {
    const requested = Number(repositoryHttpRequests.get(key) || 0);
    if (terminal > requested) problems.push(`repository_http_missing_request:${key.replace(/\u0000/g, ':')}:${terminal}/${requested}`);
  }

  const providerExecutions = [...routesTerminal.values()].reduce((a, b) => a + b, 0);
  const providerLoadErrors = [...scopes.values()].reduce((sum, scope) => sum + scope.providerLoadErrors, 0);
  const repositoryLoadFailures = [...scopes.values()].reduce((sum, scope) => sum + (scope.repositoryLoadFailed ? 1 : 0), 0);
  const executionProofs = providerExecutions + providerLoadErrors + repositoryLoadFailures;
  return {
    complete: problems.length === 0,
    problems,
    stats: {
      readableLogs,
      scopes: scopes.size,
      providerRoutes: routesBegun.size,
      providerExecutions,
      executionProofs,
      providerLoads: [...scopes.values()].reduce((sum, scope) => sum + scope.providerLoadObserved.size, 0),
      providerLoadErrors,
      repositoryLoadFailures,
      repositoryCacheHits: [...scopes.values()].reduce((sum, scope) => sum + scope.repositoryCacheHits, 0),
      repositoryHttpRequests: [...repositoryHttpRequests.values()].reduce((a, b) => a + b, 0),
      playerProbes: playersTerminal.size,
      ambiguousMediaProbes: ambiguousMediaKeys.size,
      multiAudioExpected,
      multiAudioVerified,
      multiAudioLanguageExpected,
      multiAudioLanguageVerified,
      integratedSubtitleExpected,
      integratedSubtitleVerified,
      fixedQualityExpected,
      fixedQualityVerified,
      httpRequests: [...httpRequests.values()].reduce((a, b) => a + b, 0),
      frontendErrors,
    },
  };
}

module.exports = { assessNativeEvidence };
