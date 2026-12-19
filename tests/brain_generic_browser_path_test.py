#!/usr/bin/env python3
"""Brain adaptive runtime follows a browser-like HTML path to a readable stream.

Covers Quick check proof-of-work, meta/location redirects, GET forms inside
iframe srcdoc, SRV_MAP server candidates, atob-inserted iframes, and a final
HLS URL. All fixtures are local Node mocks; no network is used.
"""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(1, str(ROOT / "scripts" / "adaptive_runtime"))

import runtime_recovery_generator  # noqa: E402

generated = runtime_recovery_generator.apply(
    "module.exports={getStreams:async function(){return []}};\n",
    {
        "provider_name": "PrimeFixture",
        "base_url": "https://prime.example",
        "types": ["movie"],
        "search_paths": [],
        "direct_paths": ["/movie/{tmdbId}"],
        "max_pages": 4,
        "max_embeds": 8,
        "max_depth": 5,
        "timeout_ms": 4000,
    },
)
assert "function quickCheck(" in generated
assert "function documentRedirect(" in generated
assert "function serverUrls(" in generated
assert "function atobDecodedUrls(" in generated
assert "method:method" in generated

runner = r'''
const vm=require('vm');
const crypto=require('crypto');
const source=require('fs').readFileSync(process.argv[2],'utf8');
const calls=[];
const state={seedCalls:0,tokenCalls:0,apiGo:0};
const seed='170b92801db72dcb20e76d17';
const bits=8;
const target=2**(32-bits);
function validN(n){const b=crypto.createHash('sha256').update(seed+':'+n).digest();return b.readUInt32BE(0)<target;}
function res(ok,status,url,type,body,cookies,extra){
 const h=Object.assign({'content-type':type||'text/html'},extra||{});
 return {ok,status,url,headers:{get:k=>{k=String(k).toLowerCase();if(k==='content-type')return h['content-type'];if(k==='content-disposition')return null;if(k==='cf-mitigated')return h['cf-mitigated']||null;if(k==='set-cookie')return (cookies||[])[0]||null;return null},getSetCookie:()=>cookies||[]},text:async()=>body||'',json:async()=>JSON.parse(body||'{}')}
}
const srcdoc='<!doctype html><html><body><form method="get" action="/api/go"><input type="hidden" name="t" value="movie"><input type="hidden" name="id" value="1"><input type="hidden" name="x" value="dead"><input type="hidden" name="bd" value="/x.jpg"><button type="submit">Play</button></form></body></html>';
const escaped=srcdoc.replace(/&/g,'&amp;').replace(/"/g,'&quot;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
const flixWatch='<!doctype html><html><body><iframe id="playerFrame" srcdoc="'+escaped+'"></iframe>'
 +'<a href="#dead" data-srv="dead">Dead</a><a href="#good" data-srv="good">Good</a>'
 +'<script>var SRV_MAP={"dead":"https://dead.example/embed/movie/1","good":"https://embed.example/e/movie/1"};</script></body></html>';
const innerHtml='<iframe src="/player/movie/1"></iframe>';
const atobPage='<html><body><script>document.getElementById("app").innerHTML=atob("'+Buffer.from(innerHtml).toString('base64')+'");</script></body></html>';
const packedPage='<html><body><script>var src="https://cdn.example/stream.m3u8";</script></body></html>';
const sandbox={module:{exports:{}},exports:{},URL,AbortController,setTimeout,clearTimeout,Uint8Array,atob,btoa,
 fetch:async(url,options={})=>{
  const key=String(url),headers=options.headers||{};calls.push({url:key,method:options.method||'GET',headers});
  if(key.startsWith('https://api.themoviedb.org/3/movie/1'))return res(true,200,key,'application/json','{"title":"Fixture Movie","release_date":"2020-01-01"}');
  if(key==='https://prime.example/movie/1'){
   if(!String(headers.Cookie||'').includes('hv3=tok'))return res(true,200,key,'text/html','<!doctype html><title>Quick check</title><script>var __hvtok=1,hv2=1,EP=location.pathname+"?__hvtok=1";location.replace(EP);</script>'+' '.repeat(400));
   return res(true,200,key,'text/html','<html><head><meta http-equiv="refresh" content="0;url=/movie/1?dv1=1"></head></html>');
  }
  if(key==='https://prime.example/movie/1?dv1=1')return res(true,200,key,'text/html','<html><body><a class="btn" href="/watch/movie/1">Watch Fixture Movie 2020</a></body></html>');
  if(key.startsWith('https://prime.example/movie/1?__hvtok=1')){
   if(key.includes('&s=1')){state.seedCalls++;return res(true,200,key,'application/json',JSON.stringify({seed,bits,c:'dc'}),['hvs=1; Path=/']);}
   if(key.includes('&seed=')){state.tokenCalls++;const n=Number(new URL(key).searchParams.get('n'));if(!validN(n))return res(false,403,key,'text/plain','bad');return res(true,200,key,'text/plain','a'.repeat(32),['hv3=tok; Path=/']);}
  }
  if(key.startsWith('https://prime.example/watch/movie/1'))return res(true,200,key,'text/html','<html><body><a class="btn btn-primary" href="/home-v1?to=%2Fwatch%2Fmovie%2F1">Play</a></body></html>');
  if(key.startsWith('https://prime.example/home-v1')){
   const next='https://flix.example/__handoff?hv=abc\\u0026to=%2Fwatch%2Fmovie%2F1'.replace('\\u0026','\\u0026');
   return res(true,200,key,'text/html','<html><script>window.location.replace("'+next+'");</script></html>');
  }
  if(key.startsWith('https://flix.example/__handoff'))return res(true,200,key,'text/html',flixWatch);
  if(key.startsWith('https://flix.example/api/go')){state.apiGo++;return res(true,200,key,'text/html','<html><head><meta http-equiv="refresh" content="0;url=https://dead.example/embed/movie/1"></head><body><a href="https://dead.example/embed/movie/1">Go</a></body></html>');}
  if(key.startsWith('https://dead.example/'))return res(false,404,key,'text/html','');
  if(key==='https://embed.example/e/movie/1')return res(true,200,key,'text/html',atobPage);
  if(key==='https://embed.example/player/movie/1')return res(true,200,key,'text/html',packedPage);
  if(key==='https://cdn.example/stream.m3u8')return res(true,200,key,'application/vnd.apple.mpegurl','#EXTM3U\n#EXTINF:1,\nseg.ts');
  return res(true,200,key,'text/html','');
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:15000});
sandbox.module.exports.getStreams({tmdbId:'1',mediaType:'movie',title:'Fixture Movie',year:2020}).then(rows=>console.log(JSON.stringify({rows,calls,state}))).catch(e=>{console.error(e);process.exit(1)});
'''

