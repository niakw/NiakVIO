#!/usr/bin/env node
'use strict';
// This test uses no external network, provider media, secrets or fixture proxies.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const path=require('node:path');
const os=require('node:os');
const {workerContext,diagnosticSummary,shouldProbeMinimal,resolveProviderBudget,diagnosticPhase}=require('../scripts/native_provider_identity_sidecar.cjs');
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
const {timedOut,timeoutOrigin,providerBudgetMs,blockingStage,phaseDiagnostics,...legacyInfo}=info;
assert.deepEqual(legacyInfo,{
  workerOk:true,streamCount:3,selectedSettingsProfile:'alt-vf',
  settingsProfilesTested:2,syntheticTmdbFallbackCount:1,
  providerRequestCount:3,
  providerHttpOutcomeCounts:{twoXx:1,threeXx:0,fourXx:1,fiveXx:0,networkError:1},
  providerNetworkFailureKinds:{dns:0,tls:0,timeout:0,connection:0,invalid_request:0,unknown:1},
  providerTwoXxContentTypes:{html:1,json:0,hls:0},
  providerRequestOutcomeAuthority:'diagnostic_only',
});
assert.equal(timedOut,false);
assert.equal(timeoutOrigin,'none');
assert.equal(providerBudgetMs,null);
assert.equal(blockingStage,'none');
assert.deepEqual(phaseDiagnostics.metadata,{
  requestCount:1,twoXx:1,threeXx:0,fourXx:0,fiveXx:0,networkErrorCount:0,
  networkFailureKinds:{dns:0,tls:0,timeout:0,connection:0,invalid_request:0,unknown:0},
  syntheticFixtureFallbackCount:1,durationMs:0,maxDurationMs:0,
});
assert.equal(phaseDiagnostics.player.requestCount,2);
assert.equal(phaseDiagnostics.player.twoXx,1);
assert.equal(phaseDiagnostics.player.fourXx,1);
assert.equal(phaseDiagnostics.media.networkErrorCount,1);
assert.equal(phaseDiagnostics.media.networkFailureKinds.unknown,1);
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
assert.deepEqual(diagnosticSummary(null).providerNetworkFailureKinds,
 {dns:0,tls:0,timeout:0,connection:0,invalid_request:0,unknown:0});
// Actual provider worker emits sanitized error_code on non-HTTP fetch failures.
// Classify into fixed diagnostic enums only. Network, WAF/HTTP and invalid
// request are separate causal layers; no raw code, URL, host or secret leaks.
const kinds=diagnosticSummary({
 ok:true,stream_count:0,
 network_observations:[
  {status:200,infrastructure:false,content_type:'application/json'},
  {status:403,infrastructure:false,error_code:'ENOTFOUND'},
  {status:429,infrastructure:false,error_code:'UND_ERR_CONNECT_TIMEOUT'},
  {status:null,infrastructure:false,error_code:'EAI_AGAIN',
   url:'https://PRIVATE.example/?token=SECRET'},
  {status:null,infrastructure:false,error_code:'ENOTFOUND'},
  {status:null,infrastructure:false,error_code:'CERT_HAS_EXPIRED'},
  {status:null,infrastructure:false,error_code:'UND_ERR_CONNECT_TIMEOUT'},
  {status:null,infrastructure:false,error_code:'ETIMEDOUT'},
  {status:null,infrastructure:false,error_code:'ECONNRESET'},
  {status:null,infrastructure:false,error_code:'NUVIO_INVALID_REQUEST_ARGUMENT'},
  {status:null,infrastructure:false,error_code:'https://PRIVATE.example/?token=SECRET'},
  {status:null,infrastructure:true,error_code:'EAI_AGAIN'},
 ],
});
assert.deepEqual(kinds.providerHttpOutcomeCounts,
 {twoXx:1,threeXx:0,fourXx:2,fiveXx:0,networkError:8});
assert.deepEqual(kinds.providerNetworkFailureKinds,
 {dns:2,tls:1,timeout:2,connection:1,invalid_request:1,unknown:1});
assert.deepEqual(Object.keys(kinds.providerNetworkFailureKinds).sort(),
 ['connection','dns','invalid_request','timeout','tls','unknown'].sort());
