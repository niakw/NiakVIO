#!/usr/bin/env python3
"""Movix-fr runtime Lego (TMDB-keyed Frembed player backend).

Movix pages expose a "Lecteur Frembed" embed for the same TMDB id.  This lego
uses the public Frembed API keyed by TMDB id to resolve movie/episode server
links, then unpacks the Uqload JWPlayer payload to a signed HLS manifest.
Only a 2xx manifest whose body starts with ``#EXTM3U`` is returned.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix
try:
    import multihost_player_resolution_v1 as multihost
except ModuleNotFoundError:
    from provider_patches import multihost_player_resolution_v1 as multihost

MANAGED_FIX_ID = "PROVIDER.MOVIX-FR.RUNTIME.V1"
MARKER = "NIAKVIO_MOVIX_FR_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_MOVIX_FR_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function dec(v){return s(v).replace(/&#(\d+);/g,function(_,n){var x=parseInt(n,10);return x>0&&x<65536?String.fromCharCode(x):" "}).replace(/&#x([0-9a-f]+);/gi,function(_,n){var x=parseInt(n,16);return x>0&&x<65536?String.fromCharCode(x):" "}).replace(/&quot;/g,'"').replace(/&#0?39;|&#x27;|&apos;/g,"'").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&amp;/g,"&")}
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
return{tmdbId:id,isTv:isTv,season:season,episode:episode,aliases:aliases,title:s(md.title||md.name||md.original_title||md.original_name||"")}}
async function fillTitle(q){if(q.title)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var key=(q.isTv?"tv:":"movie:")+q.tmdbId,row=cache[key];if(row&&typeof row.then==="function")row=await row;var md=row&&(row.metadata||row);if(md&&typeof md==="object"){q.title=s(md.title||md.name||md.original_title||md.original_name);if(q.title)return}}}catch(_e){}
try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.isTv?"tv":"movie",tmdbNamespace:q.isTv?"tv":"movie",season:q.season,episode:q.episode});var md2=res&&(res.metadata||res);if(md2&&typeof md2==="object")q.title=s(md2.title||md2.name||md2.original_title||md2.original_name)}}catch(_e){}}
function H(ref,json){var h={"User-Agent":c.ua,"Accept":json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7","Referer":ref||c.base+"/"};if(json)h["Origin"]=c.base;return h}
async function get(url,ref,opt){opt=opt||{};var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},opt.timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:opt.redirect||"follow",headers:H(ref,opt.json),signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:r.status,text:text,url:r.url||url}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
async function terminal(url,ref){try{var r=await get(url,ref,{timeout:c.timeout});if(!r||!r.ok)return null;if(!/^\s*#EXTM3U/i.test(r.text||""))return null;return{url:r.url||url,text:r.text}}catch(_e){return null}}
function toBase(n,b){var d="0123456789abcdefghijklmnopqrstuvwxyz",out="";while(n>0){out=d.charAt(n%b)+out;n=Math.floor(n/b)}return out||"0"}
function unpack(text){try{var m=/eval\(function\(p,a,c,k,e,d\)\{[\s\S]*?\}\('([\s\S]*?)',(\d+),(\d+),'([\s\S]*?)'\.split\('\|'\)/.exec(text||"");if(!m)return"";
var p=m[1],a=parseInt(m[2],10),c=parseInt(m[3],10),k=m[4].split("|");if(!a||!c||!k.length)return"";
for(var i=c-1;i>=0;i--){var rep=k[i];if(!rep)continue;var tok=toBase(i,a);p=p.replace(new RegExp("\\b"+tok.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")+"\\b","g"),function(){return rep})}return p}catch(_e){return""}}
function mediaUrl(page){var txt=dec(page.text||""),un=unpack(txt),full=un||txt,patterns=[/["']?file["']?\s*:\s*["'](https?:\/\/[^"']+)["']/i,/https?:\/\/[^"'<>\\\s]+\.m3u8[^"'<>\\\s]*/i];
for(var i=0;i<patterns.length;i++){var m=patterns[i].exec(full);if(m){var u=m[1]||m[0];if(u.indexOf("//")===0)u="https:"+u;try{u=new URL(u,page.url||c.base).toString()}catch(_e){continue}if(/^https?:/i.test(u))return u}}return""}
function langOf(l,data){var x=s(l&&l.lang||l&&l.version||data&&data.version).toLowerCase();if(x.indexOf("vostfr")>=0)return"VOSTFR";if(x==="vo"||x.indexOf("vo")>=0&&x.indexOf("vf")<0)return"VO";return"VF"}
function serverRows(data){var out=[],seen={},lists=[];if(Array.isArray(data.links))lists=lists.concat(data.links);
var keys=["link","link1","link2","link3","link4","link5","link6","link7","link1vostfr","link2vostfr","link3vostfr","link4vostfr","link5vostfr","link6vostfr","link7vostfr","link1vo","link2vo","link3vo","link4vo","link5vo","link6vo","link7vo"];
for(var i=0;i<keys.length;i++){var u=s(data[keys[i]]);if(u)lists.push({url:u,lang:/vostfr/.test(keys[i])?"VOSTFR":(/vo$/.test(keys[i])?"VO":"VF"),host:{slug:/vostfr|vo/.test(keys[i])?keys[i].replace(/^link\d*/,""):"link"}})}
for(var j=0;j<lists.length;j++){var row=lists[j]||{},url=s(row.url||row.link),host=s(row.host&&(row.host.slug||row.host.name)||row.label||row.host||"").toLowerCase();if(!url||seen[url])continue;seen[url]=1;
var rank=/uqload/.test(host)?0:(/voe/.test(host)?1:(/dood/.test(host)||/mogo/.test(host)?2:5));out.push({url:url,host:host,lang:langOf(row,data),rank:rank})}
out.sort(function(a,b){return a.rank-b.rank});return out}
async function resolve(args){var q=request(args),out=[],seen={};if(!/^\d+$/.test(q.tmdbId||""))return out;await fillTitle(q);
var pageRef=q.isTv?(c.base+"/series?id="+q.tmdbId+"&sa="+q.season+"&epi="+q.episode):(c.base+"/films?id="+q.tmdbId);
var api=q.isTv?(c.base+"/api/series?id="+encodeURIComponent(q.tmdbId)+"&idType=tmdb&sa="+q.season+"&epi="+q.episode):(c.base+"/api/films?id="+encodeURIComponent(q.tmdbId)+"&idType=tmdb");
var res=await get(api,pageRef,{json:true,timeout:c.timeout});if(!res||!res.ok)return out;var data=null;try{data=JSON.parse(res.text||"")}catch(_e){data=null}if(!data||data.error)return out;
var title=s(q.title||data.title||data.title_fr||data.original_title||"");if(!title)return out;
var rows=serverRows(data),batch=[],rowSeen={},limit=Math.min(c.maxStreams,10),batchSize=Math.min(c.maxPlayers,8);
for(var bi=0;bi<rows.length&&batch.length<batchSize;bi++){var row=rows[bi],rowKey="";try{var ru=new URL(row.url,c.base);rowKey=ru.host+ru.pathname+ru.search}catch(_e){rowKey=s(row.url)}if(!rowKey||rowSeen[rowKey])continue;rowSeen[rowKey]=1;batch.push(row)}
var resolved=await Promise.all(batch.map(async function(row){var streamUrl=new URL(row.url,c.base).toString(),origin="";try{origin=new URL(streamUrl).origin}catch(_e){origin=c.base}var found=[];try{found=await mhResolveEmbedAll(streamUrl,pageRef,{host:row.host,timeout:Math.min(c.timeout,7000),parentRef:pageRef,maxResults:Math.min(c.maxStreams,4)})||[]}catch(_e){found=[]}return{row:row,origin:origin,found:found}}));
for(var ri=0;ri<resolved.length&&out.length<c.maxStreams&&out.length<limit;ri++){var item=resolved[ri],row=item.row,origin=item.origin,found=item.found;
  for(var gi=0;gi<found.length&&out.length<c.maxStreams&&out.length<limit;gi++){var got=found[gi];if(!got||!got.url)continue;
    var term={url:got.url,text:got.text};
    var fileKey="";try{var fu=new URL(got.url);fileKey=fu.host+fu.pathname}catch(_e){fileKey=s(got.url)}if(!fileKey||seen[fileKey])continue;
    seen[fileKey]=1;
    var lang=row.lang||"VF",label=(c.brand||"Movix")+" ["+lang+"]";
    var headers={"User-Agent":c.ua,"Referer":got.referer||origin+"/"};
    out.push({name:label+" "+title,title:label+" "+title,url:term.url,quality:quality(term.text),language:lang,headers:headers,provider:c.provider||"movix-fr",isDirect:true})}}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:c.provider||"movix-fr",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "provider": "movix-fr",
        "brand": str(cfg.get("brand") or "Movix"),
        "base": ("https://frembed.blog" if str(cfg.get("base") or "https://frembed.blog").rstrip("/").casefold() in {"https://frembed.cv", "http://frembed.cv"} else str(cfg.get("base") or "https://frembed.blog").rstrip("/")),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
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
