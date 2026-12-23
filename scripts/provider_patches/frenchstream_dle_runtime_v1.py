#!/usr/bin/env python3
"""Frenchstream current DLE search -> work page -> Vidzy HLS runtime.

Movie search uses the site's DLE form (``/?do=search...story=``), finds the
current work page, reads its declared Vidzy embeds, and returns the first 2xx
HLS manifest beginning with #EXTM3U. /troll/ manifests are rejected.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.FRENCHSTREAM.DLE.RUNTIME.V1"
MARKER = "NIAKVIO_FRENCHSTREAM_DLE_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_FRENCHSTREAM_DLE_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function dec(v){return s(v).replace(/&quot;/g,'"').replace(/&#0?39;|&#x27;/g,"'").replace(/&amp;/g,"&").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/\\\//g,"/").replace(/\\u002[fF]/g,"/").replace(/\\u0026/g,"&").replace(/\\u003[dD]/g,"=")}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var raw=s((obj&&(obj.canonicalMediaType||obj.semanticType||obj.mediaType||obj.type))||args[1]||ctx.canonicalMediaType||ctx.mediaType||"").toLowerCase();if(raw==="series")raw="tv";if(raw!=="movie")return null;
var meta=(obj&&obj.metadata)||ctx.tmdbMetadata||{};
var title=s((obj&&(obj.title||obj.name))||meta.title||meta.name||meta.original_title||meta.original_name||args[2]||"");if(!title)return null;
return{title:title}}
function H(ref){return{"User-Agent":c.ua,"Accept":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7","Referer":ref||c.bases[0]+"/"}}
async function get(url,ref,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:H(ref),signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:r.status,text:text,url:r.url||url}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function details(html,base){var d=dec(html),out=[],seen={},re=/href=["']([^"']+)["']/gi,m;while((m=re.exec(d))!==null){var u=s(m[1]).replace(/&amp;/g,"&");if(!/index\.php\?newsid=\d+/i.test(u)&&!/\/\d+-[a-z0-9-]+\.html/i.test(u))continue;var full=/^https?:\/\//i.test(u)?u:(base+"/"+u.replace(/^\/+/,""));if(!seen[full]){seen[full]=1;out.push(full)}}return out.slice(0,c.maxDetails)}
function embeds(html){var d=dec(html),out=[],seen={},re=/https?:\/\/[^\s"'<>\\]+/gi,m;while((m=re.exec(d))!==null){var u=m[0].replace(/[),;\]]+$/,"");if(!/vidzy\.(?:org|live|cc)\/embed-|uqload\.cx\/embed-|fsvid\.|premium/i.test(u))continue;if(!seen[u]){seen[u]=1;out.push(u)}}out.sort(function(a,b){var av=/vidzy/i.test(a)?0:1,bv=/vidzy/i.test(b)?0:1;return av-bv});return out.slice(0,c.maxPlayers)}
function hlsList(text){var full=dec(text),out=[],seen={},re=/https?:\/\/[^\s"'<>\\]+\.m3u8[^\s"'<>\\]*/gi,m;while((m=re.exec(full))!==null){var u=m[0].replace(/[),;\]]+$/,"");if(/\/troll\/master\.m3u8/i.test(u)||seen[u])continue;seen[u]=1;out.push(u)}return out}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
async function terminal(url,ref){var r=await get(url,ref);if(!r||!r.ok)return null;if(!/^\s*#EXTM3U/i.test(r.text||""))return null;return{url:url,text:r.text}}
async function player(embed,detail){var page=await get(embed,detail,c.timeout);if(!page||!page.ok)return null;var xs=hlsList(page.text);for(var i=0;i<xs.length&&i<4;i++){var ok=await terminal(xs[i],embed);if(ok)return{url:ok.url,text:ok.text,referer:embed}}return null}
async function resolve(args){var q=request(args);if(!q)return[];for(var b=0;b<c.bases.length;b++){var base=c.bases[b].replace(/\/$/,""),search=await get(base+"/?do=search&subaction=search&story="+encodeURIComponent(q.title),base+"/",c.timeout);if(!search||!search.ok)continue;var list=details(search.text,base);for(var i=0;i<list.length;i++){var detail=await get(list[i],base+"/",c.timeout);if(!detail||!detail.ok)continue;var em=embeds(detail.text);for(var j=0;j<em.length;j++){var media=await player(em[j],detail.url);if(!media)continue;return[{name:"Frenchstream | HLS",title:"Frenchstream | HLS",url:media.url,quality:quality(media.text),language:"VF",headers:H(media.referer),provider:"frenchstream",isDirect:true}]}}}return[]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"frenchstream",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''

def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    raw_bases = cfg.get("bases") if isinstance(cfg.get("bases"), list) else [cfg.get("base") or "https://fs16.lol", "https://fs11.site"]
    payload = {
        "bases": [str(v).rstrip("/") for v in raw_bases if str(v).strip()],
        "ua": str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"),
        "maxDetails": int(cfg.get("max_details") or 4),
        "maxPlayers": max(1, min(int(cfg.get("max_players") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 6000),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "search": "DLE /?do=search&subaction=search&story={query}",
            "playerPriority": ["vidzy", "uqload"],
            "terminal": "2xx + EXTM3U",
            "rejectTrollManifest": True,
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
