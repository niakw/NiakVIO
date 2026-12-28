#!/usr/bin/env python3
"""Corsflix runtime Lego (TMDB page identity + listed French source HLS).

Corsflix exposes a TMDB-keyed movie/TV page with a list of external player
sources.  Its default Rive player is unavailable from the runtime, so this Lego
validates the Corsflix page identity and follows the listed "French" source
(Frembed) on its current ``frembed.cv`` domain.  Only a 2xx manifest whose body
starts with ``#EXTM3U`` is returned.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix
try:
    import multihost_player_resolution_v1 as multihost
except ModuleNotFoundError:
    from provider_patches import multihost_player_resolution_v1 as multihost

MANAGED_FIX_ID = "PROVIDER.CORSFLIX.RUNTIME.V1"
MARKER = "NIAKVIO_CORSFLIX_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_CORSFLIX_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function norm(v){return s(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/&[^;]+;/g," ").replace(/[^a-z0-9]+/g," ").trim()}
function dec(v){return s(v).replace(/&#(\d+);/g,function(_,n){var x=parseInt(n,10);return x>0&&x<65536?String.fromCharCode(x):" "}).replace(/&#x([0-9a-f]+);/gi,function(_,n){var x=parseInt(n,16);return x>0&&x<65536?String.fromCharCode(x):" "}).replace(/&quot;/g,'"').replace(/&#0?39;|&#x27;|&apos;/g,"'").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&amp;/g,"&")}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var md=ctx.tmdbMetadata||(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"&&(args[4].title||args[4].name||args[4].original_title||args[4].original_name)?args[4]:null)||{};
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
var media=s((obj&&(obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.mediaType||ctx.type||"").toLowerCase();
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
var isTv=/tv|serie|series|anime|show/.test(media)||(obj&&obj.season!=null)||(typeof args[2]==="number"&&args[2]>=0&&media!=="movie");
var semantic=/anime/.test(media)?"anime":(isTv?"tv":"movie");
var yearMatch=/(?:19|20)\d{2}/.exec(s(md.release_date||md.first_air_date||md.year));
var aliases=uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title]);
return{tmdbId:id,isTv:isTv,semantic:semantic,year:yearMatch?Number(yearMatch[0]):0,season:season,episode:episode,aliases:aliases,title:s(md.title||md.name||md.original_title||md.original_name||"")}}
async function fillTitle(q){if(q.title)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var row=cache["tv:"+q.tmdbId]||cache["movie:"+q.tmdbId];if(row&&row.metadata){q.title=s(row.metadata.title||row.metadata.name||row.metadata.original_title||row.metadata.original_name);return}}}catch(_e){}
try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.isTv?"tv":"movie",tmdbNamespace:q.isTv?"tv":"movie",season:q.season,episode:q.episode});if(res&&res.metadata)q.title=s(res.metadata.title||res.metadata.name||res.metadata.original_title||res.metadata.original_name)}}catch(_e){}}
function H(ref,json){var h={"User-Agent":c.ua,"Accept":json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7","Referer":ref||c.base+"/"};if(json)h["Origin"]=c.base;return h}
async function get(url,ref,opt){opt=opt||{};var tries=Math.max(1,Number(opt.attempts)||1),last=null;
for(var k=0;k<tries;k++){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},opt.timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:opt.manual?"manual":(opt.redirect||"follow"),headers:H(ref,opt.json),signal:ctrl?ctrl.signal:undefined});var text=await r.text();var loc="";try{loc=(r.headers&&typeof r.headers.get==="function"&&(r.headers.get("location")||""))||""}catch(_e){}last={ok:!!r.ok,status:r.status,text:text,url:r.url||url,loc:loc};if(last.ok||(last.status&&last.status<500))return last}catch(_e){last=null}finally{if(tid)clearTimeout(tid)}
if(k+1<tries){try{await new Promise(function(res){setTimeout(res,350)})}catch(_e){}}}
return last}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
async function terminal(url,ref){try{var r=await get(url,ref,{timeout:c.timeout,attempts:2});if(!r||!r.ok)return null;if(!/^\s*#EXTM3U/i.test(r.text||""))return null;return{url:r.url||url,text:r.text}}catch(_e){return null}}
function toBase(n,b){var d="0123456789abcdefghijklmnopqrstuvwxyz",out="";while(n>0){out=d.charAt(n%b)+out;n=Math.floor(n/b)}return out||"0"}
function unpack(text){try{var m=/eval\(function\(p,a,c,k,e,d\)\{[\s\S]*?\}\('([\s\S]*?)',(\d+),(\d+),'([\s\S]*?)'\.split\('\|'\)/.exec(text||"");if(!m)return"";
var p=m[1],a=parseInt(m[2],10),c=parseInt(m[3],10),k=m[4].split("|");if(!a||!c||!k.length)return"";
for(var i=c-1;i>=0;i--){var rep=k[i];if(!rep)continue;var tok=toBase(i,a);p=p.replace(new RegExp("\\b"+tok.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")+"\\b","g"),function(){return rep})}
return p}catch(_e){return""}}
function mediaUrl(page){var txt=dec(page.text||""),un=unpack(txt),full=un||txt,patterns=[/["']?file["']?\s*:\s*["'](https?:\/\/[^"']+)["']/i,/https?:\/\/[^"'<>\\\s]+\.m3u8[^"'<>\\\s]*/i];
for(var i=0;i<patterns.length;i++){var m=patterns[i].exec(full);if(m){var u=m[1]||m[0];if(u.indexOf("//")===0)u="https:"+u;try{u=new URL(u,page.url||c.base).toString()}catch(_e){continue}if(/^https?:/i.test(u))return u}}return""}
function langOf(l,data){var x=s(l&&l.lang||l&&l.version||data&&data.version).toLowerCase();if(x.indexOf("vostfr")>=0)return"VOSTFR";if(x==="vo"||x.indexOf("vo")>=0&&x.indexOf("vf")<0)return"VO";return"VF"}
function serverRows(data){var out=[],seen={},lists=[];if(Array.isArray(data.links))lists=lists.concat(data.links);
var keys=["link7","link4","link3","link1","link2","link5","link6","link","link7vo","link4vo","link3vo","link1vo","link2vo","link5vo","link6vo","link_vo","link_vostfr","link7vostfr","link4vostfr","link3vostfr","link1vostfr","link2vostfr","link5vostfr","link6vostfr"];
for(var i=0;i<keys.length;i++){var u=s(data[keys[i]]);if(u)lists.push({url:u,lang:/vostfr/.test(keys[i])?"VOSTFR":(/vo$/.test(keys[i])?"VO":"VF"),host:{slug:/vostfr|vo/.test(keys[i])?keys[i].replace(/^link\d*/,""):"link"}})}
for(var j=0;j<lists.length;j++){var row=lists[j]||{},url=s(row.url||row.link),host=s(row.host&&(row.host.slug||row.host.name)||row.label||row.host||"").toLowerCase();if(!url||seen[url])continue;seen[url]=1;
var rank=/uqload/.test(host)?0:(/voe/.test(host)?1:(/dood/.test(host)||/mogo/.test(host)?2:5));out.push({url:url,host:host,lang:langOf(row,data),rank:rank})}
out.sort(function(a,b){return a.rank-b.rank});return out}
async function siteIdentity(q){var pageUrl=q.isTv?(c.site+"/tv/"+encodeURIComponent(q.tmdbId)+"?streaming=true"):(c.site+"/movies/"+encodeURIComponent(q.tmdbId)+"?streaming=true");
var page=await get(pageUrl,c.site+"/",{timeout:c.timeout,attempts:2});if(!page||!page.ok)return false;
var html=dec(page.text||"");if(!/rivestream|vidlink|autoembed|frembed/i.test(html))return false;
var wants=q.aliases.length?q.aliases:[q.title];
if(wants.length&&wants[0]){var low=norm(html),ok=false;for(var i=0;i<wants.length;i++){var w=norm(wants[i]);if(w&&low.indexOf(w)>=0){ok=true;break}}if(!ok)return false}
return true}
function corsSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
function corsHeaderMap(raw){var out={},allowed={"user-agent":1,"accept":1,"accept-language":1,"referer":1,"origin":1};if(!raw||typeof raw!=="object")return out;for(var k in raw){if(!Object.prototype.hasOwnProperty.call(raw,k))continue;var low=s(k).toLowerCase();if(!allowed[low])continue;var v=s(raw[k]);if(!v||v.length>512||/[\r\n]/.test(v))continue;if((low==="referer"||low==="origin")&&!/^https?:\/\//i.test(v))continue;out[low==="user-agent"?"User-Agent":low==="accept-language"?"Accept-Language":low==="accept"?"Accept":low==="referer"?"Referer":"Origin"]=v}return out}
function corsUnwrap(raw){var u=s(raw);if(!/^https?:\/\//i.test(u))return null;try{var x=new URL(u,c.site+"/");if(/(^|\.)cors\.corsflix\.net$/i.test(x.hostname)&&x.pathname.replace(/\/+$/,"")==="/m3u8"){var target=s(x.searchParams.get("url"));if(!/^https:\/\//i.test(target))return null;var extra={};var hraw=x.searchParams.get("headers");if(hraw){try{extra=corsHeaderMap(JSON.parse(hraw))}catch(_e){extra={}}}return{url:target,extra:extra,proxy:u}}if(x.protocol!=="https:")return null;return{url:u,extra:{},proxy:""}}catch(_e){return null}}
function corsPlaylistOk(txt){var body=s(txt);if(!/^\s*#EXTM3U/i.test(body))return false;var durations=[],re=/#EXTINF\s*:\s*([0-9]+(?:\.[0-9]+)?)/gi,m;while((m=re.exec(body))!==null){var n=Number(m[1]);if(Number.isFinite(n)&&n>0){if(n>300)return false;durations.push(n)}}if(!durations.length)return/#EXT-X-STREAM-INF\s*:/i.test(body);var total=durations.reduce(function(a,b){return a+b},0);if(/#EXT-X-ENDLIST(?:\s|$)/i.test(body)||/#EXT-X-PLAYLIST-TYPE\s*:\s*VOD\b/i.test(body))return total>=60;return durations.length>3||total>=30}
async function corsJson(url,ms){try{var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:{"User-Agent":c.ua,"Accept":"application/json,text/plain,*/*","Referer":c.site+"/"},signal:corsSignal(ms||5500)});if(!r||!r.ok)return null;return await r.json()}catch(_e){return null}}
async function riveGateway(q){try{
var apiBase="https://scrapper.rivestream.app";
var pj=await corsJson(apiBase+"/api/providers",5000);var providers=Array.isArray(pj&&pj.data)?pj.data.filter(function(x){return typeof x==="string"&&/^[a-z0-9-]{2,32}$/i.test(x)}):[];if(!providers.length)return[];
var pref=["cynis","ionis","nomis","cinevo","kismet","faye"];providers.sort(function(a,b){var ai=pref.indexOf(a),bi=pref.indexOf(b);return(ai<0?99:ai)-(bi<0?99:bi)});providers=providers.slice(0,6);
function pad2(v){var x=String(v);return x.length<2?"0"+x:x}
for(var pi=0;pi<providers.length;pi++){
 var p=providers[pi];
 var api=apiBase+"/api/provider?provider="+encodeURIComponent(p)+"&id="+encodeURIComponent(q.tmdbId)+(q.isTv?"&season="+encodeURIComponent(String(q.season))+"&episode="+encodeURIComponent(String(q.episode)):"");
 var rows=[];for(var att=0;att<6&&!rows.length;att++){var j=await corsJson(api,5500);if(j){var d=j&&j.data;if(d&&Array.isArray(d.sources))rows=d.sources;else if(Array.isArray(d))rows=d;}if(!rows.length&&att<5)await new Promise(function(res){setTimeout(res,250)})}if(!rows.length)continue;
 var candidates=[],seen={};
 for(var jx=0;jx<rows.length&&candidates.length<4;jx++){
  var row=rows[jx]||{},raw=s(row.url||row.file||row.src||row.playlist);if(!raw)continue;
  var un=corsUnwrap(raw);if(!un||seen[un.url])continue;seen[un.url]=1;
  if(/\/(?:bumper|promo|placeholder|offline)(?:[._-][a-z0-9-]+)?\.(?:m3u8?|mp4)(?:[?#]|$)/i.test(un.url))continue;
  var hd=corsHeaderMap(un.extra);if(!hd["User-Agent"])hd["User-Agent"]=c.ua;if(!hd["Referer"]&&!hd["Origin"]){hd["Referer"]=c.site+"/";hd["Origin"]=c.site}
  candidates.push({provider:p,row:row,url:un.url,proxy:un.proxy||"",hd:hd})
 }
 if(!candidates.length)continue;
 var verified=await Promise.all(candidates.map(async function(x){var tries=x.proxy?[ {url:x.url,hd:x.hd,proxied:false},{url:x.proxy,hd:{"User-Agent":c.ua},proxied:true} ]:[{url:x.url,hd:x.hd,proxied:false}];for(var ti=0;ti<tries.length;ti++){var tr=tries[ti];try{var r=await g.fetch(tr.url,{method:"GET",redirect:"follow",headers:Object.assign({},tr.hd,{Accept:"application/vnd.apple.mpegurl,*/*"}),signal:corsSignal(Math.min(Number(c.timeout)||9000,6500))});if(!r||!r.ok)continue;var txt=await r.text();if(!corsPlaylistOk(txt))continue;return{x:x,url:s(r.url)||tr.url,text:txt,proxied:tr.proxied}}catch(_e){}}return null}));
 var out=[],maxOut=Math.min(Number(c.maxStreams)||40,3);
 for(var k=0;k<verified.length&&out.length<maxOut;k++){
  var v=verified[k];if(!v)continue;var x=v.x,qrow=x.row,quality=s(qrow.quality)||"HD";
  var title=s(c.brand||"Corsflix")+" ["+quality+"]"+(q.title?" "+q.title:"")+(q.isTv?" S"+pad2(q.season)+"E"+pad2(q.episode):"");
  var playback=v.proxied?{"User-Agent":c.ua,Accept:"video/*,*/*"}:Object.assign({},x.hd,{Accept:"video/*,*/*"});
  var stream={name:title,title:title,url:v.url,quality:quality,language:s(qrow.language)||"VO",headers:playback,provider:"corsflix",isDirect:true,sourceName:s(qrow.source)||x.provider,server:s(qrow.source)||x.provider,niakvioPresentationOnly:true};
  if(q.isTv){stream.niakvioIdentityAuthority="provider-source-coordinate-v1";stream.niakvioIdentitySourceTitle=s(q.title||"Corsflix");stream.niakvioIdentityMediaType=q.semantic==="anime"?"anime":"tv";stream.niakvioIdentitySeason=q.season;stream.niakvioIdentityEpisode=q.episode}
  else if(q.title&&q.year){stream.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";stream.niakvioIdentitySourceTitle=q.title;stream.niakvioIdentitySourceYear=String(q.year);stream.niakvioIdentitySourceCatalogueBound=true;stream.niakvioIdentityMediaType="movie"}
  out.push(stream)
 }
 if(out.length)return out;
}
return[];
}catch(_e){return[]}}

async function resolve(args){var q=request(args),out=[],seen={};if(!/^\d+$/.test(q.tmdbId||""))return out;await fillTitle(q);
if(!(await siteIdentity(q)))return out;
var gw=await riveGateway(q);if(gw.length)return gw;
var pageRef=q.isTv?(c.base+"/series?id="+q.tmdbId+"&sa="+q.season+"&epi="+q.episode):(c.base+"/films?id="+q.tmdbId);
var api=q.isTv?(c.base+"/api/series?id="+encodeURIComponent(q.tmdbId)+"&idType=tmdb&sa="+q.season+"&epi="+q.episode):(c.base+"/api/films?id="+encodeURIComponent(q.tmdbId)+"&idType=tmdb");
var res=await get(api,pageRef,{json:true,timeout:c.timeout,attempts:3});if(!res||!res.ok)return out;var data=null;try{data=JSON.parse(res.text||"")}catch(_e){data=null}if(!data||data.error)return out;
var title=s(q.title||data.title||data.title_fr||data.original_title||"");if(!title)return out;
var rows=serverRows(data),batch=[],rowSeen={},limit=Math.min(c.maxStreams,10),batchSize=Math.min(c.maxPlayers,8);
for(var bi=0;bi<rows.length&&batch.length<batchSize;bi++){var row=rows[bi],rowKey="";try{var ru=new URL(row.url,c.base);rowKey=ru.host+ru.pathname+ru.search}catch(_e){rowKey=s(row.url)}if(!rowKey||rowSeen[rowKey])continue;rowSeen[rowKey]=1;batch.push(row)}
var resolved=await Promise.all(batch.map(async function(row){var streamUrl=new URL(row.url,c.base).toString(),origin="";try{origin=new URL(streamUrl).origin}catch(_e){origin=c.base}var found=[];try{found=await mhResolveEmbedAll(streamUrl,pageRef,{host:row.host,timeout:Math.min(c.timeout,7000),parentRef:pageRef,maxResults:Math.min(c.maxStreams,4)})||[]}catch(_e){found=[]}return{row:row,origin:origin,found:found}}));
for(var ri=0;ri<resolved.length&&out.length<c.maxStreams&&out.length<limit;ri++){var item=resolved[ri],row=item.row,origin=item.origin,found=item.found;
  for(var gi=0;gi<found.length&&out.length<c.maxStreams&&out.length<limit;gi++){var got=found[gi];if(!got||!got.url)continue;
    var term={url:got.url,text:got.text};
    var fileKey="";try{var fu=new URL(got.url);fileKey=fu.host+fu.pathname}catch(_e){fileKey=s(got.url)}if(!fileKey||seen[fileKey])continue;
    seen[fileKey]=1;
    var lang=row.lang||"VF",label=c.brand+" ["+lang+"]";
    var headers={"User-Agent":c.ua,"Referer":got.referer||origin+"/"};
    out.push({name:label+" "+title,title:label+" "+title,url:term.url,quality:quality(term.text),language:lang,headers:headers,provider:"corsflix",isDirect:true})}}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"corsflix",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "site": str(cfg.get("site") or "https://watch.corsflix.net").rstrip("/"),
        "base": "https://frembed.blog",
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "brand": str(cfg.get("brand") or "Corsflix"),
        "maxPlayers": max(1, min(int(cfg.get("max_players") or 40), 40)),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 9000),
    }
    wrapper = multihost.inject(WRAPPER).replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "sitePage": "/movies/{tmdb}?streaming=true | /tv/{tmdb}?streaming=true",
            "source": "Corsflix listed French source -> Frembed current domain",
            "filmsApi": "/api/films?id={tmdb}&idType=tmdb",
            "seriesApi": "/api/series?id={tmdb}&idType=tmdb&sa={season}&epi={episode}",
            "player": "Multi-hoster embeds (Moviez/Vidzy/FSVID/Uqload/Voe/Dood) -> HLS/MP4",
            "terminal": "2xx + EXTM3U or video proof",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
