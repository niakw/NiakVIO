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
const source=fs.readFileSync(process.argv[2],'utf8'),calls=[],causal={},mode=process.argv[3]||'success';
function response(url,type,body,status=200,extra={}){
 const headers={get:key=>key.toLowerCase()==='content-type'?type:(extra[key.toLowerCase()]||null),getSetCookie:()=>[]};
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
   mode==='inline-module' ? `<html><script type="module">const decoy="import('/assets/decoy.js')";/* import "/assets/nope.js" */import { play } from "/assets/player.bundle.js"; import("https://evil.example/evil.js");</script></html>`
   : mode==='inline-decoy' ? `<html><script>const decoy="import('/assets/player.bundle.js')";/* import "/assets/player.bundle.js" */</script></html>`
   : '<html><script data-expr="1 > 0" src="/assets/player.bundle.js"></script><script src="https://evil.example/evil.js"></script></html>');
  if(url==='https://player.example/assets/player.bundle.js'&&mode.startsWith('script-large-range')){
   const script='const mediaRoute="/api/source";const e={post:function(){},get:function(){}};e.post(mediaRoute,{file:"fixture-id",episode:1});';
   const range=init.headers&&init.headers.Range;
   if(!range)return response(url,'application/javascript','',200,{'content-length':'200000'});
   const chunk=script+' '.repeat(131072-script.length);
   if(mode==='script-large-range-ignored')return response(url,'application/javascript',chunk,200);
   if(mode==='script-large-range-invalid')return response(url,'application/javascript',chunk,206,{'content-range':'bytes 0-131070/200000','content-length':'131072'});
   return response(url,'application/javascript',chunk,206,{'content-range':'bytes 0-131071/200000','content-length':'131072'});
  }
  if(url==='https://player.example/assets/player.bundle.js'&&mode==='script-404')return response(url,'application/javascript','',404);
  if(url==='https://player.example/assets/player.bundle.js'&&mode==='script-type')return response(url,'application/octet-stream','var file="/api/source"');
  if(url==='https://player.example/assets/player.bundle.js'&&mode==='script-oversize')return response(url,'application/javascript','X'.repeat(131073));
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
sandbox.__nuvioBrainCausalEvent=function(name){causal[name]=(causal[name]||0)+1};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:5000});
sandbox.module.exports.getStreams({tmdbId:'11',mediaType:'movie',title:'Synthetic Movie',year:2020})
.then(rows=>process.stdout.write(JSON.stringify({rows,calls,causal})))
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
 # Invalid script responses must yield bounded causal diagnostics, not guessed media.
 negative={}
 for mode,event in (("script-404","external_script_response_4xx"),
                    ("script-type","external_script_type_rejected"),
                    ("script-oversize","external_script_length_rejected")):
  run=subprocess.run(["node",str(runjs),str(root/"external_player_script_request_bootstrap_v1.cjs"),mode],
                     cwd=ROOT,text=True,capture_output=True,timeout=25)
  assert run.returncode==0,(mode,run.stdout,run.stderr)
  negative[mode]=json.loads(run.stdout)
  assert negative[mode]["causal"].get(event,0)>=1,(mode,negative[mode])
  assert not any(row.get("isDirect") is True for row in negative[mode]["rows"]),(mode,negative[mode])
 # Extractor-family capability learned from the already-tested safe
 # continuation reader: accept only exact 206 partial UTF-8 bytes for large
 # player bundles; ignore server refusals and malformed/ignored ranges.
 partial={}
 for mode in ("script-large-range-valid","script-large-range-ignored","script-large-range-invalid"):
  run=subprocess.run(["node",str(runjs),str(root/"external_player_script_request_bootstrap_v1.cjs"),mode],
                     cwd=ROOT,text=True,capture_output=True,timeout=25)
  assert run.returncode==0,(mode,run.stdout,run.stderr)
  partial[mode]=json.loads(run.stdout)
 good=partial["script-large-range-valid"]
 assert good["causal"].get("external_script_ranged_prefix_accepted",0)==1,good
 assert good["causal"].get("external_script_request_executed",0)==1,good
 assert len(good["rows"])==1 and good["rows"][0]["isDirect"] is True,good
 assert good["rows"][0]["url"]=="https://cdn.example/token/opaque",good
 script_calls=[x for x in good["calls"] if x["url"]=="https://player.example/assets/player.bundle.js"]
 assert len(script_calls)==2 and script_calls[-1]["redirect"]=="manual",script_calls
 for mode in ("script-large-range-ignored","script-large-range-invalid"):
  bad=partial[mode]
  assert bad["causal"].get("external_script_length_rejected",0)>=1,(mode,bad)
  assert bad["causal"].get("external_script_ranged_prefix_accepted",0)==0,(mode,bad)
  assert not any(row.get("isDirect") for row in bad["rows"]),(mode,bad)
 # Source-owned inline module imports must be static request hints.
 # JavaScript comments, strings and cross-origin targets must never be fetched.
 inline_results={}
 for profile,mode in (
     ("document_request_contract_mining_v2","inline-module"),
     ("external_player_script_request_bootstrap_v1","inline-module"),
     ("external_player_script_request_bootstrap_v1","inline-decoy"),
 ):
  run=subprocess.run(["node",str(runjs),str(root/(profile+".cjs")),mode],
                     cwd=ROOT,text=True,capture_output=True,timeout=25)
  assert run.returncode==0,(profile,mode,run.stdout,run.stderr)
  inline_results[(profile,mode)]=json.loads(run.stdout)
 old_inline=inline_results[("document_request_contract_mining_v2","inline-module")]
 new_inline=inline_results[("external_player_script_request_bootstrap_v1","inline-module")]
 decoy_inline=inline_results[("external_player_script_request_bootstrap_v1","inline-decoy")]
 assert not any(row.get("isDirect") is True for row in old_inline["rows"]),old_inline
 assert len(new_inline["rows"])==1 and new_inline["rows"][0]["isDirect"] is True,new_inline
 assert new_inline["rows"][0]["url"]=="https://cdn.example/token/opaque",new_inline
 assert new_inline["causal"].get("external_script_src_missing",0)>=1,new_inline
 assert new_inline["causal"].get("external_script_candidates_found",0)>=1,new_inline
 assert new_inline["causal"].get("external_script_fetch_attempted",0)==1,new_inline
 assert sum("player.bundle.js" in x["url"] for x in new_inline["calls"])==1,new_inline
 assert not any("evil.example" in x["url"] or "decoy.js" in x["url"] or "nope.js" in x["url"] for x in new_inline["calls"]),new_inline
 assert not any("player.bundle.js" in x["url"] for x in decoy_inline["calls"]),decoy_inline
 assert not any(row.get("isDirect") is True for row in decoy_inline["rows"]),decoy_inline

