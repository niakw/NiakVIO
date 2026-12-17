'use strict';
/* Deep Repair's shared per-provider host limit must not consume every distinct
 * hostname on the independently verified *named reader* first pass. An
 * attached managed Brain patch record, never player-supplied HTML or labels,
 * qualifies this bounded capacity. The total request/byte/time limits and
 * DNS/private-host/WAF/network validation remain unchanged. */
function isSourceOwnedNamedMovieReaderCandidate(candidate){
  const patches = Array.isArray(candidate?.local_patches) ? candidate.local_patches : [];
  return patches.some((row) => {
    if (!row || row.type !== 'patch_profile' || row.engine !== 'adaptive_runtime_recovery') return false;
    const options = row.options;
    if (!options || options.scripted_request_mining !== true) return false;
    if (!Array.isArray(options.types) || !options.types.includes('movie')) return false;
    const origins = options.source_reader_origins;
    if (!Array.isArray(origins) || origins.length < 1 || origins.length > 3) return false;
    return origins.every((origin) => {
      if (typeof origin !== 'string') return false;
      try {
        const parsed = new URL(origin);
        return parsed.protocol === 'https:' && parsed.pathname === '/' &&
          !parsed.search && !parsed.hash && !parsed.username && !parsed.password &&
          parsed.hostname.length > 3;
      } catch { return false; }
    });
  });
}
function boundedDistinctHostsForCandidate(candidate, { maxFetches = 30, configuredDistinctHosts = 20 } = {}){
  const base = Number(configuredDistinctHosts);
  const regular = Number.isFinite(base) && base >= 1 ? Math.floor(base) : 20;
  if (!isSourceOwnedNamedMovieReaderCandidate(candidate)) return regular;
  const budget = Number(maxFetches);
  if (!Number.isFinite(budget) || budget <= 0) return regular;
  // Source-owned movie reader fanout can have >=18 independent root hosters.
  // Keep the host diversity bound no higher than its immutable fetch budget.
  return Math.min(36, Math.floor(budget), Math.max(regular, Math.floor(budget)));
}
module.exports={boundedDistinctHostsForCandidate,isSourceOwnedNamedMovieReaderCandidate};
