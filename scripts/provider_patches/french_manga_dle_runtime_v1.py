#!/usr/bin/env python3
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix
import dle_anime_runtime_v1 as common

MANAGED_FIX_ID = "PROVIDER.FRENCH-MANGA.DLE.RUNTIME.V1"
SEARCH_ITEM_MARKER = "NIAKVIO_FRENCH_MANGA_SEARCH_ITEM_V2"


def _french_manga_wrapper() -> str:
    """Extend the shared DLE parser with French-Manga's live AJAX card shape.

    Current French-Manga search results are div.search-item nodes whose target is
    stored in onclick="location.href='...'".  The numeric news id is normally the
    prefix of that target URL, while the visible title lives in .search-title.
    """
    needle = "    return out\n  }\n  function bestCandidate"
    replacement = r'''    /* NIAKVIO_FRENCH_MANGA_SEARCH_ITEM_V2 */
    var itemRe=/onclick=(["'])[^"']*location\.href\s*=\s*['"]([^'"]+)['"][^"']*\1/gi,im;
    while((im=itemRe.exec(html||""))!==null&&out.length<100){
      var href=absolute(im[2],c.base),from=im.index,to=Math.min((html||"").length,itemRe.lastIndex+1200),chunk=(html||"").slice(from,to);
      var idm=href.match(/\/(\d+)-/)||href.match(/[?&](?:newsid|id)=(\d{1,12})/i)||chunk.match(/(?:newsid|data-news-id|data-id)["'=:\s]+(\d{1,12})/i);
      var titlem=chunk.match(/class=["'][^"']*(?:search-title|search-item-title)[^"']*["'][^>]*>([\s\S]{0,500}?)<\//i),title=titlem?stripTags(titlem[1]):"";
      var key=(idm?idm[1]:"")+"|"+href;if(href&&!seen[key]){seen[key]=1;out.push({id:idm?idm[1]:"",url:href,title:title})}
    }
    return out
  }
  function bestCandidate'''
    if needle not in common.WRAPPER:
        raise ValueError("shared DLE candidate parser anchor missing")
    wrapper = common.WRAPPER.replace(needle, replacement, 1)

    # French-Manga titles often end with "- Saison N (YYYY)".  Keep the
    # season suffix tolerant of that trailing year so the provider base title
    # still matches the TMDB catalogue title.
    old = r'(?:saison|season)\\s*0*"+wanted+"\\s*$'
    new = r'(?:saison|season)\\s*0*"+wanted+"(?:\\s*\\(\\d{4}\\))?\\s*$'
    if old not in wrapper:
        raise ValueError("shared DLE season title anchor missing")
    wrapper = wrapper.replace(old, new, 1)

    # Collect both French-Manga language branches for the exact episode so VF
    # and VOSTFR players stay available when the provider serves different
    # host URLs for each branch.
    old = r'''    var node=episodeNode(ep.data,q.episode);if(!node)return [];
    var players=[];collectUrls(node.value,hit.url||c.base+"/",players,0);if(!players.length)return [];'''
    new = r'''    var nodes=[];for(var li=0;li<2;li++){var lk=li===0?"vf":"vostfr",single={};single[lk]=ep.data[lk];var nd=episodeNode(single,q.episode);if(nd){nd.language=li===0?"VF":"VOSTFR";nodes.push(nd)}}if(!nodes.length)return [];
    var players=[],playerLang=Object.create(null);for(var ni=0;ni<nodes.length;ni++){var local=[];collectUrls(nodes[ni].value,hit.url||c.base+"/",local,0);for(var lj=0;lj<local.length;lj++)if(!playerLang[local[lj]]){players.push(local[lj]);playerLang[local[lj]]=nodes[ni].language}}if(!players.length)return [];'''
    if old not in wrapper:
        raise ValueError("shared DLE episode players anchor missing")
    wrapper = wrapper.replace(old, new, 1)

    # Lulustream currently resolves to a single-use signed HLS manifest.  Try
    # that primary player first and stop as soon as one playable stream is
    # proven, instead of spending the provider budget on dead mirrors.
    old = r'''    var rows=[];if(typeof _crawlDirectMedia==="function")try{var generic=await _crawlDirectMedia(players,hit.url||c.base+"/",3);if(Array.isArray(generic))rows=rows.concat(generic)}catch(_e){}
    for(var p=0;p<players.length&&rows.length<c.maxStreams;p++){var found=await mhResolveEmbedAll(players[p],hit.url||c.base+"/",{timeout:Math.min(c.timeout||7000,6500),parentRef:hit.url||c.base+"/",maxResults:Math.min(c.maxStreams-rows.length,40)});for(var gi=0;found&&gi<found.length&&rows.length<c.maxStreams;gi++){var got=found[gi];if(got&&got.url)rows.push({url:got.url,headers:{Referer:got.referer||hit.url||c.base+"/"}})}}'''
    new = r'''    var rows=[],primary=[],secondary=[];for(var pi=0;pi<players.length;pi++){if(/lplaygo|luplaylu|lulustream|luluvid/i.test(players[pi]))primary.push(players[pi]);else secondary.push(players[pi])}players=primary.concat(secondary);
    for(var p=0;p<players.length&&rows.length===0;p++){var found=await mhResolveEmbedAll(players[p],hit.url||c.base+"/",{timeout:Math.min(c.timeout||7000,6500),parentRef:hit.url||c.base+"/",maxResults:Math.min(c.maxStreams,40)});for(var gi=0;found&&gi<found.length&&rows.length<c.maxStreams;gi++){var got=found[gi];if(got&&got.url)rows.push({url:got.url,headers:{Referer:got.referer||hit.url||c.base+"/"},language:playerLang[players[p]]})}}'''
    if old not in wrapper:
        raise ValueError("shared DLE player loop anchor missing")
    wrapper = wrapper.replace(old, new, 1)

    # The Lulu CDN rejects the default Node/undici "Accept-Language: *" and
    # "User-Agent: Mozilla/5.0" headers with 403.  Preserve the browser-like
    # headers on every resolved row so the Core terminal probe uses them too.
    old = r'''r.provider=c.provider;r.name=r.name||c.name;r.title=r.title||c.name+" | "+node.language;r.language=r.language||node.language;'''
    new = r'''r.provider=c.provider;r.headers=r.headers&&typeof r.headers==="object"?r.headers:{};if(!r.headers["User-Agent"]&&!r.headers["user-agent"])r.headers["User-Agent"]=c.userAgent;if(!r.headers["Accept-Language"]&&!r.headers["accept-language"])r.headers["Accept-Language"]="fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7";r.name=r.name||c.name;r.language=r.language||playerLang[r.url]||(nodes[0]&&nodes[0].language)||"VF";r.title=r.title||c.name+" | "+r.language;'''
    if old not in wrapper:
        raise ValueError("shared DLE row header anchor missing")
    wrapper = wrapper.replace(old, new, 1)
    return wrapper


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://w16.french-manga.net").rstrip("/"),
        "provider": "french-manga",
        "name": str(cfg.get("name") or "French-Manga"),
        "userAgent": str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145 Safari/537.36"),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
    }
    wrapper = _french_manga_wrapper().replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "sharedEngine": "dle_anime_runtime_v1",
            "runtimeResolverRegistration": True,
            "fallbackOnly": True,
            "searchResultShape": "div.search-item onclick=location.href + .search-title + numeric URL news id",
            "searchItemRevision": SEARCH_ITEM_MARKER,
            "hlsRequestHeaders": "Referer+User-Agent+Accept-Language",
            "playerPriority": "lulustream-first-short-circuit",
            "seasonTitleYearSuffix": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
