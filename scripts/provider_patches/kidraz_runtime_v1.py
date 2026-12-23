#!/usr/bin/env python3
"""Kidraz provider-local runtime (current Zagziv entry and catalogue).

TMDB/core metadata -> dynamic entry path -> POST catalogue search -> exact
title/year film card -> detail iframe -> sharecloudy/tapirov HLS master.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.KIDRAZ.RUNTIME.V1"
MARKER = "NIAKVIO_KIDRAZ_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_KIDRAZ_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function stripHtml(v){var src=String(v==null?"":v),out="",tag=false;for(var i=0;i<src.length;i++){var c=src.charAt(i);if(tag){if(c===">")tag=false;continue}if(c==="<"){tag=true;continue}out+=c}return out}
function seasonCoord(v){if(v==null||s(v)==="")return 1;var n=Number(v);return Number.isInteger(n)&&n>=0?n:1}
function episodeCoord(v){if(v==null||s(v)==="")return 1;var n=Number(v);return Number.isInteger(n)&&n>=1?n:1}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&#x27;/gi,"'").replace(/&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function req(args){var first=args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
 var semantic=s((o&&(o.semanticType||o.canonicalMediaType||o.mediaType||o.type))||ctx.semanticType||ctx.canonicalMediaType||args[1]||"movie").toLowerCase();if(semantic==="series")semantic="tv";if(semantic!=="movie"&&semantic!=="tv"&&semantic!=="anime")return null;
 var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];if(!/^\d+$/.test(id))return null;
 return{semantic:semantic,transport:semantic==="movie"?"movie":"tv",tmdbId:id,season:seasonCoord((o&&o.season)!=null?o.season:(args[2]!=null?args[2]:ctx.season)),episode:episodeCoord((o&&o.episode)!=null?o.episode:(args[3]!=null?args[3]:ctx.episode)),metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||null}}
function projected(row){if(row&&row.state==="ok"&&row.metadata)row=row.metadata;return row&&typeof row==="object"?row:null}
async function metadata(q){var row=projected(q.metadata);if(row)return row;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:q.transport,tmdbNamespace:q.transport});return projected(r)}}catch(_e){}return null}
function title(md){return s(md&&(md.title||md.name||md.original_title||md.original_name))}
function year(md){var d=s(md&&(md.release_date||md.first_air_date));return /^\d{4}/.test(d)?Number(d.slice(0,4)):0}
function headers(ref){var h={"User-Agent":c.userAgent,"Accept":"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8","Accept-Language":"fr-FR,fr;q=0.9,en-US;en;q=0.7"};if(ref)h.Referer=ref;return h}
async function get(url,hdrs){try{var r=await g.fetch(url,{headers:hdrs||headers(c.base+"/"),redirect:"follow"});var t=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:t||""}}catch(_e){return{ok:false,status:0,url:url,text:""}}}
async function post(url,body){try{var h=headers(c.base+"/");h["Content-Type"]="application/x-www-form-urlencoded";h["Origin"]=c.base;h["Referer"]=url;var r=await g.fetch(url,{method:"POST",headers:h,body:body,redirect:"follow"});var t=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:t||""}}catch(_e){return{ok:false,status:0,url:url,text:""}}}
var entry="";
function entryFromHtml(html){var re=/<a\b[^>]*>/gi,m;while((m=re.exec(html||""))!==null){var tag=m[0];if(/aria-label=['"]Entrer sur zagziv['"]/i.test(tag)){var h=/href=['"]([^'"]+)['"]/i.exec(tag);if(h)return h[1].replace(/^\/+|\/+$/g,"")}}return""}
async function getEntry(){if(entry)return entry;var r=await get(c.base+"/");if(r.ok){entry=entryFromHtml(r.text)}if(!entry){var m=/href=['"]([0-9a-f]{6,12})['"]/i.exec(r.text||"");if(m)entry=m[1]}return entry||s(c.entry)||"65b2ee4"}
function parseCards(html){var out=[],re=/<a[^>]+class=["'][^"']*c__titre[^"']*["'][^>]+href=["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>[\s\S]{0,500}?<span[^>]*class=["']note["'][^>]*>[\s\S]*?<span>\s*(\d{4})\s*<\/span>/gi,m;while((m=re.exec(html||""))!==null&&out.length<40){var href=htmlDecode(m[1]);if(!/\/b\/zagziv\/\d+/.test(href))continue;var label=htmlDecode(stripHtml(m[2])).replace(/\s+/g," ").trim();if(label)out.push({href:href,title:label,year:Number(m[3])||0})}return out}
function abs(u,base){try{return new URL(htmlDecode(u),base).toString()}catch(_e){return""}}
function score(row,want,wantYear){var a=norm(row&&row.title),b=norm(want),n=0;if(!a||!b)return-1;if(a===b)n=120;else return-1;if(wantYear&&row.year){if(wantYear===row.year)n+=30;else return-1}return n}
function pick(rows,want,wantYear){var best=null,bestScore=-1;for(var i=0;i<rows.length;i++){var n=score(rows[i],want,wantYear);if(n>bestScore){best=rows[i];bestScore=n}}return bestScore>=120?best:null}
function detailInfo(html){var t=/<title[^>]*>([\s\S]*?)<\/title>/i.exec(html||"");var raw=t?htmlDecode(t[1]).replace(/^Zagziv\s*-\s*/i,""):"";var ym=/^(.*?)\s*\((\d{4})\)\s*$/.exec(raw);return{title:ym?ym[1].trim():raw.trim(),year:ym?Number(ym[2])||0:0}}
function iframeUrl(html,base){var re=/<iframe\b[^>]*>/gi,m;while((m=re.exec(html||""))!==null){var tag=m[0];var h=/src=["']([^"']+)["']/i.exec(tag);if(h&&/lecteur__film/i.test(tag)){var u=abs(h[1],base);if(/^https?:\/\//i.test(u))return u}if(h){var u2=abs(h[1],base);if(/^https?:\/\//i.test(u2)&&/sharecloudy|tapirov/i.test(u2))return u2}}return""}
async function movie(q,md){var want=title(md);if(!want)return[];var wantYear=year(md);var entryPath=await getEntry();if(!entryPath)return[];var searchUrl=c.base+"/"+entryPath+"/home/zagziv";var sr=await post(searchUrl,"searchword="+encodeURIComponent(want));if(!sr.ok||!sr.text)return[];var hit=pick(parseCards(sr.text),want,wantYear);if(!hit)return[];var detailUrl=abs(hit.href,c.base+"/");if(!detailUrl)return[];var detail=await get(detailUrl,headers(searchUrl));if(!detail.ok||!detail.text)return[];var info=detailInfo(detail.text);if(norm(info.title)!==norm(hit.title))return[];if(wantYear&&info.year&&info.year!==wantYear)return[];if(hit.year&&info.year&&hit.year!==info.year)return[];var frameUrl=iframeUrl(detail.text,detail.url);if(!frameUrl)return[];var frame=await get(frameUrl,headers(detail.url));if(!frame.ok||!frame.text)return[];var mm=/https?:\/\/[^"'\s<>]+\.m3u8[^"'\s<>]*/i.exec(frame.text);if(!mm)return[];var media=htmlDecode(mm[0]);if(!/^https?:\/\//i.test(media))return[];var frameFinal=frame.url||frameUrl;var origin="";try{origin=new URL(frameFinal).origin}catch(_e){}var shown=s(info.title||hit.title);return[{name:"Kidraz",title:shown,provider:"kidraz",isDirect:true,quality:"HD",language:"fr",url:media,headers:{"User-Agent":c.userAgent,"Referer":frameFinal,"Origin":origin,"Accept":"*/*"},niakvioIdentityAuthority:"provider-source-catalogue-movie-v1",niakvioIdentitySourceTitle:shown,niakvioIdentitySourceYear:s(info.year||hit.year||wantYear),niakvioIdentitySourceCatalogueBound:true,niakvioIdentityMediaType:"movie",niakvioPresentationOnly:true}]}
async function resolve(args,_ctx){var q=req(args);if(q===null)return null;if(!q||!q.tmdbId)return[];if(q.transport!=="movie")return null;var md=await metadata(q);if(!md)return[];return await movie(q,md)}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"kidraz",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "base": "https://zagziv.com",
        "entry": "65b2ee4",
        "userAgent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "maxStreams": 40,
    }
    cfg.update(dict(options or {}))
    cfg["base"] = str(cfg.get("base") or "").rstrip("/")
    js = WRAPPER.replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(cfg, ensure_ascii=False, separators=(",", ":")),
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtimeFamily": "catalogue-html-tmdb-iframe-hls-v1",
            "identity": "core-tmdb-title-year-search-detail",
            "semanticLanes": ["movie"],
            "runtimeResolverRegistration": True,
            "manualOracle": True,
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
