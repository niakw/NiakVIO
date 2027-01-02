#!/usr/bin/env node
'use strict';

const fs=require('node:fs');
const {readerFailureClass}=require('./native_player_diagnostics.cjs');
const {positiveDuration}=require('./native_title_duration_fallback.cjs');

function parseArgs(argv){const out={};for(let i=0;i<argv.length;i++){const k=argv[i];if(!k.startsWith('--'))throw new Error('unexpected argument: '+k);const v=argv[++i];if(v==null)throw new Error('missing '+k);out[k.slice(2).replace(/-/g,'_')]=v}return out}
function decode(value){if(!value)return '';let s=String(value).replace(/-/g,'+').replace(/_/g,'/');while(s.length%4)s+='=';try{return Buffer.from(s,'base64').toString('utf8')}catch{return ''}}
function fields(line){const out={};const re=/([A-Za-z0-9_]+)=([^\s]+)/g;let m;while((m=re.exec(line))!==null)out[m[1]]=m[2];return out}
function shaOk(v){return /^[0-9a-f]{64}$/.test(String(v||''))}
function transportMime(base64Url){
  // A direct HTTP response needs an independently observed media MIME.
  // Never retain its URL, host, token or response body in this witness.
  const raw=String(base64Url||'');
  if(!/^[A-Za-z0-9_-]{2,256}$/.test(raw))return '';
  const mime=decode(raw).split(';',1)[0].trim().toLowerCase();
  return /^(?:video\/[a-z0-9.+-]{1,48}|application\/(?:octet-stream|mp4))$/.test(mime)?mime:'';
}
function verifiedTransport(transport){
  if(!transport||transport.state!=='ok'||!Number.isInteger(transport.status)
      ||transport.status<200||transport.status>=300)return false;
  if(transport.kind==='hls')return transport.extm3u===true;
  // No HLS playlist exists for a progressive MP4/WebM: accept its validated
  // MIME ONLY after a matching source identity and healthy native decoder.
  // 200/206 alone, HTML and false EXT-M3U cannot promote a result.
  if(transport.kind==='direct')return transport.extm3u===false
    &&(Boolean(transport.mediaMime)||transport.mediaSignature==='mp4_ftyp');
  return false;
}
function routeIndex(f){
  const route=String(f.request_type||'');
  const raw=String(f.index??'');
  if(!['movie','tv','anime'].includes(route)||!/^(?:0|[1-9][0-9]*)$/.test(raw)||!Number.isSafeInteger(Number(raw)))throw new Error('invalid native route/index');
  return route+':'+raw;
}
function unique(map,key,value){
  if(map.has(key)&&JSON.stringify(map.get(key))!==JSON.stringify(value))throw new Error('conflicting native evidence');
  map.set(key,value);
}
function main(){
  const a=parseArgs(process.argv.slice(2));
  const sidecar=JSON.parse(fs.readFileSync(a.sidecar,'utf8'));
  const sourceSha=String(a.source_sha||'').trim().toLowerCase();
  const provider=String(a.provider||'').trim().toLowerCase();
  const fixture=String(a.fixture||'').trim();
  const client=String(a.client||'tv').trim();
  const candidateSha=String(a.candidate_sha256||'').trim();
  if(candidateSha && !shaOk(candidateSha))throw new Error('invalid candidate digest');
  if(candidateSha && candidateSha!==sidecar.providerArtifactSha256)
    throw new Error('candidate digest does not match exact source sidecar');
  if(sidecar.schemaVersion!==1||sidecar.authority!=='current-byte-provider-identity-sidecar')throw new Error('invalid sidecar envelope');
  if(sidecar.sourceNiakvioSha!==sourceSha||sidecar.provider!==provider||sidecar.fixture!==fixture)throw new Error('sidecar scope mismatch');
  if(sidecar.proofAuthority!==false||sidecar.publicationAuthority!==false||sidecar.nativePlaybackAuthority!==false||sidecar.rawAddressRetained!==false)throw new Error('sidecar authority mismatch');
  if(!shaOk(sidecar.providerArtifactSha256))throw new Error('sidecar provider digest missing');
  if(!Array.isArray(sidecar.rows)||sidecar.rows.length>40)throw new Error('invalid sidecar rows');
  const expectedMediaType=String(sidecar.expectedMediaType||'').trim().toLowerCase();
  if(expectedMediaType&&!['movie','tv','anime'].includes(expectedMediaType))throw new Error('invalid sidecar expected media type');
  const expectedDuration=sidecar.expectedDurationSeconds;
  if(expectedDuration!==undefined&&expectedDuration!==null&&!positiveDuration(expectedDuration))
    throw new Error('invalid sidecar expected duration');
  const identityByStream=new Map();
  const identityByResource=new Map();
  for(const row of sidecar.rows){
    if(!row||!shaOk(row.streamSha256)||!['match','unknown','contradiction'].includes(row.status))throw new Error('invalid sidecar identity row');
    if(row.streamResourceSha256!==undefined&&!shaOk(row.streamResourceSha256))
      throw new Error('invalid sidecar identity row');
    if(row.metadataFallbackCandidate!==undefined&&typeof row.metadataFallbackCandidate!=='boolean')
      throw new Error('invalid sidecar identity row');
    if(row.catalogueIdVerified!==undefined&&typeof row.catalogueIdVerified!=='boolean')
      throw new Error('invalid sidecar identity row');
    if(row.catalogueIdVerified===true &&
        (row.status!=='match'||row.reason!=='matching_catalogue_id'||
         !['tmdb','imdb','tvdb','anilist','mal','multiple'].includes(row.catalogueNamespace)))
      throw new Error('invalid sidecar identity row');
    if(row.metadataFallbackCandidate===true
        && (row.status!=='unknown'||row.reason!=='awaiting_native_title_duration'
          ||!positiveDuration(expectedDuration)))
      throw new Error('invalid sidecar identity row');
    const previous=identityByStream.get(row.streamSha256);
    if(previous&&(previous.status!==row.status
      ||previous.metadataFallbackCandidate!==row.metadataFallbackCandidate)){
      // A shared address may have conflicting identity observations. A later
      // positive observation cannot overwrite an unresolved contradiction.
      identityByStream.set(row.streamSha256,{status:'conflict'});
    }else if(!previous){
      identityByStream.set(row.streamSha256,row);
    }
    if(shaOk(row.streamResourceSha256)){
      const priorResource=identityByResource.get(row.streamResourceSha256);
      if(priorResource&&(priorResource.status!==row.status
        ||priorResource.metadataFallbackCandidate!==row.metadataFallbackCandidate)){
        identityByResource.set(row.streamResourceSha256,{status:'conflict'});
      }else if(!priorResource){
        identityByResource.set(row.streamResourceSha256,row);
      }
    }
  }
  const lines=fs.readFileSync(a.log,'utf8').split(/\r?\n/);
  let loadedDigest='';
  let candidateByteAttested=false;
  let candidateResultAttested=false;
  let candidateRestoredAttested=false;
  let candidateReportedCount=-1;
  let gradleDependencyBlocked=false;
  const nativeRows=new Map();
  const nativeResources=new Map();
  const players=new Map();
  const transports=new Map();
  for(const line of lines){
    // Android logcat prepends priority/tag/PID; standalone fixture logs do not.
    // Strip only a bounded, canonical logcat prefix: arbitrary text must not
    // forge provider digests or playback evidence for the strict join gate.
    const record=line.replace(/^[VDIWEF]\/[^:\r\n]{1,160}:\s*(?=FIELD_NATIVE_)/,'');
    const f=fields(record);
    if(record.startsWith('FIELD_NATIVE_PROVIDER_LOAD_RESULT ')){
      if(String(f.client||'')!==client||String(f.fixture||'')!==fixture||decode(f.provider64).toLowerCase()!==provider)continue;
      if(f.metadata_match!=='true')continue;
      if(shaOk(f.code_sha256)){
        if(loadedDigest&&loadedDigest!==f.code_sha256)throw new Error('conflicting loaded provider digest');
        loadedDigest=f.code_sha256;
      }
    }else if(candidateSha&&record.startsWith('FIELD_NATIVE_CANDIDATE_RUNTIME_BYTE_CHECK ')){
      if(f.client===client&&decode(f.provider64).toLowerCase()===provider
          &&f.sha256===candidateSha&&f.matched==='true'
          &&f.runtime==='official_plugin_manager'
          &&f.production_playback_authority==='false')candidateByteAttested=true;
    }else if(candidateSha&&record.startsWith('FIELD_NATIVE_CANDIDATE_RUNTIME_RESULT ')){
      if(f.client===client&&decode(f.provider64).toLowerCase()===provider
          &&f.sha256===candidateSha&&f.runtime==='official_plugin_manager'
          &&f.authority==='diagnostic_only'&&/^(?:0|[1-9][0-9]?)$/.test(String(f.count||''))){
        candidateResultAttested=true;
        candidateReportedCount=Number(f.count);
      }
    }else if(candidateSha&&record.startsWith('FIELD_NATIVE_CANDIDATE_RESTORED ')){
      if(f.client===client&&decode(f.provider64).toLowerCase()===provider
          &&f.exact_previous_state==='true'&&f.diagnostic_only==='true')
        candidateRestoredAttested=true;
    }else if(record.startsWith('FIELD_NATIVE_BUILD_BLOCK ')){
      if (f.client===client && f.fixture===fixture && f.provider===provider
          && f.phase==='gradle_dependency_resolution'
          && f.cause==='gradle_dependency_http_429'
          && f.provider_executed==='false'
          && f.source==='actual_gradle_task'
          && f.proof_authority==='false'
          && f.publication_authority==='false'
          && f.provider_mutation_allowed==='false'
          && f.raw_address_retained==='false') {
        gradleDependencyBlocked=true;
      }
    }else if(record.startsWith('FIELD_NATIVE_ROW ')){
      if(String(f.client||'')!==client||String(f.fixture||'')!==fixture||decode(f.provider64).toLowerCase()!==provider)continue;
      const key=routeIndex(f);
      if(!shaOk(f.stream_sha256))throw new Error('invalid native stream digest');
      if(f.stream_resource_sha256!==undefined&&!shaOk(f.stream_resource_sha256))
        throw new Error('invalid native stream digest');
      unique(nativeRows,key,f.stream_sha256);
      if(shaOk(f.stream_resource_sha256))unique(nativeResources,key,f.stream_resource_sha256);
    }else if(record.startsWith('FIELD_NATIVE_PLAYER ')){
      if(String(f.client||'')!==client||String(f.fixture||'')!==fixture||decode(f.provider64).toLowerCase()!==provider)continue;
      const key=routeIndex(f);
      unique(players,key,{
        client,
        state:String(f.state||'unknown').toLowerCase(),engine:String(f.engine||''),
        failureStage:String(f.failure_stage||'none').toLowerCase(),httpStatus:Number(f.http_status||0),
        videoWidth:Number(f.video_width||0),videoHeight:Number(f.video_height||0),
        durationSeconds:/^(?:0|[1-9][0-9]*)(?:\.[0-9]{1,6})?$/.test(String(f.duration_seconds||''))
          ?Number(f.duration_seconds):null,
        audioTrackCount:Number(f.audio_track_count||-1),diagnosticPlayed:f.diagnostic_played==='true',
        productionSurface:f.production_surface==='true',
      });
    }else if(record.startsWith('FIELD_NATIVE_TRANSPORT ')){
      if(String(f.client||'')!==client||String(f.fixture||'')!==fixture||decode(f.provider64).toLowerCase()!==provider)continue;
      const key=routeIndex(f);
      unique(transports,key,{state:String(f.state||'unknown'),kind:String(f.kind||'unknown'),
        status:Number(f.status||0),extm3u:f.extm3u==='true',
        mediaMime:transportMime(f.content_type64),
        mediaSignature:String(f.media_signature||'none')});
    }
  }
  // A raw Maven 429 before a single official provider event is a build
  // environment problem, never a provider digest mismatch or a zero stream.
  if(gradleDependencyBlocked && !loadedDigest && nativeRows.size===0
      && players.size===0 && transports.size===0){
    console.log('FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider='+provider+' fixture='+fixture+
      ' client='+client+' exact_provider_bytes=false exact_stream_join=false'+
      ' transport_verified=false complete=false native_streams=0'+
      ' blocking_stage=environment_blocked_gradle_dependency_http_429'+
      ' proof_authority=false publication_authority=false raw_address_retained=false');
    process.exitCode=2;
    return;
  }
  if(gradleDependencyBlocked)throw new Error('conflicting native build and runtime evidence');
  // The real PluginManager first loads the PUBLISHED bundle, then the official
  // instrumentation runs an isolated source-pinned candidate and restores the
  // published bundle. A candidate sidecar describes candidate bytes, never the
  // manager's original published hash. Require all three actual runtime markers
  // instead of accepting a fake loaded==candidate digest.
  if(candidateSha){
    if(!shaOk(loadedDigest)||!candidateByteAttested||!candidateResultAttested
        ||!candidateRestoredAttested)throw new Error('candidate runtime attestation incomplete');
    if(candidateReportedCount>0&&nativeRows.size===0)
      throw new Error('candidate reports streams but native rows are missing');
    if(candidateReportedCount===0&&nativeRows.size>0)
      throw new Error('candidate zero conflicts with native stream rows');
  }else if(loadedDigest!==sidecar.providerArtifactSha256){
    throw new Error('official TV loaded provider digest does not match identity sidecar');
  }
  // Evaluate the source-side identity evidence BEFORE comparing signed URLs.
  // If Node has only unknown source metadata, a hash mismatch cannot prove an
  // extractor failure or even identify which episode was decoded on Android.
  // These counters never grant publication or playback authority.
  const sourceIdentities=[...identityByStream.values()];
  const nodeSourceIdentityMatches=sourceIdentities.filter(row=>row.status==='match').length;
  const nodeSourceIdentityUnknown=sourceIdentities.filter(row=>row.status==='unknown').length;
  const nodeSourceIdentityConflicts=sourceIdentities.filter(row=>row.status==='contradiction'||row.status==='conflict').length;
  const joined=[];
  const metadataFallbackMatches=0;
  const metadataFallbackCandidatesObserved=0;
  function identityForNative(key,streamSha){
    const exact=identityByStream.get(streamSha);
    if(exact)return {row:exact,scope:'exact_url'};
    // Signed provider URLs may rotate query and path tokens between Node and
    // native sessions. Correlate by the shared source-resource digest
    // (origin + canonical path with ephemeral token segments normalized) ONLY
    // when both sides expose it and the Node row already carries independently
    // verified source-owned catalogue identity.
    const resourceSha=nativeResources.get(key);
    const resource=shaOk(resourceSha)?identityByResource.get(resourceSha):null;
    if(resource)return {row:resource,scope:'origin_path'};
    return null;
  }
  for(const [key,streamSha] of nativeRows){
    const match=identityForNative(key,streamSha);
    const identity=match?.row;
    const player=players.get(key);
    if(!identity||!player||!player.productionSurface||!player.diagnosticPlayed
        ||player.videoWidth<=0||player.videoHeight<=0)continue;
    if(readerFailureClass(player)!=='healthy')continue;
    // Only source-owned catalogue-ID evidence can attest the requested work.
    // A translated title, runtime, filename or episode ordinal alone cannot.
    if(identity.status!=='match'||identity.catalogueIdVerified!==true)continue;
    if(expectedMediaType&&!key.startsWith(expectedMediaType+':'))continue;
    joined.push({key,identityReason:identity.reason,joinScope:match.scope,
      transport:transports.get(key)||null});
  }
  // Keep the publication-facing identity join STRICT. Separately expose
  // where same-byte Node/TV witnesses diverged, without retaining an HLS URL,
  // a stream digest, headers or a token. Unknown title/S/E stays UNKNOWN.
  let hashCorrelations=0;
  let signedResourceCorrelations=0;
  let identityUnknownCorrelations=0;
  let identityConflictCorrelations=0;
  let identityPositiveCorrelations=0;
  let healthyPlayerCorrelations=0;
  let hlsChainCorrelations=0;
  let direct2xxCorrelations=0;
  for(const [key,streamSha] of nativeRows){
    const match=identityForNative(key,streamSha);
    const identity=match?.row;
    if(!identity)continue;
    if(match.scope==='exact_url')hashCorrelations++;
    else signedResourceCorrelations++;
    if(identity.status==='unknown')identityUnknownCorrelations++;
    else if(identity.status==='contradiction'||identity.status==='conflict')identityConflictCorrelations++;
    else if(identity.status==='match')identityPositiveCorrelations++;
    const player=players.get(key);
    if(player&&player.productionSurface&&player.diagnosticPlayed&&
       player.videoWidth>0&&player.videoHeight>0&&readerFailureClass(player)==='healthy'){
      healthyPlayerCorrelations++;
    }
    const transport=transports.get(key);
    if(transport&&transport.state==='ok'&&transport.status>=200&&transport.status<=299){
      if(transport.kind==='hls'&&transport.extm3u===true)hlsChainCorrelations++;
      // A direct HTTP 2xx is only a network witness; it does not prove a
      // complete direct-file decode or displayed video.
      if(transport.kind==='direct'||transport.kind==='video')direct2xxCorrelations++;
    }
  }
  // A real terminal native timeout is a PLAYER failure even when Node still
  // lacks source episode identity. Do not send this family back to an
  // extractor/metadata repair first. A healthy decoded sibling wins instead.
  const officialPlayerTimeouts=[...nativeRows.keys()].filter(key=>{
    const player=players.get(key);
    return player?.state==='timeout' && player?.failureStage==='timeout'
      && player?.productionSurface===true;
  }).length;
  // Actual native playback is a separate capability: signed URL rotation
  // must not erase a healthy decoded player. This is diagnostic eligibility,
  // NOT proof that the media depicts the requested catalogue item.
  const nativePlaybackVerifiedRows=[...nativeRows.keys()].filter(key=>{
    const player=players.get(key);
    return player?.productionSurface===true&&player?.diagnosticPlayed===true
      &&player.videoWidth>0&&player.videoHeight>0
      &&readerFailureClass(player)==='healthy'
      &&verifiedTransport(transports.get(key));
  });
  const nativePlaybackVerified=nativePlaybackVerifiedRows.length>0;
  const verifiedTransportRows=joined.filter(row=>verifiedTransport(row.transport));
  const transportVerified=verifiedTransportRows.length>0;
  const joinedDirectMediaVerified=verifiedTransportRows.filter(row=>row.transport.kind==='direct').length;
  const joinedHlsMediaVerified=verifiedTransportRows.filter(row=>row.transport.kind==='hls').length;
  const exactStreamJoin=joined.length>0;
  const streamJoinScope=joined.length===0?'none':
    joined.every(row=>row.joinScope==='exact_url')?'exact_url':
    joined.every(row=>row.joinScope==='origin_path')?'origin_path':'mixed';
  const nativeRequestTypes=new Set([...nativeRows.keys()].map(key=>key.split(':')[0]));
  const observedRequestType=nativeRequestTypes.size===1?[...nativeRequestTypes][0]:'unknown';
  const complete=exactStreamJoin&&transportVerified;
  const blockingStage=complete?'none':
    nativeRows.size===0?'native_stream_not_observed':
    officialPlayerTimeouts>0&&healthyPlayerCorrelations===0?'official_player_timeout':
    // A native-reader-healthy source title/duration fallback is already a
    // valid independent identity witness. If its terminal transport fails,
    // the next causal step is transport, not another identity search, even
    // when other source-side candidates remain UNKNOWN.
    joined.length>0&&!transportVerified?'terminal_transport_unverified':
    nodeSourceIdentityMatches===0&&nodeSourceIdentityConflicts>0?'conflicting_evidence':
    nodeSourceIdentityMatches===0&&nodeSourceIdentityUnknown>0?'stream_identity_unverified':
    hashCorrelations===0&&signedResourceCorrelations===0?'node_native_stream_hash_unmatched':
    identityPositiveCorrelations===0?'stream_identity_unverified':
    joined.length===0?'official_player_unverified':
    'terminal_transport_unverified';
  console.log('FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider='+provider+' fixture='+fixture+' client='+client+
    ' request_type='+observedRequestType+
    ' exact_provider_bytes=true candidate_only='+Boolean(candidateSha)+
    ' publication_authority=false exact_stream_join='+exactStreamJoin+' identity_matches='+joined.length+
    ' transport_verified='+transportVerified+' complete='+complete+
    ' native_playback_verified='+nativePlaybackVerified+
    ' native_playback_verified_count='+nativePlaybackVerifiedRows.length+
    ' verified_direct_media_joins='+joinedDirectMediaVerified+
    ' verified_hls_media_joins='+joinedHlsMediaVerified+
    ' native_streams='+nativeRows.size+
    ' official_player_timeouts='+officialPlayerTimeouts+
    ' node_source_identity_matches='+nodeSourceIdentityMatches+
    ' node_source_identity_unknown='+nodeSourceIdentityUnknown+
    ' node_source_identity_conflicts='+nodeSourceIdentityConflicts+
    ' title_duration_candidates_observed='+metadataFallbackCandidatesObserved+
    ' title_duration_native_matches='+metadataFallbackMatches+
    ' stream_join_scope='+streamJoinScope+
    ' hash_correlations='+hashCorrelations+
    ' signed_resource_correlations='+signedResourceCorrelations+
    ' identity_unknown_hash_correlations='+identityUnknownCorrelations+
    ' identity_conflict_hash_correlations='+identityConflictCorrelations+
    ' healthy_player_hash_correlations='+healthyPlayerCorrelations+
    ' hls_chain_hash_correlations='+hlsChainCorrelations+
    ' direct_2xx_hash_correlations='+direct2xxCorrelations+
    ' blocking_stage='+blockingStage+' raw_address_retained=false');
  if(!complete)process.exitCode=2;
}
// The join verdict is now appended to Brain fixture logs. A parser or
// filesystem exception can contain arbitrary input snippets (including media
// URLs/tokens). Never echo exception text: permit only known literal reasons.
const SAFE_FAILURE_REASONS=Object.freeze({
  'invalid native route/index':'invalid_native_route/index',
  'conflicting native evidence':'conflicting_native_evidence',
  'invalid sidecar envelope':'invalid_sidecar_envelope',
  'sidecar scope mismatch':'sidecar_scope_mismatch',
  'sidecar authority mismatch':'sidecar_authority_mismatch',
  'sidecar provider digest missing':'sidecar_provider_digest_missing',
  'invalid sidecar rows':'invalid_sidecar_rows',
  'invalid sidecar identity row':'invalid_sidecar_identity_row',
  'invalid sidecar expected duration':'invalid_sidecar_expected_duration',
  'invalid sidecar expected media type':'invalid_sidecar_expected_media_type',
  'conflicting loaded provider digest':'conflicting_loaded_provider_digest',
  'invalid native stream digest':'invalid_native_stream_digest',
  'official TV loaded provider digest does not match identity sidecar':'loaded_provider_digest_mismatch',
  'invalid candidate digest':'invalid_candidate_digest',
  'candidate digest does not match exact source sidecar':'candidate_sidecar_digest_mismatch',
  'candidate runtime attestation incomplete':'candidate_runtime_attestation_incomplete',
  'candidate reports streams but native rows are missing':'candidate_rows_missing',
  'candidate zero conflicts with native stream rows':'candidate_count_conflict',
  'conflicting native build and runtime evidence':'conflicting_native_build_and_runtime_evidence',
});
try{main()}catch(error){
  const reason=Object.prototype.hasOwnProperty.call(SAFE_FAILURE_REASONS,error&&error.message)
    ?SAFE_FAILURE_REASONS[error.message]:'gate_exception';
  console.error('FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN client=tv complete=false reason='+reason+' raw_address_retained=false');
  process.exitCode=2;
}
