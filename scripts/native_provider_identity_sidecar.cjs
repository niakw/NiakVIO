#!/usr/bin/env node
'use strict';

const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { spawnSync } = require('node:child_process');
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
function runWorker(root, providerPath, fixture){
  const context=buildWorkerContext('tv',fixture,{
    locale:'fr-FR',languages:['fr-FR','fr'],max_settings_profiles:4,
    max_fetches:45,max_response_bytes:5*1024*1024,max_total_response_bytes:24*1024*1024,
    max_distinct_hosts:20,max_redirects:5,
  });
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
function main(){
  const a=parseArgs(process.argv.slice(2));
  const root=path.resolve(a.root||process.cwd());
  const provider=String(a.provider||'').trim().toLowerCase();
  const fixtureSlug=String(a.fixture||'').trim();
  const sourceSha=String(a.source_sha||'').trim().toLowerCase();
  if(!provider||!fixtureSlug||!SHA40.test(sourceSha))throw new Error('provider, fixture and exact source SHA are required');
  const manifestPath=path.resolve(root,a.manifest||'manifest.json');
  const manifest=JSON.parse(fs.readFileSync(manifestPath,'utf8'));
  const manifestRow=resolveProvider(manifest,provider);
  const providerPath=path.resolve(path.dirname(manifestPath),String(manifestRow.filename));
  const relative=path.relative(root,providerPath).replace(/\\/g,'/');
  if(relative.startsWith('../')||!relative.startsWith('providers/')||!fs.statSync(providerPath).isFile()){
    throw new Error('active provider must resolve inside providers/');
  }
  const lab=JSON.parse(fs.readFileSync(path.join(root,'.github/triggers/nuvio-client-lab.json'),'utf8'));
  const fixture=findFixture(lab,fixtureSlug);
  if(!fixture)throw new Error('unknown fixture: '+fixtureSlug);
  const providerArtifactSha256=sha256(fs.readFileSync(providerPath));
  const worker=runWorker(root,providerPath,fixture);
  const streams=Array.isArray(worker.streams)?worker.streams.slice(0,40):[];
  const rows=streams.map((stream,index)=>{
    const address=String(stream&&stream.url||'').trim();
    if(!address)return null;
    const identity=streamIdentity(stream,fixture);
    return {
      index,
      streamSha256:sha256(address),
      status:['match','unknown','contradiction'].includes(identity.status)?identity.status:'unknown',
      reason:safeReason(identity.reason),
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
    workerOk:worker.ok===true,
    streamCount:streams.length,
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
  console.log('FIELD_NATIVE_PROVIDER_IDENTITY_SIDECAR provider='+provider+' fixture='+fixtureSlug+
    ' streams='+streams.length+' matches='+matches+' unknown='+unknown+' contradictions='+contradictions+
    ' exact_bundle=true raw_address_retained=false playback_authority=false');
}
if(require.main===module){
  try{main()}catch(error){console.error('native provider identity sidecar failed: '+String(error&&error.message||error).replace(/https?:\\/\\/\\S+/g,'[endpoint]').slice(0,500));process.exit(2)}
}
module.exports={findFixture,safeReason,sha256};
