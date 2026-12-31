#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const {
  WINDOWS_UA,
  MACOS_UA,
  boundedTail,
  buildWorkerContext,
  classify,
  executionGroups,
  mapLimit,
  maxStreamsForProbe,
  parseWorkerOutput,
  probeConcurrencyFor,
  probeStreams,
  resolveProvider,
  selectStreamsForProbe,
  summarizeStream,
  summarizePolicy,
  streamIdentity,
  tailText,
  verifyRuntimeContract,
} = require('../scripts/nuvio_client_lab.cjs');
const { explicitYears, releaseIdentityGuard } = require('../scripts/native_fixture_identity_guard.cjs');

const repositoryRoot = path.resolve(__dirname, '..');
const packageJson = JSON.parse(fs.readFileSync(path.join(repositoryRoot, 'package.json'), 'utf8'));
const labTrigger = JSON.parse(fs.readFileSync(path.join(repositoryRoot, '.github/triggers/nuvio-client-lab.json'), 'utf8'));
const healthConfig = JSON.parse(fs.readFileSync(path.join(repositoryRoot, 'health-config.json'), 'utf8'));
assert.equal(healthConfig.execution_context.default_user_agent, WINDOWS_UA);
assert.equal(healthConfig.execution_context.inject_accept_language, false);
const npmTestLifecycle = `${packageJson.scripts.pretest || ''} ${packageJson.scripts.test || ''}`;
assert.match(npmTestLifecycle, /node tests\/nuvio_client_lab\.test\.cjs/);
assert.match(packageJson.scripts.posttest || '', /python3 scripts\/validate_release_integrity\.py/);
assert.equal(fs.existsSync(path.join(repositoryRoot, '.github/workflows/nuvio-client-lab.yml')), false, 'mutable-client transport workflow is retired; official native readers own CI evidence');
assert.equal(labTrigger.policy.blocking, false);
assert.equal(labTrigger.policy.require_identity_match, true);
assert.equal(labTrigger.policy.block_identity_contradictions, true);
assert.ok(labTrigger.fixtures.length >= 12, 'fixture corpus may grow but must retain the established minimum coverage');
assert.equal(new Set(labTrigger.fixtures.map((row) => row.slug)).size, labTrigger.fixtures.length, 'fixture slugs must stay unique');
assert.equal(labTrigger.fixtures.every((row) => Number(row.fixture.expectedDurationMinutes) > 0), true);
assert.ok(labTrigger.native_reader_acceptance.tv_priority_regressions.includes('spartacus-s00e01'));
assert.deepEqual(labTrigger.native_reader_acceptance.mandatory_regression_fixtures, ['spartacus-s00e01']);
assert.equal(labTrigger.probe_all_streams, true);
assert.equal(labTrigger.all_streams_safety_cap, 40);
assert.equal(labTrigger.max_streams_per_runtime, 40);
assert.equal(labTrigger.native_reader_acceptance.exhaustive_declared_matrix.fixed_provider_or_route_counts, false);
assert.equal(labTrigger.native_reader_acceptance.exhaustive_declared_matrix.scope_authority, 'scripts/current_provider_scope.py:projection_active_provider_ids');
const special = labTrigger.fixtures.find((row) => row.slug === 'spartacus-s00e01');
assert.ok(special);
assert.equal(special.fixture.tmdbId, '46296');
assert.equal(special.fixture.season, 0);
assert.equal(special.fixture.episode, 1);
assert.equal(labTrigger.native_reader_acceptance.provider_scope, 'declared-type');
assert.equal(labTrigger.native_reader_acceptance.one_fixture_per_type_per_provider, true);
assert.deepEqual(labTrigger.native_reader_acceptance.fixture_by_type, {
  movie: 'interstellar',
  tv: 'breaking-bad-s01e01',
  anime: 'jujutsu-kaisen-s01e01',
});
const fixturesBySlug = new Map(labTrigger.fixtures.map((row) => [row.slug, row.fixture]));
assert.equal(fixturesBySlug.get('colony-2021').tmdbId, '760873');
assert.equal(fixturesBySlug.get('colony-2021').year, 2021);
assert.deepEqual(fixturesBySlug.get('colony-2021').ambiguousReleaseYears, [2013, 2021]);
assert.equal(fixturesBySlug.get('failure-frame-s01e01').tmdbId, '245285');
assert.equal(fixturesBySlug.get('failure-frame-s01e01').category, 'anime');
assert.equal(fixturesBySlug.get('failure-frame-s01e01').episode, 1);
assert.equal(fixturesBySlug.get('hell-teacher-nube-2025-s01e01').tmdbId, '259544');
assert.equal(fixturesBySlug.get('hell-teacher-nube-2025-s01e01').year, 2025);
assert.deepEqual(fixturesBySlug.get('hell-teacher-nube-2025-s01e01').ambiguousReleaseYears, [1996, 2025]);
assert.equal(fixturesBySlug.get('hell-mode-s01e01').tmdbId, '280049');
assert.equal(fixturesBySlug.get('hell-mode-s01e01').mediaType, 'anime');
assert.equal(fixturesBySlug.get('hell-mode-s01e01').season, 1);
assert.equal(fixturesBySlug.get('hell-mode-s01e01').episode, 1);

