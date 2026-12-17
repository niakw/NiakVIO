#!/usr/bin/env node
'use strict';
const assert = require('node:assert/strict');
const { extractResponseVariantHints, quarantineChallengeVariantHints } = require('../scripts/response_variant_hints.cjs');

const base = 'https://catalogue.example/movies/969681';
function count(html){ return extractResponseVariantHints(html, { baseUrl: base }); }

// Regression from a real catalogue landing page: unrelated movie anchors
// must not inherit "Server 16" from a nearby heading.
const navigation = '<h2>Server 16 (No Ads)</h2>' +
  Array.from({length: 13}, (_,n) => '<a href="/movies/'+(50000+n)+'">Recommended movie</a>').join('') +
  '<input value="">';
const nav = count(navigation);
assert.equal(nav.declared_url_player_candidate_count, 0, JSON.stringify(nav));
assert.equal(nav.declared_player_candidate_count, 0, JSON.stringify(nav));
assert.deepEqual(nav.declared_player_hosts, []);

// True browser-rendered iframe with a protocol-relative address is a
// player *candidate*. It is not proof of actual media or playback.
const iframe = '<iframe class="h-[60vh]" id="Example Movie" '+
  'src="//reader.example/embed/movie/969681" allowfullscreen></iframe>';
const frame = count(iframe);
assert.equal(frame.declared_url_player_candidate_count, 1, JSON.stringify(frame));
assert.deepEqual(frame.declared_player_hosts, ['reader.example']);

const other = count('<h1>Server 16</h1><a href="/movies/969681">film detail</a> '+
  '<img src="https://images.example/poster.png">');
assert.equal(other.declared_url_player_candidate_count,0);

const explicitLink = count('<a href="//reader.example/embed/movie/969681">Play on server 16</a>');
assert.equal(explicitLink.declared_url_player_candidate_count,1);

const dataPlayer = count('<button data-player="//reader.example/embed/movie/969681">Server 16</button>');
assert.equal(dataPlayer.declared_url_player_candidate_count,1);

const source = count('<video><source src="//media.example/controlled.mp4"></video>');
assert.equal(source.declared_url_player_candidate_count,1);

const attrJson = count('{"link":"https://catalogue.example/movies/12345"}');
assert.equal(attrJson.declared_url_player_candidate_count,0);

const playerJson = count('{"server":{"embed":"https://reader.example/embed/movie/969681"}}');
assert.equal(playerJson.declared_url_player_candidate_count,1);

const challenged = quarantineChallengeVariantHints(frame, 'cloudflare');
assert.equal(challenged.declared_player_candidate_count,0);
assert.deepEqual(challenged.declared_player_hosts,[]);


const staticFanout = 'children:["Server ",i+1],"Server selection"' +
  Array.from({ length: 34 }, (_, index) => {
    const field = index === 27 || index === 28 ? 'imdb_id' : 'id';
    return '{label:"Server option",movieURL:"//reader' + (index + 1) +
      '.example/embed/movie/".concat(null==s?void 0:s.' + field +
      '),seriesURL:"//reader.example/embed/tv/"}';
  }).join(',');
const staticHints = extractResponseVariantHints(staticFanout, {
  baseUrl: 'https://catalogue.example/_next/static/chunks/217.js',
});
assert.equal(staticHints.declared_player_candidate_count, 34, JSON.stringify(staticHints));
assert.equal(staticHints.declared_indexed_player_candidate_count, 34);
assert.equal(staticHints.declared_url_player_candidate_count, 0);
assert.ok(staticHints.declared_player_hosts.includes('reader16.example'));
assert.equal(staticHints.declared_player_hosts.length, 32);
assert.deepEqual(quarantineChallengeVariantHints(staticHints, 'cloudflare').declared_player_hosts, []);
assert.equal(extractResponseVariantHints('movieURL:"//reader.example/embed/movie/".concat(s.id)', {
  baseUrl: 'https://catalogue.example/bundle.js',
}).declared_player_candidate_count, 0);
assert.equal(extractResponseVariantHints('children:["Server ",i+1]{label:"only",movieURL:"//reader.example/embed/movie/".concat(null==s?void 0:s.id),seriesURL:"foo"}', {
  baseUrl: 'https://catalogue.example/bundle.js',
}).declared_indexed_player_candidate_count, 0);


const currentNamedReaderLabels = [
  'Rive', 'VidLink', 'Primewire', 'Videasy', 'SuperEmbed',
  'FilmKu', 'NontonGo', 'AutoEmbed', '2Embed', 'VidSrc 1',
  'VidSrc 2', 'VidSrc 3', 'Vidsrc 4', 'MoviesAPI',
  'French', 'Russian', 'Spanish', 'Warezcdn',
];
// The CURRENT provider's React selector has 18 named entries. Its source
// differs from the older site with "Server 1...34". These are source-owned
// constructors, not resolved HTTP media URLs.
const currentNamedJs = 'streamingProvider:"Rive",setStreamingProvider:t=>e(t);' +
  currentNamedReaderLabels.map((label, index) => {
    const field = index === 15 || index === 16 ? 'n' : 's';
    return '{title:"' + label + '",source:"tv"!==a?"https://reader' +
      (index + 1) + '.example/embed/movie/".concat(' + field +
      '):"https://reader' + (index + 1) +
      '.example/embed/tv/".concat(' + field + ', "/", o, "/", r),ads:!0}';
  }).join(',');
const currentNamed = extractResponseVariantHints(currentNamedJs, {
  baseUrl: 'https://catalogue.example/_next/static/chunks/app/layout-1.js',
});
assert.equal(currentNamed.declared_player_candidate_count, 18, JSON.stringify(currentNamed));
assert.equal(currentNamed.declared_indexed_player_candidate_count, 18);
assert.equal(currentNamed.declared_url_player_candidate_count, 0,
  'a partially concatenated JS URL MUST NOT be a runnable reader');
assert.equal(currentNamed.declared_player_hosts.length, 18);
assert.ok(currentNamed.declared_player_hosts.includes('reader16.example'));
assert.ok(currentNamed.declared_player_hosts.includes('reader18.example'));
assert.deepEqual(quarantineChallengeVariantHints(currentNamed, 'cloudflare').declared_player_hosts, []);
const unrelatedCardBundle = currentNamedJs.replace('streamingProvider:"Rive"', 'selectedCard:"Rive"');
assert.equal(extractResponseVariantHints(unrelatedCardBundle, {
  baseUrl: 'https://catalogue.example/card.js',
}).declared_indexed_player_candidate_count, 0);
const isolatedReader = 'streamingProvider:"Rive",{title:"Rive",source:"tv"!==a?' +
  '"https://reader.example/embed/movie/".concat(s):"https://reader.example/embed/tv/".concat(s)}';
assert.equal(extractResponseVariantHints(isolatedReader, {
  baseUrl: 'https://catalogue.example/layout.js',
}).declared_indexed_player_candidate_count, 0);
assert.equal(extractResponseVariantHints('<div>Selected provider Rive</div>', {
  baseUrl: 'https://catalogue.example/movie/969681',
}).declared_player_candidate_count, 0);

console.log(JSON.stringify({fixture:'html-nav-vs-rendered-reader',verifiedAssertions:28,
  navigationPromoted:0,iframeCandidateCount:1,
  protocolRelativeRecognized:true,challengeQuarantined:true,staticScriptFanoutCount:staticHints.declared_indexed_player_candidate_count,
  namedScriptFanoutCount:currentNamed.declared_indexed_player_candidate_count,
  playbackVerified:false,productionRepair:false}));
