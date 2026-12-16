#!/usr/bin/env node
import assert from 'node:assert/strict';
import { collectNativeProofDebts } from '../engine_v2/src/native-proof-debt.mjs';

const identity = [
 {client:'tv',provider:'purstream',fixture:'inception-2010',complete:false,blockingStage:'stream_identity_unverified'},
 {client:'tv',provider:'neko-sama',fixture:'boruto-naruto-next-generations-2017-s01e01',complete:false,blockingStage:'node_native_stream_hash_unmatched'},
 {client:'tv',provider:'french-manga',fixture:'jujutsu-kaisen-2020-s01e01',complete:false,blockingStage:'terminal_transport_unverified'},
 {client:'tv',provider:'kurage',fixture:'maid-sama-2010-s01e01',complete:false,blockingStage:'native_stream_not_observed'},
 {client:'tv',provider:'verified',fixture:'known-work',complete:true,blockingStage:'none'},
 {client:'tv',provider:'../../bad',fixture:'bad',complete:false,blockingStage:'unclassified'},
];
const context = [
 {client:'tv',provider:'neko-sama',fixture:'boruto-naruto-next-generations-2017-s01e01',relation:'no_exact_overlap'},
 {client:'tv',provider:'purstream',fixture:'inception-2010',relation:'overlap_observed'},
];
const visual = [
 {provider:'neko-sama',fixtureA:'high-school-of-the-dead-2010-s01e01',
  fixtureB:'boruto-naruto-next-generations-2017-s01e01',state:'suspected_cross_work_visual_reuse'},
 {provider:'wrong',fixtureA:'a',fixtureB:'b',state:'conflicting_visual_observations'},
];
const tasks=collectNativeProofDebts(identity,visual,context);
assert.equal(tasks.length,5,tasks);
const byProvider=Object.fromEntries(tasks.filter(x=>x.kind!=='suspected_cross_work_visual_reuse').map(x=>[x.provider,x]));
assert.equal(byProvider['purstream'].nextEvidenceTool,'source_episode_identity_coordinate');
const typedMovie=collectNativeProofDebts([
 {client:'tv',provider:'hindmoviez',fixture:'avengers-endgame-2019',
  requestType:'movie',complete:false,blockingStage:'stream_identity_unverified'},
 {client:'tv',provider:'purstream',fixture:'interstellar-2014',
  requestType:'movie',complete:false,blockingStage:'stream_identity_unverified'},
 {client:'tv',provider:'neko-sama',fixture:'boruto-naruto-next-generations-2017-s01e01',
  requestType:'anime',complete:false,blockingStage:'stream_identity_unverified'},
],[],[]);
for(const task of typedMovie.filter(row=>row.requestType==='movie')) {
 assert.equal(task.nextEvidenceTool,'provider_owned_movie_title_and_runtime');
 assert.equal(task.providerJsMutationAllowed,false);
 assert.equal(task.publicationAuthority,false);
}
assert.equal(typedMovie.find(row=>row.requestType==='anime').nextEvidenceTool,
 'source_episode_identity_coordinate');
