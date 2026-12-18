'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const vm=require('node:vm');
const os=require('node:os');const path=require('node:path');
const {spawnSync}=require('node:child_process');
const {compareCatalogueIdentity}=require('../scripts/canonical_media_identity.cjs');
const lab=require('../scripts/nuvio_client_lab.cjs');
const worker=fs.readFileSync('scripts/provider_worker.cjs','utf8');
const start=worker.indexOf('const MANAGED_IDENTITY_AUTHORITIES = Object.freeze({');
const end=worker.indexOf('function sanitizeStream(',start);
assert.ok(start>0&&end>start,'managed worker authority contract absent');
const scope={};vm.runInNewContext(worker.slice(start,end)+';globalThis.audit={managedIdentityAuthorities,sanitizeIdentityProvenance}',scope,{timeout:2000});
const auth=scope.audit;
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'niak-owned-identity-'));
let managed='';
try {
 const output=path.join(dir,'generated.cjs');
 const py=[
  'import importlib.util,sys,pathlib',
  'source=pathlib.Path("scripts/adaptive_runtime/runtime_recovery_generator.py")',
  'spec=importlib.util.spec_from_file_location("runtime",source)',
  'mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)',
  'js=mod.apply("module.exports={getStreams:async function(){return []}};",'+
   '{"base_url":"https://legacy.example","source_reader_origins":["https://current.example"],'+
   '"scripted_request_mining":True})',
  'pathlib.Path(sys.argv[1]).write_text(js)',
 ].join('\n');
 const result=spawnSync('python3',['-c',py,output],{encoding:'utf8',timeout:20000});
 assert.equal(result.status,0,result.stderr);
 managed=fs.readFileSync(output,'utf8');
} finally {fs.rmSync(dir,{recursive:true,force:true})}
const allowed=auth.managedIdentityAuthorities(managed);
assert.ok(allowed.has('source-owned-reader-page-tmdb-v1'),'generated Brain must be source-attested');
assert.equal(auth.managedIdentityAuthorities('fake source without marker').size,0);
const row={name:'Current Reader - Remote HLS',title:'Unrelated CDN filename',
 url:'https://video.example/signed/master.m3u8',
 niakvioIdentityAuthority:'source-owned-reader-page-tmdb-v1',
 niakvioIdentityMediaType:'movie',niakvioIdentityTmdbId:'969681',
 niakvioIdentityImdbId:'tt22084616',niakvioIdentitySourcePageMatched:true,
 niakvioPresentationOnly:true};
const clean=auth.sanitizeIdentityProvenance(row,allowed);
assert.equal(clean.niakvioIdentityTmdbId,'969681');
assert.equal(clean.niakvioIdentityImdbId,'tt22084616');
assert.equal(clean.niakvioIdentitySourcePageMatched,true);
const fixture={tmdbId:'969681',imdbId:'tt22084616',mediaType:'movie',title:'Spider-Man: Brand New Day',year:2026};
assert.equal(compareCatalogueIdentity(clean,fixture).status,'match');
assert.equal(compareCatalogueIdentity(clean,{...fixture,tmdbId:'634649'}).status,'contradiction');
assert.equal(compareCatalogueIdentity(clean,{...fixture,imdbId:'tt10872600'}).status,'contradiction');
assert.equal(compareCatalogueIdentity({...clean,niakvioIdentitySourcePageMatched:false},fixture).status,'unknown');
assert.equal(lab.streamIdentity({...row,...clean},fixture).status,'match');
assert.equal(lab.streamIdentity({...row,...clean},{...fixture,tmdbId:'634649'}).status,'contradiction');
assert.equal(lab.streamIdentity({...row,...clean},{...fixture,imdbId:'tt10872600'}).status,'contradiction');
assert.equal(Object.keys(auth.sanitizeIdentityProvenance({...row,niakvioIdentitySourcePageMatched:false},allowed)).length,0);
assert.equal(Object.keys(auth.sanitizeIdentityProvenance({...row,niakvioIdentityMediaType:'tv'},allowed)).length,0);
const tvRow={...row,niakvioIdentityMediaType:'tv',niakvioIdentityTmdbId:'1396',niakvioIdentitySeason:1,niakvioIdentityEpisode:1};
const tvClean=auth.sanitizeIdentityProvenance(tvRow,allowed);
assert.equal(tvClean.niakvioIdentityMediaType,'tv');
assert.equal(tvClean.niakvioIdentitySeason,1);
assert.equal(tvClean.niakvioIdentityEpisode,1);
assert.equal(compareCatalogueIdentity(tvClean,{tmdbId:'1396',mediaType:'tv',season:1,episode:1}).status,'match');
assert.equal(compareCatalogueIdentity(tvClean,{tmdbId:'1396',mediaType:'tv',season:1,episode:2}).status,'contradiction');
const animeRow={...row,niakvioIdentityMediaType:'anime',niakvioIdentityTmdbId:'280049',niakvioIdentitySeason:1,niakvioIdentityEpisode:1};
const animeClean=auth.sanitizeIdentityProvenance(animeRow,allowed);
assert.equal(animeClean.niakvioIdentityMediaType,'anime');
assert.equal(compareCatalogueIdentity(animeClean,{tmdbId:'280049',mediaType:'anime',season:1,episode:1}).status,'match');
assert.equal(Object.keys(auth.sanitizeIdentityProvenance(row,new Set())).length,0);
assert.equal(Object.keys(auth.sanitizeIdentityProvenance({...row,niakvioIdentityTmdbId:'0'},allowed)).length,0);
assert.equal(Object.keys(auth.sanitizeIdentityProvenance({...row,niakvioIdentityImdbId:'bad'},allowed)).length,0);
console.log('FIELD_SOURCE_OWNED_MOVIE_PAGE_IDENTITY worker_sanitized=true canonical_tmdb_imdb=true client_matched=true wrong_movie_denied=true forged_authority_denied=true off_reader_not_repaired=true');