for(const secret of ['PRIVATE','SECRET','https://','token=','ENOTFOUND',
 'CERT_HAS_EXPIRED','UND_ERR_CONNECT_TIMEOUT']){
 assert(!JSON.stringify(kinds).includes(secret),'raw network error leaked: '+secret);
}
assert.equal(kinds.providerRequestOutcomeAuthority,'diagnostic_only');
// Explicit provider-budget timeout is a typed diagnostic, never an empty
// success or an undifferentiated worker exception.
const timeout=diagnosticSummary({ok:false,timed_out:true,timeout_origin:'provider_budget',
  provider_budget_ms:25000,stream_count:0,streams:[],network_observations:[]},
  25001,25000);
assert.equal(timeout.timedOut,true);
assert.equal(timeout.timeoutOrigin,'provider_budget');
assert.equal(timeout.providerBudgetMs,25000);
assert.equal(timeout.blockingStage,'provider_timeout');
assert.equal(timeout.workerOk,false);
assert.equal(timeout.durationMs,25001);
assert(!JSON.stringify(timeout).includes('PRIVATE'));
// Fixed phase taxonomy from sanitized observation metadata only.
assert.equal(diagnosticPhase({stage:'player',path_pattern:'/altcha/challenge?pow={value}'}),'challenge');
assert.equal(diagnosticPhase({stage:'player',path_pattern:'/embed/1',response_challenge_kind:'cloudflare_challenge'}),'challenge');
assert.equal(diagnosticPhase({stage:'player',path_pattern:'/streams/ticket'}),'ticket');
assert.equal(diagnosticPhase({stage:'player',path_pattern:'/api/dec-meowtv'}),'decrypt');
assert.equal(diagnosticPhase({stage:'origin_probe',path_pattern:'/?s={value}'}),'search');
assert.equal(diagnosticPhase({stage:'player',path_pattern:'/media/master.m3u8'}),'media');
assert.equal(diagnosticPhase({stage:'search',path_pattern:'/wp-json/wp/v2/tvshows?search={value}'}),'search');
assert.equal(diagnosticPhase({infrastructure:true,stage:'player',path_pattern:'/secret'}),'metadata');
// Sidecar budget mirrors the native harness: canonical default is capped at
// 25s, and only the explicit bounded targeted override can exceed it.
const budgetRoot=fs.mkdtempSync(path.join(os.tmpdir(),'niakvio-budget-'));
try{
  fs.mkdirSync(path.join(budgetRoot,'.github','triggers'),{recursive:true});
  fs.writeFileSync(path.join(budgetRoot,'.github','triggers','nuvio-client-lab.json'),
    JSON.stringify({provider_timeout_ms:30000}),'utf8');
  assert.deepEqual(resolveProviderBudget(budgetRoot,{}),{ms:25000,source:'default_corpus'});
  assert.deepEqual(resolveProviderBudget(budgetRoot,{NIAKVIO_ANDROID_PROVIDER_TIMEOUT_MS:'60000'}),
    {ms:60000,source:'targeted_override'});
  assert.deepEqual(resolveProviderBudget('/nonexistent-root',{}),{ms:25000,source:'default_corpus'});
  for(const invalid of ['0','4999','60001','invalid','-1']){
    assert.throws(()=>resolveProviderBudget(budgetRoot,{NIAKVIO_ANDROID_PROVIDER_TIMEOUT_MS:invalid}),
      /targeted native provider timeout/);
  }
}finally{fs.rmSync(budgetRoot,{recursive:true,force:true});}
console.log('Native enriched vs minimal Node context diagnostic contract passed');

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