const manifest = {
  scrapers: [
    { id: 'FLEMMIX', name: 'Flemmix', filename: 'providers/flemmix.js' },
    { id: 'MOVIX', name: 'Movix', filename: 'providers/movix.js' },
  ],
};
assert.equal(resolveProvider(manifest, 'flemmix').filename, 'providers/flemmix.js');
assert.equal(resolveProvider(manifest, 'Movix').id, 'MOVIX');
assert.throws(() => resolveProvider(manifest, 'missing'), /provider not found/);

assert.deepEqual(executionGroups(['tv', 'desktop', 'mobile']), [
  { runtimeGroup: 'tv', clients: ['tv'] },
  { runtimeGroup: 'compose', clients: ['desktop', 'mobile'] },
]);

const context = buildWorkerContext('tv', { tmdbId: '157336', mediaType: 'movie' }, {});
assert.equal(context.userAgent, WINDOWS_UA);
assert.equal(context.injectAcceptLanguage, false);
assert.equal(context.clientRuntimeLab.invocationContract, 'positional-compatible');
const desktopContext = buildWorkerContext('compose', { tmdbId: '1215638', mediaType: 'movie' }, {});
assert.equal(desktopContext.platform, 'macos');
assert.equal(desktopContext.userAgent, MACOS_UA);

const parsed = parseWorkerOutput('noise\nNUVIO_HEALTH_RESULT={"ok":true,"stream_count":1,"streams":[]}\n');
assert.equal(parsed.ok, true);
assert.equal(parsed.stream_count, 1);
assert.equal(parseWorkerOutput('NUVIO_HEALTH_RESULT={"ok":true}\r\n').ok, true);
assert.equal(tailText('abcdefgh', 'ijkl', 6), 'ghijkl');
const tinyTail = boundedTail(5);
tinyTail.push('abc');
tinyTail.push(Buffer.from('defg'));
assert.equal(tinyTail.text(), 'cdefg');
const longTail = boundedTail(4);
for (let index = 0; index < 200; index += 1) longTail.push('ab');
assert.equal(longTail.text(), 'abab');
const utf8Tail = boundedTail(2);
const utf8Bytes = Buffer.from('é');
utf8Tail.push(utf8Bytes.subarray(0, 1));
utf8Tail.push(utf8Bytes.subarray(1));
assert.equal(utf8Tail.text(), 'é');

const summary = summarizeStream({
  url: 'https://cdn.example/video.m3u8?token=secret',
  title: '1080p',
  headers: { Referer: 'https://example.test/', Authorization: 'secret' },
  subtitles: [{ url: 'https://sub.example/a.vtt' }],
}, 0);
assert.equal(summary.host, 'cdn.example');
assert.equal(summary.stream_id.length, 16);
assert.deepEqual(summary.header_names, ['Authorization', 'Referer']);
assert.equal(JSON.stringify(summary).includes('token=secret'), false);
assert.equal(JSON.stringify(summary).includes('Authorization":"secret'), false);

