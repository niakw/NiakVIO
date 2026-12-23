#!/usr/bin/env node
'use strict';
// Compile the *actual* ProviderBase crawler from the generator template.
// Test no human-authored provider fixture, and never trust /stream path alone.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const root = path.resolve(__dirname, '..');
const source = fs.readFileSync(path.join(root, 'scripts/provider_base_store.py'), 'utf8');
const start = source.indexOf('function _crawlMediaFileUrl(url) {');
const end = source.indexOf('function _candidateScore(url, meta) {', start);
assert.ok(start > 0 && end > start, 'ProviderBase MIME-aware crawler must be generated');
const sourceCrawler = source.slice(start, end);
assert.match(sourceCrawler, /const documentMime/);
assert.match(sourceCrawler, /const mediaMime/);
assert.match(sourceCrawler, /urls\.filter\(_crawlMediaFileUrl\)/);
assert.match(sourceCrawler, /postUrls\.filter\(_crawlMediaFileUrl\)/);

function createMock(pages, touched) {
  const sandbox = {
    console,
    URL,
    URLSearchParams,
    Date,
    _spv187PrioritizedPlayerRoutes: (rows) => rows,
    _uniq: (rows) => [...new Set(rows)],
    _spv187QueueScore: () => 1,
    _crawlEligible: (url) => /^https?:\/\//.test(url),
    _crawlFollowable: () => false,
    _crawlCanonical: (url) => url,
    _origin: (url) => new URL(url).origin,
    _text: (value) => String(value == null ? '' : value),
    _directMedia: (url) => /\.(?:m3u8|mpd|mp4|mkv|webm)(?:[?#]|$)|\/(?:hls|dash|stream)(?:\/|[?#]|$)/i.test(url),
    _streams: (urls, referer) => urls.map(url => ({url, headers: referer ? { Referer: referer } : {}})),
    _dedupeStreamRows: (rows) => Array.from(new Map(rows.map(row => [row.url, row])).values()),
    _spv26JsonMediaRows: () => [],
    _jsonUrls: () => [],
    _spv26ExplicitMediaRows: () => [],
    _spv186UnpackPackedPlayer: (value) => value,
    _spv241ExplicitPlayerPayloadUrls: () => [],
    _spv21DecodedObfuscatedHls: () => '',
    _spv35VoeDecodedMedia: () => '',
    _spv188PlayerForm: () => null,
    _spv187PlayerRouteVariants: () => [],
    _extractUrls: (html, base) => {
      const out = [];
      const sourcePattern = /(?:src|href)\s*=\s*['"]([^'"]+)['"]/gi;
      for (const match of String(html).matchAll(sourcePattern)) {
        out.push(new URL(match[1], base).toString());
      }
      return out;
    },
    _fetch: async (url) => {
      touched.push(url);
      const page = pages[url];
      if (!page) throw new Error('test mock: unexpected network request');
      return {
        url,
        headers: { get: (name) => name.toLowerCase() === 'content-type' ? page.type : '' },
        text: async () => page.body || '',
        json: async () => JSON.parse(page.body || '{}'),
      };
    },
  };
  vm.createContext(sandbox);
  vm.runInContext(sourceCrawler, sandbox, { timeout: 1000 });
  return sandbox;
}

async function caseRun(name, startUrl, pages, expected, forbidden = []) {
  const touched = [];
  const ctx = createMock(pages, touched);
  const rows = await ctx._crawlDirectMedia([startUrl], 'https://catalogue.example/watch/1', 2);
  const urls = Array.from(rows, row => row.url);
  assert.deepEqual(urls, expected, name + ' emitted incorrect media URLs');
  for (const bad of forbidden) assert.ok(!urls.includes(bad), name + ' emitted a fake media URL');
  assert.ok(touched.includes(startUrl), name + ' did not fetch its source response');
  return urls;
}

(async () => {
  // Before the fix a 200 HTML /stream page was *immediately* emitted as media
  // and its contained source was never inspected.
  const fake = 'https://host.example/stream/watch-one';
  const real = 'https://host.example/hls/manifest.m3u8';
  await caseRun('HTML reader with /stream path', fake, {
    [fake]: {type:'text/html; charset=utf-8', body:'<html><source src="/hls/manifest.m3u8"></html>'},
  }, [real], [fake]);

  // A true video served at a path without an extension remains playable.
  const video = 'https://host.example/stream/media-binary';
  await caseRun('MIME-proven direct stream with no suffix', video, {
    [video]: {type:'video/mp4', body:''},
  }, [video]);

  // A page pretending to be an HLS file must not pass the HTML gate.
  const falseHls = 'https://host.example/broken.m3u8';
  const fallbackHls = 'https://host.example/genuine.m3u8';
  await caseRun('HTML document at .m3u8 URL', falseHls, {
    [falseHls]: {type:'text/html', body:'<source src="/genuine.m3u8">'},
  }, [fallbackHls], [falseHls]);

  // The host can serve a manifest as text/plain. Its explicit media suffix is
  // enough to keep it a candidate for the *separate* terminal HLS probe.
  const plainHls = 'https://host.example/variant.m3u8';
  await caseRun('manifest path served as text/plain', plainHls, {
    [plainHls]: {type:'text/plain', body:'#EXTM3U'},
  }, [plainHls]);

  // JSON /stream route is a lookup response, not a decoded video.
  const jsonLookup = 'https://host.example/stream/api';
  await caseRun('JSON lookup not promoted as media', jsonLookup, {
    [jsonLookup]: {type:'application/json', body:'{"ok":true}'},
  }, [], [jsonLookup]);

  const decoy = 'https://host.example/troll/master.m3u8';
  await caseRun('known sentinel never promoted', decoy, {
    [decoy]: {type:'application/vnd.apple.mpegurl', body:'#EXTM3U'},
  }, [], [decoy]);

  assert.match(source, /if \(_crawlMediaFileUrl\(url\)\) return 5000;/,
    'HTML /stream reader must not outrank a proven media-file route');
  console.log('FIELD_PROVIDER_BASE_MIME_CRAWL_REGRESSION html_reader_not_media=true direct_video_preserved=true hls_plain_preserved=true json_not_media=true decoy_rejected=true terminal_playback_claim=false');
})().catch(err => { console.error(err); process.exitCode = 1; });
