#!/usr/bin/env node
'use strict';
// Strict offline regression on the production Node overlap primitive and Brain.
// No network or player fixture. Never promotes a URL comparison as content proof.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const root=path.resolve(__dirname,'..');
const {compareNodeContexts}=require('../scripts/native_identity_context_relation.cjs');
const a={url:'https://unit.example/media/master.m3u8?token=opaque-a'};
const aCopy={url:a.url};
const rotated={url:'https://unit.example/media/master.m3u8?token=opaque-b'};
const other={url:'https://unit.example/other/master.m3u8?token=opaque-c'};
const comparable=compareNodeContexts([a],[aCopy],true);
assert.equal(comparable.status,'overlap_observed');
assert.equal(comparable.exactUrlOverlap,1);
assert.equal(comparable.originPathOverlap,1);
assert.deepEqual([comparable.enrichedCount,comparable.minimalCount],[1,1]);
const rotatedResult=compareNodeContexts([a],[rotated],true);
assert.equal(rotatedResult.status,'no_exact_overlap');
assert.equal(rotatedResult.exactUrlOverlap,0);
assert.equal(rotatedResult.originPathOverlap,1);
assert.equal(rotatedResult.proofAuthority,false);
// A changed query does NOT establish a changed work or a failed provider.
assert.equal(rotatedResult.proofAuthority,false);
assert.equal(rotatedResult.publicationAuthority,false);
assert.equal(rotatedResult.rawAddressRetained,false);
assert.equal(compareNodeContexts([a],[other],true).status,'no_exact_overlap');
assert.equal(compareNodeContexts([a],[other],true).originPathOverlap,0);
assert.equal(compareNodeContexts([a],[],true).originPathOverlap,0);
assert.equal(compareNodeContexts([a],null,false).originPathOverlap,null);
const differentEpisodeSamePath=compareNodeContexts(
 [{url:'https://unit.example/watch?v=S01E01'}],
 [{url:'https://unit.example/watch?v=S02E05'}],true);
assert.equal(differentEpisodeSamePath.exactUrlOverlap,0);
assert.equal(differentEpisodeSamePath.originPathOverlap,1);
assert.equal(differentEpisodeSamePath.proofAuthority,false);
assert.equal(differentEpisodeSamePath.publicationAuthority,false);
assert.equal(compareNodeContexts([a],[],true).status,'empty_context');
assert.equal(compareNodeContexts([a],null,false).status,'not_run');
assert.equal(compareNodeContexts([a],[],false).status,'minimal_failed');
assert.equal(compareNodeContexts([a],undefined,false).status,'minimal_failed');
assert.equal(compareNodeContexts([a],undefined,true).status,'invalid_comparison');
assert.equal(compareNodeContexts([{url:'file:///etc/passwd'}],[a],true).status,'invalid_comparison');
assert.equal(compareNodeContexts([{url:'https://unit.example/'}],Array.from({length:41},()=>a),true).status,'invalid_comparison');
for(const result of [comparable,rotatedResult]) {
  const serialized=JSON.stringify(result);
  assert(!serialized.includes('unit.example')&&!serialized.includes('token='));
  assert(!('digests' in result));
  assert(!('originPathDigests' in result));
}
console.log('NATIVE_NODE_CONTEXT_PRIMITIVE_OK no_network=true authority=false');

