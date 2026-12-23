#!/usr/bin/env python3
"""Fawesome provider-local runtime (Fawesome FAST catalogue API).

TMDB/core metadata -> security token -> Fawesome recipes search -> exact
title/year match -> catalogue video HLS/MP4 stream.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.FAWESOME.RUNTIME.V1"
MARKER = "NIAKVIO_FAWESOME_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_FAWESOME_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function seasonCoord(v){if(v==null||s(v)==="")return 1;var n=Number(v);return Number.isInteger(n)&&n>=0?n:1}
function episodeCoord(v){if(v==null||s(v)==="")return 1;var n=Number(v);return Number.isInteger(n)&&n>=1?n:1}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function req(args){var first=args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
 var semantic=s((o&&(o.semanticType||o.canonicalMediaType||o.mediaType||o.type))||ctx.semanticType||ctx.canonicalMediaType||args[1]||"movie").toLowerCase();if(semantic==="series")semantic="tv";if(semantic!=="movie"&&semantic!=="tv"&&semantic!=="anime")return null;
 var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];if(!/^\d+$/.test(id))return null;
 return{semantic:semantic,transport:semantic==="movie"?"movie":"tv",tmdbId:id,season:seasonCoord((o&&o.season)!=null?o.season:(args[2]!=null?args[2]:ctx.season)),episode:episodeCoord((o&&o.episode)!=null?o.episode:(args[3]!=null?args[3]:ctx.episode)),metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||null}}
function projected(row){if(row&&row.state==="ok"&&row.metadata)row=row.metadata;return row&&typeof row==="object"?row:null}
async function metadata(q){var row=projected(q.metadata);if(row)return row;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:q.transport,tmdbNamespace:q.transport});return projected(r)}}catch(_e){}return null}
function title(md){return s(md&&(md.title||md.name||md.original_title||md.original_name))}
function year(md){var d=s(md&&(md.release_date||md.first_air_date));return /^\d{4}/.test(d)?Number(d.slice(0,4)):0}
function parseYear(v){var m=/(\d{4})/.exec(s(v));return m?Number(m[1]):0}
function abs(u,base){try{return new URL(htmlDecode(u),base).toString()}catch(_e){return""}}
var token="",tokenAt=0,deviceId=s(c.deviceId)||"6f1a2b3c-4d5e-4f60-8a7b-9c0d1e2f3a4b";
function apiHeaders(tok){var h={"User-Agent":c.userAgent,"Accept":"application/json, text/javascript, */*; q=0.01","Accept-Language":"en-US,en;q=0.9","X-Requested-With":"XMLHttpRequest","Referer":c.base+"/","Origin":c.base};if(tok)h.token=tok;return h}
async function getJson(url,hdrs){try{var r=await g.fetch(url,{headers:hdrs,redirect:"follow"});var t=await r.text();var j=null;try{j=JSON.parse(t||"")}catch(_e){}return{ok:!!r.ok,status:Number(r.status)||0,data:j,text:t||""}}catch(_e){return{ok:false,status:0,data:null,text:""}}}
async function ensureToken(force){var now=Date.now();if(!force&&token&&now-tokenAt<600000)return token;var u=c.base+"/home/new/v476/api/getSecurityToken.php?&appId=9&siteId=236&auth-token=1217575&deviceId="+encodeURIComponent(deviceId)+"&apiEnv=production";var r=await getJson(u,apiHeaders(""));if(r.ok&&r.data&&r.data.securityToken){token=s(r.data.securityToken);tokenAt=now}return token}
async function searchRows(query){for(var attempt=0;attempt<2;attempt++){var tok=await ensureToken(attempt>0);if(!tok)return[];var u=c.base+"/home/new/v476/api/recipes.php?searchType=search&keys="+encodeURIComponent(query)+"&platform_id=1217575&appId=9&siteId=236&auth-token=1217575&country=US&deviceId="+encodeURIComponent(deviceId)+"&apiEnv=production";var r=await getJson(u,apiHeaders(tok));if(r.data&&Array.isArray(r.data.results))return r.data.results}return[]}
function score(row,want,wantYear){var a=norm(row&&row.title),b=norm(want),n=0;if(!a||!b)return-1;if(a===b)n=120;else return-1;var y=parseYear(row&&row.release_date);if(wantYear&&y){if(wantYear===y)n+=30;else return-1}return n}
function pick(rows,want,wantYear){var best=null,bestScore=-1;for(var i=0;i<rows.length;i++){var n=score(rows[i],want,wantYear);if(n>bestScore){best=rows[i];bestScore=n}}return bestScore>=120?best:null}
function streamUrl(row){var hls=s(row&&row.video_hls_url),mp4=s(row&&row.video_url),flv=s(row&&row.video_flv_url);if(/^https?:\/\//i.test(hls)&&!/comingsoon/i.test(hls))return hls;if(/^https?:\/\//i.test(mp4)&&!/comingsoon/i.test(mp4))return mp4;if(/^https?:\/\//i.test(flv)&&!/comingsoon/i.test(flv))return flv;return""}
async function movie(q,md){var want=title(md);if(!want)return[];var wantYear=year(md);var rows=await searchRows(want);if(!rows.length)return[];var hit=pick(rows,want,wantYear);if(!hit)return[];var url=streamUrl(hit);if(!url)return[];if(s(hit.drm)==="1"||Number(hit.drm||0)!==0)return[];var y=parseYear(hit.release_date)||wantYear;return[{name:"Fawesome",title:"Fawesome",provider:"fawesome",isDirect:true,quality:"HD",language:"en",url:url,headers:{"User-Agent":c.userAgent,"Referer":c.base+"/","Origin":c.base,"Accept":"*/*"},niakvioIdentityAuthority:"provider-source-catalogue-movie-v1",niakvioIdentitySourceTitle:s(hit.title),niakvioIdentitySourceYear:s(y),niakvioIdentitySourceCatalogueBound:true,niakvioIdentityMediaType:"movie",niakvioPresentationOnly:true}]}
async function resolve(args,_ctx){var q=req(args);if(q===null)return null;if(!q||!q.tmdbId)return[];if(q.transport!=="movie")return null;var md=await metadata(q);if(!md)return[];return await movie(q,md)}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"fawesome",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "base": "https://fawesome.tv",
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
            "runtimeFamily": "catalogue-api-token-search-v1",
            "identity": "core-tmdb-title-year-search",
            "semanticLanes": ["movie"],
            "runtimeResolverRegistration": True,
            "manualOracle": True,
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
