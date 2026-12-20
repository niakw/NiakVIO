#!/usr/bin/env node
'use strict';
const assert = require('node:assert/strict');
const { challengeKind } = require('../scripts/provider_response_challenge.cjs');

assert.equal(challengeKind({
  contentType: 'text/html',
  body: '<html><head><title>CorsFlix</title></head><body><p>Our security check and captcha policy protects viewers using Cloudflare.</p></body></html>',
  server: 'cloudflare',
  cfRay: 'abc',
}), '');

assert.equal(challengeKind({
  contentType: 'text/html',
  body: '<html><head><title>Security Check</title></head><body>Please continue</body></html>',
}), 'generic');

assert.equal(challengeKind({
  contentType: 'text/html',
  body: '<html><body><form id="challenge-form" action="/cdn-cgi/challenge-platform/x"></form></body></html>',
}), 'cloudflare');

assert.equal(challengeKind({
  contentType: 'application/javascript',
  body: 'window.turnstile.render("#gate", {sitekey:"redacted"});',
}), 'cloudflare');

assert.equal(challengeKind({
  contentType: 'text/html',
  body: '<div class="g-recaptcha"></div>',
}), 'generic');

assert.equal(challengeKind({
  contentType: 'text/html',
  body: '<html><title>Normal page</title><script src="https://www.google.com/recaptcha/api.js"></script></html>',
}), 'generic');

assert.equal(challengeKind({
  contentType: 'text/html',
  body: '<html><title>Normal page</title><script src="https://www.google.com.evil.invalid/recaptcha/api.js"></script></html>',
}), '');

assert.equal(challengeKind({
  contentType: 'text/html',
  body: '<html><title>Normal page</title><script src="https://evil.invalid/?next=https://www.google.com/recaptcha/api.js"></script></html>',
}), '');

assert.equal(challengeKind({
  contentType: 'text/html',
  body: '<html><title>Security Check</title foo><body>Please continue</body></html>',
}), 'generic');

assert.equal(challengeKind({
  contentType: 'text/html',
  body: '<html><title>Normal page</title><p>checking your browser compatibility is optional</p></html>',
  cfMitigated: 'challenge',
}), 'cloudflare');

assert.equal(challengeKind({
  contentType: 'application/json',
  body: '{"message":"security check"}',
}), '');

assert.equal(challengeKind({
  contentType: 'text/html; charset=utf-8',
  body: '<html><head><title>Quick check</title></head><body>Just a quick check</body><script>var EP="?__hvtok=1"</script></html>',
}), 'generic');

assert.equal(challengeKind({
  contentType: 'text/html',
  body: '<html><head><title>Movie review</title></head><body>Just a quick check of the plot.</body></html>',
}), '');

assert.equal(challengeKind({
  contentType: 'text/html; charset=utf-8',
  body: '<html><body><form id="challenge-form"></form></body></html>',
}), 'cloudflare');

assert.equal(challengeKind({
  contentType: 'application/json; note=text/javascript',
  body: 'window.turnstile.render("#gate", {sitekey:"redacted"});',
}), '');

console.log('Provider response challenge classifier: exact MIME, prose ignored, structural/title/header gates preserved');
