#!/usr/bin/env node
'use strict';

const crypto = require('node:crypto');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawn } = require('node:child_process');
const { compareCatalogueIdentity } = require('./canonical_media_identity.cjs');
const { explicitYears, releaseIdentityGuard } = require('./native_fixture_identity_guard.cjs');

const WINDOWS_UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36';
const MACOS_UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36';
const HEALTH_PREFIX = 'NUVIO_HEALTH_RESULT=';
const DEFAULT_TIMEOUT_MS = 25_000;
const DEFAULT_PLAYBACK_TIMEOUT_MS = 18_000;

const CLIENTS = Object.freeze({
  tv: {
    id: 'nuvio-tv',
    repository: 'NuvioMedia/NuvioTV',
    branch: 'dev',
    runtimeGroup: 'tv',
    platform: 'android-tv',
    runtimeFile: 'app/src/full/java/com/nuvio/tv/core/plugin/PluginRuntime.kt',
    supportFiles: [],
  },
  desktop: {
    id: 'nuvio-desktop',
    repository: 'NuvioMedia/NuvioDesktop',
    branch: 'Dev',
    runtimeGroup: 'compose',
    platform: 'macos',
    userAgent: MACOS_UA,
    runtimeFile: 'composeApp/src/fullCommonMain/kotlin/com/nuvio/app/features/plugins/runtime/PluginRuntime.kt',
    supportFiles: ['composeApp/src/fullCommonMain/kotlin/com/nuvio/app/features/plugins/runtime/network/FetchBridge.kt'],
  },
  mobile: {
    id: 'nuvio-mobile',
    repository: 'NuvioMedia/NuvioMobile',
    branch: 'cmp-rewrite',
    runtimeGroup: 'compose',
    platform: 'android',
    runtimeFile: 'composeApp/src/fullCommonMain/kotlin/com/nuvio/app/features/plugins/runtime/PluginRuntime.kt',
    supportFiles: ['composeApp/src/fullCommonMain/kotlin/com/nuvio/app/features/plugins/runtime/network/FetchBridge.kt'],
  },
});

function sha256(value) {
  return crypto.createHash('sha256').update(value).digest('hex');
}

function parseArgs(argv) {
  const out = {};
  for (let i = 0; i < argv.length; i += 1) {
    const arg = argv[i];
    if (!arg.startsWith('--')) continue;
    const key = arg.slice(2).replace(/-/g, '_');
    const next = argv[i + 1];
    if (next == null || next.startsWith('--')) out[key] = true;
    else { out[key] = next; i += 1; }
  }
  return out;
}

function readJson(filePath) {
  return JSON.parse(fs.readFileSync(filePath, 'utf8'));
}

function normalizeProviderIds(value) {
  if (Array.isArray(value)) return value.map(String).map((v) => v.trim()).filter(Boolean);
  return String(value || '').split(',').map((v) => v.trim()).filter(Boolean);
}

function normalizeProviderId(value) {
  return String(value || '').trim().toLowerCase();
}

function metadataLooksAnime(metadata = {}) {
  if (!metadata || typeof metadata !== 'object') return false;
  if (String(metadata.canonicalMediaType || metadata.canonical_media_type || metadata.category || '').toLowerCase() === 'anime') return true;
  const keywordRows = metadata.keywords?.results || metadata.keywords?.keywords || metadata.keywords || [];
  if (Array.isArray(keywordRows) && keywordRows.some((row) => String(row?.name || '').toLowerCase() === 'anime')) return true;
  const genres = Array.isArray(metadata.genres) ? metadata.genres : [];
  const genreIds = [...(Array.isArray(metadata.genre_ids) ? metadata.genre_ids : []), ...genres.map((row) => row?.id)].map(Number);
  const animation = genreIds.includes(16) || genres.some((row) => String(row?.name || '').toLowerCase() === 'animation');
  const language = String(metadata.original_language || metadata.originalLanguage || '').toLowerCase();
  const countries = Array.isArray(metadata.origin_country || metadata.originCountry) ? (metadata.origin_country || metadata.originCountry) : [];
  return animation && (language === 'ja' || countries.map((value) => String(value).toUpperCase()).includes('JP'));
}

function canonicalFixtureMediaType(value, category, metadata = {}) {
  const raw = String(value || 'movie').trim().toLowerCase();
  if (String(category || '').trim().toLowerCase() === 'anime' || metadataLooksAnime(metadata)) return 'anime';
  if (raw === 'anime') return 'anime';
  if (raw === 'movie') return 'movie';
  return 'tv';
}

async function mapLimit(values, requestedLimit, worker) {
  const input = Array.from(values || []);
  const limit = Math.max(1, Math.min(Number(requestedLimit || 1), input.length || 1));
  const output = new Array(input.length);
  let cursor = 0;
  async function runNext() {
    while (cursor < input.length) {
      const index = cursor;
      cursor += 1;
      output[index] = await worker(input[index], index);
    }
  }
  await Promise.all(Array.from({ length: limit }, () => runNext()));
  return output;
}

function resolveProviderCandidate(registry, providerId) {
  const needle = String(providerId || '').trim().toLowerCase();
  if (!needle) throw new Error('empty provider id');
  const rows = Array.isArray(registry?.candidates) ? registry.candidates : [];
  const row = rows.find((item) => [item?.canonical_id, item?.upstream_id, item?.metadata?.id, item?.metadata?.name]
    .filter(Boolean)
    .some((value) => String(value).trim().toLowerCase() === needle));
  if (!row) throw new Error(`provider not found in staged registry: ${providerId}`);
  if (!row.local_path) throw new Error(`staged provider has no local_path: ${providerId}`);
  return row;
}

function resolveProvider(manifest, providerId) {
  const needle = String(providerId || '').trim().toLowerCase();
  if (!needle) throw new Error('empty provider id');
  const rows = Array.isArray(manifest?.scrapers) ? manifest.scrapers : [];
  const row = rows.find((item) => [item?.id, item?.name]
    .filter(Boolean)
    .some((value) => String(value).trim().toLowerCase() === needle));
  if (!row) throw new Error(`provider not found in manifest: ${providerId}`);
  if (!row.filename) throw new Error(`provider has no filename: ${providerId}`);
  return row;
}