assert.equal(classify({ ok: false, stream_count: 0 }, []), 'runtime_error');
assert.equal(classify({ ok: false, timed_out: true, stream_count: 0 }, []), 'runtime_timeout');
assert.equal(classify({ ok: true, stream_count: 0 }, []), 'runtime_empty');
assert.equal(classify({ ok: true, stream_count: 1 }, [{ playable: true }]), 'identity_unverified');
assert.equal(classify({ ok: true, stream_count: 1 }, [{ playable: true, identity: { status: 'match' } }]), 'playable');
assert.equal(classify({ ok: true, stream_count: 1 }, [{ playable: true, identity: { status: 'contradiction' } }]), 'wrong_content');
assert.equal(classify({ ok: true, stream_count: 1 }, [{ playable: false, transport_playable: true, identity: { status: 'contradiction', reason: 'fixture_duration_mismatch' } }]), 'wrong_content');
assert.equal(classify({ ok: true, stream_count: 1 }, [{ playable: false, inconclusive: true }]), 'playback_inconclusive');
assert.equal(classify({ ok: true, stream_count: 1 }, [{ playable: false, inconclusive: false }]), 'media_unplayable');

assert.equal(probeConcurrencyFor({}), 1);
assert.equal(probeConcurrencyFor({ probe_concurrency: 1 }), 1);
assert.equal(probeConcurrencyFor({ probe_concurrency: 4 }), 4);
assert.equal(probeConcurrencyFor({ probe_concurrency: 99 }), 8);
assert.equal(probeConcurrencyFor({ probe_concurrency: 'invalid' }), 1);
for (const configFile of ['scripts/run_brain_learning_queue.py', 'scripts/add_provider.py']) {
  const configSource = fs.readFileSync(path.join(repositoryRoot, configFile), 'utf8');
  assert.match(configSource, /"probe_concurrency":\s*4\b/, configFile);
}
assert.equal(maxStreamsForProbe({}), 3);
assert.equal(maxStreamsForProbe({ max_streams_per_runtime: 1 }), 1);
assert.equal(maxStreamsForProbe({ probe_all_streams: true, all_streams_safety_cap: 40 }), 40);
assert.equal(maxStreamsForProbe({ probe_all_streams: true, all_streams_safety_cap: 500 }), 200);
const allTargetStreams = Array.from({ length: 8 }, (_, index) => ({ url: `https://cdn.example/${index}.m3u8` }));
assert.equal(selectStreamsForProbe(allTargetStreams, maxStreamsForProbe({ probe_all_streams: true, all_streams_safety_cap: 40 })).length, 8);

const policyProviders = [
  { id: 'vf-good', manifest_enabled: true, is_vf: true, clients: { tv: { verdict: 'playable', identity_status: 'verified' }, desktop: { verdict: 'playable', identity_status: 'verified' } } },
  { id: 'non-vf-good', manifest_enabled: true, is_vf: false, clients: { tv: { verdict: 'playable', identity_status: 'verified' }, desktop: { verdict: 'playable', identity_status: 'verified' } } },
  { id: 'partial', manifest_enabled: true, is_vf: true, clients: { tv: { verdict: 'playable' }, desktop: { verdict: 'runtime_empty' } } },
  { id: 'disabled', manifest_enabled: false, is_vf: true, clients: { tv: { verdict: 'playable' }, desktop: { verdict: 'playable' } } },
];
const policy = summarizePolicy(policyProviders, ['tv', 'desktop'], { policy: { target_total: 3, minimum_vf: 1 } });
assert.equal(policy.verified_total, 2);
assert.equal(policy.verified_vf, 1);
assert.equal(policy.status, 'vf_met_total_shortfall');
assert.equal(policy.blocking_pass, true);
assert.equal(policy.safety_blocking_pass, true);
assert.deepEqual(policy.qualified_provider_ids, ['vf-good', 'non-vf-good']);
const strictIdentityPolicy = summarizePolicy([
  { id: 'verified', manifest_enabled: true, is_vf: true, clients: { tv: { verdict: 'playable', identity_status: 'verified' } } },
  { id: 'unknown', manifest_enabled: true, is_vf: true, clients: { tv: { verdict: 'playable', identity_status: 'unknown' } } },
], ['tv'], { policy: { target_total: 1, minimum_vf: 1, require_identity_match: true } });
assert.deepEqual(strictIdentityPolicy.qualified_provider_ids, ['verified']);
assert.equal(strictIdentityPolicy.status, 'target_met');
const recentWorkPolicy = summarizePolicy([], ['tv'], { policy: { target_total: 10, minimum_vf: 3 } });
assert.equal(recentWorkPolicy.objective_met, false);
assert.equal(recentWorkPolicy.advisory_only, true);
assert.equal(recentWorkPolicy.blocking_pass, true);

