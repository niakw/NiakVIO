#!/usr/bin/env node
'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createHash } = require('node:crypto');
const {
  createTransportFetch,
  extractDummyHandoffLink,
  extractTransientTarget,
  isQuickCheckHtml,
  solveQuickCheckProof,
} = require('../scripts/provider_transport_fetch.cjs');

const ROOT = path.resolve(__dirname, '..');
const SEED = 'a1b2c3d4e5f60718293a4b5c';
const BITS = 8;
const TARGET = 2 ** (32 - BITS);

function makeResponse(url, status, body = '', options = {}) {
  const headers = new Headers();
  headers.set('content-type', options.type || 'text/html; charset=utf-8');
  for (const [name, value] of Object.entries(options.headers || {})) headers.set(name, value);
  for (const cookie of options.cookies || []) headers.append('set-cookie', cookie);
  const response = status === 204 || status === 304
    ? new Response(null, { status, headers })
    : new Response(body, { status, headers });
  Object.defineProperty(response, 'url', { value: url });
  return response;
}

function requestInfo(rawUrl, options) {
  const url = new URL(rawUrl);
  const headers = new Headers(options.headers || {});
  return {
    url: url.toString(),
    host: url.hostname,
    path: url.pathname,
    search: url.search,
    method: String(options.method || 'GET').toUpperCase(),
    cookie: headers.get('cookie') || '',
    userAgent: headers.get('user-agent') || '',
    redirect: options.redirect,
    rawUrl,
  };
}

const quickHtml = '<!doctype html><html><head><title>Quick check</title></head><body>'
  + '<script>var __hvtok=1,hv2=1,EP=location.pathname+"?__hvtok=1";</script>'
  + '<button id="b">Continue</button>' + ' '.repeat(1200) + '</body></html>';
const loaderHtml = (target) => '<!doctype html><html><head>'
  + `<meta http-equiv="refresh" content="0;url=${target.replace(/&/g, '&amp;')}">`
  + '<title>loader.example</title></head><body>Loading…</body></html>';

const tests = [];

async function test(name, fn) {
  tests.push({ name, fn });
}

function verifyNonce(rawUrl) {
  const url = new URL(rawUrl);
  const nonce = Number(url.searchParams.get('n'));
  const digest = createHash('sha256').update(`${SEED}:${nonce}`).digest();
  return digest.readUInt32BE(0) < TARGET;
}

test('proof helper finds a valid nonce for the Quick check seed', () => {
  const nonce = solveQuickCheckProof(SEED, BITS);
  assert.equal(typeof nonce, 'number');
  assert.ok(nonce >= 1);
  assert.ok(createHash('sha256').update(`${SEED}:${nonce}`).digest().readUInt32BE(0) < TARGET);
  assert.equal(solveQuickCheckProof(SEED, 30), null);
});

test('extractors handle entity-escaped meta refresh, signed handoff and dummy link', () => {
  assert.equal(isQuickCheckHtml('<title>Quick check</title>'), true);
  assert.equal(isQuickCheckHtml('<title>Watch Movie</title>'), false);
  const meta = extractTransientTarget(
    '<meta content="0; url=/watch/movie/1?streaming=true&amp;dv1=1" http-equiv="refresh">',
    'https://provider.example/watch/movie/1',
  );
  assert.equal(meta.href, 'https://provider.example/watch/movie/1?streaming=true&dv1=1');
  const handoff = extractTransientTarget(
    '<script>window.location.replace("https://flix.example/__handoff?hv=signed\\u0026to=%2Fwatch%2Fmovie%2F1")</script>',
    'https://provider.example/home-v1?to=%2Fwatch%2Fmovie%2F1',
  );
  assert.equal(handoff.href, 'https://flix.example/__handoff?hv=signed&to=%2Fwatch%2Fmovie%2F1');
  assert.equal(extractTransientTarget(
    '<script>location.replace("https://other.example/next")</script>',
    'https://provider.example/home',
  ), null);
  assert.equal(extractTransientTarget(
    '<script>location.href="/home-v1?to="+encodeURIComponent(h)</script>',
    'https://provider.example/movie/157336',
  ), null);
  const link = extractDummyHandoffLink(
    '<a rel="nofollow" class="btn btn-primary dummy-v2-go" href="/home-v1?to=%2Fwatch%2Fmovie%2F1">Go</a>',
    'https://provider.example/watch/movie/1',
  );
  assert.equal(link.href, 'https://provider.example/home-v1?to=%2Fwatch%2Fmovie%2F1');
});

