#!/usr/bin/env python3
"""Prove the Brain can inspect a third-party opaque reader only when attested.

The native provider must explicitly refer the external HTML from its own
origin, and that HTML must include a SAME-ORIGIN player script. It does not
grant provider ownership to the external domain or execute any downloaded JS.
No live network, tokens, cookies, or provider-specific exceptions.
"""
from __future__ import annotations
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "opaque_player_script_generator",
    ROOT / "scripts/adaptive_runtime/runtime_recovery_generator.py",
)
assert spec and spec.loader
generator = importlib.util.module_from_spec(spec)
spec.loader.exec_module(generator)
native = '''module.exports={getStreams:async function(){
 await globalThis.fetch("https://player.example/opaque/7ffb",
  globalThis.__omitRef?{}:{headers:{Referer:"https://provider.example/"}});
 return [];
}};'''
cfg = {
    "provider_name":"Synthetic",
    "base_url":"https://provider.example",
    "endpoint_origins":["https://provider.example"],
    "types":["movie"],
    "search_paths":[],
    "direct_paths":[],
    "request_recipes":[],
    "scripted_request_mining":True,
    "document_request_mining":True,
    "runtime_response_salvage":False,
    "max_pages":8,"max_embeds":6,"max_depth":4,"timeout_ms":2000,
}
runner = r"""
const fs=require('fs'),vm=require('vm');
const source=fs.readFileSync(process.argv[2],'utf8'),mode=process.argv[3];
const calls=[],causal={};
const trace={};

function response(url,type,body,status=200){
 const headers={get:k=>k.toLowerCase()==='content-type'?type:null,getSetCookie:()=>[]};
 return {ok:status>=200&&status<300,status,url,headers,
  text:async()=>String(body),json:async()=>JSON.parse(String(body)),
  clone(){return response(url,type,body,status)}};
}
const sandbox={module:{exports:{}},exports:{},URL,URLSearchParams,AbortController,
 setTimeout,clearTimeout,__omitRef:mode==='no-ref'||mode==='tail-no-ref',
 fetch:async(input,init={})=>{
  const url=String(input),method=String(init.method||'GET'),body=String(init.body||'');
  calls.push({url,method,body});
  if(url.includes('api.themoviedb.org'))return response(url,'application/json',
    '{"title":"Synthetic Movie","original_title":"Synthetic Movie","release_date":"2020-01-01"}');
  if(url==='https://player.example/opaque/7ffb'){
   let script=mode==='foreign-script'?'https://evil.example/reader.js':
      mode==='generic'?'https://player.example/assets/main.js':
      'https://player.example/assets/player-reader.js';
   if(mode.startsWith('tail-'))return response(url,'text/html',
      '<html><script>const noExternalSource=1;</script>'+ ' '.repeat(150000) +
      '<script src="'+(mode==='tail-foreign'?'https://evil.example/reader.js':'/assets/player-reader.js')+'"></script></html>');
   return response(url,'text/html','<html><script src="'+script+'"></script></html>');
  }
  if(url==='https://player.example/assets/player-reader.js')return response(url,'application/javascript',
   'const path="/api/source";fetch(path,{method:"POST",body:JSON.stringify({media:"fixture-video"})});fetch("/login");fetch("https://evil.example/private");');
  if(url==='https://player.example/assets/main.js')return response(url,'application/javascript',
   'fetch("/api/source",{method:"POST",body:JSON.stringify({media:"fixture-video"})});');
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
trace.wrapped=Boolean(sandbox.module.exports.getStreams.__nuvioAdaptive);
trace.ownerCheck=typeof sandbox.__nuvioReaderTrust==="function"?
 sandbox.__nuvioReaderTrust('https://player.example/opaque/7ffb',
  'https://provider.example/', '<html><script src="/assets/player-reader.js"></script></html>'):null;
sandbox.module.exports.getStreams({tmdbId:'101',mediaType:'movie',title:'Synthetic Movie',year:2020})
 .then(rows=>process.stdout.write(JSON.stringify({rows,calls,causal,trace})))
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
    runner_path=folder/"run.cjs"
    runner_path.write_text(runner,encoding="utf-8")
    outputs={}
    for profile in (
        "document_request_contract_mining_v2",
        "external_player_script_request_bootstrap_v1",
    ):
        source=generator.apply(native,{**cfg,"new_strategy_id":profile})
        assert '"scriptedRequestMining":true' in source,("script_miner_disabled",profile)
        assert f'"newStrategyId":"{profile}"' in source,("profile_missing",profile)
        source=source.replace('function install(o,k){',
          'g.__nuvioReaderTrust=function(u,ref,html){return {anchored:observedReaderHtmlProviderRefAnchored(u,ref),owned:observedReaderHtmlOwned(u,ref,html)};};function install(o,k){')

        assert "fixture-video" not in source
        target=folder/(profile+".cjs")
        target.write_text(source,encoding="utf-8")
        for mode in ("attested","no-ref","foreign-script","generic","tail-attested","tail-no-ref","tail-foreign"):
            completed=subprocess.run(
                ["node",str(runner_path),str(target),mode],
                cwd=ROOT,encoding="utf-8",text=True,capture_output=True,timeout=30,
            )
            assert completed.returncode==0,(profile,mode,completed.stderr[:450])
            outputs[profile,mode]=json.loads(completed.stdout)
    old=outputs["document_request_contract_mining_v2","attested"]
    new=outputs["external_player_script_request_bootstrap_v1","attested"]
    terminal="https://media.example/token/opaque"
    assert not any(row.get("url")==terminal for row in old["rows"]),old
    assert len([row for row in new["rows"] if row.get("url")==terminal and row.get("isDirect")])==1,new
    assert new["causal"].get("external_script_fetch_attempted",0)>=1,new
    assert new["causal"].get("external_script_request_executed",0)>=1,new
    post=[c for c in new["calls"] if c["url"]=="https://player.example/api/source"]
    assert len(post)==1 and post[0]["method"]=="POST" and post[0]["body"]=='{"media":"fixture-video"}',post
    tail = outputs["external_player_script_request_bootstrap_v1", "tail-attested"]
    old_tail = outputs["document_request_contract_mining_v2", "tail-attested"]
    assert not any(row.get("url")==terminal for row in old_tail["rows"]),old_tail
    assert len([row for row in tail["rows"] if row.get("url")==terminal and row.get("isDirect")])==1,tail
    assert tail["causal"].get("external_script_fetch_attempted",0)>=1,tail
    assert tail["causal"].get("external_script_request_executed",0)>=1,tail
    for mode in ("no-ref","foreign-script","generic","tail-no-ref","tail-foreign"):
        negative=outputs["external_player_script_request_bootstrap_v1",mode]
        assert not any(row.get("url")==terminal for row in negative["rows"]),(mode,negative)
    assert not any(prohibited_callback_url(c["url"])
                   for value in outputs.values() for c in value["calls"]),outputs
    print(
        "FIELD_BRAIN_ATTESTED_OPAQUE_PLAYER "
        "old_media=0 new_media=1 real_referer_required=true "
        "third_party_opaque_path=true source_script_same_origin=true "
        "generic_script_denied=true cross_origin_script_denied=true "
        "remote_js_execution=false publication=false native_playback=false "
        "independent_head_tail=true late_script_executed=true foreign_tail_denied=true"
    )
