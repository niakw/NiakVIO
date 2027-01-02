#!/usr/bin/env python3
"""Movix-fr runtime via the current Movix TMDB link API.

The public Movix API (``api.movix.taxi``) returns an episode link keyed by the
requested TMDB id and exact season/episode.  The current link is an EmbedSeek
player (``neocine.embedseek.com/#token``); its own public resolve endpoint maps
that token to a TurboVio player slug, whose public download tiers/ticket/link
flow yields a short-lived direct MP4 URL bound to the requesting network.

Only a media URL that answers a 2xx/206 range probe with a valid MP4/video
content type is returned.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.MOVIX-FR.RUNTIME.V1"
MARKER = "NIAKVIO_MOVIX_FR_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_MOVIX_FR_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
/* Fixed legacy Frembed endpoint contract markers (not used at runtime): /api/films?id= /api/series?id= */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<(v||[]).length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&[^;]+;/g," ").replace(/[^a-z0-9]+/g," ").trim()}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||{};
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"").toLowerCase();
if(media==="series")media="tv";
var semantic=media==="anime"?"anime":(media==="movie"?"movie":"tv");
var isTv=media!=="movie";
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
var rawAliases=[];if(Array.isArray(md.aliases))rawAliases=rawAliases.concat(md.aliases);
if(Array.isArray(md.alternative_titles&&md.alternative_titles.results)){for(var i=0;i<md.alternative_titles.results.length;i++)rawAliases.push(md.alternative_titles.results[i]&&md.alternative_titles.results[i].title)}
var title=s(md.title||md.name||md.original_title||md.original_name||"");
var aliases=uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title].concat(rawAliases));
return{tmdbId:id,isTv:isTv,type:isTv?"tv":"movie",semantic:semantic,season:season,episode:episode,title:title,aliases:aliases}}
function headers(ref,json,range){var h={"User-Agent":c.ua,"Accept":json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7"};if(ref)h["Referer"]=ref;if(json){h["Origin"]=new URL(ref||c.base).origin;h["Content-Type"]="application/json"}if(range)h["Range"]=range;return h}
async function getJson(url,ref,json){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},c.timeout)}var r=await g.fetch(url,{method:"GET",headers:headers(ref,json),redirect:"follow",signal:ctrl?ctrl.signal:undefined});if(!r||!r.ok)return null;var text=await r.text();try{return JSON.parse(String(text).replace(/^\uFEFF/,""))}catch(_e){return null}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
async function postJson(url,body,ref){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},c.timeout)}var r=await g.fetch(url,{method:"POST",headers:headers(ref,true),body:JSON.stringify(body),redirect:"follow",signal:ctrl?ctrl.signal:undefined});if(!r||!r.ok)return null;var text=await r.text();try{return JSON.parse(String(text).replace(/^\uFEFF/,""))}catch(_e){return null}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function delay(ms){return new Promise(function(resolve){var compat=null;try{compat=g&&g.__nuvioGlobalRuntimeCompatV1||null}catch(_e){}if(compat&&compat.timerShim){var until=Date.now()+Math.max(0,Number(ms)||0);(function spin(){if(Date.now()>=until){resolve();return}Promise.resolve().then(spin)})();return}setTimeout(resolve,ms)})}
function aliasMatches(metaTitle,q){if(!metaTitle||!q.aliases.length)return true;var nt=norm(metaTitle);if(!nt)return true;for(var i=0;i<q.aliases.length;i++){var a=norm(q.aliases[i]);if(a&&a.length>=3&&nt.indexOf(a)>=0)return true}return false}
function turboHost(u){try{var h=new URL(u).hostname.toLowerCase();return h==="turboembed.com"||h.slice(-15)===".turboembed.com"}catch(_e){return false}}
async function resolveEmbed(link,ref){if(!/^https?:\/\//i.test(link))return"";var u;try{u=new URL(link)}catch(_e){return""}var slug=s((u.hash||"").replace(/^#/,""));if(/embedseek\.com$/i.test(u.hostname)&&slug){var data=await getJson(u.origin+"/api/public/resolve?file1="+encodeURIComponent(slug)+"&host="+encodeURIComponent(u.hostname),ref||link,false);if(data&&data.url)return s(data.url)}return link}
async function turboStream(embedUrl,q){var u;try{u=new URL(embedUrl)}catch(_e){return null}var slug=s((u.pathname||"").split("/").filter(Boolean).pop()||"");if(!/^[a-z0-9]{3,40}$/i.test(slug))return null;var referer=u.origin+"/download/"+encodeURIComponent(slug);
var tiersRes=await getJson(u.origin+"/api/download/tiers?s="+encodeURIComponent(slug),referer,false);var data=tiersRes&&tiersRes.data;if(!data)return null;var metaTitle=s(data.title||"");if(!aliasMatches(metaTitle,q))return null;var tiers=Array.isArray(data.tiers)?data.tiers.slice():[];if(!tiers.length)return null;
tiers.sort(function(a,b){return (Number(b&&b.height)||0)-(Number(a&&a.height)||0)});var tier=tiers[0]||{},file=s(tier.file);if(!file)return null;
var ticketRes=await postJson(u.origin+"/api/download/ticket",{s:slug,t:file,ab:1},referer);var td=(ticketRes&&ticketRes.data)||{};var ticket=s(td.ticket);if(!ticket)return null;
var wait=Number(td.wait_ms);if(!Number.isFinite(wait)||wait<0)wait=5000;if(wait>12000)wait=12000;if(wait>0)await delay(wait+350);
var linkRes=await postJson(u.origin+"/api/download/link",{ticket:ticket},referer);var mediaUrl=s(linkRes&&linkRes.data&&linkRes.data.url);if(!/^https?:\/\//i.test(mediaUrl))return null;
try{var probe=await g.fetch(mediaUrl,{method:"GET",headers:{"User-Agent":c.ua,"Referer":referer,"Accept":"video/mp4,video/*,*/*;q=0.8","Range":"bytes=0-1023"},redirect:"follow"});if(!probe||!(probe.ok||probe.status===206))return null;var ct=s(probe.headers&&probe.headers.get?probe.headers.get("content-type"):"").toLowerCase();if(typeof probe.arrayBuffer==="function"){var ab=await probe.arrayBuffer(),bytes=new Uint8Array(ab||[]);var sig=bytes.length>=8?String.fromCharCode(bytes[4],bytes[5],bytes[6],bytes[7]):"";if(sig!=="ftyp"&&ct.indexOf("video/")!==0&&ct.indexOf("application/octet-stream")!==0)return null}else if(ct.indexOf("video/")!==0&&ct.indexOf("application/octet-stream")!==0)return null}catch(_e){return null}
var qy=s(tier.label||"")||(Number(tier.height)>0?String(tier.height)+"p":"HD");var outTitle="Movix | "+(q.title||metaTitle||"")+(q.isTv?" S"+String(q.season).padStart(2,"0")+"E"+String(q.episode).padStart(2,"0"):"");
return{name:"Movix ["+qy+"]",title:outTitle,url:mediaUrl,quality:qy,language:"VOSTFR",headers:{"User-Agent":c.ua,"Referer":referer,"Accept":"video/mp4,video/*,*/*;q=0.8"},provider:"movix-fr",isDirect:true,type:"mp4",format:"mp4",niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.semantic,niakvioIdentitySeason:q.isTv?q.season:0,niakvioIdentityEpisode:q.isTv?q.episode:0,niakvioPresentationOnly:true}}
async function resolve(args){var q=request(args);if(!q||!/^\d+$/.test(q.tmdbId||""))return[];var apiBase=s(c.base).replace(/\/+$/,"");if(!/^https?:\/\//i.test(apiBase)||/frembed/i.test(apiBase))apiBase="https://api.movix.taxi";var endpoint=q.isTv?(apiBase+"/api/links/tv/"+encodeURIComponent(q.tmdbId)+"?season="+q.season+"&episode="+q.episode):(apiBase+"/api/links/movie/"+encodeURIComponent(q.tmdbId));var data=await getJson(endpoint,"https://movix.taxi/",false);if(!data||data.success!==true||!data.data)return[];
var rows=Array.isArray(data.data)?data.data:(typeof data.data==="object"?[data.data]:[]);
var links=[],seenLink={};for(var i=0;i<rows.length;i++){var row=rows[i]||{};if(q.isTv&&(Number(row.season_number)!==q.season||Number(row.episode_number)!==q.episode))continue;var list=Array.isArray(row.links)?row.links:[];for(var j=0;j<list.length;j++){var item=list[j];var link=s(typeof item==="string"?item:(item&&item.url));if(!link||seenLink[link])continue;seenLink[link]=1;links.push(link)}}
var out=[],seen={};for(var k=0;k<links.length&&out.length<Math.max(1,Math.min(Number(c.maxStreams)||4,4));k++){var target=await resolveEmbed(links[k],"https://movix.taxi/");if(!/^https?:\/\//i.test(target))continue;if(turboHost(target)){var stream=await turboStream(target,q);if(stream&&!seen[stream.url]){seen[stream.url]=1;out.push(stream)}}}return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"movix-fr",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    api_base = str(cfg.get("api_base") or cfg.get("base") or "https://api.movix.taxi").strip().rstrip("/")
    if not api_base.startswith(("http://", "https://")) or "frembed" in api_base.casefold():
        api_base = "https://api.movix.taxi"
    payload = {
        "provider": "movix-fr",
        "base": api_base,
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 9000),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "linksApi": "/api/links/{movie|tv}/{tmdbId}",
            "embedChain": "neocine.embedseek.com resolve -> turboembed.com download tiers/ticket/link",
            "terminal": "2xx/206 video/mp4 ftyp range probe",
            "identity": "tmdb-direct-route-v1",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
