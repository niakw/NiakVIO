#!/usr/bin/env python3
"""HiAnime runtime Lego.

Current HiAnime exposes server-rendered search plus same-origin JSON endpoints:

* ``/search?keyword=`` -> anime cards with internal numeric id
* ``/api/theme/episode/list/{animeId}`` -> episode ids per season entry
* ``/api/theme/episode/servers?episodeId=`` -> base64 embed URLs

The MegaPlay embed exchanges its internal id at ``/stream/getSources`` for an
AES-CBC encrypted payload containing the HLS manifest URL. Only a 2xx manifest
whose body starts with ``#EXTM3U`` is returned.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.HIANIME.RUNTIME.V1"
MARKER = "NIAKVIO_HIANIME_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_HIANIME_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function arr(v){return Array.isArray(v)?v:[]}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function dec(v){return s(v).replace(/&#(\d+);/g,function(_,n){var x=parseInt(n,10);return x>0&&x<65536?String.fromCharCode(x):" "}).replace(/&#x([0-9a-f]+);/gi,function(_,n){var x=parseInt(n,16);return x>0&&x<65536?String.fromCharCode(x):" "}).replace(/&quot;/g,'"').replace(/&#0?39;|&#x27;|&apos;/g,"'").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&amp;/g,"&")}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function seasonOf(title){var m=/\b(\d{1,2})(?:st|nd|rd|th)\s+season\b/i.exec(s(title))||/\bseason\s+(\d{1,2})\b/i.exec(s(title));return m?parseInt(m[1],10):1}
function baseTitle(title){return norm(s(title).replace(/\([^)]*\)/g," ").replace(/\b(?:the\s+)?\d{1,2}(?:st|nd|rd|th)\s+season\b.*$/i," ").replace(/\bseason\s+\d{1,2}\b.*$/i," "))}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||{};
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
var aliases=uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,md.romaji_title,md.userPreferred,obj&&obj.title,obj&&obj.name,ctx.title,typeof first==="string"&&!/^\d+$/.test(first)?first:""]);
return{tmdbId:id,season:season,episode:episode,aliases:aliases}}
function addMeta(q,m){if(!m||typeof m!=="object")return;q.aliases=uniq(q.aliases.concat([m.title,m.name,m.original_title,m.original_name,m.english_title,m.romaji_title,m.userPreferred]))}
async function fillAliases(q){if(q.aliases.length||!q.tmdbId)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var row=cache["tv:"+q.tmdbId]||cache["movie:"+q.tmdbId];if(row&&row.metadata)addMeta(q,row.metadata)}}catch(_e){}
if(q.aliases.length)return;
try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:"tv",tmdbNamespace:"tv",season:q.season,episode:q.episode});if(res&&res.metadata)addMeta(q,res.metadata)}}catch(_e){}}
function H(ref,ajax,json){var h={"User-Agent":c.ua,"Accept":json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"en-US,en;q=0.9,fr-FR;q=0.8,fr;q=0.7","Referer":ref||c.base+"/"};if(ajax)h["X-Requested-With"]="XMLHttpRequest";return h}
async function get(url,ref,opt){opt=opt||{};var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},opt.timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:H(ref,opt.ajax,opt.json),signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:r.status,text:text,url:r.url||url}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
async function terminal(url,ref){try{var r=await get(url,ref,{timeout:c.timeout});if(!r||!r.ok)return null;if(!/^\s*#EXTM3U/i.test(r.text||""))return null;return{url:url,text:r.text}}catch(_e){return null}}
function attrs(tag){var out={},re=/([a-zA-Z0-9:_-]+)\s*=\s*"([^"]*)"/g,m;while((m=re.exec(tag))!==null)out[m[1].toLowerCase()]=dec(m[2]);return out}
function searchCards(html){var out=[],seen={},re=/<a\b[^>]*>/gi,m;while((m=re.exec(html||""))!==null){var tag=m[0];if(tag.indexOf("/watch/")<0)continue;var a=attrs(tag),href=a.href||"",id=a["data-id"]||"";var hm=/\/watch\/([a-z0-9-]+?)-(\d+)(?:[?#]|$)/i.exec(href);if(hm&&!id)id=hm[2];if(!/^\d+$/.test(id))continue;var title=a.title||a["aria-label"]||"";if(!title||seen[id])continue;seen[id]=1;out.push({id:id,title:dec(title),href:href,slug:hm?hm[1]:""})}return out}
function pickCard(cards,aliases,season){var best=null,bestScore=0,bestLen=0;
for(var j=0;j<aliases.length;j++){var q=baseTitle(aliases[j]);if(!q)continue;
  for(var i=0;i<cards.length;i++){var card=cards[i],cs=seasonOf(card.title);if(cs!==season)continue;var cb=baseTitle(card.title);if(!cb)continue;var score=0;
    if(cb===q)score=100;else if(cb.indexOf(q)===0&&cb.length-q.length<=8)score=85;
    if(!score)continue;
    if(score>bestScore||(score===bestScore&&(!best||card.title.length<bestLen))){best=card;bestScore=score;bestLen=card.title.length}}}
return bestScore>=85?best:null}
function parseEpisodes(html){var out=[],re=/<a\b[^>]*>/gi,m;while((m=re.exec(html||""))!==null){var tag=m[0];if(tag.indexOf("ep-item")<0)continue;var a=attrs(tag),num=Number(a["data-number"]),id=s(a["data-id"]);if(!Number.isInteger(num)||num<0||!/^\d+$/.test(id))continue;out.push({number:num,id:id})}return out}
function parseServers(html){var out=[],re=/<div\b[^>]*>/gi,m;while((m=re.exec(html||""))!==null){var tag=m[0];if(tag.indexOf("server-item")<0)continue;var a=attrs(tag),hash=dec(a["data-hash"]||""),type=s(a["data-type"]).toLowerCase(),name=s(a["data-server-name"]);if(!hash)continue;var url="";try{var pad=hash+ "=".repeat((4-hash.length%4)%4);url=atob(pad.replace(/-/g,"+").replace(/_/g,"/"))}catch(_e){url=""}if(!/^https?:\/\//i.test(url))continue;out.push({type:type,name:name,url:url})}return out}
function keyBytes(str,len){var out=new Uint8Array(len),src=s(str);for(var i=0;i<len&&i<src.length;i++)out[i]=src.charCodeAt(i)&255;return out}
async function decryptEnc(enc){try{var sub=g.crypto&&g.crypto.subtle;if(!sub)return null;
  var b64=s(enc).replace(/-/g,"+").replace(/_/g,"/");while(b64.length%4)b64+="=";var raw=atob(b64),bytes=new Uint8Array(raw.length);for(var i=0;i<raw.length;i++)bytes[i]=raw.charCodeAt(i)&255;
  var key=await sub.importKey("raw",keyBytes("i?LMTAx0Q6,:}50U",32),{name:"AES-CBC"},false,["decrypt"]);
  var plain=await sub.decrypt({name:"AES-CBC",iv:keyBytes("W0;27ToaUpl_P%'c",16)},key,bytes),u8=new Uint8Array(plain),txt="";for(var k=0;k<u8.length;k++)txt+=String.fromCharCode(u8[k]);
  return JSON.parse(txt)}catch(_e){return null}}
function pickSource(data){if(!data||typeof data!=="object")return "";if(Array.isArray(data.sources)){for(var i=0;i<data.sources.length;i++){var r=data.sources[i]||{},u=s(r.file||r.url||r.src);if(/^https?:\/\//i.test(u))return u}}
if(typeof data.file==="string"&&/^https?:\/\//i.test(data.file))return data.file;return ""}
async function megaplayStream(embed){try{var u=new URL(embed),origin=u.protocol+"//"+u.host;
  var page=await get(embed,c.base+"/",{timeout:c.timeout});if(!page||!page.ok)return null;
  var m=/id=["']megaplay-player["'][\s\S]{0,400}?data-id=["'](\d+)["']/i.exec(page.text||"")||/data-id=["'](\d+)["']/i.exec(page.text||"");if(!m)return null;
  var api=origin+"/stream/getSources?id="+encodeURIComponent(m[1])+"&platform=OTHER&st=other&s=tcdn";
  var res=await get(api,embed,{ajax:true,json:true,timeout:c.timeout});if(!res||!res.ok)return null;
  var data=null;try{data=JSON.parse(res.text||"")}catch(_e){data=null}if(!data)return null;
  var file="";if(typeof data.enc==="string"&&data.enc){var obj=await decryptEnc(data.enc);file=pickSource(obj)}if(!file)file=pickSource(data);
  if(!/^https?:\/\//i.test(file))return null;
  var term=await terminal(file,origin+"/");if(!term)return null;
  return{url:file,quality:quality(term.text),embedOrigin:origin}}
catch(_e){return null}}
async function resolve(args){var q=request(args),out=[],seen={};await fillAliases(q);if(!q.aliases.length)return out;
var card=null;for(var a=0;a<q.aliases.length&&!card&&a<4;a++){var htmlRes=await get(c.base+"/search?keyword="+encodeURIComponent(q.aliases[a]),c.base+"/",{timeout:c.timeout});if(!htmlRes||!htmlRes.ok)continue;card=pickCard(searchCards(htmlRes.text),q.aliases,q.season)}
if(!card)return out;
var epRes=await get(c.base+"/api/theme/episode/list/"+encodeURIComponent(card.id),c.base+"/watch/"+encodeURIComponent(card.slug+"-"+card.id),{ajax:true,json:true,timeout:c.timeout});if(!epRes||!epRes.ok)return out;
var eps=[];try{var ej=JSON.parse(epRes.text||"");eps=parseEpisodes(ej&&ej.html||"")}catch(_e){return out}
var target=null;for(var i=0;i<eps.length;i++)if(eps[i].number===q.episode){target=eps[i];break}if(!target)return out;
var srvRes=await get(c.base+"/api/theme/episode/servers?episodeId="+encodeURIComponent(target.id),c.base+"/watch/"+encodeURIComponent(card.slug+"-"+card.id+"?ep="+target.id),{ajax:true,json:true,timeout:c.timeout});if(!srvRes||!srvRes.ok)return out;
var servers=[];try{var sj=JSON.parse(srvRes.text||"");servers=parseServers(sj&&sj.html||"")}catch(_e){return out}
// English sub first, then dub. Prefer MegaPlay embeds and try other servers after.
function rank(x){var r=0;if(/megaplay/i.test(x.url)||/megaplay/i.test(x.name))r+=10;if(x.type==="sub")r+=5;return r}
servers.sort(function(x,y){return rank(y)-rank(x)});
for(var k=0;k<servers.length&&out.length<c.maxStreams&&k<c.maxPlayers;k++){var srv=servers[k];if(seen[srv.url])continue;seen[srv.url]=1;
  if(/megaplay\./i.test(srv.url)){var media=await megaplayStream(srv.url);if(!media||!media.url||seen[media.url])continue;seen[media.url]=1;
    var lang=srv.type==="dub"?"VF":"VOSTFR";var label="HiAnime ["+lang+"]";
    out.push({name:label,title:label+" "+(card.title||"")+" E"+q.episode,url:media.url,quality:media.quality,language:lang,headers:H(media.embedOrigin+"/"),provider:"hianime",isDirect:true})}}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"hianime",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://hianime.fm").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "maxPlayers": max(1, min(int(cfg.get("max_players") or 40), 40)),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 8000),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "searchPath": "/search?keyword={query}",
            "episodeListPath": "/api/theme/episode/list/{animeId}",
            "serversPath": "/api/theme/episode/servers?episodeId={episodeId}",
            "megaplaySources": "/stream/getSources?id={dataId}&platform=OTHER&st=other&s=tcdn",
            "terminal": "2xx + EXTM3U",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
