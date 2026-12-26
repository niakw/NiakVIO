#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
PATCH = ROOT / "scripts/provider_patches/kurage_runtime_v1.py"
spec = importlib.util.spec_from_file_location("kurage_runtime_v1_mp4", PATCH)
assert spec is not None and spec.loader is not None
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

BASE = '"use strict";\nmodule.exports={getStreams:async()=>[]};\n'
PATCHED = mod.apply(BASE)
assert "NIAKVIO_KURAGE_RUNTIME_V1" in PATCHED
assert "function mp4Dimensions(" in PATCHED
assert "Range" in PATCHED

NODE = r'''
global.__nuvioCoreGetTmdbDataV1=async()=>({
  state:'ok',
  metadata:{id:280049,name:'Hell Mode',original_name:'Hell Mode',first_air_date:'2025-01-01'},
  episodeMetadata:{air_date:'2026-03-10'}
});
const requests=[];
function writeTkhd(bytes,offset,width,height){
  const dv=new DataView(bytes.buffer,bytes.byteOffset+offset,92);
  dv.setUint32(0,92);
  bytes.set([116,107,104,100],offset+4);
  bytes[offset+8]=0;
  dv.setUint32(84,Math.round(width*65536));
  dv.setUint32(88,Math.round(height*65536));
}
function mp4HeadBytes(){
  const b=new Uint8Array(256);
  writeTkhd(b,0,1280,720);
  return b;
}
function mp4HeadWithoutMoov(){
  const b=new Uint8Array(131072);
  b.set([0,0,0,32,102,116,121,112,105,115,111,109],0);
  b.set([0,0,0,8,102,114,101,101],32);
  const dv=new DataView(b.buffer,b.byteOffset+40,8);
  dv.setUint32(0,71820915);
  b.set([109,100,97,116],44);
  return b;
}
function mp4TailBytes(){
  const b=new Uint8Array(2*1024*1024);
  // moov starts near the beginning of the final 2 MB; video tkhd is early in
  // moov, while the zero-sized audio/video-less tkhd sits later.
  b.set([109,111,111,118],10);
  writeTkhd(b,64,640,360);
  writeTkhd(b,1000000,0,0);
  return b;
}
global.fetch=async(url,opt={})=>{
  const text=String(url);
  const headers=opt.headers||{};
  if(text.includes('graphql.anilist.co')){
    const body=JSON.parse(String(opt.body||'{}'));
    if(body.variables&&body.variables.search){
      return {ok:true,status:200,json:async()=>({data:{Page:{media:[{
        id:101,type:'ANIME',format:'TV',title:{english:'Hell Mode',romaji:'Hell Mode',native:null},
        startDate:{year:2025,month:1,day:1},episodes:12,relations:{edges:[]}
      }]}}})};
    }
    throw new Error('unexpected AniList id query');
  }
  if(text.includes('/api/trpc/')){
    const parsed=new URL(text);
    const input=JSON.parse(parsed.searchParams.get('input'));
    const payload=input.json||{};
    if(parsed.pathname.endsWith('/catalog.anilistInfo')){
      return {ok:true,status:200,json:async()=>({result:{data:{json:{id:101,anilistId:101}}}})};
    }
    if(parsed.pathname.endsWith('/episodes.source')){
      if(String(payload.language).toLowerCase()==='dub'){
        return {ok:true,status:200,json:async()=>({result:{data:{json:{available:false}}}})};
      }
      const media=Number(payload.episode)===2?'/api/proxy/tail-token':'/api/proxy/head-token';
      return {ok:true,status:200,json:async()=>({result:{data:{json:{
        available:true,sourceType:'mp4',url:media,label:'Server 2',language:'sub',
        servers:[{url:media,language:'sub',label:'Server 2',sourceType:'mp4'}]
      }}}})};
    }
    throw new Error('unexpected trpc path '+parsed.pathname);
  }
  if(text.includes('/api/proxy/head-token')||text.includes('/api/proxy/tail-token')){
    const rangeHeader=String(headers.Range||'');
    requests.push({url:text,range:rangeHeader});
    if(text.includes('/api/proxy/tail-token')&&rangeHeader==='bytes=0-131071'){
      return {
        ok:true,status:206,url:text,
        headers:{get:(key)=>{
          const k=String(key).toLowerCase();
          if(k==='content-type')return 'video/mp4';
          if(k==='content-range')return 'bytes 0-131071/63447918';
          if(k==='content-length')return '131072';
          return '';
        }},
        arrayBuffer:async()=>mp4HeadWithoutMoov().buffer
      };
    }
    if(text.includes('/api/proxy/tail-token')&&rangeHeader!=='bytes=61350766-63447917'){
      throw new Error('unexpected tail range '+rangeHeader);
    }
    if(text.includes('/api/proxy/head-token')&&rangeHeader!=='bytes=0-131071'){
      throw new Error('unexpected head range '+rangeHeader);
    }
    const bytes=text.includes('/api/proxy/tail-token')?mp4TailBytes():mp4HeadBytes();
    return {
      ok:true,status:206,url:text,
      headers:{get:(key)=>{
        const k=String(key).toLowerCase();
        if(k==='content-type')return 'video/mp4';
        if(k==='content-range'){
          return text.includes('/api/proxy/tail-token')
            ?'bytes 61350766-63447917/63447918'
            :'bytes 0-131071/63447918';
        }
        if(k==='content-length')return String(bytes.byteLength);
        return '';
      }},
      arrayBuffer:async()=>bytes.buffer.slice(bytes.byteOffset,bytes.byteOffset+bytes.byteLength)
    };
  }
  throw new Error('unexpected fetch '+text);
};
require(process.argv[2]);
(async()=>{
  const runtime=global.__niakvioProviderRuntimeResolverV1;
  if(!runtime||runtime.provider!=='kurage')throw new Error('Kurage runtime not registered');
  const head=await runtime.resolve([{tmdbId:'280049',canonicalMediaType:'anime',mediaType:'tv',season:1,episode:1}],{});
  if(!Array.isArray(head)||head.length!==1)throw new Error('expected one Kurage head row '+JSON.stringify(head));
  const headRow=head[0];
  if(headRow.quality!=='720p'||headRow.height!==720||headRow.width!==1280||headRow.resolution!=='1280x720')
    throw new Error('head MP4 track dimensions not projected: '+JSON.stringify(headRow));
  const tail=await runtime.resolve([{tmdbId:'280049',canonicalMediaType:'anime',mediaType:'tv',season:1,episode:2}],{});
  if(!Array.isArray(tail)||tail.length!==1)throw new Error('expected one Kurage tail row '+JSON.stringify(tail));
  const tailRow=tail[0];
  if(tailRow.quality!=='360p'||tailRow.height!==360||tailRow.width!==640||tailRow.resolution!=='640x360')
    throw new Error('tail MP4 track dimensions not projected: '+JSON.stringify(tailRow));
  if(!requests.some(r=>r.url.includes('tail-token')&&r.range==='bytes=61350766-63447917'))
    throw new Error('2 MiB tail Range probe missing '+JSON.stringify(requests));
  console.log('KURAGE_MP4_QUALITY_OK head=720p tail=360p resolution=640x360');
})().catch(e=>{console.error(e);process.exit(1)});
'''

with tempfile.TemporaryDirectory() as tmp:
    tmp_path = Path(tmp)
    provider = tmp_path / "provider.cjs"
    runner = tmp_path / "runner.cjs"
    provider.write_text(PATCHED, encoding="utf-8")
    runner.write_text(NODE, encoding="utf-8")
    result = subprocess.run(
        ["node", str(runner), str(provider)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "KURAGE_MP4_QUALITY_OK head=720p tail=360p resolution=640x360" in result.stdout

print("kurage MP4 dimensions quality test passed")