test('67movies transport solves Quick check, follows dv1, dummy handoff and signed redirect', async () => {
  const calls = [];
  const finalHtml = '<!doctype html><html><body><iframe id="playerFrame" srcdoc="fixture"></iframe>'
    + '<script>var SRV_MAP={"keepfast":"https://keepfast.example/embed/movie/157336"};</script></body></html>';
  const watchHtml = '<!doctype html><html><body><a rel="nofollow" class="btn btn-primary dummy-v2-go" '
    + 'href="/home-v1?to=%2Fwatch%2Fmovie%2F157336%3Fstreaming%3Dtrue%26dv1%3D1">Continue</a></body></html>';
  const homeHtml = '<!doctype html><html><head><title>67Movies → flix.example</title></head><body>'
    + '<script>window.location.replace("https://flix.example/__handoff?hv=signed-token\\u0026to=%2Fwatch%2Fmovie%2F157336%3Fstreaming%3Dtrue%26dv1%3D1");</script>'
    + '</body></html>';

  const backend = async (rawUrl, options) => {
    const info = requestInfo(rawUrl, options);
    calls.push(info);
    assert.equal(info.method, 'GET');
    assert.equal(info.redirect, 'manual');
    assert.equal(info.userAgent, 'TestUA/1.0');
    if (info.host === '67movies.example') {
      if (info.path === '/watch/movie/157336') {
        if (info.search.includes('__hvtok=1') && info.search.includes('&s=1')) {
          assert.match(info.cookie, /(?:^|; )hv=1(?:;|$)/);
          assert.match(info.cookie, /(?:^|; )hv2=1(?:;|$)/);
          return makeResponse(info.url, 200, JSON.stringify({ seed: SEED, bits: BITS, c: 'dc' }), {
            type: 'application/json',
            cookies: ['hvs=provider-cookie; Path=/; Max-Age=1800; HttpOnly; Secure'],
          });
        }
        if (info.search.includes('__hvtok=1') && info.search.includes('seed=')) {
          assert.match(info.cookie, /(?:^|; )hvs=provider-cookie(?:;|$)/);
          assert.equal(verifyNonce(info.url), true, `bad nonce in ${info.url}`);
          return makeResponse(info.url, 200, 'b'.repeat(32), {
            type: 'text/plain',
            cookies: ['hv3=providertoken; Path=/; Max-Age=86400; HttpOnly; Secure', 'hv2=1; Path=/; Max-Age=86400; SameSite=Lax; Secure'],
          });
        }
        if (!/hv3=providertoken/.test(info.cookie)) return makeResponse(info.url, 200, quickHtml);
        if (info.search.includes('dv1=1')) return makeResponse(info.url, 200, watchHtml);
        return makeResponse(info.url, 200, loaderHtml('/watch/movie/157336?streaming=true&dv1=1'));
      }
      if (info.path === '/home-v1') {
        assert.equal(new URL(info.url).searchParams.get('to'), '/watch/movie/157336?streaming=true&dv1=1');
        return makeResponse(info.url, 200, homeHtml);
      }
    }
    if (info.host === 'flix.example') {
      if (info.path === '/__handoff') {
        assert.equal(info.cookie.includes('providertoken'), false);
        assert.equal(info.cookie.includes('provider-cookie'), false);
        const params = new URL(info.url).searchParams;
        assert.equal(params.get('hv'), 'signed-token');
        assert.equal(params.get('to'), '/watch/movie/157336?streaming=true&dv1=1');
        return makeResponse(info.url, 302, '', {
          headers: { location: '/watch/movie/157336?streaming=true&dv1=1' },
          cookies: ['hv3=finalflix; Path=/; HttpOnly; Secure', 'hv2=1; Path=/; SameSite=Lax'],
        });
      }
      if (info.path === '/watch/movie/157336') {
        assert.match(info.cookie, /(?:^|; )hv3=finalflix(?:;|$)/);
        return makeResponse(info.url, 200, finalHtml);
      }
    }
    throw new Error(`unexpected request ${info.url}`);
  };

  const transport = createTransportFetch(backend, { validateUrl: async () => {} });
  const first = await transport('https://67movies.example/watch/movie/157336?streaming=true', {
    headers: { 'User-Agent': 'TestUA/1.0', 'Accept-Language': 'en-US,en' },
  });
  assert.equal(first.status, 200);
  assert.equal(first.url, 'https://flix.example/watch/movie/157336?streaming=true&dv1=1');
  const body = await first.text();
  assert.match(body, /SRV_MAP/);
  assert.match(body, /keepfast\.example\/embed\/movie\/157336/);

  const urls = calls.map((row) => row.url);
  assert.ok(urls.some((url) => url.includes('__hvtok=1&s=1')), urls);
  assert.ok(urls.some((url) => url.includes('__hvtok=1&seed=')), urls);
  assert.ok(urls.some((url) => url.includes('dv1=1')), urls);
  assert.ok(urls.some((url) => url.includes('/home-v1?to=')), urls);
  assert.ok(urls.some((url) => url.startsWith('https://flix.example/__handoff?hv=signed-token&to=')), urls);
  assert.equal(calls[0].cookie, '');
  const flixWatchCalls = calls.filter((row) => row.host === 'flix.example' && row.path === '/watch/movie/157336');
  assert.equal(flixWatchCalls.length, 1);
  assert.match(flixWatchCalls[0].cookie, /hv3=finalflix/);
});