// Real Mugiwarastream-shaped Node differential: both contexts return two
// streams with no exact URL match, but they share origin+pathname. A different
// query may still encode a different episode. It is not content proof.
// Distinguish from a genuinely different path before choosing the next tool.
const mugiUnmatched=[{
 client:'tv',provider:'mugiwarastream',fixture:'health-anime-95479-s1e1',
 requestType:'anime',complete:false,blockingStage:'node_native_stream_hash_unmatched',
}];
const mugiNodeContext=originPathOverlap=>[{
 client:'tv',provider:'mugiwarastream',fixture:'health-anime-95479-s1e1',
 relation:'no_exact_overlap',enrichedCount:2,minimalCount:2,
 exactUrlOverlap:0,originPathOverlap,
}];
const pathStable=collectNativeProofDebts(mugiUnmatched,[],mugiNodeContext(2));
const pathChanged=collectNativeProofDebts(mugiUnmatched,[],mugiNodeContext(0));
assert.equal(pathStable[0].nextEvidenceTool,'node_url_rotation_vs_native_final_media');
assert.equal(pathChanged[0].nextEvidenceTool,'node_native_final_media_receipt');
for(const row of [...pathStable,...pathChanged]){
 assert.equal(row.providerJsMutationAllowed,false);
 assert.equal(row.publicationAuthority,false);
 assert.equal(row.proofAuthority,false);
}
for(const bad of [true,-1,3,41,'2']) {
 const task=collectNativeProofDebts(mugiUnmatched,[],mugiNodeContext(bad))[0];
 assert.equal(task.contextRelation,'not_run');
 assert.equal(task.providerJsMutationAllowed,false);
}
const missingSourceDespiteRotation=collectNativeProofDebts([
 {client:'tv',provider:'neko-sama',fixture:'high-school-of-the-dead-2010-s01e01',
  complete:false,blockingStage:'stream_identity_unverified'}
],[],[
 {client:'tv',provider:'neko-sama',fixture:'high-school-of-the-dead-2010-s01e01',
  relation:'no_exact_overlap'}
]);
assert.equal(missingSourceDespiteRotation.length,1);
assert.equal(missingSourceDespiteRotation[0].nextEvidenceTool,'source_episode_identity_coordinate');
assert.equal(missingSourceDespiteRotation[0].proofAuthority,false);
assert.equal(missingSourceDespiteRotation[0].providerJsMutationAllowed,false);
assert.equal(byProvider['neko-sama'].nextEvidenceTool,'node_url_rotation_vs_native_final_media');
assert.equal(byProvider['french-manga'].nextEvidenceTool,'hls_segment_decode_and_topology');
assert.equal(byProvider['kurage'].nextEvidenceTool,'official_client_extraction_trace');
const explicitTimeout=collectNativeProofDebts([
 {client:'tv',provider:'kurage',fixture:'darling-in-the-franxx-2018-s01e01',
  complete:false,blockingStage:'official_player_timeout'},
],[],[
 {client:'tv',provider:'kurage',fixture:'darling-in-the-franxx-2018-s01e01',
  relation:'empty_context',enrichedCount:1,minimalCount:0},
]);
assert.equal(explicitTimeout.length,1);
assert.equal(explicitTimeout[0].nextEvidenceTool,'official_player_timeout_trace');
assert.equal(explicitTimeout[0].providerJsMutationAllowed,false);
assert.equal(explicitTimeout[0].publicationAuthority,false);
const minimalRuntimeGap=collectNativeProofDebts([
 {client:'tv',provider:'kurage',fixture:'black-clover-2017-s01e01',
  complete:false,blockingStage:'native_stream_not_observed'},
],[],[
 {client:'tv',provider:'kurage',fixture:'black-clover-2017-s01e01',
  relation:'empty_context',enrichedCount:1,minimalCount:0},
]);
assert.equal(minimalRuntimeGap.length,1);
assert.equal(minimalRuntimeGap[0].nextEvidenceTool,'official_vs_node_request_context');
assert.equal(minimalRuntimeGap[0].proofAuthority,false);
// Node enriched positive + minimal zero, and an official native stream row
// exists. Prioritize a context differential over blindly chasing URL hashes.
// This diagnostic neither validates S/E identity nor grants publication.
const publishedWebflixContextGap=collectNativeProofDebts([{
 client:'tv',provider:'webflix',fixture:'health-tv-1396-s1e1',requestType:'tv',
 complete:false,blockingStage:'node_native_stream_hash_unmatched',
}],[],[{
 client:'tv',provider:'webflix',fixture:'health-tv-1396-s1e1',
 relation:'empty_context',enrichedCount:1,minimalCount:0,
}]);
assert.equal(publishedWebflixContextGap.length,1);
assert.equal(publishedWebflixContextGap[0].nextEvidenceTool,'official_vs_node_request_context');
// Castle-shaped native positive + enriched Node zero must not be sent back
// to URL-rotation exploration when the minimal context has a real source row.
const castleZeroEnriched=collectNativeProofDebts([{
 client:'tv',provider:'castle',fixture:'interstellar',requestType:'movie',
 complete:false,blockingStage:'node_native_stream_hash_unmatched',
}],[],[{
 client:'tv',provider:'castle',fixture:'interstellar',relation:'empty_context',
 enrichedCount:0,minimalCount:1,exactUrlOverlap:0,originPathOverlap:0,
}]);
assert.equal(castleZeroEnriched.length,1);
assert.equal(castleZeroEnriched[0].nextEvidenceTool,'official_vs_node_request_context');
for(const key of ['proofAuthority','publicationAuthority','nativePlaybackAuthority',
 'providerJsMutationAllowed','rawAddressRetained']) assert.equal(castleZeroEnriched[0][key],false);
