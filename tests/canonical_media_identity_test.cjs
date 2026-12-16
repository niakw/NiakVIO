#!/usr/bin/env node
'use strict';
const assert=require('node:assert/strict');
const {compareCatalogueIdentity:compare}=require('../scripts/canonical_media_identity.cjs');
const movie={tmdbId:'19995',imdbId:'tt0499549',mediaType:'movie',title:'Avatar'};
const source={niakvioIdentityAuthority:'tmdb-direct-route-v1',
  niakvioIdentityTmdbId:'19995',niakvioIdentityMediaType:'movie'};
assert.deepEqual(compare({...source,title:'Unrelated French localization'},movie),
 {status:'match',reason:'matching_catalogue_id',namespace:'tmdb'});
assert.deepEqual(compare({...source,title:'Avatar'}, {...movie,tmdbId:'123'}),
 {status:'contradiction',reason:'catalogue_id_mismatch'});
assert.deepEqual(compare({title:'Avatar',filename:'Avatar.2009.mkv'},movie),
 {status:'unknown',reason:'catalogue_id_unverified'});
assert.deepEqual(compare({niakvioIdentityTmdbId:'19995',title:'Avatar'},movie),
 {status:'unknown',reason:'catalogue_id_unverified'});
assert.deepEqual(compare({...source,niakvioIdentityMediaType:'tv'},movie),
 {status:'contradiction',reason:'catalogue_media_type_mismatch'});
const imdb={niakvioIdentityAuthority:'provider-source-catalogue-id-v1',
 niakvioIdentityImdbId:'tt0499549',niakvioIdentityMediaType:'movie'};
assert.deepEqual(compare(imdb,movie),
 {status:'match',reason:'matching_catalogue_id',namespace:'imdb'});
assert.deepEqual(compare(imdb,{tmdbId:'19995',mediaType:'movie'}),
 {status:'unknown',reason:'catalogue_id_unverified'});
assert.equal(compare({...imdb,niakvioIdentityImdbId:'tt1234567'},movie).reason,
 'catalogue_id_mismatch');
assert.equal(compare({...imdb,niakvioIdentityTmdbId:'123'},movie).reason,
 'catalogue_id_mismatch');
assert.equal(compare({...imdb,niakvioIdentityTmdbId:'19995'},movie).namespace,'multiple');
// Numeric ID equality across different catalogues is not cross-catalogue equality.
assert.equal(compare({niakvioIdentityAuthority:'provider-source-catalogue-id-v1',
 niakvioIdentityTvdbId:'19995'},movie).status,'unknown');
const episode={tmdbId:'95479',mediaType:'anime',season:1,episode:2,title:'Localized title'};
const tv={niakvioIdentityAuthority:'tmdb-direct-route-v1',niakvioIdentityTmdbId:'95479',
 niakvioIdentityMediaType:'tv',niakvioIdentitySeason:1,niakvioIdentityEpisode:2};
assert.equal(compare(tv,episode).status,'match');
assert.equal(compare({...tv,niakvioIdentityEpisode:3},episode).reason,'catalogue_episode_mismatch');
assert.equal(compare({...tv,niakvioIdentitySeason:2},episode).reason,'catalogue_episode_mismatch');
assert.equal(compare({...tv,niakvioIdentitySeason:undefined},episode).reason,'episode_coordinates_unverified');
assert.equal(compare({...tv,niakvioIdentityEpisode:undefined},episode).reason,'episode_coordinates_unverified');
assert.equal(compare({...tv,niakvioIdentityTmdbId:'555'},episode).reason,'catalogue_id_mismatch');
assert.equal(compare({...tv,niakvioIdentitySeason:0},{...episode,season:0}).status,'match');
assert.equal(compare({...tv,title:'Unrelated series'},episode).status,'match');
assert.equal(compare({...tv,niakvioIdentityTmdbId:'95479',niakvioIdentitySeason:1,niakvioIdentityEpisode:2},
  {...episode,title:'Other Show'}).status,'match');
console.log('CANONICAL_MEDIA_IDENTITY_OK tmdb imdb tvdb namespaces distinct title_not_comparison season_episode_required and unknown_never_a_false_match');
