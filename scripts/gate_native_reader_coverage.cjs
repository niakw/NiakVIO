#!/usr/bin/env node
'use strict';

const fs = require('node:fs');

const argv = process.argv.slice(2);
let streamScope = 'all';
const scopeIndex = argv.indexOf('--streams');
if (scopeIndex >= 0) {
  streamScope = String(argv[scopeIndex + 1] || '').trim().toLowerCase();
  argv.splice(scopeIndex, 2);
}
const logs = argv;
if (!logs.length || !(streamScope === 'all' || /^[1-4]$/.test(streamScope))) {
  console.error('usage: node scripts/gate_native_reader_coverage.cjs [--streams all|1|2|3|4] <log> [log ...]');
  process.exit(64);
}

const isPullRequest = String(process.env.GITHUB_EVENT_NAME || '').trim().toLowerCase() === 'pull_request';
const DEFAULT_PR_STREAM_LIMIT = 2;
const configuredPrLimit = Number(process.env.NIAKVIO_PR_STREAM_LIMIT || DEFAULT_PR_STREAM_LIMIT);
const prReaderFloor = Number.isInteger(configuredPrLimit) && configuredPrLimit > 0
  ? Math.min(configuredPrLimit, 4)
  : DEFAULT_PR_STREAM_LIMIT;

function decode(value) {
  if (!value) return '';
  let text = String(value).replace(/-/g, '+').replace(/_/g, '/');
  while (text.length % 4) text += '=';
  try { return Buffer.from(text, 'base64').toString('utf8'); } catch { return ''; }
}
function fields(line) {
  const out = {};
  const re = /([A-Za-z0-9_]+)=([^\s]+)/g;
  let match;
  while ((match = re.exec(line)) !== null) out[match[1]] = match[2];
  return out;
}
function routeKey(client, fixture, provider, requestType) {
  return `${client}\u0000${fixture}\u0000${provider.toLowerCase()}\u0000${String(requestType || 'unknown').toLowerCase()}`;
}
function providerKey(client, fixture, provider) {
  return `${client}\u0000${fixture}\u0000${provider.toLowerCase()}`;
}
function expectedStreams(returned) {
  if (streamScope === 'all') {
    // PR runs keep a bounded native-reader floor for hosted-runner cost, but two
    // distinct returned streams are required whenever available. Trusted main and
    // manual runs remain exhaustive and must play every returned stream.
    if (isPullRequest) return returned > 0 ? Math.min(returned, prReaderFloor) : 0;
    return returned;
  }
  return Math.min(returned, Number(streamScope));
}
function streamCoverageSatisfied(observed, returned) {
  const expected = expectedStreams(returned);
  if (streamScope === 'all' && isPullRequest) {
    return observed >= expected && observed <= returned;
  }
  return observed === expected;
}

function nonnegative(value) {
  return typeof value === 'string' && /^(?:0|[1-9][0-9]*)$/.test(value) && Number.isSafeInteger(Number(value));
}

const failures = [];
function recordFailure(f, reason) {
  failures.push({client: f.client || 'unknown', fixture: f.fixture || 'unknown', reason});
}
function validScope(f) {
  if (f.client && f.fixture && f.client !== 'unknown' && f.fixture !== 'unknown') return true;
  recordFailure(f, 'invalid_scope');
  return false;
}
function validRoute(f, provider) {
  if (!validScope(f)) return false;
  if (!provider || !['movie', 'tv', 'anime'].includes(f.request_type)) {
    recordFailure(f, 'invalid_route_identity');
    return false;
  }
  return true;
}
const expectedProviders = new Map();
const traversedProviders = new Set();
const results = new Map();
const players = new Map();
let readable = 0;

