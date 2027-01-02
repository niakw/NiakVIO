#!/usr/bin/env node
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const ROOT = path.resolve(__dirname, '..');
const WORKER = path.join(ROOT, 'scripts', 'provider_worker.cjs');
const fixture = { tmdbId: '157336', mediaType: 'movie', title: 'Interstellar', year: 2014, category: 'movie' };
const context = {
  locale: 'fr-FR', languages: ['fr-FR', 'fr'], platform: 'android', maxSettingsProfiles: 2,
  networkLimits: { maxFetches: 4, maxRedirects: 2, maxResponseBytes: 65536, maxTotalResponseBytes: 131072, maxDistinctHosts: 4 },
};

function execute(source, extraEnv = {}, extraContext = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'nuvio-worker-invoke-'));
  const provider = path.join(dir, 'provider.js');
  fs.writeFileSync(provider, source);
  const run = spawnSync(process.execPath, [WORKER, provider, JSON.stringify(fixture), JSON.stringify({ ...context, ...extraContext })], {
    cwd: ROOT, encoding: 'utf8', timeout: 15000,
    env: { PATH: process.env.PATH || '', HOME: process.env.HOME || '', ...extraEnv },
  });
  fs.rmSync(dir, { recursive: true, force: true });
  const markers = String(run.stdout || '').split(/\r?\n/).filter((line) => line.startsWith('NUVIO_HEALTH_RESULT='));
  assert.ok(markers.length, `missing worker result: ${run.stderr}`);
  return JSON.parse(markers.at(-1).slice('NUVIO_HEALTH_RESULT='.length));
}

const positional = execute(`module.exports={getStreams:async function(id,type){if(typeof id!=='string')throw new Error('bad positional id');return [];}};`);
assert.equal(positional.ok, true);
assert.equal(positional.invocation_diagnostics.length, 2);
assert.equal(positional.invocation_diagnostics[0].name, 'positional_with_settings');
assert.equal(positional.invocation_diagnostics[0].result, 'empty');
assert.equal(positional.invocation_diagnostics[1].name, 'object');
assert.ok(!JSON.stringify(positional).includes('[object Object]'));

const objectMode = execute(`module.exports={getStreams:async function({tmdbId,mediaType}){if(tmdbId!=='157336'||mediaType!=='movie')throw new Error('bad object input');return [];}};`);
assert.equal(objectMode.ok, true);
assert.equal(objectMode.invocation_diagnostics.length, 2);
assert.equal(objectMode.invocation_diagnostics[0].name, 'object');
assert.equal(objectMode.invocation_diagnostics[0].result, 'empty');
assert.equal(objectMode.invocation_diagnostics[1].name, 'positional_with_settings');

const wrappedObject = execute(`
const native=async function(arg){
  if(!arg || typeof arg!=='object') return [];
  if(arg.tmdbId!=='157336'||arg.mediaType!=='movie') return [];
  return [{url:'https://media.invalid/video.mp4',name:'wrapped-object'}];
};
module.exports={getStreams:async function(){return native.apply(this,arguments);}};
`);
assert.equal(wrappedObject.ok, true);
assert.equal(wrappedObject.stream_count, 1);
assert.equal(wrappedObject.invocation_diagnostics.length, 2);
assert.equal(wrappedObject.invocation_diagnostics[0].name, 'positional_with_settings');
assert.equal(wrappedObject.invocation_diagnostics[0].result, 'empty');
assert.equal(wrappedObject.invocation_diagnostics[0].provider_observations, 0);
assert.equal(wrappedObject.invocation_diagnostics[1].name, 'object');
assert.equal(wrappedObject.invocation_diagnostics[1].result, 'streams');


