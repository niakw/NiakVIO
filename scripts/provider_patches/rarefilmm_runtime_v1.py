#!/usr/bin/env python3
"""Rarefilmm runtime Lego: WordPress search -> post -> OK.ru embed HLS.

Movie identity is bound to the exact source title/year parsed from the
Rarefilmm post and uses provider-source-catalogue-movie-v1.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.RAREFILMM.RUNTIME.V1"
MARKER = "NIAKVIO_RAREFILMM_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_RAREFILMM_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function stripHtml(v){var src=String(v==null?"":v),out="",tag=false;for(var i=0;i<src.length;i++){var c=src.charAt(i);if(tag){if(c===">")tag=false;continue}if(c==="<"){tag=true;continue}out+=c}return out}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&#0*34;|&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&#0*38;|&amp;/gi,"&").replace(/&#8211;|&ndash;/gi,"-").replace(/&#8217;|&rsquo;/gi,"'")}
function norm(v){var x=htmlDecode(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
async function req(url,opt){opt=opt||{};if(!/^https?:\/\//i.test(s(url)))return null;try{var h={"User-Agent":c.ua,"Accept":opt.accept||"text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8","Accept-Language":"en-US,en;q=0.9"};if(opt.ref)h.Referer=opt.ref;if(opt.origin)h.Origin=opt.origin;var r=await g.fetch(url,{method:opt.method||"GET",headers:h,redirect:"follow",signal:timeoutSignal(opt.timeout||c.timeout)});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text||""}}catch(_e){return null}}
function reqArgs(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
 if(media==="series"||media==="show")media="tv";
 if(media!=="movie")return null;
 var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||ctx.tmdbMetadata||null;
 return{tmdbId:raw,mediaType:"movie",metadata:md};
}
async function metadata(q){var md=q.metadata;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;if(md&&typeof md==="object"&&Object.keys(md).length)return md;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:"movie",tmdbNamespace:"movie"});if(r&&r.metadata)return r.metadata;if(r&&typeof r==="object"&&!r.state)return r}}catch(_e){}return{}}
function titleList(md,q){var out=[],seen={};function add(v){var x=s(v).replace(/\s*\(\d{4}\)\s*$/,"").trim();if(!x)return;var k=norm(x);if(!k||seen[k])return;seen[k]=1;out.push(x)}var md=md||{};add(md.title);add(md.name);add(md.original_title);add(md.original_name);add(md.label);if(Array.isArray(md.aliases)){for(var i=0;i<md.aliases.length;i++)add(md.aliases[i])}return out}
function yearOf(md){var d=s(md&&(md.release_date||md.first_air_date||md.year));var m=/^(\d{4})/.exec(d);return m?Number(m[1]):(Number(md&&md.year)||0)}
function parseTitleYear(raw){var txt=s(raw);var ym=/\((\d{4})\)\s*(?:AKA\b.*)?$/i.exec(txt);var yr=ym?Number(ym[1]):0;var title=txt.replace(/\s*\(\d{4}\)\s*(?:AKA\b.*)?$/i,"").trim();return{title:title,year:yr}}
function searchRows(html){var out=[],re=/<h2\b[^>]*class=["'][^"']*excerpt-title[^"']*["'][^>]*>\s*<a\b[^>]*href=["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/gi,m;while((m=re.exec(html||""))!==null&&out.length<30){var href=htmlDecode(m[1]);if(!href)continue;var text=htmlDecode(stripHtml(s(m[2]))).replace(/\s+/g," ").trim();var ty=parseTitleYear(text);if(!ty.title)continue;out.push({href:href,title:ty.title,year:ty.year,label:text})}return out}
function pick(rows,titles,wantYear){var best=null,bestScore=-1;for(var i=0;i<rows.length;i++){var row=rows[i],rn=norm(row.title);if(!rn)continue;var exact=false;for(var j=0;j<titles.length;j++){if(norm(titles[j])===rn){exact=true;break}}if(!exact)continue;var sc=100;if(wantYear&&row.year){if(wantYear===row.year)sc+=40;else continue}else if(wantYear&&!row.year){sc-=5}if(sc>bestScore){best=row;bestScore=sc}}return best}
function findHls(node,depth){if(!node||typeof node!=="object"||depth>6)return"";if(typeof node.hlsManifestUrl==="string"&&/^https?:\/\//i.test(node.hlsManifestUrl))return node.hlsManifestUrl;if(Array.isArray(node)){for(var i=0;i<node.length;i++){var v=findHls(node[i],depth+1);if(v)return v}return""}var keys=Object.keys(node);for(var k=0;k<keys.length;k++){var v=findHls(node[keys[k]],depth+1);if(v)return v}return""}
async function resolve(args){var q=reqArgs(args);if(!q)return[];var md=await metadata(q);var titles=titleList(md,q);if(!titles.length)return[];var wantYear=yearOf(md);var base=s(c.base).replace(/\/+$/,"");if(!/^https?:\/\//i.test(base))return[];var hit=null;for(var ti=0;ti<titles.length&&ti<3&&!hit;ti++){var sr=await req(base+"/?s="+encodeURIComponent(titles[ti]),{ref:base+"/"});if(!sr||!sr.ok||!sr.text)continue;hit=pick(searchRows(sr.text),titles,wantYear)}if(!hit)return[];var detailUrl=hit.href;if(detailUrl.indexOf("//")===0)detailUrl="https:"+detailUrl;if(detailUrl.indexOf("/")===0)detailUrl=base+detailUrl;if(!/^https?:\/\//i.test(detailUrl))return[];var detail=await req(detailUrl,{ref:base+"/"});if(!detail||!detail.ok||!detail.text)return[];var pageTitle=s(stripHtml((detail.text.match(/<title[^>]*>([\s\S]*?)<\/title>/i)||[])[1]));var pn=norm(pageTitle),ht=norm(hit.title);if(!pn||(pn.indexOf(ht)<0))return[];if(hit.year&&pageTitle.indexOf(String(hit.year))<0)return[];var frameRe=/<iframe\b[^>]*\bsrc=["']([^"']+)["']/gi,im,okId="";while((im=frameRe.exec(detail.text))!==null){var fu=htmlDecode(im[1]).trim();if(fu.indexOf("//")===0)fu="https:"+fu;if(fu.indexOf("/")===0)fu=base+fu;try{var u=new URL(fu);if(/(^|\.)ok\.ru$/i.test(u.hostname)){var mm=/^\/videoembed\/(\d+)/i.exec(u.pathname);if(mm){okId=mm[1];break}}}catch(_e){}}if(!okId)return[];var embed="https://ok.ru/videoembed/"+encodeURIComponent(okId)+"?nochat=1";var ok=await req(embed,{ref:detailUrl,timeout:Math.max(Number(c.timeout)||12000,15000)});if(!ok||!ok.ok||!ok.text)return[];var om=/data-options=["']([^"']+)["']/i.exec(ok.text);if(!om)return[];var raw=htmlDecode(om[1]);var parsed=null;try{parsed=JSON.parse(raw)}catch(_e){}var hls=parsed?findHls(parsed,0):"";if(!hls){var hm=/"hlsManifestUrl"\s*:\s*"([^"]+)"/i.exec(raw);if(hm){try{hls=JSON.parse('"'+hm[1]+'"')}catch(_e2){hls=hm[1].replace(/\\u0026/gi,"&").replace(/\\\//g,"/")}}}if(!/^https?:\/\//i.test(s(hls)))return[];var master=await req(hls,{ref:"https://ok.ru/",accept:"application/vnd.apple.mpegurl,application/x-mpegURL,*/*",timeout:Math.max(Number(c.timeout)||12000,15000)});if(!master||!master.ok||!master.text||!/^#EXTM3U/m.test(master.text))return[];var outUrl=master.url||hls;return[{name:"Rarefilmm",title:"Rarefilmm",provider:"rarefilmm",isDirect:true,quality:"HD",language:"Original",url:outUrl,headers:{"User-Agent":c.ua,"Referer":"https://ok.ru/","Accept":"*/*"},niakvioIdentityAuthority:"provider-source-catalogue-movie-v1",niakvioIdentitySourceTitle:hit.title,niakvioIdentitySourceYear:hit.year||wantYear,niakvioIdentitySourceCatalogueBound:true,niakvioIdentityMediaType:"movie",niakvioPresentationOnly:true}]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"rarefilmm",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://rarefilmm.com").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "timeout": int(cfg.get("timeout_ms") or 12000),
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
            "search": "/?s={title}",
            "postPlayer": "iframe ok.ru/videoembed -> data-options.hlsManifestUrl",
            "identityAuthority": "provider-source-catalogue-movie-v1",
            "terminal": "2xx EXTM3U master from okcdn",
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
