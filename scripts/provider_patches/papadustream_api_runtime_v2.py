#!/usr/bin/env python3
"""PapaDuStream current API runtime Lego.

The current site is a client application backed by tmdb-id JSON endpoints:

* ``/api/fstream/movie/{tmdbId}`` -> declared player embeds
* ``/api/fstream/tv/{tmdbId}/season/{season}?episode={episode}`` -> per-episode
  player embeds
* ``/api/purstream/.../stream`` -> direct HLS sources when available

Embedded Moviez pages carry a short-lived token that the shared player exchanges
against ``https://api.moviez.ac/api/v2/stream`` for the current HLS manifest.
Only a 2xx response whose body starts with ``#EXTM3U`` is returned.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix
try:
    import multihost_player_resolution_v1 as multihost
except ModuleNotFoundError:
    from provider_patches import multihost_player_resolution_v1 as multihost

MANAGED_FIX_ID = "PROVIDER.PAPADUSTREAM.API.RUNTIME.V2"
MARKER = "NIAKVIO_PAPADUSTREAM_API_RUNTIME_V2"

WRAPPER = r'''/* NIAKVIO_PAPADUSTREAM_API_RUNTIME_V2 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function dec(v){return s(v).replace(/&quot;/g,'"').replace(/&#0?39;|&#x27;/g,"'").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&amp;/g,"&").replace(/\\\//g,"/").replace(/\\u002[fF]/g,"/").replace(/\\u0026/g,"&").replace(/\\u003[dD]/g,"=")}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var raw=s((obj&&(obj.nuvioInputMediaType||obj.mediaType||obj.canonicalMediaType||obj.semanticType||obj.type))||args[1]||ctx.canonicalMediaType||ctx.mediaType||"").toLowerCase();
if(raw==="series")raw="tv";if(raw==="anime")raw="tv";if(raw!=="movie"&&raw!=="tv")return null;
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
if(!/^\d{1,12}$/.test(id))return null;
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
return{type:raw,tmdbId:id,season:season,episode:episode}}
function H(ref,ajax,json){var h={"User-Agent":c.ua,"Accept":json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7","Referer":ref||c.base+"/"};if(ajax)h["X-Requested-With"]="XMLHttpRequest";return h}
async function get(url,ref,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:H(ref),signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:r.status,text:text,url:r.url||url}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
async function postJson(url,body,ref,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}
var h=H(ref,true,true);h["Content-Type"]="application/json";h["Origin"]=c.playerOrigin;
var r=await g.fetch(url,{method:"POST",redirect:"follow",headers:h,body:JSON.stringify(body),signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:r.status,text:text,url:r.url||url}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
async function terminal(url,ref,timeout){try{var r=await get(url,ref,timeout||c.timeout);if(!r||!r.ok)return null;if(!/^\s*#EXTM3U/i.test(r.text||""))return null;return{url:url,text:r.text}}catch(_e){return null}}
function hlsList(text){var full=dec(text),out=[],seen={},re=/https?:\/\/[^\s"'<>\\]+\.m3u8[^\s"'<>\\]*/gi,m;while((m=re.exec(full))!==null){var u=m[0].replace(/[),;\]]+$/,"");if(seen[u])continue;seen[u]=1;out.push(u)}return out}
function embedHtmlToHls(text){var hls=dec(text),m=/window\.P2\s*=\s*(\{[\s\S]*?\})\s*;/.exec(hls);return m?m[1]:null}
function collectFstream(data,episode){var out=[],labels=[];
if(data&&data.players&&typeof data.players==="object"){
  var keys=Object.keys(data.players);
  for(var i=0;i<keys.length;i++){var key=keys[i],arr=Array.isArray(data.players[key])?data.players[key]:[];var lang=key==="VOSTFR"?"VOSTFR":(key==="VOENG"?"VO":"VF");
    for(var j=0;j<arr.length;j++){var row=arr[j]||{},u=s(row.url),pl=s(row.player).toLowerCase();
      if(/^https?:\/\//i.test(u)&&!labels.some(function(x){return x.url===u}))labels.push({url:u,player:pl,lang:lang})}}}
if(data&&data.episodes&&typeof data.episodes==="object"){
  var eps=data.episodes,ek=Object.keys(eps);for(var e=0;e<ek.length;e++){var ep=eps[ek[e]]||{};var epNum=Number(ep.number!=null?ep.number:ek[e]);if(episode!=null&&epNum!==Number(episode))continue;var langs=ep.languages||{};var lk=Object.keys(langs);
    for(var l=0;l<lk.length;l++){var lname=lk[l],larr=Array.isArray(langs[lname])?langs[lname]:[];var lang2=lname==="VOENG"?"VO":(lname==="VOSTFR"?"VOSTFR":"VF");
      for(var k=0;k<larr.length;k++){var r=larr[k]||{},u2=s(r.url),pl2=s(r.player).toLowerCase();
        if(/^https?:\/\//i.test(u2)&&!labels.some(function(x){return x.url===u2}))labels.push({url:u2,player:pl2,lang:lang2})}}}}
return labels}
function collectDirect(data){var out=[];var rows=Array.isArray(data&&data.sources)?data.sources:[];
for(var i=0;i<rows.length;i++){var r=rows[i]||{},u=s(r.url);if(/^https?:\/\//i.test(u)&&!out.some(function(x){return x.url===u}))out.push({url:u,lang:"VF",player:"purstream"})}return out}
function rankPlayer(p){p=s(p).toLowerCase();if(p.indexOf("mov")>=0&&p.indexOf("movie")<0)return 0;if(p.indexOf("moviez")>=0)return 0;if(p.indexOf("vidzy")>=0)return 1;if(p.indexOf("uqload")>=0)return 2;return 5}
function sortLabels(rows){return rows.slice().sort(function(a,b){var pr=rankPlayer(a.player)-rankPlayer(b.player);if(pr)return pr;var au=/moviez\./i.test(a.url)?0:1,bu=/moviez\./i.test(b.url)?0:1;return au-bu})}
async function moviezStream(embedUrl,lang){var page=await get(embedUrl,c.base+"/",c.timeout);if(!page||!page.ok)return null;
var raw=embedHtmlToHls(page.text);if(!raw)return null;var obj=null;try{obj=JSON.parse(raw)}catch(_e){return null}
var token=s(obj&&obj.t);if(!token)return null;
var resp=await postJson(c.playerApi,{t:token},embedUrl,c.timeout);if(!resp||!resp.ok)return null;
var data=null;try{data=JSON.parse(resp.text||"")}catch(_e){return null}
var hls=s(data&&data.hls);if(!/^https?:\/\//i.test(hls))return null;
var ok=await terminal(hls,c.playerOrigin+"/",c.timeout);if(!ok)return null;
return{url:ok.url,text:ok.text,lang:lang}}
function packerUnpack(html){var re=/eval\(function\(p,a,c,k,e,d\)\{[\s\S]*?\}\('((?:[^'\\]|\\.)*)',\s*(\d+),\s*(\d+),\s*'((?:[^'\\]|\\.)*)'\.split\('\|'\)/,m=re.exec(html||"");if(!m)return"";var p=m[1].replace(/\\'/g,"'").replace(/\\\\/g,"\\"),a=parseInt(m[2],10)||36,c=parseInt(m[3],10)||0,k=m[4].split("|");function enc(n){var d="0123456789abcdefghijklmnopqrstuvwxyz",o="";while(true){o=d.charAt(n%a)+o;n=Math.floor(n/a);if(n<=0)break}return o}while(c>0){c--;if(k[c]){try{p=p.replace(new RegExp("\\b"+enc(c)+"\\b","g"),k[c])}catch(_e){}}}return p}
async function genericStreams(embedUrl,lang){var got=await mhResolveEmbedAll(embedUrl,c.base+"/",{timeout:Math.min(c.timeout,7000),parentRef:c.base+"/",maxResults:c.maxStreams}),out=[];if(!got||!got.length)return out;for(var i=0;i<got.length;i++){var g=got[i];if(g&&g.url)out.push({url:g.url,text:g.text,lang:lang,referer:g.referer||c.base+"/"})}return out}
async function resolve(args){var q=request(args);if(!q)return[];
var base=c.base.replace(/\/$/,""),out=[],seen={};
async function addLabels(labels){labels=sortLabels(labels);var batch=[],maxLabels=Math.min(c.maxPlayers,8),limit=Math.min(c.maxStreams,8);for(var i=0;i<labels.length&&batch.length<maxLabels;i++){var row=labels[i];if(!row||seen[row.url])continue;seen[row.url]=1;batch.push(row)}
var settled=await Promise.all(batch.map(async function(row){var medias=[];try{if(/moviez\./i.test(row.url)||/api\.moviez\./i.test(row.url)){var one=await moviezStream(row.url,row.lang);if(one)medias=[one]}else medias=await genericStreams(row.url,row.lang)}catch(_e){medias=[]}return{row:row,medias:medias||[]}}));
for(var bi=0;bi<settled.length&&out.length<c.maxStreams&&out.length<limit;bi++){var item=settled[bi],lang=item.row.lang;for(var mi=0;mi<item.medias.length&&out.length<c.maxStreams&&out.length<limit;mi++){var media=item.medias[mi];if(!media||!media.url||seen[media.url])continue;seen[media.url]=1;out.push({name:"PapaDuStream ["+(media.lang||lang||"VF")+"]",title:"PapaDuStream ["+(media.lang||lang||"VF")+"]",url:media.url,quality:quality(media.text),language:media.lang||lang||"VF",headers:H(media.referer||c.playerOrigin+"/"),provider:"papadustream",isDirect:true})}}}
var fstreamUrl;
if(q.type==="movie"){fstreamUrl=base+"/api/fstream/movie/"+encodeURIComponent(q.tmdbId);}
else{fstreamUrl=base+"/api/fstream/tv/"+encodeURIComponent(q.tmdbId)+"/season/"+encodeURIComponent(String(q.season))+"?episode="+encodeURIComponent(String(q.episode));}
var fres=await get(fstreamUrl,base+"/",c.timeout);
if(fres&&fres.ok){var fdata=null;try{fdata=JSON.parse(fres.text||"")}catch(_e){}
  if(fdata){var labels=collectFstream(fdata,q.type==="movie"?null:q.episode);
    await addLabels(labels);if(out.length>=c.maxStreams)return out}}
if(out.length<c.maxStreams){var directUrl=q.type==="movie"?(base+"/api/purstream/movie/"+encodeURIComponent(q.tmdbId)+"/stream"):(base+"/api/purstream/tv/"+encodeURIComponent(q.tmdbId)+"/stream?season="+encodeURIComponent(String(q.season))+"&episode="+encodeURIComponent(String(q.episode)));
  var dres=await get(directUrl,base+"/",c.timeout);if(dres&&dres.ok){var ddata=null;try{ddata=JSON.parse(dres.text||"")}catch(_e){}if(ddata)await addLabels(collectDirect(ddata))}}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"papadustream",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://papadustream-v2.watch").rstrip("/"),
        "ua": str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"),
        "maxPlayers": max(1, min(int(cfg.get("max_players") or 40), 40)),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 7000),
        "playerApi": "https://api.moviez.ac/api/v2/stream",
        "playerOrigin": "https://api.moviez.ac",
    }
    wrapper = multihost.inject(WRAPPER).replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "movieApi": "/api/fstream/movie/{tmdbId}",
            "tvApi": "/api/fstream/tv/{tmdbId}/season/{season}?episode={episode}",
            "playerPriority": ["moviez", "vidzy", "uqload"],
            "terminal": "2xx + EXTM3U or video proof",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
