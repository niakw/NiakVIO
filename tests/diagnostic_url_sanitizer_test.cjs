#!/usr/bin/env node
'use strict';

const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { safeDiagnosticUrl, redactCredentialShaped } = require('../scripts/diagnostic_url_sanitizer.cjs');

const openaiLike = ['s', 'k-'].join('') + 'A'.repeat(40);
const githubLike = ['g', 'hp_'].join('') + 'B'.repeat(40);
const tailscaleLike = ['ts', 'key-'].join('') + 'C'.repeat(40);
for (const token of [openaiLike, githubLike, tailscaleLike]) {
  assert.equal(redactCredentialShaped('prefix/' + token + '/suffix').includes(token), false);
}

const signedMedia = safeDiagnosticUrl(
  'https://media.example/' + openaiLike + '/master.m3u8?x=' + githubLike + '&quality=1080',
  { contentType: 'application/vnd.apple.mpegurl' },
);
assert.equal(signedMedia.includes(openaiLike), false);
assert.equal(signedMedia.includes(githubLike), false);
assert.equal(signedMedia.includes('quality=1080'), false);
assert.match(signedMedia, /redacted/i);

const unknownKey = safeDiagnosticUrl('https://api.example/data?value=' + tailscaleLike);
assert.equal(unknownKey.includes(tailscaleLike), false);

const encoded = [...openaiLike].map((ch) => '%' + ch.charCodeAt(0).toString(16).padStart(2, '0')).join('');
const encodedValue = safeDiagnosticUrl('https://api.example/data?value=' + encoded);
assert.equal(decodeURIComponent(encodedValue).includes(openaiLike), false);

const malformed = safeDiagnosticUrl('not-a-url/' + openaiLike, { contentType: 'application/vnd.apple.mpegurl' });
assert.equal(malformed.includes(openaiLike), false);

const normal = 'https://provider.example/catalogue/title?id=123';
assert.equal(safeDiagnosticUrl(normal), normal);

for (const probe of ['nuvio_tv_probe_tmdb_ci.cjs', 'nuvio_tv_probe_route_validation.cjs']) {
  const source = fs.readFileSync(path.join(__dirname, '..', 'scripts', probe), 'utf8');
  assert.match(source, /diagnostic_url_sanitizer\.cjs/);
}
console.log('Diagnostic URL sanitizer contract passed');
