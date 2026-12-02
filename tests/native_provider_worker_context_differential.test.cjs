#!/usr/bin/env node
'use strict';
// This test uses no external network, provider media, secrets or fixture proxies.
const assert=require('node:assert/strict');
const {workerContext,diagnosticSummary}=require('../scripts/native_provider_identity_sidecar.cjs');
const fixture={tmdbId:'95479',mediaType:'anime',title:'Synthetic anime',season:1,episode:1};
const enriched=workerContext(fixture,'enriched');
const minimal=workerContext(fixture,'minimal');
assert.deepEqual(enriched.fixtureMetadata,fixture);
assert.equal(enriched.maxSettingsProfiles,4);
assert.equal(minimal.fixtureMetadata,undefined);
assert.equal(minimal.maxSettingsProfiles,1);
assert.deepEqual(minimal.settings,{});
assert.equal(minimal.singleProfileZeroStreamPreflight,true);
assert.equal(minimal.platform,'android-tv');
assert.equal(minimal.clientRuntimeLab.invocationContract,'positional-compatible');
assert.equal(enriched.clientRuntimeLab.invocationContract,'positional-compatible');
for(const value of ['missing','test','']) {
  if(!value)continue;
  assert.throws(()=>workerContext(fixture,value),/invalid sidecar context mode/);
}
const info=diagnosticSummary({
  ok:true,stream_count:3,
  environment_context:{settings_profiles_tested:2,selected_settings_profile:'alt-vf'},
  network_observations:[
    {stage:'metadata',synthetic_fixture_fallback:true},
    {stage:'player',synthetic_fixture_fallback:false},
  ],
});
assert.deepEqual(info,{
  workerOk:true,streamCount:3,selectedSettingsProfile:'alt-vf',
  settingsProfilesTested:2,syntheticTmdbFallbackCount:1,
});
assert.equal(diagnosticSummary(null).workerOk,false);
assert.equal(diagnosticSummary(null).streamCount,0);
assert(!JSON.stringify(info).includes('http'));
console.log('Native enriched vs minimal Node context diagnostic contract passed');