assert.deepEqual(streamIdentity({ title: 'Interstellar - 2014 - 1080p' }, { title: 'Interstellar', mediaType: 'movie' }), { status: 'match', reason: 'expected_title_alias' });
assert.deepEqual(streamIdentity({ title: 'Enola Holmes 2 - 1080p' }, { title: 'Mon ninja et moi 3', aliases: ['Checkered Ninja 3'], mediaType: 'movie' }), { status: 'contradiction', reason: 'strong_title_mismatch' });
assert.deepEqual(streamIdentity({ name: 'TopCartoons', url: 'https://ww.topcartoons.tv/video/Ben-10-Ultimate-Alien-Fame.mp4' }, { title: 'Breaking Bad', mediaType: 'tv', season: 1, episode: 1 }), { status: 'contradiction', reason: 'media_filename_title_mismatch' });
assert.deepEqual(streamIdentity({ name: 'Purstream 1080p Dual Audio - Inconnue', url: 'https://cdn.example/hls2/03/00026/master.m3u8' }, { title: 'Revenant', mediaType: 'tv', season: 1, episode: 1 }), { status: 'unknown', reason: 'insufficient_identity_metadata' });
assert.deepEqual(streamIdentity({ title: 'Purstream 1080p Dual Audio - Inconnue', description: 'Revenant S01E01', url: 'https://cdn.example/hls2/03/00026/master.m3u8' }, { title: 'Revenant', mediaType: 'tv', season: 1, episode: 1 }), { status: 'match', reason: 'season_episode_match' });
assert.deepEqual(streamIdentity({ title: 'Ben 10 Ultimate Alien', description: 'Breaking Bad S01E01', url: 'https://cdn.example/generic/master.m3u8' }, { title: 'Breaking Bad', mediaType: 'tv', season: 1, episode: 1 }), { status: 'contradiction', reason: 'strong_title_mismatch' });
assert.deepEqual(streamIdentity({ name: 'MovieBlast', title: 'MovieBlast - 720P (Telugu)', url: 'https://cdn.example/fp44sc004rev' }, { title: 'Interstellar', mediaType: 'movie' }), { status: 'unknown', reason: 'insufficient_identity_metadata' });
assert.deepEqual(streamIdentity({
  provider: 'meowtv',
  title: 'MeowTV | Tik | Auto | Auto',
  sourceTitle: 'MeowTV | Tik | Auto | Auto',
  sourceName: 'Tik',
  niakvioIdentityAuthority: 'tmdb-direct-route-v1',
  niakvioIdentityTmdbId: '19995',
  niakvioIdentityMediaType: 'movie',
  niakvioIdentitySeason: 0,
  niakvioIdentityEpisode: 0,
  niakvioPresentationOnly: true,
  url: 'https://cdn.example/opaque/master.m3u8',
}, { tmdbId: '19995', title: 'Avatar', year: 2009, mediaType: 'movie' }), { status: 'match', reason: 'provider_tmdb_direct_route' });
assert.deepEqual(streamIdentity({
  provider: 'meowtv',
  title: 'MeowTV | Tik | Auto',
  sourceTitle: 'MeowTV | Tik | Auto',
  niakvioIdentityAuthority: 'tmdb-direct-route-v1',
  niakvioIdentityTmdbId: '105214',
  niakvioIdentityMediaType: 'tv',
  niakvioIdentitySeason: 1,
  niakvioIdentityEpisode: 1,
  niakvioPresentationOnly: true,
  url: 'https://cdn.example/opaque/master.m3u8',
}, { tmdbId: '105214', title: 'Dark Desire', mediaType: 'tv', season: 1, episode: 2 }), { status: 'contradiction', reason: 'provider_tmdb_route_mismatch' });
assert.deepEqual(streamIdentity({
  provider: 'meowtv',
  title: 'MeowTV | Tik | Auto',
  sourceTitle: 'MeowTV | Tik | Auto',
  niakvioIdentityAuthority: 'tmdb-direct-route-v1',
  niakvioIdentityTmdbId: '19995',
  niakvioIdentityMediaType: 'movie',
  niakvioPresentationOnly: true,
  url: 'https://cdn.example/Wrong-Movie-Title.mp4',
}, { tmdbId: '19995', title: 'Avatar', year: 2009, mediaType: 'movie' }), { status: 'contradiction', reason: 'media_filename_title_mismatch' });
assert.deepEqual(streamIdentity({ title: 'S02E04 1080p' }, { title: 'Revenant', mediaType: 'tv', season: 1, episode: 1 }), { status: 'contradiction', reason: 'wrong_season_episode' });
assert.deepEqual(streamIdentity({ title: 'Player - Ep 1 - VF [1080p]', name: 'Anime-Sama (VF)' }, { title: 'Jujutsu Kaisen', mediaType: 'tv', season: 1, episode: 1 }), { status: 'unknown', reason: 'insufficient_identity_metadata' });
assert.deepEqual(streamIdentity({ title: 'S1E1 - Ryomen Sukuna', name: 'ToFlix' }, { title: 'Jujutsu Kaisen', mediaType: 'tv', season: 1, episode: 1 }), { status: 'unknown', reason: 'insufficient_identity_metadata' });
assert.deepEqual(streamIdentity({ title: 'Saison 1 - Vidmoly', name: 'Mugiwara (VOSTFR)' }, { title: 'Mushoku Tensei', mediaType: 'tv', season: 1, episode: 1 }), { status: 'unknown', reason: 'insufficient_identity_metadata' });
assert.deepEqual(streamIdentity({ title: 'Enola Holmes 2 - 1080p' }, { title: 'Mon ninja et moi 3', forbiddenAliases: ['Enola Holmes 2'], mediaType: 'movie' }), { status: 'contradiction', reason: 'forbidden_title_alias' });

