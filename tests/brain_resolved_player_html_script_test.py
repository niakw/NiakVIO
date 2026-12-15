#!/usr/bin/env python3
"""Source-attested resolve() HTML is a distinct reader-script input.

The parent returns a non-direct external player row; only resolve() fetches
that HTML. Safe static mining may follow its same-origin reader script on an
/e/ route, but not a generic third-party page or foreign script.
No downloaded JS execution, raw persistence, live network, or native proof.
"""
from __future__ import annotations
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "resolved_player_generator",
    ROOT/"scripts/adaptive_runtime/runtime_recovery_generator.py",
)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
native='''module.exports={getStreams:async function(){
 return [{name:"Synthetic",url:globalThis.__generic?"https://player.example/page/opaque":"https://player.example/e/fixture",isDirect:false}];
}};'''
opts={
 "provider_name":"Synthetic","base_url":"https://provider.example",
 "types":["movie"],"search_paths":[],"direct_paths":[],
 "request_recipes":[],"scripted_request_mining":True,
 "document_request_mining":True,"runtime_response_salvage":False,
 "max_pages":8,"max_embeds":6,"max_depth":4,"timeout_ms":2000,
}
runner=r"""
const fs=require('fs'),vm=require('vm');
const source=fs.readFileSync(process.argv[2],'utf8'),mode=process.argv[3];
const calls=[],causal={};
function response(url,type,body,status=200){
 const headers={get:k=>k.toLowerCase()==='content-type'?type:null,getSetCookie:()=>[]};
 return {ok:status>=200&&status<300,status,url,headers,
  text:async()=>String(body),json:async()=>JSON.parse(String(body)),
  clone(){return response(url,type,body,status)}};
}
const sandbox={module:{exports:{}},exports:{},URL,URLSearchParams,AbortController,
 setTimeout,clearTimeout,__generic:mode==="generic",fetch:async(input,init={})=>{
  const url=String(input),method=String(init.method||'GET'),body=String(init.body||'');
  calls.push({url,method,body,redirect:init.redirect});
  if(url.includes('api.themoviedb.org'))return response(url,'application/json',
   '{"title":"Synthetic Movie","original_title":"Synthetic Movie","release_date":"2020-01-01"}');
  if(url==='https://player.example/e/fixture'||url==='https://player.example/page/opaque'){
   const src=mode==='foreign-script'?'https://evil.example/ads.js':
    '/assets/player-reader.js';
   return response(url,'text/html',
    '<html><script data-cond="a > b" src="'+src+'"></script></html>');
  }
  if(url==='https://player.example/assets/player-reader.js')return response(url,'application/javascript',
   'const path="/api/source";fetch(path,{method:"POST",body:JSON.stringify({media:"fixture-video"})});fetch("/login");fetch("https://evil.example/private");');
  if(url==='https://player.example/api/source'){
   if(method!=='POST'||body!=='{"media":"fixture-video"}')return response(url,'application/json','{"error":"wrong-method"}',405);
   return response(url,'application/json','{"source":"https://media.example/token/opaque"}');
  }
  if(url==='https://media.example/token/opaque')return response(url,'application/vnd.apple.mpegurl',
   '#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\npart.ts\n#EXT-X-ENDLIST\n');
  const parsed=new URL(url,'https://player.example');
  if(parsed.hostname==='evil.example'||parsed.hostname.endsWith('.evil.example')
   ||parsed.pathname==='/login'||parsed.pathname.startsWith('/login/'))throw Error('forbidden');
  return response(url,'text/plain','missing',404);
 }};
sandbox.globalThis=sandbox;
sandbox.__nuvioBrainCausalEvent=name=>{causal[name]=(causal[name]||0)+1};
vm.runInNewContext(source,sandbox,{timeout:5000});
sandbox.module.exports.getStreams({tmdbId:'101',mediaType:'movie',title:'Synthetic Movie',year:2020})
 .then(rows=>process.stdout.write(JSON.stringify({rows,calls,causal})))
 .catch(err=>{console.error(err.stack||err);process.exit(1)});
"""
def prohibited_callback_url(raw: str) -> bool:
    # Match the parsed host; a prefix test could confuse evil.example
    # with an unrelated hostname containing those same leading characters.
    try:
        parsed = urlsplit(raw)
        host = (parsed.hostname or "").lower()
        return (host == "evil.example" or host.endswith(".evil.example")
                or parsed.path == "/login" or parsed.path.startswith("/login/"))
    except ValueError:
        return True


with tempfile.TemporaryDirectory() as td:
    folder=Path(td)
    runfile=folder/"run.cjs"
    runfile.write_text(runner,encoding="utf-8")
    outputs={}
    for profile in ("document_request_contract_mining_v2",
                    "external_player_script_request_bootstrap_v1"):
        source=mod.apply(native,{**opts,"new_strategy_id":profile})
        assert "fixture-video" not in source
        target=folder/(profile+".cjs")
        target.write_text(source,encoding="utf-8")
        for mode in ("attested","foreign-script","generic"):
            result=subprocess.run(
                ["node",str(runfile),str(target),mode],
                cwd=ROOT,encoding="utf-8",text=True,capture_output=True,timeout=30,
            )
            assert result.returncode==0,(profile,mode,result.stderr[:500])
            outputs[profile,mode]=json.loads(result.stdout)
    old=outputs["document_request_contract_mining_v2","attested"]
    new=outputs["external_player_script_request_bootstrap_v1","attested"]
    blocked=outputs["external_player_script_request_bootstrap_v1","foreign-script"]
    generic=outputs["external_player_script_request_bootstrap_v1","generic"]
    terminal="https://media.example/token/opaque"
    assert not any(row.get("url")==terminal for row in old["rows"]),old
    assert len([row for row in new["rows"] if row.get("url")==terminal and row.get("isDirect")])==1,new
    assert not any(row.get("url")==terminal for row in blocked["rows"]),blocked
    assert not any(row.get("url")==terminal for row in generic["rows"]),generic
    assert new["causal"].get("external_script_fetch_attempted",0)>=1,new
    assert new["causal"].get("external_script_request_executed",0)>=1,new
    posts=[c for c in new["calls"] if c["url"]=="https://player.example/api/source"]
    assert len(posts)==1 and posts[0]["method"]=="POST" and posts[0]["body"]=='{"media":"fixture-video"}',posts
    assert not any(prohibited_callback_url(c["url"])
                   for value in outputs.values() for c in value["calls"]),outputs
    print(
     "FIELD_BRAIN_RESOLVED_PLAYER_SCRIPT "
     "old_media=0 new_media=1 resolve_html_attested=true "
     "route=e-episode source_owned_script=true quoted_gt=true "
     "cross_origin_script_blocked=true generic_page_denied=true js_not_executed=true "
     "native_playback=false publication=false"
    )