const castleBothEmpty=collectNativeProofDebts([{
 client:'tv',provider:'castle',fixture:'interstellar',requestType:'movie',
 complete:false,blockingStage:'node_native_stream_hash_unmatched',
}],[],[{
 client:'tv',provider:'castle',fixture:'interstellar',relation:'empty_context',
 enrichedCount:0,minimalCount:0,exactUrlOverlap:0,originPathOverlap:0,
}]);
assert.equal(castleBothEmpty[0].nextEvidenceTool,'node_native_final_media_receipt');
for(const property of ['proofAuthority','publicationAuthority','nativePlaybackAuthority','providerJsMutationAllowed','rawAddressRetained']) {
 assert.equal(publishedWebflixContextGap[0][property],false);
}
// Do NOT infer a context gap from an absent/failed minimal run or an empty
// diagnostic lacking validated positive/zero counts.
for(const context of [
 {relation:'empty_context'},
 {relation:'minimal_failed'},
 {relation:'invalid_comparison'},
 {relation:'no_exact_overlap',enrichedCount:1,minimalCount:1},
]) {
 const task=collectNativeProofDebts([{
  client:'tv',provider:'webflix',fixture:'health-tv-1396-s1e1',requestType:'tv',
  complete:false,blockingStage:'node_native_stream_hash_unmatched',
 }],[],[{client:'tv',provider:'webflix',fixture:'health-tv-1396-s1e1',...context}])[0];
 assert.notEqual(task.nextEvidenceTool,'official_vs_node_request_context');
}
const legacyEmpty=collectNativeProofDebts([
 {client:'tv',provider:'kurage',fixture:'black-clover-2017-s01e01',
  complete:false,blockingStage:'native_stream_not_observed'},
],[],[{client:'tv',provider:'kurage',fixture:'black-clover-2017-s01e01',
  relation:'empty_context'}]);
assert.equal(legacyEmpty[0].nextEvidenceTool,'official_client_extraction_trace');
const forgedContext=collectNativeProofDebts([
 {client:'tv',provider:'kurage',fixture:'black-clover-2017-s01e01',
  complete:false,blockingStage:'native_stream_not_observed'},
],[],[{client:'tv',provider:'kurage',fixture:'black-clover-2017-s01e01',
  relation:'empty_context',enrichedCount:true,minimalCount:0}]);
assert.equal(forgedContext[0].nextEvidenceTool,'official_client_extraction_trace');
const visualTask=tasks.find(x=>x.kind==='suspected_cross_work_visual_reuse');
assert.equal(visualTask.nextEvidenceTool,'cross_work_segment_and_frame_identity');
assert.equal(tasks[0].kind,'suspected_cross_work_visual_reuse');
assert.equal(visualTask.fixtureA,'boruto-naruto-next-generations-2017-s01e01');
assert.equal(visualTask.fixtureB,'high-school-of-the-dead-2010-s01e01');
for(const row of tasks) {
  assert.equal(row.providerJsMutationAllowed,false);
  assert.equal(row.proofAuthority,false);
  assert.equal(row.nativePlaybackAuthority,false);
  assert.equal(row.publicationAuthority,false);
  assert.equal(row.rawAddressRetained,false);
  assert.equal(row.causalHypothesisStatus,'unproven');
  assert(!JSON.stringify(row).includes('http'));
}
const stable=collectNativeProofDebts(identity,visual,context);
assert.deepEqual(tasks,stable);
const capped=collectNativeProofDebts(identity,visual,context,2);
assert.equal(capped.length,2);
assert.equal(capped[0].kind,'suspected_cross_work_visual_reuse');
assert.equal(collectNativeProofDebts([],[],[]).length,0);
const contradict=collectNativeProofDebts(identity,visual,[
 ...context,{client:'tv',provider:'neko-sama',fixture:'boruto-naruto-next-generations-2017-s01e01',relation:'overlap_observed'}]);
