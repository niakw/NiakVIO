#!/usr/bin/env python3
"""EmnexMovies runtime Lego via the official EmnexMovies JSON API.

The legacy front host ``emnexmovies.tech`` now resolves to loopback and is
blocked as a DNS-rebinding target.  The brand's public API
``https://api.emnexmovies.cc`` exposes title search, internal MovieBox
``subjectId`` lookup and proxied playable MP4 sources.  Identity is bound to
the exact source catalogue title/year (movies) or source title + S/E
(episodic) returned by the API; no TMDB id is fabricated for the provider's
private ``subjectId`` namespace.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.EMNEXMOVIES.RUNTIME.V1"
MARKER = "NIAKVIO_EMNEXMOVIES_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_EMNEXMOVIES_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function titleBase(v){var raw=s(v).replace(/\s+s\d+(?:\s*s\d+)?\s*$/i,"").replace(/\s*\[[^\]]*\]\s*$/,"").replace(/\s*\([^)]*\)\s*$/,"");var x=norm(raw);return x.trim()}
function yearOf(v){var m=/^(\d{4})/.exec(s(v));return m?Number(m[1]):0}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var raw=s((obj&&(obj.nuvioInputMediaType||obj.mediaType||obj.media_type||obj.canonicalMediaType||obj.semanticType||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
if(raw==="series")raw="tv";if(raw!=="movie"&&raw!=="tv"&&raw!=="anime")return null;
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
if(!/^\d{1,12}$/.test(id))return null;
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||{};
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
return{tmdbId:id,mediaType:raw,transport:raw==="movie"?"movie":"tv",season:season,episode:episode,metadata:md,aliases:uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title]),year:yearOf(md.release_date||md.first_air_date||md.year||ctx.year||(obj&&obj.year))}}
async function fillMeta(q){if(q.aliases.length&&q.year)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var row=cache["tv:"+q.tmdbId]||cache["movie:"+q.tmdbId];if(row&&row.metadata){var m=row.metadata;q.aliases=uniq(q.aliases.concat([m.title,m.name,m.original_title,m.original_name]));if(!q.year)q.year=yearOf(m.release_date||m.first_air_date||m.year)}}}catch(_e){}
if(!q.aliases.length||!q.year){try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.mediaType||"movie",tmdbNamespace:q.mediaType==="movie"?"movie":"tv"});var pick=res&&(res.metadata||res);if(pick&&typeof pick==="object"){q.aliases=uniq(q.aliases.concat([pick.title,pick.name,pick.original_title,pick.original_name]));if(!q.year)q.year=yearOf(pick.release_date||pick.first_air_date||pick.year)}}}catch(_e){}}}
function H(json){return{"User-Agent":c.ua,"Accept":json?"application/json,text/plain,*/*":"*/*","Accept-Language":"en-US,en;q=0.9","Origin":c.siteOrigin,"Referer":c.siteOrigin+"/"}}
async function get(url,json,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:H(json),signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function scoreRow(row,q){if(!row||typeof row!=="object"||row.hasResource===false)return-1;
var st=Number(row.subjectType);if(q.transport==="movie"){if(st!==1)return-1}else{if(st!==2)return-1}
var raw=s(row.title);if(!raw)return-1;var base=titleBase(raw);if(!base)return-1;
var best=0;for(var i=0;i<q.aliases.length;i++){var want=norm(q.aliases[i]);if(!want)continue;var n=0;
if(base===want)n=120;else if(base.indexOf(want+":")===0)n=80;else if(base.indexOf(want+" - ")===0)n=80;else if(base.indexOf(want+"(")===0&&want.length>=3)n=75;
if(n>best)best=n}
if(!best)return-1;var ry=yearOf(row.releaseDate||row.year);if(q.year&&ry){var d=Math.abs(ry-q.year);if(q.transport==="movie"){if(d>1)return-1;if(d===0)best+=25}else{if(d===0)best+=12;else if(d<=2)best+=4}}
return best}
function pickRow(rows,q){var best=null,bestScore=0;for(var i=0;i<rows.length;i++){var n=scoreRow(rows[i],q);if(n>bestScore){best=rows[i];bestScore=n}}return bestScore>=85?best:null}
function decodeTarget(u){if(/\/p\?u=/i.test(u)){var m=/[?&]u=([^&]+)/i.exec(u);if(m){try{var val=m[1];try{val=decodeURIComponent(val)}catch(_e2){}var t=val.replace(/-/g,"+").replace(/_/g,"/");while(t.length%4)t+="=";var raw=atob(t),out="";for(var i=0;i<raw.length;i++)out+=String.fromCharCode(raw.charCodeAt(i));if(/^https?:\/\//i.test(out))return out}catch(_e){}}}return u}
function sourceRows(data){var out=[],seen={};var lists=[data&&data.processedSources,data&&data.sources];for(var l=0;l<lists.length;l++){var arr=lists[l];if(!Array.isArray(arr))continue;for(var i=0;i<arr.length;i++){var row=arr[i]||{},u=decodeTarget(s(row.url||row.src||row.streamUrl));if(!/^https?:\/\//i.test(u)||seen[u])continue;seen[u]=1;
var mime=s(row.mimeType||row.mime_type).toLowerCase(),isHls=s(row.format).toLowerCase()==="hls"||/\/mhls\?|\.m3u8(?:$|[?#])/i.test(u)||mime.indexOf("mpegurl")>=0;
var rawQ=s(row.quality).toLowerCase(),res=Number(row.resolution)||0,q="";
if(isHls){if(rawQ==="4k"||rawQ==="2160p")q="2160p";else if(/^\d{3,4}p?$/.test(rawQ))q=rawQ.replace(/p$/,"")+"p"}
else{if(res>=240&&res<=4320)q=res+"p";else if(/^\d{3,4}p?$/.test(rawQ))q=rawQ.replace(/p$/,"")+"p"}
out.push({url:u,quality:q,language:s(row.language)||s(row.name)||"MULTI",resolution:res,isHls:isHls,rank:isHls?2:1})}}
out.sort(function(a,b){if(b.rank!==a.rank)return b.rank-a.rank;return b.resolution-a.resolution});return out}
async function resolve(args){var q=request(args);if(!q)return[];await fillMeta(q);if(!q.aliases.length)return[];var base=s(c.base).replace(/\/+$/,""),row=null;
for(var a=0;a<q.aliases.length&&!row&&a<3;a++){var sr=await get(base+"/api/search/"+encodeURIComponent(q.aliases[a])+"?page=1",true,c.timeout);if(!sr||!sr.ok||!sr.text)continue;var data=null;try{data=JSON.parse(sr.text)}catch(_e){data=null}if(!data||!Array.isArray(data.items))continue;row=pickRow(data.items,q)}
if(!row)return[];var sid=s(row.subjectId);if(!/^\d+$/.test(sid))return[];
var srcUrl=base+"/api/sources/"+encodeURIComponent(sid);if(q.transport!=="movie")srcUrl+="?season="+encodeURIComponent(String(q.season))+"&episode="+encodeURIComponent(String(q.episode));
var sr2=await get(srcUrl,true,c.timeout);if(!sr2||!sr2.ok||!sr2.text)return[];var sd=null;try{sd=JSON.parse(sr2.text)}catch(_e){sd=null}if(!sd)return[];
var rows=sourceRows(sd);if(!rows.length)return[];var sourceTitle=s(row.title),sourceYear=yearOf(row.releaseDate||row.year),out=[];
for(var i=0;i<rows.length&&out.length<c.maxStreams;i++){var r=rows[i],label=(s(c.brand)||"EmnexMovies")+" ["+(r.quality||(r.isHls?"HLS":"MP4"))+"]";
var stream={name:label,title:label,provider:"emnexmovies",isDirect:true,language:r.language||"MULTI",url:r.url,headers:H(false),niakvioPresentationOnly:true};
if(r.quality)stream.quality=r.quality;
if(r.isHls){stream.type="hls";stream.format="m3u8";stream.mimeType="application/vnd.apple.mpegurl"}else{stream.type="mp4";stream.format="mp4";stream.mimeType="video/mp4"}
if(q.transport==="movie"){stream.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";stream.niakvioIdentitySourceTitle=sourceTitle;stream.niakvioIdentitySourceYear=String(sourceYear||"");stream.niakvioIdentitySourceCatalogueBound=true;stream.niakvioIdentityMediaType="movie"}
else{stream.niakvioIdentityAuthority="provider-source-coordinate-v1";stream.niakvioIdentitySourceTitle=sourceTitle;stream.niakvioIdentityMediaType=q.mediaType;stream.niakvioIdentitySeason=q.season;stream.niakvioIdentityEpisode=q.episode}
out.push(stream)}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"emnexmovies",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''

def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("api_base") or "https://api.emnexmovies.cc").rstrip("/"),
        "siteOrigin": str(cfg.get("site_origin") or "https://www.emnexmovies.cc").rstrip("/"),
        "brand": str(cfg.get("brand") or "EmnexMovies"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 9000),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "searchApi": "/api/search/{title}?page=1",
            "movieSourcesApi": "/api/sources/{subjectId}",
            "tvSourcesApi": "/api/sources/{subjectId}?season={season}&episode={episode}",
            "identity": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "terminal": "proxied MP4 stream URLs",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
