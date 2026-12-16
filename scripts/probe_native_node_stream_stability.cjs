#!/usr/bin/env node
'use strict';
// Exact candidate, three independent calls with ONE fixed Node context.
// Returns only bounded counts, never URL, digest, host, token or body.
const fs=require('node:fs');
const path=require('node:path');
const os=require('node:os');
const crypto=require('node:crypto');
const {spawnSync}=require('node:child_process');
const {canonicalFixture}=require('./native_corpus_fixture_resolution.cjs');
const {workerContext}=require('./native_provider_identity_sidecar.cjs');
const {parseWorkerOutput,streamIdentity}=require('./nuvio_client_lab.cjs');
const {compareCatalogueIdentity}=require('./canonical_media_identity.cjs');
const {compareNodeContexts}=require('./native_identity_context_relation.cjs');
const sha64=/^[a-f0-9]{64}$/,sha40=/^[a-f0-9]{40}$/,providerRe=/^[a-z][a-z0-9-]{1,79}$/,runRe=/^[0-9]{8,20}$/;
function sha(bytes){return crypto.createHash('sha256').update(bytes).digest('hex')}
function select(ledger,p,run,expected){
 if(!ledger||ledger.schemaVersion!==1||ledger.authority!=='source-retest-only'
 ||ledger.publicationAuthority!==false||ledger.nativePlaybackAuthority!==false
 ||ledger.providerMutationAuthority!==false||!Array.isArray(ledger.rows))throw Error('invalid ledger');
 const found=ledger.rows.filter(x=>x.providerId===p&&x.sourceRunId===run
 &&x.candidateJsSha256===expected&&x.sourceRetestStatus==='FULL OK'
 &&x.publicationAuthority===false&&x.nativePlaybackAuthority===false
 &&x.officialNativeExecutionProven===false&&x.generatedByBrainProgram===false);
 if(found.length!==1||!sha40.test(found[0].sourceNiakvioSha)
 ||!sha64.test(found[0].publishedBaselineSha256))throw Error('ambiguous source');
 return found[0];
}
function sample(rows,fixture,ok){
 const tally={match:0,unknown:0,contradiction:0};
 for(const item of rows) {
  const identity=compareCatalogueIdentity(item,fixture);
  const k=['match','unknown','contradiction'].includes(identity.status)?identity.status:'unknown';
  tally[k]++;
 }
 return {ok,streams:rows,tally};
}
function summarize(samples){
 if(!Array.isArray(samples)||samples.length!==3)throw Error('three replays required');
 const valid=samples.every(x=>x.ok===true&&x.streams.length>0&&x.streams.length<=40);
 const comparisons=[1,2].map(i=>compareNodeContexts(samples[0].streams,samples[i].streams,samples[i].ok));
 const stable=valid&&comparisons.every(x=>x.status==='overlap_observed');
 const divergent=valid&&comparisons.every(x=>x.status==='no_exact_overlap');
 return {repeatCount:3,allWorkersSuccessful:valid,
  streamCounts:samples.map(x=>x.streams.length),
  independentSourceIdentityMatches:samples.map(x=>x.tally.match),
  independentSourceIdentityContradictions:samples.map(x=>x.tally.contradiction),
  exactUrlOverlapCounts:comparisons.map(x=>x.exactUrlOverlap),
  outcome:!valid?'inconclusive':stable?'exact_url_overlap_observed':
   divergent?'same_context_url_variation_observed':'mixed_source_address_observations',
  signedUrlRotationProven:false,contentIdentityProven:false,
  nativePlaybackAuthority:false,providerMutationAuthority:false,
  publicationAuthority:false,rawAddressRetained:false,rawDigestRetained:false};
}
function runWorker(root,file,fixture,context){
 const result=spawnSync(process.execPath,[path.join(root,'scripts/provider_worker.cjs'),
  file,JSON.stringify(fixture),JSON.stringify(context)],
  {cwd:root,encoding:'utf8',timeout:85000,maxBuffer:10*1024*1024});
 if(result.error||result.status!==0)return sample([],fixture,false);
 const decoded=parseWorkerOutput(result.stdout||'');
 const rows=Array.isArray(decoded.streams)?decoded.streams:[];
 if(rows.length>40)return sample([],fixture,false);
 return sample(rows,fixture,decoded.ok===true);
}
function main(){
 const args={};
 for(let i=0;i<process.argv.slice(2).length;i+=2){
  const k=process.argv.slice(2)[i],v=process.argv.slice(2)[i+1];
  if(!k?.startsWith('--')||v==null)throw Error('invalid arg');
  args[k.slice(2).replaceAll('-','_')]=v;
 }
 const root=path.resolve(__dirname,'..');
 const p=String(args.provider||''),run=String(args.source_run_id||'');
 const wanted=String(args.candidate_sha256||''),fixtureSlug=String(args.fixture||'');
 if(!providerRe.test(p)||!runRe.test(run)||!sha64.test(wanted)
 ||!/^[a-z0-9][a-z0-9-]{0,95}$/.test(fixtureSlug))throw Error('invalid scope');
 const ledger=JSON.parse(fs.readFileSync(path.resolve(args.ledger),'utf8'));
 const row=select(ledger,p,run,wanted);
 const archive=path.resolve(args.archive_root);
 const rel=String(row.candidateRelativePath||'');
 if(!/^providers\/[a-z0-9][a-z0-9_.-]*\.js$/.test(rel))throw Error('unowned source');
 const filename=path.resolve(archive,rel);
 if(!filename.startsWith(archive+path.sep))throw Error('escaped archive');
 const fd=fs.openSync(filename,fs.constants.O_RDONLY|fs.constants.O_NOFOLLOW);
 let bytes;
 try{const meta=fs.fstatSync(fd);if(!meta.isFile()||meta.size>1200000)throw Error('size');bytes=fs.readFileSync(fd);}
 finally{fs.closeSync(fd)}
 if(sha(bytes)!==wanted)throw Error('candidate bytes changed');
 const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'niakvio-same-context-'));
 try{
  const snapshot=path.join(tmp,'source.js');
  fs.writeFileSync(snapshot,bytes,{flag:'wx',mode:0o400});
  const fixture=canonicalFixture(root,fixtureSlug);
  const context=workerContext(fixture,'enriched');
  const results=[runWorker(root,snapshot,fixture,context),runWorker(root,snapshot,fixture,context),runWorker(root,snapshot,fixture,context)];
  const output={schemaVersion:1,authority:'repeated-same-node-context-diagnostic-only',
   provider:p,fixture:fixtureSlug,sourceRunId:run,
   sourceNiakvioSha:row.sourceNiakvioSha,candidateJsSha256:wanted,
   ...summarize(results)};
  const file=path.resolve(args.output);
  fs.mkdirSync(path.dirname(file),{recursive:true});
  fs.writeFileSync(file,JSON.stringify(output,null,2)+'\n');
  console.log('FIELD_NATIVE_NODE_SAME_CONTEXT_STABILITY provider='+p+' fixture='+fixtureSlug+
   ' samples=3 streams='+output.streamCounts.join(',')+' identity_matches='+output.independentSourceIdentityMatches.join(',')+
   ' exact_overlap='+output.exactUrlOverlapCounts.join(',')+' outcome='+output.outcome+
   ' candidate_byte_match=true content_identity_proof=false native_proof=false publication=false');
 }finally{fs.rmSync(tmp,{recursive:true,force:true})}
}
if(require.main===module){
 try{main()}catch(_err){console.error('FIELD_NATIVE_NODE_SAME_CONTEXT_STABILITY status=unavailable reason=source_or_environment_integrity_failure raw_address_retained=false publication=false');process.exitCode=2}
}
module.exports={sha,select,summarize};
