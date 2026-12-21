#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from provider_blocker_taxonomy import blocker_queues, classify_provider


def load_module(name: str, relative: str):
    path = ROOT / relative
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


taxonomy_evidence = {
    "providers": {
        "cloud": {
            "blockerClass": "cloudflare-challenge",
            "evidence": ["HTTP 403 Just a moment"],
        },
        "wasm": {
            "blockerClass": "client-js-wasm",
            "evidence": ["protected client module"],
        },
        "protocol": {
            "blockerClass": "site-antibot-protocol",
            "evidence": ["SHA-256 proof-of-work challenge"],
        },
    }
}
assert classify_provider("cloud", {}, blocker_evidence=taxonomy_evidence)["blockerHandler"] == "cloudflare-bypass"
assert classify_provider("wasm", {}, blocker_evidence=taxonomy_evidence)["blockerHandler"] == "client-runtime-adapter"
assert classify_provider("protocol", {}, blocker_evidence=taxonomy_evidence)["blockerHandler"] == "protocol-session-adapter"
assert classify_provider(
    "waf-row", {"brainCheckRequired": True}, waf_evidence={
        "rows": [{"provider": "waf-row", "challenge": "cloudflare", "lane": "movie", "fetchStatus": 403, "outcome": "challenged"}]
    },
)["blockerClass"] == "cloudflare-challenge"
queues = blocker_queues([
    {"provider": "cloud", "blockerClass": "cloudflare-challenge", "brainCheckRequired": True, "status": "NO PROOF"},
    {"provider": "off", "blockerClass": "cloudflare-challenge", "brainCheckRequired": True, "status": "DISABLED"},
])
assert queues["cloudflare-challenge"] == ["cloud"], queues
assert queues["client-js-wasm"] == [], queues

status = {
    "runId": "blocker-run",
    "triggerSha": "abc123456789",
    "providerCount": 3,
    "counts": {"NO PROOF": 1, "HARNESS MISMATCH": 1, "CHAIN REACHED": 1},
    "symptomaticProviders": ["cloud", "wasm", "protocol"],
    "brainQueue": ["cloud", "wasm", "protocol"],
    "repairQueue": [],
    "authorityRediscoveryQueue": ["cloud", "wasm", "protocol"],
    "authorityBlockedQueue": ["cloud", "wasm", "protocol"],
    "environmentQueue": [],
    "lifecycleDisabledQueue": [],
    "blockerCounts": {
        "cloudflare-challenge": 1, "client-js-wasm": 1,
        "site-antibot-protocol": 1, "upstream-network": 0, "none": 0,
    },
    "blockerQueues": {
        "cloudflare-challenge": ["cloud"],
        "client-js-wasm": ["wasm"],
        "site-antibot-protocol": ["protocol"],
    },
    "providers": [
        {
            "provider": "cloud", "status": "HARNESS MISMATCH", "color": "🟧",
            "statusRepairEligible": False, "repairEligible": False,
            "authorityRepairEligible": False, "authorityAction": "REDISCOVER_SEARCH",
            "authorityClass": "unproven-direct-candidate", "brainCheckRequired": True,
            "declaredLanes": ["movie"], "currentVerifiedLanes": [], "dominantIssue": "provider_waf_challenge",
            "evidenceDepth": ["movie=none"], "latestLaneVerdicts": ["movie=no_streams/provider_waf_challenge"],
            "searchProgress": [], "historicalProof": [], "candidateProof": [], "routeProof": [],
            "action": "domain rediscovery", "testedThisRun": True, "harnessTransportClass": "native-policy-reachable",
            "blockerClass": "cloudflare-challenge", "blockerLabel": "Cloudflare challenge",
            "blockerHandler": "cloudflare-bypass", "blockerStrategy": "cloudflare_browser_bypass_v1",
            "blockerAction": "use cloudflare bypass", "blockerEvidence": ["HTTP 403 Just a moment"],
            "blockerSource": "provider-blocker-evidence",
        },
        {
            "provider": "wasm", "status": "NO PROOF", "color": "🔵",
            "statusRepairEligible": True, "repairEligible": False,
            "authorityRepairEligible": False, "authorityAction": "REDISCOVER_SEARCH",
            "authorityClass": "unproven-direct-candidate", "brainCheckRequired": True,
            "declaredLanes": ["movie"], "currentVerifiedLanes": [], "dominantIssue": "provider_network_zero_result",
            "evidenceDepth": ["movie=lookup_only"], "latestLaneVerdicts": ["movie=no_streams/provider_network_zero_result"],
            "searchProgress": [], "historicalProof": [], "candidateProof": [], "routeProof": [],
            "action": "domain rediscovery", "testedThisRun": True,
            "blockerClass": "client-js-wasm", "blockerLabel": "Client JS/WASM encryption",
            "blockerHandler": "client-runtime-adapter", "blockerStrategy": "client_js_wasm_runtime_adapter_v1",
            "blockerAction": "extract client runtime contract", "blockerEvidence": ["protected client module"],
            "blockerSource": "provider-blocker-evidence",
        },
        {
            "provider": "protocol", "status": "CHAIN REACHED", "color": "🟣",
            "statusRepairEligible": True, "repairEligible": False,
            "authorityRepairEligible": False, "authorityAction": "REDISCOVER_SEARCH",
            "authorityClass": "unproven-direct-candidate", "brainCheckRequired": True,
            "declaredLanes": ["movie"], "currentVerifiedLanes": [], "dominantIssue": "provider_network_http_error",
            "evidenceDepth": ["movie=chain_reached"], "latestLaneVerdicts": ["movie=no_streams/provider_network_http_error"],
            "searchProgress": [], "historicalProof": [], "candidateProof": [], "routeProof": [],
            "action": "domain rediscovery", "testedThisRun": True,
            "blockerClass": "site-antibot-protocol", "blockerLabel": "Site anti-bot protocol",
            "blockerHandler": "protocol-session-adapter", "blockerStrategy": "site_antibot_protocol_adapter_v1",
            "blockerAction": "reproduce site protocol", "blockerEvidence": ["SHA-256 proof-of-work"],
            "blockerSource": "provider-blocker-evidence",
        },
    ],
}
state_renderer = load_module("blocker_state_renderer", "scripts/render_provider_census_status_from_state.py")
text = state_renderer.render(status)
assert "## Blocking layers" in text and "Blocking layers (routing only, not playback proof)" in text, text
assert "Handler `cloudflare-bypass` / `cloudflare_browser_bypass_v1`" in text, text
assert "Handler `client-runtime-adapter` / `client_js_wasm_runtime_adapter_v1`" in text, text
assert "Handler `protocol-session-adapter` / `site_antibot_protocol_adapter_v1`" in text, text
assert "Cloudflare challenge → cloudflare-bypass" in text, text
assert "Client JS/WASM encryption → client-runtime-adapter" in text, text
assert "Site anti-bot protocol → protocol-session-adapter" in text, text

