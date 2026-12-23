#!/usr/bin/env python3
"""Re:ANIME runtime via the reanime.cz public API and Flixcloud/YonderCDN download.

Re:ANIME exposes a public JSON API:

* ``GET /api/v1/search?q=<title>&limit=20`` -> anime rows (slug, anilist id, titles)
* ``GET /api/v1/anime/<slug>`` -> TMDB id, anilist/mal ids, external season map,
  episode total and every localized title
* ``GET /api/flix/<anilist>/<episode>?mal=<malId>`` -> Flixcloud embed links
  (HD-1 ``v=1``, HD-2 ``v=2``, H-SUB ``v=3``)

The Flixcloud embed data (``/d/<accessId>/__data.json?v=<v>``) carries the file
UUID, resolution and a short-lived download token.  The matching embed page
data (``/e/<accessId>/__data.json?v=<v>``) carries the original download CDN
host (``vault-N.yondercdn.space`` for HD-1).  ``/download/<fileId>?token=`` on
that host streams the real media (video/x-matroska with range support) and
starts a short server-side preparation when the file is not ready yet.

Identity stays fail-closed: the source detail must carry the exact requested
TMDB id, an exact normalized title match and the matching season (or a
season-less single entry for season 1), and the episode must be within the
source episode total.  Nothing is returned when identity or media is unproven.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.REANIME-TO.RUNTIME.V1"
MARKER = "NIAKVIO_REANIME_TO_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_REANIME_TO_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function yearOf(v){var m=/(\d{4})/.exec(s(v));return m?Number(m[1]):0}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function sleep(ms){return new Promise(function(resolve){setTimeout(resolve,ms)})}
function request(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var raw=s((obj&&(obj.nuvioInputMediaType||obj.mediaType||obj.media_type||obj.canonicalMediaType||obj.semanticType||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
if(raw==="series"||raw==="show")raw="tv";if(raw!=="movie"&&raw!=="tv"&&raw!=="anime")return null;
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
if(!/^[1-9]\d{0,11}$/.test(id))return null;
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||{};
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
return{tmdbId:id,mediaType:raw,transport:raw==="movie"?"movie":"tv",season:season,episode:episode,metadata:md,aliases:uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title]),year:yearOf(md.release_date||md.first_air_date||md.year||ctx.year||(obj&&obj.year))}}
async function fillMeta(q){if(q.aliases.length&&q.year)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var row=cache["tv:"+q.tmdbId]||cache["movie:"+q.tmdbId];if(row&&row.metadata){var m=row.metadata;q.aliases=uniq(q.aliases.concat([m.title,m.name,m.original_title,m.original_name]));if(!q.year)q.year=yearOf(m.release_date||m.first_air_date||m.year)}}}catch(_e){}
if(!q.aliases.length||!q.year){try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.mediaType||"tv",tmdbNamespace:"tv"});var pick=res&&(res.metadata||res);if(pick&&typeof pick==="object"){q.aliases=uniq(q.aliases.concat([pick.title,pick.name,pick.original_title,pick.original_name]));if(!q.year)q.year=yearOf(pick.release_date||pick.first_air_date||pick.year)}}}catch(_e){}}}
async function req(url,headers,timeout,method,abortAfter){var ctrl=null,tid=null,tid2=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();var fire=function(){try{ctrl.abort()}catch(_e){}};tid=setTimeout(fire,Number(timeout)||c.timeout||12000);if(abortAfter)tid2=setTimeout(fire,abortAfter)}
var init={method:method||"GET",redirect:"follow",headers:headers};if(ctrl)init.signal=ctrl.signal;
var r=await g.fetch(url,init);var ct="";try{ct=s(r.headers&&typeof r.headers.get==="function"?r.headers.get("content-type"):"")}catch(_e){}
var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,contentType:ct,text:text}}catch(_e){return null}finally{if(tid)clearTimeout(tid);if(tid2)clearTimeout(tid2)}}
function base(){return s(c.base).replace(/\/+$/,"")}
function flixBase(){return s(c.flix).replace(/\/+$/,"")}
function apiHeaders(referer){return{"User-Agent":c.ua,"Accept":"application/json,text/plain,*/*","Accept-Language":"en-US,en;q=0.9","Referer":referer}}
async function getJson(url,referer){var r=await req(url,apiHeaders(referer),c.timeout,"GET");if(!r||!r.ok||!r.text)return null;try{return JSON.parse(r.text)}catch(_e){return null}}
function exactAlias(value,q){var n=norm(value);if(!n)return false;for(var i=0;i<q.aliases.length;i++){if(norm(q.aliases[i])===n)return true}return false}
function hydrate(flat,index,depth){if(typeof index!=="number"||!Number.isInteger(index))return index;if(index<0)return null;var v=flat[index];if(v===null||typeof v!=="object")return v;if(depth>16)return null;
if(Array.isArray(v)){var a=[];for(var i=0;i<v.length;i++)a.push(hydrate(flat,v[i],depth+1));return a}
var o={};for(var k in v){if(Object.prototype.hasOwnProperty.call(v,k)){var raw=v[k];o[k]=typeof raw==="number"?hydrate(flat,raw,depth+1):raw}}return o}
function decodeData(data){if(!data||!Array.isArray(data.nodes))return null;var flat=null;for(var i=0;i<data.nodes.length;i++){var n=data.nodes[i];if(n&&Array.isArray(n.data)){flat=n.data;break}}if(!flat||!flat.length)return null;return hydrate(flat,0,0)}
function findString(o,key,depth,seen){if(!o||typeof o!=="object"||depth>14||seen.indexOf(o)>=0)return"";seen.push(o);if(typeof o[key]==="string")return o[key];
for(var k in o){if(Object.prototype.hasOwnProperty.call(o,k)){var v=o[k];if(v&&typeof v==="object"){var r=findString(v,key,depth+1,seen);if(r)return r}}}return""}
function rowTitles(row){var t=row&&row.title&&typeof row.title==="object"?row.title:{};return[t.english,t.romaji,t.native,t.user_preferred]}
async function searchRows(q){var queries=[],i;for(i=0;i<q.aliases.length&&queries.length<2;i++){var a=s(q.aliases[i]);if(a.length>=2&&queries.indexOf(a)<0)queries.push(a)}
var out=[],seen={};for(var qi=0;qi<queries.length;qi++){var data=await getJson(base()+"/api/v1/search?q="+encodeURIComponent(queries[qi])+"&limit=20",base()+"/");var rows=data&&Array.isArray(data.results)?data.results:[];var found=0;
for(var j=0;j<rows.length;j++){var row=rows[j];if(!row||!row.anime_id)continue;var id=s(row.anime_id);if(!/^[A-Za-z0-9][A-Za-z0-9_-]{1,140}$/.test(id))continue;var ex=false,ts=rowTitles(row);for(var k=0;k<ts.length;k++){if(exactAlias(ts[k],q)){ex=true;break}}if(!seen[id]){seen[id]=1;out.push({id:id,exact:ex})}if(ex)found++}
if(found>0)break}
out.sort(function(a,b){return (b.exact?1:0)-(a.exact?1:0)});return out}
function detailTitle(detail,q){var t=detail&&detail.title&&typeof detail.title==="object"?detail.title:{};var list=[t.english,t.romaji,t.user_preferred,t.native];if(Array.isArray(detail&&detail.synonyms))list=list.concat(detail.synonyms);
for(var i=0;i<list.length;i++){var v=s(list[i]);if(v&&exactAlias(v,q))return v}return""}
async function flixInfo(link){var fl=flixBase();var data=await getJson(fl+"/d/"+encodeURIComponent(link.aid)+"/__data.json?v="+link.v,fl+"/");var root=decodeData(data);if(!root||!root.video||!root.download)return null;
var video=root.video,dl=root.download;if(s(video.accessId)!==link.aid)return null;
var fileId=s(video.fileId);if(!/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i.test(fileId))return null;
if(dl.disabled!==false)return null;if(!/^https:\/\/fetch\d{1,3}\.flixcloud\.cc$/i.test(s(dl.base)))return null;
var token=s(dl.token);if(!/^[A-Za-z0-9_.-]{20,2000}$/.test(token))return null;
return{video:video,fileId:fileId,token:token}}
async function vaultHost(link,fileId){var fl=flixBase();var data=await getJson(fl+"/e/"+encodeURIComponent(link.aid)+"/__data.json?v="+link.v,fl+"/");var root=decodeData(data);if(!root)return"";
var vid=s(findString(root,"video_id",0,[]));if(!vid||vid!==fileId)return"";
var host=s(findString(root,"subtitle_fallback_host",0,[])).toLowerCase();if(!/^vault-\d{1,3}\.yondercdn\.space$/.test(host))return"";return host}
function isMediaReady(r){return !!r&&(r.status===200||r.status===206)&&/^(?:video\/|application\/octet-stream)/.test(s(r.contentType).toLowerCase())}
async function waitProgress(pu,ph){var budget=Math.max(Number(c.progressTimeout)||25000,15000);for(var i=0;i<4;i++){var pr=await req(pu,ph,budget,"GET");if(!pr){await sleep(300);continue}if(pr.status!==200&&pr.status!==202)return false;var body=s(pr.text);if(/"status"\s*:\s*"ready"/.test(body))return true;if(/"(?:error|failed)"/i.test(body)&&!/"status"\s*:\s*"building"/.test(body))return false;await sleep(400)}return false}
async function prepare(host,fileId,token){var du="https://"+host+"/download/"+fileId+"?token="+encodeURIComponent(token);var pu="https://"+host+"/download/"+fileId+"/progress?token="+encodeURIComponent(token);
var hdr={"User-Agent":c.ua,"Referer":flixBase()+"/","Accept":"*/*","Range":"bytes=0-0"};var ph={"User-Agent":c.ua,"Referer":flixBase()+"/","Accept":"text/event-stream"};var canAbort=typeof AbortController!=="undefined";
var ready=false;if(canAbort){var first=await req(du,hdr,c.timeout,"GET",600);if(isMediaReady(first))return true;if(first&&first.status!==202)return false;if(!first){ready=true}else{ready=false}}else{ready=true}
if(!ready){if(!(await waitProgress(pu,ph)))return false;await sleep(350)}
for(var attempt=0;attempt<5;attempt++){var r=await req(du,hdr,c.timeout,"GET");if(isMediaReady(r))return true;
if(r&&r.status===202){if(!(await waitProgress(pu,ph)))return false;await sleep(400);continue}
if(!r){if(canAbort){await req(du,hdr,c.timeout,"GET",600);await sleep(250);continue}return false}
return false}
return false}
async function resolve(args){var q=request(args);if(!q||q.mediaType==="movie")return[];if(q.season<0||q.episode<1||q.season>100||q.episode>5000)return[];
await fillMeta(q);if(!q.aliases.length)return[];
var rows=await searchRows(q);if(!rows.length)return[];
var maxStreams=Math.min(Math.max(1,Number(c.maxStreams)||40),40);var maxCandidates=Math.min(Math.max(1,Number(c.maxCandidates)||40),40);
var out=[],seenUrls={},checked=0;
for(var ci=0;ci<rows.length&&checked<maxCandidates&&out.length<maxStreams;ci++,checked++){var sr=rows[ci];var detail=await getJson(base()+"/api/v1/anime/"+encodeURIComponent(sr.id),base()+"/");if(!detail||typeof detail!=="object")continue;
if(String(detail.themoviedb_id||"")!==q.tmdbId)continue;
var srcTitle=detailTitle(detail,q);if(!srcTitle)continue;
var ext=detail.external_seasons&&typeof detail.external_seasons==="object"?detail.external_seasons:{};var extTmdb=Number(ext.tmdb)||0;
if(extTmdb>0){if(extTmdb!==q.season)continue}else{if(q.season!==1)continue}
var total=Number(detail.episodes_total)||0;if(total>0&&q.episode>total)continue;
var anilist=Number(detail.anilist_id)||0,mal=Number(detail.mal_id)||0;
var url=base()+"/api/flix/"+(anilist>0?anilist:0)+"/"+q.episode;var qs=[];if(mal>0)qs.push("mal="+mal);if(anilist<=0){qs.push("tmdb="+encodeURIComponent(q.tmdbId));qs.push("season="+q.season)}
var flix=await getJson(url+(qs.length?"?"+qs.join("&"):""),base()+"/");if(!flix||flix.success!==true||!Array.isArray(flix.servers))continue;
var links=[],seen={};for(var i=0;i<flix.servers.length;i++){var row=flix.servers[i]||{};var m=/^https:\/\/flixcloud\.cc\/e\/([A-Za-z0-9_-]{4,64})\?v=([1-3])$/.exec(s(row.dataLink));if(!m)continue;var key=m[1]+":"+m[2];if(seen[key])continue;seen[key]=1;links.push({aid:m[1],v:Number(m[2]),type:s(row.dataType).toLowerCase()})}
links.sort(function(a,b){return a.v-b.v});
for(var li=0;li<links.length&&out.length<maxStreams;li++){var lk=links[li];var info=await flixInfo(lk);if(!info)continue;
var fname=s(info.video.filename);var fm=/\bS(\d{1,2})[ ._-]?E(\d{1,3})\b/i.exec(fname)||/\b(\d{1,2})x(\d{1,3})\b/i.exec(fname);if(fm&&(Number(fm[1])!==q.season||Number(fm[2])!==q.episode))continue;
var host=await vaultHost(lk,info.fileId);if(!host)continue;
var ready=await prepare(host,info.fileId,info.token);if(!ready)continue;
var streamUrl="https://"+host+"/download/"+info.fileId+"?token="+encodeURIComponent(info.token);if(seenUrls[streamUrl])continue;seenUrls[streamUrl]=1;
var res=s(info.video.resolution);var quality=/^\d{3,4}p$/i.test(res)?res:"HD";var label="Re:ANIME ["+quality+"]";var lang=lk.type==="dub"?"en":"ja";
var stream={name:label,title:label,provider:"reanime-to",isDirect:true,quality:quality,language:lang,url:streamUrl,headers:{"User-Agent":c.ua,"Referer":flixBase()+"/","Accept":"*/*"},niakvioPresentationOnly:true};
stream.niakvioIdentityAuthority="provider-source-coordinate-v1";stream.niakvioIdentitySourceTitle=srcTitle;stream.niakvioIdentityMediaType=q.mediaType==="anime"?"anime":"tv";stream.niakvioIdentitySeason=q.season;stream.niakvioIdentityEpisode=q.episode;
out.push(stream)}if(out.length>0)break}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"reanime-to",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def render(cfg: dict[str, Any] | None = None) -> tuple[str, dict[str, Any]]:
    options = dict(cfg or {})
    payload = {
        "providerId": "reanime-to",
        "base": str(options.get("base") or "https://reanime.cz").rstrip("/"),
        "flix": str(options.get("flix_base") or "https://flixcloud.cc").rstrip("/"),
        "ua": str(
            options.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "timeout": int(options.get("timeout_ms") or 12000),
        "progressTimeout": int(options.get("progress_timeout_ms") or 20000),
        "maxStreams": max(1, min(int(options.get("max_streams") or 40), 40)),
        "maxCandidates": max(1, min(int(options.get("max_candidates") or 40), 40)),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return wrapper, payload


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    wrapper, payload = render(options)
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "searchApi": "https://reanime.cz/api/v1/search?q={title}&limit=20",
            "detailApi": "https://reanime.cz/api/v1/anime/{slug}",
            "sourcesApi": "https://reanime.cz/api/flix/{anilist}/{episode}?mal={malId}",
            "streamChain": "flixcloud.cc /d + /e __data.json -> vault-N.yondercdn.space /download/<fileId>?token=",
            "identity": "provider-source-coordinate-v1 (exact TMDB id + exact normalized title + season/episode)",
            "terminal": "YonderCDN direct Matroska range stream (prepared via /progress)",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
