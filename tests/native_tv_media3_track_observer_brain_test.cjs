#!/usr/bin/env node
'use strict';
// Synthetic contract ONLY. Runtime evidence must come from the official TV
// PlayerView. No streaming, decoding, or content identity is claimed.
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {spawnSync}=require('node:child_process');
const root=path.resolve(__dirname,'..');
const tmp=fs.mkdtempSync(path.join(os.tmpdir(),'niakvio-media3-tracks-'));
const provider64=Buffer.from('purstream').toString('base64url');
const encode=v=>Buffer.from(v).toString('base64url');
const scope='client=tv fixture=health-tv-1396-s1e1 provider64='+provider64+
  ' request_type=tv route_mode=declared';
function player(index,extras) {
 return 'FIELD_NATIVE_PLAYER '+scope+' index='+index+
 ' state=ready engine=nuvio-tv-production production_surface=true'+
 ' diagnostic_played=true video_width=1280 video_height=720 duration_seconds=3500'+
 ' audio_track_count=0 subtitle_track_count=0 '+extras;
}
try{
 const log=path.join(tmp,'native.log'),out=path.join(tmp,'brain.json');
 fs.writeFileSync(log,[
  'FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=health-tv-1396-s1e1 providers=1',
  'FIELD_NATIVE_RESULT '+scope+' duration_ms=50 enabled=true count=5',
  'FIELD_NATIVE_ROW '+scope+' index=0 stream_sha256='+('a'.repeat(64)),
  'FIELD_NATIVE_ROW '+scope+' index=1 stream_sha256='+('b'.repeat(64)),
  'FIELD_NATIVE_ROW '+scope+' index=2 stream_sha256='+('c'.repeat(64)),
  'FIELD_NATIVE_ROW '+scope+' index=3 stream_sha256='+('d'.repeat(64)),
  'FIELD_NATIVE_ROW '+scope+' index=4 stream_sha256='+('e'.repeat(64)),
  player(0,'media3_track_state=observed media3_audio_formats=2 media3_audio_supported=2'+
    ' media3_audio_selected=1 media3_audio_languages64='+encode('fr,en')+
    ' media3_text_formats=2 media3_text_supported=2 media3_text_selected=0'+
    ' media3_text_languages64='+encode('fr,en')),
  player(1,'media3_track_state=observed media3_audio_formats=99999 media3_audio_supported=0'+
    ' media3_audio_selected=99999 media3_audio_languages64='+encode('https://secret.example?q=1')+
    ' media3_text_formats=not-a-number media3_text_supported=0 media3_text_selected=0'+
    ' media3_text_languages64='+encode('id:SECRET')),
  player(2,'media3_track_state=tracks_pending media3_audio_formats=2 media3_audio_supported=2'+
    ' media3_audio_selected=1 media3_text_formats=2 media3_text_selected=1'),
  // One selected default audio format is not automatically a missing menu.
  player(3,'media3_track_state=observed media3_audio_formats=1 media3_audio_supported=1'+
    ' media3_audio_selected=1 media3_text_formats=0 media3_text_supported=0'+
    ' media3_text_selected=0'),
  // A contradictory native count cannot create an UI-gap verdict.
  player(4,'media3_track_state=observed media3_audio_formats=1 media3_audio_supported=1'+
    ' media3_audio_selected=2 media3_text_formats=1 media3_text_supported=2'+
    ' media3_text_selected=0'),
  'FIELD_NATIVE_CORPUS_END client=tv fixture=health-tv-1396-s1e1 errors=0',
 ].join('\n')+'\n');
 const run=spawnSync(process.execPath,[
   path.join(root,'engine_v2/scripts/diagnose-native-reader.mjs'),
   '--output',out,log,
 ],{cwd:root,encoding:'utf8',timeout:45000,
   env:{...process.env,NIAKVIO_BRAIN_NONBLOCKING:'1'}});
 assert.equal(run.status,0,run.stderr||run.stdout);
 const brain=JSON.parse(fs.readFileSync(out,'utf8'));
 assert.equal(brain.nativeTvMedia3TrackDiagnosticObserved,5);
 assert.equal(brain.nativeTvMedia3TrackUiGapObserved,1);
 const byIndex=Object.fromEntries(brain.nativeTvMedia3TrackDiagnostics.map(r=>[r.index,r]));
 const good=byIndex[0],forged=byIndex[1],pending=byIndex[2];
 const single=byIndex[3],contradictory=byIndex[4];
 assert.equal(good.media3TrackState,'observed');
 assert.equal(good.media3AudioSelected,1);
 assert.equal(good.media3TextFormats,2);
 assert.equal(good.media3AudioLanguages,'fr,en');
 assert.equal(good.audioUiObserverGap,true);
 assert.equal(good.subtitleUiObserverGap,true);
 assert.equal(good.diagnosis,'native_tracks_present_but_tv_ui_unverified');
 assert.equal(good.nextEvidenceTool,'official_player_track_menu_vs_media3');
 assert.equal(forged.media3AudioSelected,-1);
 assert.equal(forged.media3TextFormats,-1);
 assert.equal(forged.media3AudioLanguages,'');
 assert.equal(forged.audioUiObserverGap,false);
 assert.equal(forged.subtitleUiObserverGap,false);
 assert.equal(pending.media3TrackState,'tracks_pending');
 assert.equal(pending.audioUiObserverGap,false);
 assert.equal(pending.subtitleUiObserverGap,false);
 assert.equal(single.audioUiObserverGap,false);
 assert.equal(single.subtitleUiObserverGap,false);
 assert.equal(contradictory.audioUiObserverGap,false);
 assert.equal(contradictory.subtitleUiObserverGap,false);
 for(const row of brain.nativeTvMedia3TrackDiagnostics) {
  for(const key of ['proofAuthority','publicationAuthority',
    'nativePlaybackAuthority','providerJsMutationAllowed',
    'contentIdentityAuthority','rawAddressRetained']) assert.equal(row[key],false,key);
 }
 const serialized=JSON.stringify(brain.nativeTvMedia3TrackDiagnostics);
 assert(!serialized.includes('secret.example') && !serialized.includes('SECRET'));
 console.log('NATIVE_TV_MEDIA3_TRACK_BRAIN_OK real_player_required=true'+
   ' ui_gap=1 malformed_pending_single_and_conflict_refused=true authority=false');
}finally{
 fs.rmSync(tmp,{recursive:true,force:true});
}