// Adjacent episodes commonly have identical duration; S00 is a real season.
const adjacentFixture = {title: 'Example Show', mediaType: 'tv', season: 1, episode: 1};
assert.equal(streamIdentity({title: 'Example Show S03E01'}, {...adjacentFixture, season: 0}).status, 'contradiction');
assert.equal(streamIdentity({title: 'Example Show S01E01', filename: 'Example Show S01E02.mp4'}, adjacentFixture).status, 'contradiction');
assert.equal(streamIdentity({title: 'Example Show S01E01', url: 'https://media.example/S01E02/master.m3u8'}, adjacentFixture).status, 'contradiction');
assert.equal(streamIdentity({title: 'Example Show S01E01', url: 'https://media.example/opaque?season=1&episode=2'}, adjacentFixture).status, 'contradiction');
assert.equal(streamIdentity({title: 'Example Show'}, adjacentFixture).status, 'unknown');
assert.equal(streamIdentity({title: 'Example Show Ep 1'}, adjacentFixture).status, 'unknown');
assert.equal(streamIdentity({title: 'Example Show S00E01'}, {...adjacentFixture, season: 0}).status, 'match');
assert.equal(streamIdentity({title: 'Example Show S01E01'}, adjacentFixture).status, 'match');
assert.equal(streamIdentity({title: 'Example Show S01E01 720x480'}, adjacentFixture).status, 'match');
assert.equal(streamIdentity({title: 'Example Show S01E01', filename: 'Example Show 1x02.mp4'}, adjacentFixture).status, 'contradiction');
assert.equal(streamIdentity({niakvioIdentityAuthority: 'tmdb-direct-route-v1', niakvioIdentityTmdbId: '123', niakvioIdentityMediaType: 'tv', niakvioIdentitySeason: 3, niakvioIdentityEpisode: 1}, {...adjacentFixture, tmdbId: '123', season: 0}).status, 'contradiction');

