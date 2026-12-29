#!/usr/bin/env python3
"""Papadustream current papadustream.club runtime Lego.

The site exposes IMDb-keyed series pages with an ``EPISODES=[...]`` JSON
array of server-side playlist paths.  Guest playback requests a fresh signed
HLS grant from ``/__id`` + ``/api/play/grant`` and returns the signed master
playlist only after a 2xx EXTM3U master check.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.PAPADUSTREAM.API.RUNTIME.V2"
MARKER = "NIAKVIO_PAPADUSTREAM_API_RUNTIME_V2"

WRAPPER = r'''/* NIAKVIO_PAPADUSTREAM_API_RUNTIME_V2 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<(v||[]).length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&[a-z#0-9]+;/g," ").replace(/[^a-z0-9]+/g," ").trim()}
function dec(v){return s(v).replace(/\\u002[fF]/g,"/").replace(/\\u0026/g,"&").replace(/\\u003[dD]/g,"=").replace(/&amp;/g,"&").replace(/&quot;/g,'"').replace(/&#0?39;|&#x27;/g,"'")}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var semCands=[obj&&(obj.nuvioInputMediaType||obj.canonicalMediaType),obj&&(obj.mediaType||obj.category||obj.type),typeof args[1]==="string"?args[1]:"",ctx.nuvioInputMediaType,ctx.canonicalMediaType,ctx.mediaType,ctx.category,ctx.type].map(function(v){return s(v).toLowerCase()}).filter(Boolean);
var semantic=semCands.indexOf("anime")>=0?"anime":(semCands.indexOf("movie")>=0&&semCands.indexOf("tv")<0&&semCands.indexOf("series")<0?"movie":"tv");
if(semantic==="series"||semantic==="show")semantic="tv";
var raw=semantic==="anime"?"tv":semantic;if(raw!=="movie"&&raw!=="tv")return null;
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
if(!/^\d{1,12}$/.test(id))return null;
var sv=obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season);if(sv==null||s(sv)==="")sv=1;
var ev=obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode);if(ev==null||s(ev)==="")ev=1;
var season=Number(sv),episode=Number(ev);if(!Number.isInteger(season)||season<0||season>999||!Number.isInteger(episode)||episode<1||episode>5000)return null;
function metaLike(v){return !!(v&&typeof v==="object"&&!Array.isArray(v)&&(v.title||v.name||v.original_title||v.imdb_id||v.external_ids||v.externalIds||v.__nuvioTmdbId))}
var rawMd=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(metaLike(args[4])?args[4]:null)||ctx.tmdbMetadata||{};
var md=metaLike(rawMd)?rawMd:{};
var aliases=uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title].concat(Array.isArray(md.aliases)?md.aliases:[]));
var imdb=s((obj&&(obj.imdbId||obj.imdb_id))||md.imdb_id||(md.external_ids&&(md.external_ids.imdb_id||md.external_ids.imdbId))||(md.externalIds&&(md.externalIds.imdb_id||md.externalIds.imdbId))||ctx.imdbId||ctx.imdb_id||"");
if(!/^tt\d{5,10}$/.test(imdb))imdb="";
if(s(md.category).toLowerCase()==="anime"||md.anime===true||s(md.canonicalMediaType).toLowerCase()==="anime")semantic="anime";
return{type:raw,semantic:semantic==="anime"?"anime":"tv",tmdbId:id,season:season,episode:episode,imdb:imdb,aliases:aliases,metadata:md}}
async function get(url,ref,opt){opt=opt||{};var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},opt.timeout||c.timeout)}
var h={"User-Agent":c.ua,"Accept":opt.accept||"*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7"};if(ref)h.Referer=ref;if(opt.cookie)h.Cookie=opt.cookie;
var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:h,signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text||""}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function parseJson(r){if(!r||!r.text)return null;try{return JSON.parse(r.text)}catch(_e){return null}}
function stripTags(v){var src=String(v==null?"":v),low=src.toLowerCase(),out="",i=0;while(i<src.length){if(src.charAt(i)!=="<"){out+=src.charAt(i);i++;continue}if(low.slice(i,i+7)==="<script"){var cs=low.indexOf("</script",i+7);if(cs<0)break;var es=src.indexOf(">",cs+8);i=es<0?src.length:es+1;out+=" ";continue}if(low.slice(i,i+6)==="<style"){var ct=low.indexOf("</style",i+6);if(ct<0)break;var et=src.indexOf(">",ct+7);i=et<0?src.length:et+1;out+=" ";continue}var end=src.indexOf(">",i+1);if(end<0){out+=src.slice(i);break}out+=" ";i=end+1}return out.replace(/\s+/g," ")}
function pageTitle(html){var m=/<title[^>]*>([\s\S]{1,400}?)<\/title>/i.exec(html||"");return m?stripTags(m[1]):""}
function titleMatches(title,aliases){var nt=norm(title);if(!nt)return false;for(var i=0;i<aliases.length;i++){var a=norm(aliases[i]);if(a.length>=3&&(nt.indexOf(a)>=0||a.indexOf(nt)>=0))return true}return false}
function extractArray(html,marker){var at=(html||"").indexOf(marker);if(at<0)return null;var i=at+marker.length;while(i<html.length&&/\s/.test(html.charAt(i)))i++;if(html.charAt(i)!=="[")return null;var start=i,depth=0,inStr=false,quote="",esc=false;for(;i<html.length;i++){var ch=html.charAt(i);if(inStr){if(esc){esc=false;continue}if(ch==="\\"){esc=true;continue}if(ch===quote)inStr=false;continue}if(ch==='"'||ch==="'"){inStr=true;quote=ch;continue}if(ch==="[")depth++;else if(ch==="]"){depth--;if(depth===0){try{return JSON.parse(html.slice(start,i+1))}catch(_e){return null}}}}return null}
function parseEpisodes(html){var arr=extractArray(html,"EPISODES=");if(!Array.isArray(arr))return [];var out=[];for(var i=0;i<arr.length;i++){var e=arr[i]||{},u=s(e.url),se=Number(e.season),ep=Number(e.episode);if(!u||u.indexOf("/hls/")<0||!/^\d+$/.test(s(e.season))||!/^\d+$/.test(s(e.episode)))continue;if(!Number.isInteger(se)||se<0||!Number.isInteger(ep)||ep<1)continue;out.push({url:u,title:s(e.title),season:se,episode:ep})}return out}
async function findImdbBySearch(q){if(!q.aliases.length)return"";for(var i=0;i<q.aliases.length&&i<4;i++){var r=await get(c.base+"/search?q="+encodeURIComponent(q.aliases[i]),c.base+"/",{accept:"text/html,*/*",timeout:c.timeout});if(!r||!r.ok||!r.text)continue;var m=/(?:\/series\/)(tt\d{5,10})/i.exec(r.text);if(m)return m[1]}return""}
async function mintGrant(q,pageUrl,plain){var base=s(c.base).replace(/\/+$/,"");var idres=await get(base+"/__id?_="+String(Date.now()),pageUrl,{accept:"application/json,*/*",timeout:c.timeout});var idj=parseJson(idres);var vid=s(idj&&idj.vid);if(!/^[a-f0-9]{8,32}$/i.test(vid))return null;
var p=s(plain).replace(/^https?:\/\/[^/]+/,"");var gm=/^\/hls\/s[1-5]\/serial\/([^/]+)\/(\d+)\/(\d+)\/playlist\.m3u8$/i.exec(p);if(!gm)return null;
var grantUrl=base+"/api/play/grant?type=episode&id="+encodeURIComponent(gm[1])+"&season="+encodeURIComponent(gm[2])+"&episode="+encodeURIComponent(gm[3])+"&_="+String(Date.now());
var gres=await get(grantUrl,pageUrl,{accept:"application/json,*/*",timeout:c.timeout,cookie:"ark_vid="+vid});var gj=parseJson(gres);var u=s(gj&&gj.url);if(!u)return null;
if(/^\/hls\/p\/\d+\/[A-Za-z0-9_-]+\//i.test(u))u=base+u;if(!/^https:\/\//i.test(u))return null;return {url:u,mode:s(gj&&gj.mode),vid:vid}}
function qualityOf(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
function languageOf(text){var langs={},re=/TYPE=AUDIO[^\n]*LANGUAGE="([A-Za-z-]+)"/gi,m;while((m=re.exec(text||""))!==null){var x=s(m[1]).toLowerCase().split("-")[0];if(x)langs[x]=1}if(langs.fr)return"VF";if(langs.ja)return"VOSTFR";if(langs.en)return"EN";return"VO"}
async function fillMeta(q){if(!q)return;if(q.aliases.length&&q.imdb)return;var m=null;try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var row=cache[q.type+":"+q.tmdbId]||cache["tv:"+q.tmdbId]||cache["movie:"+q.tmdbId];if(row&&row.metadata)m=row.metadata}}catch(_e){}if(!m){try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.type,tmdbNamespace:q.type,season:q.season,episode:q.episode});if(res&&res.metadata)m=res.metadata;else if(res&&typeof res==="object"&&metaLike(res))m=res}}catch(_e){}}if(!m)return;q.aliases=uniq(q.aliases.concat([m.title,m.name,m.original_title,m.original_name,m.english_title].concat(Array.isArray(m.aliases)?m.aliases:[])));var im=s(m.imdb_id||(m.external_ids&&(m.external_ids.imdb_id||m.external_ids.imdbId))||(m.externalIds&&(m.externalIds.imdb_id||m.externalIds.imdbId))||"");if(/^tt\d{5,10}$/.test(im))q.imdb=im}
async function resolve(args){var q=request(args);if(!q)return[];await fillMeta(q);var base=s(c.base).replace(/\/+$/,"");var imdb=q.imdb;if(!imdb)imdb=await findImdbBySearch(q);if(!/^tt\d{5,10}$/.test(imdb))return[];
var pageUrl=base+"/series/"+imdb;var page=await get(pageUrl,base+"/",{accept:"text/html,*/*",timeout:c.timeout});if(!page||!page.ok||!page.text)return[];
var t=pageTitle(page.text);if(!titleMatches(t,q.aliases))return[];
var eps=parseEpisodes(page.text);if(!eps.length)return[];
var pick=null;for(var i=0;i<eps.length;i++){if(eps[i].season===q.season&&eps[i].episode===q.episode){pick=eps[i];break}}if(!pick)return[];
var grant=await mintGrant(q,pageUrl,pick.url);if(!grant)return[];
var master=await get(grant.url,pageUrl,{accept:"application/vnd.apple.mpegurl,*/*",timeout:c.timeout});if(!master||!master.ok||!/^\s*#EXTM3U/i.test(master.text||"")||master.text.indexOf("#EXT-X-STREAM-INF")<0)return[];
var quality=qualityOf(master.text);var label="Papadustream - "+quality;var epTitle=pick.title?" - "+pick.title:"";
return[{name:label,title:"Papadustream S"+String(q.season).padStart(2,"0")+"E"+String(q.episode).padStart(2,"0")+epTitle,url:grant.url,quality:quality,language:languageOf(master.text),provider:"papadustream",isDirect:true,headers:{"User-Agent":c.ua,"Referer":pageUrl,"Accept":"*/*"},niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.semantic,niakvioIdentitySeason:q.type==="tv"?q.season:0,niakvioIdentityEpisode:q.type==="tv"?q.episode:0,niakvioPresentationOnly:true}]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"papadustream",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    configured = str(cfg.get("base") or "").strip().rstrip("/")
    base = configured if configured and "papadustream.club" in configured else "https://www.papadustream.club"
    payload = {
        "base": base,
        "ua": str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"),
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
            "seriesPage": "/series/{imdbId}",
            "episodeProof": "page EPISODES JSON exact season+episode",
            "grant": "/__id + /api/play/grant?type=episode&id=tt...&season=..&episode=..",
            "terminal": "signed 2xx EXTM3U master playlist",
            "identity": "tmdb-direct-route-v1",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
