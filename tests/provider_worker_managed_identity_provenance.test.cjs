const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const ROOT = path.resolve(__dirname, '..');
const WORKER = path.join(ROOT, 'scripts', 'provider_worker.cjs');
const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'niakvio-worker-identity-'));
const fixture = JSON.stringify({tmdbId:'95479',mediaType:'anime',category:'anime',title:'Jujutsu Kaisen',season:1,episode:1});
const context = JSON.stringify({locale:'fr-FR',platform:'android',maxSettingsProfiles:1});

function run(markers, stream, selectedFixture = fixture) {
  const provider = path.join(dir, 'provider-' + Math.random().toString(16).slice(2) + '.cjs');
  const source = markers + '\nmodule.exports={getStreams:async()=>[' + JSON.stringify(stream) + ']};\n';
  fs.writeFileSync(provider, source);
  const result = spawnSync(process.execPath,[WORKER,provider,selectedFixture,context],{cwd:ROOT,encoding:'utf8',timeout:15000});
  assert.equal(result.status,0,result.stderr || result.stdout);
  const line=result.stdout.split(/\r?\n/).find((x)=>x.startsWith('NUVIO_HEALTH_RESULT='));
  assert.ok(line,result.stdout);
  return JSON.parse(line.slice('NUVIO_HEALTH_RESULT='.length));
}

const sourceCoordinate={name:'Managed identity',title:'Mugiwara',url:'https://media.example/master.m3u8',niakvioIdentityAuthority:'provider-source-coordinate-v1',niakvioIdentitySourceTitle:'Jujutsu Kaisen',niakvioIdentityMediaType:'anime',niakvioIdentitySeason:1,niakvioIdentityEpisode:1,niakvioPresentationOnly:true};
const mugiMarkers='/* STARTFIX:PROVIDER.MUGIWARASTREAM.PACKED.RUNTIME.V1 */\n/* NIAKVIO_MUGIWARASTREAM_PACKED_RUNTIME_V1 */';
const managed=run(mugiMarkers,sourceCoordinate);
assert.equal(managed.streams.length,1);
assert.equal(managed.streams[0].niakvioIdentityAuthority,'provider-source-coordinate-v1');
assert.equal(managed.streams[0].niakvioIdentitySourceTitle,'Jujutsu Kaisen');
assert.equal(managed.streams[0].niakvioIdentityMediaType,'anime');
assert.equal(managed.streams[0].niakvioIdentitySeason,1);
assert.equal(managed.streams[0].niakvioIdentityEpisode,1);
assert.equal(managed.streams[0].niakvioPresentationOnly,true);

const baseMarkers='/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */\n/* NIAKVIO_PROVIDER_EPISODE_SOURCE_IDENTITY_V36 */';
const baseManaged=run(baseMarkers,sourceCoordinate);
assert.equal(baseManaged.streams[0].niakvioIdentityAuthority,'provider-source-coordinate-v1');
assert.equal(baseManaged.streams[0].niakvioIdentitySourceTitle,'Jujutsu Kaisen');
assert.equal(baseManaged.streams[0].niakvioIdentitySeason,1);
assert.equal(baseManaged.streams[0].niakvioIdentityEpisode,1);

