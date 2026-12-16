#!/usr/bin/env node
'use strict';
// This test uses no external network, provider media, secrets or fixture proxies.
const assert=require('node:assert/strict');
const {workerContext,diagnosticSummary,shouldProbeMinimal}=require('../scripts/native_provider_identity_sidecar.cjs');
const fixture={tmdbId:'95479',mediaType:'anime',title:'Synthetic anime',season:1,episode:1};
const enriched=workerContext(fixture,'enriched');
const minimal=workerContext(fixture,'minimal');
assert.deepEqual(enriched.fixtureMetadata,fixture);
assert.equal(enriched.maxSettingsProfiles,4);
assert.equal(minimal.fixtureMetadata,undefined);
assert.equal(minimal.maxSettingsProfiles,1);
assert.deepEqual(minimal.settings,{});
assert.equal(minimal.singleProfileZeroStreamPreflight,true);
assert.equal(minimal.platform,'android-tv');
// No-stream Node is not an excuse to skip the second exact-byte context.
assert.equal(shouldProbeMinimal({ok:true,streams:[]}),true);
assert.equal(shouldProbeMinimal({ok:true,streams:[{url:'https://example.test/a'}]}),true);
for(const value of [null,{ok:false,streams:[]},{ok:true,streams:null},
 {ok:true,streams:Array(41).fill({})}]) assert.equal(shouldProbeMinimal(value),false);
assert.equal(minimal.clientRuntimeLab.invocationContract,'positional-compatible');
assert.equal(enriched.clientRuntimeLab.invocationContract,'positional-compatible');
for(const value of ['missing','test','']) {
  if(!value)continue;
  assert.throws(()=>workerContext(fixture,value),/invalid sidecar context mode/);
}
const info=diagnosticSummary({
  ok:true,stream_count:3,
  environment_context:{settings_profiles_tested:2,selected_settings_profile:'alt-vf'},
  network_observations:[
    {stage:'metadata',synthetic_fixture_fallback:true,infrastructure:true,status:200,
      host:'PRIVATE-tmdb.example',url:'https://PRIVATE-tmdb.example/?token=SECRET'},
    {stage:'player',synthetic_fixture_fallback:false,infrastructure:false,
      status:200,content_type:'text/html; charset=utf-8',
      host:'PRIVATE.example',url:'https://PRIVATE.example/?token=SECRET'},
    {stage:'player',synthetic_fixture_fallback:false,infrastructure:false,
      status:403,content_type:'application/json'},
    {stage:'media',synthetic_fixture_fallback:false,infrastructure:false,
      status:null,error:'https://PRIVATE.example/?token=SECRET'},
  ],
});
assert.deepEqual(info,{
  workerOk:true,streamCount:3,selectedSettingsProfile:'alt-vf',
  settingsProfilesTested:2,syntheticTmdbFallbackCount:1,
  providerRequestCount:3,
  providerHttpOutcomeCounts:{twoXx:1,threeXx:0,fourXx:1,fiveXx:0,networkError:1},
  providerTwoXxContentTypes:{html:1,json:0,hls:0},
  providerRequestOutcomeAuthority:'diagnostic_only',
});
assert.equal(diagnosticSummary(null).workerOk,false);
assert.equal(diagnosticSummary(null).streamCount,0);
// Wall-time timing is source-pinned observation only; malformed evidence
// cannot become a negative duration, NaN, infinity or execution authority.
assert.equal(diagnosticSummary(null,24.6).durationMs,25);
assert.equal(diagnosticSummary(null,0).durationMs,0);
assert.equal(diagnosticSummary(null,999999).durationMs,180000);
for(const bad of [NaN,Infinity,-1,true,'250',null]){
  assert.equal(diagnosticSummary(null,bad).durationMs,null);
}
assert.equal(diagnosticSummary(null).durationMs,undefined);
assert(!JSON.stringify(info).includes('PRIVATE'));
assert(!JSON.stringify(info).includes('SECRET'));
assert(!JSON.stringify(info).includes('https://'));
assert.equal(diagnosticSummary(null).providerRequestCount,0);
assert.deepEqual(diagnosticSummary(null).providerHttpOutcomeCounts,
 {twoXx:0,threeXx:0,fourXx:0,fiveXx:0,networkError:0});
console.log('Native enriched vs minimal Node context diagnostic contract passed');

const fs=require('node:fs');
const path=require('node:path');
const os=require('node:os');
const {readOwnedProviderBytes,withPinnedProviderSnapshot}=
  require('../scripts/native_provider_identity_sidecar.cjs');
const isolatedRoot=fs.mkdtempSync(path.join(os.tmpdir(),'niakvio-owned-reader-'));
try{
  const providerDir=path.join(isolatedRoot,'providers');
  fs.mkdirSync(providerDir);
  const original=path.join(providerDir,'demo.js');
  const source='module.exports = {getStreams: async () => []};';
  fs.writeFileSync(original,source,'utf8');
  const pinned=readOwnedProviderBytes(isolatedRoot,original);
  assert.equal(pinned.toString('utf8'),source);
  let snapshotPath='';
  withPinnedProviderSnapshot(pinned,snapshot=>{
    snapshotPath=snapshot;
    // Simulate a filesystem update after the digest/read. The worker must
    // use the immutable snapshot, not reread the mutable published filename.
    fs.writeFileSync(original,'module.exports = null;');
    assert.equal(fs.readFileSync(snapshot,'utf8'),source);
    assert.equal(fs.statSync(snapshot).mode & 0o222,0);
  });
  assert.equal(fs.existsSync(snapshotPath),false);
  assert.throws(()=>readOwnedProviderBytes(isolatedRoot,path.join(isolatedRoot,'escape.js')),
    /active provider must resolve inside providers/);
  const symlink=path.join(providerDir,'alias.js');
  fs.symlinkSync(original,symlink);
  assert.throws(()=>readOwnedProviderBytes(isolatedRoot,symlink),
    /ELOOP|symbolic link|symlink/i);
}finally{fs.rmSync(isolatedRoot,{recursive:true,force:true});}
console.log('Native identity sidecar exact source FD and snapshot race contract passed');

// Positive native cohort must exercise the correct PUBLISHED catalogue. A
// Webflix/global probe would test a different scope than the VF TV reader.
const workflow=fs.readFileSync(path.join(__dirname,
  '../.github/workflows/brain-native-node-context-differential.yml'),'utf8');
// The real 2026-12-16 published VF Webflix S01E01 source had one native
// MP4/1080p READY stream while enriched Node context returned zero after a
// network error. Keep this exact fixture as the cheaper reproducible contrast.
assert.match(workflow,/provider: webflix\s+fixture: breaking-bad-s01e01\s+manifest: vf\/manifest\.json/);
assert.match(workflow,/provider: mugiwarastream\s+fixture: health-anime-95479-s1e1\s+manifest: manifest\.json/);
assert.match(workflow,/provider: castle\s+fixture: oppenheimer-2023\s+manifest: manifest\.json/);
assert.match(workflow,/provider: purstream\s+fixture: health-tv-1396-s1e1\s+manifest: manifest\.json/);
assert(workflow.includes('MANIFEST_PATH: ${{ matrix.manifest }}'));
assert(workflow.includes('--root . --manifest "$MANIFEST_PATH"'));
for(const stale of ['french-manga','neko-sama','kurage','papadustream']) {
 assert(!workflow.includes('provider: '+stale),'old no-progress provider reselected: '+stale);
}
console.log('Native Node context positive cohort: 4 exact catalogue scopes verified');