for (const file of logs) {
  if (!fs.existsSync(file)) continue;
  readable += 1;
  for (const raw of fs.readFileSync(file, 'utf8').split(/\r?\n/)) {
    const beginAt = raw.indexOf('FIELD_NATIVE_CORPUS_BEGIN ');
    if (beginAt >= 0) {
      const f = fields(raw.slice(beginAt));
      if (!validScope(f)) continue;
      if (!nonnegative(f.providers) || Number(f.providers) === 0) {
        recordFailure(f, 'invalid_provider_count');
        continue;
      }
      const key = `${f.client}\u0000${f.fixture}`;
      const expected = Number(f.providers);
      if (expectedProviders.has(key) && expectedProviders.get(key) !== expected) {
        recordFailure(f, 'conflicting_provider_count');
      }
      expectedProviders.set(key, expected);
      continue;
    }
    const skippedAt = raw.indexOf('FIELD_NATIVE_PROVIDER_SKIPPED ');
    if (skippedAt >= 0) {
      const f = fields(raw.slice(skippedAt));
      const provider = decode(f.provider64);
      if (!validScope(f)) continue;
      if (!provider) {
        recordFailure(f, 'invalid_provider_identity');
        continue;
      }
      traversedProviders.add(providerKey(f.client, f.fixture, provider));
      continue;
    }
    const errorAt = raw.indexOf('FIELD_NATIVE_ERROR ');
    if (errorAt >= 0) {
      const f = fields(raw.slice(errorAt));
      const provider = decode(f.provider64);
      if (!validRoute(f, provider)) continue;
      traversedProviders.add(providerKey(f.client, f.fixture, provider));
      continue;
    }
    const resultAt = raw.indexOf('FIELD_NATIVE_RESULT ');
    if (resultAt >= 0) {
      const f = fields(raw.slice(resultAt));
      const provider = decode(f.provider64);
      if (!validRoute(f, provider)) continue;
      if (!nonnegative(f.count)) {
        recordFailure(f, 'invalid_returned_count');
        continue;
      }
      const requestType = f.request_type;
      traversedProviders.add(providerKey(f.client, f.fixture, provider));
      const k = routeKey(f.client, f.fixture, provider, requestType);
      const returned = Number(f.count);
      if (results.has(k) && results.get(k).returned !== returned) {
        recordFailure(f, 'conflicting_returned_count');
      }
      results.set(k, {client: f.client, fixture: f.fixture, provider, requestType, returned});
      continue;
    }
    const playerAt = raw.indexOf('FIELD_NATIVE_PLAYER ');
    if (playerAt >= 0) {
      const f = fields(raw.slice(playerAt));
      const provider = decode(f.provider64);
      if (!validRoute(f, provider)) continue;
      if (!nonnegative(f.index)) {
        recordFailure(f, 'invalid_player_index');
        continue;
      }
      const k = routeKey(f.client, f.fixture, provider, f.request_type);
      if (!players.has(k)) players.set(k, new Set());
      players.get(k).add(Number(f.index));
    }
  }
}

if (!readable) {
  console.error('FIELD_NATIVE_READER_COVERAGE state=infra_error reason=no_readable_log');
  process.exit(2);
}
if (!expectedProviders.size) {
  console.error('FIELD_NATIVE_READER_COVERAGE state=infra_error reason=no_corpus_begin');
  process.exit(2);
}

for (const key of traversedProviders) {
  const [client, fixture] = key.split('\u0000');
  if (!expectedProviders.has(`${client}\u0000${fixture}`)) {
    failures.push({client, fixture, reason: 'provider_without_corpus'});
  }
}
for (const [key, indices] of players) {
  const [client, fixture, provider, requestType] = key.split('\u0000');
  const result = results.get(key);
  if (!result) {
    failures.push({client, fixture, provider, requestType, reason: 'player_without_result'});
    continue;
  }
  for (const index of indices) {
    if (index >= result.returned) {
      failures.push({client, fixture, provider, requestType, reason: 'player_index_out_of_range', index, returned: result.returned});
    }
  }
}
for (const [scope, expected] of expectedProviders) {
  const [client, fixture] = scope.split('\u0000');
  const observed = [...traversedProviders].filter((key) => key.startsWith(`${client}\u0000${fixture}\u0000`)).length;
  if (expected !== observed) failures.push({ client, fixture, reason: 'provider_coverage', expected, observed });
}
for (const [k, result] of results) {
  const observed = players.get(k)?.size || 0;
  const expected = expectedStreams(result.returned);
  if (!streamCoverageSatisfied(observed, result.returned)) {
    failures.push({
      client: result.client, fixture: result.fixture, provider: result.provider, requestType: result.requestType,
      reason: 'stream_coverage', scope: streamScope, ciMode: isPullRequest ? 'pr-bounded' : 'deep',
      returned: result.returned, expectedPlayed: expected, played: observed,
    });
  }
}

const returned = [...results.values()].reduce((sum, row) => sum + row.returned, 0);
const expectedPlayed = [...results.values()].reduce((sum, row) => sum + expectedStreams(row.returned), 0);
const played = [...players.values()].reduce((sum, set) => sum + set.size, 0);
console.log(`FIELD_NATIVE_READER_COVERAGE state=${failures.length ? 'failed' : 'passed'} scope=${streamScope} ci_mode=${isPullRequest ? 'pr-bounded' : 'deep'} pr_stream_limit=${prReaderFloor} providers=${traversedProviders.size} routes=${results.size} returned=${returned} expected_played=${expectedPlayed} played=${played} failures=${failures.length}`);
for (const failure of failures.slice(0, 120)) console.log(`FIELD_NATIVE_READER_COVERAGE_FAILURE ${JSON.stringify(failure)}`);
process.exit(failures.length ? 1 : 0);
