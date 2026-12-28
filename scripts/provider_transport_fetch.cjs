'use strict';
// SPDX-License-Identifier: GPL-3.0-only
/*
 * Browser-like transport helpers for the disposable Node provider worker.
 *
 * Some provider front pages return an HTTP 200 "Quick check" proof-of-work
 * interstitial, then a small dv1=1 loader, then a signed /__handoff redirect
 * to the real watch page. A plain Node fetch sees only the interstitial (or
 * one loader page), so no player candidates can be observed. This module
 * resolves those transport steps with a bounded cookie jar while keeping the
 * provider-visible fetch budget as one logical request.
 */

const { createHash, randomBytes } = require('node:crypto');
const { validateUrl: defaultValidateUrl } = require('./network_guard.cjs');

const REDIRECT_STATUSES = new Set([301, 302, 303, 307, 308]);
const DEFAULTS = Object.freeze({
  maxRedirects: 5,
  maxQuickCheckAttempts: 2,
  maxTransientJumps: 4,
  maxHandoffHops: 3,
  maxTransportRequests: 24,
  maxPeekBytes: 512 * 1024,
  maxProofBits: 24,
  maxProofIterations: 4000000,
});

function extractTitleText(source) {
  const text = String(source || '');
  const low = text.toLowerCase();
  const start = low.indexOf('<title');
  if (start < 0) return '';
  const boundary = start + 6;
  if (boundary < text.length && !/[\s/>]/.test(text[boundary])) return '';
  const openEnd = text.indexOf('>', boundary);
  if (openEnd < 0) return '';
  const close = low.indexOf('</title', openEnd + 1);
  if (close < 0) return '';
  return text.slice(openEnd + 1, close).replace(/\s+/g, ' ').trim();
}

function isQuickCheckHtml(html) {
  const text = String(html || '');
  if (!text) return false;
  const title = extractTitleText(text);
  if (/^(?:just\s+a\s+)?quick\s+check$/i.test(title)) return true;
  return /__hvtok\b/i.test(text) && /quick\s+check/i.test(text.slice(0, 20000));
}

const HTML_ENTITIES = Object.freeze({
  '&amp;': '&',
  '&#38;': '&',
  '&#x26;': '&',
  '&quot;': '"',
  '&#34;': '"',
  '&#39;': "'",
  '&apos;': "'",
  '&lt;': '<',
  '&gt;': '>',
});

function decodeHtmlEntities(value) {
  // Decode exactly one HTML-entity pass: decoded '&' must stay literal data
  // and is never fed into a second entity replacement (double-unescaping).
  return String(value || '').replace(/&(?:amp|quot|lt|gt|apos|#38|#34|#39|#x26);/gi, (entity) => {
    const key = entity.toLowerCase();
    return Object.prototype.hasOwnProperty.call(HTML_ENTITIES, key) ? HTML_ENTITIES[key] : entity;
  });
}

