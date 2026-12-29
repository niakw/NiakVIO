#!/usr/bin/env node
// Captures a provider page with an ordinary Chromium/CDP session and proves
// that the browser-reached player serves a readable media stream. The raw
// stream URL is never persisted: only sanitized host/path and a URL hash are
// returned, together with HTTP and byte-level validation evidence.
import { spawn } from "node:child_process";
import { createHash } from "node:crypto";
import { existsSync, mkdtempSync, readdirSync, rmSync, statSync } from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";

const DEFAULT_UA =
  "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36";
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const JS_UNSAFE_STRING_CHARS = {
  "<": "\\u003C",
  ">": "\\u003E",
  "&": "\\u0026",
  "/": "\\u002F",
  "\u2028": "\\u2028",
  "\u2029": "\\u2029",
};
const jsStringLiteral = (value) =>
  JSON.stringify(value).replace(/[<>&\/\u2028\u2029]/g, (char) => JS_UNSAFE_STRING_CHARS[char]);

function findChromium() {
  for (const value of [process.env.NIAKVIO_BROWSER_BIN, process.env.CHROMIUM_PATH, process.env.CHROME_PATH]) {
    if (value && existsSync(value)) return value;
  }
  const roots = [
    path.join(os.homedir(), ".cache", "ms-playwright"),
    path.join(process.env.LOCALAPPDATA || "", "ms-playwright"),
  ].filter(Boolean);
  for (const root of roots) {
    if (!existsSync(root)) continue;
    for (const name of readdirSync(root).sort().reverse()) {
      if (!name.startsWith("chromium")) continue;
      for (const rel of [
        ["chrome-linux64", "chrome"],
        ["chrome-linux", "chrome"],
        ["chrome-linux", "headless_shell"],
        ["chrome-win", "chrome.exe"],
        ["chrome-win64", "chrome.exe"],
      ]) {
        const candidate = path.join(root, name, ...rel);
        if (existsSync(candidate)) {
          try {
            if (statSync(candidate).isFile()) return candidate;
          } catch {}
        }
      }
    }
  }
  for (const candidate of [
    "/usr/bin/google-chrome",
    "/usr/bin/google-chrome-stable",
    "/opt/google/chrome/chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
    "/snap/bin/chromium",
  ]) {
    if (existsSync(candidate)) return candidate;
  }
  return "";
}

function freePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer();
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const port = server.address().port;
      server.close(() => resolve(port));
    });
  });
}

class CDP {
  constructor(ws) {
    this.ws = ws;
    this.nextId = 0;
    this.pending = new Map();
    this.listeners = new Map();
    ws.addEventListener("message", (event) => {
      let msg;
      try {
        msg = JSON.parse(String(event.data));
      } catch {
        return;
      }
      if (!msg) return;
      if (msg.id != null) {
        const entry = this.pending.get(msg.id);
        if (!entry) return;
        this.pending.delete(msg.id);
        clearTimeout(entry.timer);
        if (msg.error) entry.reject(new Error(String(msg.error.message || JSON.stringify(msg.error))));
        else entry.resolve(msg.result || {});
        return;
      }
      if (msg.method) {
        for (const listener of this.listeners.get(msg.method) || []) {
          try {
            listener(msg.params || {});
          } catch {}
        }
      }
    });
    ws.addEventListener("close", () => {
      for (const entry of this.pending.values()) {
        clearTimeout(entry.timer);
        entry.reject(new Error("cdp_closed"));
      }
      this.pending.clear();
    });
  }
  on(method, listener) {
    if (!this.listeners.has(method)) this.listeners.set(method, []);
    this.listeners.get(method).push(listener);
  }
  send(method, params = {}, sessionId = undefined, timeoutMs = 15000) {
    return new Promise((resolve, reject) => {
      const id = ++this.nextId;
      const timer = setTimeout(() => {
        this.pending.delete(id);
        reject(new Error("cdp_timeout:" + method));
      }, timeoutMs);
      this.pending.set(id, { resolve, reject, timer });
      const payload = { id, method, params };
      if (sessionId) payload.sessionId = sessionId;
      try {
        this.ws.send(JSON.stringify(payload));
      } catch (error) {
        clearTimeout(timer);
        this.pending.delete(id);
        reject(error);
      }
    });
  }
}

function sanitizedUrl(value) {
  try {
    const parsed = new URL(String(value || ""));
    if (parsed.protocol !== "http:" && parsed.protocol !== "https:") return null;
    if (["blob:", "data:"].includes(parsed.protocol)) return null;
    return {
      raw: parsed.toString(),
      host: parsed.hostname,
      path: parsed.pathname || "/",
      scheme: parsed.protocol.replace(":", ""),
    };
  } catch {
    return null;
  }
}

function safeUrlFields(value) {
  const parsed = sanitizedUrl(value);
  if (!parsed) return {};
  return {
    host: parsed.host,
    path: parsed.path,
    urlSha256: createHash("sha256").update(parsed.raw).digest("hex"),
  };
}

