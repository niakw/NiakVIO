#!/usr/bin/env python3
"""Vuflix runtime via its real Chillflix embed playback API.

The Vuflix watch page (``vuflix.co/movie/<slug>/<tmdbId>``) embeds the
Chillflix player (``www.chillflix.pw/embed/...``).  That player loads its
catalogue record from ``/api/movie/<tmdbId>`` or ``/api/tv/<tmdbId>`` and its
playable HLS sources from ``/api/cinepro/sources``.  This runtime calls the
same public endpoints directly, verifies the returned source title/year (or
title + S/E for episodic lanes) against the exact TMDB catalogue record and
returns only real HLS URLs proxied by that player backend.  Identity stays
fail-closed: nothing is returned when the source catalogue identity does not
match the requested media.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.VUFLIX.RUNTIME.V1"
MARKER = "NIAKVIO_VUFLIX_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_VUFLIX_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function yearOf(v){var m=/(\d{4})/.exec(s(v));return m?Number(m[1]):0}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var raw=s((obj&&(obj.nuvioInputMediaType||obj.mediaType||obj.media_type||obj.canonicalMediaType||obj.semanticType||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
if(raw==="series"||raw==="show")raw="tv";if(raw!=="movie"&&raw!=="tv"&&raw!=="anime")return null;
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
if(!/^\d{1,12}$/.test(id))return null;
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||{};
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
return{tmdbId:id,mediaType:raw,transport:raw==="movie"?"movie":"tv",season:season,episode:episode,metadata:md,aliases:uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title]),year:yearOf(md.release_date||md.first_air_date||md.year||ctx.year||(obj&&obj.year))}}
async function fillMeta(q){if(q.aliases.length&&q.year)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var row=cache["tv:"+q.tmdbId]||cache["movie:"+q.tmdbId];if(row&&row.metadata){var m=row.metadata;q.aliases=uniq(q.aliases.concat([m.title,m.name,m.original_title,m.original_name]));if(!q.year)q.year=yearOf(m.release_date||m.first_air_date||m.year)}}}catch(_e){}
if(!q.aliases.length||!q.year){try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.mediaType||"movie",tmdbNamespace:q.mediaType==="movie"?"movie":"tv"});var pick=res&&(res.metadata||res);if(pick&&typeof pick==="object"){q.aliases=uniq(q.aliases.concat([pick.title,pick.name,pick.original_title,pick.original_name]));if(!q.year)q.year=yearOf(pick.release_date||pick.first_air_date||pick.year)}}}catch(_e){}}}
async function get(url,headers,timeout){var last=null;for(var attempt=0;attempt<3;attempt++){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers,signal:ctrl?ctrl.signal:undefined});var text=await r.text();last={ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text};if(last.ok||(last.status&&last.status<500&&last.status!==429))return last}catch(_e){last=null}finally{if(tid)clearTimeout(tid)}if(attempt<2)await new Promise(function(res){setTimeout(res,350)})}return last}
function exactAlias(value,q){var n=norm(value);if(!n)return false;for(var i=0;i<q.aliases.length;i++){if(norm(q.aliases[i])===n)return true}return false}
function apiHeaders(referer){var h={"User-Agent":c.ua,"Accept":"application/json,text/plain,*/*","Accept-Language":"en-US,en;q=0.9"};if(referer)h.Referer=referer;return h}
function parseJson(r){if(!r||!r.text)return null;try{return JSON.parse(r.text)}catch(_e){return null}}
function pickQuality(row,url){var q=s(row&&row.quality);if(/^\d{3,4}p$/i.test(q))return q;var qm=/(\d{3,4})p/i.exec(q);if(qm)return qm[1]+"p";var m=/(\d{3,4})p/i.exec(url);if(m)return m[1]+"p";if(/\.m3u8|\/api\/cinepro\/proxy/i.test(url))return"HD";if(/\.mp4/i.test(url))return"MP4";return"Auto"}
function qualityRank(q){var m=/(\d{3,4})/.exec(s(q));return m?Number(m[1]):0}
async function sourceRows(q){var base=s(c.embed).replace(/\/+$/,"");var kind=q.transport==="movie"?"movie":"tv";
var embedRef=base+"/embed/"+(kind==="movie"?"movie/"+q.tmdbId:"tv/"+q.tmdbId+"/"+q.season+"/"+q.episode);
var params="type="+kind+"&tmdbId="+encodeURIComponent(q.tmdbId);if(kind==="tv")params+="&season="+q.season+"&episode="+q.episode;
var rows=[];
var r=null,data=null,sourcesToken="";for(var si=0;si<10&&!rows.length;si++){if(si>0)await new Promise(function(res){setTimeout(res,700)});var su=base+"/api/cinepro/sources?"+params+(sourcesToken?"&playbackToken="+encodeURIComponent(sourcesToken):"");r=await get(su,apiHeaders(embedRef),c.sourceTimeout);data=parseJson(r);if(data&&typeof data.playbackToken==="string"&&data.playbackToken)sourcesToken=data.playbackToken;if(data&&Array.isArray(data.sources)&&data.sources.length)rows=data.sources;}
if(!rows.length){var vr=await get(base+"/api/playback/vaplayer-resolve?type="+kind+"&tmdbId="+encodeURIComponent(q.tmdbId)+(kind==="tv"?"&season="+q.season+"&episode="+q.episode:"")+"&budgetMs="+Number(c.resolveBudget||25000),apiHeaders(embedRef),Math.max(Number(c.sourceTimeout)||30000,15000));var vd=parseJson(vr);if(vd&&Array.isArray(vd.streams)){var ref=s(vd.referer)||base+"/";for(var i=0;i<vd.streams.length;i++){var raw=vd.streams[i];if(typeof raw==="string")rows.push({url:raw,type:"hls",quality:"Auto",provider:{id:"vaplayer",name:"VAPlayer"},_referer:ref})}}}
var out=[],seen={};for(var j=0;j<rows.length;j++){var row=rows[j]||{},rawUrl=s(row.url);if(!rawUrl)continue;var abs="";try{abs=new URL(rawUrl,base+"/").toString()}catch(_e){continue}if(!/^https?:\/\//i.test(abs))continue;var type=s(row.type).toLowerCase();if(type&&type!=="hls"&&type!=="mp4"&&type!=="file"&&!/\.(?:m3u8|mp4)(?:$|\?)/i.test(abs))continue;if(!type&&!/\.(?:m3u8|mp4)(?:$|\?)/i.test(abs)&&!/\/api\/cinepro\/proxy\?/i.test(abs))continue;if(seen[abs])continue;seen[abs]=1;
var ref2=s(row._referer)||base+"/";out.push({url:abs,quality:pickQuality(row,abs),provider:s(row.provider&&row.provider.id)||s(row.provider&&row.provider.name)||"cinepro",referer:ref2})}
out.sort(function(a,b){return qualityRank(b.quality)-qualityRank(a.quality)});return out}
async function resolve(args){var q=request(args);if(!q)return[];await fillMeta(q);if(!q.aliases.length)return[];if(q.transport==="movie"&&!(q.year>=1900&&q.year<=2099))return[];
var base=s(c.embed).replace(/\/+$/,"");var kind=q.transport==="movie"?"movie":"tv";var embedRef=base+"/embed/"+(kind==="movie"?"movie/"+q.tmdbId:"tv/"+q.tmdbId+"/"+q.season+"/"+q.episode);
var params="type="+kind+"&tmdbId="+encodeURIComponent(q.tmdbId);if(kind==="tv")params+="&season="+q.season+"&episode="+q.episode;
var mr=await get(base+"/api/"+kind+"/"+encodeURIComponent(q.tmdbId),apiHeaders(embedRef),c.metaTimeout);var meta=parseJson(mr);if(!meta||String(meta.id||"")!==s(q.tmdbId))return[];
var srcTitle=s(kind==="movie"?(meta.title||meta.original_title):(meta.name||meta.original_name));if(!srcTitle||!exactAlias(srcTitle,q))return[];
var srcYear=yearOf(kind==="movie"?(meta.release_date||meta.year):(meta.first_air_date||meta.year));
if(kind==="movie"){if(srcYear<1900||srcYear>2099||(q.year&&srcYear!==q.year))return[]}
else{if(!Array.isArray(meta.seasons)||!meta.seasons.some(function(row){return Number(row&&row.season_number)===q.season}))return[];
  var sr=await get(base+"/api/tv/"+encodeURIComponent(q.tmdbId)+"/season/"+q.season,apiHeaders(embedRef),c.metaTimeout);var season=parseJson(sr);if(!season||!Array.isArray(season.episodes)||!season.episodes.some(function(row){return Number(row&&row.episode_number)===q.episode}))return[]}
var rows=await sourceRows(q);if(!rows.length)return[];var out=[],max=Math.max(1,Number(c.maxStreams)||40);
for(var i=0;i<rows.length&&out.length<max;i++){var row=rows[i];var label="Vuflix ["+row.quality+"]";
var sourcesUrl=base+"/api/cinepro/sources?"+params;
var stream={name:label,title:label,provider:"vuflix",isDirect:true,quality:row.quality,language:"VO",url:row.url,sourceUrl:sourcesUrl,headers:{"User-Agent":c.ua,"Referer":row.referer||base+"/","Accept":"*/*"},niakvioPresentationOnly:true};
if(kind==="movie"){stream.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";stream.niakvioIdentitySourceTitle=srcTitle;stream.niakvioIdentitySourceYear=String(srcYear);stream.niakvioIdentitySourceCatalogueBound=true;stream.niakvioIdentityMediaType="movie"}
else{stream.niakvioIdentityAuthority="tmdb-direct-route-v1";stream.niakvioIdentityTmdbId=q.tmdbId;stream.niakvioIdentitySourceTitle=srcTitle;stream.niakvioIdentityMediaType=q.mediaType==="anime"?"anime":"tv";stream.niakvioIdentitySeason=q.season;stream.niakvioIdentityEpisode=q.episode}
out.push(stream)}return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"vuflix",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "providerId": "vuflix",
        "site": str(cfg.get("site") or "https://vuflix.co").rstrip("/"),
        "embed": str(cfg.get("embed_base") or "https://www.chillflix.pw").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "metaTimeout": int(cfg.get("meta_timeout_ms") or 12000),
        "sourceTimeout": int(cfg.get("source_timeout_ms") or 45000),
        "resolveBudget": int(cfg.get("resolve_budget_ms") or 25000),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "identityApi": "https://www.chillflix.pw/api/{movie|tv}/{tmdbId}",
            "sourcesApi": "https://www.chillflix.pw/api/cinepro/sources?type={movie|tv}&tmdbId=...",
            "fallbackApi": "https://www.chillflix.pw/api/playback/vaplayer-resolve",
            "identity": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "terminal": "Chillflix cinepro proxied HLS sources",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