const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'niakvio-node-context-'));
try {
  const log=path.join(tmp,'native.log'),output=path.join(tmp,'brain.json');
  const marker=(provider,fixture,relation,overlap,tail='')=>
    'FIELD_NATIVE_NODE_CONTEXT_DIFF client=tv provider='+provider+
    ' fixture='+fixture+' relation='+relation+
    ' exact_url_overlap='+overlap+
    ' proof_authority=false publication_authority=false provider_mutation_allowed=false raw_address_retained=false'+tail;
  const lines=[
    marker('purstream','inception-2010','overlap_observed','1'),
    marker('purstream','inception-2010','overlap_observed','1'),
    marker('neko-sama','boruto-naruto-next-generations-2017-s01e01','no_exact_overlap','0'),
    marker('purstream','inception-2010','no_exact_overlap','0'), // conflicting evidence: fail closed
    marker('invalid','bad','overlap_observed','0'), // mismatch, reject
    marker('invalid','bad','no_exact_overlap','1'), // mismatch, reject
    marker('invalid','bad','overlap_observed','NaN'), // reject
    marker('invalid','bad','not_run','40'), // reject
    marker('invalid','bad','overlap_observed','41'), // reject
    marker('invalid','bad','overlap_observed','1').replace('proof_authority=false','proof_authority=true'),
    marker('invalid','bad','overlap_observed','1').replace('raw_address_retained=false','raw_address_retained=true'),
    marker('invalid','bad','overlap_observed','1').replace('provider_mutation_allowed=false','provider_mutation_allowed=true'),
  ];
  fs.writeFileSync(log,lines.join('\n')+'\n');
  const p=spawnSync(process.execPath,[
    path.join(root,'engine_v2/scripts/diagnose-native-reader.mjs'),
    '--output',output,log,
  ],{cwd:root,encoding:'utf8',timeout:45000,
    env:{...process.env,NIAKVIO_BRAIN_NONBLOCKING:'1'}});
  assert.equal(p.status,0,p.stderr||p.stdout);
  const brain=JSON.parse(fs.readFileSync(output,'utf8'));
  assert.equal(brain.nativeNodeContextDiagnosticObserved,2);
  assert.equal(brain.nativeNodeContextExactUrlOverlapObserved,0);
  assert.equal(brain.nativeNodeContextNoExactOverlapObserved,1);
  const byName=Object.fromEntries(brain.nativeNodeContextDiagnostics.map(row=>[row.provider,row]));
  assert.equal(byName.purstream.relation,'conflicting_context_evidence');
  assert.equal(byName.purstream.exactUrlOverlap,null);
  assert.equal(byName['neko-sama'].relation,'no_exact_overlap');
  assert.equal(byName['neko-sama'].enrichedCount,null,'legacy no-count markers stay unclassified');
  assert.equal(byName['neko-sama'].minimalCount,null);
  for(const entry of brain.nativeNodeContextDiagnostics) {
    assert.equal(entry.proofAuthority,false);
    assert.equal(entry.publicationAuthority,false);
    assert.equal(entry.nativePlaybackAuthority,false);
    assert.equal(entry.providerJsMutationAllowed,false);
    assert.equal(entry.rawAddressRetained,false);
  }
  assert.equal(brain.policy.nodeContextDiagnosticProviderMutationAllowed,false);
  assert.equal(brain.policy.nodeContextDiagnosticIdentityAuthority,false);
  assert(!JSON.stringify(brain.nativeNodeContextDiagnostics).includes('unit.example'));
  assert(!JSON.stringify(brain.nativeNodeContextDiagnostics).includes('token='));
  console.log('NATIVE_NODE_CONTEXT_BRAIN_OK distinct=2 contradictory_closed=true bad_markers_rejected=true');

  // This real-work-shaped differential is purely diagnostic: enriched Node
  // finds a stream but the client-like minimal context (and native) find none.
  fs.writeFileSync(log,[
    'FIELD_NATIVE_IDENTITY_PLAYBACK_JOIN provider=kurage fixture=black-clover-2017-s01e01 client=tv exact_provider_bytes=true exact_stream_join=false identity_matches=0 transport_verified=false complete=false native_streams=0 blocking_stage=native_stream_not_observed raw_address_retained=false',
    marker('kurage','black-clover-2017-s01e01','empty_context','0',
      ' node_enriched_streams=1 node_minimal_streams=0'),
    marker('evil','malformed','empty_context','0',
      ' node_enriched_streams=1 node_minimal_streams=999'),
  ].join('\n')+'\n');
  const rerun=spawnSync(process.execPath,[
    path.join(root,'engine_v2/scripts/diagnose-native-reader.mjs'),
    '--output',output,log,
  ],{cwd:root,encoding:'utf8',timeout:45000,
    env:{...process.env,NIAKVIO_BRAIN_NONBLOCKING:'1'}});
  assert.equal(rerun.status,0,rerun.stderr||rerun.stdout);
  const contextual=JSON.parse(fs.readFileSync(output,'utf8'));
  assert.equal(contextual.nativeNodeContextDiagnosticObserved,1);
  assert.equal(contextual.nativeNodeContextDiagnostics[0].enrichedCount,1);
  assert.equal(contextual.nativeNodeContextDiagnostics[0].minimalCount,0);
  assert.equal(contextual.nativeProofDebtTasks.length,1);
  assert.equal(contextual.nativeProofDebtTasks[0].nextEvidenceTool,'official_vs_node_request_context');
  assert.equal(contextual.nativeProofDebtTasks[0].providerJsMutationAllowed,false);
  assert.equal(contextual.nativeProofDebtTasks[0].publicationAuthority,false);
  // Verify the exact real shell producer's Python helper: JSON sidecar =>
  // sanitised marker => Brain fixture log. No network, no raw URL persistence.
  const sourceSha='a'.repeat(40);
  const sidecarFile=path.join(tmp,'sidecar.json');
  const helper=path.join(root,'scripts/emit_native_node_context_marker.py');
  const validSidecar={
    schemaVersion:1,
    authority:'current-byte-provider-identity-sidecar',
    sourceNiakvioSha:sourceSha,provider:'neko-sama',
    fixture:'boruto-naruto-next-generations-2017-s01e01',
    rawAddressRetained:false, proofAuthority:false,
    publicationAuthority:false,
    rows:[{streamSha256:'b'.repeat(64),status:'unknown',reason:'insufficient_identity_metadata'}],
    nodeContextUrlComparison:{
      status:'no_exact_overlap',enrichedCount:1,minimalCount:1,
      exactUrlOverlap:0, proofAuthority:false,
      publicationAuthority:false,rawAddressRetained:false,
    },
    extraUntrustedUrl:'https://unit.example/video?secret=cannot-leak',
  };
  fs.writeFileSync(sidecarFile,JSON.stringify(validSidecar));
  function generateMarker(sidecarSha=sourceSha) {
    return spawnSync('python3',[helper,'--sidecar',sidecarFile,
      '--provider','neko-sama',
      '--fixture','boruto-naruto-next-generations-2017-s01e01',
      '--source-sha',sidecarSha],{encoding:'utf8',timeout:15000});
  }
  let m=generateMarker();
  assert.equal(m.status,0,m.stderr);
  assert.match(m.stdout,/relation=no_exact_overlap exact_url_overlap=0 node_enriched_streams=1 node_minimal_streams=1/);
  assert(!m.stdout.includes('unit.example')&&!m.stdout.includes('secret='));
  assert(!m.stdout.includes('bbbbbbbbbbbbbbbb'));
  // Invalid scope/sidecar authority and contradictory counts never produce
  // a positive diagnostic or leak malicious payloads.
  m=generateMarker('c'.repeat(40));
  assert.equal(m.status,0);
  assert.match(m.stdout,/state=unavailable/);
  validSidecar.nodeContextUrlComparison.exactUrlOverlap=1;
  fs.writeFileSync(sidecarFile,JSON.stringify(validSidecar));
  m=generateMarker();
  assert.match(m.stdout,/state=unavailable/);
  validSidecar.nodeContextUrlComparison.exactUrlOverlap=0;
  validSidecar.nodeContextUrlComparison.enrichedCount=true;
  fs.writeFileSync(sidecarFile,JSON.stringify(validSidecar));
  m=generateMarker();
  assert.match(m.stdout,/state=unavailable/);
  validSidecar.nodeContextUrlComparison.enrichedCount=1;
  validSidecar.nodeContextUrlComparison.proofAuthority=true;
  fs.writeFileSync(sidecarFile,JSON.stringify(validSidecar));
  m=generateMarker();
  assert.match(m.stdout,/state=unavailable/);
  assert(!m.stdout.includes('unit.example'));
  console.log('NATIVE_NODE_CONTEXT_MARKER_OK exact_scope=true secrets_redacted=true');
} finally {fs.rmSync(tmp,{recursive:true,force:true});}
