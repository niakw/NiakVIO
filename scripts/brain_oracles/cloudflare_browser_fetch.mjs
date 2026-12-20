#!/usr/bin/env node
// Minimal persistent Chromium/CDP fetch transport for Cloudflare challenge pages.
// Reads one JSON request per stdin line and writes one JSON response per line.
import { spawn, spawnSync } from "node:child_process";
import { createInterface } from "node:readline";
import { mkdtempSync, readdirSync, statSync, existsSync, rmSync } from "node:fs";
import net from "node:net";
import os from "node:os";
import path from "node:path";

const DEFAULT_UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36";
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));

function findChromium() {
  for (const value of [process.env.CHROMIUM_PATH, process.env.CHROME_PATH]) {
    if (value && existsSync(value)) return value;
  }
  const roots = [
    path.join(os.homedir(), ".cache", "ms-playwright"),
    path.join(process.env.LOCALAPPDATA || "", "ms-playwright"),
  ].filter(Boolean);
  for (const root of roots) {
    if (!existsSync(root)) continue;
    const names = readdirSync(root).sort().reverse();
    for (const name of names) {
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
          try { if (statSync(candidate).isFile()) return candidate; } catch {}
        }
      }
    }
  }
  for (const candidate of [
    "/usr/bin/google-chrome", "/usr/bin/google-chrome-stable", "/opt/google/chrome/chrome",
    "/usr/bin/chromium", "/usr/bin/chromium-browser", "/snap/bin/chromium",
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
    ws.addEventListener("message", (event) => {
      let msg;
      try { msg = JSON.parse(String(event.data)); } catch { return; }
      if (!msg || msg.id == null) return;
      const entry = this.pending.get(msg.id);
      if (!entry) return;
      this.pending.delete(msg.id);
      clearTimeout(entry.timer);
      if (msg.error) entry.reject(new Error(String(msg.error.message || JSON.stringify(msg.error))));
      else entry.resolve(msg.result || {});
    });
    ws.addEventListener("close", () => {
      for (const entry of this.pending.values()) {
        clearTimeout(entry.timer);
        entry.reject(new Error("cdp_closed"));
      }
      this.pending.clear();
    });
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
      try { this.ws.send(JSON.stringify(payload)); }
      catch (error) { clearTimeout(timer); this.pending.delete(id); reject(error); }
    });
  }
}

let state = null;
let chain = Promise.resolve();

