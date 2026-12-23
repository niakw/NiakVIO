#!/usr/bin/env python3
"""Multi-hoster resolution regression: Frenchstream API + shared embed extractors."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))

from provider_patches import frembed_runtime_v1, frenchstream_runtime_v4, global_media_enrichment_v1

BASE_PROVIDER = "module.exports={getStreams:async function(){return []}};\n"

ENCODERS = r'''
function b64(s){return Buffer.from(s,'binary').toString('base64')}
function encodeVoe(obj){
  const json=JSON.stringify(obj);
  let s3=Buffer.from(json,'utf8').toString('base64');
  let s2=s3.split('').reverse().join('');
  let s1=s2.split('').map(c=>String.fromCharCode((c.charCodeAt(0)+3)&255)).join('');
  let b=b64(s1);
  let p=b.replace(/[a-zA-Z]/g,c=>{let x=c.charCodeAt(0),base=x<91?65:97;return String.fromCharCode(((x-base+13)%26)+base)});
  return JSON.stringify([p]);
}
function encodeVidzy(host,target){
  let H=0; for(let i=0;i<host.length;i++) H=(H+host.charCodeAt(i))&255;
  const BC=42; let rev='';
  for(let i=0;i<target.length;i++){let k=(0x3d+i*89+H+BC)&255; rev+=String.fromCharCode(target.charCodeAt(i)^k)}
  let b=rev.split('').reverse().join('');
  return b64(b);
}
function resp(url,body,type,status){status=status||200;return {
  ok:status>=200&&status<300,status:status,url:String(url),
  headers:{get:(k)=>k.toLowerCase()==='content-type'?(type||(String(body).startsWith('#EXTM3U')?'application/vnd.apple.mpegurl':'text/html')):null},
  text:async()=>String(body)
}}
function redir(url,loc,status){status=status||302;return {
  ok:false,status:status,url:String(url),
  headers:{get:(k)=>k.toLowerCase()==='location'?loc:null},
  text:async()=>''
}}
'''

FS_HARNESS = r'''
const fs=require('fs'),vm=require('vm');
const source=fs.readFileSync(process.argv[2],'utf8');
global.module={exports:{}}; global.exports=global.module.exports;
''' + ENCODERS + r'''
global.fetch=async function(url,opts){
  url=String(url);
  if(url.startsWith('https://fs11.site/engine/ajax/get_seasons.php')) return resp(url,JSON.stringify([{id:'777',title:'Saison 1'}]));
  if(url.includes('https://fs11.site/data/eps_777.txt')) return resp(url,JSON.stringify({
    vf:{'7':{vidzy:'https://vidzy.test/embed-abc.html',uqload:'https://uqload.test/embed-abc.html',voe:'https://voe.test/e/abc',netu:'https://netu.test/e/abc',multi:'https://multi.test/e/multi',junk:'https://junk.test/e/junk',dead:'https://filemoon.test/e/dead',deadmix:'https://mixdrop.test/e/dead',deadtitle:'https://dood-dead.test/e/abc',netuchal:'https://netu-chal.test/e/abc',vidara:'https://vidara.test/e/abc123',voeLong:'https://trakx.test/voe1/newPlayer.php?id=long',multiNest:'https://multinest.test/watch/abc',pct:'https://pct.test/e/abc'}},
    vostfr:{'7':{voe:'https://voe.test/e/vostfr'}}, info:{}
  }),'application/json');
  if(url==='https://vidzy.test/embed-abc.html'){
    let payload=encodeVidzy('vidzy.test','https://cdn.test/vidzy/master.m3u8?t=1');
    return resp(url,'<html><script>var fake="https://s1.fsvid.lol/troll/master.m3u8";var src=(function(s){var b=atob(s),a=b.split("").reverse().join("");return a})("'+payload+'")</script></html>');
  }
  if(url==='https://uqload.test/embed-abc.html') return resp(url,'<script>jw.setup({sources:[{file:"https://strm8.uqload.vc/hls2/master.m3u8?t=2"}]})</script>');
  if(url==='https://voe.test/e/abc') return resp(url,"<script>window.location.href='https://voe-rot.test/e/abc';</script>");
  if(url==='https://voe-rot.test/e/abc') return resp(url,'<script>var source="https://test-videos.co.uk/big_buck_bunny.mp4";</script><script type="application/json">'+encodeVoe({source:'https://voe.test/hls/master.m3u8?t=3',direct_access_url:'https://voe.test/video.mp4'})+'</script>');
  if(url==='https://voe.test/e/vostfr') return resp(url,'<script type="application/json">'+encodeVoe({source:'https://voe.test/vostfr/master.m3u8?t=5'})+'</script>');
  if(url==='https://trakx.test/voe1/newPlayer.php?id=long') return redir(url,'https://trakx-hop.test/0',303);
  if(/^https:\/\/trakx-hop\.test\/\d+$/.test(url)){
    var tn=Number(url.split('/').pop());
    if(tn<21) return redir(url,'https://trakx-hop.test/'+(tn+1));
    if(tn===21) return resp(url,"<script>window.location.href='https://voe-long.test/e/long';</script>");
  }
  if(url==='https://voe-long.test/e/long') return resp(url,'<script type="application/json">'+encodeVoe({source:'https://voe.test/long/master.m3u8?t=7'})+'</script>');
  if(url==='https://multinest.test/watch/abc') return resp(url,'<video src="https://cdn.test/multinest/master.m3u8?t=8"></video><iframe src="https://iframe-new.test/e/abc"></iframe>&lt;iframe src=&quot;https://iframe-enc.test/e/xyz&quot;&gt;&lt;/iframe&gt;');
  if(url==='https://pct.test/e/abc') return resp(url,'<script>var cfg={file:"https%3A%2F%2Fcdn.test%2Fpct%2Fmaster.m3u8%3Ft%3D12"};</script>');
  if(url==='https://iframe-new.test/e/abc') return resp(url,'<script>sources:[{file:"https://cdn.test/nested/master.m3u8?t=9"}]</script>');
  if(url==='https://iframe-enc.test/e/xyz') return resp(url,'<script>sources:[{file:"https://cdn.test/encoded/master.m3u8?t=11"}]</script>');
  if(url==='https://multi.test/e/multi'){var mul=[];for(var mi=1;mi<=14;mi++)mul.push('{file:"https://multi.test/hls/master.m3u8?t=10&q='+mi+'"}');return resp(url,'<script>var sources=['+mul.join(',')+'];</script>');}
  if(url==='https://junk.test/e/junk') return resp(url,'<html><script src="https://cdn.test/app.js"></script><img src="https://cdn.test/poster.jpg"></html>');
  if(url==='https://netu.test/e/abc') return resp(url,'<script>sources:[{file:"https://netu.test/hls/master.m3u8?t=4"}]</script>');
  if(url==='https://filemoon.test/e/dead') return resp(url,'<html>File is no longer available as it expired or has been deleted</html>');
  if(url==='https://mixdrop.test/e/dead') return resp(url,`<html><!--${'x'.repeat(2000)}--><div>WE ARE SORRY We can't find the video you are looking for.</div><script>var fake="https://decoy.test/hls/master.m3u8?x=1";</script></html>`);
  if(url==='https://netu-chal.test/e/abc') return resp(url,`<html><!--${'x'.repeat(2000)}--><script src="//commentsmodule.com/js/js.load.1.js"></script><script>sources:[{file:"https://decoy.test/hls/master.m3u8?x=1"}]</script></html>`);
  if(url==='https://dood-dead.test/e/abc') return resp(url,`<html><title>Video not found | DoodStream</title><script>var fake="https://decoy.test/hls/master.m3u8?x=1";</script></html>`);
  if(url==='https://decoy.test/hls/master.m3u8?x=1') return resp(url,'#EXTM3U');
  if(url==='https://vidara.test/e/abc123') return resp(url,'<html><title>Film</title><script>globalFilecode="abc123";fetch("/api/stream",{method:"POST"});setupPlayer({streaming_url:t.streaming_url});abouttext:"Vidara"</script></html>');
  if(url==='https://vidara.test/api/stream'&&opts&&opts.method==='POST'){
    var vb={};try{vb=JSON.parse(opts.body||"{}")}catch(_e){}
    if(vb.filecode!=='abc123') return resp(url,JSON.stringify({error:'Missing or invalid filecode'}),'application/json',400);
    return resp(url,JSON.stringify({streaming_url:'https://cdn.test/vidara/master.m3u8?t=6',title:'Vidara film'}),'application/json');
  }
  if(url==='https://cdn.test/app.js'||url==='https://cdn.test/poster.jpg') return resp(url,'not media','application/javascript',206);
  if(/^https:\/\/(cdn\.test\/(?:vidzy|vidara|multinest|nested|encoded|pct)|strm8\.uqload\.vc\/hls2|voe\.test\/(?:hls|vostfr|long)|netu\.test\/hls|multi\.test\/hls)\/master\.m3u8/.test(url)) return resp(url,'#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1,RESOLUTION=1920x1080\nchild.m3u8\n');
  if(url==='https://test-videos.co.uk/big_buck_bunny.mp4'||url==='https://voe.test/video.mp4') return resp(url,'not media','text/html');
  return resp(url,'not found','text/plain',404);
};
global.__nuvioCoreGetTmdbDataV1=async()=>({metadata:{name:'Test Show'}});
vm.runInThisContext(source,{filename:'fs_bundle.js'});
(async()=>{
  const r=global.__niakvioProviderRuntimeResolverV1;
  const rows=await r.resolve([{tmdbId:'123',mediaType:'tv',season:1,episode:7}],{});
  console.log(JSON.stringify(rows.map(x=>({url:x.url,title:x.title,lang:x.language}))));
})().catch(e=>{console.error(e);process.exit(1)});
'''

FREMBED_HARNESS = r'''
const fs=require('fs'),vm=require('vm');
const source=fs.readFileSync(process.argv[2],'utf8');
global.module={exports:{}}; global.exports=global.module.exports;
''' + ENCODERS + r'''
global.fetch=async function(url,opts){
  url=String(url);
  if(url.includes('/api/films?id=456')) return resp(url,JSON.stringify({title:'Test Movie',links:[
    {url:'https://uqload.test/embed-abc.html',lang:'VF',host:{slug:'uqload'}},
    {url:'https://voe.test/e/abc',lang:'VF',host:{slug:'voe'}},
    {url:'https://voe.test/e/vostfr',lang:'VOSTFR',host:{slug:'voe'}}
  ]}),'application/json');
  if(url==='https://uqload.test/embed-abc.html') return resp(url,'<script>jw.setup({sources:[{file:"https://strm8.uqload.vc/hls2/master.m3u8?t=2"}]})</script>');
  if(url==='https://voe.test/e/abc') return resp(url,'<script type="application/json">'+encodeVoe({source:'https://voe.test/hls/master.m3u8?t=3'})+'</script>');
  if(url==='https://voe.test/e/vostfr') return resp(url,'<script type="application/json">'+encodeVoe({source:'https://voe.test/vostfr/master.m3u8?t=5'})+'</script>');
  if(/^https:\/\/(strm8\.uqload\.vc\/hls2|voe\.test\/(?:hls|vostfr))\/master\.m3u8/.test(url)) return resp(url,'#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1,RESOLUTION=1920x1080\nchild.m3u8\n');
  return resp(url,'not found','text/plain',404);
};
global.__nuvioCoreGetTmdbDataV1=async()=>({metadata:{title:'Test Movie',release_date:'2026-01-01'}});
vm.runInThisContext(source,{filename:'frembed_bundle.js'});
(async()=>{
  const rows=await global.__niakvioProviderRuntimeResolverV1.resolve([{tmdbId:'456',mediaType:'movie'}],{});
  console.log(JSON.stringify(rows.map(x=>({url:x.url,lang:x.language}))));
})().catch(e=>{console.error(e);process.exit(1)});
'''


def run(bundle: str, harness: str) -> list[dict]:
    with tempfile.TemporaryDirectory(prefix="niakvio-multihost-") as tmp:
        provider = Path(tmp) / "provider.cjs"
        runner = Path(tmp) / "runner.cjs"
        provider.write_text(bundle, encoding="utf-8")
        runner.write_text(harness, encoding="utf-8")
        proc = subprocess.run(
            ["node", str(runner), str(provider)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            check=False,
            timeout=30,
        )
        assert proc.returncode == 0, proc.stdout + proc.stderr
        return json.loads(proc.stdout.strip().splitlines()[-1])


fs_bundle = frenchstream_runtime_v4.apply(BASE_PROVIDER, {"base": "https://fs11.site", "max_streams": 40})
assert frenchstream_runtime_v4.apply(fs_bundle, {"base": "https://fs11.site", "max_streams": 40}) == fs_bundle
fs_rows = run(fs_bundle, FS_HARNESS)
assert len(fs_rows) == 25, fs_rows
urls = {row["url"] for row in fs_rows}
expected_urls = {
    "https://cdn.test/vidzy/master.m3u8?t=1",
    "https://strm8.uqload.vc/hls2/master.m3u8?t=2",
    "https://voe.test/hls/master.m3u8?t=3",
    "https://netu.test/hls/master.m3u8?t=4",
    "https://voe.test/vostfr/master.m3u8?t=5",
    "https://cdn.test/vidara/master.m3u8?t=6",
    "https://voe.test/long/master.m3u8?t=7",
    "https://cdn.test/multinest/master.m3u8?t=8",
    "https://cdn.test/nested/master.m3u8?t=9",
    "https://cdn.test/encoded/master.m3u8?t=11",
    "https://cdn.test/pct/master.m3u8?t=12",
}
expected_urls |= {f"https://multi.test/hls/master.m3u8?t=10&q={i}" for i in range(1, 15)}
assert urls == expected_urls, fs_rows
assert {row["lang"] for row in fs_rows} == {"VF", "VOSTFR"}
assert any("Vidzy" in row["title"] for row in fs_rows)
assert any("Netu" in row["title"] for row in fs_rows)
assert any("VIDARA" in row["title"].upper() for row in fs_rows), fs_rows

frembed_bundle = frembed_runtime_v1.apply(BASE_PROVIDER, {"base": "https://frembed.cv", "max_streams": 40})
frembed_rows = run(frembed_bundle, FREMBED_HARNESS)
assert len(frembed_rows) == 3, frembed_rows
assert {row["url"] for row in frembed_rows} == {
    "https://strm8.uqload.vc/hls2/master.m3u8?t=2",
    "https://voe.test/hls/master.m3u8?t=3",
    "https://voe.test/vostfr/master.m3u8?t=5",
}, frembed_rows

ge_bundle = global_media_enrichment_v1.apply(
    "globalThis.getStreams=async function(){return [{name:'embed',url:'https://multi.test/e/multi'}]};\n",
    {"max_rows": 40, "max_candidates": 40, "max_depth": 4},
)
GE_HARNESS = r'''
const fs=require('fs'),vm=require('vm');
const source=fs.readFileSync(process.argv[2],'utf8');
global.module={exports:null};global.exports=global.module.exports;
''' + ENCODERS + r'''
global.fetch=async function(url){
  url=String(url);
  if(url==='https://multi.test/e/multi'){var tags='';for(var mi=1;mi<=14;mi++)tags+='<source src="https://multi.test/hls/master.m3u8?t=10&q='+mi+'">';return resp(url,'<video>'+tags+'</video>')}
  if(/^https:\/\/multi\.test\/hls\/master\.m3u8\?t=10&q=(?:[1-9]|1[0-4])$/.test(url)) return resp(url,'#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\nseg.ts\n');
  return resp(url,'not found','text/plain',404);
};
vm.runInThisContext(source,{filename:'ge_bundle.js'});
(async()=>{
  const v=await globalThis.getStreams({tmdbId:'1',mediaType:'movie'});
  const list=Array.isArray(v)?v:(v.streams||[]);
  console.log(JSON.stringify(list.map(x=>({url:x.url,isDirect:x.isDirect}))));
})().catch(e=>{console.error(e);process.exit(1)});
'''
ge_rows = run(ge_bundle, GE_HARNESS)
assert {row["url"] for row in ge_rows} == {f"https://multi.test/hls/master.m3u8?t=10&q={i}" for i in range(1, 15)}, ge_rows
assert len(ge_rows) == 14, ge_rows
assert all(row["isDirect"] is True for row in ge_rows), ge_rows

print("multihost player resolution passed: Frenchstream (Vidzy, Uqload, Voe 21 redirections, Netu, Vidara API, iframes, VOSTFR, 14 liens même hôte), Frembed 3 flux, global enrichment 14 liens")
