#!/usr/bin/env python3
"""FshareTV runtime Lego (public movie page + signed media redirect).

FshareTV movie pages are public HTML and expose the player token through
``Movie.setSource(token, quality, "movie")``.  The same-origin endpoint
``/api/file/{token}/source?trailer=...&type=watch`` returns the quality list.
Each media URL redirects to a signed MP4 on the CDN; only a 2xx/206 video/mp4
response is returned.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.FSHARETV.RUNTIME.V1"
MARKER = "NIAKVIO_FSHARETV_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_FSHARETV_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function stripHtml(v){var src=String(v==null?"":v),out="",tag=false;for(var i=0;i<src.length;i++){var c=src.charAt(i);if(tag){if(c===">")tag=false;continue}if(c==="<"){tag=true;continue}out+=c}return out}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function dec(v){return s(v).replace(/&#(\d+);/g,function(_,n){var x=parseInt(n,10);return x>0&&x<65536?String.fromCharCode(x):" "}).replace(/&#x([0-9a-f]+);/gi,function(_,n){var x=parseInt(n,16);return x>0&&x<65536?String.fromCharCode(x):" "}).replace(/&quot;/g,'"').replace(/&#0?39;|&#x27;|&apos;/g,"'").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&amp;/g,"&")}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||{};
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
var media=s((obj&&(obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.mediaType||ctx.type||"movie").toLowerCase();
var year=s(md.release_date||md.first_air_date||md.year||ctx.year||(obj&&obj.year)||"").slice(0,4);
var aliases=uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title]);
return{tmdbId:id,mediaType:media,year:year,aliases:aliases,title:s(md.title||md.name||md.original_title||md.original_name||"")}}
async function fillMeta(q){if(q.title&&q.aliases.length)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var row=cache["tv:"+q.tmdbId]||cache["movie:"+q.tmdbId];if(row&&row.metadata){var m=row.metadata;q.aliases=uniq(q.aliases.concat([m.title,m.name,m.original_title,m.original_name]));if(!q.title)q.title=s(m.title||m.name||m.original_title||m.original_name);if(!q.year)q.year=s(m.release_date||m.first_air_date||m.year||"").slice(0,4);return}}}catch(_e){}
try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.mediaType||"movie",tmdbNamespace:"movie"});if(res&&res.metadata){var m2=res.metadata;q.aliases=uniq(q.aliases.concat([m2.title,m2.name,m2.original_title,m2.original_name]));if(!q.title)q.title=s(m2.title||m2.name||m2.original_title||m2.original_name);if(!q.year)q.year=s(m2.release_date||m2.first_air_date||m2.year||"").slice(0,4)}}}catch(_e){}}
function H(ref,json,extra){var h={"User-Agent":c.ua,"Accept":json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"en-US,en;q=0.9,fr-FR;q=0.8,fr;q=0.7","Referer":ref||c.base+"/"};if(json){h["Accept"]="application/json,text/plain,*/*"}if(extra&&typeof extra==="object")for(var k in extra)if(Object.prototype.hasOwnProperty.call(extra,k))h[k]=extra[k];return h}
async function get(url,ref,opt){opt=opt||{};var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},opt.timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:H(ref,opt.json,opt.headers),signal:ctrl?ctrl.signal:undefined});var text=await r.text();var hs={};try{r.headers.forEach(function(v,k){hs[k.toLowerCase()]=v})}catch(_e){}
return{ok:!!r.ok,status:r.status,text:text,url:r.url||url,headers:hs}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function cards(html){var out=[],seen={},re=/<a\b[^>]*href=["'](\/movie\/[^"']+)["'][^>]*>[\s\S]{0,1400}?<b>\s*([\s\S]*?)<\/b>/gi,m;while((m=re.exec(html||""))!==null){var path=dec(m[1]),raw=dec(stripHtml(m[2])).replace(/\s+/g," ").trim();if(!path||seen[path])continue;seen[path]=1;var ym=/\((\d{4})\)\s*$/.exec(raw),title=raw.replace(/\s*\(\d{4}\)\s*$/,"").trim();out.push({path:path,title:title,year:ym?ym[1]:""})}return out}
function pickCard(list,aliases,year){var best=null,bestScore=0;
for(var j=0;j<aliases.length;j++){var q=norm(aliases[j]);if(!q)continue;
  for(var i=0;i<list.length;i++){var card=list[i],ct=norm(card.title);if(!ct)continue;var score=0;
    if(ct===q)score=100;else if(ct.indexOf(q)===0&&ct.length-q.length<=8)score=82;else if(ct.indexOf(q)>=0&&q.length>=4)score=72;
    if(!score)continue;
    if(year&&card.year){if(card.year===year)score+=12;else if(Math.abs(Number(card.year)-Number(year))>1)continue;else score+=3}
    if(score>bestScore){best=card;bestScore=score}}}
return bestScore>=80?best:null}
function parsePlayer(html){var text=html||"";var sm=/Movie\.setSource\(\s*['"]([^'"]+)['"]/i.exec(text);if(!sm)return null;
var tm=/(?:id=["']trailer["'][^>]*value=["']([^"']*)["'])|(?:value=["']([^"']*)["'][^>]*id=["']trailer["'])/i.exec(text);var trailer=tm?(tm[1]||tm[2]||""):"";
var title="";var ti=/<title>([\s\S]*?)<\/title>/i.exec(text);if(ti){title=dec(ti[1]).replace(/\s*[-|]\s*FshareTV.*$/i,"").replace(/^Watch\s+/i,"").replace(/\s+Full Movie.*$/i,"").trim()}
return{token:sm[1],trailer:trailer,pageTitle:title}}
function qualityNum(q){var n=Number(q&&q.quality);return Number.isFinite(n)&&n>0?n:0}
function sourceRows(data){var out=[],seen={};function add(row){if(!row||typeof row!=="object")return;var u=s(row.src);if(!u||seen[u])return;if(!/^\/api\/media\/|^https?:\/\//i.test(u))return;seen[u]=1;out.push({src:u,quality:qualityNum(row)||parseInt(s(row.label),10)||0,label:s(row.label),storage:s(row.storage),selected:row.selected===true})}
if(data&&Array.isArray(data.sources))for(var i=0;i<data.sources.length;i++)add(data.sources[i]);
if(data&&Array.isArray(data.backups))for(var b=0;b<data.backups.length;b++)add(data.backups[b]);
if(data&&Array.isArray(data.alternatives)){for(var a=0;a<data.alternatives.length;a++){var grp=data.alternatives[a];if(Array.isArray(grp)){for(var g=0;g<grp.length;g++)add(grp[g])}else{add(grp)}}}
out.sort(function(a,b){if(a.selected!==b.selected)return a.selected?-1:1;return b.quality-a.quality});return out}
async function resolve(args){var q=request(args),out=[],seen={},seenFinal={};if(!/^\d+$/.test(q.tmdbId||""))return out;await fillMeta(q);if(!q.aliases.length)return out;
var card=null;for(var a=0;a<q.aliases.length&&!card&&a<3;a++){var sr=await get(c.base+"/search?q="+encodeURIComponent(q.aliases[a]),c.base+"/",{timeout:c.timeout});if(!sr||!sr.ok)continue;card=pickCard(cards(sr.text),q.aliases,q.year)}
if(!card)return out;
var pageUrl=new URL(card.path,c.base).toString();var pr=await get(pageUrl,c.base+"/",{timeout:c.timeout});if(!pr||!pr.ok)return out;var player=parsePlayer(pr.text);if(!player||!player.token)return out;
var watchRef=c.base+card.path.replace(/^\/movie\//,"/w/");
var api=c.base+"/api/file/"+player.token+"/source?trailer="+encodeURIComponent(player.trailer||"")+"&type=watch";
var ar=await get(api,watchRef,{json:true,timeout:c.timeout});if(!ar||!ar.ok)return out;var data=null;try{data=JSON.parse(ar.text||"")}catch(_e){data=null}if(!data||!data.data||!data.data.file)return out;
var title=s(q.title||player.pageTitle||card.title);if(!title)return out;
var rows=sourceRows(data.data.file);
for(var i=0;i<rows.length&&out.length<c.maxStreams;i++){var row=rows[i],mediaUrl=new URL(row.src,c.base).toString();if(seen[mediaUrl])continue;seen[mediaUrl]=1;
  var probe=await get(mediaUrl,watchRef,{timeout:c.timeout,headers:{"Range":"bytes=0-2047"}});if(!probe||!probe.ok)continue;
  var ct=s(probe.headers&&probe.headers["content-type"]).toLowerCase();var finalUrl=s(probe.url||mediaUrl);if(!/^https?:\/\//i.test(finalUrl)||seenFinal[finalUrl])continue;seenFinal[finalUrl]=1;
  if(!(/video\//.test(ct)||/\.mp4(?:[?#]|$)/i.test(finalUrl)||/bytes\s+\d+-\d+\//i.test(s(probe.headers&&probe.headers["content-range"]))))continue;
  var qual=row.quality?row.quality+"p":(row.label||"HD");var label="Fsharetv ["+(qual||"HD")+"]";
  out.push({name:label+" "+title,title:label+" "+title,url:finalUrl,quality:qual,language:"en",headers:{"User-Agent":c.ua,"Referer":c.base+"/"},provider:"fsharetv",isDirect:true})}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"fsharetv",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://fsharetv.co").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "maxPlayers": max(1, min(int(cfg.get("max_players") or 40), 40)),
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
            "searchPath": "/search?q={query}",
            "moviePath": "/movie/{slug}",
            "sourceApi": "/api/file/{token}/source?trailer={trailer}&type=watch",
            "terminal": "2xx/206 video/mp4 (signed media redirect)",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