assert.equal(contradict.find(x=>x.provider==='neko-sama'&&x.kind!=='suspected_cross_work_visual_reuse').contextRelation,
 'conflicting_context_evidence');
const identityConflict=collectNativeProofDebts([
 identity[0],{...identity[0],blockingStage:'terminal_transport_unverified'},
],[],[]);
assert.equal(identityConflict.length,1);
assert.equal(identityConflict[0].blockedStage,'conflicting_evidence');
assert.equal(identityConflict[0].nextEvidenceTool,'identity_provenance_reconciliation');
assert.equal(identityConflict[0].providerJsMutationAllowed,false);
// Two app-private screenshots are diagnostic-only; a static READY screen
// should route to official player/decoder inspection, not yet another URL
// rotation repair. The same fixture's moving-frame transition still leaves
// HLS/source identity unresolved until independently matched.
const temporalBase = (provider,fixture,temporalState)=>({
 client:'tv',provider,fixture,temporalState,inPlayerFrames:2,
 proofAuthority:false,publicationAuthority:false,providerJsMutationAllowed:false,
});
const temporalRows=[
 temporalBase('purstream','inception-2010','static_or_low_change'),
 temporalBase('neko-sama','boruto-naruto-next-generations-2017-s01e01','static_or_low_change'),
 temporalBase('french-manga','jujutsu-kaisen-2020-s01e01','transition_into_visible_scene_unverified'),
];
const changed=collectNativeProofDebts(identity,visual,context,256,temporalRows);
const find=(rows,id)=>rows.find(x=>x.provider===id&&x.kind==='missing_media_identity_or_transport_proof');
assert.equal(find(changed,'purstream').nextEvidenceTool,'official_player_terminal_frame_probe');
assert.equal(find(changed,'neko-sama').nextEvidenceTool,'official_player_terminal_frame_probe');
assert.equal(find(changed,'french-manga').nextEvidenceTool,'hls_segment_decode_and_topology');
assert.equal(find(changed,'neko-sama').temporalState,'static_or_low_change');
assert.deepEqual(collectNativeProofDebts(identity,visual,context,256,temporalRows),changed);
for(const row of changed) {
 assert.equal(row.providerJsMutationAllowed,false);
 assert.equal(row.proofAuthority,false);
 assert.equal(row.nativePlaybackAuthority,false);
 assert.equal(row.publicationAuthority,false);
}
for(const bad of [
 {...temporalRows[0],proofAuthority:true},
 {...temporalRows[0],publicationAuthority:true},
 {...temporalRows[0],providerJsMutationAllowed:true},
 {...temporalRows[0],inPlayerFrames:1},
 {...temporalRows[0],temporalState:'verified_decoded_media'},
 {...temporalRows[0],fixture:'wrong-fixture'},
 {...temporalRows[0],provider:'evil/../name'},
]) {
 const replaced=collectNativeProofDebts(identity,visual,context,256,[bad]);
 assert.equal(find(replaced,'purstream').nextEvidenceTool,'source_episode_identity_coordinate',bad);
}
const conflictingTemporal=collectNativeProofDebts(identity,visual,context,256,[
 temporalRows[0],{...temporalRows[0],temporalState:'changing_visible_scene_candidate'},
]);
assert.equal(find(conflictingTemporal,'purstream').nextEvidenceTool,'source_episode_identity_coordinate');
assert.equal(find(conflictingTemporal,'purstream').temporalState,'conflicting_visual_temporal_evidence');
console.log('NATIVE_PROOF_DEBT_TEST_OK tasks=5 temporal_frame_priority=true strict_no_mutation=true');