with tempfile.TemporaryDirectory() as directory:
    stage = Path(directory)
    (stage / "provider.cjs").write_text(generated, encoding="utf-8")
    (stage / "runner.cjs").write_text(runner, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(stage / "runner.cjs"), str(stage / "provider.cjs")],
        capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout.strip())
    rows = payload["rows"]
    calls = payload["calls"]
    urls = [row["url"] for row in calls]
    assert len(rows) == 1 and rows[0]["url"] == "https://cdn.example/stream.m3u8", rows
    assert payload["state"]["seedCalls"] == 1 and payload["state"]["tokenCalls"] == 1, payload["state"]
    # The dead default player must not consume the whole fetch budget: the
    # SRV_MAP alternative is tried immediately after the first /api/go, before
    # any duplicate form submission.
    assert payload["state"]["apiGo"] == 1, payload["state"]
    good_index = next(i for i, row in enumerate(calls) if row["url"] == "https://embed.example/e/movie/1")
    assert sum(1 for row in calls[:good_index] if "/api/go" in row["url"]) == 1, calls
    assert any("home-v1?to=%2Fwatch%2Fmovie%2F1" in u for u in urls), urls
    assert any(u.startswith("https://flix.example/__handoff?hv=abc&to=") for u in urls), urls
    assert any("api/go?t=movie&id=1&x=dead&bd=%2Fx.jpg" in u for u in urls), urls
    assert any(u == "https://dead.example/embed/movie/1" for u in urls), urls
    assert any(u == "https://embed.example/e/movie/1" for u in urls), urls
    assert any(u == "https://embed.example/player/movie/1" for u in urls), urls
    token_calls = [row for row in calls if "&seed=" in row["url"]]
    assert token_calls and token_calls[0]["headers"].get("Cookie") and "hv2=1" in token_calls[0]["headers"]["Cookie"], token_calls