const sourceCoordinate = {
  provider: 'mugiwarastream',
  title: 'Mugiwara',
  url: 'https://cdn.example/opaque/master.m3u8',
  niakvioIdentityAuthority: 'provider-source-coordinate-v1',
  niakvioIdentitySourceTitle: 'Jujutsu Kaisen',
  niakvioIdentityMediaType: 'anime',
  niakvioIdentitySeason: 1,
  niakvioIdentityEpisode: 1,
  niakvioPresentationOnly: true,
};
const sourceCoordinateFixture = {title: 'Jujutsu Kaisen', mediaType: 'anime', season: 1, episode: 1};
assert.deepEqual(streamIdentity(sourceCoordinate, sourceCoordinateFixture), {status: 'match', reason: 'provider_source_coordinate'});
assert.equal(streamIdentity({...sourceCoordinate, niakvioIdentityEpisode: 2}, sourceCoordinateFixture).reason, 'provider_source_coordinate_mismatch');
assert.equal(streamIdentity({...sourceCoordinate, niakvioIdentitySeason: 2}, sourceCoordinateFixture).reason, 'provider_source_coordinate_mismatch');
assert.equal(streamIdentity({...sourceCoordinate, niakvioIdentityMediaType: 'tv'}, sourceCoordinateFixture).reason, 'provider_source_coordinate_mismatch');
assert.equal(streamIdentity({...sourceCoordinate, niakvioIdentitySourceTitle: 'Chainsaw Man'}, sourceCoordinateFixture).reason, 'provider_source_title_mismatch');
assert.equal(streamIdentity({...sourceCoordinate, niakvioIdentitySourceTitle: ''}, sourceCoordinateFixture).reason, 'provider_source_identity_incomplete');
assert.equal(streamIdentity({...sourceCoordinate, url: 'https://cdn.example/S01E02/master.m3u8'}, sourceCoordinateFixture).reason, 'wrong_season_episode');
assert.deepEqual(
  streamIdentity({...sourceCoordinate, niakvioIdentitySeason: 0}, {...sourceCoordinateFixture, season: 0}),
  {status: 'match', reason: 'provider_source_coordinate'},
);
assert.equal(
  streamIdentity({...sourceCoordinate, niakvioIdentitySourceTitle: 'Jujutsu Kaisen 2'}, sourceCoordinateFixture).reason,
  'provider_source_title_mismatch',
);

// Source-owned API catalogue movie title+year, ID-bound to the stream
// request in ProviderBase, is metadata identity; it is NOT native video
// decoding proof. Generic UI labels or request metadata cannot imitate it.
const sourceMovie = {
  title: 'Purstream | 720p', url: 'https://cdn.example/opaque/master.m3u8',
  niakvioIdentityAuthority: 'provider-source-catalogue-movie-v1',
  niakvioIdentitySourceTitle: 'Oppenheimer',
  niakvioIdentitySourceYear: '2023',
  niakvioIdentitySourceCatalogueBound: true,
  niakvioIdentityMediaType: 'movie',
  niakvioPresentationOnly: true,
};
const sourceMovieFixture = {title:'Oppenheimer',year:2023,mediaType:'movie',tmdbId:'872585'};
assert.deepEqual(streamIdentity(sourceMovie,sourceMovieFixture),
  {status:'match',reason:'provider_source_catalogue_movie'});
for (const patch of [
  {niakvioIdentitySourceTitle:'Barbie'},
  {niakvioIdentitySourceTitle:''},
  {niakvioIdentitySourceYear:'2013'},
  {niakvioIdentitySourceYear:''},
  {niakvioIdentityMediaType:'tv'},
  {niakvioIdentitySourceCatalogueBound:false},
  {niakvioPresentationOnly:false},
]) {
  assert.notEqual(streamIdentity({...sourceMovie,...patch},sourceMovieFixture).status,'match',patch);
}
assert.equal(streamIdentity(sourceMovie,{...sourceMovieFixture,year:0}).status,'unknown');
assert.equal(streamIdentity(sourceMovie,{...sourceMovieFixture,mediaType:'tv',season:1,episode:1}).status,'contradiction');
assert.equal(streamIdentity({...sourceMovie,filename:'Barbie.2023.mkv'},sourceMovieFixture).status,'contradiction');

