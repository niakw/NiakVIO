'use strict';

const SENSITIVE_QUERY_KEY = /api[_-]?key|token|auth|authorization|signature|sig|secret|password|cookie|session|nonce/i;
const CREDENTIAL_SHAPES = [
  /\bsk-[A-Za-z0-9_-]{20,}\b/g,
  /\bgh[pousr]_[A-Za-z0-9]{20,}\b/g,
  /\bgithub_pat_[A-Za-z0-9_]{30,}\b/g,
  /\btskey-[A-Za-z0-9_-]{20,}\b/g,
];
const MEDIA_CONTENT = /(?:mpegurl|dash\+xml|video\/|audio\/|application\/octet-stream)/i;
const MEDIA_PATH = /(?:\.m3u8|\.mpd|\.m4s|\.ts|\.mp4|\.mkv|\.webm)(?:$|[?#])/i;

function redactCredentialShaped(value) {
  let text = String(value ?? '');
  for (const pattern of CREDENTIAL_SHAPES) {
    pattern.lastIndex = 0;
    text = text.replace(pattern, '<redacted>');
  }
  return text;
}

function opaqueMediaSegment(value) {
  let decoded = String(value || '');
  try { decoded = decodeURIComponent(decoded); } catch {}
  if (decoded.length < 24) return false;
  if (/^(?:master|index|playlist|manifest|chunk|segment)[._-]/i.test(decoded)) return false;
  return /^[A-Za-z0-9._~+\-_=]+$/.test(decoded);
}

function safeDiagnosticUrl(raw, options = {}) {
  const maxLength = Math.max(64, Math.min(4096, Number(options.maxLength || 700)));
  const contentType = String(options.contentType || '');
  const original = redactCredentialShaped(raw);
  try {
    const url = new URL(original);
    if (url.username) url.username = '<redacted>';
    if (url.password) url.password = '<redacted>';

    try {
      const decodedPath = decodeURIComponent(url.pathname);
      const credentialSafePath = redactCredentialShaped(decodedPath);
      if (credentialSafePath !== decodedPath) url.pathname = credentialSafePath;
    } catch {}

    const inlineLink = /\/api\/lien\.php$/i.test(url.pathname);
    const media = MEDIA_CONTENT.test(contentType) || MEDIA_PATH.test(url.pathname);
    if (media) {
      const parts = url.pathname.split('/').map((part) => opaqueMediaSegment(part) ? '<redacted>' : part);
      url.pathname = parts.join('/');
    }

    const params = new URLSearchParams();
    for (const [name, value] of url.searchParams.entries()) {
      let safeValue = redactCredentialShaped(value);
      if (SENSITIVE_QUERY_KEY.test(name) || media || (inlineLink && /^(?:j|l)$/i.test(name))) safeValue = '<redacted>';
      params.append(name, safeValue);
    }
    const query = params.toString();
    url.search = query ? '?' + query : '';
    return redactCredentialShaped(url.toString());
  } catch {
    let safe = original;
    if (MEDIA_CONTENT.test(contentType) || MEDIA_PATH.test(safe)) {
      safe = safe.replace(/([?&][^=&#\s]+)=([^&#\s]+)/g, '$1=<redacted>');
    }
    return redactCredentialShaped(safe).slice(0, maxLength);
  }
}

module.exports = { safeDiagnosticUrl, redactCredentialShaped };
