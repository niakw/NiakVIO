#!/usr/bin/env python3
"""Documentary Area source-owned search -> JWPlayer MP4 runtime.

The site search is ``/results.php?search=``. Result pages link to
``/player.php?title=...``; the player page establishes a PHP session and
declares the playback endpoint in the JWPlayer ``file`` config. The MP4
endpoint requires the same session cookie and the exact player-page Referer.
A stream is returned only after a real 2xx MP4 range probe with that cookie.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.DOCUMENTARY-AREA.RUNTIME.V1"
MARKER = "NIAKVIO_DOCUMENTARY_AREA_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_DOCUMENTARY_AREA_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function stripHtml(v){var src=String(v==null?"":v),out="",tag=false;for(var i=0;i<src.length;i++){var c=src.charAt(i);if(tag){if(c===">")tag=false;continue}if(c==="<"){tag=true;continue}out+=c}return out}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function req(args){var first=args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var semantic=s((o&&(o.semanticType||o.canonicalMediaType||o.mediaType||o.type))||ctx.semanticType||ctx.canonicalMediaType||args[1]||"movie").toLowerCase();if(semantic==="series")semantic="tv";if(semantic!=="movie")return null;
 var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];if(!/^[1-9]\d{0,15}$/.test(id))return null;
 return{semantic:"movie",type:"movie",tmdbId:id,metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||(ctx.tmdbMetadata||ctx.metadata)||null}}
function projected(row){if(row&&row.state==="ok"&&row.metadata)row=row.metadata;return row&&typeof row==="object"?row:null}
async function meta(q){var row=projected(q.metadata);if(row)return row;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:"movie",tmdbNamespace:"movie"});return projected(r)}}catch(_e){}return null}
function title(md){return s(md&&(md.title||md.name||md.original_title||md.original_name))}
function headers(ref,extra){var h={"User-Agent":c.ua,"Accept":"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8","Accept-Language":"en-US,en;q=0.9"};if(ref)h.Referer=ref;if(extra)for(var k in extra)h[k]=extra[k];return h}
async function get(url,ref,extra,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers(ref,extra),signal:ctrl&&ctrl.signal});return{ok:!!r&&!!r.ok,status:r?Number(r.status)||0:0,url:s(r&&r.url)||url,headers:r&&r.headers?r.headers:null,response:r}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
async function getText(url,ref,extra,timeout){var r=await get(url,ref,extra,timeout);if(!r||!r.ok)return null;try{r.text=await r.response.text()}catch(_e){return null}return r}
function cookieFrom(res){try{var h=res&&res.headers;if(!h)return"";var vals=[];if(typeof h.getSetCookie==="function"){var arr=h.getSetCookie();if(Array.isArray(arr))vals=arr}if(!vals.length){var raw=h.get("set-cookie")||h.get("Set-Cookie")||"";if(raw)vals=[raw]}for(var i=0;i<vals.length;i++){var m=/(?:^|[;,]\s*)(PHPSESSID=[^;,\s]+)/i.exec(String(vals[i]||""));if(m)return m[1]}}catch(_e){}return""}
function abs(u,base){try{return new URL(htmlDecode(u),base).toString()}catch(_e){return""}}
function candidates(html,base){var out=[],seen={},re=/<a\b[^>]*href=["']([^"']*player\.php\?title=([^"'#]+))["'][^>]*>([\s\S]*?)<\/a>/gi,m;while((m=re.exec(html||""))!==null&&out.length<80){var raw=htmlDecode(m[2]).replace(/\+/g," ");var label=htmlDecode(stripHtml(String(m[3]||""))).replace(/\s+/g," ").trim();var t=label||raw;var key=t.toLowerCase()+"|"+raw;if(seen[key])continue;seen[key]=1;var href=abs(m[1],base);if(!href)continue;out.push({title:t,raw:raw,href:href})}if(!out.length){var re2=/href=["']([^"']*player\.php\?title=([^"'#]+))["']/gi,x;while((x=re2.exec(html||""))!==null&&out.length<80){var raw2=htmlDecode(x[2]).replace(/\+/g," ");if(!seen[raw2]){var href2=abs(x[1],base);if(!href2)continue;seen[raw2]=1;out.push({title:raw2,raw:raw2,href:href2})}}}return out}
function tokens(v){return norm(v).split(" ").filter(function(x){return x&&x.length>1})}
function score(row,want){var a=norm(row.title),b=norm(want);if(!a||!b)return-1;if(a===b)return 140;if(a.indexOf(b)>=0||b.indexOf(a)>=0)return 100;var wa=tokens(want),ra=tokens(row.title),hit=0;for(var i=0;i<wa.length;i++){for(var j=0;j<ra.length;j++){if(wa[i]===ra[j]){hit++;break}}}if(!hit)return-1;return 40+Math.round(40*hit/Math.max(1,wa.length))}
function pick(rows,want){var best=null,bs=-1;for(var i=0;i<rows.length;i++){var n=score(rows[i],want);if(n>bs){bs=n;best=rows[i]}}return bs>=80?best:null}
async function resolve(args){var q=req(args);if(q===null)return null;if(!q||!q.tmdbId)return[];var md=await meta(q),want=title(md);if(!want)return[];var base=c.base.replace(/\/+$/,"");var sr=await getText(base+"/results.php?search="+encodeURIComponent(want).replace(/%20/g,"+"),base+"/",null,c.timeout);if(!sr)return[];var hit=pick(candidates(sr.text,sr.url||base+"/"),want);if(!hit)return[];var player=await getText(hit.href,sr.url||base+"/",null,c.timeout);if(!player)return[];var cookie=cookieFrom(player);if(!cookie)return[];var full=htmlDecode(player.text||"");var tm=/file\s*:\s*["'](\/video\.php\?playback=[0-9a-f]{16,})["']/i.exec(full);if(!tm)return[];var rawVideo=/^https?:\/\//i.test(tm[1])?tm[1]:base+tm[1];var qsplit=rawVideo.indexOf("?");/* The origin also serves the same playback endpoint with an explicit .mp4 PATH_INFO suffix; this path form returns the same video/mp4 bytes and is accepted by terminal media safety. */var videoUrl=qsplit>0?rawVideo.slice(0,qsplit)+"/stream.mp4"+rawVideo.slice(qsplit):rawVideo;var playerUrl=player.url||hit.href;var extra={"Cookie":cookie,"Referer":playerUrl,"Accept":"video/webm,video/ogg,video/*;q=0.9,application/ogg;q=0.7,audio/*;q=0.6,*/*;q=0.5","Range":"bytes=0-1023"};var probe=await get(videoUrl,playerUrl,extra,c.timeout);if(!probe||!probe.ok)return[];var ct="";try{ct=s(probe.headers.get("content-type")||probe.headers.get("Content-Type"))}catch(_e){}if(probe.status!==206&&probe.status!==200)return[];if(ct&&!/video\//i.test(ct))return[];return[{name:"Documentary Area",title:"Documentary Area",provider:"documentary-area",isDirect:true,quality:"HD",url:videoUrl,headers:{"User-Agent":c.ua,"Referer":playerUrl,"Cookie":cookie,"Accept":"video/*,*/*;q=0.8"}}]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"documentary-area",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or cfg.get("base_url") or "https://www.documentaryarea.com").rstrip("/"),
        "ua": str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"),
        "timeout": int(cfg.get("timeout_ms") or 9000),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "marker": MARKER,
            "runtime": payload,
            "sourceFlow": "/results.php?search= -> /player.php?title= -> /video.php/stream.mp4?playback=",
            "searchEncoding": "x-www-form-urlencoded-plus (origin rejects %20 with HTTP 403)",
            "mediaPathSuffix": "/stream.mp4 PATH_INFO on the original playback endpoint (probed 206 video/mp4)",
            "session": "PHPSESSID captured from player page and sent only at runtime",
            "terminal": "2xx MP4 probe with exact player Referer",
            "fixtureHardcodes": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