function decodeScriptUrl(value) {
  return decodeHtmlEntities(value)
    .replace(/\\u0026/gi, '&')
    .replace(/\\u003d/gi, '=')
    .replace(/\\u002f/gi, '/')
    .replace(/\\\//g, '/');
}

function isSignedHandoffUrl(url) {
  try {
    return /\/__handoff\/?$/i.test(url.pathname)
      && Boolean(url.searchParams.get('hv'))
      && Boolean(url.searchParams.get('to'));
  } catch {
    return false;
  }
}

function extractTransientTarget(html, baseUrl) {
  const source = String(html || '');
  if (!source || source.length > 20000) return null;
  const decoded = decodeScriptUrl(source);
  let raw = null;

  const metaTag = /<meta\b[^>]*>/gi;
  let tagMatch;
  while ((tagMatch = metaTag.exec(decoded)) !== null) {
    const tag = tagMatch[0];
    if (!/http-equiv\s*=\s*["']?refresh["']?/i.test(tag)) continue;
    const content = tag.match(/content\s*=\s*(["'])([^"']*)\1/i);
    if (!content) continue;
    const urlMatch = content[2].match(/url\s*=\s*(['"]?)([^'";\s]+)\1/i);
    if (urlMatch) {
      raw = urlMatch[2];
      break;
    }
  }

  if (!raw) {
    const patterns = [
      /(?:window\.|top\.)?location\.(?:replace|assign)\(\s*(["'])([^"']+)\1\s*\)/i,
      /(?:window\.|top\.)?location\.href\s*=\s*(["'])([^"']+)\1/i,
    ];
    for (const pattern of patterns) {
      const match = decoded.match(pattern);
      if (!match) continue;
      const tail = decoded.slice(match.index + match[0].length).trimStart();
      if (tail.startsWith('+')) continue;
      raw = match[2];
      break;
    }
  }
  if (!raw) return null;
  raw = raw.trim();
  if (!raw || /['"+]/.test(raw)) return null;

  let target;
  try {
    target = new URL(raw, baseUrl);
  } catch {
    return null;
  }
  if (!['http:', 'https:'].includes(target.protocol)) return null;
  const base = new URL(baseUrl);
  if (target.origin === base.origin) return target;
  if (isSignedHandoffUrl(target)) return target;
  return null;
}

function extractDummyHandoffLink(html, baseUrl) {
  const source = String(html || '');
  if (!source || source.length > 1024 * 1024) return null;
  const decoded = decodeHtmlEntities(source);
  const anchor = /<a\b([^>]*)>/gi;
  let match;
  while ((match = anchor.exec(decoded)) !== null) {
    const attrs = match[1];
    const classMatch = attrs.match(/\bclass\s*=\s*(["'])([^"']*)\1/i);
    const hrefMatch = attrs.match(/\bhref\s*=\s*(["'])([^"']+)\1/i);
    if (!hrefMatch) continue;
    const rawHref = hrefMatch[2].trim();
    if (!rawHref || /['"+]/.test(rawHref)) continue;
    let href;
    try {
      href = new URL(rawHref, baseUrl);
    } catch {
      continue;
    }
    if (!['http:', 'https:'].includes(href.protocol)) continue;
    if (/\bdummy-v2-go\b/i.test(classMatch ? classMatch[2] : '')) return href;
    if (isSignedHandoffUrl(href)) return href;
  }
  return null;
}

function solveQuickCheckProof(seed, bits, maxIterations = DEFAULTS.maxProofIterations) {
  const value = String(seed || '');
  const numericBits = Number(bits);
  if (!value || value.length > 256 || !Number.isInteger(numericBits)
      || numericBits < 1 || numericBits > DEFAULTS.maxProofBits) return null;
  const target = 2 ** (32 - numericBits);
  const limit = Math.max(1, Number(maxIterations) || DEFAULTS.maxProofIterations);
  for (let n = 1; n <= limit; n += 1) {
    const digest = createHash('sha256').update(`${value}:${n}`).digest();
    if (digest.readUInt32BE(0) < target) return n;
  }
  return null;
}

function normalizeHost(host) {
  return String(host || '').trim().toLowerCase().replace(/^\.+|\.+$/g, '');
}

function isIpHost(host) {
  return /^\d{1,3}(?:\.\d{1,3}){3}$/.test(host) || host.includes(':');
}

function createCookieJar() {
  const cookies = new Map();

  function cookieMatchesHost(cookie, requestHost) {
    if (cookie.hostOnly) return requestHost === cookie.host;
    return requestHost === cookie.host || requestHost.endsWith(`.${cookie.host}`);
  }

  function cookieMatchesPath(cookiePath, requestPath) {
    if (!cookiePath || cookiePath === '/') return true;
    if (requestPath === cookiePath) return true;
    const prefix = cookiePath.endsWith('/') ? cookiePath : `${cookiePath}/`;
    return requestPath.startsWith(prefix);
  }

  function setCookie(cookie) {
    if (!cookie || !cookie.name) return;
    const key = `${cookie.host}|${cookie.path}|${cookie.name}`;
    if (cookie.expiresAt != null && cookie.expiresAt <= Date.now()) {
      cookies.delete(key);
      return;
    }
    if (!cookies.has(key) && cookies.size >= 128) {
      const oldest = cookies.keys().next().value;
      if (oldest !== undefined) cookies.delete(oldest);
    }
    cookies.set(key, cookie);
  }

  function parseSetCookie(raw, requestUrl) {
    const parts = String(raw || '').split(';');
    const first = parts.shift() || '';
    const equals = first.indexOf('=');
    if (equals <= 0) return null;
    const name = first.slice(0, equals).trim();
    const value = first.slice(equals + 1).trim();
    if (!name) return null;

    let domainAttr = '';
    let path = '';
    let maxAge = null;
    let expires = null;
    let secure = false;
    for (const part of parts) {
      const eq = part.indexOf('=');
      const key = (eq >= 0 ? part.slice(0, eq) : part).trim().toLowerCase();
      const val = (eq >= 0 ? part.slice(eq + 1) : '').trim();
      if (key === 'domain' && val) domainAttr = normalizeHost(val);
      else if (key === 'path' && val.startsWith('/')) path = val;
      else if (key === 'max-age') {
        const seconds = Number(val);
        if (Number.isFinite(seconds)) maxAge = seconds;
      } else if (key === 'expires') {
        const timestamp = Date.parse(val);
        if (Number.isFinite(timestamp)) expires = timestamp;
      } else if (key === 'secure') secure = true;
    }

    const requestHost = normalizeHost(requestUrl.hostname);
    let host = requestHost;
    let hostOnly = true;
    if (domainAttr) {
      const bare = normalizeHost(domainAttr);
      if (isIpHost(requestHost)) {
        if (requestHost !== bare) return null;
      } else if (requestHost === bare || requestHost.endsWith(`.${bare}`)) {
        host = bare;
        hostOnly = false;
      } else {
        return null;
      }
    }
    if (!path) {
      const pathname = requestUrl.pathname || '/';
      const cut = pathname.lastIndexOf('/');
      path = cut > 0 ? pathname.slice(0, cut) : '/';
    }
    let expiresAt = null;
    if (maxAge != null) expiresAt = Date.now() + maxAge * 1000;
    else if (expires != null) expiresAt = expires;
    return { name, value, host, hostOnly, path, expiresAt, secure };
  }

  function storeFromResponse(url, response) {
    let values = [];
    try {
      if (typeof response.headers.getSetCookie === 'function') {
        values = response.headers.getSetCookie();
      } else {
        const combined = response.headers.get('set-cookie');
        if (combined) values = [combined];
      }
    } catch {
      values = [];
    }
    for (const raw of values || []) {
      const parsed = parseSetCookie(raw, url);
      if (parsed) setCookie(parsed);
    }
  }

  function setForUrl(url, name, value) {
    const host = normalizeHost(url.hostname);
    setCookie({
      name,
      value,
      host,
      hostOnly: true,
      path: '/',
      secure: url.protocol === 'https:',
      expiresAt: Date.now() + 86400000,
    });
  }

  function headerFor(url) {
    const requestHost = normalizeHost(url.hostname);
    const requestPath = url.pathname || '/';
    const schemeSecure = url.protocol === 'https:';
    const now = Date.now();
    const matches = [];
    for (const [key, cookie] of cookies) {
      if (cookie.expiresAt != null && cookie.expiresAt <= now) {
        cookies.delete(key);
        continue;
      }
      if (!cookieMatchesHost(cookie, requestHost)) continue;
      if (!cookieMatchesPath(cookie.path, requestPath)) continue;
      if (cookie.secure && !schemeSecure) continue;
      matches.push(cookie);
    }
    matches.sort((a, b) => (b.path.length - a.path.length) || String(a.name).localeCompare(String(b.name)));
    const byName = new Map();
    for (const cookie of matches) {
      if (!byName.has(cookie.name)) byName.set(cookie.name, cookie.value);
    }
    return [...byName.entries()].map(([name, value]) => `${name}=${value}`).join('; ');
  }

  return { storeFromResponse, setForUrl, headerFor };
}

function mergeCookieHeader(existing, jarHeader) {
  if (!jarHeader) return existing || '';
  if (!existing) return jarHeader;
  const seen = new Set(String(existing).split(';').map((pair) => pair.trim().split('=')[0]).filter(Boolean));
  const extra = jarHeader.split('; ').filter((pair) => !seen.has(pair.split('=')[0]));
  return extra.length ? `${existing}; ${extra.join('; ')}` : existing;
}

function isHtmlResponse(response) {
  const mime = String(response.headers.get('content-type') || '').split(';', 1)[0].trim().toLowerCase();
  return mime === 'text/html' || mime === 'application/xhtml+xml';
}

async function peekText(response, maxBytes) {
  let clone;
  try {
    clone = response.clone();
  } catch {
    return null;
  }
  if (!clone.body) {
    try {
      const text = await clone.text();
      return Buffer.byteLength(text) > maxBytes ? null : { text };
    } catch {
      return null;
    }
  }
  const reader = clone.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      if (!value) continue;
      total += value.byteLength;
      if (total > maxBytes) {
        // Do not await cancel() on a cloned response body: undici can keep the
        // cancel promise pending while the original branch stays unread.
        reader.cancel().catch(() => {});
        return null;
      }
      chunks.push(Buffer.from(value));
    }
  } catch {
    reader.cancel().catch(() => {});
    return null;
  }
  return { text: Buffer.concat(chunks).toString('utf8') };
}

async function readBoundedText(response, maxBytes = 65536) {
  if (!response) return null;
  if (!response.body) {
    try {
      const text = await response.text();
      return Buffer.byteLength(text) > maxBytes ? null : text;
    } catch {
      return null;
    }
  }
  const reader = response.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      if (!value) continue;
      total += value.byteLength;
      if (total > maxBytes) {
        await reader.cancel().catch(() => {});
        return null;
      }
      chunks.push(Buffer.from(value));
    }
  } catch {
    await reader.cancel().catch(() => {});
    return null;
  }
  return Buffer.concat(chunks).toString('utf8');
}

async function discardResponse(response) {
  try {
    if (response && response.body) await response.body.cancel();
  } catch {
    /* best effort */
  }
}

function randomSuffix() {
  return randomBytes(8).toString('hex');
}

function createTransportFetch(nativeFetch, options = {}) {
  if (typeof nativeFetch !== 'function') throw new TypeError('nativeFetch must be a function');
  const validateUrl = typeof options.validateUrl === 'function' ? options.validateUrl : defaultValidateUrl;
  const maxRedirects = Math.max(0, Number(options.maxRedirects ?? DEFAULTS.maxRedirects));
  const maxQuickCheckAttempts = Math.max(0, Number(options.maxQuickCheckAttempts ?? DEFAULTS.maxQuickCheckAttempts));
  const maxTransientJumps = Math.max(0, Number(options.maxTransientJumps ?? DEFAULTS.maxTransientJumps));
  const maxHandoffHops = Math.max(0, Number(options.maxHandoffHops ?? DEFAULTS.maxHandoffHops));
  const maxTransportRequests = Math.max(1, Number(options.maxTransportRequests ?? DEFAULTS.maxTransportRequests));
  const maxPeekBytes = Math.max(1024, Number(options.maxPeekBytes ?? DEFAULTS.maxPeekBytes));
  const maxProofBits = Math.max(1, Number(options.maxProofBits ?? DEFAULTS.maxProofBits));
  const maxProofIterations = Math.max(1, Number(options.maxProofIterations ?? DEFAULTS.maxProofIterations));
  const jar = createCookieJar();

  return async function transportFetch(input, init = {}) {
    const baseInit = init || {};
    const isRequest = typeof Request !== 'undefined' && input instanceof Request;
    const inputUrl = isRequest ? input.url : (typeof input === 'string' ? input : input?.url || String(input));
    let currentUrl = new URL(inputUrl);
    const baseHeaders = new Headers(baseInit.headers || (isRequest ? input.headers : {}));
    let method = String(baseInit.method || (isRequest ? input.method : 'GET')).toUpperCase();
    let body = baseInit.body;
    let redirects = 0;
    let quickCheckAttempts = 0;
    let transientJumps = 0;
    let handoffHops = 0;
    let transportRequests = 0;
    let lastResponse = null;

    async function requestOnce(url, requestMethod, requestBody) {
      await validateUrl(url);
      const headers = new Headers(baseHeaders);
      const cookieHeader = mergeCookieHeader(headers.get('cookie') || '', jar.headerFor(url));
      if (cookieHeader) headers.set('cookie', cookieHeader);
      else headers.delete('cookie');
      if (requestBody === undefined) headers.delete('content-length');
      const requestInit = {
        ...baseInit,
        method: requestMethod,
        headers,
        redirect: 'manual',
      };
      if (requestBody !== undefined) requestInit.body = requestBody;
      else delete requestInit.body;
      const response = await nativeFetch(url.toString(), requestInit);
      jar.storeFromResponse(url, response);
      return response;
    }

    async function internalGet(url) {
      let target = url;
      for (let attempt = 0; attempt < 3; attempt += 1) {
        const response = await requestOnce(target, 'GET', undefined);
        if (!REDIRECT_STATUSES.has(response.status) || attempt === 2) return response;
        const location = response.headers.get('location');
        if (!location) return response;
        await discardResponse(response);
        target = new URL(location, target);
      }
      return null;
    }

    async function solveQuickCheck(challengeUrl) {
      try {
        jar.setForUrl(challengeUrl, 'hv', '1');
        jar.setForUrl(challengeUrl, 'hv2', '1');
        const endpoint = new URL(`${challengeUrl.origin}${challengeUrl.pathname}`);
        const seedUrl = new URL(endpoint.toString());
        seedUrl.searchParams.set('__hvtok', '1');
        seedUrl.searchParams.set('s', '1');
        seedUrl.searchParams.set('r', '0');
        seedUrl.searchParams.set('z', randomSuffix());
        const seedResponse = await internalGet(seedUrl);
        if (!seedResponse || !seedResponse.ok) {
          await discardResponse(seedResponse);
          return false;
        }
        const seedText = await readBoundedText(seedResponse, 65536);
        if (seedText == null) return false;
        let seedJson;
        try {
          seedJson = JSON.parse(seedText);
        } catch {
          return false;
        }
        const seed = String(seedJson?.seed || '');
        const bits = Number(seedJson?.bits || 0);
        if (seed && bits > 0) {
          if (bits > maxProofBits) return false;
          const nonce = solveQuickCheckProof(seed, bits, maxProofIterations);
          if (nonce == null) return false;
          const tokenUrl = new URL(endpoint.toString());
          tokenUrl.searchParams.set('__hvtok', '1');
          tokenUrl.searchParams.set('seed', seed);
          tokenUrl.searchParams.set('n', String(nonce));
          tokenUrl.searchParams.set('r', '0');
          tokenUrl.searchParams.set('z', randomSuffix());
          const tokenResponse = await internalGet(tokenUrl);
          if (!tokenResponse || !tokenResponse.ok) {
            await discardResponse(tokenResponse);
            return false;
          }
          const tokenText = (await readBoundedText(tokenResponse, 4096) || '').trim();
          return /^[0-9a-f]{32}/i.test(tokenText);
        }
        const fallbackUrl = new URL(endpoint.toString());
        fallbackUrl.searchParams.set('__hvtok', '1');
        fallbackUrl.searchParams.set('nc', '1');
        fallbackUrl.searchParams.set('r', randomSuffix());
        const fallbackResponse = await internalGet(fallbackUrl);
        if (!fallbackResponse || !fallbackResponse.ok) {
          await discardResponse(fallbackResponse);
          return false;
        }
        const fallbackText = (await readBoundedText(fallbackResponse, 4096) || '').trim();
        return /^[0-9a-f]{32}/i.test(fallbackText);
      } catch {
        return false;
      }
    }

    while (true) {
      if (transportRequests >= maxTransportRequests) return lastResponse;
      transportRequests += 1;
      const response = await requestOnce(currentUrl, method, body);
      lastResponse = response;

      if (REDIRECT_STATUSES.has(response.status)) {
        const location = response.headers.get('location');
        if (!location) return response;
        if (redirects >= maxRedirects) {
          await discardResponse(response);
          throw new Error(`redirect limit exceeded (${maxRedirects})`);
        }
        redirects += 1;
        const nextUrl = new URL(location, currentUrl);
        if (response.status === 303 || ((response.status === 301 || response.status === 302) && method === 'POST')) {
          method = 'GET';
          body = undefined;
        }
        await discardResponse(response);
        currentUrl = nextUrl;
        continue;
      }

      if (method !== 'GET' || response.status !== 200 || !isHtmlResponse(response)) return response;
      const peek = await peekText(response, maxPeekBytes);
      if (!peek) return response;
      const html = peek.text;

      if (isQuickCheckHtml(html)) {
        if (quickCheckAttempts >= maxQuickCheckAttempts || transportRequests >= maxTransportRequests) return response;
        quickCheckAttempts += 1;
        const solved = await solveQuickCheck(currentUrl);
        if (!solved) return response;
        await discardResponse(response);
        method = 'GET';
        body = undefined;
        continue;
      }

      if (transientJumps < maxTransientJumps && transportRequests < maxTransportRequests) {
        const target = extractTransientTarget(html, currentUrl);
        if (target) {
          transientJumps += 1;
          await discardResponse(response);
          currentUrl = target;
          method = 'GET';
          body = undefined;
          continue;
        }
      }

      if (handoffHops < maxHandoffHops && transportRequests < maxTransportRequests) {
        const link = extractDummyHandoffLink(html, currentUrl);
        if (link) {
          handoffHops += 1;
          await discardResponse(response);
          currentUrl = link;
          method = 'GET';
          body = undefined;
          continue;
        }
      }

      return response;
    }
  };
}

module.exports = {
  createTransportFetch,
  extractDummyHandoffLink,
  extractTransientTarget,
  isQuickCheckHtml,
  isSignedHandoffUrl,
  solveQuickCheckProof,
};
