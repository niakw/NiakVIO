// Native media evidence is a separate, non-promoting layer from player reach.
// This module makes an otherwise silent "player healthy / content unproven"
// state actionable for evidence collection without granting provider mutation.
const SAFE_STAGE = new Set([
  'none','native_stream_not_observed','node_native_stream_hash_unmatched',
  'stream_identity_unverified','official_player_unverified','official_player_timeout',
  'terminal_transport_unverified','missing_sidecar','missing_rotated_sidecar',
  'conflicting_evidence','unclassified',
]);
const SAFE_RELATION = new Set([
  'not_run','minimal_failed','invalid_comparison','empty_context',
  'overlap_observed','no_exact_overlap','conflicting_context_evidence',
]);
const SAFE_FIXTURE = /^[a-z0-9][a-z0-9-]{0,95}$/;
const SAFE_PROVIDER = /^[a-z0-9][a-z0-9_-]{0,95}$/;
const SAFE_TEMPORAL_STATE = new Set([
  'static_or_low_change','transition_into_visible_scene_unverified',
  'changing_visible_scene_candidate','visual_transition_unverified',
]);
function scope(value, re) {
  const clean=String(value??'').trim().toLowerCase();
  return re.test(clean)?clean:'';
}
function pickTool(stage,relation,requestType='unknown') {
  if(stage==='stream_identity_unverified')return requestType==='movie'
    ?'provider_owned_movie_title_and_runtime':'source_episode_identity_coordinate';
  if(stage==='node_native_stream_hash_unmatched') {
    if(relation==='no_exact_overlap')return 'node_url_rotation_vs_native_final_media';
    if(relation==='overlap_observed')return 'official_vs_node_request_context';
    return 'node_native_final_media_receipt';
  }
  if(stage==='native_stream_not_observed')return 'official_client_extraction_trace';
  if(stage==='official_player_timeout')return 'official_player_timeout_trace';
  if(stage==='official_player_unverified')return 'official_player_terminal_frame_probe';
  if(stage==='terminal_transport_unverified')return 'hls_segment_decode_and_topology';
  return 'identity_provenance_reconciliation';
}
export function collectNativeProofDebts(identityRows=[],visualRows=[],contextRows=[],max=256,temporalRows=[],crossCaptureRows=[]) {
  const contexts=new Map();
  const temporals=new Map();
  const crossCaptures=new Map();
  // App-private live screenshot + PixelCopy SurfaceView show distinct visible
  // scenes after initial black surface. This is diagnostic visual progress
  // only: neither identity nor decoded playback nor provider mutation proof.
  for(const row of Array.isArray(crossCaptureRows)?crossCaptureRows:[]) {
    const provider=scope(row?.provider,SAFE_PROVIDER);
    const fixture=scope(row?.fixture,SAFE_FIXTURE);
    const client=String(row?.client||'').trim().toLowerCase();
    if(!provider||!fixture||client!=='tv'
      ||row?.state!=='cross_capture_visible_change_candidate'
      ||row?.proofAuthority!==false
      ||row?.publicationAuthority!==false
      ||row?.nativePlaybackAuthority!==false
      ||row?.providerJsMutationAllowed!==false
      ||row?.contentIdentityAuthority!==false
      ||!Number.isFinite(row?.changedFraction)
      ||row.changedFraction<.15||row.changedFraction>1
      ||!Number.isFinite(row?.meanDelta)
      ||row.meanDelta<8||row.meanDelta>255)continue;
    const key=[client,provider,fixture].join('\0');
    const before=crossCaptures.get(key);
    const current={state:row.state,changedFraction:row.changedFraction,meanDelta:row.meanDelta};
    crossCaptures.set(key,before&&JSON.stringify(before)!==JSON.stringify(current)
      ?{state:'conflicting_visual_cross_capture_evidence'}:before||current);
  }
  for(const row of Array.isArray(temporalRows)?temporalRows:[]) {
    const provider=scope(row?.provider,SAFE_PROVIDER);
    const fixture=scope(row?.fixture,SAFE_FIXTURE);
    const client=String(row?.client||'').trim().toLowerCase();
    if(!provider||!fixture||client!=='tv'
      ||row?.inPlayerFrames!==2
      ||row?.proofAuthority!==false
      ||row?.publicationAuthority!==false
      ||row?.providerJsMutationAllowed!==false
      ||!SAFE_TEMPORAL_STATE.has(row?.temporalState))continue;
    const key=[client,provider,fixture].join('\0');
    // Multiple independent attempts with different pixels cannot select
    // the convenient state; treat their temporal fact as unproven.
    const before=temporals.get(key);
    if(before===undefined)temporals.set(key,row.temporalState);
    else if(before!==row.temporalState)temporals.set(key,'conflicting_visual_temporal_evidence');
  }
  for(const row of Array.isArray(contextRows)?contextRows:[]) {
    const provider=scope(row?.provider,SAFE_PROVIDER);
    const fixture=scope(row?.fixture,SAFE_FIXTURE);
    const client=String(row?.client||'').trim().toLowerCase();
    if(!provider||!fixture||client!=='tv'||!SAFE_RELATION.has(row?.relation))continue;
    const key=[client,provider,fixture].join('\0');
    // A conflicting diagnostic remains conflicting, never last-write-wins.
    const enrichedCount=row?.enrichedCount??null;
    const minimalCount=row?.minimalCount??null;
    const hasCounts=enrichedCount!==null||minimalCount!==null;
    const originPathOverlap=row?.originPathOverlap??null;
    const exactOverlap=row?.exactUrlOverlap??null;
    if(hasCounts&&(!Number.isSafeInteger(enrichedCount)||!Number.isSafeInteger(minimalCount)
      ||enrichedCount<0||enrichedCount>40||minimalCount<0||minimalCount>40
      ||(row.relation==='empty_context'&&enrichedCount>0&&minimalCount>0)
      ||((row.relation==='no_exact_overlap'||row.relation==='overlap_observed')
        &&(enrichedCount===0||minimalCount===0))))continue;
    if(originPathOverlap!==null && (
      !hasCounts||!Number.isSafeInteger(originPathOverlap)
      ||!Number.isSafeInteger(exactOverlap)
      ||exactOverlap<0||exactOverlap>Math.min(enrichedCount,minimalCount)
      ||originPathOverlap<0
      ||(exactOverlap>0&&originPathOverlap===0)
      ||originPathOverlap>Math.min(enrichedCount,minimalCount)
      ||originPathOverlap>40
      ||!['overlap_observed','no_exact_overlap','empty_context'].includes(row.relation)
      ||(row.relation==='overlap_observed'&&exactOverlap===0)
      ||(row.relation!=='overlap_observed'&&exactOverlap!==0)
    ))continue;
    const current={relation:row.relation,enrichedCount,minimalCount,originPathOverlap};
    const previous=contexts.get(key);
    contexts.set(key,previous&&JSON.stringify(previous)!==JSON.stringify(current)
      ?{relation:'conflicting_context_evidence',enrichedCount:null,minimalCount:null,
        originPathOverlap:null}
      :previous||current);
  }
  const tasks=new Map();
  function add(row) {
    const key=[row.client,row.provider,row.fixture,row.kind].join('\0');
    const before=tasks.get(key);
    if(before&&before.blockedStage!==row.blockedStage) {
      // Conflicting native attempts cannot be resolved by record order.
      tasks.set(key,{...row,blockedStage:'conflicting_evidence',
        contextRelation:'conflicting_context_evidence',
        nextEvidenceTool:'identity_provenance_reconciliation'});
    } else if(!before&&tasks.size<max)tasks.set(key,row);
  }
  // Strong cross-work visual suspicion is the first evidence task when the
  // bounded task budget is tight; no extra authority is gained.
  for(const row of Array.isArray(visualRows)?visualRows:[]) {
    if(row?.state!=='suspected_cross_work_visual_reuse')continue;
    const provider=scope(row?.provider,SAFE_PROVIDER);
    const first=scope(row?.fixtureA,SAFE_FIXTURE),second=scope(row?.fixtureB,SAFE_FIXTURE);
    if(!provider||!first||!second||first===second)continue;
    const [fixtureA,fixtureB]=[first,second].sort();
    add({
      client:'tv',provider,fixture:fixtureA,fixtureA,fixtureB,
      kind:'suspected_cross_work_visual_reuse',
      blockedStage:'stream_identity_unverified',contextRelation:'not_applicable',
      nextEvidenceTool:'cross_work_segment_and_frame_identity',
      evidenceAuthority:'diagnostic_only',causalHypothesisStatus:'unproven',
      providerJsMutationAllowed:false,proofAuthority:false,
      nativePlaybackAuthority:false,publicationAuthority:false,
      rawAddressRetained:false,
    });
  }
  for(const row of Array.isArray(identityRows)?identityRows:[]) {
    const provider=scope(row?.provider,SAFE_PROVIDER);
    const fixture=scope(row?.fixture,SAFE_FIXTURE);
    const client=String(row?.client||'').trim().toLowerCase();
    if(!provider||!fixture||client!=='tv'||row?.complete!==false)continue;
    // A native Gradle 429 stopped compilation before this provider ran.
    // It is a dependency-cache/runner task, not a missing movie identity,
    // a provider Repair target or a media extractor regression.
    if(row?.blockingStage==='environment_blocked_gradle_dependency_http_429')continue;
    const stage=SAFE_STAGE.has(row?.blockingStage)?row.blockingStage:'unclassified';
    const requestType=['movie','tv','anime'].includes(row?.requestType)?row.requestType:'unknown';
    const key=[client,provider,fixture].join('\0');
    const context=contexts.get(key);
    const relation=context?.relation||'not_run';
    const temporalState=temporals.get(key)||'not_observed';
    const crossCaptureVisualState=crossCaptures.get(key)?.state||'not_observed';
    // READY+format with a static/near-black app-private surface is a
    // missing DISPLAY witness. Trace the official player/decoder before
    // rewriting an extractor for a mere URL rotation or title mismatch.
    // This tool is diagnostic only and never certifies decoded media.
    const nextEvidenceTool=stage==='official_player_timeout'
      ?'official_player_timeout_trace'
      :temporalState==='static_or_low_change'
      ?'official_player_terminal_frame_probe'
      // The URL path REALLY differs across the same Node code + contexts:
      // do not replay a token-only rotation hypothesis without new evidence.
      // Same path is still NOT proof of the same episode.
      :stage==='node_native_stream_hash_unmatched'
        &&relation==='no_exact_overlap'&&context?.originPathOverlap===0
        ?'node_native_final_media_receipt'
      :(stage==='native_stream_not_observed'||stage==='node_native_stream_hash_unmatched')
        &&relation==='empty_context'
        &&((context?.enrichedCount>0&&context?.minimalCount===0)
          // Official TV is positive but enriched Node yields zero.
          // A positive minimal Node witness makes this a context divergence,
          // not evidence that the official provider must be repaired.
          ||(stage==='node_native_stream_hash_unmatched'
             &&context?.enrichedCount===0&&context?.minimalCount>0))
        ?'official_vs_node_request_context'
        :pickTool(stage,relation,requestType);
    add({
      client,provider,fixture,requestType,kind:'missing_media_identity_or_transport_proof',
      blockedStage:stage,contextRelation:relation,
      nextEvidenceTool,temporalState,crossCaptureVisualState,
      evidenceAuthority:'diagnostic_only',causalHypothesisStatus:'unproven',
      providerJsMutationAllowed:false,proofAuthority:false,
      nativePlaybackAuthority:false,publicationAuthority:false,
      rawAddressRetained:false,
    });
  }

  return [...tasks.values()].sort((a,b)=>
    (a.kind==='suspected_cross_work_visual_reuse'?0:1)-
    (b.kind==='suspected_cross_work_visual_reuse'?0:1)
    ||a.provider.localeCompare(b.provider)
    ||a.fixture.localeCompare(b.fixture)
    ||a.kind.localeCompare(b.kind));
}
