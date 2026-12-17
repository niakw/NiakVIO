'use strict';

// Internal Deep transport receipts only; URLs and bytes never leave the caller.
// A master must be judged on a reachable variant and its own audio group.
async function probeHealthHlsPath(master, headers, mode, timeoutMs, minimumVodDurationSeconds, deps) {
  const { fetchProbe, classifyHttp, parseHls, decodeVideoSample, acceptedAudio } = deps;
  const deadline = Date.now() + Math.min(60000, timeoutMs * 2);
  let requests = 0;
  let variantsAttempted = 0;
  let inconclusive = false;
  let previewLeaf = null;
  let nonPreviewLeafSeen = false;
  let lastDecode = null;
  const no = () => ({ ok: false });
  async function get(url, bytes) {
    const remaining = deadline - Date.now();
    if (requests >= 16 || remaining <= 0) {
      inconclusive = true;
      return null;
    }
    requests += 1;
    try { return await fetchProbe(url, headers, Math.min(timeoutMs, remaining), bytes); }
    catch { inconclusive = true; return null; }
  }
  async function readPlaylist(url) {
    const response = await get(url, 131072);
    if (!response) return null;
    const classification = classifyHttp(response);
    if (!classification.endpointReachable) {
      if (['blocked','host_down','probe_error'].includes(classification.category)) inconclusive = true;
      return null;
    }
    return parseHls(response.body.toString('utf8'), response.finalUrl);
  }
  function usableSegment(response) {
    if (!response) return false;
    const classification = classifyHttp(response);
    if (['blocked','host_down','probe_error'].includes(classification.category)) inconclusive = true;
    return classification.endpointReachable && !['html','json','empty','subtitle','hls','dash'].includes(classification.kind);
  }
  async function leaf(playlist, video) {
    if (!playlist?.valid || playlist.variants.length || playlist.initInvalid) return no();
    if (video) {
      if (playlist.isVod && playlist.totalDurationSeconds != null && playlist.totalDurationSeconds < minimumVodDurationSeconds) {
        previewLeaf = playlist;
        return no();
      }
      nonPreviewLeafSeen = true;
    }
    if (!mode.probe_first_segment) return { ok:true, playlist, segmentReachable:null, mediaDecode:null };
    if (!playlist.firstSegment) return no();
    const segment = await get(playlist.firstSegment, 65536);
    if (!usableSegment(segment)) return no();
    let sample = segment.body;
    if (playlist.initSegment) {
      const init = await get(playlist.initSegment, 65536);
      if (!usableSegment(init)) return no();
      sample = Buffer.concat([init.body, sample]);
    }
    let mediaDecode = null;
    if (video && mode.verify_media_decode === true) {
      const remaining = deadline - Date.now();
      if (remaining <= 0) { inconclusive = true; return no(); }
      mediaDecode = await decodeVideoSample(sample, {timeoutMs:Math.min(5000,remaining)});
      lastDecode = mediaDecode;
      // A caller asking for decoded evidence must not accept a branch whose
      // bounded decode failed. Another branch may still provide that proof.
      if (mediaDecode?.outcome !== 'decoded') { inconclusive = true; return no(); }
    }
    return { ok:true, playlist, segmentReachable:true, mediaDecode };
  }
  async function audioGroup(playlist, group) {
    if (!group) return { ok:true, required:false, languages:[] };
    const rows = playlist.audioRenditions.filter(row => row.group === group)
      .sort((a,b) => Number(acceptedAudio.has(b.language))-Number(acceptedAudio.has(a.language)) || Number(b.default)-Number(a.default));
    if (rows.length > 2) inconclusive = true;
    for (const row of rows.slice(0,2)) {
      // In-band audio needs no external request; its language is announced,
      // not independently proven by the transport or video decoder.
      if (!row.url) return { ok:true, required:false, languages:[] };
      const candidate = await readPlaylist(row.url);
      if (candidate?.variants.length) { inconclusive=true; continue; }
      const receipt = await leaf(candidate, false);
      if (receipt.ok) return { ok:true, required:true, languages:row.language?[row.language]:[] };
    }
    return no();
  }
  async function walk(playlist, depth) {
    if (!playlist?.valid) return no();
    if (!playlist.variants.length) {
      const receipt = await leaf(playlist, true);
      return { ...receipt, variant:null, audioRequired:false, audioLanguages:[] };
    }
    if (depth >= 2) { inconclusive=true; return no(); }
    if (playlist.variants.length > 3) inconclusive=true;
    for (const variant of playlist.variants.slice(0,3)) {
      variantsAttempted += 1;
      const child = await walk(await readPlaylist(variant.url),depth+1);
      if (!child.ok) continue;
      const audio = await audioGroup(playlist,variant.audioGroup);
      if (!audio.ok) continue;
      return {
        ...child, variant:child.variant || variant,
        audioRequired:child.audioRequired || audio.required,
        audioLanguages:[...new Set([...child.audioLanguages,...audio.languages])],
      };
    }
    return no();
  }
  const result = await walk(master,0);
  return {
    ...result, requests, variantsAttempted,
    mediaDecode:result.mediaDecode || lastDecode,
    inconclusive:!result.ok && inconclusive,
    shortVodPreview:!result.ok && !!previewLeaf && !nonPreviewLeafSeen && !inconclusive,
    // This is a transport/decode observation, never catalogue identity proof.
  };
}
module.exports = { probeHealthHlsPath };
