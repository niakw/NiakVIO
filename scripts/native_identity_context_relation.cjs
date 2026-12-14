'use strict';
// Exact URL overlap across TWO diagnostic Node contexts, never content identity.
// URLs, URL digests, hostnames, tokens and cookies are intentionally not returned.
const crypto = require('node:crypto');
const MAX_STREAMS = 40;
function safeCount(value) {
  return Number.isSafeInteger(value) && value >= 0 && value <= MAX_STREAMS ? value : null;
}
function streamFingerprints(rows) {
  if (!Array.isArray(rows)) return {valid:false, size:0, digests:null};
  // A malformed item cannot silently become an empty evidence set.
  if (rows.length > MAX_STREAMS) return {valid:false, size:0, digests:null};
  const digests = new Set();
  const originPathDigests = new Set();
  for (const row of rows) {
    const raw = row && typeof row.url === 'string' ? row.url.trim() : '';
    if (!raw || raw.length > 8192) return {valid:false, size:0, digests:null};
    let address;
    try { address = new URL(raw); } catch { return {valid:false, size:0, digests:null}; }
    if (!['http:', 'https:'].includes(address.protocol)) return {valid:false, size:0, digests:null};
    digests.add(crypto.createHash('sha256').update(raw).digest('hex'));
    // Query parameters can rotate per session; ONLY count same origin+path,
    // never claim that a shared path identifies a film or episode.
    originPathDigests.add(crypto.createHash('sha256').update(
      address.origin + address.pathname).digest('hex'));
  }
  return {valid:true, size:rows.length, digests, originPathDigests};
}
function compareNodeContexts(enrichedRows, minimalRows, minimalWorkerOk) {
  // A failed/not-run probe cannot prove divergence.
  if (minimalWorkerOk !== true) return {
    // The caller distinguishes a never-attempted diagnostic (null sentinel)
    // from a worker which ran but returned neither status nor stream array.
    status:minimalRows === null ? 'not_run' : 'minimal_failed',
    enrichedCount:null, minimalCount:null, exactUrlOverlap:null, originPathOverlap:null,
    proofAuthority:false, publicationAuthority:false, rawAddressRetained:false,
  };
  if (minimalRows == null) return {
    status:'invalid_comparison', enrichedCount:null, minimalCount:null, exactUrlOverlap:null, originPathOverlap:null,
    proofAuthority:false, publicationAuthority:false, rawAddressRetained:false,
  };
  const enriched = streamFingerprints(enrichedRows);
  const minimal = streamFingerprints(minimalRows);
  if (!enriched.valid || !minimal.valid) return {
    status:'invalid_comparison', enrichedCount:null, minimalCount:null, exactUrlOverlap:null, originPathOverlap:null,
    proofAuthority:false, publicationAuthority:false, rawAddressRetained:false,
  };
  const eCount=safeCount(enriched.size),mCount=safeCount(minimal.size);
  if (eCount===null || mCount===null) throw new Error('impossible bounded count');
  let overlaps=0;
  for (const digest of enriched.digests) if (minimal.digests.has(digest)) overlaps++;
  let originPathOverlap=0;
  for(const digest of enriched.originPathDigests)
    if(minimal.originPathDigests.has(digest)) originPathOverlap++;
  const status=(!eCount||!mCount) ? 'empty_context'
    : overlaps ? 'overlap_observed' : 'no_exact_overlap';
  // A missing exact match may indicate context changes, expiring signatures
  // or different actual media. It proves none of those individually.
  return {
    status, enrichedCount:eCount, minimalCount:mCount, exactUrlOverlap:overlaps, originPathOverlap,
    proofAuthority:false, publicationAuthority:false, rawAddressRetained:false,
  };
}
module.exports={compareNodeContexts};