async function ensureBrowser() {
  if (state) return state;
  const chromium = findChromium();
  if (!chromium) throw new Error("chromium_not_found");
  const port = await freePort();
  const userDataDir = mkdtempSync(path.join(os.tmpdir(), "niakvio-cf-"));
  const headless = process.env.NIAKVIO_CF_HEADLESS !== "0";
  const args = [
    ...(headless ? ["--headless=new"] : []), "--no-sandbox", "--disable-setuid-sandbox", "--disable-gpu",
    "--disable-dev-shm-usage", "--no-first-run", "--no-default-browser-check",
    "--disable-blink-features=AutomationControlled", "--disable-site-isolation-trials",
    "--disable-features=IsolateOrigins,site-per-process", "--disable-background-networking",
    "--disable-component-update", "--disable-sync", "--metrics-recording-only",
    "--mute-audio", "--hide-scrollbars", "--window-size=1366,900",
    "--lang=fr-FR,fr,en-US,en",
    ...(process.env.NIAKVIO_CF_USER_AGENT ? [`--user-agent=${process.env.NIAKVIO_CF_USER_AGENT}`] : []),
    `--remote-debugging-port=${port}`, `--user-data-dir=${userDataDir}`,
    "about:blank",
  ];
  const proc = spawn(chromium, args, { stdio: "ignore", detached: false });
  let wsUrl = "";
  const started = Date.now();
  while (Date.now() - started < 12000) {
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
  if (!wsUrl) {
    try { proc.kill("SIGKILL"); } catch {}
    try { rmSync(userDataDir, { recursive: true, force: true }); } catch {}
    throw new Error("chromium_cdp_unavailable");
  }
  const ws = new WebSocket(wsUrl);
  await new Promise((resolve, reject) => {
    const timer = setTimeout(() => reject(new Error("cdp_connect_timeout")), 8000);
    ws.addEventListener("open", () => { clearTimeout(timer); resolve(); }, { once: true });
    ws.addEventListener("error", () => { clearTimeout(timer); reject(new Error("cdp_connect_error")); }, { once: true });
  });
  const cdp = new CDP(ws);
  const target = await cdp.send("Target.createTarget", { url: "about:blank" });
  const attached = await cdp.send("Target.attachToTarget", { targetId: target.targetId, flatten: true });
  const sessionId = attached.sessionId;
  await cdp.send("Page.enable", {}, sessionId);
  try { await cdp.send("Page.bringToFront", {}, sessionId); } catch {}
  if (process.env.NIAKVIO_CF_USER_AGENT) {
    await cdp.send("Emulation.setUserAgentOverride", {
      userAgent: process.env.NIAKVIO_CF_USER_AGENT,
    }, sessionId);
  }
  await cdp.send("Page.addScriptToEvaluateOnNewDocument", {
    source: "Object.defineProperty(navigator,'webdriver',{get:()=>undefined});",
  }, sessionId);
  state = { proc, userDataDir, ws, cdp, sessionId };
  return state;
}

async function evaluate(cdp, sessionId, expression, awaitPromise = false) {
  const result = await cdp.send("Runtime.evaluate", {
    expression, returnByValue: true, awaitPromise, userGesture: true,
  }, sessionId, 20000);
  if (result && result.exceptionDetails) {
    throw new Error(String(result.exceptionDetails.text || "js_exception"));
  }
  return result && result.result ? result.result.value : undefined;
}

function findClickableNode(node, depth = 0) {
  if (!node || typeof node !== "object" || depth > 80) return null;
  const name = String(node.nodeName || "").toUpperCase();
  if (name === "INPUT") return node;
  for (const key of ["children", "shadowRoots", "contentDocument", "templateContent"]) {
    const list = key === "contentDocument" ? (node.contentDocument ? [node.contentDocument] : []) : (Array.isArray(node[key]) ? node[key] : []);
    for (const child of list) {
      const found = findClickableNode(child, depth + 1);
      if (found) return found;
    }
  }
  if (name === "LABEL" || name === "BUTTON") return node;
  return null;
}

function findTurnstileNode(node, depth = 0) {
  if (!node || typeof node !== "object" || depth > 80) return null;
  const name = String(node.nodeName || "").toUpperCase();
  if (name === "IFRAME" && Array.isArray(node.attributes)) {
    let src = "";
    for (let i = 0; i + 1 < node.attributes.length; i += 2) {
      if (String(node.attributes[i]).toLowerCase() === "src") src = String(node.attributes[i + 1] || "");
    }
    if (/challenges\.cloudflare\.com|turnstile/i.test(src)) return node;
  }
  for (const key of ["children", "shadowRoots", "contentDocument", "templateContent"]) {
    const list = key === "contentDocument" ? (node.contentDocument ? [node.contentDocument] : []) : (Array.isArray(node[key]) ? node[key] : []);
    for (const child of list) {
      const found = findTurnstileNode(child, depth + 1);
      if (found) return found;
    }
  }
  return null;
}

async function clickTurnstileFrame(cdp) {
  try {
    const targets = await cdp.send("Target.getTargets", {}, undefined, 8000);
    const infos = targets.targetInfos || [];
    for (const info of infos) {
      const targetUrl = String(info.url || "");
      if (!/challenges\.cloudflare\.com|challenge-platform/i.test(targetUrl)) continue;
      let sid = "";
      try {
        const attached = await cdp.send("Target.attachToTarget", { targetId: info.targetId, flatten: true }, undefined, 8000);
        sid = String(attached.sessionId || "");
      } catch { continue; }
      if (!sid) continue;
      try {
        const res = await evaluate(cdp, sid, `(()=>{
          const el = document.querySelector('input[type="checkbox"]') || document.querySelector('label') || document.querySelector('button');
          if (!el) return null;
          const r = el.getBoundingClientRect();
          if (!r || r.width < 2 || r.height < 2) return null;
          return { x: r.left + r.width / 2, y: r.top + r.height / 2, width: r.width, height: r.height };
        })()`);
        if (res && typeof res.x === "number" && typeof res.y === "number") {
          await cdp.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: res.x, y: res.y }, sid, 5000);
          await cdp.send("Input.dispatchMouseEvent", { type: "mousePressed", x: res.x, y: res.y, button: "left", buttons: 1, clickCount: 1 }, sid, 5000);
          await cdp.send("Input.dispatchMouseEvent", { type: "mouseReleased", x: res.x, y: res.y, button: "left", buttons: 0, clickCount: 1 }, sid, 5000);
          return { x: res.x, y: res.y, width: res.width, height: res.height, frame: true, targetUrl: targetUrl.slice(0, 120) };
        }
      } catch {} finally {
        try { await cdp.send("Target.detachFromTarget", { sessionId: sid }, undefined, 4000); } catch {}
      }
    }
  } catch {}
  return false;
}

