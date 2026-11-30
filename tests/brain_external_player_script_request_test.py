#!/usr/bin/env python3
"""Differential execution: old inline V2 cannot extract external script requests."""
from __future__ import annotations
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location("external_script_generator",ROOT/"scripts/adaptive_runtime/runtime_recovery_generator.py")
assert spec and spec.loader
gen=importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)
parent='module.exports={getStreams:async function(){return [{name:"Fixture",url:"https://player.example/watch/fixture",isDirect:false}]}};'
opts={"provider_name":"Synthetic","base_url":"https://provider.example","types":["movie"],
"search_paths":[],"direct_paths":[],"request_recipes":[],
"document_request_mining":True,"scripted_request_mining":True,
"max_pages":8,"max_embeds":6,"max_depth":4,"timeout_ms":3000}
runner=r"""
const vm=require('vm'),fs=require('fs');
const source=fs.readFileSync(process.argv[2],'utf8'),calls=[];
function response(url,type,body,status=200){
 const headers={get:key=>key.toLowerCase()==='content-type'?type:null,getSetCookie:()=>[]};
 return {ok:status>=200&&status<300,status,url,headers,
 text:async()=>String(body),json:async()=>JSON.parse(String(body)),
 clone(){return response(url,type,body,status)}};
}
const sandbox={module:{exports:{}},exports:{},URL,URLSearchParams,AbortController,setTimeout,clearTimeout,
 fetch:async(input,init={})=>{
  const url=String(input),method=String(init.method||'GET'),body=String(init.body||'');
  calls.push({url,method,body,redirect:init.redirect,referer:(init.headers||{}).Referer||''});
  if(url.includes('api.themoviedb.org'))return response(url,'application/json',JSON.stringify({title:'Synthetic Movie',original_title:'Synthetic Movie',release_date:'2020-02-02'}));
  if(url==='https://player.example/watch/fixture')return response(url,'text/html',
   '<html><script src="/assets/player.bundle.js"></script><script src="https://evil.example/evil.js"></script></html>');
  if(url==='https://player.example/assets/player.bundle.js')return response(url,'application/javascript',
   'const mediaRoute="/api/source";const e={post:function(){},get:function(){}};e.post(mediaRoute,{file:"fixture-id",episode:1});e.get("/login");e.post("/comment",{video:"fixture-id"});fetch("https://evil.example/api/source");');
  if(url==='https://player.example/api/source'){
   if(method!=='POST'||body!=='{"file":"fixture-id","episode":1}')return response(url,'application/json','{"error":"wrong-request"}',400);
   return response(url,'application/json','{"source":"https://cdn.example/token/opaque"}');
  }
  if(url==='https://cdn.example/token/opaque')return response(url,'application/vnd.apple.mpegurl',
    '#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\nseg.ts\n#EXT-X-ENDLIST\n');
  if(url.startsWith('https://evil.example')||url.includes('/login')||url.includes('/comment'))throw Error('forbidden target');
  throw Error('unexpected '+method+' '+url);
 }};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:5000});
sandbox.module.exports.getStreams({tmdbId:'11',mediaType:'movie',title:'Synthetic Movie',year:2020})
.then(rows=>process.stdout.write(JSON.stringify({rows,calls})))
.catch(err=>{console.error(err.stack||err);process.exit(1)});
"""
with tempfile.TemporaryDirectory() as directory:
 root=Path(directory)
 runjs=root/"runner.cjs"
 runjs.write_text(runner,encoding="utf-8")
 results={}
 for profile in ("document_request_contract_mining_v2","external_player_script_request_bootstrap_v1"):
  source=gen.apply(parent,{**opts,"new_strategy_id":profile})
  assert "fixture-id" not in source
  module=root/(profile+".cjs")
  module.write_text(source,encoding="utf-8")
  result=subprocess.run(["node",str(runjs),str(module)],cwd=ROOT,text=True,capture_output=True,timeout=25)
  assert result.returncode==0,(profile,result.stdout,result.stderr)
  results[profile]=json.loads(result.stdout)
old=results["document_request_contract_mining_v2"]
new=results["external_player_script_request_bootstrap_v1"]
assert not any(row.get("isDirect") is True or row.get("url","").startswith("https://cdn.example/") for row in old["rows"]),old
assert not any("player.bundle.js" in x["url"] for x in old["calls"]),old
assert len(new["rows"])==1,new
assert new["rows"][0]["url"]=="https://cdn.example/token/opaque",new
assert new["rows"][0]["isDirect"] is True,new
scripts=[x for x in new["calls"] if x["url"].endswith("/assets/player.bundle.js")]
assert len(scripts)==1 and scripts[0]["redirect"]=="manual",new
api=[x for x in new["calls"] if x["url"]=="https://player.example/api/source"]
assert len(api)==1 and api[0]["method"]=="POST",new
assert api[0]["body"]=='{"file":"fixture-id","episode":1}',new
assert api[0]["redirect"]=="manual",new
assert api[0]["referer"]=="https://player.example/watch/fixture",new
assert not any("evil.example" in x["url"] or "/login" in x["url"] or "/comment" in x["url"] for x in new["calls"]),new
print("FIELD_BRAIN_EXTERNAL_SCRIPT_DIFF inline_v2_media=0 external_script_media=1 same_origin=true static_only=true")
