#!/usr/bin/env python3
"""Fexini runtime v3 via the public MovieZ TMDB-keyed reader.

The historical fexini.net address redirects to miaw.tv, whose catalogue is
behind a Cloudflare challenge. MovieZ exposes a public reader keyed directly by
TMDB id:

* movie: ``GET https://api.moviez.ac/<tmdbId>?lang=<lang>``
* tv/anime: ``GET https://api.moviez.ac/serie/<tmdbId>/<season>/<episode>?lang=<lang>``

Each reader page carries a short-lived ``window.P2`` token.  ``POST
/api/v2/stream`` with that token returns a tokenized HLS URL.  The runtime
validates the EXTM3U master manifest before returning any stream.  Identity is
the TMDB route itself (``tmdb-direct-route-v1`` + ``niakvioIdentityTmdbId``).

The ``lang`` query only selects the reader page locale: live probes (Harry
Potter S01E01, Interstellar, Sinners, Mon ninja et moi 3) showed that both
``lang=fr`` and ``lang=vostfr`` serve the original audio track, and the
manifests carry no ``#EXT-X-MEDIA`` audio LANGUAGE tag.  The runtime therefore
never claims VF/VOSTFR from the request parameter: it returns the first
validated stream once, labelled ``Original`` so Core maps it to the TMDB
original language instead of a fabricated French dub.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.FEXINI.RUNTIME.V3"
MARKER = "NIAKVIO_FEXINI_RUNTIME_V3"

WRAPPER = r'''
/* NIAKVIO_FEXINI_RUNTIME_V3 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},Number(ms)||12000);return ctrl.signal}}catch(_e){}return undefined}
function headers(ref,extra,json){var h={"User-Agent":c.userAgent,"Accept":json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.7"};if(ref)h.Referer=ref;if(extra)for(var k in extra)h[k]=extra[k];return h}
async function get(url,ref,json){try{var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers(ref,null,json),signal:timeoutSignal(c.timeout)});var t=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:t||""}}catch(_e){return{ok:false,status:0,url:url,text:""}}}
async function postJson(url,body,ref){try{var r=await g.fetch(url,{method:"POST",redirect:"follow",headers:headers(ref,{"Content-Type":"application/json","Accept":"application/json,text/plain,*/*","Origin":c.apiOrigin,"X-Requested-With":"XMLHttpRequest"},true),body:JSON.stringify(body),signal:timeoutSignal(c.timeout)});var t=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,text:t||""}}catch(_e){return{ok:false,status:0,text:""}}}
function req(args){var first=args&&args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 if(!/^[1-9][0-9]{0,14}$/.test(raw))return null;
 var media=s((o&&(o.nuvioInputMediaType||o.semanticType||o.canonicalMediaType||o.mediaType||o.media_type||o.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
 if(media==="series"||media==="show")media="tv";if(media!=="movie"&&media!=="tv"&&media!=="anime")return null;
 var episodic=media!=="movie";
 var season=Number(o&&o.season!=null?o.season:(args[2]!=null?args[2]:ctx.season)),episode=Number(o&&o.episode!=null?o.episode:(args[3]!=null?args[3]:ctx.episode));
 if(episodic&&(!Number.isInteger(season)||season<0||season>100||!Number.isInteger(episode)||episode<1||episode>5000))return null;
 return{tmdbId:raw,mediaType:media,episodic:episodic,season:episodic?season:0,episode:episodic?episode:0};
}
function readerUrl(q,lang){var base=s(c.apiOrigin).replace(/\/+$/,"");var langQ="?lang="+encodeURIComponent(lang);if(q.episodic)return base+"/serie/"+encodeURIComponent(q.tmdbId)+"/"+encodeURIComponent(String(q.season))+"/"+encodeURIComponent(String(q.episode))+langQ;return base+"/"+encodeURIComponent(q.tmdbId)+langQ}
function parseP2(html){var raw=s(html),m=/window\.P2\s*=\s*(\{[\s\S]*?\})\s*<\/script>/i.exec(raw)||/window\.P2\s*=\s*(\{[\s\S]*?\})/.exec(raw);if(!m)return null;try{var d=JSON.parse(m[1]);return d&&s(d.t)?d:null}catch(_e){return null}}
function qualityOf(manifest){var best=0,re=/RESOLUTION=[0-9]+x([0-9]+)/gi,m;while((m=re.exec(manifest||""))!==null){var h=Number(m[1]);if(h>best)best=h}if(best>=1800)return"1080p";if(best>=1200)return"720p";if(best>=800)return"480p";if(best>=600)return"360p";return"HD"}
async function resolve(args){var q=req(args);if(!q)return[];
 var langs=Array.isArray(c.langs)&&c.langs.length?c.langs:["fr","vostfr"],out=[],seen={},limit=Math.max(1,Math.min(Number(c.maxStreams)||40,40));function streamKey(u){try{var x=new URL(u);return x.hostname+x.pathname}catch(_e){return s(u)}}
 for(var i=0;i<langs.length&&!out.length&&out.length<limit;i++){var lang=s(langs[i]).toLowerCase();if(!lang)continue;var pageUrl=readerUrl(q,lang);var page=await get(pageUrl,c.apiOrigin+"/");if(!page.ok||!page.text)continue;var p2=parseP2(page.text);var tok=s(p2&&p2.t);if(!tok)continue;
  var sr=await postJson(c.apiOrigin+"/api/v2/stream",{t:tok},pageUrl);if(!sr.ok||!sr.text)continue;var data=null;try{data=JSON.parse(sr.text)}catch(_e){data=null}var hls=s(data&&data.hls);if(!/^https?:\/\//i.test(hls)||seen[streamKey(hls)])continue;
  var manifest=await get(hls,pageUrl);if(!manifest.ok)continue;var mt=s(manifest.text).replace(/^\uFEFF/,"").trim();if(mt.slice(0,7)!=="#EXTM3U")continue;seen[streamKey(hls)]=1;
  var quality=qualityOf(mt);
  out.push({name:c.name,title:c.name,provider:c.provider||"fexini",isDirect:true,quality:quality,language:"Original",url:hls,headers:{"User-Agent":c.userAgent,"Referer":pageUrl,"Origin":c.apiOrigin,"Accept":"*/*"},niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.mediaType,niakvioIdentitySeason:q.season||0,niakvioIdentityEpisode:q.episode||0,niakvioPresentationOnly:true});
 }
 return out;
}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"fexini",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    langs = []
    for value in (cfg.get("langs") or ["fr", "vostfr"]):
        value = str(value or "").strip().lower()
        if value and value not in langs:
            langs.append(value)
    payload = {
        "provider": "fexini",
        "name": str(cfg.get("name") or "Fexini"),
        "apiOrigin": str(cfg.get("apiOrigin") or cfg.get("api_origin") or "https://api.moviez.ac").rstrip("/"),
        "langs": langs or ["fr", "vostfr"],
        "userAgent": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "maxStreams": max(1, min(int(cfg.get("maxStreams") or cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or cfg.get("timeout") or 12000),
    }
    js = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtime": payload,
            "runtimeFamily": "tmdb-moviez-stream-v3",
            "reader": "api.moviez.ac movie/serie TMDB-keyed page -> window.P2 token -> POST /api/v2/stream",
            "identityAuthority": "tmdb-direct-route-v1",
            "terminal": "validated EXTM3U master HLS",
            "languageClaim": "Original (no VF/VOSTFR guessed from the lang parameter; MovieZ manifests carry no audio LANGUAGE tag)",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
