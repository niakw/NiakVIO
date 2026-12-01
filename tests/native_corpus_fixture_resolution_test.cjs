#!/usr/bin/env node
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const {canonicalFixture}=require('../scripts/native_corpus_fixture_resolution.cjs');
const root=path.resolve(__dirname,'..');
const expected={
 'barbie-2023': 'movie',
 'stranger-things-2016-s01e01': 'tv',
 'sakamoto-days-2025-s01e01': 'anime',
 'interstellar': 'movie',
 'breaking-bad-s01e01': 'tv',
 'jujutsu-kaisen-s01e01': 'anime',
};
for(const [slug,lane] of Object.entries(expected)){
 const fixture=canonicalFixture(root,slug);
 assert.equal(fixture.slug,slug);
 assert.equal(fixture.lane,lane);
 assert.match(String(fixture.tmdbId),/^[0-9]+$/);
 assert.equal(canonicalFixture(root,slug).tmdbId,fixture.tmdbId);
}
for(const invalid of ['no-such-fixture-2026','../private','a'.repeat(180)]){
 assert.throws(()=>canonicalFixture(root,invalid));
}
assert.match(fs.readFileSync(path.join(root,'scripts/analyze_native_corpus_results.cjs'),'utf8'),
 /canonicalFixture\(root,fixtureSlug\)/);
assert.match(fs.readFileSync(path.join(root,'scripts/native_provider_identity_sidecar.cjs'),'utf8'),
 /canonicalFixture\(root,fixtureSlug\)/);
console.log('Native canonical fixture registry source-pinned across analyzers and sidecar');
