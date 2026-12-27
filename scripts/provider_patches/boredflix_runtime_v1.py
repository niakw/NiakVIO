#!/usr/bin/env python3
"""Boredflix runtime Lego (TMDB-direct via Boredflix VidRock source).

Boredflix embeds a rotating list of third-party source players on
``/watch/movie/{id}`` and ``/watch/tv/{id}/{season}/{episode}``.  The current
VidRock source exposes a plain JSON endpoint keyed by TMDB id whose server URLs
are AES-256-GCM tokens.  Decrypted URLs are accepted only after a 2xx manifest
probe whose body starts with ``#EXTM3U``.
"""
from __future__ import annotations

import json
from typing import Any

try:
    from media_height_probe_js import MEDIA_HEIGHT_JS
except ModuleNotFoundError:
    import importlib.util as _ilu
    import os as _os

    _mh_spec = _ilu.spec_from_file_location("media_height_probe_js", _os.path.join(_os.path.dirname(__file__), "media_height_probe_js.py"))
    if _mh_spec is None or _mh_spec.loader is None:
        raise
    _mh_module = _ilu.module_from_spec(_mh_spec)
    _mh_spec.loader.exec_module(_mh_module)
    MEDIA_HEIGHT_JS = _mh_module.MEDIA_HEIGHT_JS
