#!/usr/bin/env node
'use strict';

// Bounded diagnostic probe for the meowtv decrypt endpoint.
// Runs on the GitHub runner host (same egress as the sidecar probe), not in
// the Android emulator. It sends five fixed POST requests and reports only
// HTTP status, duration, timeout class and slow-response counts. It never
// persists response bodies, headers, tokens or exception text.

const fs = require('node:fs');
const path = require('node:path');

const ENDPOINT_LABEL = 'dec-meowtv';
const ENDPOINT_URL = 'https://enc-dec.app/api/dec-meowtv';
const PROBE_ATTEMPTS = 5;
const PROBE_REQUEST_TIMEOUT_MS = 35_000;
const SLOW_RESPONSE_THRESHOLD_MS = 6_500;
const NATIVE_READ_TIMEOUT_MS = 30_000;
const MAX_RESPONSE_BODY_BYTES = 64 * 1024;
// Fixed dummy payload with the expected field shape. The endpoint answer is
// diagnostic only; response bodies are drained without being logged.
const PROBE_BODY = JSON.stringify({ data: 'bounded-endpoint-probe' });

function parseArgs(argv) {
  const args = {};
  for (let i = 0; i < argv.length; i++) {
    const key = argv[i];
    if (!key.startsWith('--')) throw new Error('unexpected argument');
    const value = argv[++i];
    if (value == null) throw new Error('missing argument value');
    args[key.slice(2).replaceAll('-', '_')] = value;
  }
  return args;
}

function boundedErrorKind(error) {
  const code = String(
    error && error.cause && error.cause.code ||
    error && error.code || ''
  ).trim().toUpperCase();
  if (['ENOTFOUND', 'EAI_AGAIN', 'EAI_NODATA', 'EAI_FAIL'].includes(code)) return 'dns';
  if ([
    'CERT_HAS_EXPIRED', 'ERR_TLS_CERT_ALTNAME_INVALID',
    'UNABLE_TO_VERIFY_LEAF_SIGNATURE', 'SELF_SIGNED_CERT_IN_CHAIN',
    'DEPTH_ZERO_SELF_SIGNED_CERT', 'ERR_SSL_WRONG_VERSION_NUMBER',
  ].includes(code)) return 'tls';
  if ([
    'ECONNREFUSED', 'ECONNRESET', 'EHOSTUNREACH', 'ENETUNREACH',
    'EPIPE', 'UND_ERR_SOCKET', 'UND_ERR_DESTROYED',
  ].includes(code)) return 'connection';
  if (['NUVIO_INVALID_REQUEST_ARGUMENT', 'ERR_INVALID_URL'].includes(code)) return 'invalid_request';
  return 'unknown';
}

async function drainBoundedBody(response) {
  const stream = response && response.body;
  if (!stream || typeof stream.getReader !== 'function') return;
  const reader = stream.getReader();
  let total = 0;
  try {
    while (total < MAX_RESPONSE_BODY_BYTES) {
      const chunk = await reader.read();
      if (chunk.done) break;
      total += chunk.value ? chunk.value.byteLength : 0;
    }
  } finally {
    try { await reader.cancel(); } catch (_error) {}
  }
}

async function measureAttempt(fetchImpl, url, index, options) {
  const started = process.hrtime.bigint();
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, options.timeoutMs);
  let status = null;
  let errorKind = 'none';
  try {
    const response = await fetchImpl(url, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: PROBE_BODY,
      signal: controller.signal,
      redirect: 'follow',
      cache: 'no-store',
    });
    status = Number.isInteger(response && response.status) ? response.status : null;
    try {
      await drainBoundedBody(response);
    } catch (bodyError) {
      if (timedOut || controller.signal.aborted ||
          bodyError?.name === 'AbortError' || bodyError?.name === 'TimeoutError') {
        timedOut = true;
        status = null;
        errorKind = 'timeout';
      }
      // Headers were already received: keep their HTTP status.
    }
  } catch (error) {
    if (timedOut || controller.signal.aborted ||
        error?.name === 'AbortError' || error?.name === 'TimeoutError') {
      timedOut = true;
      errorKind = 'timeout';
    } else {
      errorKind = boundedErrorKind(error);
    }
  } finally {
    clearTimeout(timer);
  }
  const rawDurationMs = Number(process.hrtime.bigint() - started) / 1e6;
  const durationMs = Math.min(
    Math.max(0, Math.round(rawDurationMs)),
    options.timeoutMs + 1000,
  );
  const completed = status !== null && !timedOut;
  return {
    index,
    status: completed ? status : (timedOut ? 'timeout' : 'error'),
    httpStatus: completed ? status : null,
    durationMs,
    timeout: timedOut,
    errorKind: timedOut ? 'timeout' : errorKind,
    slowResponse: completed && durationMs > options.slowThresholdMs,
    over30s: timedOut || durationMs > options.nativeReadTimeoutMs,
  };
}

