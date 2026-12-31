'use strict';
const assert = require('node:assert/strict');
const { parseHls, probeDirectMedia } = require('../scripts/direct_media_probe.cjs');

function response(url, body, type = 'application/vnd.apple.mpegurl', status = 200) {
  return new Response(body, { status, headers: { 'content-type': type } });
}

function fakeGuard(map) {
  return async function guardedFetch(_fetchImpl, raw) {
    const url = String(raw);
    const item = map[url];
    if (item instanceof Error) throw item;
    if (!item) return response(url, 'not found', 'text/plain', 404);
    const result = response(url, item.body, item.type, item.status || 200);
    Object.defineProperty(result, 'url', { value: url });
    return result;
  };
}

(async () => {
  const masterUrl = 'https://media.test/master.m3u8';
  const videoUrl = 'https://media.test/video.m3u8';
  const audioUrl = 'https://media.test/audio.m3u8';
  const videoSeg = 'https://media.test/video.ts';
  const audioSeg = 'https://media.test/audio.aac';
  const master = '#EXTM3U\n#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aud",LANGUAGE="fr",URI="audio.m3u8"\n#EXT-X-STREAM-INF:BANDWIDTH=2000000,AUDIO="aud"\nvideo.m3u8\n';
  const video = '#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\nvideo.ts\n#EXT-X-ENDLIST\n';
  const audio = '#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\naudio.aac\n#EXT-X-ENDLIST\n';
  const parsed = parseHls(master, masterUrl);
  assert.equal(parsed.valid, true);
  assert.deepEqual(parsed.variants, [videoUrl]);
  assert.deepEqual(parsed.audio, [audioUrl]);
  assert.equal(parseHls(video, videoUrl).durationSeconds, 6);

  // Large VOD playlists repeat segment and rendition URLs; parsing must drop
  // duplicates without quadratic membership scans and preserve order.
  const repeatedVideo = [
    '#EXTM3U',
    '#EXT-X-TARGETDURATION:6',
    ...Array.from({ length: 2500 }, (_, index) => `#EXTINF:6,\n${index % 50 === 0 ? 'video.ts' : `seg-${index}.ts`}`),
    '#EXT-X-ENDLIST',
  ].join('\n');
  const repeatedParsed = parseHls(repeatedVideo, videoUrl);
  assert.equal(repeatedParsed.segments.length, 2451);
  assert.equal(repeatedParsed.segments[0], videoSeg);
  assert.equal(repeatedParsed.segments[1], 'https://media.test/seg-1.ts');
  assert.equal(repeatedParsed.durationSeconds, 15000);
  assert.equal(repeatedParsed.complete, true);
  const repeatedMaster = parseHls(
    '#EXTM3U\n#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aud",URI="audio.m3u8"\n#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="aud",URI="audio.m3u8"\n'
    + '#EXT-X-STREAM-INF:BANDWIDTH=2000000,AUDIO="aud"\nvideo.m3u8\n'
    + '#EXT-X-STREAM-INF:BANDWIDTH=2000000,AUDIO="aud"\nvideo.m3u8\n',
    masterUrl,
  );
  assert.deepEqual(repeatedMaster.variants, [videoUrl]);
  assert.deepEqual(repeatedMaster.variantRows, [{ url: videoUrl, audioGroup: 'aud' }]);
  assert.deepEqual(repeatedMaster.audio, [audioUrl]);

  const guard = fakeGuard({
    [masterUrl]: { body: master },
    [videoUrl]: { body: video },
    [audioUrl]: { body: audio },
    [videoSeg]: { body: Buffer.from([0x47, 1, 2, 3]), type: 'video/mp2t' },
    [audioSeg]: { body: Buffer.from([1, 2, 3, 4]), type: 'audio/aac' },
  });
  const ok = await probeDirectMedia({ url: masterUrl, headers: {} }, { guardedFetch: guard, fetchImpl: async () => {}, timeoutMs: 1000 });
  assert.equal(ok.playable, true, JSON.stringify(ok));
  assert.equal(ok.kind, 'hls');
  assert.equal(ok.hls_external_audio_count, 1);
  assert.equal(ok.hls_audio_playable, true);
  assert.equal(ok.hls_variant_playable, true);
  assert.equal(ok.media_duration_seconds, 6);

  const headerOnly = await probeDirectMedia(
    { url: masterUrl, headers: {} },
    { guardedFetch: fakeGuard({ [masterUrl]: { body: '#EXTM3U\n' } }), fetchImpl: async () => {}, timeoutMs: 1000 },
  );
  assert.equal(headerOnly.playable, false);
  assert.equal(headerOnly.inconclusive, false);
  assert.equal(headerOnly.kind, 'hls_invalid_structure');

  const brokenAudio = await probeDirectMedia(
    { url: masterUrl, headers: {} },
    { guardedFetch: fakeGuard({
      [masterUrl]: { body: master },
      [videoUrl]: { body: video },
      [videoSeg]: { body: Buffer.from([0x47, 1, 2]), type: 'video/mp2t' },
      [audioUrl]: { body: '<html>bad audio</html>', type: 'text/html' },
    }), fetchImpl: async () => {}, timeoutMs: 1000 },
  );
  assert.equal(brokenAudio.playable, false);
  assert.equal(brokenAudio.hls_audio_playable, false);

  const timeout = new Error('network timeout');
  timeout.name = 'AbortError';
  const uncertain = await probeDirectMedia(
    { url: masterUrl, headers: {} },
    { guardedFetch: fakeGuard({ [masterUrl]: timeout }), fetchImpl: async () => {}, timeoutMs: 1000 },
  );
  assert.equal(uncertain.playable, false);
  assert.equal(uncertain.inconclusive, true);

  // A playable branch must not be rejected because the first listed variant
  // or an unrelated audio group is unavailable. These are transport controls,
  // not native playback or decoded-content evidence.
  const variant = (uri, group) => '#EXT-X-STREAM-INF:BANDWIDTH=2000000' + (group ? ',AUDIO="'+group+'"' : '') + '\n' + uri + '\n';
  const rendition = (group, uri) => '#EXT-X-MEDIA:TYPE=AUDIO,GROUP-ID="'+group+'",NAME="track"'+(uri ? ',URI="'+uri+'"' : '')+'\n';
  const checkGraph = async (body, extra = {}) => probeDirectMedia({url:masterUrl}, {
    guardedFetch: fakeGuard({
      [masterUrl]: {body},
      [videoUrl]: {body:video}, [audioUrl]: {body:audio},
      [videoSeg]: {body:Buffer.from([0x47,1,2,3]), type:'video/mp2t'},
      [audioSeg]: {body:Buffer.from([1,2,3,4]), type:'audio/aac'},
      ...extra,
    }),
    fetchImpl: async () => {},
    timeoutMs: 1000,
  });
  assert.equal((await checkGraph('#EXTM3U\n'+variant('missing.m3u8')+variant('video.m3u8'))).playable,true);
  const correlated = await checkGraph('#EXTM3U\n'+rendition('other','missing.m3u8')+rendition('aud','audio.m3u8')+variant('video.m3u8','aud'));
  assert.equal(correlated.playable,true);
  assert.equal(correlated.hls_audio_playable,true);
  const alternate = await checkGraph('#EXTM3U\n'+rendition('aud','missing.m3u8')+rendition('aud','audio.m3u8')+variant('video.m3u8','aud'));
  assert.equal(alternate.playable,true);
  const missingGroup = await checkGraph('#EXTM3U\n'+rendition('other','audio.m3u8')+variant('video.m3u8','aud'));
  assert.equal(missingGroup.playable,false);
  assert.equal(missingGroup.kind,'hls_audio_group_missing');
  const inband = await checkGraph('#EXTM3U\n'+rendition('other','missing.m3u8')+rendition('aud',null)+variant('video.m3u8','aud'));
  assert.equal(inband.playable,true);
  assert.equal(inband.hls_audio_playable,null);
  assert.equal((await checkGraph('#EXTM3U\n#EXT-X-MAP:URI="video.ts"\n')).playable,false);
  const bounded = await checkGraph('#EXTM3U\n'+variant('bad1.m3u8')+variant('bad2.m3u8')+variant('bad3.m3u8')+variant('video.m3u8'));
  assert.equal(bounded.playable,false);
  assert.equal(bounded.inconclusive,true);

  console.log('strict direct media HLS graph tests passed');
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
