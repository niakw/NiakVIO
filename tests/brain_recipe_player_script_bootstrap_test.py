#!/usr/bin/env python3
"""Causal diff: Brain handles owned player-recipe HTML without losing its scripts.

No live network, embedded provider IDs, executable downloaded JavaScript, or
production authority. The fixture requires a POST statically extracted from an
owned external script; a GET of the same endpoint cannot produce media.
"""
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "recipe_player_script_generator",
    ROOT / "scripts/adaptive_runtime/runtime_recovery_generator.py",
)
assert spec and spec.loader
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)
parent = 'module.exports={getStreams:async function(){return []}};'
base = {
    "provider_name": "Synthetic",
    "base_url": "https://provider.example",
    "types": ["movie"],
    "search_paths": [],
    "direct_paths": [],
    "request_recipes": [{
        "origin": "https://provider.example",
        "role": "player",
        "method": "GET",
        "route": "/api/player",
        "response": "html",
        "executable": True,
    }],
    "document_request_mining": True,
    "scripted_request_mining": True,
    "max_pages": 8,
    "max_embeds": 6,
    "max_depth": 4,
    "timeout_ms": 2000,
}
runner = r"""
const fs=require('fs'),vm=require('vm');
const source=fs.readFileSync(process.argv[2],'utf8');
const calls=[],causal={},mode=process.argv[3]||'same-origin';
function response(url,type,body,status=200){
 const headers={get:k=>k.toLowerCase()==='content-type'?type:null,getSetCookie:()=>[]};
 return {ok:status>=200&&status<300,status,url,headers,
  text:async()=>String(body),json:async()=>JSON.parse(String(body)),
  clone(){return response(url,type,body,status)}};
}
const sandbox={module:{exports:{}},exports:{},URL,URLSearchParams,AbortController,
 setTimeout,clearTimeout,fetch:async (input,init={})=>{
  const url=String(input),method=String(init.method||'GET'),body=String(init.body||'');
  calls.push({url,method,body,redirect:init.redirect});
  if(url.includes('api.themoviedb.org'))return response(url,'application/json',
   JSON.stringify({title:'Synthetic Movie',original_title:'Synthetic Movie',release_date:'2020-01-01'}));
  if(url==='https://provider.example/api/player')return response(url,'text/html',
   '<html><script src="'+(mode==='cross-origin'?'https://evil.example/payload.js':'/assets/player-reader.js')+'"></script></html>');
  if(url==='https://provider.example/assets/player-reader.js')return response(url,'application/javascript',
   'const path="/api/source";fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({media:"fixture-video"})});fetch("/login");fetch("https://evil.example/private");');
  if(url==='https://provider.example/api/source'){
   if(method!=='POST'||body!=='{"media":"fixture-video"}')return response(url,'application/json','{"error":"wrong-method"}',405);
   return response(url,'application/json','{"source":"https://media.example/token/opaque"}');
  }
  if(url==='https://media.example/token/opaque')return response(url,'application/vnd.apple.mpegurl',
   '#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\npart.ts\n#EXT-X-ENDLIST\n');
  if(url.startsWith('https://evil.example')||url.includes('/login'))throw Error('forbidden-request');
  return response(url,'text/plain','not found',404);
 }};
sandbox.globalThis=sandbox;
sandbox.__nuvioBrainCausalEvent=n=>{causal[n]=(causal[n]||0)+1};
vm.runInNewContext(source,sandbox,{timeout:5000});
sandbox.module.exports.getStreams({tmdbId:'101',mediaType:'movie',title:'Synthetic Movie',year:2020})
 .then(rows=>process.stdout.write(JSON.stringify({rows,calls,causal})))
 .catch(err=>{console.error(err.stack||err);process.exit(1)});
"""
with tempfile.TemporaryDirectory() as td:
    folder = Path(td)
    runner_path = folder / "runner.cjs"
    runner_path.write_text(runner, encoding="utf-8")
    outputs = {}
    for profile in (
        "document_request_contract_mining_v2",
        "external_player_script_request_bootstrap_v1",
    ):
        js = generator.apply(parent, {**base, "new_strategy_id": profile})
        assert "fixture-video" not in js
        file_path = folder / (profile + ".cjs")
        file_path.write_text(js, encoding="utf-8")
        for mode in ("same-origin", "cross-origin"):
            check = subprocess.run(
                ["node", str(runner_path), str(file_path), mode],
                cwd=ROOT, capture_output=True, text=True, timeout=30,
            )
            assert check.returncode == 0, (profile, mode, check.stderr[:400])
            outputs[profile, mode] = json.loads(check.stdout)
    old = outputs["document_request_contract_mining_v2", "same-origin"]
    now = outputs["external_player_script_request_bootstrap_v1", "same-origin"]
    blocked = outputs["external_player_script_request_bootstrap_v1", "cross-origin"]
    terminal = "https://media.example/token/opaque"
    assert not any(row.get("url") == terminal for row in old["rows"]), old
    assert len([r for r in now["rows"] if r.get("url") == terminal and r.get("isDirect")]) == 1, now
    assert not any(row.get("url") == terminal for row in blocked["rows"]), blocked
    assert sum(1 for c in now["calls"] if c["url"] == "https://provider.example/assets/player-reader.js") == 1, now
    posts = [c for c in now["calls"] if c["url"] == "https://provider.example/api/source"]
    assert len(posts) == 1 and posts[0]["method"] == "POST", now
    assert posts[0]["body"] == '{"media":"fixture-video"}', posts
    assert now["causal"].get("external_script_fetch_attempted", 0) >= 1, now
    assert now["causal"].get("external_script_request_executed", 0) >= 1, now
    assert not any("evil.example" in c["url"] or "/login" in c["url"]
                   for value in outputs.values() for c in value["calls"]), outputs
    print(
        "FIELD_BRAIN_RECIPE_PLAYER_SCRIPT "
        "old_media=0 new_media=1 player_recipe_html=true "
        "same_origin_script=true static_post=true cross_origin_blocked=true "
        "raw_js_executed=false native_playback=false publication=false"
    )
