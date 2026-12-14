#!/usr/bin/env python3
"""Actual generated JS: source-owned EPISODES HLS only, one signed URL refresh."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
spec=importlib.util.spec_from_file_location("provider_base_store",ROOT/"scripts/provider_base_store.py")
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
generated=mod.build_clean_provider_seed(
  "synthetic",
  {"name":"Synthetic","supportedTypes":["tv","anime","movie"]},
  known_site="https://catalogue.test",
  provider_model={"strategy":"mixed_embed_resolver","officialSite":"https://catalogue.test"},
).decode("utf-8")
assert generated.count("/* NIAKVIO_PROVIDER_SOURCE_OWNED_EPISODE_PLAYLIST_V23") == 1
call = """      if (typeof payload.value === "string") {
        const first = _spv23StructuredEpisodes("""
assert generated.count(call)==1

runner=r"""
const fs=require('node:fs'),vm=require('node:vm');
const source=fs.readFileSync(process.argv[2],'utf8');
const mode=process.argv[3]||'refresh',calls=[],reads={page:0,old:0,fresh:0};
const base="https://catalogue.test",imdb="tt1234567";
const good="/hls/p/1700000000/goodtoken/s4/serial/"+imdb+"/1/1/playlist.m3u8";
const expired="/hls/p/1700000000/oldtoken/s4/serial/"+imdb+"/1/1/playlist.m3u8";
const adjacent="/hls/p/1700000000/othertoken/s4/serial/"+imdb+"/1/2/playlist.m3u8";
function pageBody(){
 reads.page++;
 let url=(mode==="refresh"&&reads.page===1)?expired:good;
 if(mode==="wrong-episode")url=adjacent;
 if(mode==="wrong-imdb")url=url.replace(imdb,"tt7654321");
 if(mode==="external-host")url="https://other.invalid"+url;
 if(mode==="plain-unstructured")return '<a href="'+good+'">HLS</a>';
 return '<script>const EPISODES=[{"url":"'+url+'","title":"Pilot","season":1,"episode":'+(mode==="wrong-episode"?"2":"1")+'},{"url":"'+adjacent+'","season":1,"episode":2}];</script>';
}
const model={providerId:"synthetic",displayName:"Synthetic",strategy:"mixed_embed_resolver",
 sourceRuntimeFamily:"unknown",supportedTypes:["tv","anime","movie"],
 officialSite:base,origins:[base],routes:[],
 externalIdentityPlan:[{base:base,route:"/series/{imdbId}",proofModelVersion:5,
  requestSpec:{method:"GET",headers:{Referer:base+"/"}}}]};
const tmdb={name:"Synthetic Show",title:"Synthetic Show",external_ids:{imdb_id:imdb},year:"2010"};
const sandbox={module:{exports:{}},exports:{},URL,URLSearchParams,Headers,Date,Promise,AbortController,setTimeout,clearTimeout,
 __nuvioMediaContext:{tmdbId:"123",tmdbNamespace:"tv",tmdbMetadata:tmdb},
 fetch:async(input,init={})=>{
  const url=String(input);calls.push(url);
  if(url===base+"/series/"+imdb)return{
   ok:true,status:200,url,headers:{get:k=>k.toLowerCase()==="content-type"?"text/html":null},
   text:async()=>pageBody(),json:async()=>({})};
  if(url.includes("/hls/")){
   if(url.includes("oldtoken"))reads.old++;else if(url.includes("goodtoken"))reads.fresh++;
   const ok=url.includes("goodtoken")&&mode!=="bad-master";
   return {ok,status:ok?200:403,url,
    headers:{get:k=>k.toLowerCase()==="content-type"?"application/vnd.apple.mpegurl":null},
    text:async()=>ok?"#EXTM3U\n#EXT-X-VERSION:3\n":"forbidden",json:async()=>({})};
  }
  throw Error("unexpected request "+url);
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(source+"\nconst NIAKVIO_PROVIDER_MODEL="+JSON.stringify(model)+";",sandbox,{timeout:5000});
(async()=>{
 const rows=await sandbox.module.exports.getStreams("123","tv",1,1);
 process.stdout.write(JSON.stringify({rows,calls,reads}));
})().catch(err=>{console.error(err.stack||err);process.exit(1)});
"""
with tempfile.TemporaryDirectory(prefix="provider-episodes-source-v23-") as directory:
    tmp=Path(directory)
    source=tmp/"generated.cjs"
    script=tmp/"runner.cjs"
    source.write_text(generated,encoding="utf-8")
    script.write_text(runner,encoding="utf-8")
    subprocess.run(["node","--check",str(source)],cwd=ROOT,timeout=15,check=True)
    def run(mode:str)->dict:
        proc=subprocess.run(["node",str(script),str(source),mode],capture_output=True,text=True,cwd=ROOT,timeout=25)
        assert proc.returncode==0,(mode,proc.stdout,proc.stderr)
        return json.loads(proc.stdout)
    positive=run("refresh")
    assert len(positive["rows"])==1, positive
    assert "goodtoken" in positive["rows"][0]["url"],positive
    assert not "oldtoken" in positive["rows"][0]["url"],positive
    assert positive["reads"]["page"]==2 and positive["reads"]["old"]==1 and positive["reads"]["fresh"]==1,positive
    assert (positive["rows"][0].get("headers") or {}).get("Referer")=="https://catalogue.test/series/tt1234567",positive
    fresh=run("direct")
    assert len(fresh["rows"])==1 and fresh["reads"]["page"]==1 and fresh["reads"]["old"]==0 and fresh["reads"]["fresh"]==1,fresh
    for mode in ("wrong-episode","wrong-imdb","external-host","bad-master"):
        denied=run(mode)
        assert not denied["rows"],(mode,denied)
    default=run("plain-unstructured")
    assert len(default["rows"])==1 and "goodtoken" in default["rows"][0]["url"],default
    print("Source-owned EPISODES V23: one bounded refresh old signed HLS 403 -> fresh verified EXT-M3U; wrong episode/IMDb/host/master fail closed; unstructured fallback preserved; native unverified")