// Bounded same-provider retries, first HLS 2xx acceptance and privacy-safe
// bounded host-health memory are exercised without any network or provider.
{
  const sidecar=require('../scripts/native_provider_identity_sidecar.cjs');
  const {hostHash,createHostHealthMemory,isHlsStreamUrl,isHlsObservation,
    findFirstAcceptedHlsStream,classifyProviderAttempt,resolveRetryBudget,
    runProviderAttempts,retryDiagnostic,PROVIDER_ATTEMPT_MAX,
    HOST_HEALTH_MAX_ENTRIES}=sidecar;
  assert.match(hostHash('https://CDN2.example.test/path?token=SECRET'),/^[0-9a-f]{8}$/);
  assert.equal(hostHash('cdn2.example.test'),hostHash('https://cdn2.example.test/x'));
  assert.equal(hostHash('not a host/path'),null);
  const memory=createHostHealthMemory(2);
  memory.recordFailure('a.example.test');
  memory.recordSuccess('b.example.test');
  memory.recordFailure('c.example.test');
  assert.equal(memory.size,2);
  assert.equal(memory.capacity,2);
  assert.equal(memory.isUnhealthy('a.example.test'),false);
  assert.equal(memory.isUnhealthy('c.example.test'),true);
  assert.deepEqual(memory.summary(),{tracked:2,healthy:1,unhealthy:1,capacity:2});
  assert(!JSON.stringify(memory.summary()).includes('example.test'));
  assert.equal(isHlsStreamUrl('https://good.example.test/movie/token/two.m3u8?token=SECRET'),true);
  assert.equal(isHlsStreamUrl('https://good.example.test/movie/token/file.mp4'),false);
  const hlsObs={stage:'media',status:200,host:'good.example.test',
    path_pattern:'/movie/{value}/two.m3u8',
    content_type:'application/vnd.apple.mpegurl',infrastructure:false};
  assert.equal(isHlsObservation(hlsObs),true);
  const failedRow={stage:'player',status:null,host:'bad.example.test',
    path_pattern:'/movie/{value}/one.m3u8',infrastructure:false};
  const streams=[
    {url:'https://bad.example.test/movie/token/one.m3u8'},
    {url:'https://good.example.test/movie/token/two.m3u8'},
    {url:'https://good.example.test/movie/token/file.mp4'},
  ];
  assert.equal(findFirstAcceptedHlsStream(streams,[failedRow,hlsObs]),streams[1]);
  const failedAttempt=classifyProviderAttempt({ok:true,streams:[],network_observations:[failedRow]});
  assert.equal(failedAttempt.retryable,true);
  assert.equal(failedAttempt.acceptedHls2xx,false);
  assert.deepEqual(failedAttempt.failedHostKeys,[hostHash('bad.example.test')]);
  assert.equal(classifyProviderAttempt({ok:true,streams:[],network_observations:[]}).retryable,false);
  const decryptFailure=classifyProviderAttempt({ok:true,streams:[],network_observations:[{
    stage:'player',status:null,host:'decrypt.example.test',
    path_pattern:'/api/dec-meowtv',infrastructure:false,
  }]});
  assert.equal(decryptFailure.retryable,true);
  assert.deepEqual(decryptFailure.failedHostKeys,[hostHash('decrypt.example.test')]);
  const decryptHttp5xx=classifyProviderAttempt({ok:true,streams:[],network_observations:[{
    stage:'player',status:503,host:'decrypt.example.test',
    path_pattern:'/api/dec-meowtv',infrastructure:false,
  }]});
  assert.equal(decryptHttp5xx.retryable,true);
  const decrypt4xx=classifyProviderAttempt({ok:true,streams:[],network_observations:[{
    stage:'player',status:403,host:'decrypt.example.test',
    path_pattern:'/api/dec-meowtv',infrastructure:false,
  }]});
  assert.equal(decrypt4xx.retryable,false);
  const acceptedAttempt=classifyProviderAttempt({ok:true,streams:[streams[1]],network_observations:[hlsObs]});
  assert.equal(acceptedAttempt.acceptedHls2xx,true);
  assert.equal(acceptedAttempt.retryable,false);
  assert.deepEqual(acceptedAttempt.succeededHostKeys,[hostHash('good.example.test')]);
  assert.deepEqual(resolveRetryBudget(60000),
    {attemptBudgetMs:60000,totalBudgetMs:120000,maxAttempts:PROVIDER_ATTEMPT_MAX});
  assert.equal(resolveRetryBudget(25000).totalBudgetMs,50000);
  const failingRunner=(host,log=[])=>{
    log.push(host);
    return {worker:{ok:true,streams:[],network_observations:[{
      stage:'player',status:null,host,path_pattern:'/movie/{value}/bigtits.m3u8',infrastructure:false,
    }]},durationMs:10};
  };
  const calls=[];
  const earlyStop=runProviderAttempts(t=>failingRunner('cdn2.example.test',calls),
    {providerBudgetMs:60000,hostHealth:createHostHealthMemory()});
  assert.equal(calls.length,2);
  assert.equal(earlyStop.attempts,2);
  assert.equal(earlyStop.stopReason,'same_unhealthy_host');
  assert.equal(earlyStop.acceptedHls2xx,false);
  assert.equal(earlyStop.hostHealthSummary.tracked,1);
  assert(!JSON.stringify({log:retryDiagnostic(earlyStop),health:earlyStop.hostHealthSummary})
    .includes('cdn2.example.test'));
  let mixedCalls=0;
  const mixedHosts=runProviderAttempts(()=>{
    mixedCalls++;
    if(mixedCalls===1)return {worker:{ok:true,streams:[],network_observations:[{
      stage:'player',status:null,host:'decrypt.example.test',
      path_pattern:'/api/dec-meowtv',infrastructure:false,
    }]},durationMs:10};
    if(mixedCalls===2)return {worker:{ok:true,streams:[],network_observations:[
      {stage:'challenge',status:403,host:'decrypt.example.test',
        path_pattern:'/api/dec-meowtv',infrastructure:false},
      {stage:'player',status:503,host:'other.example.test',
        path_pattern:'/api/dec-meowtv',infrastructure:false},
    ]},durationMs:10};
    return {worker:{ok:true,streams:[],network_observations:[{
      stage:'player',status:503,host:'third.example.test',
      path_pattern:'/api/dec-meowtv',infrastructure:false,
    }]},durationMs:10};
  },{providerBudgetMs:60000,hostHealth:createHostHealthMemory()});
  assert.equal(mixedCalls,3);
  assert.equal(mixedHosts.attempts,3);
  assert.equal(mixedHosts.stopReason,'max_attempts');
  const successMemory=createHostHealthMemory();
  successMemory.recordFailure('recovered.example.test');
  const successRun=runProviderAttempts(()=>({worker:{ok:true,streams:[],network_observations:[
    {stage:'challenge',status:200,host:'recovered.example.test',
      path_pattern:'/api/challenge',infrastructure:false},
    {stage:'player',status:503,host:'failed.example.test',
      path_pattern:'/api/dec-meowtv',infrastructure:false},
  ]},durationMs:10}),{providerBudgetMs:60000,hostHealth:successMemory,maxAttempts:1});
  assert.equal(successRun.stopReason,'max_attempts');
  assert.equal(successMemory.isUnhealthy('recovered.example.test'),false);
  assert.equal(successMemory.isUnhealthy('failed.example.test'),true);
  assert.deepEqual(successRun.hostHealthSummary,
    {tracked:2,healthy:1,unhealthy:1,capacity:HOST_HEALTH_MAX_ENTRIES});
  let recoveredCalls=0;
  const recovered=runProviderAttempts(()=>{
    recoveredCalls++;
    if(recoveredCalls===1)return failingRunner('bad.example.test');
    return {worker:{ok:true,streams:[streams[1]],network_observations:[hlsObs]},durationMs:10};
  },{providerBudgetMs:60000,hostHealth:createHostHealthMemory()});
  assert.equal(recoveredCalls,2);
  assert.equal(recovered.attempts,2);
  assert.equal(recovered.stopReason,'accepted_hls_2xx');
  assert.equal(recovered.acceptedHls2xx,true);
  assert.deepEqual(recovered.hostHealthSummary,
    {tracked:2,healthy:1,unhealthy:1,capacity:HOST_HEALTH_MAX_ENTRIES});
  let rotatingCalls=0;
  const rotating=runProviderAttempts(()=>{
    rotatingCalls++;
    return failingRunner('host'+rotatingCalls+'.example.test');
  },{providerBudgetMs:60000,hostHealth:createHostHealthMemory()});
  assert.equal(rotatingCalls,PROVIDER_ATTEMPT_MAX);
  assert.equal(rotating.attempts,PROVIDER_ATTEMPT_MAX);
  assert.equal(rotating.stopReason,'max_attempts');
  let now=0;
  const capped=runProviderAttempts(()=>{now+=6000;return failingRunner('slow.example.test');},
    {providerBudgetMs:5000,totalBudgetMs:10000,now:()=>now,maxAttempts:3});
  assert.equal(capped.attempts,1);
  assert.equal(capped.stopReason,'budget_exhausted');
}
console.log('Native identity sidecar bounded retry/HLS-2xx/host-health contract passed');

