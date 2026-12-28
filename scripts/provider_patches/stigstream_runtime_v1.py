#!/usr/bin/env python3
"""Stigstream runtime Lego through its live MoviesTV/ghostplayer catalogue.

The Stigstream front (`stigstream.cc` / `stigstream.org`) forwards its catalogue
to `ghostplayer.store`, whose own pages carry the serialized WordPress configs:

* movie detail pages: ``var Servers = {id: <tmdbId>, post_id, ...}``
* tv detail pages: ``var Episodes = {tvid: <tmdbId>, tvtitle, post_id, ...}``

Stream URLs come from the player's own Jennifer source (`punkflix.net`), keyed
by the same TMDB id (plus S/E for episodes), and are returned only after a real
``#EXTM3U`` manifest answers. Identity is bound to the source catalogue title +
year (movie) or source title + S/E (episodic).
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
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function dec(v){return s(v).replace(/&#8211;|&#8212;/g,"-").replace(/&#8217;|&#039;|&apos;/g,"'").replace(/&#8220;|&#8221;|&quot;/g,'"').replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&#(\d+);/g,function(_,n){try{return String.fromCharCode(Number(n))}catch(_e){return""}}).replace(/&#038;|&amp;/g,"&")}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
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
 var title=s((o&&(o.title||o.name))||(args[4]&&(args[4].title||args[4].name))||ctx.title||"");
 return{semantic:semantic,transport:episodic?"tv":"movie",tmdbId:id,season:season,episode:episode,title:title,metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||ctx.metadata||null}}
function projected(row){if(row&&row.state==="ok"&&row.metadata)row=row.metadata;return row&&typeof row==="object"?row:null}
async function meta(q){var row=projected(q.metadata);if(row&&(row.title||row.name||row.original_title||row.original_name))return row;
 if(s(q.title))return{title:s(q.title)};
 try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:q.transport,tmdbNamespace:q.transport});var m=projected(r);if(m)return m}}catch(_e){}
 try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var c2=cache[q.transport+":"+q.tmdbId]||cache["movie:"+q.tmdbId]||cache["tv:"+q.tmdbId];var m2=projected(c2);if(m2)return m2}}catch(_e){}return null}
function aliasesOf(md){var out=[];var arr=[md&&md.title,md&&md.name,md&&md.original_title,md&&md.original_name];for(var i=0;i<arr.length;i++){var n=norm(arr[i]);if(n&&out.indexOf(n)<0)out.push(n)}return out}
function yearOf(md){var m=/(\d{4})/.exec(s(md&&(md.release_date||md.first_air_date||md.year)));return m?Number(m[1]):0}
function headers(ref){var o={};try{o=new URL(ref)}catch(_e){}
 return{"User-Agent":s(c.ua),"Accept":"*/*","Accept-Language":"en-US,en;q=0.9","Referer":o.origin!==undefined?ref:s(c.site)+"/","Origin":o.origin||s(c.site)}}
async function get(url,hdrs,ms){try{var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:hdrs,signal:timeoutSignal(ms||c.timeout)});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text||""}}catch(_e){return null}}
function canonicalTitleFromHtml(raw){var t=dec(raw);var i=t.indexOf(" &#8211; ");if(i<0)i=t.indexOf(" - Movies");if(i>0)t=t.slice(0,i);return s(t)}
function pageTitle(html){var m=/<title[^>]*>([\s\S]*?)<\/title>/i.exec(html||"");return m?canonicalTitleFromHtml(m[1]):""}
function b64decode(text){try{if(typeof atob==="function")return atob(s(text))}catch(_e){}return""}
function configs(html){var out={};var re=/src="data:text\/javascript;base64,([^"]+)"/gi,m;
 while((m=re.exec(html||""))!==null){var raw=b64decode(m[1]);if(!raw)continue;var cm=/^\s*var\s+(Episodes|Servers)\s*=\s*([\s\S]*?);?\s*$/.exec(raw);if(!cm)continue;try{out[cm[1]]=JSON.parse(cm[2].replace(/;\s*$/,""))}catch(_e){}}
 return out}
function parseSearch(html){var out=[],seen={};var re=/<div id="post-\d+" class="item[^"]*"[\s\S]*?<a href="(https:\/\/[^"]+)">\s*([^<]{1,200})<\/a>/gi,m;
 while((m=re.exec(html||""))!==null){var url=htmlDecode(m[1]),name=s(dec(m[2]));if(!/^https:\/\//i.test(url)||!name||seen[url])continue;seen[url]=1;out.push({url:url,title:name})}
 return out}
function pickResult(rows,aliases){var best=null,score=0;for(var i=0;i<rows.length;i++){var n=norm(rows[i].title);if(!n)continue;var sc=0;if(aliases.indexOf(n)>=0)sc=100;else{for(var a=0;a<aliases.length;a++){if(aliases[a].length>=4&&(n.indexOf(aliases[a])>=0||aliases[a].indexOf(n)>=0)){sc=Math.max(sc,70)}}}if(sc>score){score=sc;best=rows[i]}}return score>=70?best:null}
function streamCandidates(data){var out=[],seen={};var stream=data&&data.stream&&typeof data.stream==="object"?data.stream:{};var arr=[stream.hls,stream.original,stream.remux];for(var i=0;i<arr.length;i++){var u=s(arr[i]);if(!/^https?:\/\//i.test(u)||seen[u])continue;seen[u]=1;out.push(u)}if(!out.length){var u2=s(data&&(data.url||data.source&&data.source.url));if(/^https?:\/\//i.test(u2))out.push(u2)}return out}
function qualityFromData(data){try{var res=s(data&&data.quality&&data.quality.resolution),m=/^(\d+)x(\d+)$/i.exec(res);if(m){var h=Number(m[2]);if(h>=4000)return"4320p";if(h>=2000)return"2160p";if(h>=1350)return"1440p";if(h>=900)return"1080p";if(h>=650)return"720p";if(h>=550)return"576p";if(h>=450)return"480p";if(h>=300)return"360p"}return s(data&&data.quality&&data.quality.label)||"HD"}catch(_e){return"HD"}}
async function verifyDirect(url){try{var h=headers(s(c.playerOrigin)+"/");h.Accept="video/*,*/*";h.Range="bytes=0-1023";var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:h,signal:timeoutSignal(Math.min(Number(c.timeout)||9000,6000))});if(!r||!r.ok)return null;var ct=s(r.headers&&r.headers.get&&r.headers.get("content-type")).toLowerCase(),ebml=false;try{if(typeof r.arrayBuffer==="function"){var ab=await r.arrayBuffer(),raw=new Uint8Array(ab);ebml=raw.length>=4&&raw[0]===0x1a&&raw[1]===0x45&&raw[2]===0xdf&&raw[3]===0xa3}else if(typeof r.text==="function"){var tx=await r.text()||"";ebml=tx.length>=4&&tx.charCodeAt(0)===0x1a&&tx.charCodeAt(1)===0x45&&tx.charCodeAt(2)===0xdf&&tx.charCodeAt(3)===0xa3}}catch(_e){}if(!/^video\//.test(ct)&&!ebml)return null;return{url:s(r.url)||url,headers:h,kind:"direct",type:ct.indexOf("matroska")>=0||ebml?"mkv":(ct.indexOf("webm")>=0?"webm":"mp4")}}catch(_e){return null}}
async function verifyHls(url){var h=headers(s(c.playerOrigin)+"/");var r=await get(url,h,Math.min(Number(c.timeout)||9000,9000));if(!r||!r.ok||!r.text)return null;if(!/^#EXTM3U/m.test(r.text))return null;return{url:r.url||url,headers:h}}
async function resolve(args){var q=reqArgs(args);if(!q)return[];
 var md=await meta(q);var aliases=aliasesOf(md);if(!aliases.length)return[];var wantYear=yearOf(md);
 var home=s(c.home).replace(/\/+$/,"");var search=await get(home+"/?s="+encodeURIComponent(s(md.title||md.name||md.original_title||md.original_name)),headers(home+"/"),c.timeout);if(!search||!search.ok||!search.text)return[];
 var hit=pickResult(parseSearch(search.text),aliases);if(!hit)return[];
 var detail=await get(hit.url,headers(home+"/"),c.timeout);if(!detail||!detail.ok||!detail.text)return[];
 var cfg=configs(detail.text);var sourceTitle="";
 if(q.transport==="movie"){
  var sv=cfg.Servers;if(!sv||typeof sv!=="object")return[];if(s(sv.id)!==q.tmdbId)return[];
  var pg=pageTitle(detail.text);sourceTitle=s(hit.title||pg);if(aliases.indexOf(norm(sourceTitle))<0)return[];
  if(wantYear&&sv.year&&Number(sv.year)!==wantYear)return[];
 }else{
  var ep=cfg.Episodes;if(!ep||typeof ep!=="object")return[];if(s(ep.tvid)!==q.tmdbId)return[];
  sourceTitle=s(ep.tvtitle||hit.title);if(aliases.indexOf(norm(sourceTitle))<0)return[];
 }
 var base=s(c.streamBase).replace(/\/+$/,"");var url=base+(q.transport==="movie"?"/movie/"+encodeURIComponent(q.tmdbId)+".json":"/tv/"+encodeURIComponent(q.tmdbId)+"/"+encodeURIComponent(String(q.season))+"/"+encodeURIComponent(String(q.episode))+".json");
 var sr=await get(url,headers(s(c.playerOrigin)+"/"),c.timeout);if(!sr||!sr.ok||!sr.text)return[];
 var data=null;try{data=JSON.parse(sr.text)}catch(_e){return[]}if(!data||typeof data!=="object")return[];
 var pkTitle=s(data.title);if(q.transport==="movie"){
  if(!pkTitle||aliases.indexOf(norm(pkTitle))<0)return[];var pkYear=Number(data.year)||0;if(wantYear&&pkYear!==wantYear)return[];
 }
 var urls=streamCandidates(data);var out=[];var maxStreams=Number(c.maxStreams)||40;
 for(var i=0;i<urls.length&&out.length<maxStreams;i++){var hlsUrl=/\.m3u8(?:[?#]|$)/i.test(urls[i])||/\/hls2?\//i.test(urls[i]);var got=hlsUrl?await verifyHls(urls[i]):await verifyDirect(urls[i]);if(!got)continue;
  var qy=qualityFromData(data),isDirect=got.kind==="direct";
  var label=(s(c.brand)||"Stigstream")+(isDirect?" | Fichier original":" ["+qy+"]");
  var row={name:label,title:label,provider:s(c.providerId),isDirect:true,quality:qy,language:"VO",url:got.url,headers:got.headers,niakvioPresentationOnly:true};
  if(isDirect){row.type=got.type;row.format=got.type;row.container=got.type;row.server="Fichier original";row.headers.Accept="video/*,*/*"}
  if(q.transport==="movie"){row.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";row.niakvioIdentitySourceTitle=pkTitle;row.niakvioIdentitySourceYear=String(Number(data.year)||wantYear);row.niakvioIdentitySourceCatalogueBound=true;row.niakvioIdentityMediaType="movie"}
  else{row.niakvioIdentityAuthority="provider-source-coordinate-v1";row.niakvioIdentitySourceTitle=sourceTitle;row.niakvioIdentityMediaType=q.semantic==="anime"?"anime":"tv";row.niakvioIdentitySeason=q.season;row.niakvioIdentityEpisode=q.episode}
  out.push(row);
 }
 return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:s(c.providerId),resolve:resolve}}catch(_e){}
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
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "timeout": int(cfg.get("timeout_ms") or 9000),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "catalogue": "ghostplayer.store WordPress search -> detail page Servers/Episodes TMDB id + title",
            "streams": "punkflix.net JSON (Jennifer source of the cinezo player) -> #EXTM3U HLS",
            "identity": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
