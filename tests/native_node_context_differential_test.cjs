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
assert.deepEqual([comparable.enrichedCount,comparable.minimalCount],[1,1]);
const rotatedResult=compareNodeContexts([a],[rotated],true);
assert.equal(rotatedResult.status,'no_exact_overlap');
assert.equal(rotatedResult.exactUrlOverlap,0);
// A changed query does NOT establish a changed work or a failed provider.
assert.equal(rotatedResult.proofAuthority,false);
assert.equal(rotatedResult.publicationAuthority,false);
assert.equal(rotatedResult.rawAddressRetained,false);
assert.equal(compareNodeContexts([a],[other],true).status,'no_exact_overlap');
assert.equal(compareNodeContexts([a],[],true).status,'empty_context');
assert.equal(compareNodeContexts([a],null,false).status,'not_run');
assert.equal(compareNodeContexts([a],[],false).status,'minimal_failed');
assert.equal(compareNodeContexts([{url:'file:///etc/passwd'}],[a],true).status,'invalid_comparison');
assert.equal(compareNodeContexts([{url:'https://unit.example/'}],Array.from({length:41},()=>a),true).status,'invalid_comparison');
for(const result of [comparable,rotatedResult]) {
  const serialized=JSON.stringify(result);
  assert(!serialized.includes('unit.example')&&!serialized.includes('token='));
  assert(!('digests' in result));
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
} finally {fs.rmSync(tmp,{recursive:true,force:true});}
