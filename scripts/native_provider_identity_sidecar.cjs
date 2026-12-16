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
const { explicitYears, releaseIdentityGuard } = require('./native_fixture_identity_guard.cjs');
const {
  buildWorkerContext,
  parseWorkerOutput,
  streamIdentity,
  resolveProvider,
} = require('./nuvio_client_lab.cjs');

const SHA40=/^[0-9a-f]{40}$/;
const SHA64=/^[0-9a-f]{64}$/;
function sha256(value){return crypto.createHash('sha256').update(value).digest('hex')}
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
    max_fetches:45,max_response_bytes:5*1024*1024,max_total_response_bytes:24*1024*1024,
    max_distinct_hosts:20,max_redirects:5,
  });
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
function timedRunWorker(root,snapshot,fixture,mode){
  const started=process.hrtime.bigint();
  const worker=runWorker(root,snapshot,fixture,mode);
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
function diagnosticSummary(worker,durationMs){
  const rows=Array.isArray(worker?.network_observations)?worker.network_observations.slice(0,80):[];
  const context=worker?.environment_context||{};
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
    streamCount:Math.max(0,Number(worker?.stream_count)||0),
    selectedSettingsProfile:safeReason(context.selected_settings_profile||'unknown'),
    settingsProfilesTested:Math.max(0,Math.min(12,Number(context.settings_profiles_tested)||0)),
    syntheticTmdbFallbackCount:rows.filter(x=>x&&x.synthetic_fixture_fallback===true).length,
    providerRequestCount:sourceRequests.length,
    providerHttpOutcomeCounts:buckets,
    providerNetworkFailureKinds:failures,
    providerTwoXxContentTypes:{html:htmlTwoXx,json:jsonTwoXx,hls:hlsTwoXx},
    providerRequestOutcomeAuthority:'diagnostic_only',
    ...(durationMs===undefined?{}:{durationMs:boundedRuntimeMs(durationMs)}),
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
function runWorker(root, providerPath, fixture, mode='enriched'){
  const context=workerContext(fixture,mode);
  const result=spawnSync(process.execPath,[
    path.join(root,'scripts/provider_worker.cjs'),
    providerPath,JSON.stringify(fixture),JSON.stringify(context),
  ],{
    cwd:root,encoding:'utf8',timeout:120000,maxBuffer:12*1024*1024,
    env:{...process.env},
  });
  if(result.error)throw result.error;
  return parseWorkerOutput(result.stdout||'');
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
  // Both enriched and minimal probes run the SAME private, read-only snapshot
  // whose bytes were hashed above; no later path swap can alter the tested code.
  const {worker,minimal,enrichedDurationMs,nodeContextUrlComparison}=withPinnedProviderSnapshot(providerBytes,snapshot=>{
    const enrichedRun=timedRunWorker(root,snapshot,fixture,'enriched');
    const enrichedWorker=enrichedRun.worker;
    const candidateStreams=Array.isArray(enrichedWorker.streams)?enrichedWorker.streams:[];
    let minimalResult=null;
    let contextRelation=compareNodeContexts(candidateStreams,null,false);
    if(shouldProbeMinimal(enrichedWorker)){
      try{
        const minimalRun=timedRunWorker(root,snapshot,fixture,'minimal');
        minimalResult=diagnosticSummary(minimalRun.worker,minimalRun.durationMs);
        contextRelation=compareNodeContexts(candidateStreams,minimalRun.worker.streams,minimalRun.worker.ok===true);
      }catch(_error){minimalResult={workerOk:false,streamCount:0,selectedSettingsProfile:'unknown',
        settingsProfilesTested:0,syntheticTmdbFallbackCount:0,durationMs:null};
        contextRelation=compareNodeContexts(candidateStreams,[],false);}
    }
    return {worker:enrichedWorker,minimal:minimalResult,enrichedDurationMs:enrichedRun.durationMs,
      nodeContextUrlComparison:contextRelation};
  });
  const streams=Array.isArray(worker.streams)?worker.streams.slice(0,40):[];
  // Reference comes from the source-pinned canonical TMDB fixture, never
  // from the stream/provider's presentation title or an HLS playlist.
  const rawExpectedSeconds=Number(fixture?.expectedDurationMinutes)*60;
  const expectedDurationSeconds=positiveDuration(rawExpectedSeconds)?rawExpectedSeconds:null;
  const fixtureYear=Number(fixture?.year||0);
  const fixtureMediaType=String(fixture?.mediaType||fixture?.lane||'').trim().toLowerCase();
  const enriched=diagnosticSummary(worker,enrichedDurationMs);
  const differentialClass=!streams.length
    ?(minimal?.workerOk&&minimal.streamCount>0?'minimal_node_only_positive':'no_enriched_streams')
    : !minimal?.workerOk?'minimal_node_probe_failed'
    : minimal.streamCount>0?'node_minimal_positive_native_unverified'
    :'node_fixture_context_or_settings_gap';
  const rows=streams.map((stream,index)=>{
    const address=String(stream&&stream.url||'').trim();
    if(!address)return null;
    const identity=streamIdentity(stream,fixture);
    // Title-only movie recognition becomes an *unverified candidate* until
    // the real official player reports the matching complete runtime.
    // Do not mistake a requested TMDB UI title for a provider source title.
    const titleOnlyMovie=fixtureMediaType==='movie'&&identity.status==='match'
      && identity.reason==='expected_title_alias';
    // A description can be copied from TMDB. Recheck title provenance with
    // descriptions removed: provider label/filename/source path must match.
    const sourceTitleOnly=streamIdentity({...stream,
      sourceDescription:'',description:''},fixture);
    const independentTitle=sourceTitleOnly.status==='match'
      && sourceTitleOnly.reason==='expected_title_alias';
    const nativeTitleLabels=[
      stream?.sourceTitle,stream?.sourceLabel,stream?.sourceName,
      stream?.filename,stream?.title,
    ].filter(x=>typeof x==='string');
    const sourceYears=explicitYears(nativeTitleLabels.join(' '));
    const wrongYear=fixtureYear>0&&sourceYears.some(year=>year!==fixtureYear);
    const releaseGuard=releaseIdentityGuard(stream,fixture);
    // Missing category is permissible; an explicitly *different* provider
    // media category is not. Ignore container types such as HLS and MP4.
    const providerMedia=String(stream?.niakvioIdentityMediaType
      ||stream?.mediaType||stream?.type||'').trim().toLowerCase();
    const declaredCategory=['movie','tv','series','anime'].includes(providerMedia)
      ?providerMedia==='series'?'tv':providerMedia:null;
    const metadataFallbackCandidate=titleOnlyMovie&&independentTitle
      && stream?.niakvioPresentationOnly!==true
      && (declaredCategory===null||declaredCategory==='movie')
      && expectedDurationSeconds!==null&&!wrongYear&&!releaseGuard;
    return {
      index,
      streamSha256:sha256(address),
      status:titleOnlyMovie?'unknown':
        (['match','unknown','contradiction'].includes(identity.status)?identity.status:'unknown'),
      reason:titleOnlyMovie
        ?(metadataFallbackCandidate?'awaiting_native_title_duration':'insufficient_identity_metadata')
        :safeReason(identity.reason),
      metadataFallbackCandidate,
    };
  }).filter(Boolean);
  if(rows.some(row=>!SHA64.test(row.streamSha256)))throw new Error('invalid stream digest');
  const output={
    schemaVersion:1,
    authority:'current-byte-provider-identity-sidecar',
    sourceNiakvioSha:sourceSha,
    provider,
    fixture:fixtureSlug,
    providerArtifactSha256,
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
  const fallbackCandidates=rows.filter(r=>r.metadataFallbackCandidate).length;
  console.log('FIELD_NATIVE_PROVIDER_IDENTITY_SIDECAR provider='+provider+' fixture='+fixtureSlug+
    ' streams='+streams.length+' matches='+matches+' unknown='+unknown+' contradictions='+contradictions+
    ' title_duration_candidates='+fallbackCandidates+
    ' node_context_differential='+differentialClass+
    ' node_context_url_relation='+nodeContextUrlComparison.status+
    ' node_context_exact_overlap='+(nodeContextUrlComparison.exactUrlOverlap??'not_comparable')+
    ' node_context_origin_path_overlap='+(nodeContextUrlComparison.originPathOverlap??'not_comparable')+
    ' node_minimal_streams='+(minimal?.streamCount??'not_run')+
    ' node_synthetic_tmdb_calls='+enriched.syntheticTmdbFallbackCount+
    ' node_settings_profile='+enriched.selectedSettingsProfile+
    ' node_enriched_ms='+enriched.durationMs+
    ' node_minimal_ms='+(minimal?.durationMs??'not_run')+
    ' exact_bundle=true provider_byte_source='+(usePublishedSource?'published-git-ref':'workspace')+
    ' raw_address_retained=false playback_authority=false');
}
if(require.main===module){
  try{main()}catch(error){console.error('native provider identity sidecar failed: '+String(error&&error.message||error).replace(/https?:\/\/\S+/g,'[endpoint]').slice(0,500));process.exit(2)}
}
module.exports={findFixture,safeReason,sha256,workerContext,diagnosticSummary,shouldProbeMinimal,
  readOwnedProviderBytes,readPublishedProviderBytes,withPinnedProviderSnapshot};
