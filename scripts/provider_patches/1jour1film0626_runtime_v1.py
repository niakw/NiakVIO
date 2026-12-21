#!/usr/bin/env python3
"""1jour1film0626 runtime Lego (WP REST -> admin-ajax -> reader/vidara HLS).

Representative chains:
Movie: WP /wp-json/wp/v2/movies -> admin-ajax doo_player_ajax (type=movie)
-> source reader (cetaitmieuxavant.website) vpm_get_sources -> vidara server
-> /api/stream -> HLS master.
TV: WP tvshows + seasons + episodes (source S/E title) -> admin-ajax
doo_player_ajax (type=tv) -> vidara -> /api/stream -> HLS master.

Movie identity uses the source WP movie title and the year on the reader page
(provider-source-catalogue-movie-v1).  Episodic identity uses the source WP
series title and source S/E coordinate (provider-source-coordinate-v1).
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.1JOUR1FILM0626.RUNTIME.V1"
MARKER = "NIAKVIO_1JOUR1FILM0626_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_1JOUR1FILM0626_RUNTIME_V1 */
/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5: 1jour-wp-rest-admin-ajax-vidara */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function slug(v){return s(v).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
async function req(url,opt){opt=opt||{};if(!/^https?:\/\//i.test(s(url)))return null;try{var h={"User-Agent":c.ua,"Accept":opt.json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9"};if(opt.ref)h.Referer=opt.ref;if(opt.origin)h.Origin=opt.origin;if(opt.ajax)h["X-Requested-With"]="XMLHttpRequest";var init={method:opt.method||"GET",redirect:"follow",headers:h,signal:timeoutSignal(opt.timeout||c.timeout)};if(opt.body){init.body=opt.body;if(opt.form)h["Content-Type"]="application/x-www-form-urlencoded; charset=UTF-8"}var r=await g.fetch(url,init);var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,type:s(r.headers&&r.headers.get&&r.headers.get("content-type")),text:text}}catch(_e){return null}}
function titleList(md,q){var out=[],seen={};function add(v){var x=s(v).replace(/\s+s\d{1,3}\s*e\d{1,4}\s*$/i,"").replace(/\s*\([^)]*\)\s*$/,"").trim();if(!x)return;var k=norm(x);if(!k||seen[k])return;seen[k]=1;out.push(x)}var md=md||{};add(md.title);add(md.name);add(md.original_title);add(md.original_name);add(md.label);if(Array.isArray(md.aliases)){for(var i=0;i<md.aliases.length;i++)add(md.aliases[i])}return out}
function request(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 if(!/^[0-9]{1,15}$/.test(raw)||/^0+$/.test(raw))return null;
 var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
 if(media==="series"||media==="show")media="tv";if(media!=="movie"&&media!=="tv"&&media!=="anime")return null;
 var seasonRaw=obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season);
 var episodeRaw=obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode);
 var episodic=media!=="movie";var season=Number(seasonRaw),episode=Number(episodeRaw);
 if(episodic&&(!Number.isInteger(season)||season<1||season>100||!Number.isInteger(episode)||episode<1||episode>5000))return null;
 return{tmdbId:raw,mediaType:media,season:episodic?season:0,episode:episodic?episode:0,episodic:episodic,metadata:(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||ctx.tmdbMetadata||null};
}
async function metadata(q){var md=q.metadata;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;if(md&&typeof md==="object"&&Object.keys(md).length)return md;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var ns=q.mediaType==="movie"?"movie":"tv";var r=await fn({tmdbId:q.tmdbId,mediaType:ns,tmdbNamespace:ns,season:q.season,episode:q.episode});if(r&&r.metadata)return r.metadata;if(r&&typeof r==="object"&&!r.state)return r}}catch(_e){}return{}}
async function wpJson(path){var r=await req(c.base+path,{ref:c.base+"/",json:true});if(!r||!r.ok)return null;try{return JSON.parse(r.text||"")}catch(_e){return null}}
function renderedTitle(x){return s(x&&x.title&&(x.title.rendered||x.title))}
async function adminAjax(fields){var body="action=doo_player_ajax&post="+encodeURIComponent(fields.post)+"&nume="+encodeURIComponent(fields.nume)+"&type="+encodeURIComponent(fields.type);var r=await req(c.base+"/wp-admin/admin-ajax.php",{method:"POST",body:body,form:true,ajax:true,ref:c.base+"/",origin:c.base,json:true});if(!r||!r.ok)return"";try{var j=JSON.parse(r.text||"");return s(j&&j.embed_url)}catch(_e){return""}}
async function readerVidara(readerUrl,sourceTitle,year){
 var page=await req(readerUrl,{ref:c.base+"/"});if(!page||!page.ok||!page.text)return"";
 var vm=/VPM_SLUG\s*=\s*["']([^"']+)["']/.exec(page.text),nm=/VPM_NONCE\s*=\s*["']([^"']+)["']/.exec(page.text),am=/VPM_AJAX\s*=\s*["']([^"']+)["']/.exec(page.text);
 if(!vm||!nm||!am)return"";
 var ajax=am[1].replace(/\\\//g,"/");if(ajax.indexOf("https://")!==0)return"";
 var readerOrigin="";try{readerOrigin=new URL(readerUrl).origin}catch(_e){return""}
 var ajaxOrigin="";try{ajaxOrigin=new URL(ajax).origin}catch(_e){return""}
 if(ajaxOrigin!==readerOrigin)return"";
 var body="action=vpm_get_sources&slug="+encodeURIComponent(vm[1])+"&vpm_src_nonce="+encodeURIComponent(nm[1]);
 var res=await req(ajax,{method:"POST",body:body,form:true,ajax:true,ref:readerUrl,origin:readerOrigin,json:true});if(!res||!res.ok)return"";
 var j;try{j=JSON.parse(res.text||"")}catch(_e){return""}
 if(!j||!j.success||!j.data)return"";
 var readerTitle=s(j.data.title),servers=Array.isArray(j.data.servers)?j.data.servers:null;
 if(!readerTitle||!servers)return"";
 if(norm(readerTitle).indexOf(norm(sourceTitle))<0)return"";
 var rm=/\((\d{4})\)/.exec(readerTitle);if(!rm)return"";var yearVal=Number(rm[1]);
 if(year&&yearVal!==year)return"";
 for(var i=0;i<servers.length;i++){var u=s(servers[i]&&servers[i].url);if(/^https:\/\/(?:[a-z0-9-]+\.)*vidara\.to\/e\/[A-Za-z0-9]+/i.test(u)){return{embedUrl:u,year:yearVal}}
 }
 return"";
}
async function vidaraHls(embedUrl){
 var u;try{u=new URL(embedUrl)}catch(_e){return null}
 var m=/\/e\/([A-Za-z0-9]+)\/?$/.exec(u.pathname||"");if(!m)return null;
 var filecode=m[1],origins=[u.origin];
 var page=await req(embedUrl,{ref:c.base+"/"});if(page&&page.ok&&page.text){var mm=/var\s+MIRROR\s*=\s*["'](https?:\/\/[^"']+)["']/i.exec(page.text);if(mm){try{var mu=new URL(htmlDecode(mm[1]));if(mu.origin&&origins.indexOf(mu.origin)<0)origins.push(mu.origin)}catch(_e){}}}
 for(var i=0;i<origins.length;i++){
  var origin=origins[i],body=JSON.stringify({filecode:filecode,device:"web",codecs:[]});
  var r=await req(origin+"/api/stream",{method:"POST",body:body,ref:embedUrl,origin:origin,json:true,timeout:16000});
  if(!r||!r.ok)continue;
  var j;try{j=JSON.parse(r.text||"")}catch(_e){continue}
  var su=s(j&&j.streaming_url);if(!/^https:\/\//i.test(su))continue;
  var hdrRef=origin+"/";var master=await req(su,{ref:hdrRef,origin:origin,timeout:16000});
  if(!master||!master.ok||!/^#EXTM3U/.test(s(master.text))||master.text.indexOf("#EXT-X-STREAM-INF")<0)continue;
  return{hls:master.url||su,referer:hdrRef,origin:origin};
 }
 return null;
}
async function resolve(args,_ctx){
 var q=request(args);if(!q)return null;
 var md=await metadata(q),names=titleList(md,q);if(!names.length)return[];
 var wantTitle=names[0],keyTitle=slug(wantTitle),year=Number(md.year||0)||0;
 var label=(c.brand||"1jour1film0626")+" HD";
 if(!q.episodic){
  var mov=null,srcTitle="";
  for(var qi=0;qi<names.length&&!mov;qi++){
   var list=await wpJson("/wp-json/wp/v2/movies?search="+encodeURIComponent(names[qi])+"&per_page=10&_fields=id,slug,title");
   if(!Array.isArray(list))continue;
   for(var i=0;i<list.length;i++){var t=renderedTitle(list[i]);for(var j=0;j<names.length;j++){if(norm(t)===norm(names[j])){mov=list[i];srcTitle=t;break}}if(mov)break}
  }
  if(!mov)return[];
  var embed=await adminAjax({post:mov.id,nume:1,type:"movie"});if(!/^https?:\/\//i.test(embed))return[];
  var found=await readerVidara(embed,srcTitle,year);if(!found)return[];
  var hls=await vidaraHls(found.embedUrl);if(!hls)return[];
  return[{name:label,title:label,provider:c.provider||"1jour1film0626",isDirect:true,quality:"HD",language:"VF",url:hls.hls,headers:{"User-Agent":c.ua,"Referer":hls.referer,"Origin":hls.origin,"Accept":"*/*"},niakvioIdentityAuthority:"provider-source-catalogue-movie-v1",niakvioIdentitySourceTitle:srcTitle,niakvioIdentitySourceYear:String(found.year),niakvioIdentitySourceCatalogueBound:true,niakvioIdentityMediaType:"movie",niakvioPresentationOnly:true}];
 }
 var seriesTitle="";
 for(var si=0;si<names.length&&!seriesTitle;si++){
  var shows=await wpJson("/wp-json/wp/v2/tvshows?search="+encodeURIComponent(names[si])+"&per_page=10&_fields=id,slug,title");
  if(!Array.isArray(shows))continue;
  for(var k=0;k<shows.length;k++){var st=renderedTitle(shows[k]);for(var n=0;n<names.length;n++){if(norm(st)===norm(names[n])){seriesTitle=st;break}}if(seriesTitle)break}
 }
 if(!seriesTitle)return[];
 var seasonTag="s"+String(q.season).padStart(2,"0")+"e"+String(q.episode).padStart(2,"0");
 var wantSlug=keyTitle+"-"+seasonTag;
 var eps=null;
 for(var ei=0;ei<names.length&&!eps;ei++){
  var arr=await wpJson("/wp-json/wp/v2/episodes?search="+encodeURIComponent(names[ei])+"&per_page=100&order=asc&_fields=id,slug,title");
  if(!Array.isArray(arr))continue;
  for(var e=0;e<arr.length;e++){var ep=arr[e],et=renderedTitle(ep),es=slug(ep&&ep.slug);var em=/^(.*?)\s+S(\d{1,2})E(\d{1,3})$/i.exec(et);if(!em)continue;if(norm(em[1])!==norm(seriesTitle))continue;if(Number(em[2])!==q.season||Number(em[3])!==q.episode)continue;if(es.indexOf(wantSlug)<0)continue;eps=ep;break}
 }
 if(!eps)return[];
 var seasons=await wpJson("/wp-json/wp/v2/seasons?search="+encodeURIComponent(seriesTitle)+"&per_page=20&_fields=id,slug,title");
 if(!Array.isArray(seasons))return[];
 var seasonOk=false;for(var z=0;z<seasons.length;z++){var stt=renderedTitle(seasons[z]);var sm=new RegExp("^"+norm(seriesTitle).replace(/[.*+?^${}()|[\]\\]/g,"\\$&")+"\\s+(?:saison|season)\\s*"+q.season+"$","i");if(sm.test(norm(stt).replace(/\b(?:saison|season)\b/g,function(x){return x}))){seasonOk=true;break}}
 if(!seasonOk){var sno=new RegExp("\\b(?:saison|season)\\s*0*"+q.season+"\\b","i"),st2=norm(seriesTitle);for(var z2=0;z2<seasons.length;z2++){var tx=norm(renderedTitle(seasons[z2]));if(tx.indexOf(st2)===0&&sno.test(tx)){seasonOk=true;break}}}
 if(!seasonOk)return[];
 var epEmbed=await adminAjax({post:eps.id,nume:1,type:"tv"});if(!/^https?:\/\/(?:[a-z0-9-]+\.)*vidara\.to\/e\/[A-Za-z0-9]+/i.test(epEmbed))return[];
 var epHls=await vidaraHls(epEmbed);if(!epHls)return[];
 return[{name:label,title:label,provider:c.provider||"1jour1film0626",isDirect:true,quality:"HD",language:"VF",url:epHls.hls,headers:{"User-Agent":c.ua,"Referer":epHls.referer,"Origin":epHls.origin,"Accept":"*/*"},niakvioIdentityAuthority:"provider-source-coordinate-v1",niakvioIdentitySourceTitle:seriesTitle,niakvioIdentityMediaType:q.mediaType,niakvioIdentitySeason:q.season,niakvioIdentityEpisode:q.episode,niakvioPresentationOnly:true}];
}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:c.provider||"1jour1film0626",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "provider": "1jour1film0626",
        "brand": str(cfg.get("brand") or "1jour1film0626"),
        "base": str(cfg.get("base") or "https://1jour1film1226b.shop").rstrip("/"),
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
            "discovery": "wp-rest-source-catalogue-exact-title",
            "sourceIdentity": "wp movies/tvshows/episodes/seasons + reader title year",
            "reader": "admin-ajax doo_player_ajax -> reader vpm_get_sources or vidara embed -> /api/stream HLS",
            "identityAuthority": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "terminal": "2xx EXTM3U master from vidara",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