async function clickTurnstile(cdp, sessionId, attempt = 0) {
  const frameClick = await clickTurnstileFrame(cdp);
  if (frameClick) return frameClick;
  let rect = null;
  try {
    const doc = await cdp.send("DOM.getDocument", { depth: -1, pierce: true }, sessionId, 12000);
    const frameNode = findTurnstileNode(doc && doc.root);
    if (frameNode) {
      const inner = findClickableNode(frameNode);
      if (!inner) return false;
      const node = inner;
      let jsChecked = null;
      let objectId = "";
      let nodeHtml = "";
      if (inner && inner.nodeId) {
        try {
          const outer = await cdp.send("DOM.getOuterHTML", { nodeId: inner.nodeId }, sessionId, 5000);
          nodeHtml = String(outer && outer.outerHTML || "").slice(0, 400);
        } catch {}
      }
      if (inner && inner.backendNodeId) {
        try {
          const resolved = await cdp.send("DOM.resolveNode", { backendNodeId: inner.backendNodeId }, sessionId, 8000);
          objectId = String(resolved && resolved.object && resolved.object.objectId || "");
          if (objectId) {
            const before = await cdp.send("Runtime.callFunctionOn", {
              objectId, functionDeclaration: "function(){return !!this.checked}", returnByValue: true,
            }, sessionId, 5000);
            const wasChecked = !!(before && before.result && before.result.value);
            if (!wasChecked) {
              await cdp.send("Runtime.callFunctionOn", {
                objectId, functionDeclaration: "function(){this.click();return true}",
                returnByValue: true, userGesture: true,
              }, sessionId, 8000);
            }
            const checked = await cdp.send("Runtime.callFunctionOn", {
              objectId, functionDeclaration: "function(){return !!this.checked}", returnByValue: true,
            }, sessionId, 5000);
            jsChecked = checked && checked.result ? checked.result.value : null;
          }
        } catch {}
      }
      const target = node.backendNodeId ? { backendNodeId: node.backendNodeId } : { nodeId: node.nodeId };
      const model = await cdp.send("DOM.getBoxModel", target, sessionId, 8000);
      const quad = model && model.model && model.model.border;
      if (Array.isArray(quad) && quad.length >= 8) {
        const xs = [quad[0], quad[2], quad[4], quad[6]];
        const ys = [quad[1], quad[3], quad[5], quad[7]];
        const left = Math.min(...xs), right = Math.max(...xs), top = Math.min(...ys), bottom = Math.max(...ys);
        const width = right - left, height = bottom - top;
        if (width >= 2 && height >= 2) {
          rect = { x: inner ? left + Math.min(14, width / 2) : left + Math.min(22, width / 2), y: inner ? top + height / 2 : top + height / 2, width, height, inner: !!inner, nodeName: String(node.nodeName || ""), jsChecked, attempt, nodeHtml };
        }
      }
    }
  } catch {}
  if (!rect) {
    try {
      rect = await evaluate(cdp, sessionId, `(()=>{
        const frames = Array.from(document.querySelectorAll('iframe'));
        const frame = frames.find((node) => /challenges\.cloudflare\.com|turnstile/i.test(node.src || node.getAttribute('src') || ''))
          || frames.find((node) => /cloudflare|turnstile/i.test((node.getAttribute('title') || '') + ' ' + (node.getAttribute('src') || '')));
        if (!frame) return null;
        const box = frame.getBoundingClientRect();
        if (!box || box.width < 2 || box.height < 2) return null;
        return { x: box.left + Math.min(22, box.width / 2), y: box.top + Math.min(box.height / 2, 38), width: box.width, height: box.height };
      })()`);
    } catch {}
  }
  if (!rect || typeof rect.x !== "number" || typeof rect.y !== "number") return false;
  if (rect.inner && rect.jsChecked === true) return rect;
  if (rect.inner && String(rect.nodeName || "").toUpperCase() === "INPUT" && process.env.NIAKVIO_CF_XDOTOOL !== "0") {
    try {
      const geom = await evaluate(cdp, sessionId, "({sx:window.screenX||0,sy:window.screenY||0,ow:window.outerWidth||0,iw:window.innerWidth||0,oh:window.outerHeight||0,ih:window.innerHeight||0})");
      if (geom && typeof geom === "object") {
        const offsetX = Number(geom.sx || 0) + Math.max(0, (Number(geom.ow || 0) - Number(geom.iw || 0)) / 2);
        const offsetY = Number(geom.sy || 0) + Math.max(0, Number(geom.oh || 0) - Number(geom.ih || 0));
        const click = spawnSync("xdotool", ["mousemove", "--sync", String(Math.round(offsetX + rect.x)), String(Math.round(offsetY + rect.y)), "click", "1"], { timeout: 8000 });
        if (click && click.status === 0) return { ...rect, method: "xdotool", screenX: Math.round(offsetX + rect.x), screenY: Math.round(offsetY + rect.y) };
      }
    } catch {}
  }
  try {
    await cdp.send("Input.dispatchMouseEvent", { type: "mouseMoved", x: rect.x, y: rect.y }, sessionId, 5000);
    await cdp.send("Input.dispatchMouseEvent", { type: "mousePressed", x: rect.x, y: rect.y, button: "left", buttons: 1, clickCount: 1 }, sessionId, 5000);
    await cdp.send("Input.dispatchMouseEvent", { type: "mouseReleased", x: rect.x, y: rect.y, button: "left", buttons: 0, clickCount: 1 }, sessionId, 5000);
    return rect;
  } catch { return false; }
}

