#!/usr/bin/env python3
"""Generic discovered embed-source runtime Lego contract (local Node mocks)."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
PATCH = ROOT / "scripts/provider_patches/embed_source_discovery_runtime_v1.py"
spec = importlib.util.spec_from_file_location("embed_source_discovery_runtime_v1", PATCH)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

assert mod.MANAGED_FIX_ID == "PROVIDER.GENERIC.EMBED_SOURCE_DISCOVERY.RUNTIME.V1"
assert mod.GENERIC_REUSABLE is True
assert "NIAKVIO_EMBED_SOURCE_DISCOVERY_RUNTIME_V1" in mod.WRAPPER
assert mod.WRAPPER.count("function resolve(") == 1

BASE = '/* BEGIN NIAKVIO_PROVIDER */\n"use strict";\nmodule.exports={getStreams:async function(){return []}};\n/* END NIAKVIO_PROVIDER */\n'
options = {
    "provider": "demo",
    "name": "DemoProvider",
    "siteBase": "https://site.test",
    "pageTemplate": "/movies/{tmdbId}?streaming=true",
    "tvPageTemplate": "/tv/{tmdbId}?streaming=true",
    "sourceTemplates": [
        "https://dead.test/embed/movie/{tmdbId}",
        {"template": "https://good.test/player/movie/{tmdbId}", "label": "Good", "language": "VF"},
    ],
    "maxSources": 4,
    "maxStreams": 3,
    "timeoutMs": 4000,
}
compiled_provider = mod.apply(BASE, options=options, context={"provider_id": "demo"})
assert "/* STARTFIX:PROVIDER.GENERIC.EMBED_SOURCE_DISCOVERY.RUNTIME.V1 */" in compiled_provider
assert "/* CLOSEFIX:PROVIDER.GENERIC.EMBED_SOURCE_DISCOVERY.RUNTIME.V1 */" in compiled_provider
again = mod.apply(compiled_provider, options=options, context={"provider_id": "demo"})
assert again.count("/* STARTFIX:PROVIDER.GENERIC.EMBED_SOURCE_DISCOVERY.RUNTIME.V1 */") == 1
assert compiled_provider.rstrip().endswith("/* END NIAKVIO_PROVIDER */")

for bad, message in (
    (dict(options, provider=""), "provider"),
    (dict(options, siteBase=""), "siteBase"),
    (dict(options, sourceTemplates=[]), "sourceTemplates"),
):
    try:
        ctx = {} if bad.get("provider") == "" else {"provider_id": "demo"}
        mod.apply(BASE, options=bad, context=ctx)
    except ValueError as exc:
        assert message in str(exc), exc
    else:
        raise AssertionError("invalid options accepted: " + message)
try:
    mod.apply(BASE, options=options, context={"provider_id": "other"})
except ValueError as exc:
    assert "mismatch" in str(exc), exc
else:
    raise AssertionError("provider mismatch accepted")

scope_spec = importlib.util.spec_from_file_location(
    "provider_materialization_scope", ROOT / "scripts/select_provider_materialization_scope.py"
)
assert scope_spec and scope_spec.loader
scope = importlib.util.module_from_spec(scope_spec)
scope_spec.loader.exec_module(scope)
lego_path = "scripts/provider_patches/embed_source_discovery_runtime_v1.py"
mode, providers, reasons = scope.classify([lego_path], {}, {})
assert mode == "none" and providers == [], (mode, providers, reasons)
assert any(reason.startswith("unused-generic-patch:") for reason in reasons), reasons
overrides = {"provider-overrides.json": {"provider_patches": {"demo": {"provider_lego_scripts": [lego_path]}}}}
mode, providers, reasons = scope.classify([lego_path], {}, overrides)
assert mode == "providers" and providers == ["demo"], (mode, providers, reasons)

harness = r'''
"use strict";
const vm=require("vm");
const compiled=process.argv[2];
function makeResponse(ok,status,url,ct,body){
 return {ok,status,url,headers:{get(k){return String(k).toLowerCase()==="content-type"?ct:null}},async text(){return body||""}};
}
const calls=[];
const state={identityOk:true,sourceCalls:0};
const sandbox={
 module:{exports:{}},exports:{},
 __nuvioMediaContext:{tmdbMetadata:{title:"Fixture Movie"}},
 URL,AbortController,setTimeout,clearTimeout,console,
 fetch:async function(url,opt){
  url=String(url);opt=opt||{};calls.push({url,headers:opt.headers||{}});
  if(url==="https://site.test/movies/1?streaming=true")
   return makeResponse(true,200,url,"text/html","<html><title>"+(state.identityOk?"Fixture Movie":"Wrong Movie")+"</title></html>");
  if(url==="https://dead.test/embed/movie/1")
   return makeResponse(false,404,url,"text/html","");
  if(url==="https://good.test/player/movie/1"){
   state.sourceCalls++;
   return makeResponse(true,200,url,"text/html",'<iframe src="https://good.test/api/player/1"></iframe>');
  }
  if(url==="https://good.test/api/player/1")
   return makeResponse(true,200,url,"application/json",JSON.stringify({src:"https://good.test/watch/1"}));
  if(url==="https://good.test/watch/1")
   return makeResponse(true,200,url,"text/html",'<script>var file="https://cdn.good.test/master.m3u8";</script>');
  if(url==="https://cdn.good.test/master.m3u8")
   return makeResponse(true,200,url,"application/vnd.apple.mpegurl","#EXTM3U\n#EXT-X-STREAM-INF:RESOLUTION=1920x1080\nindex.m3u8");
  return makeResponse(false,404,url,"text/html","");
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(compiled,sandbox,{timeout:15000});
(async()=>{
 const h=sandbox.__niakvioProviderRuntimeResolverV1;
 if(!h||h.provider!=="demo")throw new Error("resolver hook missing");
 const rows=await h.resolve([{tmdbId:"1",mediaType:"movie",canonicalMediaType:"movie"}]);
 if(rows.length!==1)throw new Error("expected one stream: "+JSON.stringify(rows));
 const row=rows[0];
 if(row.url!=="https://cdn.good.test/master.m3u8")throw new Error("wrong stream url");
 if(row.provider!=="demo"||row.title.indexOf("Fixture Movie")<0||row.quality!=="1080p")throw new Error("wrong presentation "+JSON.stringify(row));
 if(row.headers.Referer!=="https://good.test/watch/1")throw new Error("missing terminal referer "+JSON.stringify(row.headers));
 state.identityOk=false;
 const before=state.sourceCalls;
 const wrong=await h.resolve([{tmdbId:"1",mediaType:"movie",canonicalMediaType:"movie"}]);
 if(wrong.length!==0)throw new Error("identity mismatch returned streams");
 if(state.sourceCalls!==before)throw new Error("sources probed after identity mismatch");
 console.log(JSON.stringify({row,calls: calls.length}));
})().catch(e=>{console.error(e.stack||e);process.exit(1)});
'''
with tempfile.TemporaryDirectory(prefix="niakvio-embed-source-") as td:
    path = Path(td) / "probe.cjs"
    path.write_text(harness, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(path), compiled_provider],
        cwd=ROOT, capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    result = json.loads(proc.stdout.strip().splitlines()[-1])
assert result["calls"] >= 6, result

search_options = {
    "provider": "demo",
    "name": "DemoProvider",
    "siteBase": "https://site.test",
    "pageTemplate": "/movies/{tmdbId}?streaming=true",
    "tvPageTemplate": "/tv/{tmdbId}?streaming=true",
    "searchTemplate": "/?s={query}",
    "sourceTemplates": ["https://dead.test/embed/movie/{tmdbId}"],
    "dynamicSources": True,
    "maxSources": 4,
    "maxStreams": 3,
    "timeoutMs": 4000,
}
search_compiled = mod.apply(BASE, options=search_options, context={"provider_id": "demo"})
search_harness = r'''
"use strict";
const vm=require("vm");
const compiled=process.argv[2];
function makeResponse(ok,status,url,ct,body){
 return {ok,status,url,headers:{get(k){return String(k).toLowerCase()==="content-type"?ct:null}},async text(){return body||""}};
}
const calls=[];
const sandbox={
 module:{exports:{}},exports:{},
 __nuvioMediaContext:{tmdbMetadata:{title:"Fixture Search"}},
 URL,AbortController,setTimeout,clearTimeout,console,
 fetch:async function(url,opt){
  url=String(url);calls.push(url);
  if(url.indexOf("https://site.test/?s=")===0)
   return makeResponse(true,200,url,"text/html",'<a href="/genre/action">Action</a><a href="/animes-vf/42-fixture-search.html">Fixture Search VF</a>');
  if(url==="https://site.test/animes-vf/42-fixture-search.html")
   return makeResponse(true,200,url,"text/html",'<html><title>Fixture Search VF</title><a href="https://good.test/player/movie/1">Player</a></html>');
  if(url.indexOf("https://dead.test/")===0)
   return makeResponse(false,404,url,"text/html","");
  if(url==="https://good.test/player/movie/1")
   return makeResponse(true,200,url,"text/html",'<script>var file="https://cdn.good.test/master.m3u8";</script>');
  if(url==="https://cdn.good.test/master.m3u8")
   return makeResponse(true,200,url,"application/vnd.apple.mpegurl","#EXTM3U\n#EXT-X-STREAM-INF:RESOLUTION=1920x1080\nindex.m3u8");
  return makeResponse(false,404,url,"text/html","");
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(compiled,sandbox,{timeout:15000});
(async()=>{
 const h=sandbox.__niakvioProviderRuntimeResolverV1;
 const rows=await h.resolve([{tmdbId:"1",mediaType:"tv",season:1,episode:1}]);
 if(rows.length!==1)throw new Error("expected one dynamic stream: "+JSON.stringify({rows,calls}));
 if(rows[0].url!=="https://cdn.good.test/master.m3u8")throw new Error("wrong stream url");
 if(!calls.some(u=>u.indexOf("https://site.test/?s=")===0))throw new Error("search route not used");
 console.log(JSON.stringify({row:rows[0],calls:calls.length}));
})().catch(e=>{console.error(e.stack||e);process.exit(1)});
'''
with tempfile.TemporaryDirectory(prefix="niakvio-embed-search-") as td:
    path = Path(td) / "probe-search.cjs"
    path.write_text(search_harness, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(path), search_compiled],
        cwd=ROOT, capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    search_result = json.loads(proc.stdout.strip().splitlines()[-1])
assert search_result["row"]["quality"] == "1080p"

print("Generic embed source discovery runtime Lego contract passed")