// Core presentation is not identity authority. Provider-owned source* facts and
// terminal filenames must win over request-derived UI labels/descriptions.
assert.deepEqual(
  streamIdentity({
    name: '🧸 TopCartoons · FileMoon',
    title: '🧸 TopCartoons · FileMoon',
    description: 'The Last of Us S01E01',
    sourceName: '🧸 TopCartoons',
    sourceTitle: '🧸 TopCartoons',
    sourceDescription: '',
    url: 'https://ww.topcartoons.tv/video/Last-of-the-Starmakers.mp4',
  }, { title: 'The Last of Us', mediaType: 'tv', season: 1, episode: 1 }),
  { status: 'contradiction', reason: 'media_filename_title_mismatch' },
);
assert.deepEqual(
  streamIdentity({
    sourceTitle: 'The Last of Us S01E01',
    sourceName: 'TopCartoons',
    title: 'TopCartoons',
    url: 'https://cdn.example/opaque/stream.mp4',
  }, { title: 'The Last of Us', mediaType: 'tv', season: 1, episode: 1 }),
  { status: 'match', reason: 'season_episode_match' },
);
assert.deepEqual(
  streamIdentity({
    name: 'HindMoviez | 480p',
    title: 'The.Colony.AKA.Tides.2021.480p.BluRay.Hindi.English.Esubs.mkv',
    filename: 'The.Colony.AKA.Tides.2021.480p.BluRay.Hindi.English.Esubs.mkv',
    sourceName: 'The.Colony.AKA.Tides.2021.480p.BluRay.Hindi.English.Esubs.mkv',
    provider: 'hindmoviez',
    url: 'https://opaque.example.workers.dev/?file=opaque',
  }, { title: 'The Colony', aliases: ['The Colony', 'Colony', 'Tides'], year: 2021, mediaType: 'movie' }),
  { status: 'match', reason: 'expected_title_alias' },
);
assert.deepEqual(
  streamIdentity({
    name: 'HindMoviez | 1080p',
    title: 'Breaking.Bad.S01E01.1080p.WEB-DL.mkv',
    filename: 'Breaking.Bad.S01E01.1080p.WEB-DL.mkv',
    sourceName: 'Breaking.Bad.S01E01.1080p.WEB-DL.mkv',
    provider: 'hindmoviez',
    url: 'https://opaque.example.workers.dev/?file=opaque',
  }, { title: 'Breaking Bad', mediaType: 'tv', season: 1, episode: 1 }),
  { status: 'match', reason: 'season_episode_match' },
);
assert.deepEqual(
  streamIdentity({
    sourceTitle: 'TopCartoons',
    sourceName: 'TopCartoons',
    description: 'Superman',
    url: 'https://cdn.example/opaque/superman.mp4',
  }, { title: 'Superman', year: 2025, mediaType: 'movie' }),
  { status: 'unknown', reason: 'insufficient_identity_metadata' },
);

// Release/remake collision guard: resolution labels are not years; explicit wrong
// release years are contradictions; same-title rows without a discriminator stay
// unproven so duration alone cannot bless the wrong work.
assert.deepEqual(explicitYears('The Colony 2013 1080p x265'), [2013]);
assert.deepEqual(explicitYears('2160p 1080p HEVC'), []);
const colonyFixture = fixturesBySlug.get('colony-2021');
assert.equal(releaseIdentityGuard({ title: 'The Colony 2013 1080p' }, colonyFixture).reason, 'wrong_release_year');
assert.equal(releaseIdentityGuard({ title: 'The Colony 2021 1080p' }, colonyFixture), null);
assert.equal(releaseIdentityGuard({ title: 'Tides 1080p' }, colonyFixture), null);
const colonyAmbiguous = releaseIdentityGuard({ title: 'The Colony 1080p' }, colonyFixture);
assert.equal(colonyAmbiguous.status, 'unknown');
assert.equal(colonyAmbiguous.reason, 'ambiguous_same_title_release');
assert.equal(colonyAmbiguous.preventDurationPromotion, true);
const nubeFixture = fixturesBySlug.get('hell-teacher-nube-2025-s01e01');
assert.equal(releaseIdentityGuard({ title: 'Hell Teacher Nube 1996 S01E01' }, nubeFixture).reason, 'wrong_release_year');
assert.equal(releaseIdentityGuard({ title: 'Hell Teacher Nube 2025 S01E01' }, nubeFixture), null);
const nubeAmbiguous = releaseIdentityGuard({ title: 'Hell Teacher Nube S01E01 1080p' }, nubeFixture);
assert.equal(nubeAmbiguous.status, 'unknown');
assert.equal(nubeAmbiguous.preventDurationPromotion, true);
assert.equal(releaseIdentityGuard({ title: 'Failure Frame S01E01' }, fixturesBySlug.get('failure-frame-s01e01')), null);

