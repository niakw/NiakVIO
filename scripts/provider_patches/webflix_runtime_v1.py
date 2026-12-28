#!/usr/bin/env python3
"""Webflix provider-owned direct FastFlux runtime.

The public Webflix API exposes TMDB-addressed movie and episode endpoints.
This Lego intentionally uses only those deterministic public JSON contracts:
no challenge solver, browser automation, upstream JavaScript execution or
title-only matching is required for the primary path.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.WEBFLIX.RUNTIME.V1"
MARKER = "NIAKVIO_WEBFLIX_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_WEBFLIX_RUNTIME_V1 */
;(function(g,c){
  "use strict";
  function s(v){return String(v==null?"":v).trim()}
  function seasonCoord(v){if(v==null||s(v)==="")return 1;var n=Number(v);return Number.isInteger(n)&&n>=0?n:1}
  function episodeCoord(v){if(v==null||s(v)==="")return 1;var n=Number(v);return Number.isInteger(n)&&n>=1?n:1}
  function argsOf(args){
    var first=args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};
    try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
    var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
    var type=s((o&&(o.canonicalMediaType||o.mediaType||o.type))||ctx.canonicalMediaType||args[1]||"movie").toLowerCase();
    if(type==="series")type="tv";
    var meta=(o&&o.tmdbMetadata)||ctx.tmdbMetadata||{};
    return {
      id:id,
      type:type==="movie"?"movie":"tv",
      semantic:type==="movie"?"movie":(type==="anime"?"anime":"tv"),
      season:seasonCoord((o&&o.season)!=null?o.season:(args[2]!=null?args[2]:ctx.season)),
      episode:episodeCoord((o&&o.episode)!=null?o.episode:(args[3]!=null?args[3]:ctx.episode)),
      title:s((o&&(o.title||o.name))||meta.title||meta.name||meta.original_title||meta.original_name||""),
      year:Number((o&&o.year)||meta.year||String(meta.release_date||"").slice(0,4)||0)||0
    };
  }
  function stamp(rows,q){
    var mt=q.semantic==="anime"?"anime":(q.type==="movie"?"movie":"tv");
    return (rows||[]).map(function(r){
      if(!r||typeof r!=="object")return r;
      var o=Object.assign({},r);
      o.niakvioIdentityAuthority="tmdb-direct-route-v1";
      o.niakvioIdentityTmdbId=q.id;
      o.niakvioIdentityMediaType=mt;
      o.niakvioIdentitySeason=q.type==="tv"?q.season:0;
      o.niakvioIdentityEpisode=q.type==="tv"?q.episode:0;
      o.niakvioPresentationOnly=true;
      return o;
    });
  }
  function headers(){
    return {
      "Accept":"application/json,text/plain,*/*",
      "Accept-Language":"fr-FR,fr;q=0.9,en;q=0.7",
      "Referer":c.base+"/",
      "User-Agent":c.userAgent
    };
  }
  async function responseGet(url,referer,accept){
    var response=await g.fetch(url,{headers:{
      "Accept":accept||"text/html,application/xhtml+xml,*/*",
      "Accept-Language":"fr-FR,fr;q=0.9,en;q=0.7",
      "Referer":referer||c.base+"/",
      "User-Agent":c.userAgent
    },redirect:"follow"});
    if(!response||!response.ok)throw new Error("webflix_http_"+String(response&&response.status||0));
    return response;
  }
  async function jsonGet(path){
    var response=await responseGet(c.base+path,c.base+"/","application/json,text/plain,*/*");
    return await response.json();
  }
  async function textGet(url,referer){
    var response=await responseGet(url,referer,"text/html,application/xhtml+xml,*/*");
    return {url:s(response.url||url),text:await response.text()};
  }
  function norm(v){
    return s(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase()
      .replace(/&[^;]+;/g," ").replace(/[^a-z0-9]+/g," ").trim();
  }
  function attr(html,name){
    var re=new RegExp("\\b"+name+"\\s*=\\s*[\"']([^\"']+)[\"']","i"),m=re.exec(html||"");
    return m?s(m[1]).replace(/&amp;/gi,"&"):"";
  }
  function visibleText(v){
    var src=s(v),out="",inTag=false,quote="";
    for(var i=0;i<src.length;i++){
      var ch=src[i];
      if(inTag){
        if(quote){if(ch===quote)quote="";}
        else if(ch==="\""||ch==="'")quote=ch;
        else if(ch===">"){inTag=false;out+=" ";}
        continue;
      }
      if(ch==="<"){inTag=true;quote="";continue;}
      out+=ch;
    }
    return out.replace(/&amp;/gi,"&").replace(/\s+/g," ").trim();
  }
  function pageTitle(html){
    var m=/<title[^>]*>([\s\S]{0,500}?)<\/title\s*>/i.exec(html||"");
    return m?visibleText(m[1]):"";
  }
  function iframeUrl(html,base){
    var m=/<iframe\b[^>]*\bsrc\s*=\s*[\"']([^\"']+)[\"'][^>]*>/i.exec(html||"");
    if(!m)return "";
    try{return new URL(s(m[1]).replace(/&amp;/gi,"&"),base).toString()}catch(_e){return ""}
  }
  function hlsUrl(html){
    var m=/(https?:\/\/[^"'<>\s]+\.m3u8(?:\?[^"'<>\s]*)?)/i.exec(html||"");
    return m?s(m[1]).replace(/&amp;/gi,"&"):"";
  }
  function mediaUrl(row){
    var u=s(row&&row.url);
    if(!/^https?:\/\//i.test(u))return "";
    if(!/\.(?:mp4|m3u8)(?:$|[?#])/i.test(u))return "";
    return u;
  }
  function stream(row,q,label){
    var url=mediaUrl(row);if(!url)return [];
    return [{
      name:"Webflix"+(label?" - "+label:""),
      title:"Webflix"+(q.type==="tv"?" S"+String(q.season).padStart(2,"0")+"E"+String(q.episode).padStart(2,"0"):""),
      url:url,
      quality:s(row.quality||"Auto"),
      language:s(row.language||"fr"),
      size:s(row.size||""),
      provider:"webflix",
      headers:{
        "Referer":c.base+"/",
        "User-Agent":c.userAgent,
        "Accept":"video/*,*/*;q=0.8"
      }
    }];
  }
  async function movie(q){
    var data=await jsonGet("/api/fastflux?type=movie&tmdb_id="+encodeURIComponent(q.id));
    if(data&&data.success===true&&data.available===true&&data.data){
      var returned=s(data.data.tmdb_id);
      if(!returned||returned===q.id){
        var primary=stream(data.data,q,"FastFlux");
        // The current Webflix movie FastFlux can expose a series-shaped S01/E01
        // storage path.  Preserve Core's fail-closed behavior and only use the
        // direct file when it is not structurally episode-shaped.
        if(primary.length&&!/(?:\/|[-_.])S0*1(?:\/|[-_.]).*E0*1\b/i.test(s(data.data.url)))return primary;
      }
    }

    // Residential oracle: Webflix exposes a TMDB-bound signed Vidzy path.
    var pathData=await jsonGet(
      "/api/player-embed/vidzy-path?kind=movie&tmdbId="+encodeURIComponent(q.id)+"&lang=vf"
    );
    var signedPath=s(pathData&&pathData.url);
    if(!/^\/api\/v\/z\/[A-Za-z0-9_-]+$/.test(signedPath))return [];
    var shell=await textGet(c.base+signedPath,c.base+"/");
    if(!shell||!shell.text)return [];
    var finalUrl=s(shell.url);
    if(finalUrl.indexOf("/movie/"+q.id+"/")<0)return [];
    var shellTitle=pageTitle(shell.text);
    if(q.title&&norm(shellTitle).indexOf(norm(q.title))<0)return [];
    if(q.year&&shellTitle&&shellTitle.indexOf(String(q.year))<0)return [];
    var frame=iframeUrl(shell.text,finalUrl);if(!/^https?:\/\//i.test(frame))return [];
    var player=await textGet(frame,finalUrl);if(!player||!player.text)return [];
    var playerTitle="";
    var tm=/\btitle\s*:\s*[\"']([^\"']+)[\"']/i.exec(player.text);
    if(tm)playerTitle=s(tm[1]);
    if(q.title&&playerTitle&&norm(playerTitle).indexOf(norm(q.title))<0)return [];
    if(q.year&&playerTitle&&playerTitle.indexOf(String(q.year))<0)return [];
    var hls=hlsUrl(player.text);if(!hls)return [];
    return [{
      name:"Webflix - Vidzy",
      title:"Webflix"+(shellTitle?" | "+shellTitle:""),
      url:hls,
      quality:"1080p",
      language:"fr",
      provider:"webflix",
      headers:{"Referer":frame,"User-Agent":c.userAgent,"Accept":"application/vnd.apple.mpegurl,*/*;q=0.8"}
    }];
  }
  async function episode(q){
    var discovery=await jsonGet("/api/series-season-discovery?tmdb_id="+encodeURIComponent(q.id));
    if(!discovery||discovery.success!==true||s(discovery.tmdb_id)!==q.id)return [];
    var key=String(q.season)+"-"+String(q.episode);
    var row=discovery.fastflux&&discovery.fastflux[key];
    if(row&&Number(row.season)===q.season&&Number(row.episode)===q.episode){
      var out=stream(row,q,"FastFlux");if(out.length)return out;
    }
    var data=await jsonGet(
      "/api/fastflux?type=episode&tmdb_id="+encodeURIComponent(q.id)+
      "&season="+encodeURIComponent(String(q.season))+
      "&episode="+encodeURIComponent(String(q.episode))
    );
    if(!data||data.success!==true||data.available!==true||!data.data)return [];
    if(Number(data.data.season)!==q.season||Number(data.data.episode)!==q.episode)return [];
    return stream(data.data,q,"FastFlux");
  }
  async function nexusEpisode(q){
    var pathData=await jsonGet(
      "/api/player-embed/nexus-path?kind=serie&tmdbId="+encodeURIComponent(q.id)+
      "&season="+encodeURIComponent(String(q.season))+
      "&episode="+encodeURIComponent(String(q.episode))+"&lang=vf"
    );
    var signedPath=s(pathData&&pathData.url);
    if(!/^\/api\/v\/n\/[A-Za-z0-9_-]+$/.test(signedPath))return [];
    var shell=await textGet(c.base+signedPath,c.base+"/");
    if(!shell||!shell.text)return [];
    var match=/window\.P2\s*=\s*(\{[\s\S]*?\})\s*;/i.exec(shell.text),player={};
    if(!match)return [];
    try{player=JSON.parse(match[1])}catch(_e){return []}
    var token=s(player&&player.t);
    if(!token)return [];
    var shellUrl=s(shell.url)||c.base+signedPath,origin="";
    try{origin=new URL(shellUrl).origin}catch(_e){origin=c.base}
    var response=await g.fetch(origin+"/api/v2/stream",{
      method:"POST",
      headers:{
        "Content-Type":"application/json",
        "Accept":"application/json,text/plain,*/*",
        "Origin":origin,
        "Referer":shellUrl,
        "User-Agent":c.userAgent
      },
      body:JSON.stringify({t:token}),
      redirect:"follow"
    });
    if(!response||!response.ok)return [];
    var data=await response.json(),hls=s(data&&data.hls);
    if(!/^https?:\/\//i.test(hls))return [];
    return [{
      name:"Webflix",
      title:"Webflix"+(q.title?" | "+q.title:"")+(q.type==="tv"?" S"+String(q.season).padStart(2,"0")+"E"+String(q.episode).padStart(2,"0"):""),
      url:hls,
      quality:"1080p",
      language:"fr",
      provider:"webflix",
      headers:{
        "Referer":origin+"/",
        "User-Agent":c.userAgent,
        "Accept":"application/vnd.apple.mpegurl,*/*"
      }
    }];
  }
  async function webflix(args){
    var q=argsOf(args);
    if(!/^\d+$/.test(q.id))return [];
    try{
      if(q.type==="movie")return stamp(await movie(q),q);
      var rows=await episode(q);
      if(rows&&rows.length)return stamp(rows,q);
      return stamp(await nexusEpisode(q),q);
    }catch(_e){return []}
  }
  function install(container,key){
    if(!container||typeof container[key]!=="function"||container[key].__niakvioWebflixRuntimeV1)return false;
    var wrapped=async function(){return await webflix(arguments)};
    wrapped.__niakvioWebflixRuntimeV1=true;
    container[key]=wrapped;
    return true;
  }
  var installed=false;
  try{if(typeof module!=="undefined"&&module.exports)installed=install(module.exports,"getStreams")||installed}catch(_e){}
  try{
    if(g&&typeof g.getStreams==="function"){
      if(installed&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;
      else install(g,"getStreams");
    }
  }catch(_e){}
  try{
    if(g)g.__niakvioProviderRuntimeResolverV1={provider:"webflix",resolve:async function(args){var rows=await webflix(args);return rows&&rows.length?rows:null}};
  }catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''

def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://webflix.art").rstrip("/"),
        "userAgent": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
               "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151.0.0.0 Safari/537.36"
        ),
    }
    if not payload["base"].startswith(("http://", "https://")):
        raise ValueError("webflix runtime base must be http(s)")
    wrapper = WRAPPER.replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtimeFamily": "tmdb-direct-fastflux-v1",
            "identity": "requested-tmdb-id-plus-exact-tv-season-episode",
            "terminal": "direct-mp4-or-tmdb-signed-vidzy-hls",
            "challengeSolver": False,
            "upstreamJsExecuted": False,
            "legacyExecutableSeed": False,
        },
    )

if __name__ == "__main__":
    raise SystemExit("patch module only")