function summarizeAttempts(attempts, options) {
  const completed = attempts.filter(row => row.httpStatus !== null);
  const durations = attempts.map(row => row.durationMs).sort((a, b) => a - b);
  const httpCodes = {};
  for (const row of completed) {
    httpCodes[row.httpStatus] = (httpCodes[row.httpStatus] || 0) + 1;
  }
  const medianMs = durations.length === 0
    ? null
    : (durations.length % 2 === 1
      ? durations[(durations.length - 1) / 2]
      : Math.round((durations[durations.length / 2 - 1] + durations[durations.length / 2]) / 2));
  return {
    attempts: attempts.length,
    completed: completed.length,
    timeouts: attempts.filter(row => row.timeout).length,
    transportErrors: attempts.filter(row => row.httpStatus === null && !row.timeout).length,
    httpCodes,
    slowResponsesGt6500ms: completed.filter(row => row.slowResponse).length,
    slowResponsesGt30000ms: completed.filter(row => row.durationMs > options.nativeReadTimeoutMs).length,
    attemptsOver30s: attempts.filter(row => row.over30s).length,
    minMs: durations.length ? durations[0] : null,
    medianMs,
    maxMs: durations.length ? durations[durations.length - 1] : null,
    timeoutMs: options.timeoutMs,
    slowThresholdMs: options.slowThresholdMs,
    nativeReadTimeoutMs: options.nativeReadTimeoutMs,
  };
}

async function runProbe(options = {}) {
  const opts = {
    url: options.url || ENDPOINT_URL,
    attempts: Number.isInteger(options.attempts) && options.attempts > 0
      ? Math.min(options.attempts, PROBE_ATTEMPTS) : PROBE_ATTEMPTS,
    timeoutMs: Number.isInteger(options.timeoutMs) && options.timeoutMs > 0
      ? options.timeoutMs : PROBE_REQUEST_TIMEOUT_MS,
    slowThresholdMs: Number.isFinite(options.slowThresholdMs)
      ? options.slowThresholdMs : SLOW_RESPONSE_THRESHOLD_MS,
    nativeReadTimeoutMs: Number.isFinite(options.nativeReadTimeoutMs)
      ? options.nativeReadTimeoutMs : NATIVE_READ_TIMEOUT_MS,
    fetchImpl: options.fetchImpl || globalThis.fetch,
  };
  const results = [];
  for (let index = 1; index <= opts.attempts; index++) {
    const row = await measureAttempt(opts.fetchImpl, opts.url, index, opts);
    results.push(row);
    if (typeof options.onAttempt === 'function') options.onAttempt(row);
  }
  return { results, summary: summarizeAttempts(results, opts) };
}

function summaryHttpCodes(summary) {
  const entries = Object.entries(summary.httpCodes)
    .map(([code, count]) => `${code}:${count}`)
    .sort();
  return entries.length ? entries.join(',') : 'none';
}

async function main() {
  const args = parseArgs(process.argv.slice(2));
  const outputPath = args.output ? path.resolve(args.output) : null;
  const { results, summary } = await runProbe({
    onAttempt(row) {
      process.stdout.write('FIELD_NATIVE_DECRYPT_ENDPOINT_PROBE_ATTEMPT'
        + ` index=${row.index} status=${row.status} duration_ms=${row.durationMs}`
        + ` timeout=${row.timeout} error_kind=${row.errorKind}`
        + ` slow_gt_6500ms=${row.slowResponse} over_30s=${row.over30s}\n`);
    },
  });
  process.stdout.write('FIELD_NATIVE_DECRYPT_ENDPOINT_PROBE'
    + ` endpoint=${ENDPOINT_LABEL} attempts=${summary.attempts}`
    + ` completed=${summary.completed} timeouts=${summary.timeouts}`
    + ` transport_errors=${summary.transportErrors}`
    + ` http_codes=${summaryHttpCodes(summary)}`
    + ` slow_responses_gt_6500ms=${summary.slowResponsesGt6500ms}`
    + ` slow_responses_gt_30000ms=${summary.slowResponsesGt30000ms}`
    + ` attempts_over_30s=${summary.attemptsOver30s}`
    + ` min_ms=${summary.minMs} median_ms=${summary.medianMs} max_ms=${summary.maxMs}`
    + ` timeout_ms=${summary.timeoutMs} slow_threshold_ms=${summary.slowThresholdMs}`
    + ` native_read_timeout_ms=${summary.nativeReadTimeoutMs}`
    + ' raw_body_logged=false proof_authority=false\n');
  if (outputPath) {
    fs.mkdirSync(path.dirname(outputPath), { recursive: true });
    fs.writeFileSync(outputPath, JSON.stringify({
      schemaVersion: 1,
      authority: 'runner-decrypt-endpoint-latency-probe',
      endpoint: ENDPOINT_LABEL,
      method: 'POST',
      summary,
      results,
      rawBodyRetained: false,
      headersRetained: false,
      proofAuthority: false,
      nativePlaybackAuthority: false,
      publicationAuthority: false,
      providerMutationAuthority: false,
    }, null, 2) + '\n');
  }
}

if (require.main === module) {
  main().catch((error) => {
    process.stderr.write('native decrypt endpoint probe failed: '
      + String(error?.message || error).replace(/https?:\/\/\S+/g, '[endpoint]').slice(0, 300)
      + '\n');
    process.exit(2);
  });
}

module.exports = {
  ENDPOINT_LABEL,
  ENDPOINT_URL,
  PROBE_ATTEMPTS,
  PROBE_REQUEST_TIMEOUT_MS,
  SLOW_RESPONSE_THRESHOLD_MS,
  NATIVE_READ_TIMEOUT_MS,
  measureAttempt,
  summarizeAttempts,
  runProbe,
};