brain = load_module("blocker_brain_repair", "scripts/run_provider_brain_repair.py")
assert brain.census_queue(status, include_environment=False) == {"cloud", "wasm", "protocol"}
with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    status_path = td / "status.json"
    status_path.write_text(json.dumps(status), encoding="utf-8")
    overrides_path = td / "overrides.json"
    overrides_path.write_text(json.dumps({
        "provider_patches": {
            pid: {"source_runtime_family": "site-html"}
            for pid in ("cloud", "wasm", "protocol")
        },
        "provider_capabilities": {
            pid: {"strategy": "html_scraper"}
            for pid in ("cloud", "wasm", "protocol")
        },
    }), encoding="utf-8")
    empty_census = td / "empty.json"
    empty_census.write_text(json.dumps({"rows": []}), encoding="utf-8")
    batch_path = td / "batch.json"
    subprocess.run([
        sys.executable, str(ROOT / "scripts/build_provider_repair_batch_plan.py"),
        "--status", str(status_path), "--sharded-census", str(empty_census),
        "--overrides", str(overrides_path), "--output", str(batch_path),
    ], check=True, capture_output=True, text=True)
    batch = json.loads(batch_path.read_text(encoding="utf-8"))
    scopes = {group["repairScope"]: group for group in batch["groups"]}
    assert scopes["cloudflare-bypass"]["providers"] == ["cloud"], scopes
    assert scopes["cloudflare-bypass"]["blockerClass"] == "cloudflare-challenge", scopes
    assert scopes["client-runtime-adapter"]["providers"] == ["wasm"], scopes
    assert scopes["protocol-session-adapter"]["providers"] == ["protocol"], scopes
    exec_path = td / "exec.json"
    subprocess.run([
        sys.executable, str(ROOT / "scripts/build_provider_execution_plan.py"),
        "--batch-plan", str(batch_path), "--status", str(status_path), "--output", str(exec_path),
    ], check=True, capture_output=True, text=True)
    plan = json.loads(exec_path.read_text(encoding="utf-8"))
    routes = {row["repairScope"]: row for row in plan["executions"]}
    for scope, strategy in (
        ("cloudflare-bypass", "cloudflare_browser_bypass_v1"),
        ("client-runtime-adapter", "client_js_wasm_runtime_adapter_v1"),
        ("protocol-session-adapter", "site_antibot_protocol_adapter_v1"),
    ):
        route = routes[scope]
        assert route["lane"] == "BRAIN_LEARNING", route
        assert route["dispatchAllowed"] is True, route
        assert route["queueConsistent"] is True, route
        assert route["mutatesProduction"] is False, route
        assert route["strategyBlueprint"] == strategy, route
    # Classification never grants publication, identity proof or repair authority.
    assert all(row.get("repairEligible") is False for row in status["providers"])
    assert plan["blockedExecutionCount"] == 0, plan
    learning_queue = load_module("blocker_learning_queue", "scripts/run_brain_learning_queue.py")
    owned, authority = learning_queue.brain_owned_current_repair_providers(batch, status)
    assert set(owned) == {"cloud", "wasm", "protocol"}, (owned, authority)
    assert authority == "current-census-causal-execution-plan"