function isChallengeText(value) {
  const low = String(value || "").toLowerCase();
  return /just a moment|un instant(?:…|\.{3})|one moment|attention required|checking your browser|verify you are human|v[eé]rifiez que vous [eê]tes humain|v[eé]rification de s[eé]curit[eé]|enable javascript and cookies|cf-chl|cf_chl_opt|cf-challenge|cf-turnstile|cf-browser-verification|challenge-platform|ddos-guard/.test(low);
}

async function browserClearance(cdp, sessionId, url) {
  const cookies = [];
  try {
    const response = await cdp.send("Network.getAllCookies", {}, sessionId, 5000);
    for (const cookie of (Array.isArray(response && response.cookies) ? response.cookies : [])) {
      const row = {
        name: String(cookie && cookie.name || ""),
        value: String(cookie && cookie.value || ""),
        domain: String(cookie && cookie.domain || ""),
        path: String(cookie && cookie.path || "/"),
        secure: Boolean(cookie && cookie.secure),
        httpOnly: Boolean(cookie && cookie.httpOnly),
      };
      if (row.name && row.value && row.domain) cookies.push(row);
      if (cookies.length >= 40) break;
    }
  } catch {}
  if (!cookies.length) {
    try {
      const rawCookie = String(await evaluate(cdp, sessionId, "document.cookie || ''") || "");
      let hostname = "";
      try { hostname = new URL(url).hostname; } catch {}
      for (const part of rawCookie.split(";")) {
        const index = part.indexOf("=");
        if (index <= 0) continue;
        const name = part.slice(0, index).trim();
        const value = part.slice(index + 1).trim();
        if (name && value) cookies.push({ name, value, domain: hostname, path: "/", secure: true, httpOnly: false });
        if (cookies.length >= 40) break;
      }
    } catch {}
  }
  let userAgent = "";
  try { userAgent = String(await evaluate(cdp, sessionId, "navigator.userAgent || ''") || ""); } catch {}
  return { cookies: cookies.slice(0, 40), userAgent };
}

