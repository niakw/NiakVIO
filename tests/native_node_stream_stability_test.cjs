#!/usr/bin/env node
'use strict';
const assert=require('node:assert/strict');
const {select,summarize}=require('../scripts/probe_native_node_stream_stability.cjs');
const ledger={schemaVersion:1,authority:'source-retest-only',publicationAuthority:false,nativePlaybackAuthority:false,
 providerMutationAuthority:false,rows:[{providerId:'mugiwarastream',sourceRunId:'49404157057',sourceNiakvioSha:'a'.repeat(40),
 candidateJsSha256:'b'.repeat(64),publishedBaselineSha256:'c'.repeat(64),sourceRetestStatus:'FULL OK',
 publicationAuthority:false,nativePlaybackAuthority:false,officialNativeExecutionProven:false,generatedByBrainProgram:false}]};
assert.equal(select(ledger,'mugiwarastream','49404157057','b'.repeat(64)).sourceRetestStatus,'FULL OK');
for(const broken of [{...ledger,publicationAuthority:true},{...ledger,rows:[]},{...ledger,rows:ledger.rows.concat(ledger.rows)},
 {...ledger,rows:[{...ledger.rows[0],sourceNiakvioSha:'bad'}]},
 {...ledger,rows:[{...ledger.rows[0],officialNativeExecutionProven:true}]}])
 assert.throws(()=>select(broken,'mugiwarastream','49404157057','b'.repeat(64)));
const row=token=>({url:'https://unit.example/media/master.m3u8?token='+token});
const sample=(token,ok=true)=>({ok,streams:token?[row(token)]:[],
 tally:{match:token?1:0,unknown:0,contradiction:0}});
const rotated=summarize([sample('a'),sample('b'),sample('c')]);
assert.equal(rotated.outcome,'same_context_url_variation_observed');
assert.deepEqual(rotated.exactUrlOverlapCounts,[0,0]);
const stable=summarize([sample('a'),sample('a'),sample('a')]);
assert.equal(stable.outcome,'exact_url_overlap_observed');
assert.equal(summarize([sample('a'),sample('b'),sample('a')]).outcome,'mixed_source_address_observations');
assert.equal(summarize([sample('a'),sample('',false),sample('c')]).outcome,'inconclusive');
assert.throws(()=>summarize([sample('a')]));
for(const x of [rotated,stable]) {
 const json=JSON.stringify(x);
 assert(!json.includes('unit.example')&&!json.includes('token=')&&!json.includes('https:'));
 for(const k of ['signedUrlRotationProven','contentIdentityProven','nativePlaybackAuthority','providerMutationAuthority','publicationAuthority','rawAddressRetained','rawDigestRetained'])
  assert.equal(x[k],false);
}
console.log('Native Node identical-context source-stability oracle: tested volatile/stable/negative, proof=false');
