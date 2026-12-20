#!/usr/bin/env python3
"""Generated Brain runtime resolves a reader page's own play API contract.

The page is reached from a SRV_MAP server list, not from a named reader root.
It also checks the bounded retry without fetch-metadata headers when a WAF
answers 404 to a browser navigation request. All fixtures are local Node mocks.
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
        "provider_name": "PlayApiReaderFixture",
        "base_url": "https://movies.example",
        "types": ["movie"],
        "search_paths": [],
        "direct_paths": ["/watch/movie/{tmdbId}", "/watch/tv/{tmdbId}/{season}/{episode}"],
        "max_pages": 4,
        "max_embeds": 8,
        "max_depth": 4,
        "timeout_ms": 4000,
    },
)
assert "api.php?a=play&ref=" in generated

runner = r'''
const vm=require('vm');
const source=require('fs').readFileSync(process.argv[2],'utf8');
const calls=[];
function res(ok,status,url,type,body,extra){
 const h=Object.assign({'content-type':type||'text/html'},extra||{});
 return {ok,status,url,headers:{get:k=>{k=String(k).toLowerCase();if(k==='content-type')return h['content-type'];if(k==='content-disposition')return null;if(k==='cf-mitigated')return h['cf-mitigated']||null;return null},getSetCookie:()=>[]},text:async()=>body||'',json:async()=>JSON.parse(body||'{}')}
}
const flix='<html><body><script>var SRV_MAP={"reader":"https://reader.example/embed/movie/1"};</script></body></html>';
const reader='<html><head><base href="/pl/"></head><body><script>var Q = '
 +JSON.stringify({type:'movie',id:'1',t:'tok-456',ssr:{servers:[{name:'A',ref:'ref-a'}]}})
 +';</script><script>function mint(ref){return fetch("api.php?a=play&ref="+encodeURIComponent(ref)+"&t="+encodeURIComponent(Q.t))}</script></body></html>';
const sandbox={module:{exports:{}},exports:{},URL,URLSearchParams,AbortController,setTimeout,clearTimeout,Uint8Array,
 fetch:async(url,options={})=>{
  const key=String(url),headers=options.headers||{};calls.push({url:key,headers:Object.assign({},headers)});
  if(key.startsWith('https://api.themoviedb.org/'))return res(true,200,key,'application/json','{"title":"Fixture Movie","release_date":"2020-01-01"}');
  if(key==='https://movies.example/watch/movie/1')return res(true,200,key,'text/html',flix);
  if(key==='https://reader.example/embed/movie/1'){
   if(headers['Sec-Fetch-Dest']==='document')return res(false,404,key,'text/html','');
   return res(true,200,key,'text/html',reader);
  }
  if(key.startsWith('https://reader.example/pl/api.php?a=play')){
   const u=new URL(key);
   if(u.searchParams.get('t')!=='tok-456')return res(false,403,key,'application/json','{}');
   return res(true,200,key,'application/json',JSON.stringify({url:'/_stream?id=ok',type:'hls'}));
  }
  if(key==='https://reader.example/_stream?id=ok')return res(true,200,key,'application/vnd.apple.mpegurl','#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1000\nchild.m3u8\n');
  if(key==='https://reader.example/child.m3u8')return res(true,200,key,'application/vnd.apple.mpegurl','#EXTM3U\n#EXTINF:5,\nseg.ts\n');
  if(key==='https://reader.example/seg.ts'){const p=new Uint8Array(377);p[0]=71;p[188]=71;p[376]=71;return {ok:true,status:206,url:key,headers:{get:k=>{k=String(k).toLowerCase();return k==='content-type'?'video/mp2t':null},getSetCookie:()=>[]},text:async()=>'',arrayBuffer:async()=>p.buffer};}
  return res(true,200,key,'text/html','<html></html>');
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:15000});
sandbox.module.exports.getStreams({tmdbId:'1',mediaType:'movie',title:'Fixture Movie',year:2020})
 .then(rows=>console.log(JSON.stringify({rows,calls})))
 .catch(e=>{console.error(e.stack||e);process.exit(1)});
const deadline=setTimeout(()=>{console.error('play-api-reader-deadline');process.exit(2)},12000);deadline.unref();
'''

with tempfile.TemporaryDirectory() as directory:
    stage = Path(directory)
    (stage / "provider.cjs").write_text(generated, encoding="utf-8")
    (stage / "runner.cjs").write_text(runner, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(stage / "runner.cjs"), str(stage / "provider.cjs")],
        capture_output=True, text=True, timeout=30,
    )
    assert proc.returncode == 0, (proc.stdout, proc.stderr)
    payload = json.loads(proc.stdout.strip())

rows = payload["rows"]
calls = payload["calls"]
assert len(rows) == 1, rows
assert rows[0]["url"] == "https://reader.example/_stream?id=ok", rows
reader_calls = [c for c in calls if c["url"] == "https://reader.example/embed/movie/1"]
assert len(reader_calls) == 2, reader_calls
assert reader_calls[0]["headers"].get("Sec-Fetch-Dest") == "document", reader_calls
assert not reader_calls[1]["headers"].get("Sec-Fetch-Dest"), reader_calls
api_calls = [c for c in calls if "/pl/api.php?a=play" in c["url"]]
assert len(api_calls) == 1 and "t=tok-456" in api_calls[0]["url"], api_calls
assert not any(c["url"].startswith("https://movies.example/watch/tv/") for c in calls), calls

print("Generic reader play API contract and navigation-header retry passed")
