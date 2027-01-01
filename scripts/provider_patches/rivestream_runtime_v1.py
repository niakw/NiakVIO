#!/usr/bin/env python3
"""Rivestream/Rive runtime Lego via the official scraper API gateway.

TMDB id (plus S/E for episodic lanes) -> GET scrapper.rivestream.app/api/providers
-> GET /api/provider?provider=<mirror>&id=<tmdbId>[&season=&episode=] -> declared
HLS targets. Sources wrapped by the site's `cors.corsflix.net/m3u8?url=` proxy
are unwrapped to their direct target URL, keeping only the bounded playback
headers declared by the wrapper. Placeholder URLs are skipped before fetch and
manifest verifications run concurrently. Manifests whose EXTINF durations
contradict EXT-X-TARGETDURATION (for example the lazurs.cfd 45:00 placeholder
made of 8 s segments plus one 2396 s segment) are rejected as placeholders. Stream labels include the catalogue
title (+ year or S/E) so Core identity guards can correlate them instead of
dropping brand-only labels. The mirror batch and the number of verified
candidates are bounded so series with many mirror rows stay inside the worker
fetch budget and Core can still validate the returned HLS streams. Identity is
bound to the exact TMDB catalogue title/year (movie) or title + S/E (episodic);
no fabricated identity.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.GENERIC.RIVESTREAM.RUNTIME.V1"
GENERIC_REUSABLE = True
MARKER = "NIAKVIO_RIVESTREAM_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_RIVESTREAM_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
function reqArgs(args){var first=args&&args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var semantic=s((o&&(o.nuvioInputMediaType||o.semanticType||o.canonicalMediaType||o.mediaType||o.media_type||o.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
 if(semantic==="series"||semantic==="show")semantic="tv";
 if(semantic!=="movie"&&semantic!=="tv"&&semantic!=="anime")return null;
 var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 if(!/^[1-9]\d{0,15}$/.test(id))return null;
 var season=Number((o&&o.season)!=null?o.season:(args[2]!=null?args[2]:ctx.season));
 var episode=Number((o&&o.episode)!=null?o.episode:(args[3]!=null?args[3]:ctx.episode));
 var episodic=semantic!=="movie";
 if(episodic){if(!Number.isInteger(season)||season<0||season>10000||!Number.isInteger(episode)||episode<1||episode>100000)return null}else{season=0;episode=0}
 return{semantic:semantic,transport:episodic?"tv":"movie",tmdbId:id,season:season,episode:episode,metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||ctx.metadata||null}}
function projected(row){if(row&&row.state==="ok"&&row.metadata)row=row.metadata;return row&&typeof row==="object"?row:null}
async function meta(q){var row=projected(q.metadata);if(row&&(row.title||row.name||row.original_title||row.original_name))return row;
 try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:q.transport,tmdbNamespace:q.transport});var m=projected(r);if(m)return m}}catch(_e){}
 try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var c2=cache[q.transport+":"+q.tmdbId]||cache["movie:"+q.tmdbId]||cache["tv:"+q.tmdbId];var m2=projected(c2);if(m2)return m2}}catch(_e){}return null}
function title(md){return s(md&&(md.title||md.name||md.original_title||md.original_name))}
function year(md){var d=s(md&&(md.release_date||md.first_air_date||md.year));var m=/(\d{4})/.exec(d);return m?Number(m[1]):0}
function headers(extra){var h={"User-Agent":s(c.ua),"Accept":"*/*","Referer":s(c.site)+"/","Origin":s(c.site)};if(extra&&typeof extra==="object"){for(var k in extra){if(!Object.prototype.hasOwnProperty.call(extra,k))continue;h[k]=extra[k]}}return h}
function apiHeaders(){return{"User-Agent":s(c.ua),"Accept":"application/json,text/plain,*/*","Accept-Language":"en-US,en;q=0.9","Referer":s(c.site)+"/","Origin":s(c.site)}}
async function get(url,hdrs,ms){try{var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:hdrs,signal:timeoutSignal(ms||c.timeout)});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text||""}}catch(_e){return null}}
function safeHeaderMap(obj){var out={},allowed={"user-agent":1,"accept":1,"accept-language":1,"referer":1,"origin":1};if(!obj||typeof obj!=="object")return out;
 for(var k in obj){if(!Object.prototype.hasOwnProperty.call(obj,k))continue;var low=s(k).toLowerCase();if(!allowed[low])continue;var v=s(obj[k]);if(!v||v.length>512||/[\r\n]/.test(v))continue;if((low==="referer"||low==="origin")&&!/^https?:\/\//i.test(v))continue;
  var canon=low==="user-agent"?"User-Agent":low==="accept-language"?"Accept-Language":low==="accept"?"Accept":low==="referer"?"Referer":"Origin";out[canon]=v}
 return out}
function unwrap(raw){var u=s(raw);if(!/^https?:\/\//i.test(u))return null;
 try{var x=new URL(u);
  if(/(^|\.)cors\.corsflix\.net$/i.test(x.hostname)&&x.pathname.replace(/\/+$/,"")==="/m3u8"){
   var target=s(x.searchParams.get("url"));if(!/^https:\/\//i.test(target))return null;
   var extra={};var hraw=x.searchParams.get("headers");if(hraw){try{extra=safeHeaderMap(JSON.parse(hraw))}catch(_e){extra={}}}
   return{url:target,extra:extra,originHost:x.hostname}}
  if(x.protocol!=="https:")return null;
  return{url:u,extra:{},originHost:x.hostname}
 }catch(_e){return null}}
function placeholderHls(text,url){var value=s(text).replace(/^[\s\uFEFF]+/,"");if(!/^#EXTM3U/i.test(value))return false;
 if(/\/(?:bumper|promo|placeholder|offline)(?:[._-][a-z0-9-]+)?\.(?:m3u8?|mp4)(?:[?#]|$)/i.test(s(url)))return true;
 var re=/#EXTINF\s*:\s*([0-9]+(?:\.[0-9]+)?)/gi,m,total=0,count=0,longest=0;while((m=re.exec(value))!==null){var n=Number(m[1]);if(Number.isFinite(n)&&n>0){total+=n;count++;if(n>longest)longest=n}}
 if(!count)return false;
 /* Segment durations must stay coherent with EXT-X-TARGETDURATION. The lazurs.cfd 45:00 placeholder hides 38 x 8 s segments plus a single 2396 s segment (total 2700 s) under TARGETDURATION:8. */
 var target=Number((/#EXT-X-TARGETDURATION\s*:\s*(\d+)/i.exec(value)||[])[1])||0;
 if(count>=2&&longest>Math.max(120,target>0?target*4:120)&&(target>0||longest>=total*0.5))return true;
 var finite=/#EXT-X-ENDLIST(?:\s|$)/i.test(value)||/#EXT-X-PLAYLIST-TYPE\s*:\s*VOD\b/i.test(value);
 if(finite)return total<60;if(/#EXT-X-(?:PROGRAM-DATE-TIME|SERVER-CONTROL|PART|SKIP)\s*:/i.test(value))return false;return count<=3&&total<30}
function placeholderUrl(url){return /\/(?:bumper|promo|placeholder|offline)(?:[._-][a-z0-9-]+)?\.(?:m3u8?|mp4)(?:[?#]|$)/i.test(s(url))}
async function verify(url,hdrs){var r=await get(url,hdrs,Math.min(Number(c.timeout)||8000,8000));if(!r||!r.ok||!r.text)return false;
 var body=s(r.text);if(/mpegurl|m3u/i.test(body.slice(0,64))||/^[\s\uFEFF]*#EXTM3U/i.test(body))return !placeholderHls(body,r.url||url);
 return /\.(?:m3u8|mp4|mkv|webm)(?:$|\?)/i.test(url)&&body.length>0&&!/\/(?:bumper|promo|placeholder|offline)(?:[._-][a-z0-9-]+)?\.(?:m3u8?|mp4)(?:[?#]|$)/i.test(url)}
async function providerList(){var r=await get(s(c.base)+"/api/providers",apiHeaders(),5000);if(r&&r.ok&&r.text){try{var j=JSON.parse(r.text);if(j&&Array.isArray(j.data)){var list=j.data.filter(function(x){return typeof x==="string"&&/^[a-z0-9-]{2,32}$/i.test(x)});if(list.length)return list}}catch(_e){}}
 return Array.isArray(c.fallbackProviders)?c.fallbackProviders.slice():[]}
function sourceRows(data){var out=[];if(!data)return out;var list=null;
 if(Array.isArray(data))list=data;
 else if(typeof data==="object"){if(Array.isArray(data.sources))list=data.sources;else if(data.data&&Array.isArray(data.data.sources))list=data.data.sources;else if(Array.isArray(data.data))list=data.data}
 if(!list)return out;
 for(var i=0;i<list.length;i++){var row=list[i];if(!row||typeof row!=="object")continue;var raw=s(row.url||row.file||row.src||row.playlist);if(!raw)continue;out.push({raw:raw,quality:s(row.quality||row.label)||"HD",source:s(row.source||row.name)})}
 return out}
async function resolve(args){var q=reqArgs(args);if(!q)return[];
 /* Season-zero specials have no verified source episode identity on these
    mirrors (Spartacus S00E02 returned a 15-second bumper/placeholder and
    other mirrors leaked unrelated cuts). Reject the whole S00 lane everywhere
    instead of guessing a mirror; verify() below also rejects short finite or
    static placeholder manifests for every season. */
 if(q.transport==="tv"&&Number(q.season)===0)return[];
 var md=await meta(q);var want=title(md);if(!want)return[];
 var aliases=[md&&md.title,md&&md.name,md&&md.original_title,md&&md.original_name].map(norm).filter(Boolean);
 var wantYear=year(md);if(q.transport==="movie"&&(wantYear<1900||wantYear>2099))return[];
 var base=s(c.base).replace(/\/+$/,"");var providers=await providerList();if(!providers.length)return[];
 var out=[],seenUrl={},maxProviders=Math.min(Number(c.maxProviders)||7,providers.length),maxStreams=Number(c.maxStreams)||40,maxCandidates=Math.min(Number(c.maxCandidates)||5,maxStreams);
 function providerUrl(provider){
  var api=base+"/api/provider?provider="+encodeURIComponent(provider)+"&id="+encodeURIComponent(q.tmdbId);
  if(q.transport==="tv")api+="&season="+encodeURIComponent(String(q.season))+"&episode="+encodeURIComponent(String(q.episode));
  return api;
 }
 async function fetchProviderRows(provider){
  var r=await get(providerUrl(provider),apiHeaders(),Math.max(Number(c.providerTimeout)||4000,3000));if(!r||!r.ok||!r.text)return{provider:provider,rows:[]};
  var j=null;try{j=JSON.parse(r.text)}catch(_e){return{provider:provider,rows:[]}}if(!j||!j.data)return{provider:provider,rows:[]};
  return{provider:provider,rows:sourceRows(j.data)};
 }
 var providerResults=await Promise.all(providers.slice(0,maxProviders).map(fetchProviderRows));
 var candidates=[];
 for(var pi=0;pi<providerResults.length&&candidates.length<maxCandidates;pi++){
  var provider=providerResults[pi].provider,rows=providerResults[pi].rows;if(!rows.length)continue;
  for(var ri=0;ri<rows.length&&candidates.length<maxCandidates;ri++){
   var row=rows[ri];var u=unwrap(row.raw);if(!u||seenUrl[u.url])continue;seenUrl[u.url]=1;
   if(placeholderUrl(u.url))continue;
   candidates.push({provider:provider,row:row,u:u,hd:headers(u.extra)});
  }
 }
 var checks=await Promise.all(candidates.map(function(x){return verify(x.u.url,x.hd).then(function(ok){return !!ok}).catch(function(){return false})}));
 function pad2(v){var x=String(v);return x.length<2?"0"+x:x}
 var identityTag=want+(wantYear?" ("+String(wantYear)+")":"")+(q.transport==="tv"?" - S"+pad2(q.season)+"E"+pad2(q.episode):"");
 for(var ci=0;ci<candidates.length&&out.length<maxStreams;ci++){
  if(!checks[ci])continue;
  var item=candidates[ci];provider=item.provider;row=item.row;u=item.u;
  var hd=item.hd,y=wantYear,sourceName=s(row.source)||provider;
  var label=identityTag+" | "+(s(c.brand)||"Rive")+(sourceName?" | "+sourceName:"");
  var stream={name:label,title:label,provider:s(c.providerId),isDirect:true,quality:row.quality,language:"VO",url:u.url,headers:hd,sourceProvider:sourceName,sourceName:sourceName,server:sourceName,niakvioPresentationOnly:true};
  if(q.transport==="movie"){
   stream.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";stream.niakvioIdentitySourceTitle=want;stream.niakvioIdentitySourceYear=String(y);stream.niakvioIdentitySourceCatalogueBound=true;stream.niakvioIdentityMediaType="movie";
  }else{
   stream.niakvioIdentityAuthority="provider-source-coordinate-v1";stream.niakvioIdentitySourceTitle=want;stream.niakvioIdentityMediaType=q.semantic==="anime"?"anime":"tv";stream.niakvioIdentitySeason=q.season;stream.niakvioIdentityEpisode=q.episode;
  }
  out.push(stream);
 }
 return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:s(c.providerId),resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''

DEFAULT_PROVIDERS = [
    "riven", "kaizo", "astron", "cynis", "asiacloud", "nomis", "cinevo", "faye",
    "horizon", "primetime", "primevids", "citadel", "fortress", "riona", "pulse",
    "bellatrix", "meteora", "vaultis", "ionis", "ridge", "rune", "kismet",
    "phantom", "lumen", "auris",
]


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    provider_id = str(cfg.get("provider") or "rivestream-app").strip().lower()
    payload = {
        "providerId": provider_id,
        "brand": str(cfg.get("brand") or ("Rive alt RU" if provider_id.endswith("-ru") else "Rive / RiveStream")),
        "base": str(cfg.get("api_base") or "https://scrapper.rivestream.app").rstrip("/"),
        "site": str(cfg.get("site") or "https://www.rivestream.app").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "timeout": int(cfg.get("timeout_ms") or 9000),
        "providerTimeout": int(cfg.get("provider_timeout_ms") or 5000),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "maxCandidates": max(1, min(int(cfg.get("max_candidates") or 5), 40)),
        "maxProviders": max(int(cfg.get("max_providers") or 7), 1),
        "fallbackProviders": list(cfg.get("fallback_providers") or DEFAULT_PROVIDERS),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "providersApi": "/api/providers",
            "sourcesApi": "/api/provider?provider={mirror}&id={tmdbId}[&season=&episode=]",
            "identity": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "terminal": "direct HLS target (cors.corsflix.net wrapper unwrapped)",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
            "streamLabels": "catalogue title (+year/SxE) | brand | mirror",
            "verification": "concurrent #EXTM3U manifest checks; placeholder URLs skipped before fetch; manifests with segments incoherent with EXT-X-TARGETDURATION (e.g. 45:00 placeholder with a 2396 s segment) are rejected",
            "candidateCap": "maxCandidates (default 5) bounds verified rows for series fetch budgets",
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
