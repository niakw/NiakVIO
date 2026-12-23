#!/usr/bin/env python3
"""P-Stream runtime via the public VidNext search and stream API.

The P-Stream frontend (pee.st) loads its scraper engine from s.pee.st.  The
engine exposes movie/show results through ``api.vidnext.pro`` and playable HLS
links through ``vidnext.pro/api/stream`` (AES-GCM encrypted ``link`` field).
This runtime queries those public endpoints directly, requires an exact
normalized source title match (plus year for movies) and decrypts the fresh
signed HLS URL.  Identity stays fail-closed: source title and year come from
the provider stream response, never from the request.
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
async function decryptLink(link){try{var subtle=(g.crypto&&g.crypto.subtle)||(typeof crypto!=="undefined"&&crypto.subtle);if(!subtle)return"";var raw=b64urlBytes(link);if(raw.length<29)return"";var key=await subtle.importKey("raw",bytesFromHex(c.key),"AES-GCM",false,["decrypt"]);var pt=await subtle.decrypt({name:"AES-GCM",iv:raw.slice(0,12)},key,raw.slice(12));return new TextDecoder().decode(pt)}catch(_e){return""}}
function exactAlias(value,q){var n=norm(value);if(!n)return false;for(var i=0;i<q.aliases.length;i++){if(norm(q.aliases[i])===n)return true}return false}
async function searchHit(q){var api=s(c.api).replace(/\/+$/,""),kind=q.transport==="movie"?"movies":"shows";for(var a=0;a<q.aliases.length&&a<3;a++){var alias=s(q.aliases[a]);if(!alias)continue;var r=await get(api+"/v1/"+kind+"?q="+encodeURIComponent(alias)+"&limit=25",{"User-Agent":c.ua,"Accept":"application/json","Accept-Language":"en-US,en;q=0.9"},c.timeout);if(!r||!r.ok||!r.text)continue;var data=null;try{data=JSON.parse(r.text)}catch(_e){data=null}var items=data&&Array.isArray(data.items)?data.items:[];var want=norm(alias),ids={},hits=[];for(var i=0;i<items.length;i++){var it=items[i]||{};if(norm(it.name)!==want)continue;if(q.transport==="movie"){var y=Number(it.year)||0;if(q.year&&y!==q.year)continue;if(!q.year&&!(y>=1900&&y<=2100))continue}var id=s(it.id);if(!/^\d+$/.test(id)||ids[id])continue;ids[id]=1;hits.push({id:id,row:it})}if(hits.length===1)return hits[0];if(hits.length>1)return null}return null}
async function resolve(args){var q=request(args);if(!q)return[];await fillMeta(q);if(!q.aliases.length)return[];if(q.transport==="movie"&&!q.year)return[];
var hit=await searchHit(q);if(!hit)return[];var site=s(c.base).replace(/\/+$/,"");var path=q.transport==="movie"?"/api/stream/v1/movie/"+hit.id:"/api/stream/v1/tv/"+hit.id+"/"+q.season+"/"+q.episode;
var ref=site+(q.transport==="movie"?"/movie/"+hit.id:"/tv/"+hit.id+"/"+q.season+"/"+q.episode);
var sr=await get(site+path,{"User-Agent":c.ua,"Accept":"application/json","Accept-Language":"en-US,en;q=0.9","Origin":site,"Referer":ref,"x-player-key":c.playerKey},c.timeout);
if(!sr||!sr.ok||!sr.text)return[];var data=null;try{data=JSON.parse(sr.text)}catch(_e){data=null}if(!data||data.result!==true)return[];
var srcTitle=s(data.title);if(!srcTitle||!exactAlias(srcTitle,q))return[];var srcYear=yearOf(data.year);
if(q.transport==="movie"){if(q.year&&srcYear!==q.year)return[];if(!(srcYear>=1900&&srcYear<=2100))return[]}
else{if(data.season!=null&&Number(data.season)!==q.season)return[];if(data.episode!=null&&Number(data.episode)!==q.episode)return[]}
var rows=Array.isArray(data.sources)?data.sources:[],out=[],seen={};for(var i=0;i<rows.length&&out.length<c.maxStreams;i++){var row=rows[i]||{},url="";var urlDirect=s(row.url);if(/^https?:\/\//i.test(urlDirect))url=urlDirect;else{var link=s(row.link);if(link)url=await decryptLink(link)}if(!/^https?:\/\//i.test(url)||seen[url])continue;seen[url]=1;
var stream={name:"P-Stream [HD]",title:"P-Stream [HD]",provider:"pstream",isDirect:true,quality:"HD",language:"en",url:url,headers:{"User-Agent":c.ua,"Referer":site+"/","Accept":"*/*"},niakvioPresentationOnly:true};
if(q.transport==="movie"){stream.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";stream.niakvioIdentitySourceTitle=srcTitle;stream.niakvioIdentitySourceYear=String(srcYear);stream.niakvioIdentitySourceCatalogueBound=true;stream.niakvioIdentityMediaType="movie"}
else{stream.niakvioIdentityAuthority="provider-source-coordinate-v1";stream.niakvioIdentitySourceTitle=srcTitle;stream.niakvioIdentityMediaType=q.mediaType;stream.niakvioIdentitySeason=q.season;stream.niakvioIdentityEpisode=q.episode}
out.push(stream)}return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"pstream",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://vidnext.pro").rstrip("/"),
        "api": str(cfg.get("api") or "https://api.vidnext.pro").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "playerKey": str(cfg.get("player_key") or "3a67e8866ae1d2bb9e81fe7f73315a56eb3bdf5e3e755c7554c8be6910aa6b13"),
        "key": str(cfg.get("decrypt_key") or "79f8dd4e6917a0b9de2574f99db9d06ccbc18d2b7dc1bf1f3ca91c056987b4cf"),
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
            "searchApi": "https://api.vidnext.pro/v1/{movies|shows}?q={title}",
            "streamApi": "https://vidnext.pro/api/stream/v1/{movie|tv}/...",
            "identity": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "terminal": "AES-GCM decrypted signed HLS master",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