// Family-owned AniList catalogue / terminal media coordinate only becomes a
// worker-trusted identity when BOTH managed generator fix and the *new* V2
// source-owned episode proof implementation are present. Old published Kurage
// uses V1 without that proof marker and must never acquire authority.
const anilistMarkers='/* STARTFIX:PROVIDER.KURAGE.RUNTIME.V1 */\\n/* NIAKVIO_KURAGE_SOURCE_COORDINATE_V2 */'.replace('\\n','\n');
const anilistGood=run(anilistMarkers,sourceCoordinate);
assert.equal(anilistGood.streams.length,1);
assert.equal(anilistGood.streams[0].niakvioIdentityAuthority,'provider-source-coordinate-v1');
assert.equal(anilistGood.streams[0].niakvioIdentitySourceTitle,'Jujutsu Kaisen');
assert.equal(anilistGood.streams[0].niakvioIdentitySeason,1);
assert.equal(anilistGood.streams[0].niakvioIdentityEpisode,1);
for(const only of [
  '/* STARTFIX:PROVIDER.KURAGE.RUNTIME.V1 */',
  '/* NIAKVIO_KURAGE_SOURCE_COORDINATE_V2 */',
  '/* STARTFIX:PROVIDER.KURAGE.RUNTIME.V1 */\n/* NIAKVIO_KURAGE_RUNTIME_V1 */',
]){
  const rejected=run(only,sourceCoordinate);
  assert.equal(Object.hasOwn(rejected.streams[0],'niakvioIdentityAuthority'),false,'unmanaged-anilist-source');
}
const {streamIdentity} = require('../scripts/nuvio_client_lab.cjs');
assert.deepEqual(
  streamIdentity(anilistGood.streams[0],{tmdbId:'95479',mediaType:'anime',title:'Jujutsu Kaisen',season:1,episode:1}),
  {status:'match',reason:'provider_source_coordinate'},
);
assert.equal(
  streamIdentity({...anilistGood.streams[0],niakvioIdentitySourceTitle:'Unrelated Show'},
    {tmdbId:'95479',mediaType:'anime',title:'Jujutsu Kaisen',season:1,episode:1}).status,
  'contradiction',
);

// Independent provider HTML eplister family: the native worker may trust
// the coordinate only after the new generated source-owned V4 parser, never
// merely because the previous Neko runtime V2 was present.
const nekoMarkers='/* STARTFIX:PROVIDER.NEKO-SAMA.RUNTIME.V1 */\n/* NIAKVIO_NEKO_SOURCE_EPLISTER_COORDINATE_V4 */';
const nekoGood=run(nekoMarkers,sourceCoordinate);
assert.equal(nekoGood.streams.length,1);
assert.equal(nekoGood.streams[0].niakvioIdentityAuthority,'provider-source-coordinate-v1');
assert.equal(nekoGood.streams[0].niakvioIdentitySourceTitle,'Jujutsu Kaisen');
assert.equal(nekoGood.streams[0].niakvioIdentitySeason,1);
assert.equal(nekoGood.streams[0].niakvioIdentityEpisode,1);
for(const only of [
  '/* STARTFIX:PROVIDER.NEKO-SAMA.RUNTIME.V1 */',
  '/* NIAKVIO_NEKO_SOURCE_EPLISTER_COORDINATE_V4 */',
  '/* STARTFIX:PROVIDER.NEKO-SAMA.RUNTIME.V1 */\n/* NIAKVIO_NEKO_SAMA_RUNTIME_V2 */',
]){
  const rejected=run(only,sourceCoordinate);
  assert.equal(Object.hasOwn(rejected.streams[0],'niakvioIdentityAuthority'),false,'unmanaged-neko-source');
}

const spoofed=run('',sourceCoordinate);
for(const key of ['niakvioIdentityAuthority','niakvioIdentitySourceTitle','niakvioIdentityMediaType','niakvioIdentitySeason','niakvioIdentityEpisode','niakvioPresentationOnly']) assert.equal(Object.hasOwn(spoofed.streams[0],key),false,key);
const halfBase=run('/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */',sourceCoordinate);
assert.equal(Object.hasOwn(halfBase.streams[0],'niakvioIdentityAuthority'),false);
const halfV36=run('/* NIAKVIO_PROVIDER_EPISODE_SOURCE_IDENTITY_V36 */',sourceCoordinate);
assert.equal(Object.hasOwn(halfV36.streams[0],'niakvioIdentityAuthority'),false);
const malformed=run(mugiMarkers,{...sourceCoordinate,niakvioIdentityEpisode:0});
assert.equal(Object.hasOwn(malformed.streams[0],'niakvioIdentityAuthority'),false);

const directMarkers='/* STARTFIX:PROVIDER.GENERIC.TICKETED_ENCRYPTED.API.V1 */\n/* NIAKVIO_TICKETED_ENCRYPTED_API_RUNTIME_V1 */';
const direct=run(directMarkers,{url:'https://media.example/movie.m3u8',niakvioIdentityAuthority:'tmdb-direct-route-v1',niakvioIdentityTmdbId:'95479',niakvioIdentityMediaType:'anime',niakvioIdentitySeason:1,niakvioIdentityEpisode:1,niakvioPresentationOnly:true});
assert.equal(direct.streams[0].niakvioIdentityAuthority,'tmdb-direct-route-v1');
assert.equal(direct.streams[0].niakvioIdentityTmdbId,'95479');