test('shuttletv transport resolves signed handoff to the flixgo7 watch page', async () => {
  const calls = [];
  const finalHtml = '<!doctype html><html><body><script>var SRV_MAP={"keepfast":"https://keepfast.example/embed/movie/157336"};</script></body></html>';
  const watchHtml = '<!doctype html><html><body><a class="dummy-v2-go" href="/home-v1?to=%2Fwatch%2Fmovie%2F157336%3Fstreaming%3Dtrue%26dv1%3D1">Continue</a></body></html>';
  const homeHtml = '<!doctype html><html><head><title>Shuttletv → flixgo7.example</title></head><body>'
    + '<script>window.location.replace("https://flixgo7.example/__handoff?hv=st-signed\\u0026to=%2Fwatch%2Fmovie%2F157336%3Fstreaming%3Dtrue");</script>'
    + '</body></html>';
  const backend = async (rawUrl, options) => {
    const info = requestInfo(rawUrl, options);
    calls.push(info);
    if (info.host === 'shuttletv.example' && info.path === '/watch/movie/157336') {
      if (info.search.includes('__hvtok=1') && info.search.includes('&s=1')) {
        return makeResponse(info.url, 200, JSON.stringify({ seed: SEED, bits: BITS, c: 'dc' }), {
          type: 'application/json',
          cookies: ['hvs=st-cookie; Path=/; HttpOnly; Secure'],
        });
      }
      if (info.search.includes('__hvtok=1') && info.search.includes('seed=')) {
        assert.equal(verifyNonce(info.url), true);
        return makeResponse(info.url, 200, 'd'.repeat(32), {
          type: 'text/plain',
          cookies: ['hv3=sttoken; Path=/; HttpOnly; Secure'],
        });
      }
      if (!/hv3=sttoken/.test(info.cookie)) return makeResponse(info.url, 200, quickHtml);
      if (info.search.includes('dv1=1')) return makeResponse(info.url, 200, watchHtml);
      return makeResponse(info.url, 200, loaderHtml('/watch/movie/157336?streaming=true&dv1=1'));
    }
    if (info.host === 'shuttletv.example' && info.path === '/home-v1') {
      return makeResponse(info.url, 200, homeHtml);
    }
    if (info.host === 'flixgo7.example' && info.path === '/__handoff') {
      assert.equal(info.cookie.includes('sttoken'), false);
      return makeResponse(info.url, 302, '', {
        headers: { location: '/watch/movie/157336?streaming=true' },
        cookies: ['hv3=go7final; Path=/; HttpOnly; Secure'],
      });
    }
    if (info.host === 'flixgo7.example' && info.path === '/watch/movie/157336') {
      assert.match(info.cookie, /hv3=go7final/);
      return makeResponse(info.url, 200, finalHtml);
    }
    throw new Error(`unexpected request ${info.url}`);
  };
  const transport = createTransportFetch(backend, { validateUrl: async () => {} });
  const response = await transport('https://shuttletv.example/watch/movie/157336?streaming=true');
  assert.equal(response.status, 200);
  assert.equal(response.url, 'https://flixgo7.example/watch/movie/157336?streaming=true');
  assert.match(await response.text(), /SRV_MAP/);
  assert.ok(calls.some((row) => row.url.startsWith('https://flixgo7.example/__handoff?hv=st-signed&to=')));
});

