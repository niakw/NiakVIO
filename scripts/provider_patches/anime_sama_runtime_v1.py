#!/usr/bin/env python3
"""NiakVIO-owned Anime-Sama deterministic catalogue/episodes.js runtime.

This is a clean-room declarative runtime family implementation derived from the
observable provider contract (catalogue slug -> language/season episodes.js ->
player URL). It does not embed or execute upstream JavaScript. The provider Lego
registers through Core Provider Runtime Dispatch V1 so Core retains final stream
ownership and later Core wrappers cannot silently replace the Anime-Sama route.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix
from catalogue_inline_token_episode_runtime_common import INLINE_EPISODE_SCRIPT

MANAGED_FIX_ID = "PROVIDER.ANIME-SAMA.RUNTIME.V1"
MARKER = "NIAKVIO_ANIME_SAMA_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_ANIME_SAMA_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function txt(v){return String(v==null?"":v).trim()}
function uniq(v){return Array.from(new Set((v||[]).filter(Boolean)))}
function coordinate(value,fallback,allowZero){if(value==null||txt(value)==="")return fallback;var n=Number(value);return Number.isInteger(n)&&n>=(allowZero?0:1)?n:fallback}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}var raw=txt((obj&&(obj.canonicalMediaType||obj.semanticType||obj.mediaType||obj.type))||args[1]||ctx.canonicalMediaType||ctx.mediaType||"movie").toLowerCase();if(raw==="series")raw="tv";if(raw!=="movie"&&raw!=="tv"&&raw!=="anime")return null;var id=txt((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"?first:"")||ctx.tmdbId);if(!/^\d+$/.test(id))return null;return{type:raw,transport:raw==="movie"?"movie":"tv",tmdbId:id,season:coordinate((obj&&obj.season)!=null?obj.season:args[2],1,true),episode:coordinate((obj&&obj.episode)!=null?obj.episode:args[3],1,false),metadata:obj&&obj.metadata||null}}
function slug(v){try{if(typeof _slug==="function")return _slug(v)}catch(_e){}return txt(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")}
function bases(){var out=[];try{out.push(NIAKVIO_PROVIDER_MODEL.officialSite,NIAKVIO_PROVIDER_MODEL.knownSite)}catch(_e){}out.unshift(c.base);for(var i=0;i<(c.fallbackBases||[]).length;i++)out.push(c.fallbackBases[i]);return uniq(out.map(function(v){return txt(v).replace(/\/$/,"")}).filter(function(v){return /^https?:\/\//i.test(v)}))}
async function text(url,opt){try{var r=typeof _fetch==="function"?await _fetch(url,opt||{}):await g.fetch(url,opt||{});if(!r||r.ok===false)return"";return await r.text()}catch(_e){return""}}
INLINE_EPISODE_SCRIPT_PLACEHOLDER
function arrays(js){var out=[],re=/var\s+([a-z0-9_$]+)\s*=\s*\[([\s\S]*?)\s*\];/gim,m;while((m=re.exec(txt(js)))!==null){var vals=[],q=/["']([^"']+)["']/g,x;while((x=q.exec(m[2]))!==null){if(/^https?:\/\//i.test(x[1]))vals.push(x[1])}if(vals.length)out.push(vals);if(out.length>=40)break}return out}
function bad(u){return /test-videos\.co\.uk|big[_-]?buck[_-]?bunny|\/troll\/|troll\.m3u8|_fsvHls|doubleclick|googlesyndication/i.test(txt(u))}
function clean(rows){return (rows||[]).filter(function(r){return r&&typeof r==="object"&&r.url&&!bad(r.url)})}
async function direct(player,referer){if(!/^https?:\/\//i.test(txt(player))||bad(player))return[];try{if(typeof _directMedia==="function"&&_directMedia(player)&&typeof _streams==="function")return clean(_streams([player],referer)).slice(0,40)}catch(_e){}try{if(typeof _crawlDirectMedia==="function")return clean(await _crawlDirectMedia([player],referer,2)).slice(0,40)}catch(_e){}return[]}
async function episodeJs(base,s,lang,q){var origins=[base];if(base!=="https://anime-sama.to")origins.push("https://anime-sama.to");var paths=[];if(q.type==="movie")paths.push("film");else{paths.push("saison"+q.season);paths.push("")}for(var b=0;b<origins.length;b++){var origin=origins[b];for(var p=0;p<paths.length;p++){var middle=paths[p]?"/"+paths[p]:"";var u=origin+"/catalogue/"+encodeURIComponent(s)+middle+"/"+lang+"/episodes.js";var body=await text(u,{headers:{Referer:origin+"/"}});if(!body)continue;var groups=arrays(body),idx=q.type==="movie"?0:q.episode-1;if(idx<0)continue;var streams=[];for(var i=0;i<groups.length&&streams.length<c.targetStreams;i++){var player=groups[i][idx];if(!player)continue;var rows=await direct(player,origin+"/");for(var j=0;j<rows.length;j++){var row=rows[j];if(row&&typeof row==="object"){row.name=row.name||"Anime-Sama";row.title=row.title||("Anime-Sama "+lang.toUpperCase());row.language=row.language||(lang==="vf"?"fr":"vostfr");row.provider=row.provider||"anime-sama"}streams.push(row)}}if(streams.length)return streams}}return[]}
function titles(meta){var out=[];if(meta){out.push(meta.title,meta.name,meta.original_title,meta.original_name);if(Array.isArray(meta.aliases))out=out.concat(meta.aliases);if(meta.alternative_titles&&Array.isArray(meta.alternative_titles.titles))for(var i=0;i<meta.alternative_titles.titles.length;i++)out.push(meta.alternative_titles.titles[i]&&meta.alternative_titles.titles[i].title)}return uniq(out.map(txt).filter(Boolean)).slice(0,8)}
async function metadata(q){if(q&&q.metadata&&typeof q.metadata==="object")return q.metadata;var meta=null;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var z=await fn({tmdbId:String(q.tmdbId),mediaType:q.transport,tmdbNamespace:q.transport});meta=z&&z.metadata||null}}catch(_e){}if(!meta){try{if(typeof _tmdb==="function")meta=await _tmdb(q.tmdbId,q.transport)}catch(_e){}}if(!meta){try{var ctx=g&&g.__nuvioMediaContext||{};meta=ctx.tmdbMetadata||null}catch(_e){}}return meta}
async function searchSlugs(base,title){var url=base+"/template-php/defaut/fetch.php",body="query="+encodeURIComponent(title),html=await text(url,{method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded","Referer":base+"/"},body:body});if(!html)return[];var out=[],re=/href=["'][^"']*\/catalogue\/([^/"'#?]+)\/?[^"']*["']/gi,m;while((m=re.exec(html))!==null){var s=txt(m[1]);if(s&&!out.includes(s))out.push(s);if(out.length>=40)break}return out}
async function currentEpisodeSources(base,s,lang,q){if(!/^https:\/\/(?:anime-sama\.tv|animes-sama\.fr|animz-sama\.fr)$/i.test(base))return[];var path=q.type==="movie"?"/catalogue/"+encodeURIComponent(s)+"/film/"+lang+"/":"/catalogue/"+encodeURIComponent(s)+"/saison"+q.season+"/"+lang+"/",page=base+path,body=await text(page,{headers:{Referer:base+"/"}});if(!body||body.indexOf("eps1")<0)return[];var langs=(body.match(/var\s+languesDispo\s*=\s*(\[[^\]]*\])/)||[])[1]||"",idx=1;try{var list=JSON.parse(langs);for(var li=0;li<list.length;li++)if(txt(list[li]).toLowerCase()===lang){idx=li+1;break}}catch(_e){if(lang==="vf")idx=2}var raw="";if(idx===2){var m2=body.match(/var\s+eps2\s*=\s*(\[[^;]*\]);/i);if(m2)raw=m2[1]}if(!raw){var m1=body.match(/var\s+eps1\s*=\s*(\[[^;]*\]);/i);if(m1)raw=m1[1]}if(!raw)return[];var entries=[];try{entries=JSON.parse(raw)}catch(_e){return[]}var pick=q.type==="movie"?entries[0]:entries[q.episode-1];if(!pick)return[];var jeton=(body.match(/var\s+epsJeton\s*=\s*["']([^"']+)["']/)||[])[1]||"",player=txt(pick);if(player.indexOf("lien:")===0){if(!jeton)return[];var api=base+"/api/lien.php?j="+encodeURIComponent(jeton)+"&l="+encodeURIComponent(player.slice(5)),res=await text(api,{headers:{Referer:page,"X-Requested-With":"XMLHttpRequest","Accept":"application/json,*/*"}});try{var obj=JSON.parse(res);player=txt(obj.u||obj.url||obj.lien||"")}catch(_e){return[]}}if(!player)return[];if(player.charAt(0)==="/"){try{player=new URL(player,base).toString()}catch(_e){}}if(!/^https?:\/\//i.test(player))return[];var rows=await direct(player,page);for(var r=0;r<rows.length;r++){var row=rows[r];if(row&&typeof row==="object"){row.name=row.name||"Anime-Sama";row.title=row.title||("Anime-Sama "+lang.toUpperCase());row.language=row.language||(lang==="vf"?"fr":"vostfr");row.provider=row.provider||"anime-sama"}}return rows.slice(0,c.targetStreams)}
async function trySlug(base,s,q,expectedTitles,deadline){if(!s)return[];var out=[];for(var i=0;i<c.languages.length&&out.length<c.targetStreams;i++){if(deadline&&Date.now()>=deadline)break;var language=c.languages[i],rows=await currentEpisodeSources(base,s,language,q);if(!rows.length&&q.type!=="movie")rows=await inlineEpisodeSources(base,s,language,q,expectedTitles);if(!rows.length)rows=await episodeJs(base,s,language,q);out=out.concat(clean(rows))}return out.slice(0,c.targetStreams)}
async function resolve(args,_ctx){var q=request(args);if(!q)return[];var started=Date.now(),budget=Math.max(1000,Math.min(Number(c.budgetMs||7000),20000)),deadline=started+budget;function over(){return Date.now()>=deadline}var meta=await metadata(q),tt=titles(meta);if(!tt.length)return[];var bs=bases();for(var b=0;b<bs.length;b++){if(over())return[];var base=bs[b],primary=slug(tt[0]),candidates=[primary];if(q.type!=="movie"&&q.season>1){candidates.push(primary+"-saison-"+q.season,primary+"-"+q.season)}for(var i=0;i<candidates.length;i++){if(over())return[];var rows=await trySlug(base,candidates[i],q,tt,deadline);if(rows.length)return rows}for(var t=0;t<tt.length&&t<5;t++){if(over())return[];var found=q.type!=="movie"?await inlineCatalogueSlugs(base,tt[t]):[];if(!found.length)found=await searchSlugs(base,tt[t]);for(var f=0;f<found.length;f++){if(over())return[];if(candidates.includes(found[f]))continue;var rows2=await trySlug(base,found[f],q,tt,deadline);if(rows2.length)return rows2}}}return[]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"anime-sama",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "base": "https://anime-sama.tv",
        "fallbackBases": ["https://animes-sama.fr", "https://animz-sama.fr"],
        "languages": ["vostfr", "vf"],
        "targetStreams": 40,
        "budgetMs": 7000,
    }
    cfg.update(dict(options or {}))
    cfg["base"] = str(cfg.get("base") or "").rstrip("/")
    cfg["fallbackBases"] = [str(v).rstrip("/") for v in cfg.get("fallbackBases") or [] if str(v).startswith(("http://", "https://"))]
    cfg["languages"] = [str(v).strip().casefold() for v in cfg.get("languages") or [] if str(v).strip()][:4] or ["vostfr", "vf"]
    cfg["targetStreams"] = max(1, min(40, int(cfg.get("targetStreams") or 40)))
    cfg["budgetMs"] = max(1000, min(20000, int(cfg.get("budgetMs") or 7000)))
    if not cfg["base"].startswith(("http://", "https://")):
        raise ValueError(f"{MANAGED_FIX_ID}: base must be http(s)")
    js = WRAPPER.replace("INLINE_EPISODE_SCRIPT_PLACEHOLDER", INLINE_EPISODE_SCRIPT).replace(
        "CONFIG_PLACEHOLDER", json.dumps(cfg, ensure_ascii=False, separators=(",", ":"))
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtimeFamily": "catalogue-episodes-js-and-inline-token-v2",
            "identity": "core-tmdb-metadata-to-anime-sama-catalogue-slug",
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
            "runtimeResolverRegistration": True,
            "coreFinalOutputOwnership": True,
            "argumentAuthority": "explicit-getStreams-args-before-global-context",
            "semanticLanes": ["movie", "anime"],
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
