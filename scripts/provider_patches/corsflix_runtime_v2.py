#!/usr/bin/env python3
"""Candidate Corsflix runtime V2 (not wired into published overrides).

Normalizes the current Frembed domain to frembed.blog, sends Referer/Origin
for the final origin, follows the relative /api/stream redirect and rejects
"Video not found" embeds. V1 remains untouched so the published fixed point
stays valid until an authorized candidate replay and publication step.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix
try:
    import multihost_player_resolution_v1 as multihost
except ModuleNotFoundError:
    from provider_patches import multihost_player_resolution_v1 as multihost
import corsflix_runtime_v1 as v1

MANAGED_FIX_ID = "PROVIDER.CORSFLIX.RUNTIME.V2"
MARKER = "NIAKVIO_CORSFLIX_RUNTIME_V2"

RESOLVER_V2 = r'''
function cOrigin(ref,fallback){try{return new URL(ref).origin}catch(_e){return fallback||c.base}}
function cHeaders(ref,json){var origin=cOrigin(ref,c.base),h={"User-Agent":c.ua,"Accept":json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7","Referer":ref||(origin+"/")};if(json)h["Origin"]=origin;return h}
async function cget(url,ref,opt){opt=opt||{};var tries=Math.max(1,Number(opt.attempts)||1),last=null;
for(var k=0;k<tries;k++){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},opt.timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:opt.manual?"manual":"follow",headers:cHeaders(ref,opt.json),signal:ctrl?ctrl.signal:undefined});var text=await r.text();last={ok:!!r.ok,status:r.status,text:text,url:r.url||url};if(last.ok||(last.status&&last.status<500))return last}catch(_e){last=null}finally{if(tid)clearTimeout(tid)}
if(k+1<tries){try{await new Promise(function(res){setTimeout(res,350)})}catch(_e){}}}
return last}
async function cServerTarget(row,pageRef){var raw=new URL(row.url,c.base).toString();if(!/\/api\/stream(?:\?|$)/i.test(raw))return{url:raw,host:row.host||"",text:""};
var r=await cget(raw,pageRef,{json:true,timeout:c.timeout,attempts:2});if(!r||!r.ok)return null;var txt=s(r.text);if(/video not found|not_found|404 not found|page not found/i.test(txt.slice(0,6000)))return null;var target=r.url||raw,h="";try{h=new URL(target).hostname.toLowerCase()}catch(_e){}return{url:target,host:h||row.host||"",text:txt}}
async function resolveV2(args){var q=request(args),out=[],seen={};if(!/^\d+$/.test(q.tmdbId||""))return out;await fillTitle(q);
if(!(await siteIdentity(q)))return out;
var pageRef=q.isTv?(c.base+"/series?id="+q.tmdbId+"&sa="+q.season+"&epi="+q.episode):(c.base+"/films?id="+q.tmdbId);
var api=q.isTv?(c.base+"/api/series?id="+encodeURIComponent(q.tmdbId)+"&idType=tmdb&sa="+q.season+"&epi="+q.episode):(c.base+"/api/films?id="+encodeURIComponent(q.tmdbId)+"&idType=tmdb");
var res=await cget(api,pageRef,{json:true,timeout:c.timeout,attempts:3});if(!res||!res.ok)return out;var data=null;try{data=JSON.parse(res.text||"")}catch(_e){data=null}if(!data||data.error)return out;
var title=s(q.title||data.title||data.title_fr||data.original_title||"");if(!title)return out;var rows=serverRows(data);
for(var i=0;i<rows.length&&out.length<c.maxStreams&&i<c.maxPlayers;i++){var row=rows[i],target=await cServerTarget(row,pageRef);if(!target)continue;var streamUrl=target.url,refOrigin=cOrigin(streamUrl,c.base);
var found=await mhResolveEmbedAll(streamUrl,pageRef,{host:target.host||row.host,timeout:Math.min(c.timeout,7000),parentRef:pageRef,maxResults:c.maxStreams});if(!found||!found.length)continue;
for(var gi=0;gi<found.length&&out.length<c.maxStreams;gi++){var got=found[gi];if(!got||!got.url)continue;var fileKey=s(got.url);if(seen[fileKey])continue;seen[fileKey]=1;var lang=row.lang||"VF",label=c.brand+" ["+lang+"]";
out.push({name:label+" "+title,title:label+" "+title,url:got.url,quality:quality(got.text||target.text),language:lang,headers:{"User-Agent":c.ua,"Referer":got.referer||refOrigin+"/"},provider:"corsflix",isDirect:true})}}
return out}
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    base = str(cfg.get("base") or "https://frembed.blog").rstrip("/")
    if base.casefold() in {"https://frembed.cv", "http://frembed.cv"}:
        base = "https://frembed.blog"
    payload = {
        "site": str(cfg.get("site") or "https://watch.corsflix.net").rstrip("/"),
        "base": base,
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "brand": str(cfg.get("brand") or "Corsflix"),
        "maxPlayers": max(1, min(int(cfg.get("max_players") or 40), 40)),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 9000),
    }
    wrapper = multihost.inject(v1.WRAPPER).replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    )
    marker = 'try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"corsflix",resolve:resolve}}catch(_e){}'
    if marker not in wrapper:
        raise ValueError("corsflix resolver registration marker missing")
    wrapper = wrapper.replace(
        marker,
        RESOLVER_V2 + "\n" + marker.replace("resolve:resolve", "resolve:resolveV2"),
        1,
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "source": "Corsflix listed French source -> Frembed current domain (frembed.blog) and /api/stream redirect",
            "filmsApi": "/api/films?id={tmdb}&idType=tmdb",
            "streamApi": "/api/stream?type={type}&tmdb={tmdb}&server={link}",
            "seriesApi": "/api/series?id={tmdb}&idType=tmdb&sa={season}&epi={episode}",
            "player": "Multi-hoster embeds (Moviez/Vidzy/FSVID/Uqload/Voe/Dood) -> HLS/MP4",
            "terminal": "2xx + EXTM3U or video proof",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
            "candidateOnly": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
