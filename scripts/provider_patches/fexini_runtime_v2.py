#!/usr/bin/env python3
"""Fexini runtime: current MIAW catalogue -> MovieZ HLS resolver.

The historical fexini.net address redirects to miaw.tv. Core metadata selects
an exact source title/year catalogue row from MIAW search; the matching TMDB
id is then resolved by MovieZ's P2 token -> POST /api/v2/stream HLS contract.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.FEXINI.RUNTIME.V2"
MARKER = "NIAKVIO_FEXINI_RUNTIME_V2"

WRAPPER = r'''
/* NIAKVIO_FEXINI_RUNTIME_V2 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function arr(v){return Array.isArray(v)?v:[]}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function req(args){var first=args&&args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 if(!/^[0-9]{1,15}$/.test(raw)||/^0+$/.test(raw))return null;
 var media=s((o&&(o.nuvioInputMediaType||o.semanticType||o.canonicalMediaType||o.mediaType||o.media_type||o.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
 if(media==="series"||media==="show")media="tv";if(media!=="movie"&&media!=="tv"&&media!=="anime")return null;
 var sr=o&&o.season!=null?o.season:(args[2]!=null?args[2]:ctx.season),er=o&&o.episode!=null?o.episode:(args[3]!=null?args[3]:ctx.episode);
 var episodic=media!=="movie",season=Number(sr),episode=Number(er);
 if(episodic&&(!Number.isInteger(season)||season<0||season>100||!Number.isInteger(episode)||episode<1||episode>5000))return null;
 return{tmdbId:raw,mediaType:media,season:episodic?season:0,episode:episodic?episode:0,episodic:episodic,metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||null};
}
async function metadata(q){var md=q.metadata;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;if(md&&typeof md==="object"&&Object.keys(md).length)return md;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var ns=q.mediaType==="movie"?"movie":"tv";var r=await fn({tmdbId:q.tmdbId,mediaType:ns,tmdbNamespace:ns,season:q.season,episode:q.episode});if(r&&r.state==="ok"&&r.metadata)return r.metadata;if(r&&r.metadata&&typeof r.metadata==="object")return r.metadata;if(r&&typeof r==="object"&&!r.state)return r}}catch(_e){}return{}}
function titleList(md){var out=[],seen={};function add(v){var x=s(v).replace(/\s+s\d{1,3}\s*e\d{1,4}\s*$/i,"").replace(/\s*\([^)]*\)\s*$/,"").trim();if(!x)return;var k=norm(x);if(!k||seen[k])return;seen[k]=1;out.push(x)}var m=md||{};add(m.title);add(m.name);add(m.original_title);add(m.original_name);add(m.label);var alt=m.alternative_titles&&(m.alternative_titles.titles||m.alternative_titles.results||m.alternative_titles);if(Array.isArray(alt))for(var i=0;i<alt.length;i++)add(alt[i]&&(alt[i].title||alt[i].name));if(Array.isArray(m.aliases))for(var j=0;j<m.aliases.length;j++)add(m.aliases[j]);return out}
function wantYear(md){var d=s(md&&(md.release_date||md.first_air_date||md.releaseDate||md.firstAirDate));return /^\d{4}/.test(d)?Number(d.slice(0,4)):0}
function headers(ref,extra){var h={"User-Agent":c.userAgent,"Accept":"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.7"};if(ref)h.Referer=ref;if(extra)for(var k in extra)h[k]=extra[k];return h}
async function get(url,ref){try{var r=await g.fetch(url,{headers:headers(ref),redirect:"follow"});var t=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:t||""}}catch(_e){return{ok:false,status:0,url:url,text:""}}}
async function postJson(url,body,ref){try{var r=await g.fetch(url,{method:"POST",headers:headers(ref,{"Content-Type":"application/json","Accept":"application/json,text/plain,*/*","Origin":c.apiOrigin,"X-Requested-With":"XMLHttpRequest"}),body:JSON.stringify(body),redirect:"follow"});var t=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,text:t||""}}catch(_e){return{ok:false,status:0,text:""}}}
function searchRows(html){var raw=s(html),u=raw.replace(/\\+"/g,'"'),out=[],seen={},re=/"kind":"(movie|series|anime)","id":(\d+),"slug":"([^"]+)","title":"([\s\S]*?)","posterPath":"[^"]*","rating":"[^"]*","year":(\d{4}),"anime":(true|false)/g,m;while((m=re.exec(u))!==null&&out.length<40){var kind=htmlDecode(m[1]);if(kind!=="movie"&&kind!=="series"&&kind!=="anime")continue;var slug=htmlDecode(m[3]);if(!slug||seen[kind+":"+slug])continue;seen[kind+":"+slug]=1;out.push({kind:kind,id:m[2],slug:slug,title:htmlDecode(m[4]),year:Number(m[5])||0,anime:m[6]==="true"})}return out}
function pickRow(rows,aliases,year,q){var want={};for(var i=0;i<aliases.length;i++)want[norm(aliases[i])]=1;var best=null,bestScore=-1;for(var r=0;r<rows.length;r++){var row=rows[r];if(!row||!want[norm(row.title)])continue;if(q.mediaType==="movie"){if(row.kind!=="movie")continue;if(year&&row.year&&row.year!==year)continue;return row}if(row.kind==="movie")continue;if(q.mediaType==="anime"&&row.anime)return row;if(q.mediaType==="tv"&&!row.anime)return row;var sc=row.anime?(q.mediaType==="anime"?10:1):(q.mediaType==="tv"?10:1);if(sc>bestScore){best=row;bestScore=sc}}return best}
function parseP2(html){var raw=s(html),m=/window\.P2\s*=\s*(\{[\s\S]*?\})\s*<\/script>/i.exec(raw)||/window\.P2\s*=\s*(\{[\s\S]*?\})/.exec(raw);if(!m)return null;try{var d=JSON.parse(m[1]);return d&&s(d.t)?d:null}catch(_e){return null}}
async function moviez(q){var langs=["fr","vostfr"],out=[],seen={};for(var l=0;l<langs.length&&out.length<c.maxStreams;l++){var lang=langs[l],url=q.episodic?c.apiOrigin+"/serie/"+q.tmdbId+"/"+q.season+"/"+q.episode+"?lang="+lang:c.apiOrigin+"/"+q.tmdbId+"?lang="+lang;var page=await get(url,c.base+"/");if(!page.ok)continue;var p2=parseP2(page.text);if(!p2)continue;var r=await postJson(c.apiOrigin+"/api/v2/stream",{t:s(p2.t)},url);if(!r.ok)continue;var d=null;try{d=JSON.parse(r.text||"")}catch(_e){continue}var hls=s(d&&d.hls);if(!/^https?:\/\//i.test(hls)||seen[hls])continue;seen[hls]=1;out.push({hls:hls,referer:url,language:lang==="fr"?"VF":"VOSTFR"})}return out}
async function resolve(args){var q=req(args);if(!q)return[];var md=await metadata(q);var aliases=titleList(md);if(!aliases.length)return[];var year=q.mediaType==="movie"?wantYear(md):0;var row=null;
 for(var a=0;a<aliases.length&&a<4&&!row;a++){var sr=await get(c.base+"/recherche?q="+encodeURIComponent(aliases[a]),c.base+"/");if(!sr.ok)continue;row=pickRow(searchRows(sr.text),aliases,year,q)}
 if(!row)return[];var streams=await moviez(q);if(!streams.length)return[];var out=[];for(var i=0;i<streams.length&&out.length<c.maxStreams;i++){var ms=streams[i],stream={name:c.name,title:c.name,provider:c.provider,isDirect:true,quality:"HD",language:ms.language,url:ms.hls,headers:{"User-Agent":c.userAgent,"Referer":ms.referer,"Origin":c.apiOrigin,"Accept":"*/*"}};stream.niakvioIdentityAuthority=q.mediaType==="movie"?"provider-source-catalogue-movie-v1":"provider-source-coordinate-v1";stream.niakvioIdentitySourceTitle=row.title;if(q.mediaType==="movie"){stream.niakvioIdentitySourceYear=String(row.year||year);stream.niakvioIdentitySourceCatalogueBound=true;stream.niakvioIdentityMediaType="movie"}else{stream.niakvioIdentityMediaType=q.mediaType;stream.niakvioIdentitySeason=q.season;stream.niakvioIdentityEpisode=q.episode}stream.niakvioPresentationOnly=true;out.push(stream)}return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"fexini",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "provider": "fexini",
        "name": str(cfg.get("name") or "Fexini"),
        "base": str(cfg.get("base") or "https://miaw.tv").rstrip("/"),
        "apiOrigin": str(cfg.get("apiOrigin") or "https://api.moviez.ac").rstrip("/"),
        "userAgent": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "maxStreams": max(1, min(int(cfg.get("maxStreams") or 40), 40)),
    }
    js = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtime": payload,
            "runtimeFamily": "miaw-catalogue-moviez-hls-v1",
            "discovery": "source search exact title/year confirmation",
            "reader": "api.moviez.ac token -> POST /api/v2/stream HLS",
            "identityAuthority": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "terminal": "2xx EXTM3U HLS from MovieZ stream API",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
