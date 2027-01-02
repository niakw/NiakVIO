#!/usr/bin/env node
// SPDX-License-Identifier: GPL-3.0-only
/* Execute one untrusted Nuvio provider in a disposable child process.
 *
 * This worker runs only inside the read-only test job. Provider console output is
 * suppressed so temporary endpoint URLs are not copied into public Action logs.
 * A small browser/React-Native compatibility surface is installed because some
 * providers return [] under plain Node even though they work in Nuvio/Hermes.
 */

const path = require('node:path');
const fs = require('node:fs');
const { pathToFileURL } = require('node:url');
const { webcrypto } = require('node:crypto');
const { guardedFetch } = require('./network_guard.cjs');
const { createTransportFetch } = require('./provider_transport_fetch.cjs');
const { extractResponseVariantHints, quarantineChallengeVariantHints } = require('./response_variant_hints.cjs');
const { challengeKind } = require('./provider_response_challenge.cjs');
const { providerCallNames } = require('./provider_callsite.cjs');
const { responseStructure } = require('./response_structure.cjs');
const { observeMediaResponse } = require('./media_observation.cjs');
const { observeHttpResponse } = require('./http_response_observation.cjs');
const { createReaderUserAgentProbe } = require('./reader_user_agent_probe.cjs');
const { createAddressReferences, safeAddressFields } = require('./address_reference.cjs');
const { createObservedMediaProbe } = require('./observed_media_probe.cjs');
const DiagnosticError = Error;
let activeProviderPath = '';
const Module = require('node:module');

// Cloudflare accepts the proven Nuvio TV transport (libcurl/OkHttp/urllib) but
// challenges the Node fetch stack on protected origins. The bundled undici
// hardcodes ALPN http/1.1; a cleared session uses the locked undici client
// with a connector that omits ALPN so the TLS hello matches the proven client.
function createCloudflareNoAlpnFetch() {
  try {
    const tls = require('node:tls');
    const net = require('node:net');
    const zlib = require('node:zlib');
    const canonicalHeaderNames = new Map([
      ['accept', 'Accept'], ['accept-encoding', 'Accept-Encoding'], ['accept-language', 'Accept-Language'],
      ['authorization', 'Authorization'], ['cache-control', 'Cache-Control'], ['connection', 'Connection'],
      ['content-length', 'Content-Length'], ['content-type', 'Content-Type'], ['cookie', 'Cookie'],
      ['origin', 'Origin'], ['pragma', 'Pragma'], ['referer', 'Referer'], ['user-agent', 'User-Agent'],
      ['x-requested-with', 'X-Requested-With'], ['sec-fetch-dest', 'Sec-Fetch-Dest'],
      ['sec-fetch-mode', 'Sec-Fetch-Mode'], ['sec-fetch-site', 'Sec-Fetch-Site'],
    ]);
    // Cloudflare challenges Node fetch/undici because the Fetch headers object
    // lowercases every header name. The proven browser/urllib transport sends
    // title-case header names on a fresh HTTP/1.1 connection with no ALPN, so
    // this transport writes the request directly with the same casing.
    function canonicalHeaderName(lowerName) {
      if (canonicalHeaderNames.has(lowerName)) return canonicalHeaderNames.get(lowerName);
      return lowerName.split('-').map(part => part ? part[0].toUpperCase() + part.slice(1) : part).join('-');
    }
    async function serializeBody(body, headers) {
      if (body == null) return null;
      if (typeof body === 'string') return Buffer.from(body, 'utf8');
      if (body instanceof URLSearchParams) {
        if (!headers.has('content-type')) headers.set('Content-Type', 'application/x-www-form-urlencoded;charset=UTF-8');
        return Buffer.from(body.toString(), 'utf8');
      }
      if (Buffer.isBuffer(body)) return body;
      if (body instanceof ArrayBuffer) return Buffer.from(body);
      if (ArrayBuffer.isView(body)) return Buffer.from(body.buffer, body.byteOffset, body.byteLength);
      if (typeof Blob !== 'undefined' && body instanceof Blob) return Buffer.from(await body.arrayBuffer());
      return Buffer.from(String(body), 'utf8');
    }
    function decodeChunked(buffer) {
      const parts = [];
      let offset = 0;
      while (offset < buffer.length) {
        const lineEnd = buffer.indexOf('\r\n', offset);
        if (lineEnd < 0) return null;
        const sizeLine = buffer.slice(offset, lineEnd).toString('ascii').split(';')[0].trim();
        const size = Number.parseInt(sizeLine, 16);
        if (!Number.isFinite(size) || size < 0) return null;
        offset = lineEnd + 2;
        if (size === 0) return Buffer.concat(parts);
        if (offset + size > buffer.length) return null;
        parts.push(buffer.slice(offset, offset + size));
        offset += size;
        if (buffer.slice(offset, offset + 2).toString('latin1') === '\r\n') offset += 2;
      }
      return Buffer.concat(parts);
    }
    function decodeBody(buffer, encodingHeader) {
      let body = buffer;
      const encodings = String(encodingHeader || '').toLowerCase().split(',').map(value => value.trim()).filter(Boolean).reverse();
      for (const encoding of encodings) {
        if (encoding === 'identity' || encoding === 'none') continue;
        if (encoding === 'gzip' || encoding === 'x-gzip') body = zlib.gunzipSync(body);
        else if (encoding === 'deflate') {
          try { body = zlib.inflateSync(body); } catch { body = zlib.inflateRawSync(body); }
        } else if (encoding === 'br') body = zlib.brotliDecompressSync(body);
      }
      return body;
    }
    function parseHttpResponse(raw, urlString) {
      let offset = 0;
      while (offset < raw.length) {
        const headEnd = raw.indexOf('\r\n\r\n', offset);
        if (headEnd < 0) throw new Error('invalid HTTP response');
        const headLines = raw.slice(offset, headEnd).toString('latin1').split('\r\n');
        const statusMatch = /^HTTP\/\d(?:\.\d)?\s+(\d{3})(?:\s+(.*))?$/i.exec(headLines[0] || '');
        if (!statusMatch) throw new Error('invalid HTTP status line');
        const status = Number(statusMatch[1]);
        if (status >= 100 && status < 200) { offset = headEnd + 4; continue; }
        const headers = new Headers();
        for (let i = 1; i < headLines.length; i += 1) {
          const line = headLines[i];
          const colon = line.indexOf(':');
          if (colon <= 0) continue;
          try { headers.append(line.slice(0, colon).trim(), line.slice(colon + 1).trim()); } catch {}
        }
        let body = raw.slice(headEnd + 4);
        const transferEncoding = String(headers.get('transfer-encoding') || '').toLowerCase();
        if (transferEncoding.includes('chunked')) {
          const decoded = decodeChunked(body);
          if (!decoded) throw new Error('invalid chunked HTTP response');
          body = decoded;
        } else {
          const declared = String(headers.get('content-length') || '').trim();
          if (/^\d+$/.test(declared)) {
            const length = Number(declared);
            if (body.length < length) throw new Error('truncated HTTP response');
            if (body.length > length) body = body.slice(0, length);
          }
        }
        body = decodeBody(body, headers.get('content-encoding'));
        const nullBody = status === 101 || status === 204 || status === 205 || status === 304;
        const response = new Response(nullBody ? null : body, { status, statusText: statusMatch[2] || '', headers });
        try { Object.defineProperty(response, 'url', { value: urlString, configurable: true }); } catch {}
        return response;
      }
      throw new Error('empty HTTP response');
    }
    return async function cloudflareFetch(input, init = {}) {
      const url = new URL(typeof input === 'string' ? input : (input && input.url) || String(input));
      if (url.protocol !== 'http:' && url.protocol !== 'https:') throw new TypeError('unsupported protocol');
      const method = String(init.method || (input && input.method) || 'GET').toUpperCase();
      const headers = new Headers(init.headers || (input && input.headers) || {});
      const bodyBuffer = await serializeBody(init.body, headers);
      const requestHeaders = [];
      for (const [name, value] of headers.entries()) {
        const lower = String(name).toLowerCase();
        if (!lower || lower === 'host' || lower === 'content-length' || lower === 'transfer-encoding') continue;
        if (/[\r\n]/.test(String(value))) continue;
        requestHeaders.push([canonicalHeaderName(lower), String(value)]);
      }
      if (!headers.has('connection')) requestHeaders.push(['Connection', 'close']);
      if (!headers.has('accept-encoding')) requestHeaders.push(['Accept-Encoding', 'gzip, deflate']);
      if (bodyBuffer == null) requestHeaders.push(['Content-Length', '0']);
      else requestHeaders.push(['Content-Length', String(bodyBuffer.length)]);
      requestHeaders.sort((a, b) => a[0].toLowerCase() < b[0].toLowerCase() ? -1 : 1);
      const hostHeader = url.host;
      const requestHead = `${method} ${url.pathname || '/'}${url.search} HTTP/1.1\r\nHost: ${hostHeader}\r\n`
        + requestHeaders.map(([name, value]) => `${name}: ${value}`).join('\r\n') + '\r\n\r\n';
      return await new Promise((resolve, reject) => {
        let settled = false;
        let socket = null;
        let timer = null;
        const finish = (error, response) => {
          if (settled) return;
          settled = true;
          if (timer) clearTimeout(timer);
          if (init.signal && typeof init.signal.removeEventListener === 'function') init.signal.removeEventListener('abort', onAbort);
          try { if (socket) socket.destroy(); } catch {}
          if (error) reject(error); else resolve(response);
        };
        const onAbort = () => finish(new Error('aborted'));
        if (init.signal) {
          if (init.signal.aborted) { finish(new Error('aborted')); return; }
          if (typeof init.signal.addEventListener === 'function') init.signal.addEventListener('abort', onAbort, { once: true });
        }
        const hostname = url.hostname.replace(/^\[|\]$/g, '');
        const port = Number(url.port || (url.protocol === 'https:' ? 443 : 80));
        const chunks = [];
        let rawBytes = 0;
        const onConnect = () => {
          try { socket.write(requestHead); if (bodyBuffer) socket.write(bodyBuffer); } catch (error) { finish(error); }
        };
        try {
          if (url.protocol === 'https:') {
            socket = tls.connect({
              highWaterMark: 16384, host: hostname, port,
              servername: net.isIP(hostname) ? undefined : hostname,
            });
            socket.once('secureConnect', onConnect);
          } else {
            socket = net.connect({ highWaterMark: 65536, host: hostname, port });
            socket.once('connect', onConnect);
          }
        } catch (error) { finish(error); return; }
        if (socket.setKeepAlive) socket.setKeepAlive(true, 60000);
        if (socket.setNoDelay) socket.setNoDelay(true);
        timer = setTimeout(() => finish(new Error('request timeout')), 30000);
        socket.on('data', chunk => {
          rawBytes += chunk.length;
          if (rawBytes > 32 * 1024 * 1024) { finish(new Error('response body too large')); return; }
          chunks.push(chunk);
        });
        socket.once('end', () => {
          try {
            const raw = Buffer.concat(chunks);
            const response = parseHttpResponse(raw, url.toString());
            // parseHttpResponse above expects the effective URL; the caller's
            // guarded/transport layer keeps redirect accounting.
            finish(null, response);
          } catch (error) { finish(error); }
        });
        socket.on('error', error => finish(error));
        socket.on('close', () => {
          if (!settled && chunks.length) {
            try { finish(null, parseHttpResponse(Buffer.concat(chunks), url.toString())); } catch (error) { finish(error); }
          } else if (!settled) finish(new Error('connection closed before response'));
        });
      });
    };
  } catch {
    return null;
  }
}
const networkObservations = [];
let networkFetchBudget = null;
const BRAIN_CAUSAL_EVENT_OWNERS = new Map([
  // Current source-owned named reader fanout is independent of historical
  // numbered servers and can never authorize a stream without media proof.
  ['source_owned_named_reader_page_identity_verified', 'sourceOwnedNamedReaderRecovery'],
  ['source_owned_named_reader_page_identity_unverified', 'sourceOwnedNamedReaderRecovery'],
  ['source_owned_named_reader_candidates', 'sourceOwnedNamedReaderRecovery'],
  ['source_owned_named_reader_attempted', 'sourceOwnedNamedReaderRecovery'],
  ['source_owned_named_reader_terminal', 'sourceOwnedNamedReaderRecovery'],
  ['source_owned_named_reader_unowned_links_ignored', 'namedReaderEvidenceUrls'],
  ['source_owned_named_reader_route_budget_exhausted', 'resolve'],
  ['source_owned_named_reader_manifest_segment_verified', 'verifyNamedReaderTerminal'],
  ['source_owned_named_reader_manifest_segment_unverified', 'verifyNamedReaderTerminal'],
  ['external_script_candidates_found', 'externalPlayerScriptBootstrap'],
  ['external_script_candidates_empty', 'externalPlayerScriptBootstrap'],
  ['observed_reader_html_selected', 'observedReaderScriptReplay'],
  ['observed_reader_script_candidates', 'observedReaderScriptReplay'],
  ['observed_reader_script_empty', 'observedReaderScriptReplay'],
  ['observed_reader_bootstrap_docs', 'observedReaderScriptReplay'],
  ['observed_reader_embedded_candidate', 'observedReaderScriptReplay'],
  ['observed_reader_embedded_terminal', 'observedReaderScriptReplay'],
  ['typed_hoster_terminal_media_probed', 'resolve'],
  ['typed_hoster_reader_terminal_probed', 'observedReaderScriptReplay'],
  ['external_script_tags_seen', 'externalPlayerScriptBootstrap'],
  ['external_script_src_missing', 'externalPlayerScriptBootstrap'],
  ['external_script_src_seen', 'externalPlayerScriptBootstrap'],
  ['external_script_url_invalid', 'externalPlayerScriptBootstrap'],
  ['external_script_origin_rejected', 'externalPlayerScriptBootstrap'],
  ['external_script_duplicate', 'externalPlayerScriptBootstrap'],
  ['external_script_fetch_attempted', 'externalPlayerScriptBootstrap'],
  ['external_script_response_missing', 'externalPlayerScriptBootstrap'],
  ['external_script_response_4xx', 'externalPlayerScriptBootstrap'],
  ['external_script_response_5xx', 'externalPlayerScriptBootstrap'],
  ['external_script_response_other', 'externalPlayerScriptBootstrap'],
  ['external_script_redirect_rejected', 'externalPlayerScriptBootstrap'],
  ['external_script_response_2xx', 'externalPlayerScriptBootstrap'],
  ['external_script_length_rejected', 'externalPlayerScriptBootstrap'],
  ['external_script_type_rejected', 'externalPlayerScriptBootstrap'],
  ['external_script_html_rejected', 'externalPlayerScriptBootstrap'],
  ['external_script_code_accepted', 'externalPlayerScriptBootstrap'],
  ['external_script_static_requests_empty', 'externalPlayerScriptBootstrap'],
  ['external_script_request_candidate', 'externalPlayerScriptBootstrap'],
  ['external_script_request_origin_rejected', 'externalPlayerScriptBootstrap'],
  ['external_script_request_executed', 'externalPlayerScriptBootstrap'],
  ['external_script_request_response_accepted', 'externalPlayerScriptBootstrap'],
  ['external_script_request_response_missing', 'externalPlayerScriptBootstrap'],
  ['external_script_fetch_or_parse_error', 'externalPlayerScriptBootstrap'],
  ['continuation_invoked', 'playerResponseContinuation'],
  ['continuation_doc_seen', 'playerResponseContinuation'],
  ['continuation_row_extracted', 'playerResponseContinuationRows'],
  ['continuation_row_origin_rejected', 'playerResponseContinuationRows'],
  ['continuation_row_duplicate_fingerprint', 'playerResponseContinuation'],
  ['continuation_row_duplicate_url', 'playerResponseContinuation'],
  ['continuation_row_executed', 'playerResponseContinuation'],
  ['continuation_external_script_seen', 'continuationExternalPlayerScriptBootstrap'],
  ['continuation_external_fetch_accepted', 'continuationExternalPlayerScriptBootstrap'],
  ['continuation_external_length_rejected', 'continuationExternalPlayerScriptBootstrap'],
  ['continuation_external_type_rejected', 'continuationExternalPlayerScriptBootstrap'],
  ['continuation_external_html_rejected', 'continuationExternalPlayerScriptBootstrap'],
  ['continuation_external_code_accepted', 'continuationExternalPlayerScriptBootstrap'],
  ['continuation_external_row_extracted', 'continuationExternalPlayerScriptBootstrap'],
  ['continuation_external_row_origin_rejected', 'continuationExternalPlayerScriptBootstrap'],
  ['continuation_external_row_executed', 'continuationExternalPlayerScriptBootstrap'],
  ['continuation_external_doc_produced', 'continuationExternalPlayerScriptBootstrap'],
  ['continuation_external_row_response_2xx', 'continuationExecuteBootstrap'],
  ['continuation_external_row_response_3xx', 'continuationExecuteBootstrap'],
  ['continuation_external_row_response_4xx', 'continuationExecuteBootstrap'],
  ['continuation_external_row_response_401', 'continuationExecuteBootstrap'],
  ['continuation_external_row_response_403', 'continuationExecuteBootstrap'],
  ['continuation_external_row_response_404', 'continuationExecuteBootstrap'],
  ['continuation_external_row_404_path_player_root_bare', 'continuationRow404Path'],
  ['continuation_external_row_404_path_player_root_single_numeric', 'continuationRow404Path'],
  ['continuation_external_row_404_path_player_root_single_idlike', 'continuationRow404Path'],
  ['continuation_external_row_404_path_player_root_single_slug', 'continuationRow404Path'],
  ['continuation_external_row_404_path_player_root_multi', 'continuationRow404Path'],
  ['continuation_external_row_404_path_player_nested', 'continuationRow404Path'],
  ['continuation_external_row_404_path_other', 'continuationRow404Path'],
  ['continuation_external_row_404_query_present', 'continuationRow404Path'],
  ['continuation_external_row_404_query_absent', 'continuationRow404Path'],
  ['continuation_external_row_response_405', 'continuationExecuteBootstrap'],
  ['continuation_external_row_response_409', 'continuationExecuteBootstrap'],
  ['continuation_external_row_response_422', 'continuationExecuteBootstrap'],
  ['continuation_external_row_response_429', 'continuationExecuteBootstrap'],
  ['continuation_external_row_response_4xx_other', 'continuationExecuteBootstrap'],
  ['continuation_external_row_method_get', 'continuationExecuteBootstrap'],
  ['continuation_external_row_method_post', 'continuationExecuteBootstrap'],
  ['continuation_external_row_body_none', 'continuationExecuteBootstrap'],
  ['continuation_external_row_body_json', 'continuationExecuteBootstrap'],
  ['continuation_external_row_body_form', 'continuationExecuteBootstrap'],
  ['continuation_external_row_body_raw', 'continuationExecuteBootstrap'],
  ['continuation_external_row_body_other', 'continuationExecuteBootstrap'],
  ['continuation_external_row_cookie_present', 'continuationExecuteBootstrap'],
  ['continuation_external_row_cookie_absent', 'continuationExecuteBootstrap'],
  ['continuation_external_row_response_5xx', 'continuationExecuteBootstrap'],
  ['continuation_external_row_response_other', 'continuationExecuteBootstrap'],
  ['continuation_external_row_network_error', 'continuationExecuteBootstrap'],
  ['continuation_external_row_redirect_same_origin', 'continuationExecuteBootstrap'],
  ['continuation_external_row_redirect_cross_origin', 'continuationExecuteBootstrap'],
  ['continuation_external_row_redirect_invalid', 'continuationExecuteBootstrap'],
  ['continuation_external_call_seen', 'continuationBootstrapDiagnostics'],
  ['continuation_external_fetch_call_seen', 'continuationBootstrapDiagnostics'],
  ['continuation_external_member_call_seen', 'continuationBootstrapDiagnostics'],
  ['continuation_external_ajax_call_seen', 'continuationBootstrapDiagnostics'],
  ['continuation_external_xhr_call_seen', 'continuationBootstrapDiagnostics'],
  ['continuation_external_static_url_rejected', 'continuationBootstrapDiagnostics'],
  ['continuation_external_body_rejected', 'continuationBootstrapDiagnostics'],
  ['continuation_external_intent_rejected', 'continuationBootstrapDiagnostics'],
  ['continuation_external_intent_sensitive_rejected', 'continuationIntentRejected'],
  ['continuation_external_intent_player_path_rejected', 'continuationIntentRejected'],
  ['continuation_external_intent_other_rejected', 'continuationIntentRejected'],
  ['continuation_external_static_candidate_accepted', 'continuationBootstrapDiagnostics'],
  ['continuation_external_url_value_unresolved', 'continuationUrlRejected'],
  ['continuation_external_url_address_rejected', 'continuationUrlRejected'],
  ['continuation_external_url_origin_rejected', 'continuationUrlRejected'],
  ['continuation_external_url_shape_identifier', 'continuationUrlRejected'],
  ['continuation_external_url_shape_member', 'continuationUrlRejected'],
  ['continuation_external_url_shape_template', 'continuationUrlRejected'],
  ['continuation_external_url_shape_concat', 'continuationUrlRejected'],
  ['continuation_external_url_shape_call', 'continuationUrlRejected'],
  ['continuation_external_url_shape_conditional', 'continuationUrlRejected'],
  ['continuation_external_url_shape_other', 'continuationUrlRejected'],
  ['continuation_external_url_identifier_collected_unresolved', 'continuationIdentifierBinding'],
  ['continuation_external_url_identifier_declaration_uncollected', 'continuationIdentifierBinding'],
  ['continuation_external_url_identifier_no_declaration', 'continuationIdentifierBinding'],
  ['continuation_external_url_identifier_rhs_identifier', 'continuationIdentifierBinding'],
  ['continuation_external_url_identifier_rhs_member', 'continuationIdentifierBinding'],
  ['continuation_external_url_identifier_rhs_template', 'continuationIdentifierBinding'],
  ['continuation_external_url_identifier_rhs_concat', 'continuationIdentifierBinding'],
  ['continuation_external_url_identifier_rhs_call', 'continuationIdentifierBinding'],
  ['continuation_external_url_identifier_rhs_conditional', 'continuationIdentifierBinding'],
  ['continuation_external_url_identifier_rhs_other', 'continuationIdentifierBinding'],
]);
const brainCausalEvents = Object.create(null);
function recordBrainCausalEvent(name) {
  const key = String(name || '').trim();
  const owner = BRAIN_CAUSAL_EVENT_OWNERS.get(key);
  if (!owner || !activeProviderPath) return false;
  const names = providerCallNames(new DiagnosticError().stack, activeProviderPath);
  if (!names.includes(owner)) return false;
  brainCausalEvents[key] = Math.min(256, Number(brainCausalEvents[key] || 0) + 1);
  return true;
}
function safeBrainCausalEvents() {
  return Object.fromEntries(
    [...BRAIN_CAUSAL_EVENT_OWNERS.keys()]
      .filter((key) => Number(brainCausalEvents[key] || 0) > 0)
      .map((key) => [key, Math.min(256, Number(brainCausalEvents[key] || 0))]),
  );
}
let activeInvocation = null;
let activeSettingsProfile = null;
let flushReaderUserAgentProbes = async () => {};
let flushObservedMediaProbe = async () => {};
let activeAddressReferences = null;