direct_generated = runtime_recovery_generator.apply(
    "module.exports={getStreams:async function(){return []}};\n",
    {
        "provider_name": "WatchPageFixture",
        "base_url": "https://movies.example",
        "types": ["movie"],
        "search_paths": [],
        "direct_paths": ["/watch/movie/{tmdbId}"],
        "max_pages": 4,
        "max_embeds": 8,
        "max_depth": 4,
        "timeout_ms": 4000,
    },
)
direct_runner = r'''
const vm=require('vm');
const source=require('fs').readFileSync(process.argv[2],'utf8');
const calls=[];
function res(ok,status,url,type,body){return {ok,status,url,headers:{get:k=>String(k).toLowerCase()==='content-type'?type:null,getSetCookie:()=>[]},text:async()=>body||'',json:async()=>JSON.parse(body||'{}')}}
const watch='<html><body><nav><a href="/movies">Movies</a><a href="/tv">TV</a><a href="/watchlist">Watchlist</a><a href="/most-watched">Most watched</a></nav>'
 +'<script>var SRV_MAP={"dead":"https://dead.example/embed/movie/1","good":"https://embed.example/embed/movie/1"};</script></body></html>';
const sandbox={module:{exports:{}},exports:{},URL,AbortController,setTimeout,clearTimeout,Uint8Array,atob,btoa,
 fetch:async(url,options={})=>{
  const key=String(url);calls.push(key);
  if(key.startsWith('https://api.themoviedb.org/3/movie/1'))return res(true,200,key,'application/json','{"title":"Fixture Movie","release_date":"2020-01-01"}');
  if(key==='https://movies.example/watch/movie/1')return res(true,200,key,'text/html',watch);
  if(key==='https://dead.example/embed/movie/1')return res(false,404,key,'text/html','');
  if(key==='https://embed.example/embed/movie/1')return res(true,200,key,'text/html','<html><body><script>var src="https://cdn.example/e/stream.m3u8";</script></body></html>');
  if(key==='https://cdn.example/e/stream.m3u8')return res(true,200,key,'application/vnd.apple.mpegurl','#EXTM3U\n#EXTINF:1,\nseg.ts');
  return res(true,200,key,'text/html','<html><body></body></html>');
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:15000});
sandbox.module.exports.getStreams({tmdbId:'1',mediaType:'movie',title:'Fixture Movie',year:2020}).then(rows=>console.log(JSON.stringify({rows,calls}))).catch(e=>{console.error(e);process.exit(1)});
'''

with tempfile.TemporaryDirectory() as directory:
    stage = Path(directory)
    (stage / "provider.cjs").write_text(direct_generated, encoding="utf-8")
    (stage / "runner.cjs").write_text(direct_runner, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(stage / "runner.cjs"), str(stage / "provider.cjs")],
        capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout.strip())
    rows = payload["rows"]
    calls = payload["calls"]
    assert len(rows) == 1 and rows[0]["url"] == "https://cdn.example/e/stream.m3u8", rows
    assert "https://movies.example/watch/movie/1" in calls, calls
    assert "https://dead.example/embed/movie/1" in calls, calls
    assert "https://embed.example/embed/movie/1" in calls, calls
    assert not any(u.startswith("https://movies.example/") and u != "https://movies.example/" and u != "https://movies.example/watch/movie/1" for u in calls), calls

print("Adaptive browser-like provider path and readable stream passed")