// Vuflix owns a separate TMDB direct-route runtime. Only the paired Vuflix
// fix and runtime markers may expose its TMDB and S/E provenance.
const vuflixMarkers='/* STARTFIX:PROVIDER.VUFLIX.RUNTIME.V1 */\n/* NIAKVIO_VUFLIX_RUNTIME_V1 */';
const vuflixProvenance={url:'https://media.example/akame.m3u8',niakvioIdentityAuthority:'tmdb-direct-route-v1',niakvioIdentityTmdbId:'95479',niakvioIdentityMediaType:'anime',niakvioIdentitySeason:1,niakvioIdentityEpisode:1,niakvioPresentationOnly:true};
const vuflixGood=run(vuflixMarkers,vuflixProvenance);
assert.equal(vuflixGood.streams.length,1);
assert.equal(vuflixGood.streams[0].niakvioIdentityAuthority,'tmdb-direct-route-v1');
assert.equal(vuflixGood.streams[0].niakvioIdentityTmdbId,'95479');
assert.equal(vuflixGood.streams[0].niakvioIdentitySeason,1);
assert.equal(vuflixGood.streams[0].niakvioIdentityEpisode,1);
for(const only of [
  '/* STARTFIX:PROVIDER.VUFLIX.RUNTIME.V1 */',
  '/* NIAKVIO_VUFLIX_RUNTIME_V1 */',
  '/* STARTFIX:PROVIDER.VUFLIX.RUNTIME.V1 */\n/* NIAKVIO_VUFLIX_RUNTIME_V0 */',
]){
  const rejected=run(only,vuflixProvenance);
  assert.equal(Object.hasOwn(rejected.streams[0],'niakvioIdentityAuthority'),false,'unmanaged-vuflix-source');
}

// A provider-owned movie identity must survive the *real worker* sanitizer
// only if the generated managed ProviderBase V45 proof is present.
const movieFixture = JSON.stringify({tmdbId:'872585',mediaType:'movie',title:'Oppenheimer',year:2023});
const movieMarkers='/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */\n/* NIAKVIO_PROVIDER_API_RECIPE_SOURCE_MOVIE_V45 */';
const movieStream = {
  name:'opaque provider',url:'https://media.example/opaque/master.m3u8',
  niakvioIdentityAuthority:'provider-source-catalogue-movie-v1',
  niakvioIdentitySourceTitle:'Oppenheimer',
  niakvioIdentitySourceYear:'2023',
  niakvioIdentitySourceCatalogueBound:true,
  niakvioIdentityMediaType:'movie',
  niakvioPresentationOnly:true,
};
const movie = run(movieMarkers,movieStream,movieFixture);
assert.equal(movie.streams.length,1);
for (const key of ['niakvioIdentityAuthority','niakvioIdentityMediaType','niakvioIdentitySourceTitle',
                   'niakvioIdentitySourceYear','niakvioIdentitySourceCatalogueBound','niakvioPresentationOnly']) {
  assert.deepEqual(movie.streams[0][key],movieStream[key],key);
}
for (const markers of ['', '/* NIAKVIO_PROVIDER_BASE_OWNED_V3 */',
                       '/* NIAKVIO_PROVIDER_API_RECIPE_SOURCE_MOVIE_V45 */']) {
  const unknown=run(markers,movieStream,movieFixture);
  assert.equal(unknown.streams.length,1);
  assert.equal(Object.hasOwn(unknown.streams[0],'niakvioIdentityAuthority'),false,'unmanaged-movie');
}
for (const patch of [
  {niakvioIdentitySourceYear:''},{niakvioIdentitySourceYear:'2023-07-21'},
  {niakvioIdentitySourceYear:'1899'},{niakvioIdentitySourceCatalogueBound:false},
  {niakvioIdentitySourceTitle:''},{niakvioIdentitySourceTitle:'Oppenheimer\nSECRET'},
  {niakvioIdentityMediaType:'tv'},{niakvioPresentationOnly:false},
]) {
  const unknown=run(movieMarkers,{...movieStream,...patch},movieFixture);
  assert.equal(unknown.streams.length,1);
  assert.equal(Object.hasOwn(unknown.streams[0],'niakvioIdentityAuthority'),false,JSON.stringify(patch));
}
const older = run(movieMarkers,sourceCoordinate,movieFixture);
assert.equal(Object.hasOwn(older.streams[0],'niakvioIdentityAuthority'),false);

