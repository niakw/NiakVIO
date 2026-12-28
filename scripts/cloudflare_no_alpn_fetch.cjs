'use strict';
// Shared Cloudflare no-ALPN fetch for cleared Node probes.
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

module.exports = { createCloudflareNoAlpnFetch };
