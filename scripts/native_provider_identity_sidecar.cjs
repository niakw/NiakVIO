#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const crypto = require('node:crypto');
const { spawnSync } = require('node:child_process');
const { canonicalFixture } = require('./native_corpus_fixture_resolution.cjs');
const { compareNodeContexts } = require('./native_identity_context_relation.cjs');
const { positiveDuration } = require('./native_title_duration_fallback.cjs');
const { compareCatalogueIdentity } = require('./canonical_media_identity.cjs');
const {
  buildWorkerContext,
  parseWorkerOutput,
  resolveProvider,
} = require('./nuvio_client_lab.cjs');

const SHA40=/^[0-9a-f]{40}$/;
const SHA64=/^[0-9a-f]{64}$/;
const PROVIDER_BUDGET_DEFAULT_MS=25_000;
const PROVIDER_BUDGET_MIN_MS=5_000;
const PROVIDER_BUDGET_MAX_DEFAULT_MS=25_000;
const PROVIDER_BUDGET_MAX_TARGETED_MS=60_000;
const PROVIDER_ATTEMPT_MAX=3;
const PROVIDER_TOTAL_BUDGET_FACTOR=2;
const PROVIDER_TOTAL_BUDGET_MAX_MS=120_000;
const HOST_HEALTH_MAX_ENTRIES=32;
const HLS_MIME_TYPES=Object.freeze([
  'application/vnd.apple.mpegurl','application/x-mpegurl',
  'audio/mpegurl','audio/x-mpegurl',
]);
const OBSERVATION_PHASES=Object.freeze([
  'metadata','challenge','ticket','search','episode','player','media','decrypt',
  'content_lookup','origin_probe','other',
]);
function sha256(value){return crypto.createHash('sha256').update(value).digest('hex')}
function canonicalResourcePath(pathname){
  // Keep stable route/episode segments; normalize only clearly ephemeral
  // signed tokens (long mixed alphanumeric segments or 10+ digit Unix
  // timestamps). Query strings are already excluded by URL.pathname.
  return String(pathname||'').split('/').map(segment=>{
    const signed=segment.length>=16&&/^[A-Za-z0-9_-]+$/.test(segment)
      &&/[A-Za-z]/.test(segment)&&/[0-9]/.test(segment);
    const timestamp=segment.length>=10&&/^[0-9]+$/.test(segment);
    return signed||timestamp?'~signed':segment;
  }).join('/');
}
function streamResourceSha256(value){
  try{
    const url=new URL(String(value||'').trim());
    if(url.protocol!=='http:'&&url.protocol!=='https:')return '';
    return sha256(url.origin+canonicalResourcePath(url.pathname));
  }catch(_error){return '';}
}
function resolveProviderBudget(root,env=process.env){
  // Mirror the native TV harness budget: a bounded targeted override, or the
  // canonical lab budget capped at 25s for ordinary corpus runs.
  const raw=String(env?.NIAKVIO_ANDROID_PROVIDER_TIMEOUT_MS||'').trim();
  if(raw){
    if(!/^\d+$/.test(raw))throw new Error('targeted native provider timeout must be an integer in milliseconds');
    const parsed=Number(raw);
    if(parsed<PROVIDER_BUDGET_MIN_MS||parsed>PROVIDER_BUDGET_MAX_TARGETED_MS)
      throw new Error('targeted native provider timeout must be between 5000 and 60000 ms');
    return {ms:parsed,source:'targeted_override'};
  }
  let configured=PROVIDER_BUDGET_DEFAULT_MS;
  try{
    const configPath=path.join(root,'.github','triggers','nuvio-client-lab.json');
    if(fs.existsSync(configPath)){
      const config=JSON.parse(fs.readFileSync(configPath,'utf8'));
      const rawConfig=Number(config?.provider_timeout_ms);
      if(Number.isFinite(rawConfig)&&rawConfig>0)configured=rawConfig;
    }
  }catch(_error){configured=PROVIDER_BUDGET_DEFAULT_MS}
  const bounded=Math.max(PROVIDER_BUDGET_MIN_MS,
    Math.min(Math.trunc(configured),PROVIDER_BUDGET_MAX_DEFAULT_MS));
  return {ms:bounded,source:'default_corpus'};
}
function parseArgs(argv){
  const out={};
  for(let i=0;i<argv.length;i++){
    const key=argv[i];
    if(!key.startsWith('--')) throw new Error('unexpected argument: '+key);
    const value=argv[++i];
    if(value==null) throw new Error('missing value for '+key);
    out[key.slice(2).replace(/-/g,'_')]=value;
  }
  return out;
}
function findFixture(value, slug){
  if(Array.isArray(value)){
    for(const row of value){const found=findFixture(row,slug);if(found)return found}
    return null;
  }
  if(!value||typeof value!=='object')return null;
  if(String(value.slug||'')===slug && value.fixture && typeof value.fixture==='object')return value.fixture;
  for(const row of Object.values(value)){const found=findFixture(row,slug);if(found)return found}
  return null;
}
function safeReason(value){
  const raw=String(value||'').trim().toLowerCase();
  return /^[a-z0-9_:-]{1,80}$/.test(raw)?raw:'unknown';
}
function workerContext(fixture, mode='enriched'){
  if(!['enriched','minimal'].includes(mode))throw new Error('invalid sidecar context mode');
  const context=buildWorkerContext('tv',fixture,{
    locale:'fr-FR',languages:['fr-FR','fr'],max_settings_profiles:mode==='minimal'?1:4,
    max_fetches:120,max_response_bytes:5*1024*1024,max_total_response_bytes:24*1024*1024,
    max_distinct_hosts:20,max_redirects:5,
  });
  // buildWorkerContext caps max_fetches at 60 for the corpus lab. The TV
  // plugin runtime has no fetch-count cap, so a provider that needs more
  // bounded requests (frembed: provider + media probes) must not be cut off
  // here and reported as a false zero-stream result. Wall time stays bounded
  // by the provider budget.
  context.networkLimits.maxFetches=120;
  if(mode==='minimal'){
    // The production TV client receives positional identity, not a fully
    // populated Node fixture context or a synthetic TMDB fallback. This
    // *minimal Node probe* is still NOT an official-client playback test.
    delete context.fixtureMetadata;
    context.maxSettingsProfiles=1;
    context.singleProfileZeroStreamPreflight=true;
    context.settings={};
  }
  return context;
}
function boundedRuntimeMs(value){
  // Diagnostic-only wall time: never infer playback, identity or transport cause.
  if(typeof value!=='number'||!Number.isFinite(value)||value<0)return null;
  return Math.min(180000,Math.max(0,Math.round(value)));
}
function boundedPhaseDuration(value){
  if(typeof value!=='number'||!Number.isFinite(value)||value<0)return 0;
  return Math.min(180000,Math.round(value));
}
function emptyPhaseRow(){
  return {
    requestCount:0,twoXx:0,threeXx:0,fourXx:0,fiveXx:0,networkErrorCount:0,
    networkFailureKinds:{dns:0,tls:0,timeout:0,connection:0,invalid_request:0,unknown:0},
    syntheticFixtureFallbackCount:0,durationMs:0,maxDurationMs:0,
  };
}
function emptyPhaseDiagnostics(){
  const out={};
  for(const phase of OBSERVATION_PHASES)out[phase]=emptyPhaseRow();
  return out;
}
function diagnosticPhase(row){
  // Use only pre-sanitized observation taxonomy plus path-shape hints. Never
  // return the raw path, host, URL, query value or body.
  if(row?.infrastructure===true||row?.synthetic_fixture_fallback===true)return 'metadata';
  if(typeof row?.response_challenge_kind==='string'&&row.response_challenge_kind.trim())
    return 'challenge';
  const pattern=String(row?.path_pattern||'').toLowerCase();
  if(/altcha|challenge|captcha|turnstile|proof[-_]of[-_]work/.test(pattern))return 'challenge';
  if(/dec-meowtv|(?:^|\/)(?:decrypt|dec-)[a-z0-9_-]*/.test(pattern))return 'decrypt';
  if(/(?:^|\/)tickets?(?:\/|$|\?)/.test(pattern))return 'ticket';
  if(/[?&]s=\{value\}/.test(pattern))return 'search';
  if(/\.(?:m3u8|mpd)(?:\?|$)/.test(pattern))return 'media';
  const stage=String(row?.stage||'').toLowerCase();
  return OBSERVATION_PHASES.includes(stage)&&stage!=='metadata'?stage:'other';
}
function buildPhaseDiagnostics(rows){
  const phases=emptyPhaseDiagnostics();
  for(const row of rows){
    const phase=diagnosticPhase(row);
    const entry=phases[phase];
    entry.requestCount=Math.min(80,entry.requestCount+1);
    const duration=boundedPhaseDuration(row?.duration_ms);
    entry.durationMs=Math.min(180000,entry.durationMs+duration);
    entry.maxDurationMs=Math.max(entry.maxDurationMs,duration);
    if(row?.synthetic_fixture_fallback===true)
      entry.syntheticFixtureFallbackCount=Math.min(80,entry.syntheticFixtureFallbackCount+1);
    const status=row?.status;
    if(Number.isInteger(status)&&status>=200&&status<300)entry.twoXx++;
    else if(Number.isInteger(status)&&status>=300&&status<400)entry.threeXx++;
    else if(Number.isInteger(status)&&status>=400&&status<500)entry.fourXx++;
    else if(Number.isInteger(status)&&status>=500&&status<600)entry.fiveXx++;
    else {
      entry.networkErrorCount++;
      const kind=boundedNetworkFailureKind(row?.error_code);
      entry.networkFailureKinds[kind]++;
    }
  }
  return phases;
}
function safeTimeoutOrigin(value){
  const raw=String(value||'').trim().toLowerCase();
  return raw==='provider_budget'||raw==='none'?raw:'unknown';
}
function normalizedTimeoutOrigin(worker){
  if(worker?.timed_out!==true)return 'none';
  const origin=safeTimeoutOrigin(worker?.timeout_origin);
  return origin==='unknown'?'provider_budget':origin;
}
function phaseLogSummary(phases){
  return OBSERVATION_PHASES
    .filter(phase=>phases?.[phase]?.requestCount>0)
    .map(phase=>{
      const p=phases[phase];
      return phase+':'+p.requestCount+'/'+p.twoXx+'/'+p.threeXx+'/'+p.fourXx+'/'+
        p.fiveXx+'/'+p.networkErrorCount+'/'+p.durationMs;
    }).join(',')||'none';
}
function timeoutWorkerResult(budgetMs){
  // A killed worker has no health-result payload. Keep the timeout explicit
  // and non-authoritative instead of throwing away the diagnostic snapshot.
  return {
    ok:false,timed_out:true,timeout_origin:'provider_budget',provider_budget_ms:budgetMs,
    error_code:'SIDECAR_PROVIDER_TIMEOUT',error:'provider worker exceeded '+budgetMs+' ms',
    stream_count:0,raw_stream_count:0,streams:[],network_observations:[],
    environment_context:{settings_profiles_tested:0,selected_settings_profile:'unknown'},
  };
}
function timedRunWorker(root,snapshot,fixture,mode,budgetMs){
  const started=process.hrtime.bigint();
  const worker=runWorker(root,snapshot,fixture,mode,budgetMs);
  return {worker,durationMs:boundedRuntimeMs(Number(process.hrtime.bigint()-started)/1e6)};
}
// Transport-class attribution from the disposable same-byte Node worker.
// Never persist/print raw error.code, error.message, host or media URL; only
// these fixed taxonomy keys may reach Brain. A networkError is not a
// provider-extractor failure, and a 403/429 is an HTTP/WAF observation.
function boundedNetworkFailureKind(raw){
  const code=String(raw||'').trim().toUpperCase();
  if(['ENOTFOUND','EAI_AGAIN','EAI_NODATA','EAI_FAIL'].includes(code))return 'dns';
  if(['CERT_HAS_EXPIRED','ERR_TLS_CERT_ALTNAME_INVALID',
      'UNABLE_TO_VERIFY_LEAF_SIGNATURE','SELF_SIGNED_CERT_IN_CHAIN',
      'DEPTH_ZERO_SELF_SIGNED_CERT','ERR_SSL_WRONG_VERSION_NUMBER'].includes(code))return 'tls';
  if(['ETIMEDOUT','UND_ERR_CONNECT_TIMEOUT','UND_ERR_HEADERS_TIMEOUT',
      'UND_ERR_BODY_TIMEOUT','ERR_TIMEOUT'].includes(code))return 'timeout';
  if(['ECONNREFUSED','ECONNRESET','EHOSTUNREACH','ENETUNREACH',
      'EPIPE','UND_ERR_SOCKET','UND_ERR_DESTROYED'].includes(code))return 'connection';
  if(['NUVIO_INVALID_REQUEST_ARGUMENT','ERR_INVALID_URL'].includes(code))return 'invalid_request';
  return 'unknown';
}
function diagnosticSummary(worker,durationMs,budgetMs){
  const rows=Array.isArray(worker?.network_observations)?worker.network_observations.slice(0,80):[];
  const context=worker?.environment_context||{};
  const timedOut=worker?.timed_out===true;
  const timeoutOrigin=normalizedTimeoutOrigin(worker);
  const rawBudget=Number.isInteger(budgetMs)?budgetMs:Number(worker?.provider_budget_ms);
  const providerBudgetMs=Number.isInteger(rawBudget)&&rawBudget>=PROVIDER_BUDGET_MIN_MS
    &&rawBudget<=PROVIDER_BUDGET_MAX_TARGETED_MS?rawBudget:null;
  const phaseDiagnostics=buildPhaseDiagnostics(rows);
  const streamCount=Math.max(0,Number(worker?.stream_count)||0);
  const blockingStage=timedOut?'provider_timeout':worker?.ok!==true?'provider_error':
    (streamCount>0?'none':'provider_returned_zero');
  // The official TV corpus sometimes extracts and displays multiple streams
  // while both same-byte Node contexts return zero. Preserve *only* bounded
  // HTTP outcome classes so Brain can distinguish invocation/route gaps from
  // WAF/transport failures; never retain URL, host, path, headers or bodies.
  const sourceRequests=rows.filter(row=>row&&row.infrastructure!==true);
  const buckets={twoXx:0,threeXx:0,fourXx:0,fiveXx:0,networkError:0};
  const failures={dns:0,tls:0,timeout:0,connection:0,invalid_request:0,unknown:0};
  let htmlTwoXx=0, jsonTwoXx=0, hlsTwoXx=0;
  for(const row of sourceRequests){
    const status=row.status;
    if(Number.isInteger(status)&&status>=200&&status<300){
      buckets.twoXx++;
      const mime=String(row.content_type||'').trim().toLowerCase().split(';',1)[0];
      if(mime==='text/html'||mime==='application/xhtml+xml')htmlTwoXx++;
      else if(mime==='application/json'||mime.endsWith('+json'))jsonTwoXx++;
      else if(mime==='application/vnd.apple.mpegurl'||mime==='application/x-mpegurl')hlsTwoXx++;
    }else if(Number.isInteger(status)&&status>=300&&status<400)buckets.threeXx++;
    else if(Number.isInteger(status)&&status>=400&&status<500)buckets.fourXx++;
    else if(Number.isInteger(status)&&status>=500&&status<600)buckets.fiveXx++;
    else {
      buckets.networkError++;
      failures[boundedNetworkFailureKind(row.error_code)]++;
    }
  }
  return {
    workerOk:worker?.ok===true,
    streamCount,
    selectedSettingsProfile:safeReason(context.selected_settings_profile||'unknown'),
    settingsProfilesTested:Math.max(0,Math.min(12,Number(context.settings_profiles_tested)||0)),
    syntheticTmdbFallbackCount:rows.filter(x=>x&&x.synthetic_fixture_fallback===true).length,
    providerRequestCount:sourceRequests.length,
    providerHttpOutcomeCounts:buckets,
    providerNetworkFailureKinds:failures,
    providerTwoXxContentTypes:{html:htmlTwoXx,json:jsonTwoXx,hls:hlsTwoXx},
    providerRequestOutcomeAuthority:'diagnostic_only',
    timedOut,
    timeoutOrigin,
    providerBudgetMs,
    blockingStage,
    phaseDiagnostics,
    ...(durationMs===undefined?{}:{durationMs:boundedRuntimeMs(durationMs)}),
  };
}
// Bounded same-provider retries need a privacy-safe memory of media-host
// health. Only an 8-hex SHA-256 prefix of the lowercase hostname is retained;
// raw hosts, URLs, tokens, headers and bodies never enter this memory or its
// diagnostic summary.
function hostHash(value){
  const raw=String(value==null?'':value).trim().toLowerCase();
  if(!raw)return null;
  let hostname=raw;
  if(/^https?:\/\//i.test(raw)){
    try{hostname=new URL(raw).hostname.toLowerCase();}catch(_error){return null;}
  }else{
    hostname=hostname.replace(/\.$/,'');
    if(hostname.startsWith('[')&&hostname.includes(']'))hostname=hostname.slice(1,hostname.indexOf(']'));
    else if(/^[^:]+:\d+$/.test(hostname))hostname=hostname.slice(0,hostname.lastIndexOf(':'));
  }
  if(!hostname||hostname.length>253||/[\s/@?#\\]/.test(hostname))return null;
  return sha256(hostname).slice(0,8);
}
function hostHealthKey(value){
  const raw=String(value==null?'':value).trim().toLowerCase();
  return /^[0-9a-f]{8}$/.test(raw)?raw:hostHash(raw);
}
function createHostHealthMemory(maxEntries=HOST_HEALTH_MAX_ENTRIES){
  const limit=Number.isInteger(maxEntries)?Math.max(1,Math.min(128,maxEntries)):HOST_HEALTH_MAX_ENTRIES;
  const entries=new Map();
  function upsert(key,healthy){
    const previous=entries.get(key);
    if(previous)entries.delete(key);
    const entry=previous||{healthy:false,successes:0,failures:0};
    if(healthy){entry.healthy=true;entry.successes=Math.min(1000000,entry.successes+1);}
    else{entry.healthy=false;entry.failures=Math.min(1000000,entry.failures+1);}
    entries.set(key,entry);
    while(entries.size>limit){
      const oldest=entries.keys().next().value;
      if(oldest===undefined)break;
      entries.delete(oldest);
    }
  }
  return Object.freeze({
    get capacity(){return limit},
    get size(){return entries.size},
    isUnhealthy(value){
      const key=hostHealthKey(value);
      const entry=key?entries.get(key):null;
      return Boolean(entry&&entry.healthy===false);
    },
    recordSuccess(value){
      const key=hostHealthKey(value);
      if(!key)return null;
      upsert(key,true);
      return key;
    },
    recordFailure(value){
      const key=hostHealthKey(value);
      if(!key)return null;
      upsert(key,false);
      return key;
    },
    summary(){
      let healthy=0,unhealthy=0;
      for(const entry of entries.values()){
        if(entry.healthy)healthy++;else unhealthy++;
      }
      return {tracked:entries.size,healthy,unhealthy,capacity:limit};
    },
  });
}
function isHlsStreamUrl(value){
  const address=String(value==null?'':value).trim();
  if(!address||address.length>8192)return false;
  try{
    const parsed=new URL(address);
    return (parsed.protocol==='https:'||parsed.protocol==='http:')
      &&/\.m3u8$/i.test(parsed.pathname.replace(/\/+$/,''));
  }catch(_error){return false;}
}
function isHlsObservation(row){
  if(!row||typeof row!=='object'||row.infrastructure===true||row.synthetic_fixture_fallback===true)
    return false;
  const mime=String(row.content_type||'').trim().toLowerCase().split(';',1)[0];
  if(HLS_MIME_TYPES.includes(mime))return true;
  if(String(row.media_observation?.signature||'').toLowerCase()==='hls')return true;
  return /\.m3u8(?:$|[?#])/i.test(String(row.path_pattern||''));
}
function observationPathMatchesStream(row,address){
  let pathname='';
  try{pathname=new URL(address).pathname.toLowerCase();}catch(_error){return false;}
  const pattern=String(row.path_pattern||'').toLowerCase().split('?',1)[0];
  const patternLast=pattern.split('/').filter(Boolean).pop()||'';
  const streamLast=pathname.split('/').filter(Boolean).pop()||'';
  if(!patternLast||patternLast.includes('{'))return true;
  return !streamLast||patternLast===streamLast;
}
function findFirstAcceptedHlsStream(streams,observations){
  // Accept only the first provider-ordered HLS stream with an observed 2xx
  // HLS response on the same hashed host. Never infer a response from URL
  // shape alone, and never retain raw observations in the returned stream.
  const rows=Array.isArray(observations)?observations.slice(0,80):[];
  for(const stream of Array.isArray(streams)?streams.slice(0,40):[]){
    const address=String(stream&&stream.url||'').trim();
    if(!isHlsStreamUrl(address))continue;
    const key=hostHash(address);
    if(!key)continue;
    const accepted=rows.some(row=>{
      if(!row||!Number.isInteger(row.status)||row.status<200||row.status>=300)return false;
      if(row.infrastructure===true||row.synthetic_fixture_fallback===true)return false;
      if(!isHlsObservation(row))return false;
      if(hostHash(row.host)!==key)return false;
      return observationPathMatchesStream(row,address);
    });
    if(accepted)return stream;
  }
  return null;
}
function isRetryableTransportObservation(row){
  // A transport-zero outcome can fail before any media URL is reached, for
  // example the decrypt endpoint answering 5xx or timing out. Retry only
  // transport-shaped failures (5xx or no HTTP response), never 3xx/4xx or an
  // invalid-request marker.
  if(!row||typeof row!=='object'||row.infrastructure===true||row.synthetic_fixture_fallback===true)
    return false;
  if(Number.isInteger(row.status))return row.status>=500&&row.status<600;
  if(row.status!==null&&row.status!==undefined)return false;
  const code=String(row.error_code||'').trim().toUpperCase();
  if(code==='NUVIO_INVALID_REQUEST_ARGUMENT'||code==='ERR_INVALID_URL')return false;
  return true;
}
function classifyProviderAttempt(worker){
  const streams=Array.isArray(worker?.streams)?worker.streams.slice(0,40):[];
  const observations=Array.isArray(worker?.network_observations)
    ?worker.network_observations.slice(0,80):[];
  const acceptedHlsStream=findFirstAcceptedHlsStream(streams,observations);
  const hlsStreamCount=streams.filter(stream=>isHlsStreamUrl(stream?.url)).length;
  const sourceObservations=observations.filter(row=>row&&typeof row==='object'
    &&row.infrastructure!==true&&row.synthetic_fixture_fallback!==true);
  const failedObservations=sourceObservations.filter(isRetryableTransportObservation);
  const failedHostKeys=[...new Set(failedObservations.map(row=>hostHash(row.host)).filter(Boolean))];
  const succeededHostKeys=[...new Set(sourceObservations
    .filter(row=>Number.isInteger(row.status)&&row.status>=200&&row.status<300)
    .map(row=>hostHash(row.host))
    .concat(acceptedHlsStream?[hostHash(acceptedHlsStream.url)]:[])
    .filter(Boolean))];
  const workerTimedOut=worker?.timed_out===true;
  const zeroStreams=streams.length===0;
  const onlyUnacceptedHls=streams.length>0&&hlsStreamCount===streams.length&&!acceptedHlsStream;
  const transportFailure=workerTimedOut||failedObservations.length>0;
  return {
    streams,
    observations,
    acceptedHlsStream:acceptedHlsStream||null,
    acceptedHls2xx:Boolean(acceptedHlsStream),
    hlsStreamCount,
    transportObservationCount:sourceObservations.length,
    transportFailureCount:failedObservations.length,
    failedHostKeys,
    succeededHostKeys,
    workerTimedOut,
    hasStreams:streams.length>0,
    transportFailure,
    retryable:Boolean(transportFailure&&!acceptedHlsStream&&(zeroStreams||onlyUnacceptedHls)),
  };
}
function resolveRetryBudget(providerBudgetMs){
  const budget=Number.isInteger(providerBudgetMs)&&providerBudgetMs>=PROVIDER_BUDGET_MIN_MS
    &&providerBudgetMs<=PROVIDER_BUDGET_MAX_TARGETED_MS
    ?providerBudgetMs:PROVIDER_BUDGET_DEFAULT_MS;
  return {
    attemptBudgetMs:budget,
    totalBudgetMs:Math.min(PROVIDER_TOTAL_BUDGET_MAX_MS,budget*PROVIDER_TOTAL_BUDGET_FACTOR),
    maxAttempts:PROVIDER_ATTEMPT_MAX,
  };
}
function runProviderAttempts(runAttempt,options={}){
  // Retry the exact same provider snapshot/context under a bounded attempt and
  // wall-clock cap. Retry only transport-shaped zero-stream outcomes (any
  // provider phase timeout/5xx, including decrypt) and stop early only when a
  // host that failed in this attempt is already unhealthy. Record every
  // observed 2xx host as healthy. The accepted outcome is the first
  // provider-ordered HLS 2xx.
  const providerBudgetMs=Number.isInteger(options.providerBudgetMs)
    ?options.providerBudgetMs:PROVIDER_BUDGET_DEFAULT_MS;
  const retryBudget=resolveRetryBudget(providerBudgetMs);
  const maxAttempts=Number.isInteger(options.maxAttempts)
    ?Math.max(1,Math.min(PROVIDER_ATTEMPT_MAX,options.maxAttempts)):PROVIDER_ATTEMPT_MAX;
  const hostHealth=options.hostHealth||createHostHealthMemory();
  const clock=typeof options.now==='function'?options.now:()=>Date.now();
  const startedAt=clock();
  const totalBudgetMs=Number.isFinite(options.totalBudgetMs)
    ?Math.max(PROVIDER_BUDGET_MIN_MS,Math.floor(options.totalBudgetMs))
    :retryBudget.totalBudgetMs;
  const deadlineAtMs=Number.isFinite(options.deadlineAtMs)
    ?options.deadlineAtMs:startedAt+totalBudgetMs;
  let attempts=0,lastRun=null,acceptedHls2xx=false,stopReason='budget_exhausted';
  const attemptLog=[];
  if(typeof runAttempt!=='function')stopReason='invalid_runner';
  else for(let attempt=1;attempt<=maxAttempts;attempt++){
    const remaining=deadlineAtMs-clock();
    if(remaining<PROVIDER_BUDGET_MIN_MS){stopReason='budget_exhausted';break;}
    const attemptBudgetMs=Math.max(PROVIDER_BUDGET_MIN_MS,
      Math.min(providerBudgetMs,Math.floor(remaining)));
    const run=runAttempt(attemptBudgetMs);
    attempts=attempt;
    lastRun=run||{worker:timeoutWorkerResult(providerBudgetMs),durationMs:null};
    const analysis=classifyProviderAttempt(lastRun.worker);
    acceptedHls2xx=analysis.acceptedHls2xx;
    const previouslyUnhealthyHost=analysis.failedHostKeys.some(key=>hostHealth.isUnhealthy(key));
    for(const key of analysis.succeededHostKeys)hostHealth.recordSuccess(key);
    if(analysis.acceptedHls2xx){
      hostHealth.recordSuccess(hostHash(analysis.acceptedHlsStream?.url));
    }else{
      for(const key of analysis.failedHostKeys)hostHealth.recordFailure(key);
    }
    attemptLog.push({
      attempt,
      durationMs:boundedRuntimeMs(lastRun.durationMs),
      workerOk:lastRun.worker?.ok===true,
      timedOut:lastRun.worker?.timed_out===true,
      streamCount:analysis.streams.length,
      hlsStreamCount:analysis.hlsStreamCount,
      acceptedHls2xx:analysis.acceptedHls2xx,
      transportFailureCount:analysis.transportFailureCount,
      previouslyUnhealthyHost,
    });
    if(analysis.acceptedHls2xx){stopReason='accepted_hls_2xx';break;}
    if(!analysis.transportFailure){
      stopReason=analysis.hasStreams
        ?(analysis.hlsStreamCount>0?'streams_without_transport_failure':'non_hls_streams')
        :'zero_without_transport_failure';
      break;
    }
    if(!analysis.retryable){stopReason='non_retryable';break;}
    if(previouslyUnhealthyHost){stopReason='same_unhealthy_host';break;}
    if(attempt>=maxAttempts){stopReason='max_attempts';break;}
    if(deadlineAtMs-clock()<PROVIDER_BUDGET_MIN_MS){stopReason='budget_exhausted';break;}
  }
  const elapsed=clock()-startedAt;
  return {
    worker:lastRun?.worker||timeoutWorkerResult(providerBudgetMs),
    durationMs:Number.isFinite(elapsed)?Math.max(0,elapsed):null,
    attempts,
    stopReason,
    acceptedHls2xx,
    attemptLog,
    hostHealthSummary:hostHealth.summary(),
  };
}
function retryDiagnostic(run){
  return {
    attempts:Number.isInteger(run?.attempts)?run.attempts:0,
    stopReason:safeReason(run?.stopReason||'unknown'),
    acceptedHls2xx:run?.acceptedHls2xx===true,
    hostHealth:run?.hostHealthSummary||{tracked:0,healthy:0,unhealthy:0,capacity:HOST_HEALTH_MAX_ENTRIES},
    attemptLog:Array.isArray(run?.attemptLog)?run.attemptLog.slice(0,PROVIDER_ATTEMPT_MAX):[],
  };
}
// Read and execute the *same* owned bytes. The old statSync(path) ->
// readFileSync(path) -> child require(path) sequence let path replacement
// invalidate source attestation between checks (CodeQL js/file-system-race).
function readOwnedProviderBytes(root, providerPath){
  const owned=path.join(root,'providers');
  const relative=path.relative(owned,providerPath);
  if(!relative||path.isAbsolute(relative)||path.dirname(relative)!=='.'||
     !relative.endsWith('.js')||relative.startsWith('..')){
    throw new Error('active provider must resolve inside providers/');
  }
  const folder=fs.lstatSync(owned);
  if(!folder.isDirectory()||folder.isSymbolicLink()){
    throw new Error('active provider directory must be owned and not a symlink');
  }
  const fd=fs.openSync(providerPath,fs.constants.O_RDONLY|fs.constants.O_NOFOLLOW);
  try{
    if(!fs.fstatSync(fd).isFile()){
      throw new Error('active provider must be a regular file');
    }
    return fs.readFileSync(fd);
  } finally {fs.closeSync(fd);}
}
// A rotated native fixture loads PUBLISHED bytes while the working tree may
// hold an isolated candidate. Resolve the published manifest and bundle from
// the immutable exact-source Git tree instead of a candidate-mutated worktree.
function gitSourceBlob(root, sourceSha, relative) {
  if(!SHA40.test(sourceSha) ||
      !(relative==='manifest.json' || relative==='vf/manifest.json' ||
        /^providers\/[a-z0-9][a-z0-9_.-]*\.js$/i.test(relative))) {
    throw new Error('invalid published source reference');
  }
  const proc=spawnSync('git',['show',sourceSha+':'+relative],{
    cwd:root,timeout:15000,maxBuffer:12*1024*1024,
  });
  if(proc.error||proc.status!==0||!Buffer.isBuffer(proc.stdout)){
    throw new Error('immutable published source unavailable');
  }
  return proc.stdout;
}
function readPublishedProviderBytes(root, manifestPath, provider, sourceSha) {
  const relativeManifest=path.relative(root,manifestPath).replace(/\\/g,'/');
  if(!['manifest.json','vf/manifest.json'].includes(relativeManifest)){
    throw new Error('unsupported published manifest');
  }
  const manifest=JSON.parse(gitSourceBlob(root,sourceSha,relativeManifest).toString('utf8'));
  const publishedRow=resolveProvider(manifest,provider);
  const publishedPath=path.posix.normalize(path.posix.join(
    path.posix.dirname(relativeManifest),String(publishedRow.filename||'').replace(/\\/g,'/')));
  if(!/^providers\/[a-z0-9][a-z0-9_.-]*\.js$/i.test(publishedPath)){
    throw new Error('published provider escapes canonical provider directory');
  }
  return gitSourceBlob(root,sourceSha,publishedPath);
}
function withPinnedProviderSnapshot(bytes, callback){
  const dir=fs.mkdtempSync(path.join(os.tmpdir(),'niakvio-identity-'));
  try{
    const snapshot=path.join(dir,'provider.js');
    fs.writeFileSync(snapshot,bytes,{flag:'wx',mode:0o600});
    fs.chmodSync(snapshot,0o400);
    return callback(snapshot);
  }finally{fs.rmSync(dir,{recursive:true,force:true});}
}
function runWorker(root, providerPath, fixture, mode='enriched',budgetMs=PROVIDER_BUDGET_DEFAULT_MS){
  if(!Number.isInteger(budgetMs)||budgetMs<PROVIDER_BUDGET_MIN_MS||budgetMs>PROVIDER_BUDGET_MAX_TARGETED_MS)
    throw new Error('invalid sidecar provider budget');
  const context=workerContext(fixture,mode);
  const result=spawnSync(process.execPath,[
    path.join(root,'scripts/provider_worker.cjs'),
    providerPath,JSON.stringify(fixture),JSON.stringify(context),
  ],{
    cwd:root,encoding:'utf8',timeout:budgetMs,maxBuffer:12*1024*1024,
    env:{...process.env},
  });
  if(result.error){
    if(result.error.code==='ETIMEDOUT')return timeoutWorkerResult(budgetMs);
    throw result.error;
  }
  return parseWorkerOutput(result.stdout||'');
}
function sidecarBlockingStage(enriched,rows){
  if(enriched?.timedOut===true)return 'provider_timeout';
  if(enriched?.workerOk!==true)return 'provider_error';
  if(rows.some(row=>row.status==='contradiction'))return 'conflicting_evidence';
  if(rows.some(row=>row.status==='match'))return 'none';
  if(rows.length>0||Number(enriched?.streamCount)>0)return 'stream_identity_unverified';
  return 'provider_returned_zero';
}
// A zero-stream enriched probe is exactly when the minimal TV-like context
// can isolate a harness/fixture dependency. Run at most one bounded probe,
// and never treat its output as official player or content-identity proof.
function shouldProbeMinimal(worker){
  return worker?.ok===true && Array.isArray(worker.streams) && worker.streams.length<=40;
}
function main(){
  const a=parseArgs(process.argv.slice(2));
  const root=path.resolve(a.root||process.cwd());
  const provider=String(a.provider||'').trim().toLowerCase();
  const fixtureSlug=String(a.fixture||'').trim();
  const sourceSha=String(a.source_sha||'').trim().toLowerCase();
  if(!provider||!fixtureSlug||!SHA40.test(sourceSha))throw new Error('provider, fixture and exact source SHA are required');
  const manifestPath=path.resolve(root,a.manifest||'manifest.json');
  if(a.published_source_snapshot!==undefined &&
      !['true','false'].includes(a.published_source_snapshot))
    throw new Error('invalid published snapshot switch');
  const usePublishedSource=a.published_source_snapshot==='true';
  const fixture=canonicalFixture(root,fixtureSlug);
  let providerBytes;
  if(usePublishedSource){
    providerBytes=readPublishedProviderBytes(root,manifestPath,provider,sourceSha);
  }else{
    const manifest=JSON.parse(fs.readFileSync(manifestPath,'utf8'));
    const manifestRow=resolveProvider(manifest,provider);
    const providerPath=path.resolve(path.dirname(manifestPath),String(manifestRow.filename));
    providerBytes=readOwnedProviderBytes(root,providerPath);
  }
  const providerArtifactSha256=sha256(providerBytes);
  const providerBudget=resolveProviderBudget(root,process.env);
  const retryBudget=resolveRetryBudget(providerBudget.ms);
  const hostHealth=createHostHealthMemory();
  const deadlineAtMs=Date.now()+retryBudget.totalBudgetMs;
  // Both enriched and minimal probes run the SAME private, read-only snapshot
  // whose bytes were hashed above; no later path swap can alter the tested code.
  // Each attempt is a fresh worker process on that exact provider snapshot.
  const {worker,minimal,enrichedDurationMs,nodeContextUrlComparison,
    enrichedRetry,minimalRetry}=withPinnedProviderSnapshot(providerBytes,snapshot=>{
    const enrichedRun=runProviderAttempts(
      attemptBudgetMs=>timedRunWorker(root,snapshot,fixture,'enriched',attemptBudgetMs),
      {providerBudgetMs:providerBudget.ms,totalBudgetMs:retryBudget.totalBudgetMs,
        deadlineAtMs,hostHealth});
    const enrichedWorker=enrichedRun.worker;
    const candidateStreams=Array.isArray(enrichedWorker.streams)?enrichedWorker.streams:[];
    let minimalResult=null;
    let minimalRunDiagnostic=null;
    let contextRelation=compareNodeContexts(candidateStreams,null,false);
    if(shouldProbeMinimal(enrichedWorker)){
      try{
        const minimalRun=runProviderAttempts(
          attemptBudgetMs=>timedRunWorker(root,snapshot,fixture,'minimal',attemptBudgetMs),
          {providerBudgetMs:providerBudget.ms,totalBudgetMs:retryBudget.totalBudgetMs,
            deadlineAtMs,hostHealth});
        minimalResult=diagnosticSummary(minimalRun.worker,minimalRun.durationMs,providerBudget.ms);
        minimalRunDiagnostic=retryDiagnostic(minimalRun);
        contextRelation=compareNodeContexts(candidateStreams,minimalRun.worker.streams,minimalRun.worker.ok===true);
      }catch(_error){minimalResult=diagnosticSummary({ok:false},null,providerBudget.ms);
        minimalRunDiagnostic={attempts:0,stopReason:'worker_error',acceptedHls2xx:false,
          hostHealth:hostHealth.summary(),attemptLog:[]};
        contextRelation=compareNodeContexts(candidateStreams,[],false);}
    }
    return {worker:enrichedWorker,minimal:minimalResult,enrichedDurationMs:enrichedRun.durationMs,
      nodeContextUrlComparison:contextRelation,
      enrichedRetry:retryDiagnostic(enrichedRun),minimalRetry:minimalRunDiagnostic};
  });
  const streams=Array.isArray(worker.streams)?worker.streams.slice(0,40):[];
  // Reference comes from the source-pinned canonical TMDB fixture, never
  // from the stream/provider's presentation title or an HLS playlist.
  const rawExpectedSeconds=Number(fixture?.expectedDurationMinutes)*60;
  const expectedDurationSeconds=positiveDuration(rawExpectedSeconds)?rawExpectedSeconds:null;
  const fixtureYear=Number(fixture?.year||0);
  const fixtureMediaType=String(fixture?.mediaType||fixture?.lane||'').trim().toLowerCase();
  const enriched=diagnosticSummary(worker,enrichedDurationMs,providerBudget.ms);
  const differentialClass=!streams.length
    ?(minimal?.workerOk&&minimal.streamCount>0?'minimal_node_only_positive':'no_enriched_streams')
    : !minimal?.workerOk?'minimal_node_probe_failed'
    : minimal.streamCount>0?'node_minimal_positive_native_unverified'
    :'node_fixture_context_or_settings_gap';
  const rows=streams.map((stream,index)=>{
    const address=String(stream&&stream.url||'').trim();
    if(!address)return null;
    // The title, locale, year, URL spelling and duration are NOT shared
    // catalogue identities. Preserve URLs only as transient provenance hashes.
    const identity=compareCatalogueIdentity(stream,fixture);
    return {
      index,
      streamSha256:sha256(address),
      // Stable source-resource digest (scheme://host[:port] + canonical
      // path). Signed query and path tokens may rotate between Node and native
      // sessions; raw URLs and query strings are never retained or exposed.
      streamResourceSha256:streamResourceSha256(address),
      status:identity.status,
      reason:safeReason(identity.reason),
      catalogueIdVerified:identity.status==='match',
      catalogueNamespace:identity.status==='match'?identity.namespace:null,
      metadataFallbackCandidate:false,
    };
  }).filter(Boolean);
  if(rows.some(row=>!SHA64.test(row.streamSha256)||!SHA64.test(row.streamResourceSha256)))
    throw new Error('invalid stream digest');
  const overallBlockingStage=sidecarBlockingStage(enriched,rows);
  const output={
    schemaVersion:1,
    authority:'current-byte-provider-identity-sidecar',
    sourceNiakvioSha:sourceSha,
    provider,
    fixture:fixtureSlug,
    providerArtifactSha256,
    providerBudgetMs:providerBudget.ms,
    providerBudgetSource:providerBudget.source,
    providerTotalBudgetMs:retryBudget.totalBudgetMs,
    providerRetry:{
      maxAttempts:PROVIDER_ATTEMPT_MAX,
      totalBudgetMs:retryBudget.totalBudgetMs,
      sameProvider:true,
      hls2xxAcceptance:true,
      hostHashesOnly:true,
      enriched:enrichedRetry,
      minimal:minimalRetry,
      hostHealth:hostHealth.summary(),
      rawAddressRetained:false,
    },
    timedOut:enriched.timedOut,
    timeoutOrigin:enriched.timeoutOrigin,
    blockingStage:overallBlockingStage,
    phaseDiagnostics:enriched.phaseDiagnostics,
    expectedMediaType:fixtureMediaType==='series'?'tv':fixtureMediaType,
    providerByteSource:usePublishedSource?'published-git-ref':'workspace',
    expectedDurationSeconds,
    workerOk:worker.ok===true,
    streamCount:streams.length,
    nodeEnrichedDiagnostic:enriched,
    nodeMinimalDiagnostic:minimal,
    nodeContextDifferentialClass:differentialClass,
    nodeContextUrlComparison,
    nodeMinimalModeProofAuthority:false,
    rows,
    proofAuthority:false,
    publicationAuthority:false,
    nativePlaybackAuthority:false,
    rawAddressRetained:false,
    headersRetained:false,
    bodyRetained:false,
  };
  const out=path.resolve(a.output||path.join(root,'native-provider-identity-sidecar.json'));
  fs.mkdirSync(path.dirname(out),{recursive:true});
  fs.writeFileSync(out,JSON.stringify(output,null,2)+'\n');
  const matches=rows.filter(r=>r.status==='match').length;
  const contradictions=rows.filter(r=>r.status==='contradiction').length;
  const unknown=rows.filter(r=>r.status==='unknown').length;
  const fallbackCandidates=0;
  console.log('FIELD_NATIVE_PROVIDER_IDENTITY_SIDECAR provider='+provider+' fixture='+fixtureSlug+
    ' streams='+streams.length+' matches='+matches+' unknown='+unknown+' contradictions='+contradictions+
    ' catalogue_id_matches='+matches+' title_duration_candidates='+fallbackCandidates+
    ' node_context_differential='+differentialClass+
    ' node_context_url_relation='+nodeContextUrlComparison.status+
    ' node_context_exact_overlap='+(nodeContextUrlComparison.exactUrlOverlap??'not_comparable')+
    ' node_context_origin_path_overlap='+(nodeContextUrlComparison.originPathOverlap??'not_comparable')+
    ' node_minimal_streams='+(minimal?.streamCount??'not_run')+
    ' node_synthetic_tmdb_calls='+enriched.syntheticTmdbFallbackCount+
    ' node_settings_profile='+enriched.selectedSettingsProfile+
    ' node_enriched_ms='+enriched.durationMs+
    ' node_minimal_ms='+(minimal?.durationMs??'not_run')+
    ' provider_budget_ms='+providerBudget.ms+
    ' provider_total_budget_ms='+retryBudget.totalBudgetMs+
    ' budget_source='+providerBudget.source+
    ' provider_attempts='+enrichedRetry.attempts+
    ' retry_stop_reason='+enrichedRetry.stopReason+
    ' accepted_hls_2xx='+enrichedRetry.acceptedHls2xx+
    ' node_minimal_attempts='+(minimalRetry?.attempts??'not_run')+
    ' hosts_tracked='+hostHealth.summary().tracked+
    ' hosts_healthy='+hostHealth.summary().healthy+
    ' hosts_unhealthy='+hostHealth.summary().unhealthy+
    ' timed_out='+enriched.timedOut+
    ' timeout_origin='+enriched.timeoutOrigin+
    ' blocking_stage='+overallBlockingStage+
    ' node_enriched_phases='+phaseLogSummary(enriched.phaseDiagnostics)+
    ' exact_bundle=true provider_byte_source='+(usePublishedSource?'published-git-ref':'workspace')+
    ' raw_address_retained=false playback_authority=false');
}
if(require.main===module){
  try{main()}catch(error){console.error('native provider identity sidecar failed: '+String(error&&error.message||error).replace(/https?:\/\/\S+/g,'[endpoint]').slice(0,500));process.exit(2)}
}
module.exports={findFixture,safeReason,sha256,canonicalResourcePath,streamResourceSha256,workerContext,diagnosticSummary,shouldProbeMinimal,
  resolveProviderBudget,diagnosticPhase,emptyPhaseDiagnostics,sidecarBlockingStage,
  readOwnedProviderBytes,readPublishedProviderBytes,withPinnedProviderSnapshot,
  PROVIDER_ATTEMPT_MAX,HOST_HEALTH_MAX_ENTRIES,hostHash,createHostHealthMemory,
  isHlsStreamUrl,isHlsObservation,findFirstAcceptedHlsStream,classifyProviderAttempt,
  resolveRetryBudget,runProviderAttempts,retryDiagnostic};
