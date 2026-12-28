#!/usr/bin/env python3
"""FlixHQ runtime Lego (search slug + players token + Vidmoly HLS).

FlixHQ search pages expose watch-movie/watch-series slugs.  Each watch page
carries a base64 players token.  Posting it to /ajax/ajax.php returns the
server list; the Vidmoly embed exposes a plain signed HLS manifest.  Only a
2xx manifest whose body starts with ``#EXTM3U`` is returned.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.FLIXHQ.RUNTIME.V1"
MARKER = "NIAKVIO_FLIXHQ_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_FLIXHQ_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function dec(v){return s(v).replace(/&#(\d+);/g,function(_,n){var x=parseInt(n,10);return x>0&&x<65536?String.fromCharCode(x):" "}).replace(/&#x([0-9a-f]+);/gi,function(_,n){var x=parseInt(n,16);return x>0&&x<65536?String.fromCharCode(x):" "}).replace(/&quot;/g,'"').replace(/&#0?39;|&#x27;|&apos;/g,"'").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&amp;/g,"&")}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function pad2(n){return (n<10?"0":"")+n}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||{};
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"").toLowerCase();
var semantic=media==="anime"?"anime":(media==="movie"?"movie":"tv");
if(media==="series")media="tv";
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
var isTv=/tv|serie|series|anime|show/.test(media)||(obj&&obj.season!=null)||(typeof args[2]==="number"&&args[2]>=0&&media!=="movie");
var aliases=uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title]);
return{tmdbId:id,isTv:isTv,semantic:semantic,mediaType:isTv?(semantic==="anime"?"anime":"tv"):"movie",season:season,episode:episode,aliases:aliases,title:s(md.title||md.name||md.original_title||md.original_name||"")}}
async function fillTitle(q){if(q.title)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var key=(q.isTv?"tv:":"movie:")+q.tmdbId,row=cache[key];if(row&&typeof row.then==="function")row=await row;var md=row&&(row.metadata||row);if(md&&typeof md==="object"){q.title=s(md.title||md.name||md.original_title||md.original_name);var extra=[md.original_title,md.original_name,md.english_title];for(var i=0;i<extra.length;i++)if(extra[i])q.aliases.push(s(extra[i]));if(q.title)return}}}catch(_e){}
try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.isTv?"tv":"movie",tmdbNamespace:q.isTv?"tv":"movie",season:q.season,episode:q.episode});var md2=res&&(res.metadata||res);if(md2&&typeof md2==="object"){q.title=s(md2.title||md2.name||md2.original_title||md2.original_name);var extra2=[md2.original_title,md2.original_name,md2.english_title];for(var j=0;j<extra2.length;j++)if(extra2[j])q.aliases.push(s(extra2[j]))}}}catch(_e){}}
function H(ref,json){var h={"User-Agent":c.ua,"Accept":json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"en-US,en;q=0.9,fr-FR;q=0.8","Referer":ref||c.base+"/"};if(json)h["Origin"]=c.base;return h}
async function req(url,opt){opt=opt||{};var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},opt.timeout||c.timeout)}
var headers=H(opt.ref,opt.json);if(opt.form){headers["Content-Type"]=opt.form.type;headers["X-Requested-With"]="XMLHttpRequest";headers["Accept"]="application/json,text/plain,*/*"}
var init={method:opt.method||"GET",redirect:"follow",headers:headers,signal:ctrl?ctrl.signal:undefined};if(opt.body!=null)init.body=opt.body;
var r=await g.fetch(url,init);var text=await r.text();return{ok:!!r.ok,status:r.status,text:text,url:r.url||url}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function normSlug(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/['’]/g,"").replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")}
function aliasesOf(q){var out=[],seen={};for(var i=0;i<q.aliases.length;i++){var n=normSlug(q.aliases[i]);if(n&&!seen[n]){seen[n]=1;out.push(n)}}return out}
function pageSlug(url,kind){var m=new RegExp("/"+kind+"/([^/]+)/?$","i").exec(url||"");if(!m)return"";var x=s(m[1]).replace(/-watch-online$/i,"");x=x.replace(/-\d{4}$/,"");return normSlug(x)}
function pickFromSearch(html,q,aliases){var kind=q.isTv?"watch-series":"watch-movie",re=new RegExp("https?://[^\"'<>\\s]+/"+kind+"/[^\"'<>\\s]+","gi"),m,best="";
while((m=re.exec(dec(html||"")))!==null){var u=m[0].replace(/[),;]+$/,"");var slug=pageSlug(u,kind);if(!slug)continue;for(var i=0;i<aliases.length;i++){if(slug===aliases[i]){best=u;break}}if(best)break}return best}
function multipart(field,value){var b="----NIAKVIO"+Math.random().toString(36).slice(2)+Date.now().toString(36);var body="--"+b+"\r\nContent-Disposition: form-data; name=\""+field+"\"\r\n\r\n"+value+"\r\n--"+b+"--\r\n";return{body:body,type:"multipart/form-data; boundary="+b}}
function mediaUrl(page){var txt=dec(page.text||""),full=txt,patterns=[/["']?file["']?\s*:\s*["'](https?:\/\/[^"']+\.m3u8[^"']*)["']/i,/https?:\/\/[^"'<>\\\s]+\.m3u8[^"'<>\\\s]*/i];for(var i=0;i<patterns.length;i++){var m=patterns[i].exec(full);if(m){var u=m[1]||m[0];if(u.indexOf("//")===0)u="https:"+u;try{u=new URL(u,page.url||c.base).toString()}catch(_e){continue}if(/^https?:/i.test(u))return u}}return""}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
async function terminal(url,ref){var r=await req(url,{ref:ref,timeout:c.timeout});if(!r||!r.ok)return null;if(!/^\s*#EXTM3U/i.test(r.text||""))return null;return{url:r.url||url,text:r.text}}
async function resolve(args){var q=request(args),out=[],seen={};if(!/^\d+$/.test(q.tmdbId||""))return out;await fillTitle(q);
var aliases=aliasesOf(q);if(!aliases.length)return out;
var pageUrl="";for(var ai=0;ai<Math.min(q.aliases.length,3)&&!pageUrl;ai++){var query=s(q.aliases[ai]);if(!query)continue;var sr=await req(c.base+"/search?keyword="+encodeURIComponent(query),{ref:c.base+"/",timeout:c.timeout});if(sr&&sr.ok)pageUrl=pickFromSearch(sr.text,q,aliases)}
if(!pageUrl)return out;
var playUrl=pageUrl;if(q.isTv){var sm=/\/watch-(?:series|tv)\/([^/]+)\/?$/i.exec(pageUrl);if(!sm)return out;playUrl=c.base+"/episode/"+sm[1]+"/s"+pad2(q.season)+"-e"+pad2(q.episode)+"/"}
var page=await req(playUrl,{ref:c.base+"/",timeout:c.timeout});if(!page||!page.ok)return out;var tm=/data-token="([^"]+)"/.exec(page.text||"");if(!tm)return out;var token=dec(tm[1]);if(!token)return out;
var form=multipart(q.isTv?"players_show":"players",token);var aj=await req(c.base+"/ajax/ajax.php",{method:"POST",body:form.body,form:{type:form.type},ref:playUrl,timeout:c.timeout});if(!aj||!aj.ok)return out;
var servers=null;try{servers=JSON.parse(aj.text||"")}catch(_e){servers=null}if(!Array.isArray(servers))return out;
var rows=servers.filter(function(x){return x&&typeof x==="object"&&s(x.link)}).map(function(x){var link=s(x.link),name=s(x.name),host="";try{host=new URL(link).hostname}catch(_e){}var rank=/kaembed|vidmoly/i.test(host+name)?0:(/mfw|filemoon|streamwish/i.test(host)?1:5);return{link:link,name:name,rank:rank}});rows.sort(function(a,b){return a.rank-b.rank});
for(var i=0;i<rows.length&&out.length<c.maxStreams&&i<c.maxPlayers;i++){var row=rows[i];var emb=await req(row.link,{ref:playUrl,timeout:c.embedTimeout||c.timeout});if(!emb||!emb.ok)continue;var file=mediaUrl(emb);if(!file)continue;var fileKey=file;if(seen[fileKey])continue;
var origin="";try{origin=new URL(emb.url||row.link).origin}catch(_e){origin=c.base}var term=await terminal(file,origin+"/");if(!term)continue;var termKey=(term.url||file);if(seen[termKey])continue;seen[fileKey]=1;seen[termKey]=1;
var label=(c.brand||"FlixHQ")+" "+(q.title||"");out.push({name:label,title:label,url:term.url,quality:quality(term.text),language:"Original",headers:{"User-Agent":c.ua,"Referer":origin+"/"},provider:c.provider||"flixhq",isDirect:true,niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.mediaType,niakvioIdentitySeason:q.isTv?q.season:0,niakvioIdentityEpisode:q.isTv?q.episode:0,niakvioPresentationOnly:true})}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:c.provider||"flixhq",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "provider": "flixhq",
        "brand": str(cfg.get("brand") or "FlixHQ"),
        "base": str(cfg.get("base") or "https://flixhqz.net").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "maxPlayers": max(1, min(int(cfg.get("max_players") or 40), 40)),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 9000),
        "embedTimeout": int(cfg.get("embed_timeout_ms") or 20000),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "discovery": "search-slug-exact",
            "playersApi": "/ajax/ajax.php players|players_show",
            "player": "Vidmoly embed -> plain signed HLS",
            "terminal": "2xx + EXTM3U",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
