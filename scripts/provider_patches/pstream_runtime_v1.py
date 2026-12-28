#!/usr/bin/env python3
"""P-Stream runtime via the public VidNext embed and stream API.

The P-Stream frontend (pee.st) redirects to the VidNext embed at
``vidnext.pro``.  Each embed page carries a short-lived play pass in
``<meta name="vp" content="...">``.  Stream requests to
``https://vidnext.pro/api/stream/v1/{movie|tv}/...`` require the public
``x-player-key`` plus that ``x-play-pass`` header and return AES-GCM links.
This runtime loads the embed page for the requested TMDB id to get a fresh
pass, tries the public source ids, decrypts the fresh signed HLS URL locally
and keeps identity fail-closed: the source title/year/season/episode returned
by the provider response must match the request.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.PSTREAM.RUNTIME.V1"
MARKER = "NIAKVIO_PSTREAM_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_PSTREAM_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function yearOf(v){var m=/(\d{4})/.exec(s(v));return m?Number(m[1]):0}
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
async function get(url,headers,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers,signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function bytesFromHex(hex){var out=new Uint8Array(hex.length/2);for(var i=0;i<out.length;i++)out[i]=parseInt(hex.substr(i*2,2),16);return out}
function b64urlBytes(str){var t=s(str).replace(/-/g,"+").replace(/_/g,"/");while(t.length%4)t+="=";var bin=atob(t),out=new Uint8Array(bin.length);for(var i=0;i<bin.length;i++)out[i]=bin.charCodeAt(i)&255;return out}
async function decryptLink(link){try{var subtle=(g.crypto&&g.crypto.subtle)||(typeof crypto!=="undefined"&&crypto.subtle);if(!subtle)return"";var raw=b64urlBytes(link);if(raw.length<29)return"";var key=await subtle.importKey("raw",bytesFromHex(c.key),"AES-GCM",false,["decrypt"]);var pt=await subtle.decrypt({name:"AES-GCM",iv:raw.slice(0,12)},key,raw.slice(12));var text=new TextDecoder().decode(pt);if(/^https?:\/\//i.test(text))return text;try{var parsed=JSON.parse(text);return s(parsed.url||parsed.file||parsed.link)}catch(_e){return""}}catch(_e){return""}}
function exactAlias(value,q){var n=norm(value);if(!n)return false;for(var i=0;i<q.aliases.length;i++){if(norm(q.aliases[i])===n)return true}return false}
function pagePathOf(q){return q.transport==="movie"?"/movie/"+q.tmdbId:"/tv/"+q.tmdbId+"/"+q.season+"/"+q.episode}
async function playPass(site,pagePath){var r=await get(site+pagePath,{"User-Agent":c.ua,"Accept":"text/html,application/xhtml+xml,*/*","Accept-Language":"en-US,en;q=0.9"},c.timeout);if(!r||!r.ok||!r.text)return"";var m=/<meta[^>]*name=["']vp["'][^>]*content=["']([^"']+)["']/i.exec(r.text);if(!m)m=/<meta[^>]*content=["']([^"']+)["'][^>]*name=["']vp["']/i.exec(r.text);return m?s(m[1]):""}
async function streamFor(site,pagePath,pass,source,q){var url=site+"/api/stream/v1"+pagePath+(source?"?source="+encodeURIComponent(source):"");var r=await get(url,{"User-Agent":c.ua,"Accept":"application/json","Accept-Language":"en-US,en;q=0.9","Origin":site,"Referer":site+pagePath,"x-player-key":c.playerKey,"x-play-pass":pass},c.timeout);if(!r)return null;if(r.ok&&r.text){var data=null;try{data=JSON.parse(r.text)}catch(_e){data=null}if(data&&data.result===true)return data}return null}
function identityOk(data,q,srcTitle){if(!srcTitle||!exactAlias(srcTitle,q))return false;var srcYear=yearOf(data.year);
if(q.transport==="movie"){if(q.year&&srcYear!==q.year)return false;if(!(srcYear>=1900&&srcYear<=2100))return false}
else{if(data.season!=null&&Number(data.season)!==q.season)return false;if(data.episode!=null&&Number(data.episode)!==q.episode)return false}
if(data.tmdb_id!=null&&s(data.tmdb_id)!==q.tmdbId)return false;return true}
async function resolve(args){var q=request(args);if(!q)return[];await fillMeta(q);if(!q.aliases.length)return[];if(q.transport==="movie"&&!q.year)return[];
var site=s(c.base).replace(/\/+$/,""),pagePath=pagePathOf(q);var pass=await playPass(site,pagePath);if(!pass)return[];
var retried=false,out=[],seen={},sources=c.sources||["q7mv","vidly","r6kd","j5wq"];
for(var si=0;si<sources.length&&out.length<c.maxStreams;si++){var source=s(sources[si])||"vidly";var data=await streamFor(site,pagePath,pass,source,q);
if(!data&&!retried){retried=true;pass=await playPass(site,pagePath)||pass;data=await streamFor(site,pagePath,pass,source,q)}
if(!data)continue;var srcTitle=s(data.title);if(!identityOk(data,q,srcTitle))continue;
var rows=Array.isArray(data.sources)?data.sources:[];for(var i=0;i<rows.length&&out.length<c.maxStreams;i++){var row=rows[i]||{},url="";var urlDirect=s(row.url);if(/^https?:\/\//i.test(urlDirect))url=urlDirect;else{var link=s(row.link);if(link)url=await decryptLink(link)}if(!/^https?:\/\//i.test(url)||seen[url])continue;seen[url]=1;
var quality=s(row.quality||row.label||"HD")||"HD";var stream={name:"P-Stream ["+quality+"]",title:"P-Stream ["+quality+"]",provider:"pstream",isDirect:true,quality:quality,language:s(row.language||row.lang||"en")||"en",url:url,headers:{"User-Agent":c.ua,"Referer":site+"/","Origin":site,"Accept":"*/*"},niakvioPresentationOnly:true};
if(q.transport==="movie"){stream.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";stream.niakvioIdentitySourceTitle=srcTitle;stream.niakvioIdentitySourceYear=String(yearOf(data.year));stream.niakvioIdentitySourceCatalogueBound=true;stream.niakvioIdentityMediaType="movie"}
else{stream.niakvioIdentityAuthority="provider-source-coordinate-v1";stream.niakvioIdentitySourceTitle=srcTitle;stream.niakvioIdentityMediaType=q.mediaType;stream.niakvioIdentitySeason=q.season;stream.niakvioIdentityEpisode=q.episode;stream.sourceUrl=site+pagePath}
out.push(stream)}}return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"pstream",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://vidnext.pro").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "playerKey": str(cfg.get("player_key") or "3a67e8866ae1d2bb9e81fe7f73315a56eb3bdf5e3e755c7554c8be6910aa6b13"),
        "key": str(cfg.get("decrypt_key") or "79f8dd4e6917a0b9de2574f99db9d06ccbc18d2b7dc1bf1f3ca91c056987b4cf"),
        "sources": list(cfg.get("sources") or ["q7mv", "vidly", "r6kd", "j5wq"])[:8],
        "timeout": int(cfg.get("timeout_ms") or 12000),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": {k: v for k, v in payload.items() if k not in {"playerKey", "key"}},
            "embedPage": "https://vidnext.pro/{movie|tv}/{tmdbId}[/{season}/{episode}]",
            "streamApi": "https://vidnext.pro/api/stream/v1/{movie|tv}/...?source={id}",
            "identity": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "terminal": "AES-GCM decrypted signed HLS URL",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
