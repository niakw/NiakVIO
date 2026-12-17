'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

// Execute the real production parser, HTTP classification and probeStream
// without executing the CLI or contacting a third-party provider.
const sourcePath = process.env.NIAKVIO_HEALTH_SOURCE || path.join(__dirname, '../scripts/health_check.mjs');
const source = fs.readFileSync(sourcePath, 'utf8');
function section(start, end) {
  const a = source.indexOf(start), b = source.indexOf(end, a + start.length);
  assert.ok(a >= 0 && b > a, start);
  return source.slice(a,b);
}
function fn(name) { return section('function '+name+'(', '\nfunction '); }
const code = [
  section('function normalizeLanguage(', 'function parseMpd('),
  ...['bodyKind','classifyHttp','classifyNetworkError','looksLikeChallenge','qualityToHeight','sanitizeError','playbackCategory'].map(fn),
  section('async function probeStream(', '\nfunction '),
  'globalThis.probe = probeStream;',
].join('\n');
const {probeHealthHlsPath} = require(path.join(path.dirname(sourcePath),'hls_health_path.cjs'));
const root = 'https://local.test/';
const manifest = (...lines) => '#EXTM3U\n'+lines.join('\n')+'\n';
const leaf = manifest('#EXT-X-TARGETDURATION:10','#EXTINF:10,','seg.ts','#EXT-X-ENDLIST');
const variant = (height,group) => '#EXT-X-STREAM-INF:BANDWIDTH=200000'+(height?',RESOLUTION=640x'+height:'')+(group?',AUDIO="'+group+'"':'');
const audio = (group,url) => '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="'+group+'",NAME="English",LANGUAGE="en",DEFAULT=YES'+(url?',URI="'+url+'"':'');
async function run(master, opts={}) {
  const requests = [];
  const rows = {'master.m3u8':master,'good.m3u8':leaf,'audio.m3u8':leaf,'seg.ts':'G'+'x'.repeat(500)};
  const fetchProbe = async(url) => {
    const parsed = new URL(url); assert.equal(parsed.origin,'https://local.test');
    const key = parsed.pathname.slice(1); requests.push(key);
    const data = rows[key];
    return {ok:data!==undefined,status:data!==undefined?200:404,finalUrl:url,
      body:Buffer.from(data||'missing'),contentType:key.endsWith('.m3u8')?'application/vnd.apple.mpegurl':'video/mp2t'};
  };
  const ctx=vm.createContext({URL,Buffer,fetchProbe,probeHealthHlsPath,
    decodeVideoSample:async()=>({outcome:opts.decodeFailed?'failed':'decoded',framesDecoded:opts.decodeFailed?0:1}),
    compareCatalogueIdentity:()=>({status:opts.contradiction?'contradiction':'unknown'}),
    ACCEPTED_AUDIO:new Set(['en','fr']),ACCEPTED_SUBTITLES:new Set(['en','fr'])});
  vm.runInContext(code,ctx);
  const result=await ctx.probe({url:root+'master.m3u8',quality:'2160p'},
    {probe_first_segment:true,probe_best_variant:true,verify_media_decode:true,verify_fixture_duration_identity:true,
      minimum_vod_duration_seconds:1,probe_subtitles:false},
    {expectedDurationMinutes:opts.duration||10/60});
  assert.equal(result.error,undefined);
  return {result,requests};
}
(async()=>{
  const fallback=await run(manifest(variant(2160),'dead.m3u8',variant(360),'good.m3u8'));
  assert.equal(fallback.result.playback_verified,true);
  assert.equal(fallback.result.effective_height,360);
  assert.equal(fallback.result.media_decode.outcome,'decoded');
  const unknown=await run(manifest(variant(2160),'dead.m3u8',variant(null),'good.m3u8'));
  assert.equal(unknown.result.playback_verified,true);
  assert.equal(unknown.result.effective_height,null);
  const matching=await run(manifest(audio('other','dead.m3u8'),audio('right','audio.m3u8'),variant(360,'right'),'good.m3u8'));
  assert.equal(matching.result.playback_verified,true);
  assert.equal(matching.result.audio_segment_reachable,true);
  assert.ok(!matching.requests.includes('dead.m3u8'));
  const nonexistent=await run(manifest(audio('other','audio.m3u8'),variant(360,'absent'),'good.m3u8'));
  assert.equal(nonexistent.result.playback_verified,false);
  const inband=await run(manifest(audio('other','dead.m3u8'),audio('right',null),variant(360,'right'),'good.m3u8'));
  assert.equal(inband.result.playback_verified,true);
  assert.equal(inband.result.audio_segment_reachable,null);
  const ordinary=manifest(variant(360),'good.m3u8');
  assert.equal((await run(ordinary,{duration:90})).result.category,'duration_identity_mismatch');
  assert.equal((await run(ordinary,{contradiction:true})).result.category,'content_identity_mismatch');
  assert.equal((await run(ordinary,{decodeFailed:true})).result.playback_verified,false);
  const cap=await run(manifest(variant(2160),'bad1.m3u8',variant(1080),'bad2.m3u8',variant(720),'bad3.m3u8',variant(360),'good.m3u8'));
  assert.equal(cap.result.playback_verified,false);
  assert.equal(cap.result.hls_probe_inconclusive,true);
  assert.equal(cap.result.hls_variants_attempted,3);
  assert.ok(!cap.requests.includes('good.m3u8'));
  assert.equal((await run(manifest('#EXT-X-MAP:URI="init.mp4"','#EXT-X-ENDLIST'))).result.playback_verified,false);
  console.log('Deep HLS integration: 10 controlled cases passed; decoder seam only, no production or native certification.');
})().catch(err=>{console.error(err);process.exitCode=1;});
