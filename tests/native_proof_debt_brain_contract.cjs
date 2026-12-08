#!/usr/bin/env node
'use strict';
// Exercise the REAL Brain diagnostic entry point with source-shaped historical
// markers. This must not manufacture provider repair eligibility.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const root=path.resolve(__dirname,'..');
const dir=fs.mkdtempSync(path.join(os.tmpdir(),'niakvio-proof-frontier-'));
try{
  const log=path.join(dir,'native.log'),out=path.join(dir,'brain.json');
  fs.writeFileSync(log,[
    'FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=neko-sama fixture=boruto-naruto-next-generations-2017-s01e01 client=tv exact_provider_bytes=true exact_stream_join=false identity_matches=0 transport_verified=false complete=false native_streams=1 hash_correlations=0 identity_unknown_hash_correlations=0 healthy_player_hash_correlations=0 hls_chain_hash_correlations=0 blocking_stage=node_native_stream_hash_unmatched raw_address_retained=false',
    'FIELD_NATIVE_NODE_CONTEXT_DIFF client=tv provider=neko-sama fixture=boruto-naruto-next-generations-2017-s01e01 relation=no_exact_overlap exact_url_overlap=0 proof_authority=false publication_authority=false provider_mutation_allowed=false raw_address_retained=false',
    // Actual PixelCopy cohort shape: independently played native stream, but
    // Node source-side identity is unknown and native signed URL is different.
    'FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=neko-sama fixture=high-school-of-the-dead-2010-s01e01 client=tv exact_provider_bytes=true exact_stream_join=false identity_matches=0 transport_verified=false complete=false native_streams=1 node_source_identity_matches=0 node_source_identity_unknown=1 node_source_identity_conflicts=0 hash_correlations=0 identity_unknown_hash_correlations=0 healthy_player_hash_correlations=0 hls_chain_hash_correlations=0 blocking_stage=stream_identity_unverified raw_address_retained=false',
    'FIELD_NATIVE_NODE_CONTEXT_DIFF client=tv provider=neko-sama fixture=high-school-of-the-dead-2010-s01e01 relation=no_exact_overlap exact_url_overlap=0 proof_authority=false publication_authority=false provider_mutation_allowed=false raw_address_retained=false',
    'FIELD_NATIVE_VISUAL_REUSE_SUSPECT provider=neko-sama fixture_a=boruto-naruto-next-generations-2017-s01e01 fixture_b=high-school-of-the-dead-2010-s01e01 whole_similarity=0.9938 active_similarity=0.7637 duration_equal=true proof_authority=false',
    'FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=purstream fixture=inception-2010 client=tv exact_provider_bytes=true exact_stream_join=false identity_matches=0 transport_verified=false complete=false native_streams=1 hash_correlations=1 identity_unknown_hash_correlations=1 healthy_player_hash_correlations=1 hls_chain_hash_correlations=1 blocking_stage=stream_identity_unverified raw_address_retained=false',
    'FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=kurage fixture=maid-sama-2010-s01e01 client=tv exact_provider_bytes=true exact_stream_join=false identity_matches=0 transport_verified=false complete=false native_streams=0 hash_correlations=0 identity_unknown_hash_correlations=0 healthy_player_hash_correlations=0 hls_chain_hash_correlations=0 blocking_stage=native_stream_not_observed raw_address_retained=false',
  ].join('\n')+'\n');
  const proc=spawnSync(process.execPath,[
    path.join(root,'engine_v2/scripts/diagnose-native-reader.mjs'),
    '--output',out,log,
  ],{cwd:root,encoding:'utf8',timeout:45000,
    env:{...process.env,NIAKVIO_BRAIN_NONBLOCKING:'1'}});
  assert.equal(proc.status,0,proc.stderr||proc.stdout);
  const brain=JSON.parse(fs.readFileSync(out,'utf8'));
  assert.equal(brain.nativeIdentityJoinIncomplete,4);
  assert.equal(brain.nativeVisualReuseSuspected,1);
  assert.equal(brain.nativeProofDebtTaskCount,5,'a healthy player must not mask media identity debt');
  assert.equal(brain.nativeProofDebtTasks.length,5);
  assert.equal(brain.policy.proofDebtTaskProviderMutationAllowed,false);
  assert.equal(brain.policy.proofDebtTaskPublicationAuthority,false);
  const byKind=(provider,kind)=>brain.nativeProofDebtTasks.find(x=>x.provider===provider&&x.kind===kind);
  assert.equal(byKind('neko-sama','missing_media_identity_or_transport_proof').nextEvidenceTool,'node_url_rotation_vs_native_final_media');
  const nativeMissingSource=brain.nativeProofDebtTasks.find(x=>x.provider==='neko-sama'
    && x.fixture==='high-school-of-the-dead-2010-s01e01');
  assert.equal(nativeMissingSource.nextEvidenceTool,'source_episode_identity_coordinate');
  assert.equal(nativeMissingSource.contextRelation,'no_exact_overlap');
  assert.equal(nativeMissingSource.providerJsMutationAllowed,false);
  const sourceDiagnostic=brain.nativeIdentityJoinDiagnostics.find(x=>x.provider==='neko-sama'
    && x.fixture==='high-school-of-the-dead-2010-s01e01');
  assert.equal(sourceDiagnostic.nodeSourceIdentityMatches,0);
  assert.equal(sourceDiagnostic.nodeSourceIdentityUnknown,1);
  assert.equal(sourceDiagnostic.nodeSourceIdentityConflicts,0);
  assert.equal(byKind('neko-sama','suspected_cross_work_visual_reuse').nextEvidenceTool,'cross_work_segment_and_frame_identity');
  assert.equal(byKind('purstream','missing_media_identity_or_transport_proof').nextEvidenceTool,'source_episode_identity_coordinate');
  assert.equal(byKind('kurage','missing_media_identity_or_transport_proof').nextEvidenceTool,'official_client_extraction_trace');
  for(const item of brain.nativeProofDebtTasks){
    assert.equal(item.providerJsMutationAllowed,false);
    assert.equal(item.proofAuthority,false);
    assert.equal(item.publicationAuthority,false);
    assert.equal(item.nativePlaybackAuthority,false);
    assert(!JSON.stringify(item).includes('http'));
  }
  assert.equal(brain.policy.publicationAllowed,false);
  console.log('NATIVE_PROOF_DEBT_BRAIN_RECEIPT_OK proof_tasks=5 media_certified=false provider_mutation=false');
}finally{fs.rmSync(dir,{recursive:true,force:true});}
