#!/usr/bin/env node
'use strict';
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const {titleDurationFallback:check}=require('../scripts/native_title_duration_fallback.cjs');
const base={titleMatched:true,expectedSeconds:6000,mediaType:'movie'};
for(const [playedSeconds,status,tier] of [
 [6000,'candidate','10pct'],[5400,'candidate','10pct'],[6600,'candidate','10pct'],
 [4800,'candidate','20pct'],[7200,'candidate','20pct'],
 [4799,'unknown',undefined],[7201,'unknown',undefined],
 [1,'unknown',undefined],[null,'unknown',undefined],
]){
 const got=check({...base,playedSeconds});
 assert.equal(got.status,status,'duration '+playedSeconds);
 assert.equal(got.tier,tier,'duration '+playedSeconds);
}
assert.equal(check({...base,playedSeconds:6000,titleMatched:false}).status,'unknown');
assert.equal(check({...base,playedSeconds:6000,releaseAmbiguous:true}).status,'unknown');
assert.equal(check({...base,playedSeconds:6000,durationComplete:false}).status,'unknown');
assert.equal(check({...base,playedSeconds:6000,mediaType:''}).status,'candidate');
assert.equal(check({...base,playedSeconds:6000,mediaType:'tv'}).status,'candidate');
assert.equal(check({...base,playedSeconds:6000,mediaType:'anime'}).status,'candidate');
assert.equal(check({...base,playedSeconds:6000,mediaType:'anime',episodeCoordinatesVerified:true}).status,'candidate');
for(const forged of [true,false,'6000',Number.NaN,Infinity,-20,0]){
 assert.equal(check({...base,playedSeconds:forged}).status,'unknown');
 assert.equal(check({...base,expectedSeconds:forged,playedSeconds:6000}).status,'unknown');
}
assert.equal(check({...base,playedSeconds:6000,mediaType:'bogus'}).status,'candidate');
const {canonicalFixture}=require('../scripts/native_corpus_fixture_resolution.cjs');
const sourceCorpus=JSON.parse(fs.readFileSync(path.resolve(__dirname,'../.github/triggers/rotating-popular-corpus.json'),'utf8'));
const movieCorpus=sourceCorpus.lists.movie;
assert.equal(movieCorpus.length,32);
assert.equal(movieCorpus.filter(row=>Number.isSafeInteger(row.expectedDurationMinutes)
  &&row.durationReference==='tmdb-movie-details-v3').length,32);
const expectedMovie=movieCorpus.find(row=>row.slug==='interstellar-2014');
const resolvedMovie=canonicalFixture(path.resolve(__dirname,'..'),'interstellar-2014');
assert.equal(resolvedMovie.tmdbId,expectedMovie.tmdbId);
assert.equal(resolvedMovie.expectedDurationMinutes,expectedMovie.expectedDurationMinutes);
assert.equal(resolvedMovie.durationReference,'tmdb-movie-details-v3');
assert.equal(resolvedMovie.lane,'movie');

const {streamIdentity}=require('../scripts/nuvio_client_lab.cjs');
// A provider's generic 1080p label plus a TMDB/request-injected description
// looks like a title match; stripping the description MUST remove eligibility.
const movieFixture={title:'Quantum Harbor',mediaType:'movie',expectedDurationMinutes:100};
const requestDescriptionOnly={title:'1080p',description:'Quantum Harbor',
 url:'https://cdn.example/hls/master.m3u8'};