# Runtime Cloudflare clearance bridge: only the classified Cloudflare layer is
# admitted, cookies are bounded to the provider host, and the worker injects
# them without touching identity/publication gates.
clearance = load_module("blocker_cloudflare_clearance", "scripts/cloudflare_runtime_clearance.py")
assert clearance.provider_needs_cloudflare_bypass("cloud", status=status) is True
assert clearance.provider_needs_cloudflare_bypass("wasm", status=status) is False
waf_only_status = {"providers": {
    "wafonly": {
        "provider": "wafonly",
        "dominantIssue": "provider_waf_challenge×2",
        "latestLaneVerdicts": ["movie=no_streams/provider_waf_challenge"],
    },
    "plain": {
        "provider": "plain",
        "dominantIssue": "provider_network_http_error",
        "latestLaneVerdicts": ["movie=no_streams/provider_network_http_error"],
    },
}}
assert clearance.provider_needs_cloudflare_bypass("wafonly", status=waf_only_status) is True
assert clearance.provider_needs_cloudflare_bypass("plain", status=waf_only_status) is False
assert clearance.official_site_url("cloud", overrides={
    "provider_patches": {"cloud": {"official_site": "https://www.cloud.example"}},
}, hubs={}) == "https://www.cloud.example"


class FakeCloudflareFetcher:
    closed = False

    def fetch(self, url):
        return {
            "ok": True,
            "status": 200,
            "url": "https://www.cloud.example/home",
            "cookies": [
                {"name": "cf_clearance", "value": "token123", "domain": ".cloud.example", "path": "/", "secure": True},
                {"name": "path_cookie", "value": "api", "domain": "www.cloud.example", "path": "/api", "secure": True},
                {"name": "foreign", "value": "other", "domain": ".other.example", "path": "/", "secure": True},
                {"name": "bad", "value": "a;b", "domain": "cloud.example", "path": "/", "secure": True},
            ],
            "userAgent": "SyntheticClearanceUA/1.0",
            "via": "browser-bypass",
        }

    def close(self):
        self.closed = True


overrides = {"provider_patches": {"cloud": {"official_site": "https://www.cloud.example"}}}
fake = FakeCloudflareFetcher()
cleared = clearance.acquire_cloudflare_clearance("cloud", status=status, overrides=overrides, hubs={}, fetcher_factory=lambda: fake)
assert cleared["status"] == "cleared", cleared
assert fake.closed is True
assert cleared["userAgent"] == "SyntheticClearanceUA/1.0"
assert [row["name"] for row in cleared["cookies"]] == ["cf_clearance", "path_cookie"], cleared
assert clearance.acquire_cloudflare_clearance("wasm", status=status, overrides=overrides, hubs={})["status"] == "not-needed"
assert clearance.acquire_cloudflare_clearance("unknown", status=status, overrides=overrides, hubs={})["status"] == "not-needed"