async function browserFetch(request) {
  const url = String(request.url || "");
  const headers = request.headers && typeof request.headers === "object" ? request.headers : {};
  const waitMs = Math.max(2000, Math.min(Number(request.waitMs) || 12000, 60000));
  const context = await ensureBrowser();
  const { cdp, sessionId } = context;
  const extra = {};
  for (const [key, value] of Object.entries(headers)) {
    const name = String(key);
    if (!value || ["user-agent", "host", "content-length"].includes(name.toLowerCase())) continue;
    extra[name] = String(value);
  }
  try { await cdp.send("Network.setExtraHTTPHeaders", { headers: extra }, sessionId); } catch {}
  const started = Date.now();
  try { await cdp.send("Page.navigate", { url }, sessionId, 15000); } catch {}
  const fetchExpression = `(async function(){
    try {
      const r = await fetch(${JSON.stringify(url)}, { method: "GET", credentials: "include", cache: "no-store", headers: ${JSON.stringify(extra)} });
      const ct = r.headers.get("content-type") || "";
      let text = "";
      try { text = await r.text(); } catch (e) {}
      return { ok: r.ok, status: r.status, url: r.url || ${JSON.stringify(url)}, contentType: ct, text: text };
    } catch (e) { return { error: String(e && e.message || e) }; }
  })()`;
  let lastResponse = null;
  let lastClickAt = 0;
  let clickCount = 0;
  let lastClickRect = null;
  let clickStates = [];
  while (Date.now() - started < waitMs) {
    let info = null;
    try {
      info = await evaluate(cdp, sessionId,
        "({title:document.title||'',href:location.href||'',ready:document.readyState||'',text:document.body?String(document.body.innerText||'').slice(0,1500):''})");
    } catch {}
    const title = String(info && info.title || "");
    const bodyText = String(info && info.text || "");
    const pageReady = !info || info.ready === "complete";
    const pageChallenge = isChallengeText(title) || isChallengeText(bodyText);
    if (pageChallenge && pageReady && clickCount < 1 && Date.now() - started >= 2500) {
      lastClickAt = Date.now();
      const clicked = await clickTurnstile(cdp, sessionId, clickCount);
      if (clicked) { clickCount += 1; lastClickRect = clicked; clickStates.push(clicked); }
    }
    if (pageReady && !pageChallenge) {
      try {
        const result = await evaluate(cdp, sessionId, fetchExpression, true);
        if (result && typeof result === "object" && !result.error) {
          const body = String(result.text || "");
          const challengeResponse = [403, 429, 503].includes(Number(result.status))
            || isChallengeText(body.slice(0, 4000));
          lastResponse = {
            ok: !!result.ok && !challengeResponse,
            status: Number(result.status) || 0,
            url: String(result.url || url),
            contentType: String(result.contentType || ""),
            body,
            via: "browser-bypass",
          };
          if (!challengeResponse) {
            const clearance = await browserClearance(cdp, sessionId, url);
            return { ...lastResponse, ...clearance };
          }
        }
      } catch {}
    }
    await sleep(450);
  }
  try {
    const finalDoc = await evaluate(cdp, sessionId,
      "({href:location.href||'',title:document.title||'',html:document.documentElement?document.documentElement.outerHTML:''})");
    if (finalDoc && typeof finalDoc === "object" && finalDoc.html) {
      const html = String(finalDoc.html);
      const head = html.slice(0, 4000);
      const stillChallenge = isChallengeText(finalDoc.title)
        || isChallengeText(head)
        || /just a moment|un instant(?:…|\.{3})|verify you are human|enable javascript and cookies|checking your browser|cf-chl-|attention required/i.test(head);
      if (!stillChallenge && html.length > 500) {
        const clearance = await browserClearance(cdp, sessionId, url);
        return {
          ok: true, status: 200, url: String(finalDoc.href || url),
          contentType: "text/html; charset=utf-8", body: html, via: "browser-bypass",
          ...clearance,
        };
      }
      if (process.env.NIAKVIO_CF_DEBUG_CHALLENGE === "1") {
        let debug = null;
        try {
          debug = await evaluate(cdp, sessionId, `({
            text: document.body ? String(document.body.innerText || '').slice(0, 800) : '',
            frames: Array.from(document.querySelectorAll('iframe')).map(f => { const r = f.getBoundingClientRect(); return { src: String(f.src || '').slice(0, 180), title: String(f.title || ''), x: Math.round(r.left), y: Math.round(r.top), w: Math.round(r.width), h: Math.round(r.height) }; }),
            navigator: { ua: navigator.userAgent, webdriver: String(navigator.webdriver), w: innerWidth, h: innerHeight, vis: document.visibilityState },
            turnstile: typeof window.turnstile,
            resources: performance.getEntriesByType('resource').filter(r => /challenge|turnstile|cdn-cgi/i.test(r.name)).map(r => ({ name: String(r.name).slice(0, 150), duration: Math.round(r.duration), size: r.transferSize || 0, initiator: r.initiatorType })).slice(0, 12),
            shadowFrames: (() => { const out = []; for (const el of document.querySelectorAll('*')) { if (!el.shadowRoot) continue; for (const f of el.shadowRoot.querySelectorAll('iframe')) out.push({ src: String(f.src || '').slice(0, 160), title: String(f.title || '') }); } return out; })(),
            stage: (() => { const el = document.querySelector('#challenge-stage'); return el ? String(el.innerHTML || '').slice(0, 1200) : ''; })(),
          })`);
        } catch {}
        let screenshot = "";
        try {
          const shot = await cdp.send("Page.captureScreenshot", { format: "png" }, sessionId, 15000);
          screenshot = String(shot.data || "");
        } catch {}
        let targets = [];
        try {
          const listed = await cdp.send("Target.getTargets", {}, undefined, 5000);
          targets = (listed.targetInfos || []).map((info) => ({ type: String(info.type || ""), url: String(info.url || "").slice(0, 140) }));
        } catch {}
        return {
          ok: false, status: 200, url: String(finalDoc.href || url),
          contentType: "text/html; charset=utf-8", body: html, via: "browser-bypass",
          error: "cloudflare_challenge_timeout", challengeTitle: String(finalDoc.title || ""),
          challengeText: debug && typeof debug === "object" ? String(debug.text || "") : "",
          challengeFrames: debug && typeof debug === "object" ? debug.frames || [] : [],
          challengeClicks: clickCount,
          challengeClickRect: lastClickRect,
          challengeClickStates: clickStates.slice(0, 4),
          challengeScreenshot: screenshot,
          challengeNavigator: debug && typeof debug === "object" ? debug.navigator || null : null,
          challengeTurnstile: debug && typeof debug === "object" ? debug.turnstile || "" : "",
          challengeTargets: targets,
          challengeResources: debug && typeof debug === "object" ? debug.resources || [] : [],
          challengeShadowFrames: debug && typeof debug === "object" ? debug.shadowFrames || [] : [],
          challengeStage: debug && typeof debug === "object" ? debug.stage || "" : "",
        };
      }
    }
  } catch {}
  if (lastResponse) return lastResponse;
  return { ok: false, status: 0, url, contentType: "", body: "", error: "cloudflare_bypass_timeout", via: "browser-bypass" };
}

