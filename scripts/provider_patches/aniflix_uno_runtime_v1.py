#!/usr/bin/env python3
"""AniFlix runtime Lego (source lookup -> candidates -> megavid HLS).

Representative chain:
TMDB/Core title aliases -> api.aniflix.uno /api/aniflix/lookup exact source
catalogue title -> /api/playback/candidates -> /api/anime/episode-embeds
(saitama) -> megavid.buzz /mal/<malId>/<ep>/<lang> player payload ->
/mal/<malId>/<ep>/<lang>/source -> HLS master -> #EXTM3U.

The work identity comes from the AniFlix catalogue title and the source-owned
MAL episode route, never from the request or CDN filename.  A title that is
missing from the lookup or whose source title is not an exact alias is denied.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.ANIFLIX-UNO.RUNTIME.V1"
MARKER = "NIAKVIO_ANIFLIX_UNO_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_ANIFLIX_UNO_RUNTIME_V1 */
/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5: aniflix-source-lookup-mal-coordinate */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
function hostIs(url,suffix){try{var h=new URL(url).hostname.toLowerCase();return h===suffix||h.slice(-(suffix.length+1))==="."+suffix}catch(_e){return false}}
async function req(url,opt){opt=opt||{};if(!/^https?:\/\//i.test(s(url)))return null;try{var h={"User-Agent":c.ua,"Accept":opt.json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"en-US,en;q=0.9"};if(opt.ref)h.Referer=opt.ref;if(opt.origin)h.Origin=opt.origin;var init={method:"GET",redirect:"follow",headers:h,signal:timeoutSignal(opt.timeout||c.timeout)};var r=await g.fetch(url,init);var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,type:s(r.headers&&r.headers.get&&r.headers.get("content-type")),text:text}}catch(_e){return null}}
function aliases(md,q){
 var out=[],seen={};function add(v){var x=s(v).replace(/\s+s\d{1,3}\s*e\d{1,4}\s*$/i,"").replace(/\s*\([^)]*\)\s*$/,"").trim();if(!x)return;var k=norm(x);if(!k||seen[k])return;seen[k]=1;out.push(x)}
 var md=md||{};add(md.title);add(md.name);add(md.original_title);add(md.original_name);add(md.label);if(Array.isArray(md.aliases)){for(var i=0;i<md.aliases.length;i++)add(md.aliases[i])}return out;
}
function request(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 if(!/^[0-9]{1,15}$/.test(raw)||/^0+$/.test(raw))return null;
 var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"").toLowerCase();
 if(media==="series"||media==="show")media="tv";
 if(!/anime|tv|show|serie|series/.test(media))return null;
 var seasonRaw=obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season);
 var episodeRaw=obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode);
 var season=Number(seasonRaw),episode=Number(episodeRaw);
 if(!Number.isInteger(season)||season<1||season>100||!Number.isInteger(episode)||episode<1||episode>5000)return null;
 return{tmdbId:raw,mediaType:"anime",season:season,episode:episode,metadata:(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||ctx.tmdbMetadata||null};
}
async function metadata(q){var md=q.metadata;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;if(md&&typeof md==="object"&&Object.keys(md).length)return md;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:"tv",tmdbNamespace:"tv",season:q.season,episode:q.episode});if(r&&r.metadata)return r.metadata;if(r&&typeof r==="object"&&!r.state)return r}}catch(_e){}return{}}
function lookupItems(text){try{var j=JSON.parse(text||"")}catch(_e){return[]}if(Array.isArray(j))return j;var keys=["items","data","lookup","anime"];for(var i=0;i<keys.length;i++){if(Array.isArray(j&&j[keys[i]]))return j[keys[i]]}return[]}
function seasonOf(name){var m=/\b(?:season|saison)\s*(\d{1,2})\b/i.exec(s(name));return m?Number(m[1]):0}
function baseName(name){return s(name).replace(/\s+\b(?:season|saison)\s*\d{1,2}\s*$/i,"").trim()}
function matchLookup(items,names,season){
 var best=null,bestScore=-1;
 for(var i=0;i<items.length;i++){var it=items[i];if(!it)continue;var name=s(it.name);if(!name)continue;var n=norm(name),bn=norm(baseName(name)),ss=seasonOf(name)||1;var score=-1;
  for(var j=0;j<names.length;j++){var a=norm(names[j]);if(!a)continue;if(n===a){score=200;break}if(bn===a&&ss===season){score=180;break}}
  if(score<0)continue;if(ss===season)score+=20;else if(ss!==1||season!==1)score-=40;
  if(score>bestScore){best=it;bestScore=score}
 }
 if(!best||bestScore<150)return null;
 var exact=false,chosen="";
 for(var k=0;k<names.length;k++){if(norm(best.name)===norm(names[k])){exact=true;chosen=s(best.name);break}}
 if(!exact){return null}
 if((seasonOf(best.name)||1)!==season)return null;
 return{item:best,sourceTitle:chosen};
}
async function anilistIdFor(item){var id=s(item.anilist_id);if(/^\d+$/.test(id))return id;var aid=s(item.aid);if(!/^\d+$/.test(aid))return "";var info=await req(c.api+"/api/aniflix/info?aid="+encodeURIComponent(aid),{ref:c.site+"/",origin:c.site,json:true});if(!info||!info.ok)return"";try{var j=JSON.parse(info.text||""),a=j&&(j.anime||j.data||j);var v=s(a&&(a.anilist_id||a.anilistId));return /^\d+$/.test(v)?v:""}catch(_e){return""}}
async function resolve(args,_ctx){
 var q=request(args);if(!q)return null;
 var md=await metadata(q),names=aliases(md,q);if(!names.length)return[];
 var lookup=await req(c.api+"/api/aniflix/lookup",{ref:c.site+"/",origin:c.site,json:true,timeout:16000});if(!lookup||!lookup.ok)return[];
 var items=lookupItems(lookup.text),hit=matchLookup(items,names,q.season);if(!hit)return[];
 var item=hit.item,aid=s(item.aid),mal=s(item.mal_id),anilist=await anilistIdFor(item);
 if(!/^\d+$/.test(aid)||!/^\d+$/.test(mal)||!/^\d+$/.test(anilist))return[];
 var cands=await req(c.api+"/api/playback/candidates?anilistId="+encodeURIComponent(anilist)+"&malId="+encodeURIComponent(mal)+"&episode="+q.episode+"&aid="+encodeURIComponent(aid),{ref:c.site+"/",origin:c.site,json:true});if(!cands||!cands.ok)return[];
 var cj;try{cj=JSON.parse(cands.text||"")}catch(_e){return[]}
 var rows=Array.isArray(cj&&cj.candidates)?cj.candidates:[],pick=null;
 for(var i=0;i<rows.length;i++){var row=rows[i];if(row&&s(row.provider).toLowerCase()==="saitama"){pick=row;break}}
 if(!pick)return[];
 var lang=s(pick.language||"sub"),server=s(pick.label||pick.uiAlias||"Saitama");
 var embUrl=c.api+"/api/anime/episode-embeds?provider=saitama&anilistId="+encodeURIComponent(anilist)+"&episode="+q.episode+"&category="+encodeURIComponent(lang)+"&server="+encodeURIComponent(server)+"&malId="+encodeURIComponent(mal)+"&aid="+encodeURIComponent(aid);
 var emb=await req(embUrl,{ref:c.site+"/",origin:c.site,json:true});if(!emb||!emb.ok)return[];
 var ej;try{ej=JSON.parse(emb.text||"")}catch(_e){return[]}
 var embeds=Array.isArray(ej&&ej.embeds)?ej.embeds:[],embedUrl="";
 for(var j=0;j<embeds.length;j++){var eu=s(embeds[j]&&(embeds[j].embedUrl||embeds[j].rawEmbedUrl));if(hostIs(eu,"megavid.buzz")){embedUrl=eu;break}}
 if(!embedUrl)return[];
 var page=await req(embedUrl,{ref:c.site+"/"});if(!page||!page.ok||!page.text)return[];
 var pm=/<script\b[^>]*\bid=["']player-payload["'][^>]*>([\s\S]*?)<\/script>/i.exec(page.text);if(!pm)return[];
 var payload;try{payload=JSON.parse(pm[1])}catch(_e){return[]}
 var srcPath=s(payload&&payload.sourceUrl);if(!srcPath||srcPath.indexOf("/mal/"+mal+"/"+q.episode+"/"+lang+"/source")!==0)return[];
 var origin="";try{origin=new URL(embedUrl).origin}catch(_e){return""}
 var src=await req(origin+srcPath,{ref:embedUrl,origin:origin,json:true});if(!src||!src.ok)return[];
 var sj;try{sj=JSON.parse(src.text||"")}catch(_e){return[]}
 if(s(pick.type||sj.type).toLowerCase()!=="hls"||!s(sj.source))return[];
 var mediaUrl=s(sj.source);if(!/^https:\/\//i.test(mediaUrl))return[];
 var master=await req(mediaUrl,{ref:embedUrl,origin:origin,timeout:16000});if(!master||!master.ok||!/^#EXTM3U/.test(s(master.text))||master.text.indexOf("#EXT-X-STREAM-INF")<0)return[];
 var label=(c.brand||"AniFlix")+" HD";
 return[{name:label,title:label,provider:c.provider||"aniflix-uno",isDirect:true,quality:"HD",language:"VO",url:master.url||mediaUrl,headers:{"User-Agent":c.ua,"Referer":embedUrl,"Origin":origin,"Accept":"*/*"},niakvioIdentityAuthority:"provider-source-coordinate-v1",niakvioIdentitySourceTitle:hit.sourceTitle,niakvioIdentityMediaType:"anime",niakvioIdentitySeason:q.season,niakvioIdentityEpisode:q.episode,niakvioPresentationOnly:true}];
}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:c.provider||"aniflix-uno",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "provider": "aniflix-uno",
        "brand": str(cfg.get("brand") or "AniFlix"),
        "site": str(cfg.get("site") or "https://aniflix.uno").rstrip("/"),
        "api": str(cfg.get("api") or "https://api.aniflix.uno").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "timeout": int(cfg.get("timeout_ms") or 14000),
    }
    wrapper = WRAPPER.replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "discovery": "source-lookup-exact-title-season",
            "sourceIdentity": "aniflix lookup name + MAL episode route",
            "reader": "playback candidates saitama -> episode embeds -> megavid payload -> source HLS",
            "identityAuthority": "provider-source-coordinate-v1",
            "terminal": "2xx EXTM3U master from megavid source",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