from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.BOREDFLIX.RUNTIME.V1"
MARKER = "NIAKVIO_BOREDFLIX_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_BOREDFLIX_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){
  "use strict";
  function s(v){return String(v==null?"":v).trim()}
  var SBOX=[99,124,119,123,242,107,111,197,48,1,103,43,254,215,171,118,202,130,201,125,250,89,71,240,173,212,162,175,156,164,114,192,183,253,147,38,54,63,247,204,52,165,229,241,113,216,49,21,4,199,35,195,24,150,5,154,7,18,128,226,235,39,178,117,9,131,44,26,27,110,90,160,82,59,214,179,41,227,47,132,83,209,0,237,32,252,177,91,106,203,190,57,74,76,88,207,208,239,170,251,67,77,51,133,69,249,2,127,80,60,159,168,81,163,64,143,146,157,56,245,188,182,218,33,16,255,243,210,205,12,19,236,95,151,68,23,196,167,126,61,100,93,25,115,96,129,79,220,34,42,144,136,70,238,184,20,222,94,11,219,224,50,58,10,73,6,36,92,194,211,172,98,145,149,228,121,231,200,55,109,141,213,78,169,108,86,244,234,101,122,174,8,186,120,37,46,28,166,180,198,232,221,116,31,75,189,139,138,112,62,181,102,72,3,246,14,97,53,87,185,134,193,29,158,225,248,152,17,105,217,142,148,155,30,135,233,206,85,40,223,140,161,137,13,191,230,66,104,65,153,45,15,176,84,187,22];
  function hex(v){var out=[];for(var i=0;i<v.length;i+=2)out.push(parseInt(v.slice(i,i+2),16));return new Uint8Array(out)}
  function b64url(v){
    var x=s(v).replace(/-/g,"+").replace(/_/g,"/");while(x.length%4)x+="=";
    if(typeof atob==="function"){
      try{var raw=atob(x),o=new Uint8Array(raw.length);for(var i=0;i<raw.length;i++)o[i]=raw.charCodeAt(i)&255;return o}catch(_e){}
    }
    var chars="ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/",clean=x.replace(/=+$/g,""),bytes=[],acc=0,bits=0;
    for(var j=0;j<clean.length;j++){
      var n=chars.indexOf(clean.charAt(j));if(n<0)return new Uint8Array(0);acc=(acc<<6)|n;bits+=6;
      if(bits>=8){bits-=8;bytes.push((acc>>bits)&255)}
    }
    return new Uint8Array(bytes);
  }
  function xtime(a){return ((a<<1)^((a&128)?0x11b:0))&255}
  function expand(key){
    var w=new Uint8Array(240);w.set(key);var n=32,rcon=1,t=[0,0,0,0];
    while(n<240){
      for(var i=0;i<4;i++)t[i]=w[n-4+i];
      if(n%32===0){var z=t[0];t[0]=SBOX[t[1]]^rcon;t[1]=SBOX[t[2]];t[2]=SBOX[t[3]];t[3]=SBOX[z];rcon=xtime(rcon)}
      else if(n%32===16){for(var j=0;j<4;j++)t[j]=SBOX[t[j]]}
      for(var k=0;k<4;k++){w[n]=w[n-32]^t[k];n++}
    }
    return w;
  }
  function addKey(st,w,round){var o=round*16;for(var i=0;i<16;i++)st[i]^=w[o+i]}
  function sub(st){for(var i=0;i<16;i++)st[i]=SBOX[st[i]]}
  function shift(st){var t=new Uint8Array(st);for(var r=0;r<4;r++)for(var c0=0;c0<4;c0++)st[4*c0+r]=t[4*((c0+r)%4)+r]}
  function mix(st){
    for(var c0=0;c0<4;c0++){
      var i=4*c0,a=st[i],b=st[i+1],d=st[i+2],e=st[i+3],x=a^b^d^e;
      st[i]=a^x^xtime(a^b);st[i+1]=b^x^xtime(b^d);st[i+2]=d^x^xtime(d^e);st[i+3]=e^x^xtime(e^a);
    }
  }
  function aes(block,w){var st=new Uint8Array(block);addKey(st,w,0);for(var r=1;r<14;r++){sub(st);shift(st);mix(st);addKey(st,w,r)}sub(st);shift(st);addKey(st,w,14);return st}
  function xor(a,b){var o=new Uint8Array(a.length);for(var i=0;i<a.length;i++)o[i]=a[i]^b[i];return o}
  function gfMul(x,y){
    var z=new Uint8Array(16),v=new Uint8Array(y);
    for(var i=0;i<128;i++){
      if((x[Math.floor(i/8)]>>(7-(i%8)))&1)for(var j=0;j<16;j++)z[j]^=v[j];
      var lsb=v[15]&1;for(var k=15;k>=0;k--)v[k]=(v[k]>>>1)|(k?v[k-1]<<7:0);if(lsb)v[0]^=0xe1;
    }
    return z;
  }
  function u64bits(n){var o=new Uint8Array(8),bits=n*8;for(var i=7;i>=0;i--){o[i]=bits&255;bits=Math.floor(bits/256)}return o}
  function ghash(h,data){var y=new Uint8Array(16);for(var off=0;off<data.length;off+=16){var b=new Uint8Array(16);b.set(data.slice(off,off+16));y=gfMul(xor(y,b),h)}return y}
  function j0(iv){var j=new Uint8Array(16);j.set(iv.slice(0,12),0);j[15]=1;return j}
  function inc32(v){var o=new Uint8Array(v);for(var i=15;i>=12;i--){o[i]=(o[i]+1)&255;if(o[i]!==0)break}return o}
  function equal(a,b){if(a.length!==b.length)return false;var d=0;for(var i=0;i<a.length;i++)d|=a[i]^b[i];return d===0}
  function utf8(bytes){
    try{if(typeof TextDecoder!=="undefined")return new TextDecoder("utf-8",{fatal:true}).decode(bytes)}catch(_e){}
    var raw="";for(var i=0;i<bytes.length;i++)raw+=String.fromCharCode(bytes[i]);try{return decodeURIComponent(escape(raw))}catch(_e){return raw}
  }
  function decryptToken(token){
    var raw=b64url(token);if(raw.length<=28)return null;
    var iv=raw.slice(0,12),ct=raw.slice(12,raw.length-16),tag=raw.slice(raw.length-16),w=expand(hex(c.keyHex));
    var h=aes(new Uint8Array(16),w),j=j0(iv),ctr=new Uint8Array(j),plain=new Uint8Array(ct.length);
    for(var off=0;off<ct.length;off+=16){ctr=inc32(ctr);var ks=aes(ctr,w);for(var n=0;n<Math.min(16,ct.length-off);n++)plain[off+n]=ct[off+n]^ks[n]}
    var pad=ct.length%16?16-(ct.length%16):0,lenBlock=new Uint8Array(16);lenBlock.set(u64bits(0),0);lenBlock.set(u64bits(ct.length),8);
    var auth=new Uint8Array(ct.length+pad+16);auth.set(ct);auth.set(lenBlock,ct.length+pad);
    var expected=xor(aes(j,w),ghash(h,auth));if(!equal(expected.slice(0,16),tag))return null;
    var out=s(utf8(plain));return /^https?:\/\//i.test(out)?out:null;
  }
  function requestArgs(args){
    var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
    var rawType=s((obj&&(obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.type))||args[1]||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||"movie").toLowerCase();
    if(rawType==="series")rawType="tv";
    var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
    return {
      id:id,
      type:rawType==="movie"?"movie":"tv",
      season:Number((obj&&obj.season)!=null?obj.season:(args[2]!=null?args[2]:ctx.season))||0,
      episode:Number((obj&&obj.episode)!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode))||0,
      title:s((obj&&(obj.title||obj.name))||ctx.title||((obj&&obj.metadata)||{}).title||((obj&&obj.metadata)||{}).name||"")
    };
  }
  async function fillTitle(q){
    if(q.title)return;
    try{var cache=g&&g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var key=(q.type==="movie"?"movie":"tv")+":"+q.id,row=cache[key];if(row&&typeof row.then==="function")row=await row;var md=row&&(row.metadata||row);if(md&&typeof md==="object"){q.title=s(md.title||md.name||md.original_title||md.original_name);if(q.title)return}}}catch(_e){}
    try{var getter=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.id,mediaType:q.type,tmdbNamespace:q.type,season:q.season,episode:q.episode});var md2=res&&(res.metadata||res);if(md2&&typeof md2==="object")q.title=s(md2.title||md2.name||md2.original_title||md2.original_name)}}catch(_e){}
  }
  function headers(){return {"User-Agent":c.userAgent,"Origin":c.origin,"Referer":c.referer,"Accept":"application/json,text/plain,*/*","Accept-Language":"en-US,en;q=0.9"}}
  /* MEDIA_HEIGHT_JS */
  function hlsResolutionHeight(line){var m=/RESOLUTION\s*=\s*(\d{2,5})\s*[xX]\s*(\d{2,5})/i.exec(line||"");return m?Number(m[2])||0:0}
  function hlsBandwidth(line){var m=/BANDWIDTH\s*=\s*(\d+)/i.exec(line||"");return m?Number(m[1])||0:0}
  function qualityFromManifest(text){
    var hs={},count=0,re=/RESOLUTION\s*=\s*\d{2,5}\s*[xX]\s*(\d{2,5})/gi,m;
    while((m=re.exec(text||""))!==null){count++;hs[String(Number(m[1])||0)]=1}
    if(!count)return "";
    var keys=Object.keys(hs);if(keys.length!==1)return "Adaptive";
    return mediaQualityFromHeight(Number(keys[0])||0);
  }
  async function readHls(url){
    try{
      var r=await g.fetch(url,{headers:headers(),redirect:"follow"});if(!r||!r.ok)return null;
      var ct=s(r.headers&&r.headers.get?r.headers.get("content-type"):"").toLowerCase();
      var text=await r.text();
      if(/^\s*(?:<!doctype|<html|<body|\{|\[)/i.test(text)||!/^#EXTM3U/m.test(text))return null;
      return {url:s(r.url)||url,text:text,contentType:ct};
    }catch(_e){return null}
  }
  async function probeMediaPlaylist(url,text,declaredHeight){
    if(!/#EXTINF\s*:/i.test(text))return null;
    var seg="",lines=s(text).split(/\r?\n/);
    for(var i=0;i<lines.length;i++){var line=s(lines[i]);if(line&&line.charAt(0)!=="#"){seg=line;break}}
    if(!seg)return null;
    try{seg=new URL(seg,url).toString()}catch(_e){return null}
    var bytes=null,total=0;
    try{
      var sr=await g.fetch(seg,{headers:Object.assign({},headers(),{Range:"bytes=0-65535"}),redirect:"follow"});
      if(!sr||!sr.ok)return null;
      total=Number(sr.headers&&sr.headers.get?sr.headers.get("content-length"):0)||0;
      var cr=s(sr.headers&&sr.headers.get?sr.headers.get("content-range"):""),cm=/\/(\d+)\s*$/.exec(cr);if(cm)total=Number(cm[1])||total;
      if(total>0&&total<50000)return null;
      if(typeof sr.arrayBuffer!=="function")return null;
      var raw=new Uint8Array(await sr.arrayBuffer());
      if(raw.length>65535)bytes=raw.subarray(0,65535);else bytes=raw;
    }catch(_e){return null}
    var dim=probeMediaDimensions(bytes);
    if(dim.image&&!dim.video)return null;
    if(!dim.video&&!dim.ts&&!dim.height&&!dim.width)return null;
    var height=Number(dim.height||0)||Number(declaredHeight||0)||0;
    var width=Number(dim.width||0)||0;
    return {height:height,width:width,quality:mediaQualityFromHeight(height),measured:Number(dim.height||0)>0};
  }
  async function probeHls(url){
    var root=await readHls(url);if(!root)return [];
    var text=root.text,baseUrl=root.url;
    if(/#EXT-X-STREAM-INF\s*:/i.test(text)){
      var lines=text.split(/\r?\n/),variants=[],pending=null;
      for(var i=0;i<lines.length;i++){
        var line=s(lines[i]);
        if(/^#EXT-X-STREAM-INF\s*:/i.test(line)){pending={height:hlsResolutionHeight(line),bandwidth:hlsBandwidth(line)};continue}
        if(!line||line.charAt(0)==="#"||!pending)continue;
        var variantUrl="";try{variantUrl=new URL(line,baseUrl).toString()}catch(_e){variantUrl=""}
        if(variantUrl)variants.push({url:variantUrl,declaredHeight:pending.height,bandwidth:pending.bandwidth});
        pending=null;
      }
      if(!variants.length)return [];
      var hasAudioGroup=/^#EXT-X-MEDIA\s*:[^\n]*TYPE\s*=\s*AUDIO/im.test(text);
      variants.sort(function(a,b){return (b.declaredHeight-a.declaredHeight)||(b.bandwidth-a.bandwidth)});
      var heights={};for(var hi=0;hi<variants.length;hi++)if(variants[hi].declaredHeight)heights[String(variants[hi].declaredHeight)]=1;
      if(hasAudioGroup){
        var first=variants[0],firstText=await readHls(first.url);if(!firstText)return [];
        var firstProbe=await probeMediaPlaylist(first.url,firstText.text,first.declaredHeight);if(!firstProbe)return [];
        var adaptive=Object.keys(heights).length>1;
        return [{url:baseUrl,height:firstProbe.height,width:firstProbe.width,quality:adaptive?"Adaptive":(firstProbe.quality||mediaQualityFromHeight(first.declaredHeight)),measured:firstProbe.measured,adaptive:adaptive}];
      }
      var out=[],seenVariant={};
      for(var vi=0;vi<variants.length&&out.length<16;vi++){
        var v=variants[vi];if(seenVariant[v.url])continue;seenVariant[v.url]=1;
        var vt=await readHls(v.url);if(!vt)continue;
        var pr=await probeMediaPlaylist(v.url,vt.text,v.declaredHeight);if(!pr)continue;
        out.push({url:v.url,height:pr.height,width:pr.width,quality:pr.quality||mediaQualityFromHeight(v.declaredHeight),declaredHeight:v.declaredHeight,measured:pr.measured});
      }
      return out;
    }
    var mediaProbe=await probeMediaPlaylist(baseUrl,text,0);
    if(!mediaProbe)return [];
    return [{url:baseUrl,height:mediaProbe.height,width:mediaProbe.width,quality:mediaProbe.quality,measured:mediaProbe.measured}];
  }
  async function resolve(args){
    var q=requestArgs(args);if(!/^\d+$/.test(q.id))return[];if(q.type==="tv"&&(q.season<0||!Number.isInteger(q.season)||q.season>10000||!Number.isInteger(q.episode)||q.episode<1||q.episode>100000))return[];
    await fillTitle(q);
    var base=s(c.base).replace(/\/+$/,"");if(!/^https?:\/\//i.test(base))return [];
    var url=base+"/api/"+q.type+"/"+encodeURIComponent(q.id);if(q.type==="tv")url+="/"+q.season+"/"+q.episode;
    var response,data;try{response=await g.fetch(url,{headers:headers(),redirect:"follow"});if(!response||!response.ok)return [];data=await response.json()}catch(_e){return []}
    if(!data||typeof data!=="object"||Array.isArray(data))return [];
    var ordered=[],seenName=Object.create(null),preferred=q.type==="movie"&&Array.isArray(c.movieServerOrder)?c.movieServerOrder:(Array.isArray(c.serverOrder)?c.serverOrder:[]);
    for(var pi=0;pi<preferred.length;pi++){var pn=s(preferred[pi]);if(pn&&data[pn]&&!seenName[pn]){seenName[pn]=1;ordered.push(pn)}}
    /* NIAKVIO_VIDROCK_LUNA_ALL_LANES_EXCLUSION_V1 */
    Object.keys(data).forEach(function(name){if(!seenName[name]&&!(Array.isArray(c.excludedServers)&&c.excludedServers.indexOf(name)>=0)){seenName[name]=1;ordered.push(name)}});
    var out=[],seenStream=Object.create(null);
    for(var i=0;i<ordered.length;i++){
      var name=ordered[i],row=data[name];if(Array.isArray(c.excludedServers)&&c.excludedServers.indexOf(name)>=0)continue;if(!row||typeof row!=="object")continue;
      var token=s(row.url);if(!token)continue;
      var media=decryptToken(token);if(!media)continue;
      var probes=await probeHls(media);if(!probes.length)continue;
      var language=s(row.language)||"Original";
      for(var pi=0;pi<probes.length&&out.length<c.maxStreams;pi++){
        var probeRow=probes[pi]||{},streamUrl=s(probeRow.url);if(!streamUrl)continue;
        var streamQuality=s(probeRow.quality);
        var streamKey=streamUrl+"|"+name+"|"+streamQuality;
        if(seenStream[streamKey])continue;seenStream[streamKey]=1;
        var sourceLabel=name+(streamQuality?" "+streamQuality:"");
        var label=s(c.brand||"Boredflix")+" | "+sourceLabel+(q.title?" | "+q.title:"");
        var streamRow={
          name:label,
          title:label,
          url:streamUrl,
          language:language,
          headers:headers(),
          provider:c.provider||"boredflix",
          sourceProvider:name,
          sourceName:name,
          server:name,
          sourceLabel:sourceLabel,
          niakvioIdentityAuthority:"tmdb-direct-route-v1",
          niakvioIdentityTmdbId:q.id,
          niakvioIdentityMediaType:q.type,
          niakvioIdentitySeason:q.season,
          niakvioIdentityEpisode:q.episode,
          niakvioPresentationOnly:true
        };
        if(streamQuality)streamRow.quality=streamQuality;
        if(Number(probeRow.height)>0){streamRow.height=Number(probeRow.height);streamRow.measuredHeight=Number(probeRow.height);if(probeRow.measured)streamRow.qualityMeasured=true}
        if(Number(probeRow.width)>0&&Number(probeRow.height)>0)streamRow.resolution=Number(probeRow.width)+"x"+Number(probeRow.height);
        out.push(streamRow);
      }
    }
    return out;
  }
  try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:s(c.provider||"boredflix"),resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "provider": "boredflix",
        "brand": str(cfg.get("brand") or "Boredflix"),
        "base": str(cfg.get("base") or "https://vidrock.to").rstrip("/"),
        "keyHex": str(
            cfg.get("key_hex")
            or "7f3e9c2a8b5d1f4e6a9c3b7d2e5f8a1c4b6d9e2f5a8c1b4d7e9f2a5c8b1d4e7f"
        ),
        "origin": str(cfg.get("origin") or "https://vidrock.to"),
        "referer": str(cfg.get("referer") or "https://vidrock.to/"),
        "userAgent": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "serverOrder": cfg.get("server_order") or ["Atlas", "Luna", "Orion", "Astra", "Nova", "Lyra", "Elara"],
        "movieServerOrder": cfg.get("movie_server_order") or ["Atlas", "Orion", "Astra", "Nova", "Lyra", "Elara"],
        "movieExcludedServers": cfg.get("movie_excluded_servers") or ["Luna"],
        "excludedServers": cfg.get("excluded_servers") or ["Luna"],
        "maxStreams": max(1, min(40, int(cfg.get("max_streams") or 40))),
    }
    wrapper = WRAPPER.replace("/* MEDIA_HEIGHT_JS */", MEDIA_HEIGHT_JS).replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "identity": "tmdb-direct",
            "api": "plain-tmdb-id",
            "terminal": "2xx + EXTM3U",
            "qualityAuthority": "measured-media-height-v2",
            "variantGrouping": "separate-variant-streams",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
            "legacyExecutableSeed": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