const unsafePolicy = summarizePolicy([
  { id: 'disabled-but-cacheable', manifest_enabled: false, is_vf: false, clients: { tv: { verdict: 'wrong_content', identity_status: 'contradiction', identity_contradiction_count: 1 } } },
], ['tv'], { policy: { target_total: 10, minimum_vf: 3, blocking: false } });
assert.equal(unsafePolicy.coverage_blocking_pass, true);
assert.equal(unsafePolicy.safety_blocking_pass, false);
assert.equal(unsafePolicy.blocking_pass, false);
assert.deepEqual(unsafePolicy.identity_contradiction_provider_ids, ['disabled-but-cacheable']);

(async () => {
  let running = 0;
  let maximum = 0;
  const mapped = await mapLimit([1, 2, 3, 4], 2, async (value) => {
    running += 1;
    maximum = Math.max(maximum, running);
    await new Promise((resolve) => setTimeout(resolve, 5));
    running -= 1;
    return value * 2;
  });
  assert.deepEqual(mapped, [2, 4, 6, 8]);
  assert.equal(maximum, 2);

  const probeModulePath = require.resolve('../scripts/direct_media_probe.cjs');
  const guardModulePath = require.resolve('../scripts/network_guard.cjs');
  const savedProbe = require.cache[probeModulePath];
  const savedGuard = require.cache[guardModulePath];
  try {
    const streamFixture = { title: 'Example Show', mediaType: 'movie' };
    const fixtureStreams = Array.from({ length: 8 }, (_, index) => ({
      url: `https://cdn.example/${index}.mp4`,
      title: `Example Show ${index} 1080p`,
    }));
    require.cache[guardModulePath] = { exports: { guardedFetch: async () => { throw new Error('unused'); } } };
    require.cache[probeModulePath] = { exports: { probeDirectMedia: async () => {
      running += 1;
      maximum = Math.max(maximum, running);
      await new Promise((resolve) => setTimeout(resolve, 15));
      running -= 1;
      return { playable: true, kind: 'mp4', status: 200 };
    } } };

    running = 0;
    maximum = 0;
    const parallelProbes = await probeStreams(repositoryRoot, fixtureStreams.slice(0, 5), streamFixture, {
      probe_concurrency: 3,
      max_streams_per_runtime: 5,
    });
    assert.equal(maximum, 3);
    assert.deepEqual(parallelProbes.map((row) => row.index), [0, 1, 2, 3, 4]);
    assert.deepEqual(parallelProbes.map((row) => row.title), fixtureStreams.slice(0, 5).map((row) => row.title));
    assert.equal(parallelProbes.every((row) => row.transport_playable), true);

    running = 0;
    maximum = 0;
    const defaultProbes = await probeStreams(repositoryRoot, fixtureStreams, streamFixture, {
      max_streams_per_runtime: 8,
      probe_all_streams: true,
      all_streams_safety_cap: 8,
    });
    assert.equal(maximum, 1);
    assert.equal(defaultProbes.length, 8);

    running = 0;
    maximum = 0;
    const sequentialProbes = await probeStreams(repositoryRoot, fixtureStreams.slice(0, 2), streamFixture, {
      probe_concurrency: 1,
      max_streams_per_runtime: 2,
    });
    assert.equal(maximum, 1);
    assert.equal(sequentialProbes.length, 2);
  } finally {
    if (savedProbe) require.cache[probeModulePath] = savedProbe;
    else delete require.cache[probeModulePath];
    if (savedGuard) require.cache[guardModulePath] = savedGuard;
    else delete require.cache[guardModulePath];
  }
})().catch((error) => {
  process.stderr.write(`${error.stack || error}\n`);
  process.exitCode = 1;
});

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'nuvio-lab-test-'));
try {
  const runtimePath = path.join(tmp, 'tv', 'app/src/full/java/com/nuvio/tv/core/plugin/PluginRuntime.kt');
  fs.mkdirSync(path.dirname(runtimePath), { recursive: true });
  fs.writeFileSync(runtimePath, `
    private const val PLUGIN_TIMEOUT_MS = 60_000L
    val ua = "${WINDOWS_UA}"
    function("__native_fetch") { }
    var result = await getStreams(args.tmdbId, args.mediaType, args.season, args.episode)
  `);
  const contract = verifyRuntimeContract('tv', tmp);
  assert.equal(contract.ok, true, JSON.stringify(contract));
} finally {
  fs.rmSync(tmp, { recursive: true, force: true });
}

console.log('nuvio client transport unit tests passed');
