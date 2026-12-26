#!/usr/bin/env python3
"""MoviesHunt runtime V2.

Fixes the current public chain Abhilinks -> HubCloud -> gamerxyt hubcloud.php
-> hubcloud drive -> escaped JSON/TBOX final links, while keeping bounded
requests and filtering known dead direct hosts. The V1 patch stays byte-identical
so historical provenance remains intact.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix
import movieshunt_runtime_v1 as v1

MANAGED_FIX_ID = "PROVIDER.MOVIESHUNT.RUNTIME.V2"
MARKER = "NIAKVIO_MOVIESHUNT_RUNTIME_V2"

RESOLVER_V2 = r'''
function mhDeadDirect(u){var h=host(u),x=s(u).toLowerCase();return h==="star.server-7.workers.dev"||/pixeldrain\.dev\/u\//i.test(x)}
function mhJsonLinks(raw,base){var text=s(raw),out=[],seen={};function add(u,q){var x=abs(u,base);if(!x||mhDeadDirect(x)||seen[x])return;seen[x]=1;out.push({url:x,quality:q||"",label:"ready"})}
var re=/"links?"\s*:\s*(\[[\s\S]*?\]|"(?:[^"\\]|\\.)*")/gi,m;
while((m=re.exec(text))!==null&&out.length<40){var val=null;try{val=JSON.parse(m[1])}catch(_e){val=null}
if(Array.isArray(val)){for(var j=0;j<val.length;j++){var row=val[j],u=typeof row==="string"?row:(row&&(row.url||row.link||row.href)||"");if(u)add(u,(row&&row.quality)||"")}}
else if(typeof val==="string"){add(val,"")}}
return out}
function mhTerminalRows(html,base){var raw=terminalAnchors(html,base).concat(mhJsonLinks(html,base)),out=[],seen={};for(var i=0;i<raw.length;i++){var row=raw[i]||{},u=s(row.url);if(!/^https?:/i.test(u)||mhDeadDirect(u)||seen[u])continue;seen[u]=1;out.push(row)}return out.slice(0,40)}
function mhTboxLink(html,base){var as=anchors(html,base);for(var i=0;i<as.length;i++){var u=s(as[i].url);if(/hubcloud\.[a-z0-9.-]+\/drive\/zd\//i.test(u))return u}return""}
async function mhHubcloud(url,referer){var p=await fetchText(url,referer);if(!p.ok)return{rows:[],tbox:""};var direct=mhTerminalRows(p.text,p.url);if(direct.length)return{rows:direct,tbox:""};var m=/<a\b[^>]*href=["']([^"']*hubcloud\.php[^"']*)[^"']*["'][^>]*>/i.exec(p.text||"");if(!m)return{rows:[],tbox:""};var php=abs(m[1],p.url),q=await fetchText(php,p.url,{"Cookie":"xla=s4t","Accept":"text/html,*/*"});if(!q.ok)return{rows:[],tbox:""};direct=mhTerminalRows(q.text,q.url);if(direct.length)return{rows:direct,tbox:""};return{rows:[],tbox:mhTboxLink(q.text,q.url)}}
async function mhTboxRows(url,referer){var p=await fetchText(url,referer);if(!p.ok)return[];return mhTerminalRows(p.text,p.url)}
async function mhCrawlFallback(url,referer){var rows=[];try{if(typeof _crawlDirectMedia==="function")rows=await _crawlDirectMedia([url],referer,3)}catch(_e){rows=[]}var out=[];for(var i=0;i<(rows||[]).length;i++){var x=rows[i];if(x&&/^https?:/i.test(s(x.url)))out.push({url:x.url,quality:s(x.quality),label:s(x.title||x.name)})}return out}
async function resolveV2(args){var q=request(args);if(!q)return null;var md=await metadata(q);if(!md)return[];var page=await detail(md,q);if(!page)return[];var identity=page.identity||null,absPages=abhilinks(page.text,page.url),out=[],seen={},tboxPending=[];
function push(u,qualityText,sizeText,label){u=s(u);if(!/^https?:/i.test(u)||mhDeadDirect(u)||seen[u]||out.length>=c.maxStreams)return;seen[u]=1;var ql=s(qualityText)||"Unknown";out.push(withIdentity({name:"MoviesHunt",title:"MoviesHunt"+(ql&&ql!=="Unknown"?" - "+ql:""),url:u,quality:ql,provider:"movieshunt",isDirect:true,size:sizeText||"",sourceName:s(label),headers:{Referer:page.url,"User-Agent":c.userAgent}},identity))}
if(!absPages.length){var directFallback=await mhCrawlFallback(page.url,page.url);for(var d=0;d<directFallback.length&&out.length<c.maxStreams;d++){var du=directFallback[d];push(du.url,du.quality,"",du.label)}if(out.length)return out}
for(var i=0;i<absPages.length&&out.length<c.maxStreams;i++){var ap=await fetchText(absPages[i],page.url);if(!ap.ok)continue;var opts=sourceOptions(ap.text,ap.url);if(!opts.length){var fallback=await mhCrawlFallback(absPages[i],page.url);for(var f=0;f<fallback.length&&out.length<c.maxStreams;f++){var fu=fallback[f];push(fu.url,fu.quality,"",fu.label)}continue}
for(var j=0;j<opts.length&&out.length<c.maxStreams;j++){var opt=opts[j],rows=[];if(opt.kind==="hubcloud"){var hc=await mhHubcloud(opt.url,ap.url);rows=hc.rows||[];if(!rows.length&&hc.tbox)tboxPending.push({url:hc.tbox,referer:ap.url,quality:opt.quality,size:opt.size})}else{rows=await vcloud(opt.url,ap.url)}if(!rows.length&&opt.kind!=="hubcloud")rows=await mhCrawlFallback(opt.url,ap.url);for(var k=0;k<rows.length&&out.length<c.maxStreams;k++){var row=rows[k]||{};push(row.url,s(row.quality||opt.quality),opt.size,row.label)}}}
if(!out.length){for(var t=0;t<tboxPending.length&&t<3&&out.length<c.maxStreams;t++){var pending=tboxPending[t],trows=await mhTboxRows(pending.url,pending.referer);for(var r=0;r<trows.length&&out.length<c.maxStreams;r++){var trow=trows[r]||{};push(trow.url,s(trow.quality||pending.quality),pending.size,trow.label)}}}
return out}
'''

def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "base": "https://movieshunt.run",
        "maxStreams": 40,
        "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/145.0.0.0 Safari/537.36",
    }
    cfg.update(dict(options or {}))
    cfg["base"] = str(cfg.get("base") or "").rstrip("/")
    cfg["bases"] = [
        "https://movieshunt.run",
        "https://movieshunt.cam",
        "https://movieshunt.app",
        "https://movieshunt.watch",
    ]
    js = v1.WRAPPER.replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(cfg, ensure_ascii=False, separators=(",", ":")),
    )
    marker = 'try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"movieshunt",resolve:resolve}}catch(_e){}'
    if marker not in js:
        raise ValueError("movieshunt resolver registration marker missing")
    js = js.replace(
        marker,
        RESOLVER_V2 + "\n" + marker.replace("resolve:resolve", "resolve:resolveV2"),
        1,
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtimeFamily": "movieshunt-json-tbox-direct-v2",
            "identity": "source-owned-reader-page-tmdb-v1",
            "identityProof": "source-detail-page-imdb-link-crosschecked-with-tmdb-external-id",
            "sourcePageIdentityFunction": "sourceOwnedMoviePageIdentity",
            "semanticLanes": ["movie"],
            "runtimeResolverRegistration": True,
            "coreFinalOutputOwnership": True,
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
            "candidateOnly": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
