#!/usr/bin/env python3
"""ArrowTV runtime v2 via the public Cinezo player source APIs.

arrowtv.net is behind a Cloudflare challenge, so the old runtime could not
read its catalogue/watch page.  The Cinezo player that ArrowTV embeds declares
public JSON endpoints keyed directly by TMDB id:

* ``GET https://punkflix.net/movie/<tmdbId>.json``
* ``GET https://punkflix.net/tv/<tmdbId>/<season>/<episode>.json``

The JSON carries a validated EXTM3U HLS manifest on ``media.punkflix.net``.
A ``proxy1.flikhub.net`` Sadie source is kept as fallback.  Requests use the
same public player Referer/Origin that the Cinezo bundle sends.  Identity is
the TMDB route itself (``tmdb-direct-route-v1``).
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.ARROWTV.RUNTIME.V2"
MARKER = "NIAKVIO_ARROWTV_RUNTIME_V2"

WRAPPER = r'''/* NIAKVIO_ARROWTV_RUNTIME_V2 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function hostIs(url,suffix){try{var h=new URL(url).hostname.toLowerCase();return h===suffix||h.slice(-(suffix.length+1))==="."+suffix}catch(_e){return false}}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
async function req(url,opt){opt=opt||{};if(!/^https?:\/\//i.test(s(url)))return null;try{var h={"User-Agent":c.ua,"Accept":opt.json?"application/json,text/plain,*/*":"application/vnd.apple.mpegurl,application/x-mpegURL,text/plain,*/*","Accept-Language":"en-US,en;q=0.9"};if(opt.ref)h.Referer=opt.ref;if(opt.origin)h.Origin=opt.origin;var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:h,signal:timeoutSignal(opt.timeout||c.timeout)});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,type:s(r.headers&&r.headers.get&&r.headers.get("content-type")),text:text}}catch(_e){return null}}
function request(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 if(!/^[1-9][0-9]{0,14}$/.test(raw))return null;
 var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
 if(media==="series"||media==="show")media="tv";
 if(media!=="movie"&&media!=="tv"&&media!=="anime")return null;
 var episodic=media!=="movie";
 var season=Number(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season)),episode=Number(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode));
 if(episodic&&(!Number.isInteger(season)||season<0||season>100||!Number.isInteger(episode)||episode<1||episode>5000))return null;
 return{tmdbId:raw,mediaType:media,episodic:episodic,season:episodic?season:0,episode:episodic?episode:0};
}
function qualityFromJson(j){var m=/^(\d+)x(\d+)$/i.exec(s(j&&j.quality&&j.quality.resolution));if(!m)return"HD";var w=Number(m[1]);return w>=3600?"2160p":(w>=1800?"1080p":(w>=1200?"720p":(w>=800?"480p":"HD")))}
function langFromJson(j){try{var a=j&&j.audio||[];for(var i=0;i<a.length;i++){var l=s(a[i]&&a[i].language).toLowerCase();if(l.indexOf("fr")===0)return"VF"}return"VO"}catch(_e){return"VO"}}
function baseRow(q){var label=c.brand||"ArrowTV";return{name:label,title:label,provider:c.provider||"arrowtv",isDirect:true,headers:{"User-Agent":c.ua,"Referer":c.readerOrigin+"/","Origin":c.readerOrigin,"Accept":"*/*"},niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.mediaType,niakvioIdentitySeason:q.season||0,niakvioIdentityEpisode:q.episode||0,niakvioPresentationOnly:true}}
function manifestOk(text){var t=s(text).replace(/^\uFEFF/,"").trim();return t.slice(0,7)==="#EXTM3U"}
async function resolve(args,_ctx){
 var q=request(args);if(!q)return[];
 var out=[];
 var jurl=c.readerJsonOrigin+(q.episodic?("/tv/"+q.tmdbId+"/"+q.season+"/"+q.episode+".json"):("/movie/"+q.tmdbId+".json"));
 var jr=await req(jurl,{ref:c.readerOrigin+"/",origin:c.readerOrigin,json:true});
 if(jr&&jr.ok){
  var j=null;try{j=JSON.parse(jr.text||"")}catch(_e){}
  if(j&&j.stream){
   var matches=true;
   if(q.episodic)matches=Number(j.season)===q.season&&Number(j.episode)===q.episode;
   if(matches){
    var hu=s(j.stream.hls||j.stream.original||"");
    if(/^https:\/\//i.test(hu)&&hostIs(hu,"punkflix.net")){
     var master=await req(hu,{ref:c.readerOrigin+"/",origin:c.readerOrigin});
     if(master&&master.ok&&manifestOk(master.text)){
      var row=baseRow(q);row.quality=qualityFromJson(j);row.language=langFromJson(j);row.url=hu;out.push(row);
     }
    }
   }
  }
 }
 if(out.length<1){
  var surl=c.flikhubOrigin+(q.episodic?("/tv?id="+q.tmdbId+"&season="+q.season+"&episode="+q.episode+"&mode=json&sources=sadie&hevc=1"):("/movie?id="+q.tmdbId+"&mode=json&sources=sadie&hevc=1"));
  var sr=await req(surl,{ref:c.readerOrigin+"/",origin:c.readerOrigin,json:true});
  if(sr&&sr.ok){
   var sj=null;try{sj=JSON.parse(sr.text||"")}catch(_e){}
   if(sj&&sj.source){
    var su=s(sj.source.url||"");
    if(!su&&sj.source.qualities&&typeof sj.source.qualities==="object"){for(var qk in sj.source.qualities){var qc=s(sj.source.qualities[qk]&&sj.source.qualities[qk].url||"");if(/^https:\/\//i.test(qc)){su=qc;break}}}
    if(/^https:\/\//i.test(su)&&su.indexOf(c.flikhubOrigin+"/")===0){
     var sp=await req(su,{ref:c.readerOrigin+"/",origin:c.readerOrigin,timeout:Math.max(Number(c.timeout)||9000,Number(c.assetTimeout)||16000)});
     if(sp&&sp.ok&&manifestOk(sp.text)){var srow=baseRow(q);srow.quality="HD";srow.language="VO";srow.url=sp.url||su;out.push(srow)}
    }
   }
  }
 }
 if(out.length<1)return[];
 return out.slice(0,Number(c.maxStreams)||40);
}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:c.provider||"arrowtv",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "provider": "arrowtv",
        "brand": str(cfg.get("brand") or "ArrowTV"),
        "readerOrigin": str(cfg.get("reader_origin") or "https://player.cinezo.live").rstrip("/"),
        "readerJsonOrigin": str(cfg.get("reader_json_origin") or "https://punkflix.net").rstrip("/"),
        "flikhubOrigin": str(cfg.get("flikhub_origin") or "https://proxy1.flikhub.net").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 12000),
        "assetTimeout": max(int(cfg.get("timeout_ms") or 12000), 16000),
    }
    wrapper = WRAPPER.replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "discovery": "tmdb-direct-public-reader-json",
            "reader": "player.cinezo.live headers -> punkflix.net movie/tv/<tmdbId>[/s/e].json -> media.punkflix.net EXTM3U HLS",
            "fallback": "proxy1.flikhub.net sadie JSON -> validated EXTM3U",
            "identityAuthority": "tmdb-direct-route-v1",
            "terminal": "2xx + EXTM3U HLS",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