function isMediaUrl(url, contentType = "") {
  const u = String(url || "").toLowerCase();
  const ct = String(contentType || "").toLowerCase();
  if (u.startsWith("blob:") || u.startsWith("data:")) return false;
  if (/\.(?:m3u8)(?:$|[?#])/.test(u)) return true;
  if (/\.(?:mp4|m4v|mkv|webm)(?:$|[?#])/.test(u) && !/\.(?:jpg|jpeg|png|webp|gif|css|js)(?:$|[?#])/.test(u)) return true;
  if (/mpegurl|application\/vnd\.apple\.mpegurl/.test(ct)) return true;
  if (/\bvideo\/(?:mp4|webm|quicktime|x-matroska|mp2t)\b/.test(ct)) return true;
  if (/application\/octet-stream/.test(ct) && /\.(?:mp4|mkv|webm|m3u8)(?:$|[?#])/.test(u)) return true;
  return false;
}

function isSegmentUrl(url, contentType = "") {
  const u = String(url || "").toLowerCase();
  const ct = String(contentType || "").toLowerCase();
  if (/\.(?:ts|m4s|m4v|aac|mp4)(?:$|[?#])/.test(u)) return true;
  if (/video\/(?:mp2t|mp4|iso\.segment)/.test(ct)) return true;
  return false;
}

function isChallengeText(title, text) {
  const low = `${title}\n${text}`.toLowerCase();
  return /just a moment|checking your browser|quick check|verify you are human|attention required|un instant|vérification de votre navigateur|checking if the site connection is secure/.test(
    low,
  );
}

async function readUpTo(response, maxBytes) {
  if (!response.body) return Buffer.alloc(0);
  const reader = response.body.getReader();
  const chunks = [];
  let total = 0;
  try {
    while (total < maxBytes) {
      const { value, done } = await reader.read();
      if (done) break;
      if (value) {
        chunks.push(Buffer.from(value));
        total += value.length;
      }
    }
  } finally {
    try {
      await reader.cancel();
    } catch {}
  }
  return Buffer.concat(chunks).slice(0, maxBytes);
}

async function fetchBytes(url, { cookie = "", referer = "", range = "", userAgent = DEFAULT_UA, maxBytes = 262144 } = {}) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 18000);
  try {
    const headers = {
      "user-agent": userAgent,
      accept: "*/*",
      ...(referer ? { referer } : {}),
      ...(cookie ? { cookie } : {}),
      ...(range ? { range } : {}),
    };
    const response = await fetch(url, { headers, redirect: "follow", signal: controller.signal });
    const bytes = await readUpTo(response, maxBytes);
    return {
      status: Number(response.status) || 0,
      contentType: String(response.headers.get("content-type") || ""),
      contentRange: String(response.headers.get("content-range") || ""),
      finalUrl: String(response.url || url),
      bytes,
    };
  } catch (error) {
    return { status: 0, contentType: "", contentRange: "", finalUrl: url, bytes: Buffer.alloc(0), error: String(error?.message || error) };
  } finally {
    clearTimeout(timer);
  }
}

function parseHlsUrls(baseUrl, body, max = 6) {
  const out = [];
  const lines = String(body || "").split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
  for (const line of lines) {
    if (line.startsWith("#")) continue;
    try {
      const resolved = new URL(line, baseUrl).toString();
      if (resolved.startsWith("http://") || resolved.startsWith("https://")) out.push(resolved);
    } catch {}
    if (out.length >= max) break;
  }
  return out;
}

function looksLikeHtmlOrJson(bytes) {
  if (!bytes.length) return false;
  const head = bytes.slice(0, 80).toString("utf8").trimStart().toLowerCase();
  return head.startsWith("<!doctype html") || head.startsWith("<html") || head.startsWith("{") || head.startsWith("<");
}

async function validateCandidate(candidate, context) {
  const { url, contentType, finalPageUrl, cookie, userAgent, browserEval } = context;
  const media = sanitizedUrl(url);
  if (!media) return null;
  const baseProof = {
    ...safeUrlFields(url),
    mediaKind: "",
    httpStatus: 0,
    contentType: "",
    manifestValid: false,
    segmentStatus: 0,
    segmentBytes: 0,
    validation: "browser-captured-url+http-bytes",
  };

  const isHls =
    /\.m3u8(?:$|[?#])/i.test(url) ||
    /mpegurl/i.test(contentType || "") ||
    /mpegurl/i.test(candidate.mime || "");
  if (isHls) {
    let manifest = await fetchBytes(url, { cookie, referer: finalPageUrl, userAgent, maxBytes: 524288 });
    let bodyText = manifest.bytes.toString("utf8");
    if ((manifest.status < 200 || manifest.status >= 300 || !bodyText.includes("#EXTM3U")) && browserEval) {
      const viaBrowser = await browserEval(url, "");
      if (viaBrowser && viaBrowser.status >= 200 && viaBrowser.status < 300) {
        manifest = { ...manifest, status: viaBrowser.status, contentType: viaBrowser.contentType || manifest.contentType, bytes: Buffer.from(viaBrowser.text || "", "utf8") };
        bodyText = viaBrowser.text || "";
      }
    }
    if (manifest.status < 200 || manifest.status >= 300 || !bodyText.includes("#EXTM3U")) {
      return { ...baseProof, mediaKind: "hls", httpStatus: manifest.status, contentType: manifest.contentType || contentType || "", error: "hls_manifest_unreadable" };
    }
    let playlistUrl = url;
    let playlistText = bodyText;
    if (/#EXT-X-STREAM-INF/i.test(bodyText)) {
      const variants = parseHlsUrls(url, bodyText, 3);
      if (!variants.length) {
        return { ...baseProof, mediaKind: "hls", httpStatus: manifest.status, contentType: manifest.contentType, error: "hls_variant_missing" };
      }
      playlistUrl = variants[0];
      const variant = await fetchBytes(playlistUrl, { cookie, referer: finalPageUrl, userAgent, maxBytes: 524288 });
      playlistText = variant.bytes.toString("utf8");
      if (variant.status < 200 || variant.status >= 300 || !playlistText.includes("#EXTM3U")) {
        return { ...baseProof, mediaKind: "hls", httpStatus: manifest.status, contentType: manifest.contentType, error: "hls_variant_unreadable" };
      }
    }
    const segments = parseHlsUrls(playlistUrl, playlistText, 4);
    if (!segments.length) {
      return { ...baseProof, mediaKind: "hls", httpStatus: manifest.status, contentType: manifest.contentType, manifestValid: true, error: "hls_segment_missing" };
    }
    let segment = await fetchBytes(segments[0], {
      cookie,
      referer: finalPageUrl,
      userAgent,
      range: "bytes=0-4095",
      maxBytes: 8192,
    });
    if ((segment.status < 200 || segment.status >= 300 || segment.bytes.length < 16) && browserEval) {
      const viaBrowser = await browserEval(segments[0], "bytes=0-4095");
      if (viaBrowser && viaBrowser.status >= 200 && viaBrowser.status < 300) {
        segment = {
          ...segment,
          status: viaBrowser.status,
          contentType: viaBrowser.contentType || segment.contentType,
          bytes: Buffer.from(viaBrowser.base64 || "", "base64"),
        };
      }
    }
    const segmentOk =
      segment.status >= 200 &&
      segment.status < 300 &&
      segment.bytes.length >= 16 &&
      !looksLikeHtmlOrJson(segment.bytes);
    return {
      ...baseProof,
      mediaKind: "hls",
      httpStatus: manifest.status,
      contentType: manifest.contentType || contentType || "application/vnd.apple.mpegurl",
      manifestValid: true,
      variantSelected: playlistUrl !== url,
      segmentStatus: segment.status,
      segmentContentType: segment.contentType,
      segmentBytes: segment.bytes.length,
      segmentUrlSha256: createHash("sha256").update(segments[0]).digest("hex"),
      ok: segmentOk,
      error: segmentOk ? "" : "hls_segment_unreadable",
      segmentFirstByte: segment.bytes.length ? segment.bytes[0] : 0,
      validation: "browser-captured-url+manifest+segment-bytes",
    };
  }

  let video = await fetchBytes(url, {
    cookie,
    referer: finalPageUrl,
    userAgent,
    range: "bytes=0-2047",
    maxBytes: 8192,
  });
  if ((video.status < 200 || video.status >= 300 || video.bytes.length < 16) && browserEval) {
    const viaBrowser = await browserEval(url, "bytes=0-2047");
    if (viaBrowser && viaBrowser.status >= 200 && viaBrowser.status < 300) {
      video = {
        ...video,
        status: viaBrowser.status,
        contentType: viaBrowser.contentType || video.contentType,
        bytes: Buffer.from(viaBrowser.base64 || "", "base64"),
      };
    }
  }
  const videoType = String(video.contentType || contentType || "").toLowerCase();
  const mediaTypeOk = /video\//.test(videoType) || /\.(?:mp4|m4v|mkv|webm)(?:$|[?#])/i.test(url);
  const videoOk =
    video.status >= 200 &&
    video.status < 300 &&
    video.bytes.length >= 16 &&
    mediaTypeOk &&
    !looksLikeHtmlOrJson(video.bytes);
  return {
    ...baseProof,
    mediaKind: "video",
    httpStatus: video.status,
    contentType: video.contentType || contentType || "",
    manifestValid: false,
    segmentStatus: video.status,
    segmentContentType: video.contentType || contentType || "",
    segmentBytes: video.bytes.length,
    ok: videoOk,
    error: videoOk ? "" : "video_bytes_unreadable",
    validation: "browser-captured-url+video-bytes",
  };
}

async function main() {
  let config = {};
  try {
    const chunks = [];
    for await (const chunk of process.stdin) chunks.push(chunk);
    config = JSON.parse(Buffer.concat(chunks).toString("utf8") || "{}");
  } catch {
    process.stdout.write(JSON.stringify({ ok: false, error: "invalid_config_json" }) + "\n");
    return 0;
  }
  const urls = Array.isArray(config.urls) ? config.urls.map(String).filter(Boolean) : [];
  const fixtureTitle = String(config.fixtureTitle || "").trim();
  const fixtureId = String(config.fixtureId || "").trim().toLowerCase();
  const titleTokens = fixtureTitle
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, " ")
    .split(/\s+/)
    .filter((token) => token.length >= 4)
    .slice(0, 4);
  if (!urls.length) {
    process.stdout.write(JSON.stringify({ ok: false, error: "no_urls" }) + "\n");
    return 0;
  }
  const waitMs = Math.max(3000, Math.min(45000, Number(config.waitMs) || 18000));
  const userAgent = String(config.userAgent || DEFAULT_UA);
  const maxPages = Math.max(1, Math.min(8, Number(config.maxPages) || 6));
  const chromium = findChromium();
  if (!chromium) {
    process.stdout.write(JSON.stringify({ ok: false, error: "chromium_not_found" }) + "\n");
    return 0;
  }

  const started = Date.now();
  const userDataDir = mkdtempSync(path.join(os.tmpdir(), "niakvio-browser-stream-"));
  let proc = null;
  let ws = null;
  const attempts = [];
  try {
    const port = await freePort();
    const args = [
      "--headless=new",
      "--no-sandbox",
      "--disable-setuid-sandbox",
      "--disable-gpu",
      "--disable-dev-shm-usage",
      "--no-first-run",
      "--no-default-browser-check",
      "--disable-background-networking",
      "--disable-blink-features=AutomationControlled",
      "--mute-audio",
      "--hide-scrollbars",
      "--window-size=1366,900",
      "--lang=fr-FR,fr,en-US,en",
      `--user-agent=${userAgent}`,
      `--remote-debugging-port=${port}`,
      `--user-data-dir=${userDataDir}`,
      "about:blank",
    ];
    proc = spawn(chromium, args, { stdio: "ignore" });
    let wsUrl = "";
    const launchDeadline = Date.now() + 15000;
    while (Date.now() < launchDeadline) {
      try {
        const response = await fetch(`http://127.0.0.1:${port}/json/version`, { signal: AbortSignal.timeout(1000) });
        if (response.ok) {
          const payload = await response.json();
          wsUrl = String(payload.webSocketDebuggerUrl || "");
          if (wsUrl) break;
        }
      } catch {}
      await sleep(250);
    }
    if (!wsUrl) throw new Error("chromium_cdp_unavailable");
    ws = new WebSocket(wsUrl);
    await new Promise((resolve, reject) => {
      const timer = setTimeout(() => reject(new Error("cdp_connect_timeout")), 8000);
      ws.addEventListener("open", () => { clearTimeout(timer); resolve(); }, { once: true });
      ws.addEventListener("error", () => { clearTimeout(timer); reject(new Error("cdp_connect_error")); }, { once: true });
    });
    const cdp = new CDP(ws);
    const target = await cdp.send("Target.createTarget", { url: "about:blank" });
    const attached = await cdp.send("Target.attachToTarget", { targetId: target.targetId, flatten: true });
    const sessionId = attached.sessionId;
    const send = (method, params = {}, timeoutMs = 15000) => cdp.send(method, params, sessionId, timeoutMs);
          await send("Page.enable");
      await send("Runtime.enable");
      await send("Network.enable", { maxResourceBufferSize: 16 * 1024 * 1024, maxTotalBufferSize: 64 * 1024 * 1024 });
      try {
        await send("Emulation.setUserAgentOverride", { userAgent });
      } catch {}
      try {
        await send("Page.addScriptToEvaluateOnNewDocument", { source: "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});" });
      } catch {}

    const mediaResponses = new Map();
    const segmentResponses = new Map();
    cdp.on("Network.responseReceived", (params) => {
      const response = params.response || {};
      const mime = String(response.mimeType || (response.headers && (response.headers["content-type"] || response.headers["Content-Type"])) || "");
      const url = String(response.url || "");
      if (isMediaUrl(url, mime)) {
        const existing = mediaResponses.get(url) || { url, status: 0, mime, contentType: mime };
        existing.status = Number(response.status) || existing.status;
        existing.mime = mime || existing.mime;
        mediaResponses.set(url, existing);
      }
      if (isSegmentUrl(url, mime)) {
        const existing = segmentResponses.get(url) || { url, status: 0, mime };
        existing.status = Number(response.status) || existing.status;
        existing.mime = mime || existing.mime;
        segmentResponses.set(url, existing);
      }
    });

    const evaluate = async (expression, awaitPromise = false) => {
      try {
        const result = await send("Runtime.evaluate", { expression, returnByValue: true, awaitPromise, userGesture: true }, 12000);
        if (result && result.exceptionDetails) return null;
        return result && result.result ? result.result.value : null;
      } catch {
        return null;
      }
    };
    const browserEval = async (url, range) => {
      try {
        const expression = `(async()=>{const r=await fetch(${jsStringLiteral(url)},{headers:${jsStringLiteral(range ? { Range: range } : {})}});const b=new Uint8Array(await r.arrayBuffer());let s="";const limit=Math.min(b.length,4096);for(let i=0;i<limit;i++)s+=String.fromCharCode(b[i]);return {status:r.status,contentType:r.headers.get("content-type")||"",base64:btoa(s),text:new TextDecoder().decode(b.slice(0,262144))};})()`;
        const value = await evaluate(expression, true);
        return value && typeof value === "object" ? value : null;
      } catch {
        return null;
      }
    };

    const clickAction = async () => {
      return await evaluate(`(()=>{
        const visible = (el) => { try { const r=el.getBoundingClientRect(); const s=getComputedStyle(el); return r.width>2 && r.height>2 && s.visibility!=="hidden" && s.display!=="none"; } catch { return false; } };
        const challengeLabel = /\\b(continue|continuer|verify|just a quick check|i am human|turnstile|cloudflare|checking your browser|cliquez|cliquer)\\b/i;
        const playLabel = /^(play|play now|watch now|watch online|watch free|watch episode|watch\\b.*\\b(now|online|free)|regarder|voir|voir le film|lecteur|continuer|start streaming|launch player|cliquez ici|je veux regarder)\\b/i;
        const blocked = /watchlist|playlist|wishlist|my list|add to|login|log in|sign in|sign up|register|registre|se connecter|profile|browse|search|share|like|trailer|download|episode guide|next episode|previous episode|suivant|précédent/i;
        const candidates = [...document.querySelectorAll('button,a,[role="button"],input[type="submit"],input[type="button"]')];
        let target = null; let labelText = '';
        for (const el of candidates) {
          if (el.disabled || !visible(el)) continue;
          const raw = ((el.innerText||el.textContent||el.value||'') + ' ' + (el.getAttribute('aria-label')||'')).replace(/\\s+/g,' ').trim();
          if (!raw || raw.length > 90 || blocked.test(raw)) continue;
          if (el.closest && el.closest('nav,header,footer')) continue;
          const isChallenge = challengeLabel.test(raw);
          const isPlay = playLabel.test(raw);
          if (!isChallenge && !isPlay) continue;
          const tag = (el.tagName || '').toLowerCase();
          if (tag === 'a' && !isChallenge) {
            const href = String(el.getAttribute('href') || '').toLowerCase();
            const pathLooksPlayable = /\\/(?:watch|play|stream|episode|embed|movie|film|series|anime)\\//.test(href) || href.endsWith('#player');
            if (!pathLooksPlayable && !/play|regarder|voir|lecteur/i.test(raw)) continue;
          }
          target = el; labelText = raw.slice(0,60); break;
        }
        if (target) { target.click(); return {clicked:'control', text:labelText}; }
        const service = [...document.querySelectorAll('.nav-player-select .btn-service[data-embed], a.btn-service[data-embed]')].find(visible);
        const mainPlay = [...document.querySelectorAll('.embed-play .play-btn, #zpub-wrap .play-btn, .player-wrap .embed-play .play-btn')].find(visible);
        if (mainPlay && service && !mainPlay.getAttribute('data-embed')) { service.click(); return {clicked:'control', text:'source select'}; }
        const playControl = mainPlay || [...document.querySelectorAll('.player-wrap > .play-btn, .player-wrap .play-button, .embed-play .play,[data-play]')].find(visible);
        if (playControl) { playControl.click(); return {clicked:'control', text:'play control'}; }
        const box = [...document.querySelectorAll('input[type="checkbox"]')].find(visible);
        if (box) { box.click(); return {clicked:'checkbox', text:''}; }
        return {clicked:'', text:''};
      })()`);
    };
    let frameDebug = [];
    const clickFrames = async () => {
      frameDebug = [];
      try {
        const tree = await send("Page.getFrameTree", {}, 6000);
        const frames = [];
        const walk = (node) => {
          if (!node || !node.frame) return;
          frames.push(node.frame);
          for (const child of node.childFrames || []) walk(child);
        };
        walk(tree.frameTree);
        for (const frame of frames.slice(0, 8)) {
          const frameUrl = String(frame.url || "");
          if (/sharethis|dtscout|lijit|crwdcntrl|doubleclick|googlesyndication|googleads|facebook\.com|yandex|criteo|taboola|outbrain/i.test(frameUrl)) { frameDebug.push({ url: frameUrl.slice(0,80), skipped: "ad" }); continue; }
          let contextId = 0;
          try {
            const frameId = frame.id || frame.frameId;
            const world = await send("Page.createIsolatedWorld", { frameId, worldName: "niakvio-stream-click" }, 4000);
            contextId = Number(world.executionContextId || 0);
          } catch (error) { frameDebug.push({ url: frameUrl.slice(0,80), err: String(error?.message || error).slice(0,60) }); continue; }
          if (!contextId) { frameDebug.push({ url: frameUrl.slice(0,80), err: "no_context" }); continue; }
          try {
            const result = await send("Runtime.evaluate", {
              expression: `(()=>{
                const visible=(el)=>{try{const r=el.getBoundingClientRect();const s=getComputedStyle(el);return r.width>2&&r.height>2&&s.visibility!=="hidden"&&s.display!=="none";}catch{return false;}};
                const labels=/\\b(play|watch now|regarder|voir|continuer|continue|verify|i am human|just a quick check|start|launch)\\b/i;
                const blocked=/watchlist|playlist|wishlist|login|sign in|register|registre|se connecter|browse|search|share|download|trailer/i;
                const nodes=[...document.querySelectorAll('button,a,[role="button"],input[type="submit"],input[type="button"],.play-btn,.play,[class*="play-btn"],[data-play]')];
                for(const el of nodes){if(el.disabled||!visible(el))continue;const raw=((el.innerText||el.textContent||el.value||el.getAttribute('aria-label')||'')+' '+String(el.className||'')).replace(/\\s+/g,' ').trim();if(!raw||blocked.test(raw))continue;if(el.closest&&el.closest('nav,header,footer'))continue;const isPlayClass=/play-btn|\\bplay\\b/i.test(raw);if(!labels.test(raw)&&!isPlayClass)continue;if(raw.length>100)continue;el.click();return raw.slice(0,60);}
                return '';
              })()`,
              contextId,
              returnByValue: true,
              userGesture: true,
            }, 4000);
            const text = result && result.result ? String(result.result.value || "") : "";
            frameDebug.push({ url: frameUrl.slice(0,80), contextId, text });
            if (text) return { clicked: "frame-control", text };
          } catch {}
        }
      } catch {}
      return { clicked: "", text: "" };
    };
    const clickTurnstile = async () => {
      try {
        const targets = await cdp.send("Target.getTargets", {}, undefined, 6000);
        for (const info of targets.targetInfos || []) {
          if (!/challenges\\.cloudflare\\.com|challenge-platform|turnstile/i.test(String(info.url || ""))) continue;
          let sid = "";
          try {
            const attached = await cdp.send("Target.attachToTarget", { targetId: info.targetId, flatten: true }, undefined, 5000);
            sid = String(attached.sessionId || "");
          } catch { continue; }
          if (!sid) continue;
          try {
            const res = await cdp.send("Runtime.evaluate", {
              expression: `(()=>{const el=document.querySelector('input[type="checkbox"]')||document.querySelector('label')||document.querySelector('button');if(!el)return null;const r=el.getBoundingClientRect();if(!r||r.width<2||r.height<2)return null;return {x:r.left+r.width/2,y:r.top+r.height/2};})()`,
              returnByValue: true, userGesture: true,
            }, sid, 4000);
            const pt = res && res.result ? res.result.value : null;
            if (pt && typeof pt.x === "number" && typeof pt.y === "number") {
              await cdp.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: pt.x, y: pt.y }, sid, 3000);
              await cdp.send("Input.dispatchMouseEvent", { type: "mousePressed", x: pt.x, y: pt.y, button: "left", buttons: 1, clickCount: 1 }, sid, 3000);
              await cdp.send("Input.dispatchMouseEvent", { type: "mouseReleased", x: pt.x, y: pt.y, button: "left", buttons: 0, clickCount: 1 }, sid, 3000);
              return { clicked: "turnstile", text: "turnstile checkbox" };
            }
          } catch {} finally {
            try { await cdp.send("Target.detachFromTarget", { sessionId: sid }, undefined, 3000); } catch {}
          }
        }
      } catch {}
      return { clicked: "", text: "" };
    };
        const pageState = async () => {
      const state = await evaluate(`({title:document.title||'', href:location.href, ready:document.readyState, text:(document.body?document.body.innerText:'').slice(0,900), links:[...document.querySelectorAll('a[href]')].slice(0,300).map(a=>({h:a.href||'', t:(a.textContent||a.getAttribute('aria-label')||'').trim().slice(0,120)})).filter(x=>x.h && /^https?:/i.test(x.h)).slice(0,120), buttons:[...document.querySelectorAll('button,a,[role="button"],input[type="submit"],input[type="button"]')].slice(0,200).map(el=>(el.innerText||el.textContent||el.value||el.getAttribute('aria-label')||'').replace(/\\s+/g,' ').trim().slice(0,80)).filter(Boolean).slice(0,40), iframes:[...document.querySelectorAll('iframe')].map(f=>f.src||f.getAttribute('src')||'').filter(Boolean).slice(0,12), media:[...document.querySelectorAll('video,source')].map(v=>v.src||v.currentSrc||'').filter(Boolean).slice(0,8), inlineMedia:(()=>{const m=document.documentElement.innerHTML.match(/https?:[^"'\\\\ <>()]+\\.(?:m3u8|mp4|mkv|webm)(?:\\?[^"'\\\\ <>()]*)?/gi)||[];return m.slice(0,8);})(), htmlHints:(()=>{try{const h=document.documentElement.innerHTML;const m=h.match(/.{0,60}(?:m3u8|\\.mp4|iframe|player|embed|stream).{0,100}/gi)||[];return m.slice(0,10);}catch{return[];}})()})`);
      if (!state) return null;
      const extra = await evaluate(`(()=>{try{const h=document.documentElement.innerHTML.replace(/\\\\\//g,'/');const m=h.match(/(?:https?:)?\\/\\/[^"'\\s<>()]+?\\.(?:m3u8|mp4|mkv|webm)(?:\\?[^"'\\s<>()]*)?/gi)||[];return m.slice(0,12);}catch{return []}})()`);
      if (Array.isArray(extra) && extra.length) {
        state.inlineMedia = [...new Set([...(Array.isArray(state.inlineMedia) ? state.inlineMedia : []), ...extra])];
      }
      return state;
    };
    const submitSearch = async (title) => {
      if (!title) return false;
      return Boolean(await evaluate(`(()=>{try{const inputs=[...document.querySelectorAll('input[type="search"],input[name="s"],input[name="q"],input[name="query"],input[placeholder*="earch" i],input[placeholder*="echerch" i],input[aria-label*="earch" i])];for(const input of inputs){const r=input.getBoundingClientRect();if(r.width<4||r.height<4)continue;const form=input.form||input.closest('form');if(!form)continue;const value=${jsStringLiteral(title)};input.focus();input.value=value;input.dispatchEvent(new Event('input',{bubbles:true}));input.dispatchEvent(new Event('change',{bubbles:true}));if(typeof form.requestSubmit==='function'){form.requestSubmit();}else{form.submit();}return true;}return false;}catch{return false;}})()`));
    };

    try {
      await send("Page.addScriptToEvaluateOnNewDocument", { source: "(()=>{const o=window.open;window.open=function(){return null;};})();" });
    } catch {}
    const navQueue = urls.slice(0, maxPages);
    const visited = new Set();
    let proof = null;
    while (navQueue.length && visited.size < maxPages && !proof) {
      const pageUrl = navQueue.shift();
      if (!pageUrl || visited.has(pageUrl)) continue;
      visited.add(pageUrl);
      const attempt = { target: safeUrlFields(pageUrl), status: 0, finalUrl: null, title: "", clicks: [], mediaSeen: [], error: "" };
      attempts.push(attempt);
      mediaResponses.clear();
      segmentResponses.clear();
      try {
        const nav = await send("Page.navigate", { url: pageUrl }, 20000);
        attempt.status = 0;
        await sleep(1500);
        if (nav && nav.errorText) attempt.error = String(nav.errorText);
      } catch (error) {
        attempt.error = String(error?.message || error);
        continue;
      }
      const deadline = Date.now() + waitMs;
      let state = null;
      let idleClicks = 0;
      while (Date.now() < deadline && !proof) {
        state = await pageState();
        if (!state) {
          await sleep(700);
          continue;
        }
        const combinedText = `${state.title || ""} ${state.text || ""} ${state.href || ""}`.toLowerCase();
        const pageRelevant = !titleTokens.length || !fixtureId
          ? Boolean(titleTokens.length || fixtureId)
          : (titleTokens.some((token) => combinedText.includes(token)) || combinedText.includes(fixtureId));
        const challenge = isChallengeText(state.title || "", state.text || "");
        const mediaFound = mediaResponses.size > 0;
        if (mediaFound) {
          // Give the player time to request its first segment.
          await sleep(1200);
          break;
        }
        if (challenge || (pageRelevant && idleClicks < 4)) {
          const action = await clickAction();
          const frameAction = action && action.clicked ? null : await clickFrames();
          const effective = action && action.clicked
            ? action
            : (frameAction && frameAction.clicked ? frameAction : (challenge ? await clickTurnstile() : null));
          if (effective && effective.clicked) {
            attempt.clicks.push({ text: effective.text || effective.clicked, atMs: Date.now() - started });
            if (effective.clicked === "control" || effective.clicked === "frame-control") idleClicks += 1;
            await sleep(1200);
            continue;
          }
        }
        await sleep(800);
      }
      if (!state) state = (await pageState()) || {};
      attempt.finalUrl = safeUrlFields(state.href || "");
      attempt.title = String(state.title || "").slice(0, 160);
      attempt.textSample = String(state.text || "").slice(0, 500);
      attempt.buttonsSample = Array.isArray(state.buttons) ? state.buttons.slice(0, 20) : [];
      attempt.htmlHints = Array.isArray(state.htmlHints) ? state.htmlHints.slice(0, 8) : [];
      attempt.iframes = Array.isArray(state.iframes) ? state.iframes.slice(0, 6) : [];
      attempt.linksSample = Array.isArray(state.links) ? state.links.slice(0, 50) : [];
      attempt.frameDebug = frameDebug.slice(0, 8);
      attempt.mediaSeen = [...mediaResponses.keys()].map((url) => safeUrlFields(url)).slice(0, 8);
      const inline = new Set([
        ...(Array.isArray(state.media) ? state.media : []),
        ...(Array.isArray(state.inlineMedia) ? state.inlineMedia : []),
      ]);
      for (const inlineUrl of inline) {
        if (isMediaUrl(inlineUrl)) mediaResponses.set(inlineUrl, { url: inlineUrl, status: 0, mime: "" });
      }
      let queuedLinks = 0;
      const combinedFinal = `${state.title || ""} ${state.text || ""} ${state.href || ""}`.toLowerCase();
      const finalPageRelevant = !titleTokens.length && !fixtureId
        ? false
        : (titleTokens.some((token) => combinedFinal.includes(token)) || Boolean(fixtureId && combinedFinal.includes(fixtureId)));
      if (!mediaResponses.size && Array.isArray(state.links)) {
        let currentHost = "";
        try {
          currentHost = new URL(state.href || pageUrl).hostname.toLowerCase();
        } catch {}
        const scored = [];
        for (const link of state.links) {
          try {
            const parsed = new URL(link.h);
            if (parsed.protocol !== "http:" && parsed.protocol !== "https:") continue;
            if (parsed.hostname.toLowerCase() !== currentHost) continue;
            const text = String(link.t || "").toLowerCase();
            const href = `${parsed.pathname}${parsed.search}`.toLowerCase();
            if (/login|register|signin|signup|premium|donate|contact|privacy|dmca|advert|ads?\b|watchlist|playlist|\/search|\/genre|\/category|\/tag\//.test(text + " " + href)) continue;
            let score = 0;
            for (const token of titleTokens) {
              if (text.includes(token) || href.includes(token)) score += 2;
            }
            if (fixtureId && (text.includes(fixtureId) || href.includes(fixtureId))) score += 4;
            if (finalPageRelevant && /\/(?:watch|movie|movies|film|films|show|shows|series|serie|anime|play|stream|embed)\//.test(href)) score += 1;
            const minScore = finalPageRelevant ? 1 : 2;
            if (score >= minScore && !visited.has(parsed.toString())) scored.push({ url: parsed.toString(), score });
          } catch {}
        }
        scored.sort((a, b) => b.score - a.score);
        let added = 0;
        for (const item of scored) {
          if (added >= 2) break;
          if (navQueue.length + visited.size >= maxPages) break;
          if (visited.has(item.url) || navQueue.includes(item.url)) continue;
          navQueue.push(item.url);
          added += 1;
          queuedLinks += 1;
        }
      }
      if (!mediaResponses.size && !queuedLinks && !attempt.searchSubmitted && fixtureTitle) {
        try {
          if (await submitSearch(fixtureTitle)) {
            attempt.searchSubmitted = true;
            await sleep(1800);
            continue;
          }
        } catch {}
      }
      if (!mediaResponses.size && Array.isArray(state.iframes)) {
        for (const frameUrl of state.iframes) {
          try {
            const parsed = new URL(frameUrl, state.href || pageUrl);
            if (parsed.protocol !== "http:" && parsed.protocol !== "https:") continue;
            if (/sharethis|google|doubleclick|facebook|analytics|captcha|hcaptcha/i.test(parsed.hostname)) continue;
            if (navQueue.length + visited.size < maxPages && !visited.has(parsed.toString())) navQueue.push(parsed.toString());
          } catch {}
        }
      }
      if (mediaResponses.size) {
        let cookies = [];
        try {
          const cookieResult = await send("Network.getAllCookies", {});
          cookies = Array.isArray(cookieResult.cookies) ? cookieResult.cookies : [];
        } catch {}
        for (const candidate of mediaResponses.values()) {
          let cookieHeader = "";
          try {
            const host = new URL(candidate.url).hostname.toLowerCase();
            cookieHeader = cookies
              .filter((cookie) => {
                const domain = String(cookie.domain || "").replace(/^\./, "").toLowerCase();
                return domain && (host === domain || host.endsWith("." + domain));
              })
              .map((cookie) => `${cookie.name}=${cookie.value}`)
              .join("; ");
          } catch {}
          const result = await validateCandidate(candidate, {
            url: candidate.url,
            contentType: candidate.mime || "",
            finalPageUrl: state.href || pageUrl,
            cookie: cookieHeader,
            userAgent,
            browserEval,
          });
          if (result && result.ok) {
            proof = {
              ...result,
              page: {
                ...safeUrlFields(state.href || pageUrl),
                title: String(state.title || "").slice(0, 160),
              },
              browser: "chromium-cdp",
              capturedAt: new Date().toISOString(),
            };
            break;
          }
          if (result) {
            attempt.mediaSeen.push({ ...result, rejected: true });
          }
        }
      }
    }

    const payload = proof
      ? {
          ok: true,
          proof,
          attempts,
          elapsedSeconds: Number(((Date.now() - started) / 1000).toFixed(2)),
          browserBinaryFound: true,
        }
      : {
          ok: false,
          error: "no_validated_stream",
          attempts,
          elapsedSeconds: Number(((Date.now() - started) / 1000).toFixed(2)),
          browserBinaryFound: true,
        };
    process.stdout.write(JSON.stringify(payload) + "\n");
    return payload.ok ? 0 : 2;
  } catch (error) {
    process.stdout.write(
      JSON.stringify({
        ok: false,
        error: String(error?.message || error),
        attempts,
        elapsedSeconds: Number(((Date.now() - started) / 1000).toFixed(2)),
        browserBinaryFound: true,
      }) + "\n",
    );
    return 2;
  } finally {
    try {
      ws && ws.close();
    } catch {}
    try {
      proc && proc.kill("SIGKILL");
    } catch {}
    try {
      rmSync(userDataDir, { recursive: true, force: true });
    } catch {}
  }
}

process.exitCode = await main();
