'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const {boundedDistinctHostsForCandidate:limit,isSourceOwnedNamedMovieReaderCandidate:eligible}
 = require('../scripts/source_owned_reader_budget.cjs');
const candidate = {
  canonical_id: 'any-source-owned-movie',
  local_patches:[{type:'patch_profile',engine:'adaptive_runtime_recovery',
    options:{new_strategy_id:'external_player_script_request_bootstrap_v1',
      scripted_request_mining:true,types:['movie','tv'],
      source_reader_origins:['https://current.example','https://legacy.example']}}],
};
assert.equal(eligible(candidate),true);
assert.equal(limit(candidate,{maxFetches:30,configuredDistinctHosts:20}),30);
assert.equal(limit(candidate,{maxFetches:22,configuredDistinctHosts:20}),22);
assert.equal(limit(candidate,{maxFetches:60,configuredDistinctHosts:20}),36);
assert.equal(limit(candidate,{maxFetches:30,configuredDistinctHosts:31}),30);
assert.equal(limit({},{}),20);
assert.equal(limit({local_patches:[]},{}),20);
assert.equal(limit({...candidate,local_patches:[{type:'patch_profile',engine:'adaptive_runtime_recovery',
  options:{scripted_request_mining:true,source_reader_origins:[],types:['movie']}}]},{}),20);
assert.equal(limit({...candidate,local_patches:[{type:'patch_profile',engine:'adaptive_runtime_recovery',
  options:{scripted_request_mining:false,source_reader_origins:['https://current.example'],types:['movie']}}]},{}),20);
assert.equal(limit({...candidate,local_patches:[{type:'patch_profile',engine:'adaptive_runtime_recovery',
  options:{scripted_request_mining:true,source_reader_origins:['https://current.example'],types:['tv']}}]},{}),20);
assert.equal(limit({...candidate,local_patches:[{type:'patch_profile',engine:'adaptive_runtime_recovery',
  options:{scripted_request_mining:true,source_reader_origins:['http://localhost'],types:['movie']}}]},{}),20);
assert.equal(limit({...candidate,local_patches:[{type:'patch_profile',engine:'malicious-player-code',
  options:{scripted_request_mining:true,source_reader_origins:['https://current.example'],types:['movie']}}]},{}),20);
const worker=fs.readFileSync(require('node:path').join(__dirname,'../scripts/health_check.mjs'),'utf8');
assert.ok(worker.includes('boundedDistinctHostsForCandidate(candidate,'),'worker must really apply bounded source-owned host allowance');
assert.ok(worker.includes('maxFetches: Number(modeConfig.max_provider_fetches || 30)'),'fetch cap must not be disabled');
assert.ok(worker.includes('maxTotalResponseBytes: Number(modeConfig.max_provider_total_response_bytes || 20 * 1024 * 1024)'),'byte cap must not be disabled');
console.log('FIELD_BRAIN_FAIR_READER_HOST_CAP generic_named_movie_only=true old_other_family=20 source_owned=30 max_fetches_unchanged=true network_guard_unchanged=true');