with tempfile.TemporaryDirectory() as td:
    td = Path(td)
    clearance_path = clearance.write_clearance_file({"cloud": cleared, "failed": {"status": "bypass-failed"}})
    assert (clearance_path.stat().st_mode & 0o777) == 0o600
    payload = json.loads(clearance_path.read_text(encoding="utf-8"))
    assert set(payload["providers"]) == {"cloud"}, payload
    assert payload["providers"]["cloud"]["cookies"][0]["name"] == "cf_clearance"
    clearance_path.unlink()

    provider_path = td / "cloud.js"
    provider_path.write_text(
        "module.exports={getStreams:async function(){const c=encodeURIComponent(String(globalThis.__NUVIO_PROVIDER_CONTEXT__&&globalThis.__NUVIO_PROVIDER_CONTEXT__.cloudflareClearance));"
        "const argv=encodeURIComponent(String(process.argv[4]));const env=encodeURIComponent(String(process.env.NUVIO_CLOUDFLARE_CLEARANCE_FILE));"
        "const a=await fetch('https://www.cloud.example/api/x?ctx='+c+'&argv='+argv+'&env='+env);"
        "await a.text();const b=await fetch('https://cdn.example/file');await b.text();return [];}};\n",
        encoding="utf-8",
    )
    out_path = td / "captured.json"
    runner_path = td / "runner.cjs"
    runner_path.write_text(r'''
const fs = require('fs');
const dns = require('node:dns');
dns.promises.lookup = async () => [{ address: '93.184.216.34', family: 4 }];
const calls = [];
let docCookie = '';
globalThis.fetch = async (url, init = {}) => {
  const plain = {};
  const headers = init.headers || {};
  if (typeof headers.forEach === 'function') headers.forEach((v, k) => { plain[String(k).toLowerCase()] = String(v); });
  else for (const [k, v] of Object.entries(headers)) plain[String(k).toLowerCase()] = String(v);
  calls.push({ url: String(url), cookie: plain.cookie || '', ua: plain['user-agent'] || '', docCookie: globalThis.document ? globalThis.document.cookie : '' });
  fs.writeFileSync(process.env.CAPTURE_PATH, JSON.stringify(calls));
  return new Response(JSON.stringify({ ok: true }), { status: 200, headers: { 'content-type': 'application/json' } });
};
const workerPath = process.env.WORKER_PATH;
process.argv = [process.execPath, workerPath, process.env.PROVIDER_PATH, process.env.FIXTURE_JSON, process.env.CONTEXT_JSON];
require(workerPath);
''', encoding="utf-8")
    import os
    env = os.environ.copy()
    env.update({
        "CAPTURE_PATH": str(out_path),
        "WORKER_PATH": str(ROOT / "scripts/provider_worker.cjs"),
        "PROVIDER_PATH": str(provider_path),
        "FIXTURE_JSON": json.dumps({"tmdbId": "1", "mediaType": "movie", "title": "Fixture", "year": 2020}),
        "CONTEXT_JSON": json.dumps({
            "providerId": "cloud",
            "cloudflareClearance": {
                "status": "cleared",
                "provider": "cloud",
                "siteUrl": "https://www.cloud.example",
                "userAgent": "SyntheticClearanceUA/1.0",
                "cookies": cleared["cookies"],
            },
        }),
    })
    completed = subprocess.run(["node", str(runner_path)], env=env, capture_output=True, text=True, timeout=30)
    assert completed.returncode == 0, completed.stderr
    calls = json.loads(out_path.read_text(encoding="utf-8"))
    assert len(calls) == 2, calls
    first, second = calls
    assert first["url"].startswith("https://www.cloud.example/api/x?ctx=undefined"), first
    assert "token123" not in first["url"], first
    assert "cloudflareClearance" not in first["url"], first
    assert "env=undefined" in first["url"], first
    assert "cf_clearance=token123" in first["cookie"], first
    assert "path_cookie=api" in first["cookie"], first
    assert "foreign" not in first["cookie"] and "bad=" not in first["cookie"], first
    assert first["ua"] == "SyntheticClearanceUA/1.0", first
    assert "cf_clearance=token123" in first["docCookie"], first
    assert second["url"] == "https://cdn.example/file", second
    assert second["cookie"] == "", second

    # Command wrapper: clearance goes only through a temporary 0600 file and is
    # removed after the child exits. Exit status is preserved.
    wrapper = load_module("blocker_clearance_wrapper", "scripts/run_with_cloudflare_clearance.py")
    wrapper.provider_needs_cloudflare_bypass = lambda provider: True
    wrapper.acquire_clearances = lambda ids, **kwargs: {"cloud": cleared}
    child_output = td / "child-clearance.json"
    child_code = (
        "import json,os,pathlib; "
        "p=os.environ.get('NUVIO_CLOUDFLARE_CLEARANCE_FILE',''); "
        f"pathlib.Path({str(child_output)!r}).write_text("
        "json.dumps({'path':p,'exists':bool(p) and pathlib.Path(p).is_file()}))"
    )
    rc = wrapper.main(["--provider", "cloud", "--", sys.executable, "-c", child_code])
    assert rc == 0, rc
    child_data = json.loads(child_output.read_text(encoding="utf-8"))
    assert child_data["exists"] is True, child_data
    assert not Path(child_data["path"]).exists(), child_data
    rc = wrapper.main(["--provider", "cloud", "--", sys.executable, "-c", "raise SystemExit(7)"])
    assert rc == 7, rc
print("provider blocker taxonomy and Brain routing contract passed")
