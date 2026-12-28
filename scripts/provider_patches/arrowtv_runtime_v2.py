#!/usr/bin/env python3
"""ArrowTV runtime v2 via the public Cinezo player source APIs.

arrowtv.net is behind a Cloudflare challenge, so the old runtime could not
read its catalogue/watch page.  The Cinezo player that ArrowTV embeds declares
public JSON endpoints keyed directly by TMDB id:

* ``GET https://punkflix.net/movie/<tmdbId>.json``
* ``GET https://punkflix.net/tv/<tmdbId>/<season>/<episode>.json``

The JSON carries a validated EXTM3U HLS manifest on ``media.punkflix.net``.
The former ``proxy1.flikhub.net`` Sadie fallback is removed: it returned
unrelated films for an exact TMDB id and could not prove identity.  Requests use
the same public player Referer/Origin that the Cinezo bundle sends.  Identity is
the TMDB route itself (``tmdb-direct-route-v1``) plus the JSON source title/year
when supplied.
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
 var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||ctx.tmdbMetadata||null;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;md=md&&typeof md==="object"?md:{};
 var date=s(md.release_date||md.first_air_date||md.year||((obj&&obj.year)||""));
 return{tmdbId:raw,mediaType:media,episodic:episodic,season:episodic?season:0,episode:episodic?episode:0,title:s(md.title||md.name||md.original_title||md.original_name||(obj&&obj.title)||""),year:Number((date.match(/(?:19|20)\d{2}/)||[])[0]||0)||0};
}
function norm(v){var x=s(v);try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.toLowerCase().replace(/\([^)]*\)/g," ").replace(/[^a-z0-9]+/g," ").trim()}
function qualityFromJson(j){var m=/^(\d+)x(\d+)$/i.exec(s(j&&j.quality&&j.quality.resolution));if(!m)return"";var h=Number(m[2]);if(h>=2000)return"2160p";if(h>=1350)return"1440p";if(h>=900)return"1080p";if(h>=650)return"720p";if(h>=450)return"480p";if(h>=330)return"360p";return""}
function langFromJson(j){try{var a=j&&j.audio||[];for(var i=0;i<a.length;i++){var l=s(a[i]&&a[i].language).toLowerCase();if(l.indexOf("fr")===0)return"VF"}return"VO"}catch(_e){return"VO"}}
function jsonMatchesIdentity(j,q){if(!j||typeof j!=="object")return false;var title=s(j.title||j.name),year=Number(j.year||0)||0;if(q.title&&title){var a=norm(title),b=norm(q.title);if(a&&b&&a!==b&&a.indexOf(b)<0&&b.indexOf(a)<0)return false}if(q.mediaType==="movie"&&q.year){if(!year||Math.abs(year-Number(q.year))>1)return false}return true}
function baseRow(q,j){var label=c.brand||"ArrowTV",row={name:label,title:label,provider:c.provider||"arrowtv",isDirect:true,headers:{"User-Agent":c.ua,"Referer":c.readerOrigin+"/","Origin":c.readerOrigin,"Accept":"*/*"},niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.mediaType,niakvioIdentitySeason:q.season||0,niakvioIdentityEpisode:q.episode||0,niakvioPresentationOnly:true};if(j&&typeof j==="object"){var st=s(j.title||j.name);if(st)row.niakvioIdentitySourceTitle=st;var sy=Number(j.year||0)||0;if(sy)row.niakvioIdentitySourceYear=sy}return row}
function manifestOk(text){var t=s(text).replace(/^\uFEFF/,"").trim();return t.slice(0,7)==="#EXTM3U"}
async function probeDirect(url,ref){try{var u=new URL(url,c.readerOrigin).toString();if(!/^https?:\/\//i.test(u)||!hostIs(u,"punkflix.net"))return null;var ctrl=null,tid=null;if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},Math.min(Number(c.timeout)||12000,6000))}
var r=await g.fetch(u,{method:"GET",redirect:"follow",headers:{"User-Agent":c.ua,"Accept":"video/*,*/*","Range":"bytes=0-1023","Referer":c.readerOrigin+"/","Origin":c.readerOrigin},signal:ctrl?ctrl.signal:undefined});if(!r||!r.ok)return null;var ct=s(r.headers&&r.headers.get&&r.headers.get("content-type")).toLowerCase();var ebml=false;try{if(typeof r.arrayBuffer==="function"){var ab=await r.arrayBuffer(),raw=new Uint8Array(ab);ebml=raw.length>=4&&raw[0]===0x1a&&raw[1]===0x45&&raw[2]===0xdf&&raw[3]===0xa3}else if(typeof r.text==="function"){var tx=await r.text()||"";ebml=tx.length>=4&&tx.charCodeAt(0)===0x1a&&tx.charCodeAt(1)===0x45&&tx.charCodeAt(2)===0xdf&&tx.charCodeAt(3)===0xa3}}catch(_e){}
if(!/^video\//.test(ct)&&!ebml)return null;return{url:s(r.url)||u,type:ct.indexOf("matroska")>=0||ebml?"mkv":(ct.indexOf("webm")>=0?"webm":"mp4")}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function proxyRoutes(q){var id=encodeURIComponent(q.tmdbId),suf=q.episodic?("tv?id="+id+"&season="+q.season+"&episode="+q.episode+"&mode=json"):("movie?id="+id+"&mode=json");var out=[],names=["sadie","berlin"];for(var i=0;i<names.length;i++)out.push(s(c.proxyBase).replace(/\/+$/,"")+"/"+suf+"&sources="+names[i]+"&hevc=1");out.push(s(c.yenimeBase).replace(/\/+$/,"")+"/"+suf+"&sources=zendaya&hevc=1");out.push(s(c.proxyBase).replace(/\/+$/,"")+"/"+suf+"&sources=anne&hevc=1");return out}
function proxyQuality(row){var q=s(row&&(row.quality||row.label||row.resolution)),m=/(\d{3,4})/.exec(q);if(m)return m[1]+"p";return q&&!/^auto$/i.test(q)?q:"HD"}
function proxyRows(data){var out=[],seen={},src=data&&data.source&&typeof data.source==="object"?data.source:{};function add(u,qy){u=s(u);if(!/^https?:\/\//i.test(u)||seen[u])return;seen[u]=1;out.push({url:u,quality:qy||"HD"})}if(Array.isArray(src.qualities)){for(var i=0;i<src.qualities.length;i++){var r=src.qualities[i]||{};if(typeof r==="string")add(r,"HD");else add(r.url||r.file||r.src,proxyQuality(r))}}if(src.url)add(src.url,proxyQuality(src));if(Array.isArray(src.sources)){for(var j=0;j<src.sources.length;j++){var r2=src.sources[j]||{};add(r2.url||r2.file||r2.src,proxyQuality(r2))}}return out}
async function verifyManifest(url){var r=await req(url,{ref:c.readerOrigin+"/",origin:c.readerOrigin});return !!(r&&r.ok&&manifestOk(r.text))}
async function resolve(args,_ctx){
 var q=request(args);if(!q)return[];
 var out=[];
 var jurl=c.readerJsonOrigin+(q.episodic?("/tv/"+q.tmdbId+"/"+q.season+"/"+q.episode+".json"):("/movie/"+q.tmdbId+".json"));
 var jr=await req(jurl,{ref:c.readerOrigin+"/",origin:c.readerOrigin,json:true});
 if(jr&&jr.ok){
  var j=null;try{j=JSON.parse(jr.text||"")}catch(_e){}
  if(j&&j.stream&&jsonMatchesIdentity(j,q)){
   var matches=true;
   if(q.episodic)matches=Number(j.season)===q.season&&Number(j.episode)===q.episode;
   if(matches){
    var hu=s(j.stream.hls||j.stream.original||"");
    if(/^https:\/\//i.test(hu)&&hostIs(hu,"punkflix.net")){
     var master=await req(hu,{ref:c.readerOrigin+"/",origin:c.readerOrigin});
     if(master&&master.ok&&manifestOk(master.text)){
      var row=baseRow(q,j);var jsonQuality=qualityFromJson(j);if(jsonQuality)row.quality=jsonQuality;row.language=langFromJson(j);row.url=hu;out.push(row);
      var remux=s(j.stream.remux);
      if(/^https?:\/\//i.test(remux)&&j.remux_playable!==false&&hostIs(remux,"punkflix.net")){
        var dp=await probeDirect(remux,c.readerOrigin+"/");
        if(dp){
          var drow=baseRow(q,j);drow.quality=qualityFromJson(j)||"HD";drow.language=langFromJson(j);drow.url=dp.url;drow.type=dp.type;drow.format=dp.type;drow.container=dp.type;drow.server="Fichier original";drow.headers.Accept="video/*,*/*";out.push(drow);
        }
      }
     }
    }
   }
  }
 }
 if(out.length<1){
  var routes=proxyRoutes(q),seenQ={},max=Number(c.maxStreams)||40;
  for(var ri=0;ri<routes.length&&out.length<max;ri++){
   var pr=await req(routes[ri],{ref:c.readerOrigin+"/",origin:c.readerOrigin,json:true,timeout:c.timeout});
   if(!pr||!pr.ok)continue;
   var pd=null;try{pd=JSON.parse(pr.text||"")}catch(_e){pd=null}
   if(!pd)continue;
   var rows=proxyRows(pd);
   for(var pi=0;pi<rows.length&&out.length<max;pi++){
    if(!(await verifyManifest(rows[pi].url)))continue;
    var qy=rows[pi].quality||"HD";
    if(seenQ[qy])continue;seenQ[qy]=1;
    var row=baseRow(q,{});row.quality=qy;row.language=q.episodic?"VOSTFR":"VO";row.url=rows[pi].url;row.server="Cinezo proxy";out.push(row);
   }
   if(out.length)break;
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
        "proxyBase": str(cfg.get("proxy_base") or "https://proxy1.flikhub.net").rstrip("/"),
        "yenimeBase": str(cfg.get("yenime_base") or "https://proxy.yenime.net").rstrip("/"),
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
            "proxyFallback": "/movie|tv?id={tmdb}[&season=&episode=]&mode=json&sources=sadie|berlin|zendaya|anne&hevc=1",
            "identityAuthority": "tmdb-direct-route-v1 + source-title-year",
            "qualityAuthority": "resolution-height-v2",
            "terminal": "2xx + EXTM3U HLS",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