function sanitizeText(value, limit = 200) {
  return String(value == null ? '' : value)
    .replace(/(?:https?|magnet|acestream|torrent):[^\s"']+/gi, '[endpoint]')
    .replace(/[\r\n\t]+/g, ' ')
    .slice(0, limit);
}

function tailText(previous, chunk, limit) {
  const combined = String(previous || '') + String(chunk || '');
  return combined.length > limit ? combined.slice(combined.length - limit) : combined;
}

function safeHost(rawUrl) {
  try { return new URL(String(rawUrl || '')).hostname.toLowerCase(); } catch { return null; }
}

function streamFingerprint(stream) {
  return sha256(String(stream?.url || '')).slice(0, 16);
}

function summarizeStream(stream, index) {
  return {
    index,
    stream_id: streamFingerprint(stream),
    host: safeHost(stream?.url),
    name: sanitizeText(stream?.name, 120) || null,
    title: sanitizeText(stream?.title, 200) || null,
    quality: sanitizeText(stream?.quality, 80) || null,
    language: sanitizeText(stream?.language, 80) || null,
    header_names: Object.keys(stream?.headers || {}).map(String).sort(),
    subtitle_count: Array.isArray(stream?.subtitles) ? stream.subtitles.length : 0,
  };
}

function normalizeIdentity(value) {
  try {
    return String(value ?? '').normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  } catch {
    return String(value ?? '').toLowerCase().replace(/[^a-z0-9]+/g, ' ').trim();
  }
}

function identityTokens(value) {
  const noise = new Set(['the', 'a', 'an', 'le', 'la', 'les', 'un', 'une', 'de', 'des', 'du', 'of', 'and', 'et', 'film', 'movie', 'stream', 'streaming', 'watch', 'play', 'player', 'server', 'serveur', 'source', 'mirror', 'direct', 'download', 'telecharger', 'file', 'video', 'quality', 'web', 'ep', 'episode', 'season', 'saison', 'sibnet', 'vidmoly', 'sendvid', 'uqload', 'streamzo', 'anime', 'sama', 'mugiwara', 'toflix', 'french', 'francais', 'manga', 'vf', 'vff', 'vostfr', 'vo', 'english', 'anglais', 'hindi', 'tamil', 'telugu', 'malayalam', 'korean', 'japanese', 'arabic', 'spanish', 'german', 'italian', 'truefrench', 'dub', 'dubbed', 'sub', 'subbed', 'hd', 'uhd', 'fhd', 'sd', 'cam', 'webrip', 'webdl', 'bluray', 'hdrip', 'dvdrip', 'x264', 'x265', 'hevc', 'avc', 'index', 'master', 'playlist', 'manifest', 'chunk', 'segment', 'audio', 'dual', 'multi', 'unknown', 'inconnue', 'inconnu']);
  return normalizeIdentity(value).split(/\s+/).filter((token) => token.length > 1 && !noise.has(token) && !/^\d+$/.test(token) && !/^\d{3,4}p$/.test(token));
}

function humanMediaFilename(rawUrl) {
  try {
    const basename = decodeURIComponent(new URL(String(rawUrl || '')).pathname.split('/').filter(Boolean).pop() || '')
      .replace(/\.(?:m3u8|mpd|mp4|mkv|webm|m4v|ts)$/i, '');
    const words = identityTokens(basename).filter((token) => /^[a-z]{3,}$/i.test(token));
    return words.length >= 2 ? basename : '';
  } catch {
    return '';
  }
}

function episodicIdentityRequired(fixture) {
  return ['tv', 'series', 'anime', 'show'].includes(String(fixture?.mediaType || fixture?.type || '').toLowerCase())
    && Number(fixture?.episode) > 0;
}

function streamIdentity(stream, fixture) {
  const aliases = [fixture?.title, fixture?.label, ...(Array.isArray(fixture?.aliases) ? fixture.aliases : [])].filter(Boolean);
  const forbiddenAliases = (Array.isArray(fixture?.forbiddenAliases) ? fixture.forbiddenAliases : []).map(normalizeIdentity).filter(Boolean);
  const expected = aliases.map(normalizeIdentity).filter(Boolean);
  const rawMediaType = String(fixture?.mediaType || fixture?.type || 'movie').toLowerCase();
  const mediaType = ['series', 'show'].includes(rawMediaType) ? 'tv' : rawMediaType;
  const hasWantedSeason = fixture?.season != null && String(fixture.season).trim() !== '' && Number.isInteger(Number(fixture.season));
  const wantedSeason = Number(fixture?.season || 0);
  const needsEpisode = episodicIdentityRequired(fixture);
  const wantedEpisode = Number(fixture?.episode || 0);
  const wantedYear = Number(fixture?.year || 0);
  const canonicalMediaType = (value) => {
    const raw = String(value || '').trim().toLowerCase();
    return raw === 'series' ? 'tv' : raw;
  };
  const identityAuthority = String(stream?.niakvioIdentityAuthority || '').trim();
  const routeIdentityAuthority = identityAuthority === 'tmdb-direct-route-v1';
  const sourceCoordinateAuthority = identityAuthority === 'provider-source-coordinate-v1';
  const sourceMovieCatalogueAuthority = identityAuthority === 'provider-source-catalogue-movie-v1';
  const sourceMoviePageAuthority = identityAuthority === 'source-owned-reader-page-tmdb-v1';
  const routeIdentityMediaType = canonicalMediaType(stream?.niakvioIdentityMediaType);
  const routeIdentityTmdbId = String(stream?.niakvioIdentityTmdbId || '').replace(/^tmdb:/i, '');
  const fixtureTmdbId = String(fixture?.tmdbId || fixture?.tmdb_id || '').replace(/^tmdb:/i, '');
  const routeIdentitySeason = Number(stream?.niakvioIdentitySeason || 0);
  const routeIdentityEpisode = Number(stream?.niakvioIdentityEpisode || 0);
  const identitySeasonPresent = stream?.niakvioIdentitySeason != null && String(stream.niakvioIdentitySeason).trim() !== '';
  const identityEpisodePresent = stream?.niakvioIdentityEpisode != null && String(stream.niakvioIdentityEpisode).trim() !== '';
  const sourceIdentityTitle = String(stream?.niakvioIdentitySourceTitle || '').trim();
  const sourceIdentityYear = String(stream?.niakvioIdentitySourceYear || '').trim();
  const fixtureImdbId = String(fixture?.imdbId || fixture?.imdb_id
    || fixture?.external_ids?.imdb_id || fixture?.externalIds?.imdbId || '').trim().toLowerCase();
  const pageImdbId = String(stream?.niakvioIdentityImdbId || '').trim().toLowerCase();
  const pageImdbContradiction = sourceMoviePageAuthority && !!fixtureImdbId
    && !!pageImdbId && fixtureImdbId !== pageImdbId;
  const routeIdentityExact = (routeIdentityAuthority || sourceMoviePageAuthority)
    && !pageImdbContradiction
    && (!sourceMoviePageAuthority || stream?.niakvioIdentitySourcePageMatched === true)
    && !!fixtureTmdbId
    && routeIdentityTmdbId === fixtureTmdbId
    && routeIdentityMediaType === canonicalMediaType(mediaType)
    && (!needsEpisode || !hasWantedSeason || (stream?.niakvioIdentitySeason != null && String(stream.niakvioIdentitySeason).trim() !== '' && routeIdentitySeason === wantedSeason))
    && (!wantedEpisode || routeIdentityEpisode === wantedEpisode);
  const presentationOnlySource = (routeIdentityAuthority || sourceMoviePageAuthority || sourceCoordinateAuthority || sourceMovieCatalogueAuthority)
    && stream?.niakvioPresentationOnly === true;

  // CORE.STREAM_FACTS preserves provider-owned values under source* before
  // presentation rewrites title/name/description from the TMDB request. Identity
  // validation must prefer those pre-presentation facts or it becomes circular:
  // "requested title -> Core label -> requested title matches".
  const preserved = [stream?.sourceTitle, stream?.sourceDescription, stream?.sourceLabel, stream?.sourceName]
    .some((value) => String(value || '').trim());
  const primaryTitle = String(
    presentationOnlySource
      ? ''
      : (preserved
        ? (stream?.sourceTitle || stream?.sourceLabel || stream?.sourceName || '')
        : (stream?.title || ''))
  ).trim();
  const sourceDescription = String(
    presentationOnlySource
      ? ''
      : (preserved ? (stream?.sourceDescription || '') : (stream?.description || ''))
  ).trim();
  const mediaFilename = humanMediaFilename(stream?.url);
  const filename = String(stream?.filename || '').trim();

  const providerTokens = new Set(
    // Only explicit logical provider ownership is provider-name noise.
    // sourceName/name are provider-owned presentation facts and may legitimately
    // carry the media filename/title (HindMoviez is the canonical example).
    [stream?.provider, stream?.sourceProvider]
      .flatMap(identityTokens)
  );
  const genericIdentityTokens = new Set([
    'unknown', 'inconnue', 'inconnu', 'source', 'stream', 'streaming', 'player', 'lecteur',
    'audio', 'dual', 'multi', 'truefrench', 'french', 'vostfr', 'vf', 'vo', 'fr', 'en',
    'hd', 'fullhd', 'uhd', '4k', '2160p', '1440p', '1080p', '720p', '480p', '360p',
    'hls', 'dash', 'm3u8', 'mp4', 'web', 'webrip', 'webdl', 'bluray', 'brrip', 'hdr', 'dv',
  ]);
  const contentTokens = (value) => identityTokens(value)
    .filter((token) => !providerTokens.has(token) && !genericIdentityTokens.has(token));
  const expectedGroups = aliases
    .map((value) => contentTokens(value))
    .filter((tokens) => tokens.length);

  function titleEvidence(value) {
    const tokens = [...new Set(contentTokens(value))];
    if (!tokens.length || !expectedGroups.length) return false;
    return expectedGroups.some((group) => {
      const wanted = [...new Set(group)];
      const overlap = wanted.filter((token) => tokens.includes(token)).length;
      if (wanted.length === 1) return overlap === 1;
      const required = Math.max(2, Math.ceil(wanted.length * 0.67));
      return overlap >= Math.min(required, wanted.length);
    });
  }

  // A provider-source coordinate is independent only when the provider's own
  // catalogue title is retained and the exact source matrix coordinates are
  // carried to the terminal stream. Request/UI labels are deliberately ignored.
  const sourceIdentityNormalized = normalizeIdentity(sourceIdentityTitle);
  const sourceIdentityTitleExact = !!sourceIdentityNormalized && expected.includes(sourceIdentityNormalized);
  // This is provider-catalogue metadata identity only. Native playback
  // still requires its own same-execution stream/segment and player evidence.
  const sourceMovieCatalogueExact = sourceMovieCatalogueAuthority
    && mediaType === 'movie' && !needsEpisode
    && routeIdentityMediaType === 'movie'
    && sourceIdentityTitleExact
    && stream?.niakvioIdentitySourceCatalogueBound === true
    && stream?.niakvioPresentationOnly === true
    && Number.isInteger(wantedYear) && wantedYear >= 1900 && wantedYear <= 2099
    && /^(?:19|20)\d{2}$/.test(sourceIdentityYear)
    && Number(sourceIdentityYear) === wantedYear;
  const sourceCoordinateExact = sourceCoordinateAuthority
    && needsEpisode
    && routeIdentityMediaType === canonicalMediaType(mediaType)
    && sourceIdentityTitleExact
    && identitySeasonPresent
    && (!hasWantedSeason || routeIdentitySeason === wantedSeason)
    && identityEpisodePresent
    && routeIdentityEpisode === wantedEpisode;

  function explicitYears(value) {
    const years = [];
    for (const match of String(value || '').matchAll(/(?:^|\D)((?:19|20)\d{2})(?=\D|$)/g)) {
      const year = Number(match[1]);
      if (year >= 1900 && year <= 2099 && !years.includes(year)) years.push(year);
    }
    return years;
  }

  const primaryTokens = contentTokens(primaryTitle);
  const primaryMatches = titleEvidence(primaryTitle);
  // Description is usable only when the provider-owned primary label is generic
  // or already agrees with the requested work. A conflicting contentful title
  // cannot be rescued by Core/request-derived descriptive text.
  const allowDescription = primaryTokens.length < 2 || primaryMatches;
  const evidenceLabel = [primaryTitle, allowDescription ? sourceDescription : '', filename, mediaFilename]
    .filter(Boolean).join(' ');
  const normalized = normalizeIdentity(evidenceLabel);
  const seasonEpisode = /(?:^|\D)s(?:eason|aison)?\s*0*(\d{1,3})\s*[-_. ]*e(?:p(?:isode)?)?\s*0*(\d{1,4})(?:\D|$)/i.exec(evidenceLabel)
    || /(?:season|saison)\s*0*(\d{1,3})[^\d]{0,12}(?:episode|ep)\s*0*(\d{1,4})/i.exec(evidenceLabel);
  const episodeOnly = /(?:^|\D)(?:episode|ep)\s*0*(\d{1,4})(?:\D|$)/i.exec(evidenceLabel);

  if (normalized && forbiddenAliases.some((alias) => normalized.includes(alias))) {
    return { status: 'contradiction', reason: 'forbidden_title_alias' };
  }

  if ((routeIdentityAuthority || sourceMoviePageAuthority) && !routeIdentityExact) {
    return { status: 'contradiction', reason: 'provider_tmdb_route_mismatch' };
  }
  // Catalogue identity must not conceal a conflicting media filename.
  // Ignore bare generic filename/extension/year tokens, but reject a real
  // second-work label even when the API catalogue title and year match.
  if (sourceMovieCatalogueAuthority && filename) {
    const fileWorkTokens = contentTokens(filename).filter((token) =>
      !['video', 'file', 'movie', 'master', 'mkv', 'download', 'play'].includes(token)
      && !/^(?:19|20)\d{2}$/.test(token));
    if (fileWorkTokens.length && !titleEvidence(filename)) {
      return { status: 'contradiction', reason: 'source_filename_title_mismatch' };
    }
  }
  if (sourceMovieCatalogueAuthority) {
    if (!sourceIdentityTitle || !sourceIdentityYear || !stream?.niakvioIdentitySourceCatalogueBound) {
      return { status: 'contradiction', reason: 'provider_source_identity_incomplete' };
    }
    if (!sourceIdentityTitleExact) {
      return { status: 'contradiction', reason: 'provider_source_title_mismatch' };
    }
    if (!wantedYear) return { status: 'unknown', reason: 'requested_movie_year_missing' };
    if (!sourceMovieCatalogueExact) {
      return { status: 'contradiction', reason: 'provider_source_year_or_catalogue_mismatch' };
    }
  }
  if (sourceCoordinateAuthority) {
    if (!sourceIdentityTitle) {
      return { status: 'contradiction', reason: 'provider_source_identity_incomplete' };
    }
    if (!sourceIdentityTitleExact) {
      return { status: 'contradiction', reason: 'provider_source_title_mismatch' };
    }
    if (!sourceCoordinateExact) {
      return { status: 'contradiction', reason: 'provider_source_coordinate_mismatch' };
    }
  }

  // A human-readable media filename is source evidence, unlike the UI label.
  // Require substantial title overlap; one shared word ("Last", "Return", etc.)
  // cannot suppress an otherwise obvious wrong-file contradiction.
  const mediaTokens = contentTokens(mediaFilename);
  if (mediaTokens.length >= 2 && expectedGroups.length && !titleEvidence(mediaFilename)) {
    return { status: 'contradiction', reason: 'media_filename_title_mismatch' };
  }

  // Every explicit source coordinate must agree, including terminal filenames.
  // A matching display label cannot rescue a contradictory source coordinate.
  if (needsEpisode) {
    const labels = [primaryTitle, sourceDescription, filename, mediaFilename];
    let terminalUrl;
    try {
      terminalUrl = new URL(String(stream?.url || ''));
      labels.push(decodeURIComponent(terminalUrl.pathname));
    } catch {}
    for (const label of labels) {
      const patterns = [
        /(?:^|\D)s(?:eason|aison)?\s*0*(\d{1,3})\s*[-_. /]*e(?:p(?:isode)?)?\s*0*(\d{1,4})(?=\D|$)/gi,
        /(?:season|saison)\s*0*(\d{1,3})[^\d]{0,12}(?:episode|ep)\s*0*(\d{1,4})(?=\D|$)/gi,
        /(?:^|\D)0*(\d{1,2})\s*x\s*0*(\d{1,4})(?=\D|$)/gi,
      ];
      for (const pattern of patterns) {
        for (const match of String(label || '').matchAll(pattern)) {
          if ((hasWantedSeason && Number(match[1]) !== wantedSeason) || Number(match[2]) !== wantedEpisode) {
            return { status: 'contradiction', reason: 'wrong_season_episode' };
          }
        }
      }
    }
    if (terminalUrl) {
      for (const [keys, wanted, required] of [
        [['season', 'season_number'], wantedSeason, hasWantedSeason],
        [['episode', 'episode_number'], wantedEpisode, true],
      ]) {
        if (!required) continue;
        for (const key of keys) {
          if (terminalUrl.searchParams.getAll(key).some(v => /^\d{1,4}$/.test(v) && Number(v) !== wanted)) {
            return { status: 'contradiction', reason: 'wrong_season_episode' };
          }
        }
      }
    }
  }
  if (mediaType === 'movie' && seasonEpisode) {
    return { status: 'contradiction', reason: 'movie_row_is_episode' };
  }
  if (seasonEpisode && (mediaType === 'tv' || mediaType === 'anime')) {
    const season = Number(seasonEpisode[1] || 0);
    const episode = Number(seasonEpisode[2] || 0);
    if ((hasWantedSeason && season !== wantedSeason) || (wantedEpisode && episode !== wantedEpisode)) {
      return { status: 'contradiction', reason: 'wrong_season_episode' };
    }
    // When exact provider-owned catalogue title AND source-owned S/E
    // coordinates have independently passed the provenance gate, report
    // the stronger source metadata reason rather than the weaker filename
    // match. No new identity is inferred: both paths already required a
    // valid matching season+episode and the same contradiction checks.
    if (titleEvidence(evidenceLabel)) return {
      status: 'match',
      reason: sourceCoordinateExact ? 'provider_source_coordinate' : 'season_episode_match',
    };
    return { status: 'unknown', reason: 'insufficient_identity_metadata' };
  }
  if (episodeOnly && (mediaType === 'tv' || mediaType === 'anime')) {
    const episode = Number(episodeOnly[1] || 0);
    if (wantedEpisode && episode && episode !== wantedEpisode) {
      return { status: 'contradiction', reason: 'wrong_episode' };
    }
    if (wantedEpisode && episode === wantedEpisode && !hasWantedSeason && titleEvidence(evidenceLabel)) {
      return { status: 'match', reason: 'episode_match' };
    }
    return { status: 'unknown', reason: 'insufficient_identity_metadata' };
  }

  const matchedAlias = expected.find((alias) => normalized && normalized.includes(alias));
  if (matchedAlias && titleEvidence(evidenceLabel)) {
    // A one-token movie title is ambiguous across remakes/shorts/cartoons. When
    // a release year is known, require that year in source evidence here; Deep
    // duration identity can still establish the work when the provider omits it.
    const matchedGroup = contentTokens(matchedAlias);
    if (mediaType === 'movie' && wantedYear && matchedGroup.length === 1) {
      const years = explicitYears(evidenceLabel);
      if (!years.length) return { status: 'unknown', reason: 'insufficient_identity_metadata' };
      if (!years.includes(wantedYear)) return { status: 'contradiction', reason: 'strong_title_mismatch' };
    }
    if (!needsEpisode) return { status: 'match', reason: 'expected_title_alias' };
    // A series title identifies the show, never a particular episode.
  }

  if (sourceMovieCatalogueExact) {
    return { status: 'match', reason: 'provider_source_catalogue_movie' };
  }
  if (sourceCoordinateExact) {
    return { status: 'match', reason: 'provider_source_coordinate' };
  }
  if (routeIdentityExact) {
    return { status: 'match', reason: sourceMoviePageAuthority
      ? 'source_owned_movie_page_catalogue_id' : 'provider_tmdb_direct_route' };
  }
  const primaryStrong = primaryTokens.length >= 2;
  if (primaryStrong && expectedGroups.length && !primaryMatches) {
    return { status: 'contradiction', reason: 'strong_title_mismatch' };
  }
  return { status: 'unknown', reason: 'insufficient_identity_metadata' };
}

function executionGroups(clientNames) {
  const groups = new Map();
  for (const clientName of clientNames) {
    const client = CLIENTS[clientName];
    if (!client) throw new Error(`unknown client profile: ${clientName}`);
    if (!groups.has(client.runtimeGroup)) groups.set(client.runtimeGroup, []);
    groups.get(client.runtimeGroup).push(clientName);
  }
  return [...groups.entries()].map(([runtimeGroup, clients]) => ({ runtimeGroup, clients }));
}

function verifyRuntimeContract(clientName, clientRoot) {
  const client = CLIENTS[clientName];
  const runtimePath = path.join(clientRoot, clientName, client.runtimeFile);
  if (!fs.existsSync(runtimePath)) {
    return { ok: false, reason: 'runtime_file_missing', runtime_path: runtimePath };
  }
  const source = fs.readFileSync(runtimePath, 'utf8');
  const supportPaths = (client.supportFiles || []).map((relative) => path.join(clientRoot, clientName, relative));
  const missingSupport = supportPaths.filter((supportPath) => !fs.existsSync(supportPath));
  const supportSource = supportPaths.filter((supportPath) => fs.existsSync(supportPath)).map((supportPath) => fs.readFileSync(supportPath, 'utf8')).join('\n');
  const combined = `${source}\n${supportSource}`;
  const positionalCall = /getStreams\s*\(\s*(?:args\.tmdbId|\$tmdbIdArg|tmdbIdArg)\s*,\s*(?:args\.mediaType|\$mediaTypeArg|mediaTypeArg)/.test(source)
    || /getStreams\s*\(\s*tmdbId\s*,\s*mediaType\s*,\s*season\s*,\s*episode\s*\)/.test(source);
  const timeout60s = /60_000L/.test(source) || /60_000/.test(source);
  const defaultUa = combined.includes(WINDOWS_UA);
  const fetchBridge = /__native_fetch/.test(combined);
  return {
    ok: positionalCall && timeout60s && defaultUa && fetchBridge && missingSupport.length === 0,
    positional_get_streams: positionalCall,
    timeout_60s: timeout60s,
    default_user_agent: defaultUa,
    native_fetch_bridge: fetchBridge,
    missing_support_files: missingSupport,
    sha256: sha256(source),
    support_sha256: supportSource ? sha256(supportSource) : null,
    runtime_path: runtimePath,
  };
}

function clientHead(clientName, clientRoot) {
  const headFile = path.join(clientRoot, clientName, '.nuvio-lab-head');
  if (!fs.existsSync(headFile)) return null;
  return fs.readFileSync(headFile, 'utf8').trim() || null;
}

function buildWorkerContext(runtimeGroup, fixture, config) {
  const clientName = runtimeGroup === 'tv' ? 'tv' : 'desktop';
  const client = CLIENTS[clientName];
  return {
    locale: config.locale || 'fr-FR',
    languages: config.languages || ['fr-FR', 'fr'],
    platform: client.platform,
    userAgent: client.userAgent || WINDOWS_UA,
    injectAcceptLanguage: false,
    maxSettingsProfiles: Math.max(1, Math.min(Number(config.max_settings_profiles || 4), 8)),
    fixtureMetadata: fixture,
    settings: config.settings && typeof config.settings === 'object' ? config.settings : {},
    storage: {},
    ...(config.cloudflareClearance && typeof config.cloudflareClearance === 'object'
      ? { cloudflareClearance: config.cloudflareClearance }
      : {}),
    networkLimits: {
      maxFetches: Math.max(1, Math.min(Number(config.max_fetches || 35), 60)),
      maxResponseBytes: Math.max(65536, Math.min(Number(config.max_response_bytes || 5 * 1024 * 1024), 8 * 1024 * 1024)),
      maxTotalResponseBytes: Math.max(262144, Math.min(Number(config.max_total_response_bytes || 20 * 1024 * 1024), 32 * 1024 * 1024)),
      maxDistinctHosts: Math.max(1, Math.min(Number(config.max_distinct_hosts || 20), 30)),
      maxRedirects: Math.max(1, Math.min(Number(config.max_redirects || 5), 8)),
    },
    clientRuntimeLab: {
      runtimeGroup,
      invocationContract: 'positional-compatible',
      upstreamClients: runtimeGroup === 'tv' ? ['nuvio-tv'] : ['nuvio-desktop', 'nuvio-mobile'],
    },
  };
}

function parseWorkerOutput(stdout) {
  const text = String(stdout || '');
  let end = text.length;
  while (end > 0) {
    const start = text.lastIndexOf('\n', end - 1);
    let lineEnd = end;
    if (lineEnd > 0 && text[lineEnd - 1] === '\r') lineEnd -= 1;
    const line = text.slice(start + 1, lineEnd);
    if (line.startsWith(HEALTH_PREFIX)) return JSON.parse(line.slice(HEALTH_PREFIX.length));
    if (start < 0) break;
    end = start;
  }
  throw new Error('provider worker did not emit a health result');
}

function boundedTail(limit) {
  let chunks = [];
  let head = 0;
  let length = 0;
  return {
    push(chunk) {
      const buffer = Buffer.isBuffer(chunk) ? chunk : Buffer.from(String(chunk));
      if (!buffer.length) return;
      chunks.push(buffer);
      length += buffer.length;
      while (length > limit && head < chunks.length) {
        const first = chunks[head];
        const overflow = length - limit;
        if (first.length <= overflow) {
          head += 1;
          length -= first.length;
        } else {
          chunks[head] = first.subarray(overflow);
          length -= overflow;
        }
      }
      if (head > 64 && head * 2 > chunks.length) {
        chunks = chunks.slice(head);
        head = 0;
      }
    },
    text() {
      return Buffer.concat(chunks.slice(head), length).toString('utf8');
    },
  };
}

function runProviderWorker(root, providerPath, fixture, context, timeoutMs = DEFAULT_TIMEOUT_MS) {
  return new Promise((resolve) => {
    const child = spawn(process.execPath, [
      path.join(root, 'scripts/provider_worker.cjs'),
      providerPath,
      JSON.stringify(fixture),
      JSON.stringify(context),
    ], {
      cwd: root,
      stdio: ['ignore', 'pipe', 'pipe'],
      env: { ...process.env },
    });
    const stdout = boundedTail(8 * 1024 * 1024);
    const stderr = boundedTail(512 * 1024);
    const timer = setTimeout(() => child.kill('SIGKILL'), timeoutMs);
    child.stdout.on('data', (chunk) => { stdout.push(chunk); });
    child.stderr.on('data', (chunk) => { stderr.push(chunk); });
    child.on('close', (code, signal) => {
      clearTimeout(timer);
      const stderrText = stderr.text();
      try {
        const result = parseWorkerOutput(stdout.text());
        resolve({ result, code, signal, stderr: sanitizeText(stderrText, 1000) || null });
      } catch (error) {
        const timedOut = signal === 'SIGKILL';
        resolve({
          result: {
            ok: false,
            timed_out: timedOut,
            error_code: timedOut ? 'NUVIO_PROVIDER_TIMEOUT' : null,
            error: timedOut
              ? `provider worker exceeded ${timeoutMs} ms`
              : sanitizeText(error.message, 500),
            stream_count: 0,
            streams: [],
            network_observations: [],
          },
          code,
          signal,
          stderr: sanitizeText(stderrText, 1000) || null,
        });
      }
    });
  });
}

function maxStreamsForProbe(config = {}) {
  const allStreams = config.probe_all_streams === true;
  if (allStreams) return Math.max(1, Math.min(Number(config.all_streams_safety_cap || 40), 200));
  return Math.max(1, Math.min(Number(config.max_streams_per_runtime || 3), 6));
}

function selectStreamsForProbe(streams, maxStreams, mode = 'head') {
  const rows = Array.isArray(streams) ? streams : [];
  if (rows.length <= maxStreams) return rows.slice();
  if (String(mode || '').toLowerCase() !== 'spread') return rows.slice(0, maxStreams);
  if (maxStreams === 1) return [rows[0]];
  const indexes = new Set();
  for (let i = 0; i < maxStreams; i += 1) {
    indexes.add(Math.round((i * (rows.length - 1)) / (maxStreams - 1)));
  }
  return [...indexes].sort((a, b) => a - b).map((index) => rows[index]);
}

function probeConcurrencyFor(config = {}) {
  const requested = Number(config.probe_concurrency);
  return Number.isFinite(requested) ? Math.max(1, Math.min(Math.floor(requested), 8)) : 1;
}

async function probeStreams(root, streams, fixture, config) {
  const { guardedFetch } = require(path.join(root, 'scripts/network_guard.cjs'));
  const { probeDirectMedia } = require(path.join(root, 'scripts/direct_media_probe.cjs'));
  const maxStreams = maxStreamsForProbe(config);
  const timeoutMs = Math.max(3000, Math.min(Number(config.playback_timeout_ms || DEFAULT_PLAYBACK_TIMEOUT_MS), 30_000));
  const selected = selectStreamsForProbe(streams, maxStreams, config.stream_sampling || 'head');
  return mapLimit(selected, probeConcurrencyFor(config), async (stream, index) => {
    const started = Date.now();
    let probe;
    try {
      probe = await probeDirectMedia(stream, {
        guardedFetch,
        fetchImpl: globalThis.fetch,
        timeoutMs,
        maxRedirects: Math.max(1, Math.min(Number(config.max_redirects || 5), 8)),
      });
    } catch (error) {
      probe = { playable: false, inconclusive: true, kind: sanitizeText(error?.name || error?.message || error, 100), status: null, host: safeHost(stream?.url) };
    }
    // The title/year and media runtime remain discovery and plausibility
    // diagnostics. Only a source-owned TMDB/IMDb/etc ID can mark work identity.
    const identity=compareCatalogueIdentity(stream,fixture);
    const expectedDurationSeconds = Number(fixture?.expectedDurationMinutes || 0) * 60 || null;
    const mediaDurationSeconds = Number(probe?.media_duration_seconds || 0) || null;
    const durationRatio = expectedDurationSeconds && mediaDurationSeconds
      ? mediaDurationSeconds / expectedDurationSeconds
      : null;
    const minimumDurationRatio = Math.max(0.05, Number(config.policy?.minimum_duration_ratio || 0.55));
    const maximumDurationRatio = Math.max(minimumDurationRatio, Number(config.policy?.maximum_duration_ratio || 1.8));
    const durationComplete = probe?.kind !== 'hls' || probe?.media_duration_complete === true;
    /* NIAKVIO_HLS_DURATION_COMPLETENESS_V1 */
    const durationMismatch = durationComplete && durationRatio != null && (durationRatio < minimumDurationRatio || durationRatio > maximumDurationRatio);
    // Never upgrade an unknown media identity from the duration ALONE.
    // Two different works or adjacent episodes can share a runtime.
    const transportPlayable = Boolean(probe?.playable);
    return {
      ...summarizeStream(stream, index),
      identity,
      transport_playable: transportPlayable,
      playable: transportPlayable && identity.status !== 'contradiction',
      inconclusive: Boolean(probe?.inconclusive),
      kind: sanitizeText(probe?.kind, 120) || null,
      status: Number.isInteger(probe?.status) ? probe.status : null,
      duration_ms: Date.now() - started,
      hls_master: probe?.hls_master ?? null,
      hls_variant_playable: probe?.hls_variant_playable ?? null,
      hls_segment_playable: probe?.hls_segment_playable ?? null,
      hls_audio_playable: probe?.hls_audio_playable ?? null,
      media_duration_seconds: mediaDurationSeconds,
      media_duration_complete: probe?.media_duration_complete ?? null,
      expected_duration_seconds: expectedDurationSeconds,
      duration_ratio: durationRatio,
      duration_identity_mismatch: durationMismatch,
    };
  });
}

function classify(runtime, probes) {
  if (runtime?.timed_out) return 'runtime_timeout';
  if (!runtime?.ok) return 'runtime_error';
  if (!Number(runtime.stream_count || 0)) return 'runtime_empty';
  if (probes.some((row) => (row.transport_playable ?? row.playable) && row.identity?.status === 'contradiction')) return 'wrong_content';
  if (probes.some((row) => row.playable && row.identity?.status === 'match')) return 'playable';
  if (probes.some((row) => row.playable)) return 'identity_unverified';
  if (probes.some((row) => row.inconclusive)) return 'playback_inconclusive';
  return 'media_unplayable';
}

function summarizePolicy(providers, clients, config = {}) {
  const requestedClients = Array.from(clients || []);
  const targetTotal = Math.max(1, Number(config.policy?.target_total || 10));
  const minimumVf = Math.max(1, Number(config.policy?.minimum_vf || 3));
  const requireIdentityMatch = config.policy?.require_identity_match !== false;
  const qualified = (providers || []).filter((provider) => (
    provider.manifest_enabled
    && requestedClients.length > 0
    && requestedClients.every((clientName) => provider.clients?.[clientName]?.verdict === 'playable')
    && (!requireIdentityMatch || requestedClients.every((clientName) => provider.clients?.[clientName]?.identity_status === 'verified'))
  ));
  const verifiedTotal = qualified.length;
  const verifiedVf = qualified.filter((provider) => provider.is_vf).length;
  const identityVerified = qualified.filter((provider) => requestedClients.every((clientName) => provider.clients?.[clientName]?.identity_status === 'verified'));
  const totalTargetMet = verifiedTotal >= targetTotal;
  const vfMinimumMet = verifiedVf >= minimumVf;
  const objectiveMet = totalTargetMet && vfMinimumMet;
  const identityContradictionProviderIds = (providers || [])
    .filter((provider) => requestedClients.some((clientName) => Number(provider.clients?.[clientName]?.identity_contradiction_count || 0) > 0))
    .map((provider) => provider.id);
  const blockIdentityContradictions = config.policy?.block_identity_contradictions !== false;
  const safetyBlockingPass = !blockIdentityContradictions || identityContradictionProviderIds.length === 0;
  const coverageBlockingPass = config.policy?.blocking !== true || objectiveMet;
  return {
    target_total: targetTotal,
    minimum_vf: minimumVf,
    verified_total: verifiedTotal,
    verified_vf: verifiedVf,
    identity_verified_total: identityVerified.length,
    identity_verified_provider_ids: identityVerified.map((provider) => provider.id),
    total_target_met: totalTargetMet,
    vf_minimum_met: vfMinimumMet,
    objective_met: objectiveMet,
    advisory_only: config.policy?.blocking !== true,
    coverage_blocking_pass: coverageBlockingPass,
    safety_blocking_pass: safetyBlockingPass,
    blocking_pass: coverageBlockingPass && safetyBlockingPass,
    block_identity_contradictions: blockIdentityContradictions,
    identity_contradiction_provider_ids: identityContradictionProviderIds,
    safety_status: safetyBlockingPass ? 'clear' : 'wrong_content',
    require_identity_match: requireIdentityMatch,
    status: !vfMinimumMet ? 'vf_shortfall' : (totalTargetMet ? 'target_met' : 'vf_met_total_shortfall'),
    qualified_provider_ids: qualified.map((provider) => provider.id),
    qualified_vf_provider_ids: qualified.filter((provider) => provider.is_vf).map((provider) => provider.id),
    qualification: `enabled in manifest.json, playable on every requested Nuvio client profile${requireIdentityMatch ? ', and carrying positive work identity evidence' : ''}`,
  };
}

function summarizeNetwork(rows) {
  const input = Array.isArray(rows) ? rows : [];
  return input.slice(0, 80).map((row) => ({
    stage: sanitizeText(row?.stage, 80) || null,
    host: sanitizeText(row?.host, 160) || null,
    method: sanitizeText(row?.method, 20) || null,
    path_pattern: sanitizeText(row?.path_pattern, 180) || null,
    status: Number.isInteger(row?.status) ? row.status : null,
    ok: Boolean(row?.ok),
    duration_ms: Number(row?.duration_ms || 0),
    error_code: sanitizeText(row?.error_code, 100) || null,
    error: sanitizeText(row?.error, 200) || null,
  }));
}

function markdown(report) {
  const lines = [
    '# Nuvio client lab',
    '',
    `Fixture: **${sanitizeText(report.fixture.title || report.fixture.tmdbId, 120)}** (${report.fixture.mediaType}, TMDb ${report.fixture.tmdbId})`,
    '',
    '## 10 total / 3 VF coverage',
    '',
    '| Metric | Verified | Rule | Met |',
    '|---|---:|---:|---|',
    `| Total providers | ${report.policy.verified_total} | target ${report.policy.target_total} | ${report.policy.total_target_met ? 'yes' : 'no'} |`,
    `| VF providers | ${report.policy.verified_vf} | minimum ${report.policy.minimum_vf} | ${report.policy.vf_minimum_met ? 'yes' : 'no'} |`,
    `| Explicit work identity | ${report.policy.identity_verified_total} | diagnostic only | n/a |`,
    '',
    `Coverage status: **${report.policy.status}**. Both thresholds are advisory objectives; a shortfall never invalidates the work or the lab run.`,
    '',
    `A provider is counted only when it is ${report.policy.qualification}.`,
    '',
    '| Provider | VF | Counted | Client | Identity | Runtime streams | Playable probes | Verdict |',
    '|---|---:|---:|---:|---|---:|---:|---|',
  ];
  for (const provider of report.providers) {
    const counted = report.policy.qualified_provider_ids.includes(provider.id);
    for (const clientName of report.clients) {
      const row = provider.clients[clientName];
      lines.push(`| ${provider.id} | ${provider.is_vf ? 'yes' : 'no'} | ${counted ? 'yes' : 'no'} | ${clientName} | ${row.identity_status} | ${row.runtime_stream_count} | ${row.playable_probe_count}/${row.probes.length} | **${row.verdict}** |`);
    }
  }
  lines.push('', '## Client contracts', '');
  for (const clientName of report.clients) {
    const c = report.client_contracts[clientName];
    lines.push(`- ${clientName}: ${c.ok ? 'OK' : 'DRIFT'}${c.head ? ` @ ${c.head.slice(0, 12)}` : ''}`);
  }
  lines.push(`- Stream probe concurrency: ${report.probe_concurrency}`);
  lines.push('', '> Stream URLs and header values are intentionally not written to the report; only hosts, URL fingerprints, status codes and media proof are retained.');
  return `${lines.join('\n')}\n`;
}

async function runLab(root, config, options = {}) {
  const manifestPath = path.resolve(root, config.manifest || 'manifest.json');
  const manifest = readJson(manifestPath);
  const registryPath = config.registry ? path.resolve(root, config.registry) : null;
  const registry = registryPath ? readJson(registryPath) : null;
  const stageRoot = path.resolve(root, config.stage || 'staging');
  const inputMediaType = String(config.fixture?.mediaType || config.mediaType || 'movie');
  const inputCategory = config.fixture?.category || config.category || null;
  const fixtureMetadata = config.fixture?.tmdbMetadata || config.fixture?.tmdb_metadata || config.fixture?.metadata || config.tmdbMetadata || {};
  const fixture = {
    tmdbId: String(config.fixture?.tmdbId || config.tmdbId || ''),
    mediaType: canonicalFixtureMediaType(inputMediaType, inputCategory, fixtureMetadata),
    nuvioInputMediaType: inputMediaType,
    title: config.fixture?.title || config.title || null,
    year: config.fixture?.year ?? config.year ?? null,
    label: config.fixture?.label || null,
    category: canonicalFixtureMediaType(inputMediaType, inputCategory, fixtureMetadata),
    season: config.fixture?.season ?? config.season ?? null,
    episode: config.fixture?.episode ?? config.episode ?? null,
    expectedDurationMinutes: config.fixture?.expectedDurationMinutes ?? config.expectedDurationMinutes ?? null,
  };
  if (!fixture.tmdbId) throw new Error('fixture.tmdbId is required');

  const providerIds = normalizeProviderIds(config.providers || config.provider_ids || config.provider_id);
  if (!providerIds.length) throw new Error('at least one provider id is required');
  const clients = normalizeProviderIds(config.clients || ['tv', 'desktop', 'mobile']);
  for (const clientName of clients) if (!CLIENTS[clientName]) throw new Error(`unknown client profile: ${clientName}`);

  const clientsRoot = path.resolve(root, options.clientsRoot || config.clients_root || '.nuvio-client-lab/clients');
  const clientContracts = {};
  for (const clientName of clients) {
    const verification = verifyRuntimeContract(clientName, clientsRoot);
    clientContracts[clientName] = { ...verification, head: clientHead(clientName, clientsRoot) };
  }
  if ((options.requireClientSources || config.require_client_sources) && Object.values(clientContracts).some((row) => !row.ok)) {
    const failed = Object.entries(clientContracts).filter(([, row]) => !row.ok).map(([name]) => name).join(', ');
    throw new Error(`Nuvio client runtime contract verification failed: ${failed}`);
  }

  const runtimeGroups = executionGroups(clients);
  const vfManifestPath = path.resolve(root, config.vf_manifest || 'vf/manifest.json');
  const vfProviderIds = fs.existsSync(vfManifestPath)
    ? new Set((readJson(vfManifestPath).scrapers || [])
      .filter((row) => row.enabled !== false)
      .map((row) => normalizeProviderId(row.id || row.name)))
    : new Set();
  const providers = await mapLimit(providerIds, config.provider_concurrency || 4, async (providerId) => {
    const stagedRow = registry ? resolveProviderCandidate(registry, providerId) : null;
    const manifestRow = stagedRow ? (stagedRow.metadata || {}) : resolveProvider(manifest, providerId);
    const providerPath = stagedRow
      ? path.resolve(stageRoot, stagedRow.local_path)
      : path.resolve(root, manifestRow.filename);
    const displayFilename = stagedRow ? stagedRow.local_path : manifestRow.filename;
    if (!fs.existsSync(providerPath)) throw new Error(`provider file missing: ${displayFilename}`);
    const providerRecord = {
      id: String(stagedRow?.canonical_id || manifestRow.id || providerId),
      name: String(manifestRow.name || manifestRow.id || stagedRow?.canonical_id || providerId),
      filename: displayFilename,
      source: stagedRow?.source || 'published-manifest',
      sandbox_candidate: Boolean(stagedRow),
      manifest_enabled: stagedRow ? manifestRow.enabled !== false : manifestRow.enabled !== false,
      is_vf: vfProviderIds.has(normalizeProviderId(stagedRow?.canonical_id || manifestRow.id || manifestRow.name || providerId)),
      source_sha256: sha256(fs.readFileSync(providerPath)),
      runtime_groups: {},
      clients: {},
    };

    for (const group of runtimeGroups) {
      const context = buildWorkerContext(group.runtimeGroup, fixture, config);
      const timeoutMs = Number(config.provider_timeout_ms || DEFAULT_TIMEOUT_MS);
      let worker = await runProviderWorker(root, providerPath, fixture, context, timeoutMs);
      const workerAttempts = [{
        attempt: 'primary',
        exit_code: worker.code ?? null,
        signal: worker.signal ?? null,
        timed_out: Boolean(worker.result?.timed_out),
      }];
      if (worker.result?.timed_out && config.retry_provider_timeouts !== false) {
        const retryContext = {
          ...context,
          maxSettingsProfiles: 1,
          clientRuntimeLab: {
            ...context.clientRuntimeLab,
            attempt: 'timeout-retry',
          },
        };
        worker = await runProviderWorker(
          root,
          providerPath,
          fixture,
          retryContext,
          Number(config.retry_provider_timeout_ms || timeoutMs),
        );
        workerAttempts.push({
          attempt: 'timeout-retry',
          exit_code: worker.code ?? null,
          signal: worker.signal ?? null,
          timed_out: Boolean(worker.result?.timed_out),
        });
      }
      const runtime = worker.result || {};
      const probes = await probeStreams(root, runtime.streams || [], fixture, config);
      providerRecord.runtime_groups[group.runtimeGroup] = {
        ok: Boolean(runtime.ok),
        timed_out: Boolean(runtime.timed_out),
        error_code: sanitizeText(runtime.error_code, 120) || null,
        worker_exit_code: worker.code ?? null,
        worker_signal: worker.signal ?? null,
        worker_attempts: workerAttempts,
        duration_ms: Number(runtime.duration_ms || 0),
        stream_count: Number(runtime.stream_count || 0),
        provider_server_accessible: Boolean(runtime.provider_server_accessible),
        provider_server_successful_response: Boolean(runtime.provider_server_successful_response),
        provider_server_hosts: Array.isArray(runtime.provider_server_hosts) ? runtime.provider_server_hosts : [],
        provider_server_http_statuses: Array.isArray(runtime.provider_server_http_statuses) ? runtime.provider_server_http_statuses : [],
        network_observations: summarizeNetwork(runtime.network_observations),
        error: sanitizeText(runtime.error, 500) || null,
        stderr: worker.stderr,
        probes,
      };
      for (const clientName of group.clients) {
        providerRecord.clients[clientName] = {
          runtime_group: group.runtimeGroup,
          runtime_ok: Boolean(runtime.ok),
          runtime_stream_count: Number(runtime.stream_count || 0),
          probed_stream_count: probes.length,
          probe_coverage_complete: probes.length >= Number(runtime.stream_count || 0),
          playable_probe_count: probes.filter((row) => row.playable).length,
          unplayable_probe_count: probes.filter((row) => !row.playable && !row.inconclusive).length,
          inconclusive_probe_count: probes.filter((row) => row.inconclusive).length,
          identity_match_count: probes.filter((row) => row.playable && row.identity?.status === 'match').length,
          identity_contradiction_count: probes.filter((row) => row.transport_playable && row.identity?.status === 'contradiction').length,
          identity_status: probes.some((row) => row.transport_playable && row.identity?.status === 'contradiction')
            ? 'contradiction'
            : (probes.some((row) => row.playable && row.identity?.status === 'match') ? 'verified' : 'unknown'),
          verdict: classify(runtime, probes),
          probes,
        };
      }
    }
    return providerRecord;
  });

  const policy = summarizePolicy(providers, clients, config);

  return {
    schema_version: 2,
    generated_at: new Date().toISOString(),
    host: { platform: os.platform(), node: process.version },
    fixture,
    clients,
    probe_concurrency: probeConcurrencyFor(config),
    client_contracts: clientContracts,
    policy,
    providers,
  };
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const root = path.resolve(args.root || process.cwd());
  let config;
  if (args.config) config = readJson(path.resolve(root, args.config));
  else {
    config = {
      providers: args.providers || args.provider_id,
      registry: args.registry,
      stage: args.stage,
      fixture: {
        tmdbId: args.tmdb_id,
        mediaType: args.media_type || 'movie',
        title: args.title || null,
        year: args.year ? Number(args.year) : null,
        season: args.season ? Number(args.season) : null,
        episode: args.episode ? Number(args.episode) : null,
      },
      clients: args.clients ? normalizeProviderIds(args.clients) : ['tv', 'desktop', 'mobile'],
      max_streams_per_runtime: args.max_streams ? Number(args.max_streams) : undefined,
      stream_sampling: args.stream_sampling || 'head',
      probe_concurrency: args.probe_concurrency ? Number(args.probe_concurrency) : undefined,
      probe_all_streams: Boolean(args.all_streams),
      all_streams_safety_cap: args.stream_safety_cap ? Number(args.stream_safety_cap) : undefined,
      playback_timeout_ms: args.playback_timeout_ms ? Number(args.playback_timeout_ms) : undefined,
    };
  }
  const report = await runLab(root, config, {
    clientsRoot: args.clients_root,
    requireClientSources: Boolean(args.require_client_sources),
  });
  const outPath = path.resolve(root, args.out || config.out || '.nuvio-client-lab/report.json');
  const mdPath = path.resolve(root, args.markdown || config.markdown || '.nuvio-client-lab/report.md');
  fs.mkdirSync(path.dirname(outPath), { recursive: true });
  fs.mkdirSync(path.dirname(mdPath), { recursive: true });
  fs.writeFileSync(outPath, `${JSON.stringify(report, null, 2)}\n`);
  fs.writeFileSync(mdPath, markdown(report));
  process.stdout.write(markdown(report));
  if (!report.policy.safety_blocking_pass || (config.enforce_policy && !report.policy.coverage_blocking_pass)) process.exitCode = 2;
}

module.exports = {
  CLIENTS,
  WINDOWS_UA,
  MACOS_UA,
  boundedTail,
  buildWorkerContext,
  classify,
  executionGroups,
  mapLimit,
  maxStreamsForProbe,
  markdown,
  normalizeProviderIds,
  parseArgs,
  parseWorkerOutput,
  probeConcurrencyFor,
  probeStreams,
  resolveProvider,
  selectStreamsForProbe,
  safeHost,
  sanitizeText,
  streamFingerprint,
  streamIdentity,
  episodicIdentityRequired,
  summarizePolicy,
  summarizeStream,
  tailText,
  verifyRuntimeContract,
  runLab,
};

if (require.main === module) {
  main().catch((error) => {
    process.stderr.write(`nuvio client lab failed: ${sanitizeText(error?.stack || error?.message || error, 2000)}\n`);
    process.exitCode = 1;
  });
}
