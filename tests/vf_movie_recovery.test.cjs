#!/usr/bin/env node
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const manifest = require('../manifest.json');
const vfManifest = require('../vf/manifest.json');
const overrides = require('../provider-overrides.json');

const targets = ['streamzo', 'frenchstream'];
const fixtures = [
  { id: '157336', title: 'Interstellar', year: 2014, slug: 'interstellar' },
  { id: '447365', title: 'Les Gardiens de la Galaxie : Volume 3', year: 2023, slug: 'les-gardiens-de-la-galaxie-volume-3' },
];
const entries = Object.fromEntries(
  [...manifest.scrapers, ...vfManifest.scrapers].map((row) => [
    String(row.id).toLowerCase(),
    { ...row, filename: String(row.filename || '').replace(/^\.\.\//, '') },
  ]),
);
const externalPlayer = 'https://player.example/embed/movie';
const provenHls = 'https://media.example/hls/fixture/master.m3u8';
const tvFixture = { id: '94605', title: 'Arcane', year: 2021, slug: 'arcane', season: 1, episode: 1 };
const fetchTrace = [];
let frenchstreamTag = null;

function configuredSite(id, fallback) {
  const patch = overrides?.provider_patches?.[id] || {};
  const raw = patch.official_site || fallback;
  try { return new URL(raw); } catch { return new URL(fallback); }
}
const streamzoHost = configuredSite('streamzo', 'https://streamzo.fr').hostname;
const catalogueHosts = new Set([
  configuredSite('frenchstream', 'https://fs11.site').hostname,
]);

function fixtureForId(id) {
  if (String(id) === tvFixture.id) return tvFixture;
  return fixtures.find((row) => row.id === String(id)) || fixtures[0];
}
function metadataFor(id) {
  const fixture = fixtureForId(id);
  return {
    id: Number(fixture.id), title: fixture.title, name: fixture.title,
    original_title: fixture.title, original_name: fixture.title,
    release_date: `${fixture.year}-05-01`, first_air_date: `${fixture.year}-05-01`,
    original_language: 'en', genres: [{ id: 18, name: 'Drama' }], keywords: { keywords: [] },
  };
}
function tmdbResponse(url) {
  const parsed = new URL(url);
  const id = parsed.pathname.split('/').filter(Boolean).at(-1);
  return new Response(JSON.stringify(metadataFor(id)), { status: 200, headers: { 'content-type': 'application/json' } });
}
function fixtureForUrl(url) {
  const decoded = decodeURIComponent(url.toString()).toLowerCase();
  if (decoded.includes(tvFixture.slug) || decoded.includes(tvFixture.title.toLowerCase())) return tvFixture;
  return fixtures.find((row) => decoded.includes(row.slug) || decoded.includes(row.title.toLowerCase())) || fixtures[0];
}
function detailPage(fixture) {
  if (fixture.id === tvFixture.id) {
    return `<!doctype html><h1>${fixture.title}</h1><button class="sd-ep" data-season="1" data-ep="1" data-lang="vf" data-src="${externalPlayer}/tv/${fixture.id}/1/1"></button>`;
  }
  return `<!doctype html><h1>${fixture.title}</h1><div id="player-facade" data-embed="${externalPlayer}/${fixture.id}"></div>`;
}
function hlsBody() {
  return '#EXTM3U\n#EXT-X-VERSION:3\n#EXT-X-TARGETDURATION:10\n' +
    Array.from({ length: 7 }, (_, index) => `#EXTINF:10.0,\nsegment-${index + 1}.ts\n`).join('') +
    '#EXT-X-ENDLIST\n';
}
function jsonResponse(value) {
  return new Response(JSON.stringify(value), { status: 200, headers: { 'content-type': 'application/json' } });
}
function htmlResponse(value) {
  return new Response(value, { status: 200, headers: { 'content-type': 'text/html; charset=utf-8' } });
}

async function fixtureFetch(input) {
  const raw = typeof input === 'string' ? input : input.url;
  fetchTrace.push(raw);
  const url = new URL(raw);
  if (url.hostname === 'api.themoviedb.org') return tmdbResponse(raw);
  if (url.hostname === 'www.themoviedb.org' && (url.pathname.startsWith('/tv/') || url.pathname.startsWith('/movie/'))) {
    const id = url.pathname.split('/').filter(Boolean).at(-1);
    const fixture = fixtureForId(id);
    const namespace = url.pathname.startsWith('/movie/') ? 'movie' : 'tv';
    const genre = fixture.id === tvFixture.id ? "<a href='/genre/16-animation'>Animation</a>" : "<a href='/genre/18-drama'>Drama</a>";
    const html = `<html><head><title>${fixture.title} (${fixture.year}) — The Movie Database (TMDB)</title></head><body>${genre}<div>Original Language English</div><script type="application/ld+json">{"datePublished":"${fixture.year}-05-01","@type":"${namespace === 'movie' ? 'Movie' : 'TVSeries'}"}</script></body></html>`;
    return new Response(html, { status: 200, headers: { 'content-type': 'text/html', 'cache-control': 'public, max-age=3600' } });
  }
  if (url.hostname === 'media.example' && url.pathname === '/hls/fixture/master.m3u8') {
    return new Response(hlsBody(), { status: 200, headers: { 'content-type': 'application/vnd.apple.mpegurl' } });
  }
  if (['player.example'].includes(url.hostname)) {
    return htmlResponse(`<html><script>const file=${JSON.stringify(provenHls)};</script></html>`);
  }
  if (url.hostname === 'api.moviez.ac') {
    if (url.pathname === '/api/v2/stream') return jsonResponse({ hls: provenHls });
    return htmlResponse('<html><script>window.P2 = {"t":"fixture-token"};</script></html>');
  }
  if (url.hostname === streamzoHost) {
    if (url.pathname === '/api/web/suggest') {
      const fixture = fixtureForUrl(url);
      const isSeries = fixture.id === tvFixture.id;
      return jsonResponse({
        suggestions: [{
          title: fixture.title,
          href: isSeries ? `/series/${fixture.slug}` : `/${fixture.slug}`,
          content_type: isSeries ? 'series' : 'movie',
          year: fixture.year,
          resolution: '1080p',
        }],
      });
    }
    const fixture = fixtureForUrl(url);
    return htmlResponse(detailPage(fixture));
  }
  if (catalogueHosts.has(url.hostname)) {
    if (url.pathname === '/index.php' && url.searchParams.get('do') === 'xfsearch') {
      frenchstreamTag = url.searchParams.get('xf') || '';
      return htmlResponse(`<div class="short"><a href="/index.php?newsid=123">${fixtureForUrl(url).title}</a></div>`);
    }
    if (url.pathname === '/engine/ajax/film_api.php') {
      return jsonResponse({
        meta: { tagz: frenchstreamTag || '' },
        players: { mov: 'https://api.moviez.ac/player/movie' },
      });
    }
    if (url.pathname === '/engine/ajax/get_seasons.php') {
      frenchstreamTag = url.searchParams.get('serie_tag') || '';
      return jsonResponse([{ id: '77', title: 'Saison 1' }]);
    }
    if (url.pathname.startsWith('/data/eps_')) {
      return jsonResponse({ vf: { '1': { mov: 'https://api.moviez.ac/player/tv' } } });
    }
    return htmlResponse(detailPage(fixtureForUrl(url)));
  }
  return new Response('not found', { status: 404, headers: { 'content-type': 'text/plain' } });
}

function resetProviderGlobal() {
  // Official Nuvio runtimes isolate provider execution contexts. This Node
  // regression harness must do the same so provider-local fetch wrappers never
  // leak between providers.
  frenchstreamTag = null;
  global.fetch = fixtureFetch;
  globalThis.TMDB_API_KEY = '0123456789abcdef0123456789abcdef';
  try { delete global.getStreams; } catch {}
  for (const key of Object.keys(globalThis)) {
    if (/^__nuvio/i.test(key)) {
      try { delete globalThis[key]; } catch {}
    }
  }
  globalThis.__nuvioCoreGetTmdbDataV1 = async ({ tmdbId }) => ({ metadata: metadataFor(tmdbId) });
}

function assertSafeRows(id, fixtureId, rows, kind) {
  const trace = JSON.stringify(fetchTrace.slice(-24));
  assert(Array.isArray(rows) && rows.length > 0, `${id}/${fixtureId}: ${kind} recovery produced no player; fetchTrace=${trace}`);
  assert(rows.every((row) => typeof row.url === 'string' && /^https?:\/\//.test(row.url)), `${id}/${fixtureId}: invalid ${kind} player URL; fetchTrace=${trace}`);
  assert(rows.every((row) => !/fstream\.top/i.test(row.url)), `${id}/${fixtureId}: known fake short player escaped filtering; fetchTrace=${trace}`);
  assert(rows.every((row) => !/\/troll\/master\.m3u8(?:[?#]|$)/i.test(row.url)), `${id}/${fixtureId}: known troll fallback escaped filtering; fetchTrace=${trace}`);
  assert(rows.every((row) => !/(?:^|\.)(?:snap\.com|snapchat\.com|ctfassets\.net|sc-cdn\.net)$/i.test(new URL(row.url).hostname)), `${id}/${fixtureId}: unrelated advertising media escaped filtering; fetchTrace=${trace}`);
}

(async () => {
  for (const id of targets) {
    const entry = entries[id];
    assert(entry, `missing manifest entry: ${id}`);
    const patch = overrides?.provider_patches?.[id] || {};
    const configuredQuarantine = patch.capability === 'quarantined' && patch?.manifest_overrides?.enabled === false;
    const legacyPublicationQuarantine = entry.enabled === false && /--nuvio-audit-quarantine--/.test(String(entry.filename || ''));
    const quarantined = configuredQuarantine || legacyPublicationQuarantine;
    const providerPath = path.resolve(__dirname, '..', entry.filename);
    const providerSource = fs.readFileSync(providerPath, 'utf8');
    assert(providerSource.includes('NIAKVIO_PROVIDER_BASE_OWNED_V3'), `${id}: expected current Provider v3 bundle`);
    resetProviderGlobal();
    delete require.cache[require.resolve(providerPath)];
    const provider = require(providerPath);
    for (const fixture of fixtures) {
      fetchTrace.length = 0;
      const rows = await provider.getStreams(fixture.id, 'movie', null, null, {});
      if (quarantined) {
        assert.deepEqual(rows, [], `${id}/${fixture.id}: quarantined movie provider returned content`);
        continue;
      }
      assertSafeRows(id, fixture.id, rows, 'movie');
    }
    fetchTrace.length = 0;
    const tvRows = await provider.getStreams(tvFixture.id, 'tv', tvFixture.season, tvFixture.episode, {});
    if (quarantined) {
      assert.deepEqual(tvRows, [], `${id}/${tvFixture.id}: quarantined TV provider returned content`);
      continue;
    }
    assertSafeRows(id, tvFixture.id, tvRows, 'TV');
  }
  resetProviderGlobal();
  console.log('VF catalogue recovery tests passed for active streamzo and frenchstream runtimes with isolated provider runtimes and content-proven HLS');
})().catch((error) => { console.error(error); process.exit(1); });