function sanitizeDiagnosticText(value, limit = 1000) {
  return String(value || '')
    .replace(/(?:https?|magnet|acestream|torrent):[^\s"']+/gi, '[endpoint]')
    .replace(/[\r\t]+/g, ' ')
    .slice(0, limit);
}

function structuredError(error, phase = 'provider_runtime') {
  const value = error && typeof error === 'object' ? error : new Error(String(error));
  const stack = sanitizeDiagnosticText(value.stack || '', 2400)
    .split('\n')
    .slice(0, 10)
    .join('\n');
  return {
    name: sanitizeDiagnosticText(value.name || 'Error', 120),
    code: sanitizeDiagnosticText(value.code || value.cause?.code || '', 120) || null,
    message: sanitizeDiagnosticText(value.message || value, 1200),
    phase,
    invocation: activeInvocation,
    settings_profile: activeSettingsProfile,
    stack: stack || null,
  };
}
const BLOCKED_PROVIDER_MODULES = new Set([
  'child_process', 'cluster', 'worker_threads', 'inspector', 'repl', 'vm', 'module',
  'fs', 'fs/promises', 'http', 'https', 'http2', 'net', 'tls', 'dgram',
  'dns', 'dns/promises', 'process', 'wasi', 'sqlite', 'v8',
]);

function canonicalProviderModule(request) {
  const value = String(request || '').trim();
  return value.startsWith('node:') ? value.slice(5) : value;
}

function blockedProviderModule(request) {
  return BLOCKED_PROVIDER_MODULES.has(canonicalProviderModule(request));
}

/* NIAKVIO_PROVIDER_WORKER_PACKAGE_RESOLUTION_V1 */
function installModuleRestrictions() {
  const originalLoad = Module._load;
  const packageJsonPath = path.join(__dirname, '..', 'package.json');
  const packageRequire = Module.createRequire(packageJsonPath);
  let allowedProviderPackages = new Set();
  try {
    const packageJson = JSON.parse(fs.readFileSync(packageJsonPath, 'utf8'));
    allowedProviderPackages = new Set(Object.keys(packageJson.dependencies || {}));
  } catch {}
  const packageRoot = (request) => {
    const value = String(request || '').trim();
    if (!value || value.startsWith('.') || path.isAbsolute(value) || value.startsWith('node:')) return '';
    const parts = value.split('/').filter(Boolean);
    if (!parts.length) return '';
    return value.startsWith('@') && parts.length >= 2 ? `${parts[0]}/${parts[1]}` : parts[0];
  };
  const safeProviderPackageRequest = (request) => {
    const value = String(request || '').trim();
    // Both names resolve to the same pinned Cheerio package in this repository.
    // Force parser-only code so the sandbox never has to permit Undici/node:net.
    if (value === 'cheerio' || value === 'cheerio-without-node-native') return 'cheerio/slim';
    return value;
  };
  Module._load = function restrictedLoad(request, parent, isMain) {
    if (blockedProviderModule(request)) throw new Error(`provider module blocked: ${request}`);
    try {
      return originalLoad.call(this, request, parent, isMain);
    } catch (error) {
      const root = packageRoot(request);
      if (!root || !allowedProviderPackages.has(root) || error?.code !== 'MODULE_NOT_FOUND') throw error;
      // Providers are copied to a temp directory for isolation, so approved bare
      // packages cannot naturally reach the repository's pinned node_modules.
      // Resolve only an explicitly declared dependency from NiakVIO's package root.
      const resolved = packageRequire.resolve(safeProviderPackageRequest(request));
      return originalLoad.call(this, resolved, parent, isMain);
    }
  };

  if (typeof process.getBuiltinModule === 'function') {
    const originalGetBuiltinModule = process.getBuiltinModule.bind(process);
    const restrictedGetBuiltinModule = (request) => {
      if (blockedProviderModule(request)) throw new Error(`provider module blocked: ${request}`);
      return originalGetBuiltinModule(request);
    };
    try {
      Object.defineProperty(process, 'getBuiltinModule', {
        value: restrictedGetBuiltinModule,
        configurable: true,
        writable: false,
      });
    } catch {
      try { process.getBuiltinModule = restrictedGetBuiltinModule; } catch {}
    }
  }

  for (const legacyAccessor of ['binding', '_linkedBinding']) {
    if (typeof process[legacyAccessor] !== 'function') continue;
    try {
      Object.defineProperty(process, legacyAccessor, {
        value: () => { throw new Error(`provider process API blocked: ${legacyAccessor}`); },
        configurable: true,
        writable: false,
      });
    } catch {}
  }
}

function assertProviderSourcePolicy(sourceText) {
  const patterns = [
    /\b(?:require|import)\s*\(\s*['"`]([^'"`]+)['"`]\s*\)/g,
    /\b(?:from|import)\s+['"`]([^'"`]+)['"`]/g,
    /\bprocess\s*\.\s*getBuiltinModule\s*\(\s*['"`]([^'"`]+)['"`]\s*\)/g,
  ];
  for (const pattern of patterns) {
    for (const match of String(sourceText || '').matchAll(pattern)) {
      const request = match[1];
      if (blockedProviderModule(request)) {
        throw new Error(`provider module blocked by source policy: ${request}`);
      }
    }
  }
}

function wrapLimitedResponse(response, perResponseLimit, consumeBytes, inspectValue) {
  const checked = async (reader) => {
    const value = await reader();
    const bytes = Buffer.isBuffer(value) ? value.length
      : value instanceof ArrayBuffer ? value.byteLength
      : ArrayBuffer.isView(value) ? value.byteLength
      : Buffer.byteLength(typeof value === 'string' ? value : JSON.stringify(value));
    if (bytes > perResponseLimit) throw new Error(`response body exceeds limit (${bytes} bytes)`);
    consumeBytes(bytes);
    try { if (typeof inspectValue === 'function') inspectValue(value); } catch {}
    return value;
  };
  return new Proxy(response, {
    get(target, prop, receiver) {
      if (prop === 'text') return () => checked(() => target.text());
      if (prop === 'json') return () => checked(async () => JSON.parse(await target.text()));
      if (prop === 'arrayBuffer') return () => checked(() => target.arrayBuffer());
      if (prop === 'blob') return () => checked(() => target.blob());
      const value = Reflect.get(target, prop, target);
      return typeof value === 'function' ? value.bind(target) : value;
    },
  });
}

function safeHost(value) {
  try { return new URL(typeof value === 'string' ? value : value.url).hostname.toLowerCase(); } catch { return null; }
}
function safeRequestMetadata(input, init = {}) {
  try {
    const raw = typeof input === 'string' ? input : input?.url;
    const url = new URL(raw);
    const method = String(init?.method || (typeof Request !== 'undefined' && input instanceof Request ? input.method : 'GET') || 'GET').toUpperCase();
    const parts = url.pathname.split('/').filter(Boolean);
    const normalized = parts.map((part) => {
      if (/^\d+$/.test(part)) return '{id}';
      if (/^[0-9a-f]{16,}$/i.test(part)) return '{token}';
      if (/^[A-Za-z0-9_-]{28,}$/.test(part)) return '{token}';
      if (/^s\d+e\d+$/i.test(part)) return '{episode}';
      if (/^\d{4}$/.test(part)) return '{year}';
      return part.length > 48 ? '{value}' : part;
    });
    let pathPattern = '/' + normalized.join('/');
    if (url.pathname.endsWith('/') && pathPattern !== '/') pathPattern += '/';
    if (url.search) {
      const keys = [...url.searchParams.keys()].slice(0, 12).sort();
      if (keys.length) pathPattern += `?${keys.map((key) => `${key}={value}`).join('&')}`;
    }
    return { host: url.hostname.toLowerCase(), method, path_pattern: pathPattern || '/' };
  } catch {
    return { host: safeHost(input), method: String(init?.method || 'GET').toUpperCase(), path_pattern: null };
  }
}


/* NUVIO_PROVIDER_WORKER_ROUTE_PROOF_V1 */
/* NUVIO_PROVIDER_WORKER_ROUTE_PROOF_REQUEST_CLONE_V2 */
const ROUTE_PROOF_SENSITIVE_KEY = /api[_-]?key|token|auth|authorization|signature|sig|secret|password|cookie|session|nonce/i;
const ROUTE_PROOF_SAFE_HEADER = new Set([
  'accept', 'accept-language', 'content-type', 'origin', 'referer', 'referrer',
  'user-agent', 'x-requested-with', 'x-client-version', 'x-app-version',
]);
const ROUTE_PROOF_ID_KEYS = new Set([
  'id', '_id', 'media_id', 'mediaid', 'post_id', 'postid', 'content_id', 'contentid',
  'movie_id', 'movieid', 'series_id', 'seriesid', 'show_id', 'showid', 'slug',
  // NUVIO_PROVIDER_WORKER_EXTERNAL_IDENTITY_HINT_V11
  'imdb', 'imdb_id', 'imdbid',
]);

function routeProofSanitizedUrl(input) {
  try {
    const raw = typeof input === 'string' ? input : input?.url;
    const url = new URL(String(raw || ''));
    for (const key of [...url.searchParams.keys()]) {
      if (ROUTE_PROOF_SENSITIVE_KEY.test(key) || (/\/api\/lien\.php$/i.test(url.pathname) && /^(?:j|l)$/i.test(key))) url.searchParams.set(key, '<redacted>');
    }
    return url.toString().slice(0, 1600);
  } catch {
    return null;
  }
}

function routeProofHeaders(headers) {
  const out = {};
  try {
    headers?.forEach?.((value, key) => {
      const name = String(key || '').toLowerCase();
      if (!ROUTE_PROOF_SAFE_HEADER.has(name) || ROUTE_PROOF_SENSITIVE_KEY.test(name)) return;
      out[name] = String(value || '').slice(0, 500);
    });
  } catch {}
  return out;
}

function routeProofSafeScalar(key, value) {
  if (ROUTE_PROOF_SENSITIVE_KEY.test(String(key || ''))) return '<redacted>';
  if (!['string', 'number', 'boolean'].includes(typeof value)) return undefined;
  const text = String(value);
  return text.length <= 300 ? value : '{value}';
}

function routeProofBody(body) {
  if (body == null) return { body_kind: 'none', body_fields: [], body_values: {} };
  const out = { body_kind: typeof body, body_fields: [], body_values: {} };
  try {
    if (typeof URLSearchParams !== 'undefined' && body instanceof URLSearchParams) {
      out.body_kind = 'form';
      for (const [key, value] of [...body.entries()].slice(0, 40)) {
        out.body_fields.push(String(key));
        out.body_values[String(key)] = ROUTE_PROOF_SENSITIVE_KEY.test(String(key)) ? '<redacted>' : String(value).slice(0, 300);
      }
      return out;
    }
  } catch {}
  if (typeof body !== 'string') return out;
  const text = body.trim();
  if (!text) return { body_kind: 'empty', body_fields: [], body_values: {} };
  try {
    const value = JSON.parse(text);
    if (value && typeof value === 'object' && !Array.isArray(value)) {
      out.body_kind = 'json';
      for (const [key, raw] of Object.entries(value).slice(0, 40)) {
        out.body_fields.push(String(key));
        const safe = routeProofSafeScalar(key, raw);
        if (safe !== undefined) out.body_values[String(key)] = safe;
      }
      return out;
    }
  } catch {}
  if (text.includes('=')) {
    try {
      const params = new URLSearchParams(text);
      out.body_kind = 'form';
      for (const [key, value] of [...params.entries()].slice(0, 40)) {
        out.body_fields.push(String(key));
        out.body_values[String(key)] = ROUTE_PROOF_SENSITIVE_KEY.test(String(key)) ? '<redacted>' : String(value).slice(0, 300);
      }
      return out;
    } catch {}
  }
  /* NUVIO_PROVIDER_WORKER_TEXT_BODY_PROOF_V9 */
  out.body_kind = 'text';
  // Raw text is evidence-only and is never copied directly into Provider DATA.
  // Keep it in-memory only when it is bounded, printable and clearly not a
  // credential/token-shaped value. Python must still abstract fixture identity
  // before a request spec can become reusable.
  const printable = !/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/.test(text);
  const tokenLike = /(?:^|[^A-Za-z0-9])(?:eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{10,}|[A-Fa-f0-9]{40,}|[A-Za-z0-9_-]{64,})(?:$|[^A-Za-z0-9])/i.test(text);
  const sensitiveLike = /(?:api[_-]?key|access[_-]?token|authorization|bearer|secret|password|cookie|session|signature|nonce)\s*[:=]/i.test(text);
  if (text.length <= 1024 && printable && !tokenLike && !sensitiveLike) {
    out.body_fields = ['$text'];
    out.body_values['$text'] = text;
  }
  return out;
}

async function routeProofRequestMetadata(input, init, headers) {
  let rawBody = init?.body;
  if (rawBody == null) {
    try {
      if (typeof Request !== 'undefined' && input instanceof Request) {
        rawBody = await input.clone().text();
      }
    } catch {}
  }
  const body = routeProofBody(rawBody);
  return {
    proof_url: routeProofSanitizedUrl(input),
    proof_headers: routeProofHeaders(headers),
    proof_body_kind: body.body_kind,
    proof_body_fields: [...new Set(body.body_fields)].slice(0, 40),
    proof_body_values: body.body_values,
  };
}

function routeProofCollectJsonHints(value, out, depth = 0) {
  if (depth > 5 || out.length >= 100 || value == null) return;
  if (Array.isArray(value)) {
    for (const item of value.slice(0, 40)) routeProofCollectJsonHints(item, out, depth + 1);
    return;
  }
  if (typeof value !== 'object') return;
  for (const [rawKey, child] of Object.entries(value).slice(0, 80)) {
    const key = String(rawKey || '').toLowerCase();
    if (ROUTE_PROOF_ID_KEYS.has(key) && ['string', 'number'].includes(typeof child)) {
      const text = String(child).trim();
      if (text && text.length <= 160 && !ROUTE_PROOF_SENSITIVE_KEY.test(key)) out.push({ key, value: text });
    }
    if (child && typeof child === 'object') routeProofCollectJsonHints(child, out, depth + 1);
    if (out.length >= 100) return;
  }
}

async function routeProofResponseHints(response) {
  const out = [];
  try {
    const type = String(response?.headers?.get?.('content-type') || '').toLowerCase();
    const declared = Number(response?.headers?.get?.('content-length') || 0);
    if (declared > 512 * 1024) return out;
    if (!/(json|html|text)/.test(type)) return out;
    const text = await response.clone().text();
    if (Buffer.byteLength(text) > 512 * 1024) return out;
    if (type.includes('json') || /^[\s]*[\[{]/.test(text)) {
      try {
        const parsed = JSON.parse(text);
        routeProofCollectJsonHints(parsed, out, 0);
      } catch {}
    }
    if (/(html|text)/.test(type)) {
      /* NUVIO_PROVIDER_RESPONSE_VALUE_CORRELATION_V20 */
      const hintText = text
        .replace(/&quot;|&#34;/gi, '"')
        .replace(/&#39;|&apos;|&#x27;/gi, "'");
      const re = /(?:data[-_])?(id|pid|media[-_]id|post[-_]id|content[-_]id|movie[-_]id|series[-_]id|show[-_]id|slug)[\s"'=:\-]+([A-Za-z0-9._~-]{2,160})/gi;
      let match;
      while ((match = re.exec(hintText)) !== null && out.length < 100) {
        out.push({ key: String(match[1]).toLowerCase().replace(/-/g, '_'), value: String(match[2]) });
      }

      // Catalogue identities are frequently encoded only in href/src paths.
      // Record bounded safe values as hints; they acquire authority only if a
      // later provider request consumes the exact same value.
      const attrRe = /\b(?:href|src|data-src)\s*=\s*(["'])([^"']{1,900})\1/gi;
      let attrMatch, scanned = 0;
      while ((attrMatch = attrRe.exec(text)) !== null && scanned++ < 240 && out.length < 100) {
        let parsed;
        try { parsed = new URL(attrMatch[2], response?.url || 'https://invalid.local/'); }
        catch { continue; }
        for (const rawPart of parsed.pathname.split('/').filter(Boolean).slice(-4)) {
          let part = rawPart;
          try { part = decodeURIComponent(rawPart); } catch {}
          const withoutExt = part.replace(/\.html?$/i, '');
          const composite = withoutExt.match(/^(\d{2,})[-_.]([A-Za-z0-9._~-]{2,150})$/);
          if (composite) {
            out.push({ key: 'id', value: composite[1] });
            if (out.length < 100 && withoutExt.length <= 160) out.push({ key: 'slug', value: withoutExt });
          }
        }
        for (const [rawKey, rawValue] of [...parsed.searchParams.entries()].slice(0, 20)) {
          const key = String(rawKey || '').toLowerCase();
          const value = String(rawValue || '').trim();
          if (!key || ROUTE_PROOF_SENSITIVE_KEY.test(key) || value.length < 3 || value.length > 160) continue;
          if (!/^[A-Za-z0-9._~-]+$/.test(value)) continue;
          out.push({ key, value });
          if (out.length >= 100) break;
        }
      }
    }
  } catch {}
  const seen = new Set();
  return out.filter((row) => {
    const fp = `${row.key}:${row.value}`;
    if (seen.has(fp)) return false;
    seen.add(fp);
    return true;
  }).slice(0, 80);
}

function inferRequestStage(pathPattern) {
  const value = String(pathPattern || '').toLowerCase();
  if (!value || value === '/') return 'origin_probe';
  if (/search|recherche|query|ajax|api\/.*search/.test(value)) return 'search';
  if (/embed|player|watch|video|stream|iframe|resolve|sources?|servers?|links?|\/load(?:[/?]|$)/.test(value)) return 'player';
  if (/season|saison|episode|{episode}/.test(value)) return 'episode';
  return 'content_lookup';
}

function isInfrastructureHost(host) {
  if (!host) return true;
  const exact = new Set([
    'api.themoviedb.org',
    'raw.githubusercontent.com',
    'api.github.com',
    'graphql.anilist.co',
    'api.jikan.moe',
    'api.tvmaze.com',
    'api.imdbapi.dev',
    'cdn.jsdelivr.net',
    'unpkg.com',
  ]);
  return exact.has(host)
    || host.endsWith('.githubusercontent.com')
    || host.endsWith('.themoviedb.org')
    || host.endsWith('.anilist.co');
}

function emit(payload) {
  // Diagnostic only: a caught budget exception is not a network response.
  // Never synthesize a request observation or increase the execution budget.
  const retained = Array.isArray(payload.network_observations) ? payload.network_observations.length : 0;
  payload.network_diagnostics = {
    fetch_limit: networkFetchBudget?.limit ?? null,
    fetch_attempted: networkFetchBudget?.attempted ?? 0,
    fetch_denied_budget: networkFetchBudget?.denied ?? 0,
    observations_total: networkObservations.length,
    observations_retained: retained,
    observations_omitted: Math.max(0, networkObservations.length - retained),
  };
  if (activeAddressReferences) {
    for (const row of payload.network_observations || []) {
      if (row.address_scope !== activeAddressReferences.scope) continue;
      row.address_refs_truncated ||= activeAddressReferences.truncated;
      row.address_trace_truncated ||= networkObservations.length > 80;
    }
  }
  process.stdout.write(`NUVIO_HEALTH_RESULT=${JSON.stringify(payload)}\n`);
}

class MemoryStorage {
  constructor(seed = {}) {
    this.values = new Map(
      Object.entries(seed || {}).map(([key, value]) => [String(key), String(value)]),
    );
  }

  get length() { return this.values.size; }
  key(index) { return [...this.values.keys()][Number(index)] ?? null; }
  getItem(key) { return this.values.has(String(key)) ? this.values.get(String(key)) : null; }
  setItem(key, value) { this.values.set(String(key), String(value)); }
  removeItem(key) { this.values.delete(String(key)); }
  clear() { this.values.clear(); }
}

function defineGlobal(name, value) {
  try {
    Object.defineProperty(globalThis, name, {
      value,
      configurable: true,
      enumerable: true,
      writable: true,
    });
  } catch {
    try { globalThis[name] = value; } catch {}
  }
}


function clearVisibleTmdbCredentials() {
  for (const name of [
    'TMDB_API_KEY',
    'TMDB_ACCESS_TOKEN',
    'NIAKVIO_TMDB_BOOTSTRAP_KEY',
    'NIAKVIO_TMDB_BOOTSTRAP_TOKEN',
  ]) {
    try { delete process.env[name]; } catch {}
    try { delete globalThis[name]; } catch {}
    try {
      if (Object.prototype.hasOwnProperty.call(globalThis, name)) globalThis[name] = undefined;
    } catch {}
  }
}


function syntheticTmdbResponse(input, fixture = {}) {
  try {
    const raw = typeof input === 'string' ? input : input?.url;
    const url = new URL(raw);
    if (url.hostname.toLowerCase() !== 'api.themoviedb.org') return null;
    const fixtureType = String(fixture.mediaType || fixture.type || 'movie').toLowerCase();
    const type = fixtureType === 'movie' ? 'movie' : 'tv';
    const fixtureAnime = fixtureType === 'anime'
      || String(fixture.category || '').toLowerCase() === 'anime'
      || fixture.animeMovie === true
      || fixture.anime_movie === true;
    const id = String(fixture.tmdbId || fixture.id || '');
    if (!id || !url.pathname.includes(`/${type}/${id}`)) return null;
    const title = String(fixture.title || fixture.label || '').replace(/\s*\(\d{4}\)\s*$/, '').trim();
    if (!title) return null;
    const year = Number(fixture.year) || null;
    let payload;
    const episodeMatch = type === 'tv' ? /\/season\/(\d+)\/episode\/(\d+)\/?$/.exec(url.pathname) : null;
    if (episodeMatch) {
      const expectedDuration = Number(fixture.expectedDurationMinutes || 0);
      payload = {
        id: Number(id),
        name: String(fixture.expectedEpisodeTitle || fixture.episodeTitle || '').trim() || title,
        overview: '',
        season_number: Number(episodeMatch[1]),
        episode_number: Number(episodeMatch[2]),
      };
      if (expectedDuration > 0) payload.runtime = expectedDuration;
    } else if (url.pathname.endsWith('/alternative_titles')) {
      payload = type === 'tv'
        ? { id: Number(id), results: [{ iso_3166_1: 'FR', title, type: '' }] }
        : { id: Number(id), titles: [{ iso_3166_1: 'FR', title, type: '' }] };
    } else if (url.pathname.endsWith('/translations')) {
      payload = { id: Number(id), translations: [
        { iso_3166_1: 'FR', iso_639_1: 'fr', name: 'Français', english_name: 'French', data: type === 'tv' ? { name: title, overview: '', homepage: '', tagline: '' } : { title, overview: '', homepage: '', tagline: '' } },
        { iso_3166_1: 'US', iso_639_1: 'en', name: 'English', english_name: 'English', data: type === 'tv' ? { name: title, overview: '', homepage: '', tagline: '' } : { title, overview: '', homepage: '', tagline: '' } },
      ] };
    } else {
      payload = type === 'tv'
        ? {
            id: Number(id),
            name: title,
            original_name: title,
            first_air_date: year ? `${year}-01-01` : '',
            origin_country: fixtureAnime ? ['JP'] : ['US'],
            original_language: fixtureAnime ? 'ja' : 'en',
            genres: fixtureAnime ? [{ id: 16, name: 'Animation' }] : [],
            keywords: fixtureAnime ? { results: [{ name: 'anime' }] } : { results: [] },
          }
        : {
            id: Number(id),
            title,
            original_title: title,
            release_date: year ? `${year}-01-01` : '',
            original_language: fixtureAnime ? 'ja' : 'en',
            genres: fixtureAnime ? [{ id: 16, name: 'Animation' }] : [],
            keywords: fixtureAnime ? { keywords: [{ name: 'anime' }] } : { keywords: [] },
          };
    }
    return new Response(JSON.stringify(payload), {
      status: 200,
      headers: { 'content-type': 'application/json; charset=utf-8', 'x-nuvio-fixture-fallback': '1' },
    });
  } catch {
    return null;
  }
}

function clearanceCookieHeader(rawUrl, clearance, options = {}) {
  if (!clearance || typeof clearance !== 'object') return '';
  const includeHttpOnly = options.includeHttpOnly !== false;
  const cookies = Array.isArray(clearance.cookies) ? clearance.cookies : [];
  if (!cookies.length) return '';
  let hostname = '';
  let pathname = '/';
  let protocol = 'https:';
  try {
    const parsed = new URL(String(rawUrl || ''));
    hostname = parsed.hostname.toLowerCase();
    pathname = parsed.pathname || '/';
    protocol = parsed.protocol;
  } catch { return ''; }
  const pairs = [];
  let bytes = 0;
  for (const cookie of cookies.slice(0, 40)) {
    if (!cookie || typeof cookie !== 'object') continue;
    const name = String(cookie.name || '').trim();
    const value = String(cookie.value || '').trim();
    if (!name || !value || /[\r\n;,]/u.test(name + value)) continue;
    if (!includeHttpOnly && cookie.httpOnly === true) continue;
    const domain = String(cookie.domain || '').replace(/^\./, '').toLowerCase();
    if (!domain) continue;
    if (hostname !== domain && !hostname.endsWith('.' + domain)) continue;
    if (cookie.secure === true && protocol !== 'https:') continue;
    const cookiePath = String(cookie.path || '/');
    if (cookiePath && cookiePath !== '/' && !(pathname === cookiePath || pathname.startsWith(cookiePath.replace(/\/$/, '') + '/'))) continue;
    const pair = `${name}=${value}`;
    if (bytes + pair.length > 4096) break;
    pairs.push(pair);
    bytes += pair.length + 2;
  }
  return pairs.join('; ');
}

function installPolyfills(context = {}) {
  if (!globalThis.crypto) defineGlobal('crypto', webcrypto);
  const tmdbApiKey = String(
    context.TMDB_API_KEY
      || context.tmdbApiKey
      || process.env.NIAKVIO_TMDB_BOOTSTRAP_KEY
      || process.env.TMDB_API_KEY
      || '',
  ).trim();
  const tmdbAccessToken = String(
    context.TMDB_ACCESS_TOKEN
      || context.tmdbAccessToken
      || process.env.NIAKVIO_TMDB_BOOTSTRAP_TOKEN
      || process.env.TMDB_ACCESS_TOKEN
      || '',
  ).trim();
  // Capture the credential into Core's module-initialization closure only.
  // Never leave bootstrap secrets readable through process.env while provider
  // code executes. Globals are removed immediately after loadProvider().
  for (const name of [
    'TMDB_API_KEY',
    'TMDB_ACCESS_TOKEN',
    'NIAKVIO_TMDB_BOOTSTRAP_KEY',
    'NIAKVIO_TMDB_BOOTSTRAP_TOKEN',
  ]) {
    try { delete process.env[name]; } catch {}
  }
  if (tmdbApiKey) defineGlobal('TMDB_API_KEY', tmdbApiKey);
  if (tmdbAccessToken) defineGlobal('TMDB_ACCESS_TOKEN', tmdbAccessToken);
  if (!globalThis.atob) defineGlobal('atob', (value) => Buffer.from(String(value), 'base64').toString('binary'));
  if (!globalThis.btoa) defineGlobal('btoa', (value) => Buffer.from(String(value), 'binary').toString('base64'));
  defineGlobal('__nuvioBrainCausalEvent', recordBrainCausalEvent);

  const locale = String(context.locale || 'en-US');
  const languages = Array.isArray(context.languages) && context.languages.length
    ? context.languages.map(String)
    : [locale, locale.split('-')[0]];
  const platform = String(context.platform || 'android');
  const clearance = context.cloudflareClearance && typeof context.cloudflareClearance === 'object'
    ? context.cloudflareClearance
    : null;
  const clearanceUserAgent = clearance && typeof clearance.userAgent === 'string'
    ? clearance.userAgent.trim()
    : '';
  const userAgent = String(
    clearanceUserAgent
      || context.userAgent
      || `Mozilla/5.0 (Linux; Android 14; Nuvio) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Mobile Safari/537.36`,
  );

  defineGlobal('navigator', {
    userAgent,
    language: locale,
    languages,
    platform,
    product: 'ReactNative',
    onLine: true,
  });
  if (!globalThis.window) defineGlobal('window', globalThis);
  if (!globalThis.self) defineGlobal('self', globalThis);

  const storageSeed = context.storage && typeof context.storage === 'object'
    ? context.storage
    : {};
  if (!globalThis.localStorage) defineGlobal('localStorage', new MemoryStorage(storageSeed));
  if (!globalThis.sessionStorage) defineGlobal('sessionStorage', new MemoryStorage(storageSeed));

  if (!globalThis.location) {
    defineGlobal('location', {
      href: 'https://app.nuvio.local/',
      origin: 'https://app.nuvio.local',
      protocol: 'https:',
      hostname: 'app.nuvio.local',
      pathname: '/',
      search: '',
      hash: '',
    });
  }
  if (!globalThis.document) {
    defineGlobal('document', {
      cookie: clearance ? clearanceCookieHeader(clearance.siteUrl || clearance.url || '', clearance, { includeHttpOnly: false }) : '',
      location: globalThis.location,
      createElement: () => ({
        style: {},
        setAttribute() {},
        getAttribute() { return null; },
      }),
      querySelector() { return null; },
      querySelectorAll() { return []; },
    });
  }

  const exposedContext = { ...context };
  delete exposedContext.cloudflareClearance;
  defineGlobal('__NUVIO_PROVIDER_CONTEXT__', Object.freeze(exposedContext));
  defineGlobal('__NUVIO_PROVIDER_SETTINGS__', Object.freeze({ ...(context.settings || {}) }));
  defineGlobal('Platform', { OS: platform, select: (choices) => choices?.[platform] ?? choices?.default });

  if (typeof globalThis.fetch === 'function') {
    let nativeFetch = globalThis.fetch.bind(globalThis);
    if (clearance && clearanceUserAgent && context.cloudflareNoAlpnTransport === true) {
      const cloudflareFetch = createCloudflareNoAlpnFetch();
      if (cloudflareFetch) nativeFetch = cloudflareFetch;
    }
    const addressReferences = createAddressReferences();
    activeAddressReferences = addressReferences;
    const observedMediaProbe = context.observedMediaProbe === true ? createObservedMediaProbe({
      fetch: (input, init) => guardedFetch(nativeFetch, input, init, { maxRedirects: context.networkLimits?.maxRedirects || 5 }),
    }) : null;
    flushObservedMediaProbe = async options => {
      if (observedMediaProbe) await observedMediaProbe.flush({ ...options, deadlineAtMs: context.providerDeadlineAtMs });
    };
    const readerProbe = context.readerUserAgentProbe === true ? createReaderUserAgentProbe({
      fetch: (input, init) => guardedFetch(nativeFetch, input, init, { maxRedirects: context.networkLimits?.maxRedirects || 5 }),
    }) : null;
    flushReaderUserAgentProbes = async () => {
      if (readerProbe) await readerProbe.flush({ deadlineAtMs: context.providerDeadlineAtMs });
    };
    const maxFetches = Math.max(1, Number(context.networkLimits?.maxFetches || 30));
    const maxResponseBytes = Math.max(65536, Number(context.networkLimits?.maxResponseBytes || 5 * 1024 * 1024));
    let fetchCount = 0;
    networkFetchBudget = { limit: Number.isSafeInteger(maxFetches) ? maxFetches : null, attempted: 0, denied: 0 };
    let totalResponseBytes = 0;
    const maxTotalResponseBytes = Math.max(maxResponseBytes, Number(context.networkLimits?.maxTotalResponseBytes || 20 * 1024 * 1024));
    const contactedHosts = new Set();
    const maxDistinctHosts = Math.max(1, Number(context.networkLimits?.maxDistinctHosts || 20));
    const transportFetch = createTransportFetch(nativeFetch, { maxRedirects: context.networkLimits?.maxRedirects || 5 });
    defineGlobal('fetch', async (input, init = {}) => {
      const providerFunctions = providerCallNames(new DiagnosticError().stack, activeProviderPath);
      fetchCount += 1;
      networkFetchBudget.attempted += 1;
      if (fetchCount > maxFetches) {
        networkFetchBudget.denied += 1;
        throw new Error(`provider fetch limit exceeded (${maxFetches})`);
      }
      const inherited = (typeof Request !== 'undefined' && input instanceof Request) ? input.headers : undefined;
      const headers = new Headers(init.headers || inherited || {});
      if (context.injectAcceptLanguage !== false && !headers.has('Accept-Language')) headers.set('Accept-Language', languages.join(','));
      // A cleared Cloudflare session is bound to its browser User-Agent. The
      // provider profile default sent to the wire (for example NiakVIO/3) must
      // not shadow the proven clearance User-Agent, otherwise the site serves
      // a fresh challenge despite valid clearance.
      if (clearance && clearanceUserAgent) {
        headers.set('User-Agent', clearanceUserAgent);
        // The proven Nuvio TV transport opens a fresh connection per request
        // (libcurl/OkHttp/urllib), while undici reuses keep-alive pools. On
        // protected origins that difference alone triggers a fresh challenge
        // even with the proven UA and valid clearance cookies.
        if (!headers.has('Connection')) headers.set('Connection', 'close');
      } else if (!headers.has('User-Agent')) headers.set('User-Agent', userAgent);
      const requestMeta = safeRequestMetadata(input, init);
      const routeProofEnabled = context.routeProofTrace === true;
      const routeProofRequest = routeProofEnabled ? await routeProofRequestMetadata(input, init, headers) : {};
      const rawRequestUrl = (() => {
        try { return typeof input === 'string' ? input : input?.url || ''; } catch { return ''; }
      })();
      if (clearance && !headers.has('Cookie')) {
        const clearanceCookie = clearanceCookieHeader(rawRequestUrl, clearance);
        if (clearanceCookie) {
          try { headers.set('Cookie', clearanceCookie); } catch {}
        }
      }
      const addressFields = safeAddressFields({ address_scope: addressReferences.scope,
        request_ref: addressReferences.ref(rawRequestUrl), referer_ref: addressReferences.ref(headers.get('referer') || ''),
        address_refs_truncated: addressReferences.truncated, address_trace_truncated: false });
      if (/\[object(?:%20|\s)+object\]|%5Bobject(?:%20|\s)+object%5D/i.test(String(rawRequestUrl))) {
        const invalid = new Error('invalid provider request: an object was serialized into the request URL');
        invalid.code = 'NUVIO_INVALID_REQUEST_ARGUMENT';
        networkObservations.push({
          ...addressFields,
          stage: inferRequestStage(requestMeta.path_pattern),
          host: requestMeta.host,
          method: requestMeta.method,
          path_pattern: requestMeta.path_pattern,
          status: null,
          ok: false,
          duration_ms: 0,
          infrastructure: isInfrastructureHost(requestMeta.host),
          invocation: activeInvocation,
          settings_profile: activeSettingsProfile,
          error_code: invalid.code,
          error: invalid.message,
        });
        throw invalid;
      }
      const host = requestMeta.host;
      if (host) contactedHosts.add(host);
      if (contactedHosts.size > maxDistinctHosts) throw new Error(`provider distinct-host limit exceeded (${maxDistinctHosts})`);
      const requestStage = inferRequestStage(requestMeta.path_pattern);
      const started = Date.now();
      try {
        let response;
        let synthetic = false;
        try {
          response = await transportFetch(input, { ...init, headers });
        } catch (networkError) {
          response = syntheticTmdbResponse(input, context.fixtureMetadata || {});
          if (!response) throw networkError;
          synthetic = true;
        }
        if (!response.ok) {
          const fallback = syntheticTmdbResponse(input, context.fixtureMetadata || {});
          if (fallback) { response = fallback; synthetic = true; }
        }
        const declaredLength = Number(response.headers.get('content-length') || 0);
        if (declaredLength > maxResponseBytes) throw new Error(`response body exceeds limit (${declaredLength} bytes)`);
        const routeProofHints = routeProofEnabled ? await routeProofResponseHints(response) : [];
        const observation = {
          ...addressFields, response_ref: addressReferences.ref(response.url || rawRequestUrl),
          provider_function_names: providerFunctions,
          stage: requestStage, host, method: requestMeta.method, path_pattern: requestMeta.path_pattern,
          status: response.status, ok: response.ok, duration_ms: Date.now() - started,
          infrastructure: isInfrastructureHost(host), synthetic_fixture_fallback: synthetic,
          invocation: activeInvocation, settings_profile: activeSettingsProfile, error_code: null,
          ...routeProofRequest,
          response_value_hints: routeProofHints,
          content_type: String(response.headers.get('content-type') || '').slice(0, 160) || null,
          route_proof_trace: routeProofEnabled,
          declared_player_candidate_count: 0,
          declared_url_player_candidate_count: 0,
          declared_indexed_player_candidate_count: 0,
          declared_player_hosts: [],
          declared_quality_heights: [],
        };
        networkObservations.push(observation);
        if (observedMediaProbe) observedMediaProbe.recordRequest(rawRequestUrl, { ...init, headers, method: requestMeta.method }, observation);
        if (readerProbe) readerProbe.record(response, rawRequestUrl, { ...init, headers, method: requestMeta.method }, observation);
        observation.http_observation = await observeHttpResponse(response, rawRequestUrl);
        totalResponseBytes += observation.http_observation.sampled_bytes;
        if (totalResponseBytes > maxTotalResponseBytes) throw new Error(`provider cumulative response limit exceeded (${maxTotalResponseBytes} bytes)`);
        return wrapLimitedResponse(observeMediaResponse(response, observation), maxResponseBytes, (bytes) => {
          totalResponseBytes += bytes;
          if (totalResponseBytes > maxTotalResponseBytes) throw new Error(`provider cumulative response limit exceeded (${maxTotalResponseBytes} bytes)`);
        }, (value) => {
          observation.response_structure = responseStructure(value, { baseUrl: response.url || rawRequestUrl,
            addressRef: (address, metadata) => {
              const ref = addressReferences.ref(address);
              if (observedMediaProbe && ref && ['source', 'video'].includes(metadata?.tag)
                  && /\.(?:mp4|m4v|mkv|webm|m3u8|mpd)$/i.test(new URL(address).pathname)) {
                observedMediaProbe.recordCandidate(address, ref, observation.response_ref, observation);
              }
              return ref;
            } });
          // The same security-interstitial attribution applies to the
          // disposable provider worker, not just the TMDB/census bridge.
          // Reuse the already sampled bounded response body; never persist it.
          const responseChallenge = challengeKind({
            body: typeof value === 'string' ? value.slice(0, 65536) : '',
            contentType: String(response.headers.get('content-type') || ''),
            server: String(response.headers.get('server') || ''),
            cfRay: String(response.headers.get('cf-ray') || ''),
            cfMitigated: String(response.headers.get('cf-mitigated') || ''),
          }) || (
            observation.http_observation?.page_signal === 'challenge_markup'
            || observation.http_observation?.page_signal === 'captcha_markup'
              ? 'generic' : ''
          );
          // Preserve the challenge classifier at the same consumed-byte
          // boundary. A response with HTTP 200 may still be a verification
          // interstitial; HTTP success alone must not qualify source/player
          // evidence in the Brain's planner.
          observation.response_challenge_kind = responseChallenge;
          const hints = quarantineChallengeVariantHints(
            extractResponseVariantHints(value, { baseUrl: response.url || rawRequestUrl }),
            responseChallenge,
          );
          observation.declared_player_candidate_count = Math.max(
            Number(observation.declared_player_candidate_count || 0),
            Number(hints.declared_player_candidate_count || 0),
          );
          observation.declared_url_player_candidate_count = Math.max(
            Number(observation.declared_url_player_candidate_count || 0),
            Number(hints.declared_url_player_candidate_count || 0),
          );
          observation.declared_indexed_player_candidate_count = Math.max(
            Number(observation.declared_indexed_player_candidate_count || 0),
            Number(hints.declared_indexed_player_candidate_count || 0),
          );
          observation.declared_player_hosts = [...new Set([
            ...(observation.declared_player_hosts || []),
            ...(hints.declared_player_hosts || []),
          ])].sort().slice(0, 32);
          observation.declared_quality_heights = [...new Set([
            ...(observation.declared_quality_heights || []),
            ...(hints.declared_quality_heights || []),
          ])].sort((a, b) => a - b).slice(0, 12);
        });
      } catch (error) {
        const failureObservation = {
          ...addressFields,
          stage: requestStage, host, method: requestMeta.method, path_pattern: requestMeta.path_pattern,
          provider_function_names: providerFunctions,
          status: null, ok: false, duration_ms: Date.now() - started, infrastructure: isInfrastructureHost(host),
          invocation: activeInvocation, settings_profile: activeSettingsProfile,
          error_code: (error?.code || error?.cause?.code)
            ? String(error.code || error.cause.code).slice(0, 120) : null,
          error: sanitizeDiagnosticText(error?.message || error, 300),
          ...routeProofRequest, response_value_hints: [], route_proof_trace: routeProofEnabled,
        };
        networkObservations.push(failureObservation);
        if (observedMediaProbe) observedMediaProbe.recordRequest(rawRequestUrl, { ...init, headers, method: requestMeta.method }, failureObservation);
        throw error;
      }
    });
  }
}


function suppressProviderLogs() {
  const noop = () => {};
  console.log = noop;
  console.info = noop;
  console.debug = noop;
  console.warn = noop;
  console.error = noop;
}

async function loadProvider(filePath) {
  const sourceText = fs.readFileSync(filePath, 'utf8');
  assertProviderSourcePolicy(sourceText);
  installModuleRestrictions();
  try {
    return require(filePath);
  } catch (requireError) {
    try {
      return await import(pathToFileURL(filePath).href + `?health=${Date.now()}`);
    } catch (importError) {
      const error = new Error(`require failed: ${requireError.message}; import failed: ${importError.message}`);
      error.cause = importError;
      throw error;
    }
  }
}

function findGetStreams(moduleValue) {
  const candidates = [moduleValue, moduleValue && moduleValue.default, moduleValue && moduleValue.module];
  for (const candidate of candidates) {
    if (candidate && typeof candidate.getStreams === 'function') return candidate.getStreams;
    if (typeof candidate === 'function') return candidate;
  }
  return null;
}

function p2pReason(stream) {
  if (!stream || typeof stream !== 'object') return null;
  const url = typeof stream.url === 'string' ? stream.url.trim().toLowerCase() : '';
  if (/^(magnet|torrent|acestream|sop):/.test(url)) return 'disallowed P2P protocol';

  const disallowedKeys = /^(infohash|info_hash|magnet|torrent|torrenturl|p2p|peer|peers)$/i;
  for (const [key, value] of Object.entries(stream)) {
    if (disallowedKeys.test(key) && value != null && String(value).trim()) {
      return `disallowed P2P field: ${key}`;
    }
  }
  const hints = stream.behaviorHints;
  if (hints && typeof hints === 'object') {
    const text = JSON.stringify(hints).toLowerCase();
    if (/infohash|magnet|torrent|p2p|peer/.test(text)) return 'disallowed P2P behavior hint';
  }
  return null;
}

function sanitizeHeaders(headers) {
  if (!headers || typeof headers !== 'object' || Array.isArray(headers)) return {};
  return Object.fromEntries(
    Object.entries(headers)
      .filter(([key, value]) => typeof key === 'string' && value != null)
      .slice(0, 30)
      .map(([key, value]) => [key, String(value).slice(0, 2000)]),
  );
}


// NUVIO_NON_MEDIA_ASSET_GUARD_V1
// A technically valid media payload is not sufficient when it is a social,
// store or decorative asset unrelated to the requested title.
function isNonMediaAssetHost(host) {
  const value = String(host || '').toLowerCase();
  const exact = new Set([
    'play-games.googleusercontent.com',
    'play-lh.googleusercontent.com',
    'video.twimg.com',
    'pbs.twimg.com',
  ]);
  return exact.has(value)
    || value.endsWith('.twimg.com')
    || (value.endsWith('.googleusercontent.com') && /^(play-games|play-lh)\./.test(value));
}

const MANAGED_IDENTITY_AUTHORITIES = Object.freeze({
  // Generic Brain source-owned page ID proof, not terminal CDN labels.
  // Published candidates pass through the audited V5 hardener, which renames
  // the V7 marker while preserving the source-page verifier itself.
  'source-owned-reader-page-tmdb-v1': Object.freeze({
    proofs: Object.freeze([
      Object.freeze({
        fix: 'NUVIO_ADAPTIVE_RUNTIME_CORE_V7:',
        marker: 'function sourceOwnedMoviePageIdentity',
      }),
      Object.freeze({
        fix: 'NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:',
        marker: 'function sourceOwnedMoviePageIdentity',
      }),
    ]),
  }),
  'tmdb-direct-route-v1': Object.freeze({
    proofs: Object.freeze([
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.GENERIC.TICKETED_ENCRYPTED.API.V1',
        marker: 'NIAKVIO_TICKETED_ENCRYPTED_API_RUNTIME_V1',
      }),
      // Vuflix verifies the requested TMDB ID through the provider metadata,
      // season and episode APIs before emitting its direct-route stream.
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.VUFLIX.RUNTIME.V1',
        marker: 'NIAKVIO_VUFLIX_RUNTIME_V1',
      }),
      // Fixed direct-route runtimes bound to the requested TMDB ID/semantic.
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.CINEGRAM.RUNTIME.V2',
        marker: 'NIAKVIO_CINEGRAM_RUNTIME_V2',
      }),
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.WATCHOTT.TMDB_IFRAME.RUNTIME.V1',
        marker: 'NIAKVIO_WATCHOTT_TMDB_IFRAME_RUNTIME_V1',
      }),
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.STIGSTREAM.RUNTIME.V1',
        marker: 'NIAKVIO_STIGSTREAM_RUNTIME_V1',
      }),
      // Cinezo player proxy runtimes bound to the requested TMDB id.
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.ARROWTV.RUNTIME.V2',
        marker: 'NIAKVIO_ARROWTV_RUNTIME_V2',
      }),
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.NEONFLIX.RUNTIME.V1',
        marker: 'NIAKVIO_NEONFLIX_RUNTIME_V1',
      }),
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.PAPADUSTREAM.API.RUNTIME.V2',
        marker: 'NIAKVIO_PAPADUSTREAM_API_RUNTIME_V2',
      }),
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.WEBFLIX.RUNTIME.V1',
        marker: 'NIAKVIO_WEBFLIX_RUNTIME_V1',
      }),
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.NAKIOS.SEARCH.RUNTIME.V2',
        marker: 'NIAKVIO_NAKIOS_SEARCH_RUNTIME_V2',
      }),
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.FLIXHQ.RUNTIME.V1',
        marker: 'NIAKVIO_FLIXHQ_RUNTIME_V1',
      }),
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.MOVIX-FR.RUNTIME.V1',
        marker: 'NIAKVIO_MOVIX_FR_RUNTIME_V1',
      }),
      // Kidraz searches the TMDB title/year through the provider catalogue and
      // rechecks the exact title/year on its detail page before playback.
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.KIDRAZ.RUNTIME.V1',
        marker: 'NIAKVIO_KIDRAZ_RUNTIME_V1',
      }),
      // CinemaBZ checks the requested TMDB metadata title/year through its
      // TMDB-id-keyed API before emitting streams from TMDB-id-keyed endpoints.
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.CINEMABZ.RUNTIME.V1',
        marker: 'NIAKVIO_CINEMABZ_RUNTIME_V1',
      }),
      // Fexini reads the MovieZ reader page keyed by the requested TMDB id
      // (plus S/E for episodic lanes) before returning the validated HLS.
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.FEXINI.RUNTIME.V3',
        marker: 'NIAKVIO_FEXINI_RUNTIME_V3',
      }),
      // Rivestream queries the provider gateway by the requested TMDB id
      // (plus S/E for episodic lanes) before returning the verified target.
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.GENERIC.RIVESTREAM.RUNTIME.V1',
        marker: 'NIAKVIO_RIVESTREAM_RUNTIME_V1',
      }),
    ]),
  }),
  'provider-source-catalogue-movie-v1': Object.freeze({
    fix: 'NIAKVIO_PROVIDER_BASE_OWNED_V3',
    marker: 'NIAKVIO_PROVIDER_API_RECIPE_SOURCE_MOVIE_V45',
  }),
  'provider-source-coordinate-v1': Object.freeze({
    proofs: Object.freeze([
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.MUGIWARASTREAM.PACKED.RUNTIME.V1',
        marker: 'NIAKVIO_MUGIWARASTREAM_PACKED_RUNTIME_V1',
      }),
      Object.freeze({
        fix: 'NIAKVIO_PROVIDER_BASE_OWNED_V3',
        marker: 'NIAKVIO_PROVIDER_EPISODE_SOURCE_IDENTITY_V36',
      }),
      // Brain family oracle: an upstream AniList title and catalogue ID are
      // not sufficient alone. The generated runtime additionally checks an
      // explicit source-media S/E path, denying mismatches and opaque paths.
      // This marker is absent from previous published Kurage bytes.
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.KURAGE.RUNTIME.V1',
        marker: 'NIAKVIO_KURAGE_SOURCE_COORDINATE_V2',
      }),
      // HTML eplister family: catalogue title and independently numbered
      // source episode/season, never a request-only S/E or generic page label.
      Object.freeze({
        fix: 'STARTFIX:PROVIDER.NEKO-SAMA.RUNTIME.V1',
        marker: 'NIAKVIO_NEKO_SOURCE_EPLISTER_COORDINATE_V4',
      }),
    ]),
  }),
  'provider-source-catalogue-id-v1': Object.freeze({
    fix: 'STARTFIX:PROVIDER.PURSTREAM.IDENTITY.V1',
    marker: 'NIAKVIO_PURSTREAM_SOURCE_TMDB_IDENTITY_V1',
  }),
});

function managedIdentityAuthorities(sourceText) {
  const text = String(sourceText || '');
  const out = new Set();
  for (const [authority, proof] of Object.entries(MANAGED_IDENTITY_AUTHORITIES)) {
    const proofs = Array.isArray(proof.proofs) ? proof.proofs : [proof];
    if (proofs.some((row) => row && text.includes(row.fix) && text.includes(row.marker))) out.add(authority);
  }
  return out;
}

function sanitizeIdentityProvenance(stream, allowedAuthorities) {
  const authority = typeof stream?.niakvioIdentityAuthority === 'string'
    ? stream.niakvioIdentityAuthority.trim()
    : '';
  if (!authority || !(allowedAuthorities instanceof Set) || !allowedAuthorities.has(authority)) return {};
  const mediaTypeRaw = String(stream?.niakvioIdentityMediaType || '').trim().toLowerCase();
  const mediaType = mediaTypeRaw === 'series' ? 'tv' : mediaTypeRaw;
  if (!['movie','tv','anime'].includes(mediaType)) return {};
  // Keep the new provider-owned movie catalogue proof after the managed
  // source-code provenance gate, but before the S/E coordinate validator.
  // Movies have no episode fields: applying the episodic guard here silently
  // discarded *all* generated movie title/year evidence in the Node witness.
  if (authority === 'provider-source-catalogue-movie-v1') {
    const sourceTitle = String(stream?.niakvioIdentitySourceTitle || '').trim();
    const sourceYear = String(stream?.niakvioIdentitySourceYear || '').trim();
    if (mediaType !== 'movie' || stream?.niakvioIdentitySourceCatalogueBound !== true
        || stream?.niakvioPresentationOnly !== true
        || !sourceTitle || sourceTitle.length > 500
        || /[\u0000-\u001f\u007f<>]/.test(sourceTitle)
        || !/^(?:19|20)\d{2}$/.test(sourceYear)) return {};
    return {
      niakvioIdentityAuthority: authority,
      niakvioIdentityMediaType: 'movie',
      niakvioIdentitySourceTitle: sourceTitle,
      niakvioIdentitySourceYear: sourceYear,
      niakvioIdentitySourceCatalogueBound: true,
      niakvioPresentationOnly: true,
    };
  }
  if (authority === 'source-owned-reader-page-tmdb-v1') {
    const tmdbId = String(stream?.niakvioIdentityTmdbId || '').trim();
    const imdbId = String(stream?.niakvioIdentityImdbId || '').trim().toLowerCase();
    if (stream?.niakvioIdentitySourcePageMatched !== true
        || stream?.niakvioPresentationOnly !== true
        || !/^[1-9]\d{0,14}$/.test(tmdbId)
        || (imdbId && !/^tt\d{7,12}$/.test(imdbId))) return {};
    if (mediaType === 'movie') {
      return {
        niakvioIdentityAuthority: authority,
        niakvioIdentityMediaType: 'movie',
        niakvioIdentityTmdbId: tmdbId,
        ...(imdbId ? { niakvioIdentityImdbId: imdbId } : {}),
        niakvioIdentitySourcePageMatched: true,
        niakvioPresentationOnly: true,
      };
    }
    const season = Number(stream?.niakvioIdentitySeason);
    const episode = Number(stream?.niakvioIdentityEpisode);
    if (!Number.isInteger(season) || season < 0 || season > 10000
        || !Number.isInteger(episode) || episode < 1 || episode > 100000) return {};
    return {
      niakvioIdentityAuthority: authority,
      niakvioIdentityMediaType: mediaType,
      niakvioIdentityTmdbId: tmdbId,
      ...(imdbId ? { niakvioIdentityImdbId: imdbId } : {}),
      niakvioIdentitySeason: season,
      niakvioIdentityEpisode: episode,
      niakvioIdentitySourcePageMatched: true,
      niakvioPresentationOnly: true,
    };
  }
  if (authority === 'provider-source-catalogue-id-v1') {
    const tmdbId = String(stream?.niakvioIdentityTmdbId || '').trim();
    if (stream?.niakvioPresentationOnly !== true || !/^[1-9]\d{0,15}$/.test(tmdbId)) return {};
    if (mediaType === 'movie') {
      return {
        niakvioIdentityAuthority: authority,
        niakvioIdentityMediaType: 'movie',
        niakvioIdentityTmdbId: tmdbId,
        niakvioPresentationOnly: true,
      };
    }
    const season = Number(stream?.niakvioIdentitySeason);
    const episode = Number(stream?.niakvioIdentityEpisode);
    if (!Number.isInteger(season) || season < 0 || season > 10000
        || !Number.isInteger(episode) || episode < 1 || episode > 100000) return {};
    return {
      niakvioIdentityAuthority: authority,
      niakvioIdentityMediaType: mediaType,
      niakvioIdentityTmdbId: tmdbId,
      niakvioIdentitySeason: season,
      niakvioIdentityEpisode: episode,
      niakvioPresentationOnly: true,
    };
  }
  const season = Number(stream?.niakvioIdentitySeason);
  const episode = Number(stream?.niakvioIdentityEpisode);
  if (!Number.isInteger(season) || season < 0 || season > 10000
      || !Number.isInteger(episode) || episode < 0 || episode > 100000) return {};
  const common = {
    niakvioIdentityAuthority: authority,
    niakvioIdentityMediaType: mediaType,
    niakvioIdentitySeason: season,
    niakvioIdentityEpisode: episode,
    niakvioPresentationOnly: stream?.niakvioPresentationOnly === true,
  };
  if (authority === 'tmdb-direct-route-v1') {
    const tmdbId = String(stream?.niakvioIdentityTmdbId || '').trim();
    if (!/^\d{1,16}$/.test(tmdbId)) return {};
    return { ...common, niakvioIdentityTmdbId: tmdbId };
  }
  if (authority === 'provider-source-coordinate-v1') {
    const sourceTitle = String(stream?.niakvioIdentitySourceTitle || '').trim();
    if (!sourceTitle || sourceTitle.length > 500 || episode < 1) return {};
    return { ...common, niakvioIdentitySourceTitle: sourceTitle };
  }
  return {};
}

function sanitizeStream(stream, allowedIdentityAuthorities = new Set()) {
  if (!stream || typeof stream !== 'object') return { stream: null, disallowed: null };
  const disallowed = p2pReason(stream);
  if (disallowed) return { stream: null, disallowed };

  const url = typeof stream.url === 'string' ? stream.url.trim() : '';
  if (!url) return { stream: null, disallowed: null };
  let streamHost = '';
  try { streamHost = new URL(url).hostname.toLowerCase(); } catch { return { stream: null, disallowed: 'invalid_stream_url' }; }
  if (isNonMediaAssetHost(streamHost)) return { stream: null, disallowed: 'non_media_asset_host' };
  return {
    disallowed: null,
    stream: {
      name: typeof stream.name === 'string' ? stream.name.slice(0, 200) : null,
      title: typeof stream.title === 'string' ? stream.title.slice(0, 500) : null,
      url,
      quality: stream.quality == null ? null : String(stream.quality).slice(0, 100),
      size: stream.size == null ? null : String(stream.size).slice(0, 100),
      language: stream.language == null ? null : String(stream.language).slice(0, 100),
      headers: sanitizeHeaders(stream.headers),
      subtitles: Array.isArray(stream.subtitles)
        ? stream.subtitles.slice(0, 30).map((subtitle) => ({
            language: subtitle && (subtitle.language || subtitle.lang || subtitle.label || subtitle.name),
            url: subtitle && (subtitle.url || subtitle.file),
            headers: sanitizeHeaders(subtitle && subtitle.headers),
          }))
        : [],
      audioTracks: Array.isArray(stream.audioTracks)
        ? stream.audioTracks.slice(0, 30).map((track) => ({
            language: track && (track.language || track.lang || track.label || track.name),
          }))
        : [],
      ...sanitizeIdentityProvenance(stream, allowedIdentityAuthorities),
    },
  };
}


function scalar(value) {
  return ['string', 'number', 'boolean'].includes(typeof value) ? value : undefined;
}

function settingsProfiles(moduleValue, sourceText, context) {
  const profiles = [{ name: 'empty', settings: {} }];
  const defaults = {};
  const alternatives = [];
  const seen = new Set();

  function visit(value, depth = 0) {
    if (!value || depth > 5 || seen.has(value)) return;
    if (typeof value === 'object' || typeof value === 'function') seen.add(value);
    if (Array.isArray(value)) {
      for (const item of value.slice(0, 100)) visit(item, depth + 1);
      return;
    }
    if (typeof value !== 'object' && typeof value !== 'function') return;
    const key = value.key || value.id || value.name || value.settingKey;
    const def = value.defaultValue ?? value.default ?? value.value;
    if (typeof key === 'string' && scalar(def) !== undefined) defaults[key] = def;
    const options = value.options || value.values || value.choices;
    if (typeof key === 'string' && Array.isArray(options)) {
      const vals = options.map((x) => scalar(x?.value ?? x?.id ?? x)).filter((x) => x !== undefined).slice(0, 6);
      if (vals.length) alternatives.push([key, vals]);
    }
    for (const prop of ['settings','settingsSchema','schema','config','configuration','preferences','fields','items','defaultSettings']) {
      if (value[prop]) visit(value[prop], depth + 1);
    }
    if (depth < 2) {
      for (const [k,v] of Object.entries(value).slice(0, 100)) {
        if (/setting|config|schema|preference/i.test(k)) visit(v, depth + 1);
      }
    }
  }
  visit(moduleValue);
  visit(moduleValue?.default);

  // Conservative fallback for minified providers: extract literal key/default pairs.
  const pairRe = /(?:key|id|name|settingKey)\s*:\s*['\"]([^'\"]{1,80})['\"][\s\S]{0,240}?(?:defaultValue|default|value)\s*:\s*(true|false|-?\d+(?:\.\d+)?|['\"][^'\"]{0,160}['\"])/g;
  let match;
  while ((match = pairRe.exec(sourceText))) {
    let val = match[2];
    if (/^['\"]/.test(val)) val = val.slice(1,-1);
    else if (val === 'true' || val === 'false') val = val === 'true';
    else val = Number(val);
    defaults[match[1]] ??= val;
  }

  const contextual = context.settings && typeof context.settings === 'object' ? context.settings : {};
  const base = { ...defaults, ...contextual };
  if (Object.keys(base).length) profiles.push({ name: 'defaults', settings: base });

  // Fixture metadata is passed through the invocation object/context, never
  // invented as provider settings. Injecting title/year as arbitrary settings
  // caused false branches and malformed requests in several bundles.

  for (const [key, vals] of alternatives.slice(0, 12)) {
    for (const val of vals.slice(0, 4)) profiles.push({ name: `option:${key}=${String(val)}`, settings: { ...base, [key]: val } });
  }
  const unique = [];
  const fingerprints = new Set();
  for (const profile of profiles.slice(0, 30)) {
    const fp = JSON.stringify(profile.settings, Object.keys(profile.settings).sort());
    if (!fingerprints.has(fp)) { fingerprints.add(fp); unique.push(profile); }
  }
  return unique;
}

function installSettingsAccessors(settings) {
  defineGlobal('__NUVIO_PROVIDER_SETTINGS__', Object.freeze({ ...settings }));
  defineGlobal('getProviderSettings', async () => ({ ...settings }));
  defineGlobal('getSettings', async () => ({ ...settings }));
  defineGlobal('providerSettings', { ...settings });
  defineGlobal('AsyncStorage', {
    async getItem(key) { const v = settings[key]; return v == null ? null : (typeof v === 'string' ? v : JSON.stringify(v)); },
    async setItem() {}, async removeItem() {}, async clear() {},
    async multiGet(keys) { return keys.map((k) => [k, settings[k] == null ? null : JSON.stringify(settings[k])]); },
  });
  for (const [key, value] of Object.entries(settings)) {
    try { globalThis.localStorage?.setItem(key, typeof value === 'string' ? value : JSON.stringify(value)); } catch {}
  }
}

// Build Core-shaped canonical TMDB metadata from the fixture's own identity.
// Empty genres/keywords arrays satisfy Core's hasTmdbMetadata() contract
// without inventing a language, genre, country or score.
function canonicalFixtureMetadata(fixture, metadata, namespace, canonicalType, inputType) {
  const supplied = metadata && typeof metadata === 'object' && !Array.isArray(metadata)
    ? { ...metadata } : {};
  const id = String(supplied.__nuvioTmdbId ?? supplied.id ?? fixture?.tmdbId ?? '').trim();
  const title = String(supplied.title || supplied.name
    || fixture?.title || fixture?.name || fixture?.label || fixture?.slug || '').trim();
  if (!id || !title) return {};
  const canonical = { ...supplied };
  canonical.id = /^\d+$/.test(id) ? Number(id) : id;
  canonical.title = title;
  canonical.name = String(supplied.name || supplied.title || title).trim();
  canonical.original_title = String(supplied.original_title || supplied.original_name || title).trim();
  canonical.original_name = String(supplied.original_name || supplied.original_title || canonical.name).trim();
  const rawYear = canonical.year ?? fixture?.year;
  const year = Number.isFinite(Number(rawYear)) ? Number(rawYear) : 0;
  if (year > 0) {
    const date = String(Math.trunc(year)).padStart(4, '0') + '-01-01';
    if (!canonical.release_date) canonical.release_date = date;
    if (!canonical.first_air_date) canonical.first_air_date = date;
    if (!canonical.year) canonical.year = Math.trunc(year);
  }
  const aliases = [];
  const aliasSources = [
    ...(Array.isArray(supplied.aliases) ? supplied.aliases : [supplied.aliases]),
    title, canonical.original_title, canonical.name, canonical.original_name,
  ];
  for (const value of aliasSources) {
    const text = String(value ?? '').trim();
    if (text && !aliases.includes(text)) aliases.push(text);
  }
  canonical.aliases = aliases;
  for (const field of ['genres', 'keywords']) {
    if (!Array.isArray(canonical[field])) canonical[field] = [];
  }
  canonical.canonicalMediaType = canonical.canonicalMediaType || canonicalType;
  canonical.nuvioInputMediaType = canonical.nuvioInputMediaType || inputType;
  canonical.__nuvioTmdbId = id;
  canonical.__nuvioTmdbNamespace = namespace;
  return canonical;
}

// TestBench fixture metadata must enter Core's own authoritative TMDB cache.
// The Core intentionally clears the provisional global media context before
// every getStreams invocation. Seeding only __nuvioMediaContext therefore
// silently loses the title and produces an empty detail slug. Each Core bundle
// keeps a closure-local media cache exposed as the same global object, so the
// entry MUST be written in place; replacing the global leaves Core stale.
// This is a test-only replay seed; never count it as network or native media
// evidence.
function seedTmdbReplayFixture(fixture, metadata, namespace) {
  const id = String(fixture?.tmdbId ?? '').trim();
  const declared = String(metadata?.__nuvioTmdbId ?? metadata?.id ?? '').trim();
  const declaredNamespace = String(metadata?.__nuvioTmdbNamespace ?? '').trim();
  const name = String(metadata?.title || metadata?.name
    || metadata?.original_title || metadata?.original_name || '').trim();
  if (!/^[1-9][0-9]*$/.test(id) || id !== declared
      || declaredNamespace !== namespace || !name) return false;
  const cache = globalThis.__nuvioTmdbMetadataCacheV1;
  if (!cache || typeof cache !== 'object') return false;
  const key = namespace + ':' + id;
  cache[key] = { state: 'ok', metadata: { ...metadata } };
  return true;
}

function providerObservationCount() {
  return networkObservations.filter((item) => !item.infrastructure).length;
}

function inferInvocationMode(getStreams) {
  let source = '';
  try { source = Function.prototype.toString.call(getStreams); } catch {}
  const compact = source.replace(/\s+/g, ' ');
  if (/^(?:async\s*)?(?:function\s*[^()]*)?\(\s*\{/.test(compact)
      || /^(?:async\s*)?\(?\s*\{[^}]*\}\s*\)?\s*=>/.test(compact)) return 'object';
  const first = compact.match(/^[^(]*\(\s*([A-Za-z_$][A-Za-z0-9_$]*)/)?.[1]
    || compact.match(/^\s*(?:async\s*)?([A-Za-z_$][A-Za-z0-9_$]*)\s*=>/)?.[1];
  if (first && new RegExp(`\\b${first}\\s*\\.\\s*(?:tmdbId|id|mediaType|type|season|episode|title)\\b`).test(compact)) {
    return 'object';
  }
  if (first) {
    const dense = compact.replace(/\s+/g, '');
    if (dense.includes(`typeof${first}==='object'`)
        || dense.includes(`typeof${first}=="object"`)
        || dense.includes(`typeof${first}=='object'`)
        || dense.includes(`typeof${first}=="object"`)
        || dense.includes(`'object'===typeof${first}`)
        || dense.includes(`"object"===typeof${first}`)) return 'object';
  }
  if (Number(getStreams.length || 0) >= 2) return 'positional';
  return 'positional';
}

function providerObservationsSince(index) {
  return networkObservations.slice(index).filter((item) => !item.infrastructure);
}

async function invokeProvider(getStreams, fixture, settings, profileName) {
  installSettingsAccessors(settings);
  const positional = [String(fixture.tmdbId), fixture.mediaType, fixture.season ?? null, fixture.episode ?? null];
  const objectArgument = {
    ...fixture,
    id: String(fixture.tmdbId),
    tmdbId: String(fixture.tmdbId),
    mediaType: fixture.mediaType,
    type: fixture.mediaType,
    category: fixture.category || fixture.mediaType,
    season: fixture.season ?? null,
    episode: fixture.episode ?? null,
    settings,
  };
  const mode = inferInvocationMode(getStreams);
  const attempts = mode === 'object'
    ? [
        { name: 'object', run: () => getStreams(objectArgument) },
        { name: 'positional_with_settings', run: () => getStreams(...positional, settings) },
      ]
    : [
        { name: 'positional_with_settings', run: () => getStreams(...positional, settings) },
        { name: 'object', run: () => getStreams(objectArgument) },
      ];
  const diagnostics = [];
  let lastEmpty = [];
  let arrayResultSeen = false;
  const errors = [];

  for (const attempt of attempts) {
    const observationStart = networkObservations.length;
    activeInvocation = attempt.name;
    activeSettingsProfile = profileName;
    try {
      const value = await attempt.run();
      const providerRows = providerObservationsSince(observationStart);
      const isArray = Array.isArray(value);
      diagnostics.push({
        name: attempt.name,
        inferred_mode: mode,
        result: isArray ? (value.length ? 'streams' : 'empty') : 'non_array',
        stream_count: isArray ? value.length : 0,
        provider_observations: providerRows.length,
        error: null,
      });
      if (isArray) {
        arrayResultSeen = true;
        lastEmpty = value;
        // A non-empty result or any provider-owned request proves the invocation
        // convention reached the provider. An empty array with ZERO provider
        // observations does not: generated Core/Bloc wrappers intentionally use
        // async function(){ native.apply(this, arguments) }, erasing the original
        // function arity/source shape used by inferInvocationMode(). In that
        // common case, try the alternate convention before concluding the
        // provider made no request.
        if (value.length > 0 || providerRows.length > 0) {
          return { value, diagnostics, arrayResultSeen };
        }
        continue;
      }
      // A provider-owned request proves the invocation convention reached the
      // provider. Do not then try an incompatible signature and pollute the log
      // with duplicate side effects.
      if (providerRows.length > 0) break;
    } catch (error) {
      const detail = structuredError(error, 'provider_invocation');
      const providerRows = providerObservationsSince(observationStart);
      diagnostics.push({
        name: attempt.name,
        inferred_mode: mode,
        result: 'error',
        stream_count: 0,
        provider_observations: providerRows.length,
        error: detail,
      });
      errors.push(detail);
      // If a prior convention already returned a valid empty array without any
      // provider request, an alternate malformed-argument probe is diagnostic
      // noise only. Remove its synthetic invalid-request observation so the
      // original empty result does not become a false runtime_error.
      if (arrayResultSeen && detail.code === 'NUVIO_INVALID_REQUEST_ARGUMENT') {
        networkObservations.splice(observationStart);
      }
      // If the request reached a provider host, the signature was actionable;
      // trying another convention can only introduce unrelated failures.
      if (providerRows.length > 0 && detail.code !== 'NUVIO_INVALID_REQUEST_ARGUMENT') break;
    } finally {
      activeInvocation = null;
      activeSettingsProfile = null;
    }
  }

  if (!arrayResultSeen && errors.length) {
    const error = new Error(errors.map((item) => item.message).filter(Boolean).join(' | ') || 'all provider invocation attempts failed');
    error.name = 'ProviderInvocationError';
    error.code = errors.some((item) => item.code === 'NUVIO_INVALID_REQUEST_ARGUMENT')
      ? 'NUVIO_INVALID_REQUEST_ARGUMENT'
      : 'NUVIO_PROVIDER_INVOCATION_FAILED';
    error.nuvioDetails = { invocation_diagnostics: diagnostics, errors };
    throw error;
  }
  return { value: lastEmpty, diagnostics, arrayResultSeen };
}

async function main() {
  const [, , providerArg, fixtureArg, contextArg] = process.argv;
  if (!providerArg || !fixtureArg) throw new Error('provider path and fixture JSON are required');

  const context = contextArg ? JSON.parse(contextArg) : {};
  // Never leave browser clearance in provider-readable argv or environment.
  try {
    if (process.argv.length > 4) {
      const scrubbed = { ...context };
      delete scrubbed.cloudflareClearance;
      process.argv[4] = JSON.stringify(scrubbed);
    }
  } catch {}
  try { delete process.env.NUVIO_CLOUDFLARE_CLEARANCE_FILE; } catch {}
  installPolyfills(context);
  suppressProviderLogs();

  const providerPath = path.resolve(providerArg);
  activeProviderPath = providerPath;
  const fixture = JSON.parse(fixtureArg);
  const inputType = String(fixture.mediaType || fixture.type || fixture.category || 'movie').trim().toLowerCase();
  const category = String(fixture.category || '').trim().toLowerCase();
  const canonicalType = category === 'anime' || inputType === 'anime'
    ? 'anime'
    : (inputType === 'movie' ? 'movie' : 'tv');
  fixture.nuvioInputMediaType = inputType;
  fixture.mediaType = canonicalType;
  fixture.type = canonicalType;
  if (canonicalType === 'anime') fixture.category = 'anime';
  const tmdbNamespace = canonicalType === 'movie' ? 'movie' : 'tv';
  let fixtureMetadata = {};
  if (context.fixtureMetadata && typeof context.fixtureMetadata === 'object') {
    const declaredNamespace = String(context.fixtureMetadata.__nuvioTmdbNamespace || tmdbNamespace).trim();
    fixtureMetadata = canonicalFixtureMetadata(
      fixture, context.fixtureMetadata, declaredNamespace, canonicalType, inputType,
    );
  }
  if (Object.keys(fixtureMetadata).length) {
    fixture.tmdbMetadata = fixtureMetadata;
    fixture.tmdbNamespace = tmdbNamespace;
    globalThis.__nuvioMediaContext = {
      tmdbId: String(fixture.tmdbId || ''),
      tmdbNamespace,
      tmdbIdentity: tmdbNamespace + ':' + String(fixture.tmdbId || ''),
      tmdbMetadata: fixtureMetadata,
      canonicalMediaType: canonicalType,
      nuvioInputMediaType: inputType,
      tmdbResolutionDegraded: false,
    };
  }
  const startedAt = Date.now();
  let loaded;
  try {
    loaded = await loadProvider(providerPath);
  } finally {
    // Match the production-like Nuvio probe: provider/Core initialization may
    // capture TMDB authority, but getStreams never sees the raw credential.
    clearVisibleTmdbCredentials();
  }
  const fixtureTmdbReplaySeeded = Object.keys(fixtureMetadata).length > 0
    && seedTmdbReplayFixture(fixture, fixtureMetadata, tmdbNamespace);
  const getStreams = findGetStreams(loaded);
  if (!getStreams) throw new Error('module does not export getStreams');

  const sourceText = fs.readFileSync(providerPath, 'utf8');
  const allowedIdentityAuthorities = managedIdentityAuthorities(sourceText);
  const profileLimit = Math.max(1, Math.min(12, Number(context.maxSettingsProfiles || 6)));
  const profiles = settingsProfiles(loaded, sourceText, context).slice(0, profileLimit);
  let value = [];
  let selectedProfile = profiles[0] || { name: 'empty', settings: {} };
  const profileResults = [];
  let successfulProfileInvocations = 0;
  const profileErrors = [];
  for (const profile of profiles) {
    try {
      const invocation = await invokeProvider(getStreams, fixture, profile.settings, profile.name);
      const candidateValue = invocation.value;
      if (invocation.arrayResultSeen) successfulProfileInvocations += 1;
      profileResults.push({
        name: profile.name,
        setting_keys: Object.keys(profile.settings),
        stream_count: Array.isArray(candidateValue) ? candidateValue.length : 0,
        invocation_diagnostics: invocation.diagnostics,
        error: null,
      });
      if (Array.isArray(candidateValue) && candidateValue.length > value.length) { value = candidateValue; selectedProfile = profile; }
      if (value.length > 0) break;
      if (context.singleProfileZeroStreamPreflight === true && invocation.arrayResultSeen) break;
    } catch (error) {
      const detail = structuredError(error, 'settings_profile');
      const invocationDiagnostics = error?.nuvioDetails?.invocation_diagnostics || [];
      profileResults.push({ name: profile.name, setting_keys: Object.keys(profile.settings), stream_count: 0, invocation_diagnostics: invocationDiagnostics, error: detail });
      profileErrors.push(detail);
    }
  }
  if (successfulProfileInvocations === 0 && profileErrors.length) {
    const error = new Error(profileErrors.map((item) => item.message).filter(Boolean).join(' | ') || 'all settings profiles failed');
    error.name = 'ProviderRuntimeError';
    error.code = profileErrors.some((item) => item.code === 'NUVIO_INVALID_REQUEST_ARGUMENT')
      ? 'NUVIO_INVALID_REQUEST_ARGUMENT'
      : 'NUVIO_ALL_SETTINGS_PROFILES_FAILED';
    error.nuvioDetails = { settings_diagnostics: profileResults, errors: profileErrors };
    throw error;
  }

  const streams = [];
  const disallowedReasons = [];
  if (Array.isArray(value)) {
    for (const item of value.slice(0, 120)) {
      const sanitized = sanitizeStream(item, allowedIdentityAuthorities);
      if (sanitized.disallowed) disallowedReasons.push(sanitized.disallowed);
      if (sanitized.stream) streams.push(sanitized.stream);
      if (streams.length >= 100) break;
    }
  }

  const providerFinishedAt = Date.now();
  await flushReaderUserAgentProbes();
  await flushObservedMediaProbe({ streamsReturned: streams.length,
    expectedDurationSeconds: Number(fixture.expectedDurationMinutes || 0) * 60 });
  emit({
    ok: true,
    duration_ms: providerFinishedAt - startedAt,
    raw_stream_count: Array.isArray(value) ? value.length : 0,
    stream_count: streams.length,
    disallowed_stream_count: disallowedReasons.length,
    disallowed_reasons: [...new Set(disallowedReasons)].slice(0, 10),
    environment_context: {
      locale: context.locale || 'en-US',
      platform: context.platform || 'android',
      browser_shims: true,
      tmdb_fixture_cache_seeded: fixtureTmdbReplaySeeded,
      settings_profiles_tested: profileResults.length,
      selected_settings_profile: selectedProfile.name,
      selected_setting_keys: Object.keys(selectedProfile.settings),
    },
    settings_diagnostics: profileResults,
    invocation_diagnostics: profileResults.flatMap((item) => item.invocation_diagnostics || []),
    runtime_errors: profileErrors,
    brain_causal_events: safeBrainCausalEvents(),
    network_observations: networkObservations.slice(0, 80),
    network_limits: context.networkLimits || null,
    // A server is accessible when it answered at the HTTP layer, even with a
    // non-2xx status. 401/403/404/429/5xx still prove DNS, TLS and the remote
    // service are reachable; only DNS/connection/timeout failures do not.
    provider_server_accessible: networkObservations.some((item) =>
      !item.infrastructure && Number.isInteger(item.status) && item.status >= 100 && item.status <= 599
    ),
    provider_server_successful_response: networkObservations.some((item) => !item.infrastructure && item.ok),
    provider_server_hosts: [...new Set(networkObservations.filter((item) => !item.infrastructure && item.host).map((item) => item.host))].sort(),
    provider_server_http_statuses: [...new Set(networkObservations.filter((item) => !item.infrastructure && Number.isInteger(item.status)).map((item) => item.status))].sort((a, b) => a - b),
    streams,
  });
}

async function runResponseWrapperSelfTest() {
  const original = new Response('ok', { status: 200, headers: { 'content-type': 'text/plain' } });
  const wrapped = wrapLimitedResponse(original, 1024, () => {});
  if (wrapped.status !== 200) throw new Error('wrapped Response status getter failed');
  if (wrapped.headers.get('content-type') !== 'text/plain') throw new Error('wrapped Response headers getter failed');
  if (await wrapped.text() !== 'ok') throw new Error('wrapped Response body reader failed');
  process.stdout.write('provider Response wrapper tests passed\n');
}

async function runFixtureFallbackSelfTest() {
  const fixture = { tmdbId: '577922', mediaType: 'movie', title: 'Tenet', year: 2020 };
  const details = syntheticTmdbResponse('https://api.themoviedb.org/3/movie/577922?api_key=test', fixture);
  const alternatives = syntheticTmdbResponse('https://api.themoviedb.org/3/movie/577922/alternative_titles?api_key=test', fixture);
  const translations = syntheticTmdbResponse('https://api.themoviedb.org/3/movie/577922/translations?api_key=test', fixture);
  if (!details || !alternatives || !translations) throw new Error('fixture fallback did not match TMDb routes');
  const detailsJson = await details.json();
  const alternativesJson = await alternatives.json();
  const translationsJson = await translations.json();
  if (detailsJson.title !== 'Tenet' || detailsJson.release_date !== '2020-01-01') throw new Error('invalid fixture details fallback');
  if (!Array.isArray(alternativesJson.titles) || alternativesJson.titles[0]?.title !== 'Tenet') throw new Error('invalid alternatives fallback');
  if (!Array.isArray(translationsJson.translations) || translationsJson.translations[0]?.data?.title !== 'Tenet') throw new Error('invalid translations fallback');
  if (syntheticTmdbResponse('https://example.com/3/movie/577922', fixture) !== null) throw new Error('fallback matched a non-TMDb host');

  const animeMovieFixture = {
    tmdbId: '635302',
    mediaType: 'movie',
    category: 'movie',
    animeMovie: true,
    title: 'Demon Slayer -Kimetsu no Yaiba- The Movie: Mugen Train',
    year: 2020,
  };
  const animeMovie = syntheticTmdbResponse(
    'https://api.themoviedb.org/3/movie/635302?api_key=test',
    animeMovieFixture,
  );
  if (!animeMovie) throw new Error('anime movie fixture fallback did not match');
  const animeMovieJson = await animeMovie.json();
  if (
    animeMovieJson.original_language !== 'ja'
    || !Array.isArray(animeMovieJson.genres)
    || !animeMovieJson.genres.some((row) => Number(row?.id) === 16)
  ) throw new Error('anime movie fixture lost semantic TMDb identity');

  process.stdout.write('provider fixture fallback tests passed\n');
}

const entry = process.argv[2] === '--self-test-fixture-fallback'
  ? runFixtureFallbackSelfTest()
  : process.argv[2] === '--self-test-response-wrapper'
    ? runResponseWrapperSelfTest()
    : main();

entry
  .catch(async (error) => {
    await flushReaderUserAgentProbes();
    emit({
      ok: false,
      error: sanitizeDiagnosticText(error && error.message ? error.message : error, 2000),
      error_details: structuredError(error, 'worker_main'),
      settings_diagnostics: error?.nuvioDetails?.settings_diagnostics || [],
      invocation_diagnostics: error?.nuvioDetails?.invocation_diagnostics || [],
      stream_count: 0,
      disallowed_stream_count: 0,
      brain_causal_events: safeBrainCausalEvents(),
    network_observations: networkObservations.slice(0, 80),
      provider_server_accessible: networkObservations.some((item) => !item.infrastructure && Number.isInteger(item.status)),
      provider_server_successful_response: networkObservations.some((item) => !item.infrastructure && item.ok),
      provider_server_hosts: [...new Set(networkObservations.filter((item) => !item.infrastructure && item.host).map((item) => item.host))].sort(),
      provider_server_http_statuses: [...new Set(networkObservations.filter((item) => !item.infrastructure && Number.isInteger(item.status)).map((item) => item.status))].sort((a, b) => a - b),
      streams: [],
    });
  })
  .finally(() => {
    setTimeout(() => process.exit(0), 10).unref();
  });
