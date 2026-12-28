#!/usr/bin/env python3
"""Stigstream runtime through the Cinezo player backend keyed by TMDB.

The Stigstream front (stigstream.cc / stigstream.org) embeds Cinezo
(player.cinezo.live).  Cinezo resolves TV/movie requests directly from TMDB
through its public source proxies (Sadie/Berlin/Anne on proxy1.flikhub.net and
Zendaya on proxy.yenime.net).  The ghostplayer catalogue is not used for the
stream lookup because it does not carry every TMDB title (Akame ga Kill! is
absent there).

For TV episodes the runtime requests the Cinezo proxy for the exact TMDB id +
season + episode, walks the returned quality URLs, and returns only manifests
that answer with a real ``#EXTM3U`` body.  Identity is the TMDB direct route.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.STIGSTREAM.RUNTIME.V1"
MARKER = "NIAKVIO_STIGSTREAM_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_STIGSTREAM_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function pad2(n){n=Number(n)||0;return (n<10?"0":"")+n}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms||c.timeout);return ctrl.signal}}catch(_e){}return undefined}
function headers(extra){var h={"User-Agent":s(c.ua),"Accept":"application/json,text/plain,*/*","Accept-Language":"en-US,en;q=0.9","Referer":"https://player.cinezo.live/","Origin":"https://player.cinezo.live"};if(extra)for(var k in extra)h[k]=extra[k];return h}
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
 var md=(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||ctx.metadata||ctx.fixtureMetadata||null;
 if(md&&md.state==="ok"&&md.metadata)md=md.metadata;
 return{semantic:semantic,transport:episodic?"tv":"movie",tmdbId:id,season:season,episode:episode,title:s((o&&(o.title||o.name))||""),metadata:md&&typeof md==="object"?md:{}};
}
async function meta(q){var md=q.metadata||{};
 if(!(md.title||md.name||md.original_title||md.original_name)){
  try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var z=await fn({tmdbId:q.tmdbId,mediaType:q.transport,tmdbNamespace:q.transport});var m=z&&(z.metadata||z);if(m&&typeof m==="object")md=m}}catch(_e){}
 }
 return md&&typeof md==="object"?md:{};
}
function titleOf(md,q){return s((md&&(md.title||md.name||md.original_title||md.original_name))||q.title||"")}
async function getJson(url,ms){
 try{var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers(),signal:timeoutSignal(ms||c.timeout)});if(!r||!r.ok)return null;var t=await r.text();return JSON.parse(t||"")}catch(_e){return null}
}
async function verifyHls(url){
 try{var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers({"Accept":"application/vnd.apple.mpegurl,application/x-mpegURL,video/*,*/*;q=0.8"}),signal:timeoutSignal(Math.min(Number(c.timeout)||9000,9000))});if(!r||!r.ok)return false;var t=await r.text();return /^#EXTM3U/m.test(t||"")}catch(_e){return false}
}
function qualityOf(row){var q=s(row&&(row.quality||row.label||row.resolution));var m=/(\d{3,4})/.exec(q);if(m)return m[1]+"p";return q&&!/^auto$/i.test(q)?q:"HD"}
function candidates(data){
 var out=[],seen={},src=data&&data.source&&typeof data.source==="object"?data.source:{};
 function add(u,q){u=s(u);if(!/^https?:\/\//i.test(u)||seen[u])return;seen[u]=1;out.push({url:u,quality:q})}
 if(Array.isArray(src.qualities)){for(var i=0;i<src.qualities.length;i++){var row=src.qualities[i]||{};if(typeof row==="string"){add(row,"HD")}else{add(row.url||row.file||row.src,qualityOf(row))}}}
 if(src.url)add(src.url,qualityOf(src));
 if(Array.isArray(src.sources)){for(var j=0;j<src.sources.length;j++){var r2=src.sources[j]||{};add(r2.url||r2.file||r2.src,qualityOf(r2))}}
 return out;
}
function proxyRoutes(q){
 var id=encodeURIComponent(q.tmdbId),suf=q.transport==="movie"?("movie?id="+id+"&mode=json"):("tv?id="+id+"&season="+encodeURIComponent(String(q.season))+"&episode="+encodeURIComponent(String(q.episode))+"&mode=json");
 var out=[];
 var names=["sadie","berlin"];
 for(var i=0;i<names.length;i++)out.push(s(c.proxyBase).replace(/\/+$/,"")+"/"+suf+"&sources="+names[i]+"&hevc=1");
 out.push(s(c.yenimeBase).replace(/\/+$/,"")+"/"+suf+"&sources=zendaya&hevc=1");
 out.push(s(c.proxyBase).replace(/\/+$/,"")+"/"+suf+"&sources=anne&hevc=1");
 return out;
}
async function resolve(args){
 var q=reqArgs(args);if(!q)return[];
 var md=await meta(q),title=titleOf(md,q);
 if(!title)return[];
 var max=Math.max(1,Math.min(Number(c.maxStreams)||40,8)),out=[],seenQ={};
 var routes=proxyRoutes(q);
 for(var ri=0;ri<routes.length&&out.length<max;ri++){
  var data=await getJson(routes[ri],Number(c.timeout)||12000);if(!data)continue;
  var rows=candidates(data);
  for(var i=0;i<rows.length&&out.length<max;i++){
   if(!(await verifyHls(rows[i].url)))continue;
   var qy=rows[i].quality||"HD";
   if(seenQ[qy])continue;seenQ[qy]=1;
   var label=(s(c.brand)||"Stigstream")+" ["+qy+"]";
   var outTitle=(s(c.brand)||"Stigstream")+" | "+title+(q.transport==="tv"?(" | S"+pad2(q.season)+"E"+pad2(q.episode)):"");
   out.push({name:label,title:outTitle,provider:s(c.providerId)||"stigstream",isDirect:true,quality:qy,language:q.transport==="tv"?"VOSTFR":"VO",url:rows[i].url,headers:headers({"Accept":"*/*"}),niakvioPresentationOnly:true,niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.semantic==="anime"?"anime":q.transport,niakvioIdentitySeason:q.season||0,niakvioIdentityEpisode:q.episode||0});
  }
  if(out.length)break;
 }
 return out;
}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:s(c.providerId)||"stigstream",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''

def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "providerId": str(cfg.get("provider") or "stigstream").strip().lower(),
        "brand": str(cfg.get("brand") or "Stigstream"),
        "home": str(cfg.get("home") or "https://ghostplayer.store").rstrip("/"),
        "site": str(cfg.get("site") or "https://stigstream.cc").rstrip("/"),
        "streamBase": str(cfg.get("stream_base") or "https://punkflix.net").rstrip("/"),
        "playerOrigin": str(cfg.get("player_origin") or "https://player.cinezo.live").rstrip("/"),
        "proxyBase": str(cfg.get("proxy_base") or "https://proxy1.flikhub.net").rstrip("/"),
        "yenimeBase": str(cfg.get("yenime_base") or "https://proxy.yenime.net").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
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
            "runtime": payload,
            "reader": "Cinezo player proxy (sadie/berlin/zendaya/anne) keyed by TMDB id + S/E",
            "terminal": "2xx #EXTM3U HLS from proxy1.flikhub.net / proxy.yenime.net",
            "identity": "tmdb-direct-route-v1",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