// The audited V5 hardener renames the V7 marker but keeps the source-owned
// page verifier. Its identity provenance must survive the real worker for
// movie and episodic lanes, and still require both markers.
const readerStream = {
  name:'source reader',title:'CorsFlix - Jujutsu Kaisen',
  url:'https://media.example/opaque/master.m3u8',
  niakvioIdentityAuthority:'source-owned-reader-page-tmdb-v1',
  niakvioIdentityMediaType:'anime',niakvioIdentityTmdbId:'95479',
  niakvioIdentitySeason:1,niakvioIdentityEpisode:1,
  niakvioIdentitySourcePageMatched:true,niakvioPresentationOnly:true,
};
const readerV7='/* NUVIO_ADAPTIVE_RUNTIME_CORE_V7:0123456789ab */\nfunction sourceOwnedMoviePageIdentity(page,root,q,m){return null}';
const readerV5='/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:0123456789ab */\nfunction sourceOwnedMoviePageIdentity(page,root,q,m){return null}';
for (const markers of [readerV7, readerV5]) {
  const kept=run(markers,readerStream);
  assert.equal(kept.streams.length,1);
  for (const key of ['niakvioIdentityAuthority','niakvioIdentityMediaType','niakvioIdentityTmdbId',
                     'niakvioIdentitySeason','niakvioIdentityEpisode','niakvioIdentitySourcePageMatched',
                     'niakvioPresentationOnly']) {
    assert.deepEqual(kept.streams[0][key],readerStream[key],key);
  }
}
for (const markers of [
  '',
  '/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:0123456789ab */',
  'function sourceOwnedMoviePageIdentity(page,root,q,m){return null}',
  '/* NUVIO_ADAPTIVE_RUNTIME_CORE_V7:0123456789ab */',
]) {
  const stripped=run(markers,readerStream);
  assert.equal(Object.hasOwn(stripped.streams[0],'niakvioIdentityAuthority'),false,markers);
}

// Purstream source-owned media URL path proof: only the managed provider
// marker may expose the TMDB ID observed in the server-returned URL path.
const purstreamMarkers='/* STARTFIX:PROVIDER.PURSTREAM.IDENTITY.V1 */\n/* NIAKVIO_PURSTREAM_SOURCE_TMDB_IDENTITY_V1 */';
const purstreamStream={
  name:'Purstream',title:'Jujutsu Kaisen',
  url:'https://media.example/tv/95479-thp6q/S01/E01/master.m3u8',
  niakvioIdentityAuthority:'provider-source-catalogue-id-v1',
  niakvioIdentityMediaType:'anime',niakvioIdentityTmdbId:'95479',
  niakvioIdentitySeason:1,niakvioIdentityEpisode:1,niakvioPresentationOnly:true,
};
const purstreamManaged=run(purstreamMarkers,purstreamStream);
assert.equal(purstreamManaged.streams.length,1);
for(const key of ['niakvioIdentityAuthority','niakvioIdentityMediaType','niakvioIdentityTmdbId',
                  'niakvioIdentitySeason','niakvioIdentityEpisode','niakvioPresentationOnly']){
  assert.deepEqual(purstreamManaged.streams[0][key],purstreamStream[key],key);
}
for(const markers of ['', '/* STARTFIX:PROVIDER.PURSTREAM.IDENTITY.V1 */',
                      '/* NIAKVIO_PURSTREAM_SOURCE_TMDB_IDENTITY_V1 */']){
  const stripped=run(markers,purstreamStream);
  assert.equal(Object.hasOwn(stripped.streams[0],'niakvioIdentityAuthority'),false,markers);
}
const purstreamMovieFixture=JSON.stringify({tmdbId:'157336',mediaType:'movie',category:'movie',title:'Interstellar',year:2014});
const purstreamMovieStream={
  name:'Purstream',title:'Interstellar',url:'https://media.example/movies/157336-unr8i/master.m3u8',
  niakvioIdentityAuthority:'provider-source-catalogue-id-v1',niakvioIdentityTmdbId:'157336',
  niakvioIdentityMediaType:'movie',niakvioPresentationOnly:true,
};
const purstreamMovie=run(purstreamMarkers,purstreamMovieStream,purstreamMovieFixture);
assert.equal(purstreamMovie.streams[0].niakvioIdentityAuthority,'provider-source-catalogue-id-v1');
assert.equal(purstreamMovie.streams[0].niakvioIdentityTmdbId,'157336');
assert.equal(purstreamMovie.streams[0].niakvioIdentityMediaType,'movie');
assert.equal(purstreamMovie.streams[0].niakvioPresentationOnly,true);

