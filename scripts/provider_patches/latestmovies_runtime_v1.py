#!/usr/bin/env python3
"""LatestMovies runtime via its public flux embed and catalogue API.

The LatestMovies watch page embeds ``/embed/flux`` which renders a plain
``STREAMS`` list.  The public ``Juniper`` HLS source is served without the
proof-of-browser gate used by the other (Nebula) sources.  Identity comes from
the site's own catalogue endpoints:

* ``GET /api/meta?id=<tmdbId>&type=<movie|tv>`` -> title + release year
* ``GET /api/tv/<tmdbId>/season/<season>`` -> exact episode coordinates

Identity stays fail-closed: the source title must exactly match the requested
TMDB title, movie year must match, and episodic requests must exist in the
source season.  Nothing is returned when identity or media is unproven.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.LATESTMOVIES.RUNTIME.V1"
MARKER = "NIAKVIO_LATESTMOVIES_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_LATESTMOVIES_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function yearOf(v){var m=/(\d{4})/.exec(s(v));return m?Number(m[1]):0}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function site(){return s(c.site).replace(/\/+$/,"")}
function request(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var raw=s((obj&&(obj.nuvioInputMediaType||obj.mediaType||obj.media_type||obj.canonicalMediaType||obj.semanticType||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
if(raw==="series"||raw==="show")raw="tv";if(raw!=="movie"&&raw!=="tv"&&raw!=="anime")return null;
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
if(!/^[1-9]\d{0,11}$/.test(id))return null;
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||contextMeta(ctx)||{};
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
return{tmdbId:id,mediaType:raw,transport:raw==="movie"?"movie":"tv",season:season,episode:episode,metadata:md,aliases:uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title]),year:yearOf(md.release_date||md.first_air_date||md.year||ctx.year||(obj&&obj.year))}}
function contextMeta(ctx){try{if(ctx&&ctx.tmdbMetadata&&typeof ctx.tmdbMetadata==="object")return ctx.tmdbMetadata}catch(_e){}return{}}
async function fillMeta(q){if(q.aliases.length&&q.year)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var row=cache["tv:"+q.tmdbId]||cache["movie:"+q.tmdbId];if(row&&row.metadata){var m=row.metadata;q.aliases=uniq(q.aliases.concat([m.title,m.name,m.original_title,m.original_name]));if(!q.year)q.year=yearOf(m.release_date||m.first_air_date||m.year)}}}catch(_e){}
if(!q.aliases.length||!q.year){try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.mediaType||"movie",tmdbNamespace:q.transport});var pick=res&&(res.metadata||res);if(pick&&typeof pick==="object"){q.aliases=uniq(q.aliases.concat([pick.title,pick.name,pick.original_title,pick.original_name]));if(!q.year)q.year=yearOf(pick.release_date||pick.first_air_date||pick.year)}}}catch(_e){}}}
async function get(url,headers,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers,signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function exactAlias(value,q){var n=norm(value);if(!n)return false;for(var i=0;i<q.aliases.length;i++){if(norm(q.aliases[i])===n)return true}return false}
function apiHeaders(){return{"User-Agent":c.ua,"Accept":"application/json,text/plain,*/*","Accept-Language":"en-US,en;q=0.9","Referer":site()+"/"}}
function parseJson(r){if(!r||!r.text)return null;try{return JSON.parse(r.text)}catch(_e){return null}}
async function catalogue(q){var meta=parseJson(await get(site()+"/api/meta?id="+encodeURIComponent(q.tmdbId)+"&type="+q.transport,apiHeaders(),c.timeout));if(!meta||typeof meta!=="object")return null;
var srcTitle=s(meta.title||meta.name);if(!srcTitle||!q.aliases.length||!exactAlias(srcTitle,q))return null;
var srcYear=yearOf(meta.release_date||meta.first_air_date||meta.year);
if(q.transport==="movie"){if(!(srcYear>=1900&&srcYear<=2099))return null;if(!(q.year>=1900&&q.year<=2099)||srcYear!==q.year)return null}
else{if(!Array.isArray(meta.seasons)||!meta.seasons.some(function(row){return Number(row&&row.season_number)===q.season}))return null;
var sr=parseJson(await get(site()+"/api/tv/"+encodeURIComponent(q.tmdbId)+"/season/"+q.season,apiHeaders(),c.timeout));if(!sr||!Array.isArray(sr.episodes))return null;
if(sr.season_number!=null&&Number(sr.season_number)!==q.season)return null;
if(!sr.episodes.some(function(row){return Number(row&&row.episode_number)===q.episode}))return null}
return{title:srcTitle,year:srcYear}}
async function fluxRows(q){var url=site()+"/embed/flux?id="+encodeURIComponent(q.tmdbId)+"&type="+q.transport;if(q.transport==="tv")url+="&s="+q.season+"&e="+q.episode;
var h={"User-Agent":c.ua,"Accept":"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8","Accept-Language":"en-US,en;q=0.9","Referer":site()+"/"};
var r=await get(url,h,c.timeout);if(!r||!r.ok||!r.text)return[];
var m=/const\s+STREAMS\s*=\s*(\[[^\n]*?\]);/.exec(r.text);if(!m)return[];
var rows=null;try{rows=JSON.parse(m[1])}catch(_e){rows=null}
if(!Array.isArray(rows))return[];
var out=[],seen={};for(var i=0;i<rows.length;i++){var row=rows[i]||{};
if(s(row.type).toLowerCase()!=="hls")continue;
if(s(row.label)!=="Juniper")continue;
var u=s(row.url);if(!/^https:\/\/api\.latestmovies\.net\/stream\/[A-Za-z0-9_-]{16,}\.m3u8(?:\?[^\s"'<>]*)?$/i.test(u))continue;
if(seen[u])continue;seen[u]=1;
var qm=/(\d{3,4})p/i.exec(s(row.quality));var quality=qm?qm[1]+"p":"HD";
out.push({url:u,quality:quality})}
return out}
async function resolve(args){var q=request(args);if(!q)return[];await fillMeta(q);
if(!q.aliases.length)return[];if(q.transport==="movie"&&!(q.year>=1900&&q.year<=2099))return[];
var cat=await catalogue(q);if(!cat)return[];
var rows=await fluxRows(q);if(!rows.length)return[];
var out=[],max=Math.max(1,Number(c.maxStreams)||40);
for(var i=0;i<rows.length&&out.length<max;i++){var row=rows[i];var label="LatestMovies ["+row.quality+"]";
var stream={name:label,title:label,provider:"latestmovies",isDirect:true,quality:row.quality,language:"en",url:row.url,headers:{"User-Agent":c.ua,"Referer":site()+"/","Accept":"*/*"},niakvioPresentationOnly:true};
if(q.transport==="movie"){stream.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";stream.niakvioIdentitySourceTitle=cat.title;stream.niakvioIdentitySourceYear=String(cat.year);stream.niakvioIdentitySourceCatalogueBound=true;stream.niakvioIdentityMediaType="movie"}
else{stream.niakvioIdentityAuthority="provider-source-coordinate-v1";stream.niakvioIdentitySourceTitle=cat.title;stream.niakvioIdentityMediaType=q.mediaType==="anime"?"anime":"tv";stream.niakvioIdentitySeason=q.season;stream.niakvioIdentityEpisode=q.episode}
out.push(stream)}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"latestmovies",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def render(cfg: dict[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
    options = dict(cfg or {})
    payload = {
        "providerId": "latestmovies",
        "site": str(options.get("site") or "https://latestmovies.net").rstrip("/"),
        "ua": str(
            options.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "timeout": int(options.get("timeout_ms") or 12000),
        "maxStreams": max(1, min(int(options.get("max_streams") or 40), 40)),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return wrapper, payload


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    wrapper, payload = render(options)
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "identityApi": "https://latestmovies.net/api/meta?id={tmdbId}&type={movie|tv}",
            "seasonApi": "https://latestmovies.net/api/tv/{tmdbId}/season/{season}",
            "sourcesApi": "https://latestmovies.net/embed/flux?id={tmdbId}&type={movie|tv}",
            "identity": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "terminal": "Juniper HLS master on api.latestmovies.net (no proof gate)",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