assert.equal(streamIdentity(requestDescriptionOnly,movieFixture).reason,'expected_title_alias');
assert.equal(streamIdentity({...requestDescriptionOnly,description:'',sourceDescription:''},movieFixture).status,'unknown');
assert.equal(check({...base,playedSeconds:6000,titleMatched:false}).status,'unknown');
// Exercise the SAME strict gate used by official-TV replay, not a copied
// predicate. No fake HTML or TMDB labels are treated as source evidence.
const root=path.resolve(__dirname,'..');
const gate=path.join(root,'scripts/gate_native_identity_playback_join.cjs');
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'niakvio-title-duration-'));
try{
 const side=path.join(tmp,'sidecar.json'),log=path.join(tmp,'native.log');
 const provider='demo',fixture='no-tmdb-id-movie';
 const source='a'.repeat(40),codeSha='b'.repeat(64),mediaSha='c'.repeat(64);
 const envelope={schemaVersion:1,authority:'current-byte-provider-identity-sidecar',
    sourceNiakvioSha:source,provider,fixture,providerArtifactSha256:codeSha,
    expectedMediaType:'movie',
    expectedDurationSeconds:6000,proofAuthority:false,
    publicationAuthority:false,nativePlaybackAuthority:false,rawAddressRetained:false,
    rows:[]};
 const provider64=Buffer.from(provider).toString('base64');
 const scope='client=tv fixture='+fixture+' provider64='+provider64;
 const candidate={streamSha256:mediaSha,status:'unknown',
   reason:'awaiting_native_title_duration',metadataFallbackCandidate:true};
 const idMatch={streamSha256:mediaSha,status:'match',reason:'matching_catalogue_id',
   catalogueIdVerified:true,catalogueNamespace:'tmdb',metadataFallbackCandidate:false};
 function run({row=idMatch,seconds=6000,route='movie',streamSha=mediaSha,
   expectedDurationSeconds=6000,readerState='ready',playerWidth=640,
   transport='state=ok kind=hls status=200 extm3u=true'}={}){
   fs.writeFileSync(side,JSON.stringify({...envelope,expectedDurationSeconds,rows:[row]}));
   const record=scope+' request_type='+route+' index=0';
   fs.writeFileSync(log,[
     'FIELD_NATIVE_PROVIDER_LOAD_RESULT '+scope+' metadata_match=true code_sha256='+codeSha,
     'FIELD_NATIVE_ROW '+record+' stream_sha256='+streamSha,
     'FIELD_NATIVE_PLAYER '+record+' state='+readerState+
        ' engine=nuvio-tv-production production_surface=true diagnostic_played='+(readerState==='ready'?'true':'false')+
        ' video_width='+playerWidth+' video_height=360 failure_stage=none duration_seconds='+seconds,
     'FIELD_NATIVE_TRANSPORT '+record+' '+transport,
   ].join('\n')+'\n');
   const p=spawnSync(process.execPath,[gate,'--sidecar',side,'--log',log,
      '--source-sha',source,'--provider',provider,'--fixture',fixture,'--client','tv',
    ],{encoding:'utf8',timeout:15000});
   assert.equal(p.error,undefined,String(p.error||''));
   return {status:p.status,out:p.stdout+p.stderr};
 }
 for(const seconds of [4800,5400,6000,6600,7200]){
   const result=run({seconds});
   assert.equal(result.status,0,seconds+' '+result.out);
   assert.match(result.out,/exact_stream_join=true/);
   assert.match(result.out,/transport_verified=true complete=true/);
   assert.match(result.out,/title_duration_native_matches=0/);
   assert.match(result.out,/request_type=movie/);
 }
 // Direct MP4/WebM support must be real and strictly source-correlated.
 // No raw 206, HTML masquerade, missing MIME or identity-unknown success.
 const encoded=(mime)=>Buffer.from(mime).toString('base64url');
 for(const [status,mime] of [
   [206,'video/mp4'],[200,'video/webm'],[206,'application/octet-stream'],
   [200,'video/mp4; charset=binary'],
 ]){
   const tr='state=ok kind=direct status='+status+' extm3u=false content_type64='+encoded(mime);
   const result=run({transport:tr});
   assert.equal(result.status,0,JSON.stringify({status,mime})+' '+result.out);
   assert.match(result.out,/exact_stream_join=true/);
   assert.match(result.out,/verified_direct_media_joins=1 verified_hls_media_joins=0/);
   assert.match(result.out,/transport_verified=true complete=true/);
   assert.match(result.out,/title_duration_native_matches=0/);
 }
 for(const bad of [
   'state=ok kind=direct status=206 extm3u=false',
   'state=ok kind=direct status=200 extm3u=false',
   'state=ok kind=direct status=200 extm3u=false content_type64='+encoded('text/html'),
   'state=ok kind=direct status=206 extm3u=false content_type64='+encoded('text/plain'),
   'state=ok kind=direct status=200 extm3u=true content_type64='+encoded('video/mp4'),
   'state=dead kind=direct status=206 extm3u=false content_type64='+encoded('video/mp4'),
   'state=ok kind=direct status=403 extm3u=false content_type64='+encoded('video/mp4'),
   'state=ok kind=unknown status=206 extm3u=false content_type64='+encoded('video/mp4'),
 ]){
   const result=run({transport:bad});
   assert.notEqual(result.status,0,bad+' '+result.out);
   assert.match(result.out,/terminal_transport_unverified/);
 }
 const titleOnly=run({row:candidate});
 assert.notEqual(titleOnly.status,0,titleOnly.out);
 assert.match(titleOnly.out,/complete=false/);
 assert.match(titleOnly.out,/native_playback_verified=true/);
 const unproven=run({
   row:{streamSha256:mediaSha,status:'unknown',reason:'insufficient_identity_metadata'},
   transport:'state=ok kind=direct status=206 extm3u=false content_type64='+encoded('video/mp4'),
 });
 assert.notEqual(unproven.status,0,unproven.out);
 assert.match(unproven.out,/stream_identity_unverified/);
 
 // Catalogue IDs are independent of duration; a runtime is not an identity.
 const missingRuntime=run({expectedDurationSeconds:null});
 assert.equal(missingRuntime.status,0,missingRuntime.out);
 for(const seconds of [4799,7201,0]){
   const checkId=run({seconds});
   assert.equal(checkId.status,0,checkId.out);
 }
 for(const settings of [
   {seconds:6000,route:'tv'},
   {seconds:6000,streamSha:'d'.repeat(64)},
   {seconds:6000,readerState:'timeout',playerWidth:0},
   {seconds:6000,transport:'state=dead kind=hls status=503 extm3u=true'},
   {row:{streamSha256:mediaSha,status:'match',reason:'expected_title_alias'}},
   {row:{streamSha256:mediaSha,status:'unknown',reason:'insufficient_identity_metadata'}},
   {row:{streamSha256:mediaSha,status:'contradiction',reason:'strong_title_mismatch'}},
   {row:{...candidate,metadataFallbackCandidate:false}},
 ]){
   const result=run(settings);
   assert.notEqual(result.status,0,JSON.stringify(settings)+' '+result.out);
   assert.match(result.out,/complete=false|invalid_sidecar_identity_row/);
   assert.ok(!result.out.includes(mediaSha)&&!result.out.includes('https://'));
 }
 // Infinity is serialized by JSON.stringify as null: the receiver sees an absent runtime.
 for(const bad of [true,'6000',-1]){
   const result=run({expectedDurationSeconds:bad});
   assert.equal(result.status,2,JSON.stringify(bad));
   assert.match(result.out,/invalid_sidecar_expected_duration|invalid_sidecar_identity_row/);
 }
 console.log('NATIVE_CATALOGUE_ID_JOIN_OK id_matched=true title_duration_does_not_certify=true direct_media_verified=true unknown_id_playback_still_observed=true no_certified_repairs=true');
}finally{fs.rmSync(tmp,{recursive:true,force:true});}