// Positive native cohort must exercise the correct PUBLISHED catalogue. A
// Webflix/global probe would test a different scope than the VF TV reader.
const workflow=fs.readFileSync(path.join(__dirname,
  '../.github/workflows/brain-native-node-context-differential.yml'),'utf8');
// The real 2026-12-16 published VF Webflix S01E01 source had one native
// MP4/1080p READY stream while enriched Node context returned zero after a
// network error. Keep this exact fixture as the cheaper reproducible contrast.
assert.match(workflow,/provider: webflix\s+fixture: breaking-bad-s01e01\s+manifest: vf\/manifest\.json/);
assert.match(workflow,/provider: mugiwarastream\s+fixture: health-anime-95479-s1e1\s+manifest: vf\/manifest\.json/);
assert.match(workflow,/provider: castle\s+fixture: oppenheimer-2023\s+manifest: manifest\.json/);
assert.match(workflow,/provider: purstream\s+fixture: health-tv-1396-s1e1\s+manifest: vf\/manifest\.json/);
assert(workflow.includes('MANIFEST_PATH: ${{ matrix.manifest }}'));
assert(workflow.includes('--root . --manifest "$MANIFEST_PATH"'));
// New source-metadata probes use the exact media-positive fixtures from
// #49885582873. They diagnose provider-owned identity without mutating JS.
const positiveSourceScopes=[
 ['french-manga','health-anime-95479-s1e1','vf/manifest.json'],
 ['kurage','black-clover-2017-s01e01','manifest.json'],
 ['neko-sama','high-school-of-the-dead-2010-s01e01','vf/manifest.json'],
 ['papadustream','health-anime-95479-s1e1','vf/manifest.json'],
 ['papadustream','health-movie-157336','vf/manifest.json'],
 ['papadustream','health-tv-1396-s1e1','vf/manifest.json'],
 ['meowtv','health-movie-19995','manifest.json'],
 ['nakios','health-tv-1396-s1e1','vf/manifest.json'],
 ['movix-fr','health-movie-157336','vf/manifest.json'],
];
for(const [provider,fixture,manifest] of positiveSourceScopes){
 const block='          - provider: '+provider+'\n            fixture: '+fixture+
   '\n            manifest: '+manifest;
 assert(workflow.includes(block),provider+' exact positive source scope missing');
}
const rows=[...workflow.matchAll(/^          - provider: ([a-z0-9-]+)\n            fixture: ([a-z0-9-]+)\n            manifest: (.+)$/gm)];
assert.equal(rows.length,13,'matrix should include 4 regression rows and 9 metadata rows');
assert.equal(new Set(rows.map(x=>x[1]+'|'+x[2]+'|'+x[3])).size,rows.length);
// Every matrix scope must name a manifest that actually publishes the provider.
// France-only providers live in vf/manifest.json; a stale Global manifest path
// makes the diagnostic fail before probing and gives no Brain evidence.
const manifestRows=new Map();
for(const manifest of ['manifest.json','vf/manifest.json']){
 const doc=JSON.parse(fs.readFileSync(path.join(__dirname,'..',manifest),'utf8'));
 manifestRows.set(manifest,new Set((doc.scrapers||[]).map(row=>String(row.id||'').toLowerCase())));
}
for(const [provider,fixture,manifest] of rows.map(x=>[x[1],x[2],x[3]])){
 assert(manifestRows.has(manifest),provider+' unknown manifest '+manifest);
 assert(manifestRows.get(manifest).has(provider),
   provider+' fixture '+fixture+' is not published in '+manifest);
}
for(const field of ['node_source_identity_matches=','node_source_identity_unknown=',
 'node_source_identity_contradictions=','proof_authority=false']){
 assert(workflow.includes(field),'source metadata witness missing: '+field);
}
assert(workflow.includes('matrix.provider }}-${{ matrix.fixture }}-${{ github.run_id }}'));
console.log('Native Node source metadata: 13 exact scopes, no identity proof promotion');
