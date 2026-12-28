#!/usr/bin/env python3
"""Cinegram runtime v2 via the public VidBolt iframe embed API.

cinegram.tv is behind a Cloudflare challenge.  The player it embeds, VidBolt,
serves a public iframe page keyed directly by TMDB id:

* movie: ``https://vidbolt.xyz/movie/<tmdbId>``
* tv/anime: ``https://vidbolt.xyz/tv/<tmdbId>/<season>/<episode>``

The iframe page carries a short-lived ``window.__vbTok`` token.  ``GET
/api/resolve`` with that token returns HLS sources.  Each source manifest is
validated as EXTM3U before it is returned.  Identity is the TMDB route itself
(``tmdb-direct-route-v1``).
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.CINEGRAM.RUNTIME.V2"
MARKER = "NIAKVIO_CINEGRAM_RUNTIME_V2"

WRAPPER = r'''/* NIAKVIO_CINEGRAM_RUNTIME_V2 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},Number(ms)||12000);return ctrl.signal}}catch(_e){}return undefined}
function headers(extra){var h={"User-Agent":c.userAgent,"Accept-Language":"en-US,en;q=0.9"};if(extra)for(var k in extra)h[k]=extra[k];return h}
async function get(url,hdrs){try{var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:hdrs,signal:timeoutSignal(c.timeout)});var t=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:t||""}}catch(_e){return{ok:false,status:0,url:url,text:""}}}
function request(args){var first=args&&args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 if(!/^[1-9][0-9]{0,14}$/.test(raw))return null;
 var media=s((o&&(o.nuvioInputMediaType||o.semanticType||o.canonicalMediaType||o.mediaType||o.media_type||o.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
 if(media==="series"||media==="show")media="tv";if(media!=="movie"&&media!=="tv"&&media!=="anime")return null;
 var episodic=media!=="movie";
 var season=Number(o&&o.season!=null?o.season:(args[2]!=null?args[2]:ctx.season)),episode=Number(o&&o.episode!=null?o.episode:(args[3]!=null?args[3]:ctx.episode));
 if(episodic&&(!Number.isInteger(season)||season<0||season>100||!Number.isInteger(episode)||episode<1||episode>5000))return null;
 return{tmdbId:raw,mediaType:media,episodic:episodic,season:episodic?season:0,episode:episodic?episode:0};
}
function qualityOf(src){var q=s(src&&src.quality);if(q&&!/^auto$/i.test(q)){if(/^4k$/i.test(q))return"2160p";return q}var arr=src&&src.qualities||[],best=0,bestLabel="";for(var i=0;i<arr.length;i++){var m=/^(\d{3,4})p$/i.exec(s(arr[i]));if(m){var n=Number(m[1]);if(n>best){best=n;bestLabel=n+"p"}}}return bestLabel||"HD"}
async function resolve(args,_ctx){var q=request(args);if(!q)return[];
 var base=s(c.vidboltBase).replace(/\/+$/,"");
 var embed=base+(q.episodic?("/tv/"+encodeURIComponent(q.tmdbId)+"/"+encodeURIComponent(String(q.season))+"/"+encodeURIComponent(String(q.episode))):("/movie/"+encodeURIComponent(q.tmdbId)));
 var eh=headers({"Accept":"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8","Referer":base+"/","Sec-Fetch-Dest":"iframe","Sec-Fetch-Mode":"navigate","Sec-Fetch-Site":"cross-site","Sec-Fetch-User":"?1","Upgrade-Insecure-Requests":"1"});
 var er=await get(embed,eh);if(!er.ok)return[];var tm=/window\.__vbTok="([^"]+)"/.exec(er.text||"");if(!tm)return[];
 var api=base+"/api/resolve?type="+(q.episodic?"tv":"movie")+"&id="+encodeURIComponent(q.tmdbId)+(q.episodic?("&season="+encodeURIComponent(String(q.season))+"&episode="+encodeURIComponent(String(q.episode))):"")+"&hevc=0";
 var ah=headers({"Accept":"*/*","Referer":embed,"Origin":base,"Sec-Fetch-Site":"same-origin","Sec-Fetch-Mode":"cors","Sec-Fetch-Dest":"empty","X-Vb-Token":tm[1]});
 var ar=await get(api,ah);if(!ar.ok)return[];var data=null;try{data=JSON.parse(ar.text||"")}catch(_e){return[]}
 var sources=data&&data.stream&&Array.isArray(data.stream.sources)?data.stream.sources:[];var out=[],seen={},limit=Math.max(1,Math.min(Number(c.maxStreams)||40,40));
 for(var i=0;i<sources.length&&out.length<limit;i++){var src=sources[i]||{},url=s(src.url);if(!/^https?:\/\//i.test(url)||seen[url])continue;
  var kind=s(src.kind||src.type||"").toLowerCase(),isHls=/\.m3u8(?:[?#]|$)/i.test(url)||(/hls|m3u8/.test(kind));
  if(/mp4|direct|file|video/.test(kind))isHls=false;
  var finalUrl=url;
  if(isHls){var mr=await get(url,headers({"Accept":"*/*","Referer":embed,"Origin":base}));if(!mr.ok)continue;var mt=s(mr.text).replace(/^\uFEFF/,"").trim();if(mt.slice(0,7)!=="#EXTM3U")continue;finalUrl=mr.url||url}
  else{var mh={"User-Agent":c.userAgent,"Accept":"video/mp4,video/*,*/*;q=0.8","Range":"bytes=0-1023"};var pr=await g.fetch(url,{method:"GET",redirect:"follow",headers:mh,signal:timeoutSignal(c.timeout)}).catch(function(){return null});if(!pr||!pr.ok)continue;var ct=s(pr.headers&&pr.headers.get&&pr.headers.get("content-type")).toLowerCase();if(ct&&!/^video\//.test(ct)&&ct.indexOf("octet-stream")<0&&ct.indexOf("mp4")<0)continue;finalUrl=s(pr.url)||url;try{if(pr.body&&pr.body.cancel)await pr.body.cancel()}catch(_e){}}
  seen[url]=1;
  var isDirect=!isHls,row={name:c.name||"Cinegram",title:c.name||"Cinegram",provider:c.provider||"cinegram",isDirect:true,quality:qualityOf(src),language:s(src.language)||"VO",url:finalUrl,headers:isDirect?{"User-Agent":c.userAgent,"Accept":"video/mp4,video/*,*/*;q=0.8"}:{"User-Agent":c.userAgent,"Referer":embed,"Origin":base,"Accept":"*/*"},niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.mediaType,niakvioIdentitySeason:q.season||0,niakvioIdentityEpisode:q.episode||0,niakvioPresentationOnly:true};
  if(isDirect){row.type="mp4";row.format="mp4";row.container="mp4"}
  out.push(row);
 }
 return out;
}
try{if(typeof module!=="undefined"&&module.exports){var base=module.exports.__niakvioProviderBase;if(base&&Array.isArray(base.supportedTypes)){if(base.supportedTypes.indexOf("tv")<0)base.supportedTypes.push("tv");if(base.supportedTypes.indexOf("anime")<0)base.supportedTypes.push("anime")}}}catch(_e){}
try{
 if(typeof module!=="undefined"&&module.exports){
  var cgInstall=function(v){
   if(typeof v!=="function"||v.__niakvioCinegramOuterV2)return v;
   var inner=v;
   var outer=async function(){
    var args=arguments,first=args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};
    try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
    var raw=s((o&&(o.nuvioInputMediaType||o.semanticType||o.canonicalMediaType||o.mediaType||o.media_type||o.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
    if(raw==="series"||raw==="show")raw="tv";
    if(raw==="tv"||raw==="anime"){
     try{var out=await resolve(args);if(Array.isArray(out)&&out.length)return out}catch(_e){}
    }
    return await inner.apply(this,args);
   };
   outer.__niakvioCinegramOuterV2=true;
   return outer;
  };
  var cgValue=cgInstall(module.exports.getStreams);
  Object.defineProperty(module.exports,"getStreams",{configurable:true,enumerable:true,get:function(){return cgValue},set:function(v){cgValue=cgInstall(v)}});
 }
}catch(_e){}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:c.provider||"cinegram",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "provider": str(cfg.get("provider") or "cinegram"),
        "name": str(cfg.get("name") or "Cinegram"),
        "vidboltBase": str(cfg.get("vidboltBase") or cfg.get("vidbolt_base") or "https://vidbolt.xyz").rstrip("/"),
        "userAgent": str(
            cfg.get("userAgent")
            or cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "maxStreams": max(1, min(int(cfg.get("maxStreams") or cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or cfg.get("timeout") or 12000),
    }
    js = WRAPPER.replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtime": payload,
            "runtimeFamily": "vidbolt-iframe-tmdb-v2",
            "reader": "vidbolt.xyz /movie/<tmdbId> or /tv/<tmdbId>/<s>/<e> iframe -> window.__vbTok -> /api/resolve",
            "identityAuthority": "tmdb-direct-route-v1",
            "terminal": "validated EXTM3U HLS",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