test('primewire transport keeps challenge cookies across detail then watch handoff', async () => {
  const calls = [];
  const detailHtml = '<!doctype html><html><body><a href="/watch/movie/157336" class="btn btn-primary">Watch</a>'
    + '<script>document.addEventListener("click",function(e){var a=e.target.closest("a[href]");if(!a)return;var h=a.getAttribute("href")||"";if(h.indexOf("/watch/")!==0)return;location.href="/home-v1?to="+encodeURIComponent(h);},true);</script>'
    + '</body></html>';
  const watchHtml = '<!doctype html><html><body><a rel="nofollow" class="btn btn-primary dummy-v2-go" '
    + 'href="/home-v1?to=%2Fwatch%2Fmovie%2F157336">Continue</a></body></html>';
  const homeHtml = '<!doctype html><html><head><title>Primewire → flixat9.example</title></head><body>'
    + '<script>window.location.replace("https://flixat9.example/__handoff?hv=at9-signed\\u0026to=%2Fwatch%2Fmovie%2F157336");</script>'
    + '</body></html>';
  const finalHtml = '<!doctype html><html><body><script>var SRV_MAP={"vip":"https://embed.example/e/movie/157336"};</script></body></html>';

  const backend = async (rawUrl, options) => {
    const info = requestInfo(rawUrl, options);
    calls.push(info);
    if (info.host === 'primewire.example') {
      if (info.path === '/movie/157336' || info.path === '/watch/movie/157336') {
        if (info.search.includes('__hvtok=1') && info.search.includes('&s=1')) {
          return makeResponse(info.url, 200, JSON.stringify({ seed: SEED, bits: BITS, c: 'dc' }), {
            type: 'application/json',
            cookies: ['hvs=prime-cookie; Path=/; HttpOnly; Secure'],
          });
        }
        if (info.search.includes('__hvtok=1') && info.search.includes('seed=')) {
          assert.equal(verifyNonce(info.url), true);
          return makeResponse(info.url, 200, 'c'.repeat(32), {
            type: 'text/plain',
            cookies: ['hv3=primetoken; Path=/; HttpOnly; Secure'],
          });
        }
        if (!/hv3=primetoken/.test(info.cookie)) return makeResponse(info.url, 200, quickHtml);
        if (info.path === '/movie/157336') {
          if (info.search.includes('dv1=1')) return makeResponse(info.url, 200, detailHtml);
          return makeResponse(info.url, 200, loaderHtml('/movie/157336?dv1=1'));
        }
        if (info.search.includes('dv1=1')) return makeResponse(info.url, 200, watchHtml);
        return makeResponse(info.url, 200, loaderHtml('/watch/movie/157336?dv1=1'));
      }
      if (info.path === '/home-v1') return makeResponse(info.url, 200, homeHtml);
    }
    if (info.host === 'flixat9.example') {
      if (info.path === '/__handoff') {
        assert.equal(info.cookie, '');
        return makeResponse(info.url, 302, '', {
          headers: { location: '/watch/movie/157336' },
          cookies: ['hv3=at9final; Path=/; HttpOnly; Secure', 'hv2=1; Path=/; SameSite=Lax'],
        });
      }
      if (info.path === '/watch/movie/157336') {
        assert.match(info.cookie, /hv3=at9final/);
        return makeResponse(info.url, 200, finalHtml);
      }
    }
    throw new Error(`unexpected request ${info.url}`);
  };

  const transport = createTransportFetch(backend, { validateUrl: async () => {} });
  const detail = await transport('https://primewire.example/movie/157336');
  assert.equal(detail.status, 200);
  assert.equal(detail.url, 'https://primewire.example/movie/157336?dv1=1');
  assert.match(await detail.text(), /href="\/watch\/movie\/157336"/);
  assert.equal(calls.some((row) => row.host === 'flixat9.example'), false);
  assert.equal(calls.some((row) => row.path === '/home-v1'), false);

  const watch = await transport('https://primewire.example/watch/movie/157336');
  assert.equal(watch.status, 200);
  assert.equal(watch.url, 'https://flixat9.example/watch/movie/157336');
  assert.match(await watch.text(), /SRV_MAP/);
  const watchChallengeSeedCalls = calls.filter((row) => row.host === 'primewire.example' && row.path === '/watch/movie/157336'
    && row.search.includes('__hvtok=1') && row.search.includes('&s=1'));
  assert.equal(watchChallengeSeedCalls.length, 0);
  const finalWatch = calls.find((row) => row.host === 'flixat9.example' && row.path === '/watch/movie/157336');
  assert.match(finalWatch.cookie, /hv3=at9final/);
  assert.equal(finalWatch.userAgent, '');
});