async function cleanup() {
  if (!state) return;
  try { state.ws.close(); } catch {}
  try { state.proc.kill("SIGTERM"); } catch {}
  await sleep(150);
  try { state.proc.kill("SIGKILL"); } catch {}
  try { rmSync(state.userDataDir, { recursive: true, force: true }); } catch {}
  state = null;
}

const rl = createInterface({ input: process.stdin, crlfDelay: Infinity });
rl.on("line", (line) => {
  const text = String(line || "").trim();
  if (!text) return;
  chain = chain.then(async () => {
    let request;
    try { request = JSON.parse(text); }
    catch { process.stdout.write(JSON.stringify({ ok: false, status: 0, url: "", contentType: "", body: "", error: "invalid_request_json" }) + "\n"); return; }
    try {
      const result = await browserFetch(request);
      process.stdout.write(JSON.stringify(result) + "\n");
    } catch (error) {
      process.stdout.write(JSON.stringify({
        ok: false, status: 0, url: String(request.url || ""), contentType: "", body: "",
        error: String(error && error.message || error),
      }) + "\n");
    }
  });
});
rl.on("close", () => { chain.finally(() => cleanup().finally(() => process.exit(0))); });
process.on("SIGTERM", () => { cleanup().finally(() => process.exit(0)); });
process.on("SIGINT", () => { cleanup().finally(() => process.exit(0)); });
