#!/usr/bin/env python3
"""CinemaBZ runtime via the public cinema.bz metadata and stream API.

The legacy host ``cinema.army`` no longer resolves; the brand moved to
``cinema.bz``.  Movie/TV metadata comes from ``/api/movies/{tmdbId}`` and
``/api/tv/{tmdbId}``.  Streams come from ``/api/cookiebakers/...`` (POST) and
``/api/ngcloud/...`` (GET) authenticated with a per-minute HMAC
``X-Stream-Token`` derived from the provider TMDB id.  Returned URLs are
base64 + XOR obfuscated and decoded locally.  Identity is bound to the exact
source title/year (movies) or source title + S/E (episodic); any mismatch
fails closed.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.CINEMABZ.RUNTIME.V1"
MARKER = "NIAKVIO_CINEMABZ_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_CINEMABZ_RUNTIME_V1 */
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
function headers(json,ref,token){var h={"User-Agent":c.ua,"Accept":json?"application/json,text/plain,*/*":"*/*","Accept-Language":"en-US,en;q=0.9","Origin":c.base,"Referer":ref||(c.base+"/")};if(token)h["X-Stream-Token"]=token;return h}
async function req(url,method,json,ref,token,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}
var r=await g.fetch(url,{method:method,redirect:"follow",headers:headers(json,ref,token),signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function exactAlias(value,q){var n=norm(value);if(!n)return false;for(var i=0;i<q.aliases.length;i++){if(norm(q.aliases[i])===n)return true}return false}
async function tokenFor(id){try{var subtle=(g.crypto&&g.crypto.subtle)||(typeof crypto!=="undefined"&&crypto.subtle);if(!subtle||typeof TextEncoder==="undefined")return"";var enc=new TextEncoder();var key=await subtle.importKey("raw",enc.encode(c.tokenKey),{name:"HMAC",hash:"SHA-256"},false,["sign"]);var sig=await subtle.sign("HMAC",key,enc.encode(id+":"+String(Math.floor(Date.now()/1000/60))));var bytes=new Uint8Array(sig),hex="";for(var i=0;i<bytes.length;i++)hex+=("0"+bytes[i].toString(16)).slice(-2);return hex}catch(_e){return""}}
function decodeUrl(value){var u=s(value);if(!u)return"";if(/^https?:\/\//i.test(u))return u;try{var raw=atob(u),out="";for(var i=0;i<raw.length;i++)out+=String.fromCharCode((raw.charCodeAt(i)^c.xorKey.charCodeAt(i%c.xorKey.length))&255);return /^https?:\/\//i.test(out)?out:""}catch(_e){return""}}
async function resolve(args){var q=request(args);if(!q)return[];await fillMeta(q);if(!q.aliases.length)return[];var base=s(c.base).replace(/\/+$/,""),api=base+"/api";
var metaUrl=api+(q.transport==="movie"?"/movies/"+q.tmdbId:"/tv/"+q.tmdbId);var mr=await req(metaUrl,"GET",true,base+"/",null,c.timeout);if(!mr||!mr.ok||!mr.text)return[];var meta=null;try{meta=JSON.parse(mr.text)}catch(_e){meta=null}if(!meta||typeof meta!=="object")return[];
var srcTitle=s(q.transport==="movie"?(meta.title||meta.original_title):(meta.name||meta.original_name));if(!srcTitle||!exactAlias(srcTitle,q))return[];var srcYear=yearOf(q.transport==="movie"?meta.release_date:meta.first_air_date);
if(q.transport==="movie"){if(!(srcYear>=1900&&srcYear<=2100))return[];if(q.year&&srcYear!==q.year)return[]}
else{if(q.year&&srcYear&&q.year!==srcYear)return[];if(Array.isArray(meta.seasons)&&q.season>0){var okSeason=false;for(var si=0;si<meta.seasons.length;si++){if(Number(meta.seasons[si]&&meta.seasons[si].season_number)===q.season){okSeason=true;break}}if(!okSeason)return[]}}
var token=await tokenFor(q.tmdbId);if(!token)return[];
var ep="";if(q.transport!=="movie")ep="/"+q.season+"/"+q.episode;
var targets=[{method:"POST",path:"/cookiebakers/"+(q.transport==="movie"?"movie/"+q.tmdbId:"tv/"+q.tmdbId+ep),label:"CookieBakers"},{method:"GET",path:"/ngcloud/"+(q.transport==="movie"?"movie/"+q.tmdbId:"tv/"+q.tmdbId+ep),label:"NGCloud"}];
var ref=base+"/watch?id="+q.tmdbId+"&type="+(q.transport==="movie"?"movie":"tv")+(q.transport==="movie"?"":"&season="+q.season+"&episode="+q.episode);
var out=[],seen={};for(var i=0;i<targets.length&&out.length<c.maxStreams;i++){var t=targets[i];var sr=await req(api+t.path,t.method,true,ref,token,c.timeout);if(!sr||!sr.ok||!sr.text)continue;var data=null;try{data=JSON.parse(sr.text)}catch(_e){data=null}var url=decodeUrl(data&&data.stream&&data.stream.url);if(!url||seen[url])continue;seen[url]=1;
var stream={name:"CinemaBZ [HD]",title:"CinemaBZ [HD]",provider:"cinemabz",isDirect:true,quality:"HD",language:"en",url:url,headers:{"User-Agent":c.ua,"Referer":base+"/","Origin":base,"Accept":"*/*"},niakvioPresentationOnly:true};
if(q.transport==="movie"){stream.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";stream.niakvioIdentitySourceTitle=srcTitle;stream.niakvioIdentitySourceYear=String(srcYear);stream.niakvioIdentitySourceCatalogueBound=true;stream.niakvioIdentityMediaType="movie"}
else{stream.niakvioIdentityAuthority="provider-source-coordinate-v1";stream.niakvioIdentitySourceTitle=srcTitle;stream.niakvioIdentityMediaType=q.mediaType;stream.niakvioIdentitySeason=q.season;stream.niakvioIdentityEpisode=q.episode;stream.sourceUrl=ref}
out.push(stream)}return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"cinemabz",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://cinema.bz").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "tokenKey": str(
            cfg.get("token_key")
            or "a2cfc9eaa2a3690b5d4f6b5f958dbdeae52a097283d375bd253ee7c7062524f5"
        ),
        "xorKey": str(
            cfg.get("xor_key")
            or "f16a6b92fcd6eed3e9476297f893f2505c32f79bc6efef9b6c95496aa5914548"
        ),
        "timeout": int(cfg.get("timeout_ms") or 12000),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": {k: v for k, v in payload.items() if k not in {"tokenKey", "xorKey"}},
            "site": "https://cinema.bz",
            "metadataApi": "/api/movies/{tmdbId} | /api/tv/{tmdbId}",
            "streamApi": "/api/cookiebakers/... | /api/ngcloud/...",
            "identity": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "terminal": "XOR-decoded HLS master",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