old=results["document_request_contract_mining_v2"]
new=results["external_player_script_request_bootstrap_v1"]
assert not any(row.get("isDirect") is True or row.get("url","").startswith("https://cdn.example/") for row in old["rows"]),old
assert not any("player.bundle.js" in x["url"] for x in old["calls"]),old
assert new["causal"].get("external_script_candidates_found",0)>=1,new
assert new["causal"].get("external_script_tags_seen",0)>=2,new
assert new["causal"].get("external_script_src_seen",0)>=2,new
assert new["causal"].get("external_script_origin_rejected",0)>=1,new
assert new["causal"].get("external_script_src_missing",0)==0,new
assert new["causal"].get("external_script_url_invalid",0)==0,new
assert new["causal"].get("external_script_fetch_attempted",0)==1,new
assert new["causal"].get("external_script_response_2xx",0)==1,new
assert new["causal"].get("external_script_code_accepted",0)==1,new
assert new["causal"].get("external_script_request_executed",0)==1,new
assert new["causal"].get("external_script_request_response_accepted",0)==1,new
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
print("FIELD_BRAIN_EXTERNAL_SCRIPT_DIFF inline_v2_media=0 external_script_media=1 same_origin=true static_only=true causal_rejections=3 quoted_gt_attribute=true bounded=true")