test('high proof bits fail closed and return the original challenge page', async () => {
  let callCount = 0;
  const backend = async (rawUrl, options) => {
    callCount += 1;
    const info = requestInfo(rawUrl, options);
    if (info.search.includes('__hvtok=1') && info.search.includes('&s=1')) {
      return makeResponse(info.url, 200, JSON.stringify({ seed: SEED, bits: 30, c: 'dc' }), { type: 'application/json' });
    }
    return makeResponse(info.url, 200, quickHtml);
  };
  const transport = createTransportFetch(backend, { validateUrl: async () => {} });
  const response = await transport('https://slow.example/watch/movie/1');
  assert.equal(response.status, 200);
  assert.equal(response.url, 'https://slow.example/watch/movie/1');
  assert.match(await response.text(), /Quick check/);
  assert.equal(callCount, 2);
});

test('provider worker routes fetch through the transport resolver', () => {
  const worker = fs.readFileSync(path.join(ROOT, 'scripts', 'provider_worker.cjs'), 'utf8');
  assert.match(worker, /const \{ createTransportFetch \} = require\('\.\/provider_transport_fetch\.cjs'\);/);
  assert.match(worker, /const transportFetch = createTransportFetch\(nativeFetch/);
  assert.match(worker, /response = await transportFetch\(input, \{ \.\.\.init, headers \}\);/);
});

(async () => {
  for (const { name, fn } of tests) {
    await fn();
    console.log(`ok - ${name}`);
  }
  console.log('provider transport fetch tests passed');
})().catch((error) => {
  console.error(error);
  process.exit(1);
});
