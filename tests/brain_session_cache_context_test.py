#!/usr/bin/env python3
"""Execution proof: generated Brain reader must not reuse anonymous HTML after session bootstrap."""
from __future__ import annotations

import importlib.util
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "generated_session_reader", ROOT / "scripts/adaptive_runtime/runtime_recovery_generator.py"
)
assert spec is not None and spec.loader is not None
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)

parent = 'module.exports={getStreams:async function(){return []}};'
generated = generator.apply(parent, {
    "provider_name": "SessionFixture",
    "base_url": "https://provider.example",
    "types": ["movie"],
    "search_paths": [],
    "direct_paths": [],
    "request_recipes": [],
    "max_pages": 2,
    "max_embeds": 2,
    "timeout_ms": 2000,
})
# Test-only instrumentation: expose the exact generated reader, not a copied
# imitation. This is absent from every published/runtime provider.
anchor = "function args(a){"
assert generated.count(anchor) == 1
generated = generated.replace(anchor, "g.__testSessionReq=req;\n" + anchor, 1)

runner = r"""
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(process.argv[2], "utf8");
const calls = [];
function reply(url, body, setCookies = []) {
  return {
    ok: true, status: 200, url,
    headers: {
      get(k) { return String(k).toLowerCase() === "content-type" ? "text/html" : null; },
      getSetCookie() { return setCookies; },
    },
    text: async () => body,
    json: async () => JSON.parse(body),
  };
}
const sandbox = {
  module: {exports: {}}, exports: {},
  URL, URLSearchParams, AbortController, setTimeout, clearTimeout,
  fetch: async (url, opts = {}) => {
    url = String(url);
    const cookie = (opts.headers || {}).Cookie || "";
    calls.push({url, hasSession: cookie.includes("session=ready"), hasHoster: cookie.includes("hoster=own")});
    if (url === "https://provider.example/private") {
      return reply(url, cookie.includes("session=ready") ? "authenticated" : "anonymous");
    }
    if (url === "https://provider.example/bootstrap") {
      return reply(url, "session-open", ["session=ready; Path=/; HttpOnly"]);
    }
    if (url === "https://partner.example/embed") {
      return reply(url, cookie.includes("session=ready") ? "leaked-provider-session" : "partner-anonymous");
    }
    if (url === "https://partner.example/login") {
      return reply(url, "partner-bootstrap", ["hoster=own; Path=/; HttpOnly"]);
    }
    if (url === "https://partner.example/play") {
      return reply(url, cookie.includes("hoster=own") && !cookie.includes("session=ready")
        ? "partner-authenticated" : "wrong-cookie-scope");
    }
    throw new Error("unexpected request");
  },
};
sandbox.globalThis = sandbox;
vm.runInNewContext(source, sandbox, {timeout: 5000});
const req = sandbox.__testSessionReq;
assert.equal(typeof req, "function", "exact generated reader was not instrumented");
(async () => {
  const ref = "https://provider.example/";
  const url = "https://provider.example/private";
  const first = await req(url, false, ref);
  const anonymousCached = await req(url, false, ref);
  assert.equal(first.body, "anonymous");
  assert.equal(anonymousCached.body, "anonymous");
  assert.equal(calls.filter(c => c.url === url).length, 1, "anonymous cache should still work");
  const boot = await req("https://provider.example/bootstrap", false, ref);
  assert.equal(boot.body, "session-open");
  const after = await req(url, false, ref);
  assert.equal(after.body, "authenticated", "stale anonymous cache poisoned the session");
  const secondSessionRead = await req(url, false, ref);
  assert.equal(secondSessionRead.body, "authenticated");
  const privateCalls = calls.filter(c => c.url === url);
  assert.equal(privateCalls.length, 3, "session-scoped reads must bypass anonymous cache");
  assert.equal(privateCalls[0].hasSession, false);
  assert.equal(privateCalls[1].hasSession, true);
  assert.equal(privateCalls[2].hasSession, true);
  // Source cookies must not be sent to a different video host, even though
  // Referer points at the source. The player host's own session must survive.
  const partner = await req("https://partner.example/embed", false, ref);
  assert.equal(partner.body, "partner-anonymous", "source cookies leaked to a third-party player");
  const partnerBoot = await req("https://partner.example/login", false, ref);
  assert.equal(partnerBoot.body, "partner-bootstrap");
  const player = await req("https://partner.example/play", false, ref);
  assert.equal(player.body, "partner-authenticated", "player's own cookie must be retained");
  const partnerCalls = calls.filter(c => c.url.startsWith("https://partner.example/"));
  assert.equal(partnerCalls.length, 3);
  assert(partnerCalls.every(c => !c.hasSession), "a source cookie crossed video-host origins");
  assert.equal(partnerCalls[2].hasHoster, true);
  console.log("Generated reader session cache differential: passed; no media playback asserted");
})().catch(err => {console.error(err.stack || err); process.exitCode = 1;});
"""

with tempfile.TemporaryDirectory(prefix="niakvio-session-cache-") as directory:
    folder = Path(directory)
    source_path = folder / "generated.cjs"
    runner_path = folder / "runner.cjs"
    source_path.write_text(generated, encoding="utf-8")
    runner_path.write_text(runner, encoding="utf-8")
    run = subprocess.run(
        ["node", str(runner_path), str(source_path)],
        cwd=ROOT, capture_output=True, text=True, timeout=20, check=False,
    )
    assert run.returncode == 0, (run.stdout, run.stderr)
    assert "session cache differential: passed" in run.stdout, run.stdout
    print(run.stdout.strip())
