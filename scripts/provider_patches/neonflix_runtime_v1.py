#!/usr/bin/env python3
"""Neonflix runtime Lego (Cinezo player -> Punkflix / Flikhub HLS).

Neonflix watch pages embed ``player.cinezo.live/embed/{movie|tv}/...``.  The
Cinezo player fetches a plain JSON record from Punkflix keyed by TMDB id:

* ``https://punkflix.net/movie/{tmdb}.json``
* ``https://punkflix.net/tv/{tmdb}/{season}/{episode}.json``

The JSON contains a signed HLS manifest (``stream.hls`` / ``stream.original``).
A Flikhub JSON endpoint is kept as fallback.  Only a 2xx manifest whose body
starts with ``#EXTM3U`` is returned.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.NEONFLIX.RUNTIME.V1"
MARKER = "NIAKVIO_NEONFLIX_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_NEONFLIX_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||{};
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"").toLowerCase();
if(media==="series")media="tv";
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
var isTv=/tv|serie|series|anime|show/.test(media)||(obj&&obj.season!=null)||(typeof args[2]==="number"&&args[2]>=0&&media!=="movie");
var aliases=uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title]);
var title=s(md.title||md.name||md.original_title||md.original_name||(obj&&(obj.title||obj.name))||ctx.title||"");
var identityMediaType=media==="anime"?"anime":(isTv?"tv":"movie");return{tmdbId:id,isTv:isTv,identityMediaType:identityMediaType,season:season,episode:episode,aliases:aliases,title:title}}
async function fillTitle(q){if(q.title)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var key=(q.isTv?"tv:":"movie:")+q.tmdbId,row=cache[key];if(row&&typeof row.then==="function")row=await row;var md=row&&(row.metadata||row);if(md&&typeof md==="object"){q.title=s(md.title||md.name||md.original_title||md.original_name);if(q.title)return}}}catch(_e){}
try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.isTv?"tv":"movie",tmdbNamespace:q.isTv?"tv":"movie",season:q.season,episode:q.episode});var md2=res&&(res.metadata||res);if(md2&&typeof md2==="object")q.title=s(md2.title||md2.name||md2.original_title||md2.original_name)}}catch(_e){}}
function headers(ref){return{"User-Agent":c.userAgent,"Accept":"application/json,text/plain,*/*","Accept-Language":"en-US,en;q=0.9","Referer":ref||c.referer,"Origin":c.origin}}
async function fetchText(url,ref,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers(ref),signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:r.status,text:text,url:r.url||url}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
function collectM3u8(value,out,depth){if(depth>6||value==null)return;if(typeof value==="string"){if(/^https?:\/\//i.test(value)){var parts=value.split(/\s+/);for(var i=0;i<parts.length;i++){if(parts[i].indexOf(".m3u8")>=0)out.push(parts[i])}}return}
if(Array.isArray(value)){for(var j=0;j<value.length;j++)collectM3u8(value[j],out,depth+1);return}
if(typeof value==="object"){for(var k in value)if(Object.prototype.hasOwnProperty.call(value,k))collectM3u8(value[k],out,depth+1)}}
function qualityFromResolution(data){try{var m=/^(\d+)x(\d+)$/i.exec(s(data&&data.quality&&data.quality.resolution));if(!m)return"";var h=Number(m[2]);if(h>=4000)return"4320p";if(h>=2000)return"2160p";if(h>=1350)return"1440p";if(h>=900)return"1080p";if(h>=650)return"720p";if(h>=550)return"576p";if(h>=450)return"480p";if(h>=300)return"360p";return""}catch(_e){return""}}
async function probeDirect(url,ref){try{var u=new URL(url,c.playerOrigin).toString();if(!/^https?:\/\//i.test(u))return null;var ctrl=null,tid=null;if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},Math.min(Number(c.timeout)||9000,6000))}
var r=await g.fetch(u,{method:"GET",redirect:"follow",headers:{"User-Agent":c.userAgent,"Accept":"video/*,*/*","Range":"bytes=0-1023","Referer":ref||c.playerOrigin+"/","Origin":c.origin},signal:ctrl?ctrl.signal:undefined});if(!r||!r.ok)return null;var ct=s(r.headers&&r.headers.get&&r.headers.get("content-type")).toLowerCase();var ebml=false;try{if(typeof r.arrayBuffer==="function"){var ab=await r.arrayBuffer(),raw=new Uint8Array(ab);ebml=raw.length>=4&&raw[0]===0x1a&&raw[1]===0x45&&raw[2]===0xdf&&raw[3]===0xa3}else if(typeof r.text==="function"){var tx=await r.text()||"";ebml=tx.length>=4&&tx.charCodeAt(0)===0x1a&&tx.charCodeAt(1)===0x45&&tx.charCodeAt(2)===0xdf&&tx.charCodeAt(3)===0xa3}}catch(_e){}
if(!/^video\//.test(ct)&&!ebml)return null;var type=ct.indexOf("matroska")>=0||ebml?"mkv":(ct.indexOf("webm")>=0?"webm":"mp4");return{url:s(r.url)||u,type:type}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
async function addCandidate(url,candidates,seen){try{var u=new URL(url,c.playerOrigin).toString();if(!/^https?:\/\//i.test(u)||seen[u])return;seen[u]=1;candidates.push(u)}catch(_e){}}
async function resolve(args){var q=request(args),out=[];if(!/^\d+$/.test(q.tmdbId||""))return out;if(q.isTv&&(q.season<0||!Number.isInteger(q.season)||q.season>100||!Number.isInteger(q.episode)||q.episode<1||q.episode>5000))return out;await fillTitle(q);
var candidates=[],seen={},directCandidates=[],directSeen={};
var streamHeaders={"User-Agent":c.userAgent,"Referer":c.playerOrigin+"/","Origin":c.playerOrigin};
/* Primary: Punkflix JSON used by Cinezo "Jennifer" source. */
var punk=q.isTv?(c.punkBase+"/tv/"+encodeURIComponent(q.tmdbId)+"/"+q.season+"/"+q.episode+".json"):(c.punkBase+"/movie/"+encodeURIComponent(q.tmdbId)+".json");
var pres=await fetchText(punk,c.playerOrigin+"/",c.timeout);
if(pres&&pres.ok){var pdata=null;try{pdata=JSON.parse(pres.text||"")}catch(_e){pdata=null}
if(pdata&&pdata.stream){await addCandidate(s(pdata.stream.hls),candidates,seen);await addCandidate(s(pdata.stream.original),candidates,seen);var remux=s(pdata.stream.remux);if(/^https?:\/\//i.test(remux)&&pdata.remux_playable!==false){try{var ru=new URL(remux,c.playerOrigin).toString();if(!directSeen[ru]){directSeen[ru]=1;directCandidates.push({url:ru,data:pdata})}}catch(_e){}}}}
/* Fallback: Cinezo Flikhub source proxies (sadie/berlin/zendaya/anne). */
var pxId=encodeURIComponent(q.tmdbId),pxSuf=q.isTv?("tv?id="+pxId+"&season="+q.season+"&episode="+q.episode+"&mode=json"):("movie?id="+pxId+"&mode=json");
var fRoutes=[],fNames=["sadie","berlin","zendaya","anne"];for(var fi=0;fi<fNames.length;fi++)fRoutes.push(c.flikBase+"/"+pxSuf+"&sources="+fNames[fi]+"&hevc=1");fRoutes.push(c.yenimeBase+"/"+pxSuf+"&sources=zendaya&hevc=1");
for(var ri=0;ri<fRoutes.length&&!candidates.length;ri++){var fres=await fetchText(fRoutes[ri],c.playerOrigin+"/",c.timeout);if(!fres||!fres.ok)continue;var fdata=null;try{fdata=JSON.parse(fres.text||"")}catch(_e){fdata=null}if(!fdata)continue;var src=fdata.source&&typeof fdata.source==="object"?fdata.source:{};if(Array.isArray(src.qualities)){for(var qi=0;qi<src.qualities.length;qi++){var qrow=src.qualities[qi]||{};var qu=typeof qrow==="string"?qrow:(qrow.url||qrow.file||qrow.src);await addCandidate(qu,candidates,seen)}}if(src.url)await addCandidate(src.url,candidates,seen);var urls=[];collectM3u8(fdata,urls,0);for(var i=0;i<urls.length&&i<c.maxStreams;i++)await addCandidate(urls[i],candidates,seen)}
var seenEq={};
for(var j=0;j<candidates.length&&out.length<c.maxStreams;j++){var manifestUrl=candidates[j],probe=await fetchText(manifestUrl,c.playerOrigin+"/",c.timeout);if(!probe||!probe.ok||!/^\s*#EXTM3U/i.test(probe.text||""))continue;
  var finalUrl=probe.url||manifestUrl,baseKey=finalUrl;if(seenEq[baseKey])continue;seenEq[baseKey]=1;
  var title=s(q.title),label=s(c.brand||"Neonflix")+(title?" | "+title:"")+" [HLS]";
  var hq=quality(probe.text);if(!/^\d{3,4}p$/.test(hq)){var mq=/(?:%2F|\/)(2160|1440|1080|720|576|540|480|360)p?(?:%2F|\/)/i.exec(manifestUrl);hq=mq?mq[1]+"p":(hq==="HD"?"720p":hq)}
  out.push({name:label,title:label,url:finalUrl,quality:hq,language:"Original",headers:streamHeaders,provider:"neonflix",sourceName:"Neonflix",server:"Neonflix",isDirect:true,niakvioPresentationOnly:true,niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.identityMediaType,niakvioIdentitySeason:q.season||0,niakvioIdentityEpisode:q.episode||0})}
for(var di=0;di<directCandidates.length&&out.length<c.maxStreams;di++){var dc=directCandidates[di],dp=await probeDirect(dc.url,streamHeaders.Referer);if(!dp)continue;if(seenEq[dp.url])continue;seenEq[dp.url]=1;
  var dtitle=s(q.title),dquality=qualityFromResolution(dc.data)||"HD",dlabel=s(c.brand||"Neonflix")+(dtitle?" | "+dtitle:"")+" [Fichier original]";
  out.push({name:dlabel,title:dlabel,url:dp.url,quality:dquality,language:"Original",headers:{"User-Agent":c.userAgent,"Accept":"video/*,*/*","Referer":c.playerOrigin+"/","Origin":c.playerOrigin},provider:"neonflix",sourceName:"Neonflix",server:"Fichier original",isDirect:true,type:dp.type,format:dp.type,container:dp.type,niakvioPresentationOnly:true,niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.identityMediaType,niakvioIdentitySeason:q.season||0,niakvioIdentityEpisode:q.episode||0})}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"neonflix",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "brand": str(cfg.get("brand") or "Neonflix"),
        "punkBase": str(cfg.get("punk_base") or "https://punkflix.net").rstrip("/"),
        "flikBase": str(cfg.get("flik_base") or "https://proxy1.flikhub.net").rstrip("/"),
        "yenimeBase": str(cfg.get("yenime_base") or "https://proxy.yenime.net").rstrip("/"),
        "playerOrigin": str(cfg.get("player_origin") or "https://player.cinezo.live").rstrip("/"),
        "origin": str(cfg.get("origin") or "https://player.cinezo.live"),
        "referer": str(cfg.get("referer") or "https://player.cinezo.live/"),
        "userAgent": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "maxStreams": max(1, min(40, int(cfg.get("max_streams") or 40))),
        "timeout": int(cfg.get("timeout_ms") or 9000),
    }
    wrapper = WRAPPER.replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "punkflixMovies": "/movie/{tmdb}.json",
            "punkflixEpisodes": "/tv/{tmdb}/{season}/{episode}.json",
            "cinezoProxyFallback": "/movie|tv?id={tmdb}[&season=&episode=]&mode=json&sources=sadie|berlin|zendaya|anne&hevc=1",
            "terminal": "2xx + EXTM3U",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
