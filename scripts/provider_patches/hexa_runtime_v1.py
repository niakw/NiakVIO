#!/usr/bin/env python3
"""Hexa runtime fallback through the vidsrc.pm -> vidprime.top player API.

The hexa.su API (theemoviedb.hexa.su) and its declared flixer.gd mirror return
no source for TMDB 61223 S01E01 across every NATO server, even with a valid
Cap.js token. The vidsrc.pm embed route currently redirects to vidprime.top,
whose public /api/vidora player endpoint returns the provider source title and
a playable HLS URL for this episode. This patch follows that public redirect,
validates the returned TMDB identity/title/season/episode, unwraps the provider
proxy URL to the direct provider CDN URL, and confirms the HLS master playlist.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.HEXA.RUNTIME.V1"
MARKER = "NIAKVIO_HEXA_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_HEXA_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){
"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&[^;]+;/g," ").replace(/[^a-z0-9]+/g," ").trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<(v||[]).length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
function request(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var rawId=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
if(!/^\d{1,12}$/.test(rawId)||/^0+$/.test(rawId))return null;
var media=s((obj&&(obj.nuvioInputMediaType||obj.mediaType||obj.media_type||obj.canonicalMediaType||obj.semanticType||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.mediaType||ctx.type||"").toLowerCase();
if(media==="series"||media==="show")media="tv";
if(!/^(anime|tv|movie)$/.test(media))return null;
var season=Number(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season));
var episode=Number(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode));
if(media!=="movie"){if(!Number.isInteger(season)||season<0||season>100||!Number.isInteger(episode)||episode<1||episode>5000)return null}else{season=0;episode=0}
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||{};
var aliases=uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title]).filter(function(x){return norm(x).length>=2});
return{tmdbId:rawId,media:media,season:season,episode:episode,aliases:aliases,metadata:md}}
async function metadataFill(q){if(q.aliases.length)return;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:q.media==="movie"?"movie":"tv",tmdbNamespace:q.media==="movie"?"movie":"tv",season:q.season,episode:q.episode});var m=r&&(r.metadata||r);if(m&&typeof m==="object")q.aliases=uniq([m.title,m.name,m.original_title,m.original_name]).filter(function(x){return norm(x).length>=2})}}catch(_e){}}
function exactAlias(title,aliases){var n=norm(title);if(!n)return false;for(var i=0;i<aliases.length;i++){if(norm(aliases[i])===n)return true}return false}
async function get(url,headers,asJson){try{var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers,signal:timeoutSignal(c.timeout)});if(!r||!r.ok)return null;if(asJson){var text=await r.text();try{return{json:JSON.parse(text),url:s(r.url)||url}}catch(_e){return null}}return{url:s(r.url)||url,status:Number(r.status)||0}}catch(_e){return null}}
function decodeB64(v){try{return atob(v)}catch(_e){}try{return Buffer.from(v,"base64").toString("utf8")}catch(_e){}return""}
function unwrapSource(raw){var u;try{u=new URL(raw)}catch(_e){return null}if(!/^https?:/i.test(u.protocol))return null;if(/(^|\.)lostareyou\.lol$/i.test(u.hostname)&&u.pathname.replace(/\/+$/,"")==="/proxy"){var target=s(u.searchParams.get("url"));if(!/^https:\/\//i.test(target))return null;var hd={"User-Agent":c.ua,"Accept":"*/*"};var data=s(u.searchParams.get("data"));if(data){var decoded=decodeB64(data);var parts=decoded.split("|");for(var i=0;i<parts.length;i++){var p=parts[i],eq=p.indexOf("=");if(eq<=0)continue;var k=p.slice(0,eq).trim().toLowerCase(),v=p.slice(eq+1).trim();if(!v||v.length>512||/[\r\n]/.test(v))continue;if(k==="origin")hd.Origin=v;else if(k==="referer")hd.Referer=v}}return{url:target,headers:hd}}return{url:s(raw),headers:{"User-Agent":c.ua}}}
function qualityFrom(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(s(text)))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
async function resolveSource(q){
var path=q.media==="movie"?"/api/vidora/v1/movie/"+encodeURIComponent(q.tmdbId):"/api/vidora/v1/tv/"+encodeURIComponent(q.tmdbId)+"/"+encodeURIComponent(String(q.season))+"/"+encodeURIComponent(String(q.episode));
var sources=["w7dn","x9pv","vjej","h5kq","b4tz"];
var origin="https://vidprime.top";
var entry=q.media==="movie"?("https://vidsrc.pm/embed/movie/"+encodeURIComponent(q.tmdbId)):("https://vidsrc.pm/embed/tv/"+encodeURIComponent(q.tmdbId)+"/"+encodeURIComponent(String(q.season))+"/"+encodeURIComponent(String(q.episode)));
var pre=await get(entry,{"User-Agent":c.ua,"Accept":"text/html,*/*"},false);
if(pre&&pre.url){try{var pu=new URL(pre.url);if(/^https?:/i.test(pu.protocol))origin=pu.origin}catch(_e){}}
var pageRef=origin+(q.media==="movie"?("/movie/"+encodeURIComponent(q.tmdbId)):("/tv/"+encodeURIComponent(q.tmdbId)+"/"+encodeURIComponent(String(q.season))+"/"+encodeURIComponent(String(q.episode))));
for(var i=0;i<sources.length;i++){
 var api=origin+path+"?source="+encodeURIComponent(sources[i]);
 var res=await get(api,{"User-Agent":c.ua,"Accept":"application/json,text/plain,*/*","Referer":pageRef,"x-player-key":c.playerKey},true);
 var j=res&&res.json;if(!j||j.result!==true)continue;
 if(s(j.tmdb_id)!==q.tmdbId)continue;
 var title=s(j.title);if(!title||!exactAlias(title,q.aliases))continue;
 if(q.media!=="movie"&&(s(j.type)!=="tv"||Number(j.season)!==q.season||Number(j.episode)!==q.episode))continue;
 if(q.media==="movie"&&s(j.type)!=="movie")continue;
 var list=Array.isArray(j.sources)?j.sources:[];
 for(var k=0;k<list.length;k++){
  var raw=s(list[k]&&list[k].url);if(!raw)continue;
  var un=unwrapSource(raw);if(!un)continue;
  var probe=await g.fetch(un.url,{method:"GET",redirect:"follow",headers:Object.assign({},un.headers,{Accept:"application/vnd.apple.mpegurl,*/*"}),signal:timeoutSignal(c.timeout)});
  if(!probe||!probe.ok)continue;var text=await probe.text();
  if(!/^\s*#EXTM3U/i.test(text)||!/#EXT-X-STREAM-INF\s*:/i.test(text))continue;
  var quality=qualityFrom(text);
  var out={name:(c.brand||"Hexa")+" - "+quality,title:(c.brand||"Hexa")+" - "+quality,provider:"hexa",isDirect:true,quality:quality,language:"VO",url:un.url,headers:un.headers,niakvioPresentationOnly:true};
  if(q.media==="movie"){out.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";out.niakvioIdentitySourceTitle=title;out.niakvioIdentitySourceYear=s(j.year||q.year||"");out.niakvioIdentitySourceCatalogueBound=true;out.niakvioIdentityMediaType="movie"}
  else{out.niakvioIdentityAuthority="provider-source-coordinate-v1";out.niakvioIdentitySourceTitle=title;out.niakvioIdentityMediaType=q.media==="anime"?"anime":"tv";out.niakvioIdentitySeason=q.season;out.niakvioIdentityEpisode=q.episode}
  return[out]
 }
}
return[]}
async function resolve(args){var q=request(args);if(!q)return[];await metadataFill(q);if(!q.aliases.length)return[];try{return await resolveSource(q)}catch(_e){return[]}}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"hexa",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "brand": str(cfg.get("brand") or "Hexa"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "playerKey": str(cfg.get("player_key") or "f3b72e73c80c9a996574379798703796a1936efa3516a7105cb0e43048b46b5a"),
        "timeout": int(cfg.get("timeout_ms") or 15000),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": {"brand": payload["brand"], "entry": "https://vidsrc.pm/embed", "playerKey": payload["playerKey"]},
            "source": "vidsrc.pm redirect -> vidprime.top /api/vidora public player endpoint",
            "identityAuthority": "provider-source-coordinate-v1",
            "terminal": "2xx EXTM3U master from direct provider CDN",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
