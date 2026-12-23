#!/usr/bin/env python3
"""Movish source-bound Rigel HLS runtime.

Observed live chain:
TMDB identity metadata -> GET https://movish.to/player-sources/rigel/<type>/<tmdbId>
(movie) or /tv/<tmdbId>/<season>/<episode> -> JSON streams[] with HLS URLs on
api.movish.to.  The source endpoint is keyed by the exact TMDB id; identity is
declared from the exact catalogue title (movie) or catalogue title plus S/E
coordinate (episodic).  The first HLS master playlist was verified live with
HTTP 200 application/vnd.apple.mpegurl.

TV/anime use the same exact coordinate endpoint with the requested season and
episode; movie uses the exact catalogue movie identity authority.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.MOVISH.RUNTIME.V1"
MARKER = "NIAKVIO_MOVISH_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_MOVISH_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function seasonCoord(v){if(v==null||s(v)==="")return 1;var n=Number(v);return Number.isInteger(n)&&n>=0?n:1}
function episodeCoord(v){if(v==null||s(v)==="")return 1;var n=Number(v);return Number.isInteger(n)&&n>=1?n:1}
function req(args){var first=args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
 var semantic=s((o&&(o.semanticType||o.canonicalMediaType||o.mediaType||o.type))||ctx.semanticType||ctx.canonicalMediaType||args[1]||"movie").toLowerCase();if(semantic==="series")semantic="tv";if(semantic!=="movie"&&semantic!=="tv"&&semantic!=="anime")return null;
 var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];if(!/^\d+$/.test(id))return null;
 return{semantic:semantic,transport:semantic==="movie"?"movie":"tv",tmdbId:id,season:seasonCoord((o&&o.season)!=null?o.season:(args[2]!=null?args[2]:ctx.season)),episode:episodeCoord((o&&o.episode)!=null?o.episode:(args[3]!=null?args[3]:ctx.episode)),metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||null}}
function projected(row){if(row&&row.state==="ok"&&row.metadata)row=row.metadata;return row&&typeof row==="object"?row:null}
async function metadata(q){var row=projected(q.metadata);if(row)return row;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:q.transport,tmdbNamespace:q.transport});return projected(r)}}catch(_e){}return null}
function title(md){return s(md&&(md.title||md.name||md.original_title||md.original_name||md.label))}
function year(md){var y=Number(md&&md.year);if(Number.isFinite(y)&&y>=1800&&y<2200)return y;var d=s(md&&(md.release_date||md.first_air_date));return /^\d{4}/.test(d)?Number(d.slice(0,4)):0}
function headers(ref){var h={"User-Agent":c.userAgent,"Accept":"application/json, text/plain, */*","Accept-Language":"en-US,en;q=0.9","X-Requested-With":"XMLHttpRequest"};if(ref){h.Referer=ref;h.Origin=c.base}return h}
async function getJson(url,ref){try{var r=await g.fetch(url,{headers:headers(ref),redirect:"follow",credentials:"include"});if(!r||!r.ok)return null;return await r.json()}catch(_e){return null}}
async function resolve(args,_ctx){var q=req(args);if(!q||!q.tmdbId)return[];var md=await metadata(q),srcTitle=title(md);if(!srcTitle||!year(md))return[];
 var playerRef=c.base+"/player/"+q.transport+"/"+encodeURIComponent(q.tmdbId);
 var path="/player-sources/rigel/"+q.transport+"/"+encodeURIComponent(q.tmdbId)+(q.transport==="tv"?"/"+q.season+"/"+q.episode:"");
 var data=await getJson(c.base+path,playerRef);if(!data||data.success===false||!Array.isArray(data.streams))return[];
 var out=[],seen={};for(var i=0;i<data.streams.length&&out.length<c.maxStreams;i++){var src=data.streams[i]||{},u=s(src.url);if(!/^https?:\/\//i.test(u)||seen[u])continue;seen[u]=1;var h={"User-Agent":c.userAgent,"Referer":playerRef,"Origin":c.base,"Accept":"*/*"};var label=s(src.label)||s(src.quality)||"HD";var row={name:(c.name||"Movish")+" "+label,title:(c.name||"Movish"),provider:"movish",isDirect:true,quality:s(src.quality)||"HD",language:"VO",url:u,headers:h,niakvioPresentationOnly:true};
  if(q.transport==="movie"){row.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";row.niakvioIdentitySourceTitle=srcTitle;row.niakvioIdentitySourceYear=String(year(md));row.niakvioIdentitySourceCatalogueBound=true;row.niakvioIdentityMediaType="movie"}else{row.niakvioIdentityAuthority="provider-source-coordinate-v1";row.niakvioIdentitySourceTitle=srcTitle;row.niakvioIdentityMediaType=q.semantic==="anime"?"anime":"tv";row.niakvioIdentitySeason=q.season;row.niakvioIdentityEpisode=q.episode}
  out.push(row)}return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"movish",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "base": "https://movish.to",
        "name": "Movish",
        "userAgent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "maxStreams": 40,
        "timeout": 8000,
    }
    cfg.update(dict(options or {}))
    cfg["base"] = str(cfg.get("base") or "").rstrip("/")
    if not cfg["base"].startswith(("http://", "https://")):
        raise ValueError("Movish base must be http(s)")
    js = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(cfg, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtimeFamily": "tmdb-coordinate-rigel-hls-v1",
            "identityAuthority": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "identity": "tmdb-id-endpoint-plus-exact-catalogue-title-year-or-source-coordinate",
            "titleFieldPolicy": "provider display name only; server label stays in name so stream identity does not treat the label as a title candidate",
            "runtimeResolverRegistration": True,
            "coreFinalOutputOwnership": True,
            "semanticLanes": ["movie", "tv", "anime"],
            "terminalTraversal": "rigel-json-hls",
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
