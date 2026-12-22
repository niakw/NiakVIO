#!/usr/bin/env python3
"""VidLink runtime Lego: encrypted TMDB token -> webkit DASH -> surge proxy.

The provider API requires the per-id encrypted token produced by VidLink's
WASM helper. The public enc-dec helper returns the same token format. The
DASH manifest requires the signed CloudFront cookie to be passed through the
provider's own proxy host; this Lego rewrites that URL locally.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.VIDLINK.RUNTIME.V1"
MARKER = "NIAKVIO_VIDLINK_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_VIDLINK_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
function qsParse(raw){var out={};if(!raw)return out;var parts=raw.split("&");for(var i=0;i<parts.length;i++){var p=parts[i];if(!p)return;var at=p.indexOf("=");var k=at<0?p:p.slice(0,at);try{k=decodeURIComponent(k.replace(/\+/g," "))}catch(_e){}out[k.toLowerCase()]=1}return out}
async function req(url,opt){opt=opt||{};if(!/^https?:\/\//i.test(s(url)))return null;try{var h={"User-Agent":c.ua,"Accept":opt.accept||"application/json,text/plain,*/*","Accept-Language":"en-US,en;q=0.9"};if(opt.ref)h.Referer=opt.ref;if(opt.origin)h.Origin=opt.origin;if(opt.headers){for(var k in opt.headers){if(Object.prototype.hasOwnProperty.call(opt.headers,k))h[k]=opt.headers[k]}}var r=await g.fetch(url,{method:opt.method||"GET",headers:h,redirect:"follow",signal:timeoutSignal(opt.timeout||c.timeout)});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text||""}}catch(_e){return null}}
function reqArgs(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 if(!/^[0-9]{1,15}$/.test(raw)||/^0+$/.test(raw))return null;
 var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
 if(media==="series"||media==="show")media="tv";
 if(media!=="movie"&&media!=="tv")return null;
 var seasonRaw=obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season);
 var episodeRaw=obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode);
 var episodic=media==="tv";var season=Number(seasonRaw),episode=Number(episodeRaw);
   if(episodic&&(!Number.isInteger(season)||season<0||season>100||!Number.isInteger(episode)||episode<1||episode>5000))return null;
 return{tmdbId:raw,mediaType:media,season:episodic?season:0,episode:episodic?episode:0,episodic:episodic,metadata:(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||ctx.tmdbMetadata||null};
}
async function metadata(q){var md=q.metadata;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;if(md&&typeof md==="object"&&Object.keys(md).length)return md;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var ns=q.mediaType==="movie"?"movie":"tv";var r=await fn({tmdbId:q.tmdbId,mediaType:ns,tmdbNamespace:ns,season:q.season,episode:q.episode});if(r&&r.metadata)return r.metadata;if(r&&typeof r==="object"&&!r.state)return r}}catch(_e){}return{}}
var encCache={};
async function encId(id){if(encCache[id])return encCache[id];for(var attempt=0;attempt<2;attempt++){var r=await req(c.encBase+"/api/enc-vidlink?text="+encodeURIComponent(id),{ref:c.base+"/",accept:"application/json,text/plain,*/*",timeout:Math.max(Number(c.timeout)||12000,15000)});if(r&&r.ok&&r.text){try{var j=JSON.parse(r.text);var t=s(j&&j.result);if(/^[A-Za-z0-9_-]{20,}$/.test(t)){encCache[id]=t;return t}}catch(_e){}}}return""}
function b64urlAscii(str){try{return btoa(String(str)).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/,"")}catch(_e){return""}}
function proxyDash(stream){var pl=s(stream&&stream.playlist);if(!/^https?:\/\//i.test(pl))return"";var requires=stream.requiresProxy===true;if(!requires)return pl;var cookie="";var hdr=stream.playlistHeaders&&typeof stream.playlistHeaders==="object"?stream.playlistHeaders:{};for(var k in hdr){if(Object.prototype.hasOwnProperty.call(hdr,k)&&k.toLowerCase()==="cookie"){cookie=s(hdr[k])}}if(!cookie)return"";try{var u=new URL(pl);var sortedKeys=[];for(var hk in hdr){if(Object.prototype.hasOwnProperty.call(hdr,hk))sortedKeys.push([hk,s(hdr[hk])])}sortedKeys.sort(function(a,b){return a[0].localeCompare(b[0])});var headersObj={};for(var si=0;si<sortedKeys.length;si++)headersObj[sortedKeys[si][0]]=sortedKeys[si][1];var sc=b64urlAscii(cookie);if(!sc)return"";var base=s(c.proxyBase||"https://surge.flooderrr.store").replace(/\/+$/,"");var kept=[];var rawQuery=u.search?u.search.slice(1):"";if(rawQuery){var parts=rawQuery.split("&");for(var pi=0;pi<parts.length;pi++){var part=parts[pi];if(!part)continue;var at=part.indexOf("=");var key=at<0?part:part.slice(0,at);var low=key;try{low=decodeURIComponent(key.replace(/\+/g," ")).toLowerCase()}catch(_e){low=key.toLowerCase()}if(low==="headers"||low==="host"||low==="sc")continue;kept.push(part)}}var q=kept.concat(["host="+encodeURIComponent(u.origin),"sc="+encodeURIComponent(sc)]).join("&");return base+"/sacdn"+u.pathname+"?"+q}catch(_e){return""}}
function rowFor(q,md,url,stream){var md=md||{};var title=s(md.title||md.name||md.original_title||md.original_name);var yr=/^(\d{4})/.exec(s(md.release_date||md.first_air_date));var row={name:"VidLink",title:"VidLink",provider:"vidlink",isDirect:true,quality:"HD",language:"VO",url:url,headers:{"User-Agent":c.ua,"Accept":"*/*","Referer":c.base+"/","Origin":c.base}};if(q.mediaType==="movie"){if(title){row.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";row.niakvioIdentitySourceTitle=title;row.niakvioIdentitySourceYear=yr?Number(yr[1]):0;row.niakvioIdentitySourceCatalogueBound=true;row.niakvioIdentityMediaType="movie";row.niakvioPresentationOnly=true}}else if(title){row.niakvioIdentityAuthority="provider-source-coordinate-v1";row.niakvioIdentitySourceTitle=title;row.niakvioIdentityMediaType="tv";row.niakvioIdentitySeason=q.season;row.niakvioIdentityEpisode=q.episode;row.niakvioPresentationOnly=true}return row}
async function resolve(args){var q=reqArgs(args);if(!q)return[];var enc=await encId(q.tmdbId);if(!enc)return[];var ref=c.base+(q.mediaType==="movie"?"/movie/":"/tv/")+q.tmdbId+(q.mediaType==="movie"?"":"/"+q.season+"/"+q.episode);var api=c.base+"/api/b/"+(q.mediaType==="movie"?"movie/"+encodeURIComponent(enc):"tv/"+encodeURIComponent(enc)+"/"+q.season+"/"+q.episode)+"?multiLang=0";var r=await req(api,{ref:ref,origin:c.base,headers:{"X-Playback-Environment":s(c.playbackEnvironment||"webkit"),"Sec-Fetch-Site":"same-origin","Sec-Fetch-Mode":"cors","Sec-Fetch-Dest":"empty"},timeout:Math.max(Number(c.timeout)||12000,16000)});if(!r||!r.ok||!r.text)return[];var data=null;try{data=JSON.parse(r.text)}catch(_e){return[]}var stream=data&&data.stream;if(!stream||typeof stream!=="object")return[];var url=proxyDash(stream);if(!url)return[];var md=await metadata(q);return[rowFor(q,md,url,stream)]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"vidlink",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://vidlink.pro").rstrip("/"),
        "encBase": str(cfg.get("enc_base") or "https://enc-dec.app").rstrip("/"),
        "proxyBase": str(cfg.get("proxy_base") or "https://surge.flooderrr.store").rstrip("/"),
        "playbackEnvironment": str(cfg.get("playback_environment") or "webkit"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "timeout": int(cfg.get("timeout_ms") or 15000),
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
            "token": "enc-dec.app enc-vidlink token for exact TMDB id",
            "delivery": "webkit DASH via surge /sacdn proxy with signed cookie",
            "identityAuthority": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
