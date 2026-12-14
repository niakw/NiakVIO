#!/usr/bin/env python3
"""Source-generated Video.js hoster resolver differential, no external network."""
from __future__ import annotations
import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location(
    "hoster_lego_generator", ROOT/"scripts/adaptive_runtime/runtime_recovery_generator.py")
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
parent = 'module.exports={getStreams:async function(){return [{url:"https://hoster.example/watch/fixture",isDirect:false,name:"Synthetic"}]}};'
opts={
 "provider_name":"Synthetic", "base_url":"https://provider.example",
 "types":["movie","tv"],"search_paths":[],"direct_paths":[],
 "request_recipes":[],"max_pages":3,"max_embeds":4,"max_depth":2,
 "timeout_ms":2000
}
generated=mod.apply(parent,opts)
assert "NIAKVIO_TYPED_HOST_PLAYER_LEGO_V1" in generated
assert "fixture-media" not in generated

runner = r"""
const assert=require("node:assert/strict"),vm=require("node:vm"),fs=require("node:fs");
const code=fs.readFileSync(process.argv[2],"utf8");
const mode=process.argv[3]||"positive",calls=[],causal={};
function response(url,type,body,status=200){
 return {
  ok:status>=200&&status<300,status,url,
  headers:{get(k){return k.toLowerCase()==="content-type"?type:null;},getSetCookie(){return []}},
  text:async()=>body,json:async()=>JSON.parse(body),
  clone(){return response(url,type,body,status);}
 };
}
const sandbox={module:{exports:{}},exports:{},URL,URLSearchParams,AbortController,setTimeout,clearTimeout,
 __nuvioBrainCausalEvent(name){causal[name]=(causal[name]||0)+1;},
 fetch:async(input,init={})=>{
  const url=String(input);calls.push({url,method:init.method||"GET",referer:(init.headers||{}).Referer||""});
  if(url.includes("api.themoviedb.org"))return response(url,"application/json",JSON.stringify({
    title:"Synthetic Movie",release_date:"2020-01-01"
  }));
  if(url==="https://hoster.example/watch/fixture"){
   const good='<script>const player = videojs("v"); player.src([{src:"https://hoster.example/c8d64b57",type:"application/vnd.apple.mpegurl"}]);</script>';
   const decoy='<script>const preview="player.src([{src:\u0027https://hoster.example/c8d64b57\u0027,type:\u0027application/vnd.apple.mpegurl\u0027}])"; // player.src([{src:"https://hoster.example/c8d64b57",type:"application/vnd.apple.mpegurl"}])</script>';
   const other='<script>player.src([{src:"https://hoster.example/c8d64b57",type:"application/javascript"}]);</script>';
   const privateIp='<script>player.src([{src:"http://127.0.0.1/private",type:"application/vnd.apple.mpegurl"}]);</script>';
   const localIpv6='<script>player.src([{src:"http://[::1]/private",type:"application/vnd.apple.mpegurl"}]);</script>';
   const wrong='<script>player.src([{src:"https://hoster.example/S02E05/c8d64b57",type:"application/vnd.apple.mpegurl"}]);</script>';
   return response(url,"text/html",mode==="decoy"?decoy:mode==="wrong-episode"?wrong:mode==="wrong-type"?other:mode==="private-ip"?privateIp:mode==="local-ipv6"?localIpv6:good);
  }
  if(url==="https://hoster.example/c8d64b57" || url==="https://hoster.example/S02E05/c8d64b57"){
   if(mode==="html-response")return response(url,"text/html","<html>not a media stream</html>");
   return response(url,"application/vnd.apple.mpegurl","#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\npart.ts\n#EXT-X-ENDLIST\n");
  }
  throw Error("unexpected "+url);
 }};
sandbox.globalThis=sandbox;
vm.runInNewContext(code,sandbox,{timeout:5000});
const fixture=mode==="wrong-episode"
 ? {tmdbId:"101",mediaType:"tv",season:1,episode:1,title:"Synthetic Movie",year:2020}
 : {tmdbId:"101",mediaType:"movie",title:"Synthetic Movie",year:2020};
sandbox.module.exports.getStreams(fixture).then(rows=>{
 process.stdout.write(JSON.stringify({rows,calls,causal}));
}).catch(e=>{console.error(e.stack||e);process.exit(1)});
"""
with tempfile.TemporaryDirectory(prefix="niakvio-typed-hoster-") as directory:
    stage=Path(directory)
    source=stage/"generated.cjs"
    old=stage/"old.cjs"
    harness=stage/"harness.cjs"
    source.write_text(generated,encoding="utf-8")
    harness.write_text(runner,encoding="utf-8")
    marker="var body=s(doc.body),out=[],typedHints=typedHosterSources(body,page,q);"
    assert generated.count(marker)==1
    old_source=generated.replace(marker,"var body=s(doc.body),out=[],typedHints=[];",1)
    old.write_text(old_source,encoding="utf-8")
    def run(file:Path,mode:str)->dict:
        proc=subprocess.run(["node",str(harness),str(file),mode],cwd=ROOT,
                            capture_output=True,text=True,timeout=30)
        assert proc.returncode==0,(mode,proc.stdout,proc.stderr)
        return json.loads(proc.stdout)
    baseline=run(old,"positive")
    positive=run(source,"positive")
    assert not any(row.get("url")=="https://hoster.example/c8d64b57" and row.get("isDirect") is True
                   for row in baseline["rows"]),baseline
    direct=[row for row in positive["rows"] if row.get("url")=="https://hoster.example/c8d64b57" and row.get("isDirect") is True]
    assert len(direct)==1,positive
    assert (direct[0].get("headers") or {}).get("Referer")=="https://hoster.example/watch/fixture",positive
    assert positive["causal"].get("typed_hoster_terminal_media_probed",0)>=1,positive
    probes=[row for row in positive["calls"] if row["url"]=="https://hoster.example/c8d64b57"]
    assert len(probes)==1 and probes[0]["method"]=="GET",positive
    for mode in ("decoy","wrong-type","wrong-episode","html-response","private-ip","local-ipv6"):
        result=run(source,mode)
        assert not any((row.get("url","")=="https://hoster.example/c8d64b57" or row.get("url","").startswith("https://hoster.example/S02E05/")) and row.get("isDirect") is True
                       for row in result["rows"]),(mode,result)
        if mode in ("private-ip", "local-ipv6"):
            assert not any("127.0.0.1" in row["url"] or "[::1]" in row["url"]
                           for row in result["calls"]),(mode,result)
        if mode!="html-response":
            assert not any((row["url"]=="https://hoster.example/c8d64b57" or row["url"].startswith("https://hoster.example/S02E05/")) for row in result["calls"]),(mode,result)
    print("typed-host Video.js Lego: old=0 new=1 fixture; six negative controls passed; no native playback asserted")