const tmdbBootstrap = execute(`
const capturedKey = globalThis.TMDB_API_KEY;
const capturedToken = globalThis.TMDB_ACCESS_TOKEN;
const envWasHiddenAtInit = !process.env.NIAKVIO_TMDB_BOOTSTRAP_KEY
  && !process.env.NIAKVIO_TMDB_BOOTSTRAP_TOKEN
  && !process.env.TMDB_API_KEY
  && !process.env.TMDB_ACCESS_TOKEN;
module.exports={
  getStreams:async function(){
    if(capturedKey!=='bootstrap-key') throw new Error('Core did not capture TMDB key at module init');
    if(capturedToken!=='bootstrap-token') throw new Error('Core did not capture TMDB token at module init');
    if(!envWasHiddenAtInit) throw new Error('TMDB bootstrap leaked through process.env during provider init');
    if(globalThis.TMDB_API_KEY||globalThis.TMDB_ACCESS_TOKEN) throw new Error('TMDB global leaked into getStreams');
    if(process.env.NIAKVIO_TMDB_BOOTSTRAP_KEY||process.env.NIAKVIO_TMDB_BOOTSTRAP_TOKEN) throw new Error('bootstrap env leaked into getStreams');
    return [];
  }
};
`, {
  NIAKVIO_TMDB_BOOTSTRAP_KEY: 'bootstrap-key',
  NIAKVIO_TMDB_BOOTSTRAP_TOKEN: 'bootstrap-token',
});
assert.equal(tmdbBootstrap.ok, true);
assert.equal(tmdbBootstrap.invocation_diagnostics[0].result, 'empty');
assert.ok(!JSON.stringify(tmdbBootstrap).includes('bootstrap-key'));
assert.ok(!JSON.stringify(tmdbBootstrap).includes('bootstrap-token'));

// Canonical fixture metadata must hydrate Core's closure-local TMDB cache in
// place. This synthetic Core mirrors the real ownership boundary: the cache is
// captured at module load, Core clears __nuvioMediaContext before getStreams,
// and only hasTmdbMetadata()-shaped entries are accepted.
const hydrated = execute(`
const mediaCache = Object.create(null);
globalThis.__nuvioTmdbMetadataCacheV1 = mediaCache;
function hasTmdbMetadata(m) {
  return !!m && (Array.isArray(m.genres) || Array.isArray(m.genre_ids)
    || Array.isArray(m.genreIds) || !!m.original_language
    || (Array.isArray(m.keywords) && m.keywords.length > 0) || !!m.keywords);
}
module.exports = {
  getStreams: async function(id, type) {
    delete globalThis.__nuvioMediaContext;
    const row = mediaCache[type + ':' + String(id)];
    const md = row && row.state === 'ok' ? row.metadata : null;
    if (!hasTmdbMetadata(md)) return [];
    if (String(id) !== '157336' || type !== 'movie') return [];
    if (md.title !== 'Interstellar' || md.release_date !== '2014-01-01'
        || md.first_air_date !== '2014-01-01' || md.genres.length !== 0) return [];
    if (md.original_language || !Array.isArray(md.keywords)) return [];
    return [{ url: 'https://media.invalid/hydrated.mp4', name: md.title, language: 'und' }];
  },
};
`, {}, { fixtureMetadata: fixture, maxSettingsProfiles: 1 });
assert.equal(hydrated.ok, true);
assert.equal(hydrated.stream_count, 1);
assert.equal(hydrated.environment_context.tmdb_fixture_cache_seeded, true);
assert.equal(hydrated.invocation_diagnostics.length, 1);
assert.equal(hydrated.invocation_diagnostics[0].name, 'positional_with_settings');
assert.equal(hydrated.invocation_diagnostics[0].result, 'streams');

const broken = execute(`module.exports={getStreams:async function(id,type){const e=new Error('provider exploded');e.code='SAMPLE_RUNTIME';throw e;}};`);
assert.equal(broken.ok, false);
assert.equal(broken.error_details.name, 'ProviderRuntimeError');
assert.equal(broken.error_details.code, 'NUVIO_ALL_SETTINGS_PROFILES_FAILED');
assert.ok(Array.isArray(broken.settings_diagnostics));
assert.ok(broken.settings_diagnostics[0].error.message.includes('provider exploded'));

console.log('provider worker invocation tests passed');
