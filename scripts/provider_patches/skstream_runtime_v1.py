#!/usr/bin/env python3
"""Skstream runtime Lego (DLE sitemap lookup + Uqload packed JWPlayer HLS).

Skstream search is disabled, but its four public sitemap shards list every
movie and episode URL.  The lego resolves a TMDB title from the runtime title
metadata, finds the exact slug in the sitemap, reads the DLE player rows and
unpacks the Uqload embed to a signed HLS manifest.  Only a 2xx manifest whose
body starts with ``#EXTM3U`` is returned.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.SKSTREAM.RUNTIME.V1"
MARKER = "NIAKVIO_SKSTREAM_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_SKSTREAM_RUNTIME_V1 */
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
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var key=(q.isTv?"tv:":"movie:")+q.tmdbId,row=cache[key];if(row&&typeof row.then==="function")row=await row;var md=row&&(row.metadata||row);if(md&&typeof md==="object"){q.title=s(md.title||md.name||md.original_title||md.original_name);var extra=[md.original_title,md.original_name,md.english_title];for(var i=0;i<extra.length;i++)if(extra[i])q.aliases.push(s(extra[i]));if(q.title)return}}}catch(_e){}
try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.isTv?"tv":"movie",tmdbNamespace:q.isTv?"tv":"movie",season:q.season,episode:q.episode});var md2=res&&(res.metadata||res);if(md2&&typeof md2==="object"){q.title=s(md2.title||md2.name||md2.original_title||md2.original_name);var extra2=[md2.original_title,md2.original_name,md2.english_title];for(var j=0;j<extra2.length;j++)if(extra2[j])q.aliases.push(s(extra2[j]))}}}catch(_e){}}
function H(ref,json){var h={"User-Agent":c.ua,"Accept":json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7","Referer":ref||c.base+"/"};if(json)h["Origin"]=c.base;return h}
async function req(url,opt){opt=opt||{};var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},opt.timeout||c.timeout)}
var headers=H(opt.ref,opt.json);if(opt.form){headers["Content-Type"]="application/x-www-form-urlencoded; charset=UTF-8";headers["X-Requested-With"]="XMLHttpRequest";headers["Accept"]="*/*"}
var init={method:opt.method||"GET",redirect:"follow",headers:headers,signal:ctrl?ctrl.signal:undefined};if(opt.body!=null)init.body=opt.body;
var r=await g.fetch(url,init);var text=await r.text();return{ok:!!r.ok,status:r.status,text:text,url:r.url||url}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function normSlug(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/['’]/g,"").replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")}
function aliasesOf(q){var out=[],seen={};for(var i=0;i<q.aliases.length;i++){var n=normSlug(q.aliases[i]);if(n&&!seen[n]){seen[n]=1;out.push(n)}}return out}
function slugMatches(raw,aliases){var rv=s(raw),lo=normSlug(rv).toLowerCase();if(!lo)return false;for(var i=0;i<aliases.length;i++){if(lo===aliases[i])return true}var m=/^(.+)-([A-Za-z0-9]{3,6})$/.exec(rv);if(m&&/[A-Za-z]/.test(m[2])&&/\d/.test(m[2])){var base=normSlug(m[1]).toLowerCase();for(var j=0;j<aliases.length;j++){if(base===aliases[j])return true}}return false}
async function sitemapUrls(){var cache=g.__nuvioSkstreamSitemapV1;if(cache&&cache.urls&&Date.now()-cache.at<c.cacheTtl)return cache.urls;if(cache&&cache.promise&&Date.now()-cache.at<c.cacheTtl)return cache.promise;
var promise=(async function(){var list=[],seen={},index=await req(c.base+"/sitemap.xml",{timeout:c.sitemapTimeout});if(index&&index.ok){var re=/<loc>([^<]+)<\/loc>/gi,m;while((m=re.exec(index.text||""))!==null){var u=dec(m[1]);if(/\.xml(\?|$)/i.test(u)&&!seen[u]){seen[u]=1;list.push(u)}}}if(!list.length){for(var i=1;i<=4;i++)list.push(c.base+"/uploads/sitemap"+i+".xml")}
var parts=await Promise.all(list.map(function(u){return req(u,{timeout:c.sitemapTimeout}).then(function(r){return r&&r.ok?r.text:""}).catch(function(){return""})}));var urls=[],us={};for(var j=0;j<parts.length;j++){var txt=parts[j]||"",rr=/<loc>([^<]+)<\/loc>/gi,mm;while((mm=rr.exec(txt))!==null){var v=dec(mm[1]);if(/(\/films-en-illimite\/|\/series-en-illimite\/)/i.test(v)&&!us[v]){us[v]=1;urls.push(v)}}}return urls})();
try{g.__nuvioSkstreamSitemapV1={at:Date.now(),promise:promise};var urls=await promise;if(urls&&urls.length)g.__nuvioSkstreamSitemapV1={at:Date.now(),urls:urls};return urls||[]}catch(_e){return[]}}
function pickPage(urls,q,aliases){var i;if(q.isTv){
var epRe=new RegExp("/series-en-illimite/[^/]+/(\\d+)-([^/]+)/"+q.season+"-season/"+q.episode+"-episode\\.html$","i");
for(i=0;i<urls.length;i++){var u=urls[i];if(u.indexOf("/series-en-illimite/")<0)continue;var m=epRe.exec(u);if(m&&slugMatches(m[2],aliases))return u}
var baseRe=/\/series-en-illimite\/[^/]+\/(\d+)-([^/]+)\.html$/i;
for(i=0;i<urls.length;i++){var b=urls[i];if(!baseRe.test(b))continue;var bm=baseRe.exec(b);if(bm&&slugMatches(bm[2],aliases))return b.replace(/\.html$/i,"")+"/"+q.season+"-season/"+q.episode+"-episode.html"}
return""}
var filmRe=/\/films-en-illimite\/[^/]+\/(\d+)-([^/]+)\.html$/i;
for(i=0;i<urls.length;i++){var f=urls[i];if(f.indexOf("/films-en-illimite/")<0)continue;var fm=filmRe.exec(f);if(fm&&slugMatches(fm[2],aliases))return f}return""}
function rowsFrom(text,isTv){var out=[],seen={},re=isTv?/playEpisode(?:Main)?\(\s*this\s*,\s*['"](\d+)['"]\s*,\s*['"]([^'"]+)['"]/g:/getxfield\(\s*['"](\d+)['"]\s*,\s*['"]([^'"]+)['"]/g,m;
while((m=re.exec(text||""))!==null){var id=s(m[1]),xf=s(m[2]).toLowerCase(),key=id+":"+xf;if(!id||!xf||seen[key])continue;seen[key]=1;
var snip=(text||"").slice(Math.max(0,m.index-250),m.index+650).toLowerCase();var lang=/vostfr/.test(snip)?"VOSTFR":"VF";out.push({id:id,xf:xf,lang:lang,rank:xf==="uqload"?0:(xf==="younetu"?1:5)})}
out.sort(function(a,b){return a.rank-b.rank});return out}
function toBase(n,b){var d="0123456789abcdefghijklmnopqrstuvwxyz",out="";while(n>0){out=d.charAt(n%b)+out;n=Math.floor(n/b)}return out||"0"}
function unpack(text){try{var m=/eval\(function\(p,a,c,k,e,d\)\{[\s\S]*?\}\('([\s\S]*?)',(\d+),(\d+),'([\s\S]*?)'\.split\('\|'\)/.exec(text||"");if(!m)return"";var p=m[1],a=parseInt(m[2],10),c=parseInt(m[3],10),k=m[4].split("|");if(!a||!c||!k.length)return"";for(var i=c-1;i>=0;i--){var rep=k[i];if(!rep)continue;var tok=toBase(i,a);p=p.replace(new RegExp("\\b"+tok.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")+"\\b","g"),function(){return rep})}return p}catch(_e){return""}}
function mediaUrl(page){var txt=dec(page.text||""),un=unpack(txt),full=un||txt,patterns=[/["']?file["']?\s*:\s*["'](https?:\/\/[^"']+)["']/i,/https?:\/\/[^"'<>\\\s]+\.m3u8[^"'<>\\\s]*/i];for(var i=0;i<patterns.length;i++){var m=patterns[i].exec(full);if(m){var u=m[1]||m[0];if(u.indexOf("//")===0)u="https:"+u;try{u=new URL(u,page.url||c.base).toString()}catch(_e){continue}if(/^https?:/i.test(u))return u}}return""}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
function embedFrom(html){var t=dec(html||""),m=/https?:\/\/[^"'\s<>\\]+/.exec(t);if(!m)return"";var u=m[0].replace(/[),;]+$/,"");if(u.indexOf("//")===0)u="https:"+u;return/^https?:\/\//i.test(u)?u:""}
async function terminal(url,ref){var r=await req(url,{ref:ref,timeout:c.timeout});if(!r||!r.ok)return null;if(!/^\s*#EXTM3U/i.test(r.text||""))return null;return{url:r.url||url,text:r.text}}
async function resolve(args){var q=request(args),out=[],seen={};if(!/^\d+$/.test(q.tmdbId||""))return out;await fillTitle(q);
var aliases=aliasesOf(q);if(!aliases.length)return out;var urls=await sitemapUrls();if(!urls.length)return out;
var page=pickPage(urls,q,aliases);if(!page)return out;
var pageRes=await req(page,{ref:c.base+"/",timeout:c.timeout});if(!pageRes||!pageRes.ok)return out;
var rows=rowsFrom(pageRes.text,q.isTv).filter(function(r){return r.xf==="uqload"});if(!rows.length)return out;
for(var i=0;i<rows.length&&out.length<c.maxStreams&&i<c.maxPlayers;i++){var row=rows[i],ajax=null;
if(q.isTv){ajax=await req(c.base+"/engine/ajax/Season.php",{method:"POST",body:"id="+encodeURIComponent(row.id)+"&xfield="+encodeURIComponent(row.xf)+"&action=playEpisode",ref:page,form:true,timeout:c.timeout})}
else{ajax=await req(c.base+"/engine/ajax/getxfield.php?id="+encodeURIComponent(row.id)+"&xfield="+encodeURIComponent(row.xf),{ref:page,timeout:c.timeout})}
if(!ajax||!ajax.ok)continue;var embed=embedFrom(ajax.text);if(!embed)continue;
var emb=await req(embed,{ref:c.base+"/",timeout:c.timeout});if(!emb||!emb.ok)continue;
var file=mediaUrl(emb);if(!file)continue;var fileKey=file;if(seen[fileKey])continue;
var origin="";try{origin=new URL(emb.url||embed).origin}catch(_e){origin=c.base}
var term=await terminal(file,origin+"/");if(!term)continue;var termKey=(term.url||file);if(seen[termKey])continue;seen[fileKey]=1;seen[termKey]=1;
var label=(c.brand||"Skstream")+" ["+row.lang+"] "+(q.title||"");out.push({name:label,title:label,url:term.url,quality:quality(term.text),language:row.lang,headers:{"User-Agent":c.ua,"Referer":origin+"/"},provider:c.provider||"skstream",isDirect:true})}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:c.provider||"skstream",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "provider": "skstream",
        "brand": str(cfg.get("brand") or "Skstream"),
        "base": str(cfg.get("base") or "https://wvw.skstream.rip").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "maxPlayers": max(1, min(int(cfg.get("max_players") or 40), 40)),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 9000),
        "sitemapTimeout": int(cfg.get("sitemap_timeout_ms") or 15000),
        "cacheTtl": int(cfg.get("sitemap_cache_ttl_ms") or 600000),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "discovery": "sitemap-slug-exact",
            "player": "Uqload packed JWPlayer -> signed HLS",
            "terminal": "2xx + EXTM3U",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
