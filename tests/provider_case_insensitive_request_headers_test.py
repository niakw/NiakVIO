#!/usr/bin/env python3
"""Actual generated ProviderBase bytes: case-insensitive HTTP header precedence."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("provider_base_store", ROOT / "scripts/provider_base_store.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
generated = mod.build_clean_provider_seed(
    "synthetic",
    {"name": "Synthetic", "supportedTypes": ["movie", "tv"]},
    known_site="https://public.test",
    provider_model={"strategy": "html_scraper", "officialSite": "https://public.test"},
).decode("utf-8")
marker = "NIAKVIO_PROVIDER_CASE_INSENSITIVE_REQUEST_HEADERS_V21_1"
assert generated.count(marker) == 1
correct = '''  requestOptions.headers = _requestHeadersCasefold({
    "Accept": "application/json,text/html,application/xhtml+xml,text/plain,*/*",
    "User-Agent": "Mozilla/5.0 NiakVIO/3"
  }, requestOptions.headers || {});'''
previous = correct.replace("_requestHeadersCasefold(", "Object.assign(", 1)
assert generated.count(correct) == 1
old = generated.replace(correct, previous, 1)
old = old.replace("      let normalizedValue = value;\n      // HTTP Origin is a serialized origin, not a document URL. Some learned\n      // request recipes carry a trailing \"/\" which browsers never send.\n      // Normalize only an exact root URL; never silently strip a path/query.\n      if (key === \"origin\" && typeof value === \"string\") {\n        try {\n          const candidate = new URL(_text(value));\n          if (/^https?:$/.test(candidate.protocol) &&\n              (candidate.pathname === \"/\" || candidate.pathname === \"\") &&\n              !candidate.search && !candidate.hash &&\n              !candidate.username && !candidate.password) {\n            normalizedValue = candidate.origin;\n          }\n        } catch (_) {}\n      }\n      out[name] = normalizedValue;\n      names[key] = name;", "      out[name] = value;\n      names[key] = name;", 1)
assert 'const headers = _requestHeadersCasefold(extraHeaders || {}, referer ? { Referer: referer } : {});' in generated

runner = r"""
const fs=require("node:fs"),vm=require("node:vm");
const code=fs.readFileSync(process.argv[2],"utf8");
const received=[];
const sandbox={
 module:{exports:{}},exports:{}, URL, URLSearchParams, Headers,
 Date, Promise, AbortController, setTimeout, clearTimeout,
 fetch:async(url,init)=>{
   const headers=new Headers(init.headers||{});
   received.push(Object.fromEntries(headers));
   return {ok:true,status:200,url:String(url),headers:new Headers({"content-type":"text/plain"}),
           text:async()=>""};
 }
};
sandbox.globalThis=sandbox;
const model={providerId:"synthetic",displayName:"Synthetic",supportedTypes:["movie","tv"],
  outputUrlHostRewrites:[],outputLanguageRules:[],routes:[]};
vm.runInNewContext(code+"\nconst NIAKVIO_PROVIDER_MODEL="+JSON.stringify(model)+";\nglobalThis.__proof={_fetch,_streams};",sandbox,{timeout:5000});
(async()=>{
 await sandbox.__proof._fetch("https://public.test/detail",{
  headers:{"accept":"text/html,application/xhtml+xml","user-agent":"Mozilla TestAgent",
   "Referer":"https://old.test/","referer":"https://new.test/page",
   "Origin":"https://old.test","origin":"https://new.test",
   "Accept-Language":"fr-FR,fr;q=0.9","X-Custom":"live"}
 });
 await sandbox.__proof._fetch("https://public.test/hls",{
  headers:{"Origin":"https://catalogue.test/","Referer":"https://catalogue.test/series"}
 });
 const rows=sandbox.__proof._streams(["https://media.test/clip.mp4"],
  "https://player.test/watch",{"referer":"https://stale.test/","Origin":"https://old.test","origin":"https://new.test"});
 const rootRows=sandbox.__proof._streams(["https://media.test/episode.m3u8"],
  "https://player.test/watch",{"Origin":"https://player.test/"});
 process.stdout.write(JSON.stringify({
  request:received[0],hls:received[1],
  player:Object.fromEntries(new Headers(rows[0].headers||{})),
  playerRoot:Object.fromEntries(new Headers(rootRows[0].headers||{}))
 }));
})().catch(e=>{console.error(e.stack||e);process.exit(1)});
"""
with tempfile.TemporaryDirectory(prefix="provider-http-casefold-") as directory:
    folder = Path(directory)
    source = folder / "source.cjs"
    baseline = folder / "baseline.cjs"
    script = folder / "runner.cjs"
    source.write_text(generated, encoding="utf-8")
    baseline.write_text(old, encoding="utf-8")
    script.write_text(runner, encoding="utf-8")
    subprocess.run(["node", "--check", str(source)], cwd=ROOT, check=True, timeout=15)

    def run(file: Path) -> dict:
        proc = subprocess.run(
            ["node", str(script), str(file)], cwd=ROOT,
            capture_output=True, text=True, timeout=20,
        )
        assert proc.returncode == 0, (proc.stdout, proc.stderr)
        return json.loads(proc.stdout)

    before, after = run(baseline), run(source)
    assert "," in before["request"]["user-agent"], before
    assert "Mozilla/5.0 NiakVIO/3" in before["request"]["user-agent"]
    assert before["request"]["referer"].count("https://") == 2, before
    assert after["request"]["accept"] == "text/html,application/xhtml+xml", after
    assert after["request"]["user-agent"] == "Mozilla TestAgent", after
    assert after["request"]["referer"] == "https://new.test/page", after
    assert after["request"]["origin"] == "https://new.test", after
    assert after["request"]["accept-language"] == "fr-FR,fr;q=0.9", after
    assert after["request"]["x-custom"] == "live", after
    assert after["player"]["referer"] == "https://player.test/watch", after
    assert after["player"]["origin"] == "https://new.test", after
    assert before["hls"]["origin"] == "https://catalogue.test/", before
    assert after["hls"]["origin"] == "https://catalogue.test", after
    assert before["playerRoot"]["origin"] == "https://player.test/", before
    assert after["playerRoot"]["origin"] == "https://player.test", after
    print("ProviderBase actual-JS HTTP headers: old duplicate -> new exact values; playback context last-wins, root Origin normalized; 8 controls passed")