// TMDB-keyed runtimes (Fexini MovieZ reader, Rivestream gateway) may expose
// tmdb-direct-route-v1 only when BOTH the managed runtime fix and marker are
// present in the provider bytes.
const fexiniMarkers='/* STARTFIX:PROVIDER.FEXINI.RUNTIME.V3 */\n/* NIAKVIO_FEXINI_RUNTIME_V3 */';
const rivestreamMarkers='/* STARTFIX:PROVIDER.GENERIC.RIVESTREAM.RUNTIME.V1 */\n/* NIAKVIO_RIVESTREAM_RUNTIME_V1 */';
const tmdbDirectStream={
  name:'TMDB route',title:'Jujutsu Kaisen',url:'https://media.example/master.m3u8',
  niakvioIdentityAuthority:'tmdb-direct-route-v1',niakvioIdentityTmdbId:'95479',
  niakvioIdentityMediaType:'anime',niakvioIdentitySeason:1,niakvioIdentityEpisode:1,
  niakvioPresentationOnly:true,
};
for(const markers of [fexiniMarkers,rivestreamMarkers]){
  const kept=run(markers,tmdbDirectStream);
  assert.equal(kept.streams.length,1);
  for(const key of ['niakvioIdentityAuthority','niakvioIdentityTmdbId',
                     'niakvioIdentityMediaType','niakvioIdentitySeason',
                     'niakvioIdentityEpisode','niakvioPresentationOnly']){
    assert.deepEqual(kept.streams[0][key],tmdbDirectStream[key],key);
  }
  for(const only of markers.split('\n')){
    const stripped=run(only,tmdbDirectStream);
    assert.equal(stripped.streams.length,1);
    assert.equal(Object.hasOwn(stripped.streams[0],'niakvioIdentityAuthority'),false,only);
  }
}
const {compareCatalogueIdentity}=require('../scripts/canonical_media_identity.cjs');
assert.equal(compareCatalogueIdentity(tmdbDirectStream,
  {tmdbId:'95479',mediaType:'anime',title:'Jujutsu Kaisen',season:1,episode:1}).status,'match');
assert.equal(compareCatalogueIdentity(tmdbDirectStream,
  {tmdbId:'95479',mediaType:'anime',title:'Jujutsu Kaisen',season:1,episode:2}).status,'contradiction');
const tmdbMovieFixture=JSON.stringify({tmdbId:'157336',mediaType:'movie',category:'movie',title:'Interstellar',year:2014});
const tmdbMovieStream={...tmdbDirectStream,title:'Interstellar',niakvioIdentityTmdbId:'157336',
  niakvioIdentityMediaType:'movie',niakvioIdentitySeason:0,niakvioIdentityEpisode:0};
for(const markers of [fexiniMarkers,rivestreamMarkers]){
  const kept=run(markers,tmdbMovieStream,tmdbMovieFixture);
  assert.equal(kept.streams[0].niakvioIdentityAuthority,'tmdb-direct-route-v1');
  assert.equal(kept.streams[0].niakvioIdentityTmdbId,'157336');
  assert.equal(kept.streams[0].niakvioIdentityMediaType,'movie');
  assert.equal(kept.streams[0].niakvioIdentitySeason,0);
  assert.equal(kept.streams[0].niakvioIdentityEpisode,0);
}

fs.rmSync(dir,{recursive:true,force:true});
console.log('provider worker managed identity provenance contract passed');
