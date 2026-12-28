#!/usr/bin/env python3
"""Reusable Provider v3 Lego for Brain-accepted adaptive runtime programs.

The accepted program already holds strict identity/playback proof.  This Lego
embeds the audited V5 adaptive runtime generated from those accepted options so
the published provider executes the same bounded recovery path that was proven
in the Brain sandbox.  It never grants playback authority by itself: every
returned stream still goes through the V5 media/identity proof gates.
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.GENERIC.ACCEPTED_PROGRAM.RUNTIME.V1"
GENERIC_REUSABLE = True
POST_CORE = True
MARKER = "NIAKVIO_ACCEPTED_PROGRAM_RUNTIME_V1"

V5_PATH = Path(__file__).resolve().parent / "adaptive_runtime_recovery_v5.py"
_spec = importlib.util.spec_from_file_location("nuvio_adaptive_runtime_recovery_v5_accepted", V5_PATH)
if _spec is None or _spec.loader is None:
    raise RuntimeError(f"cannot load {V5_PATH}")
_v5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_v5)

HANDOFF_DIRECT_PATHS = (
    "/home-v1?to=/watch/movie/{tmdbId}?dv1=1",
    "/home-v1?to=/watch/tv/{tmdbId}/{season}/{episode}?dv1=1",
)

ABS_OLD = 'function abs(v,b){try{return new URL(s(v),b).toString()}catch(_){return""}}'
ABS_NEW = (
    'function abs(v,b){try{var u=new URL(s(v),b).toString();'
    'if(/\\/home-v1(?:\\?|$)/i.test(u)){var i=u.indexOf("?"),q=i>=0?u.slice(i+1):"";'
    'if(!/(?:^|&)to=[^&]+/i.test(q))return ""}return u}catch(_){return""}}'
)

META_JS = r'''async function meta(q){var title=s(q.title||q.name||q.label),year=Number(q.year)||0,aliases=[],b=null,k=(q.mediaType==="tv"||q.mediaType==="anime")?"tv":"movie";function add(v){v=s(v).replace(/\s*\(\d{4}\)\s*$/,"");if(!v)return;var key=n(v);for(var ai=0;ai<aliases.length;ai++)if(n(aliases[ai])===key)return;aliases.push(v)}function project(r){if(r&&r.state==="ok"&&r.metadata&&typeof r.metadata==="object")return r.metadata;if(r&&r.metadata&&typeof r.metadata==="object")return r.metadata;return r&&typeof r==="object"?r:null}function applyMeta(m){if(!m||typeof m!=="object")return;title=title||s(m.title||m.name);year=Number(s(m.release_date||m.first_air_date).slice(0,4))||year;add(title);add(m.title);add(m.name);add(m.original_title);add(m.original_name);var alt=m.alternative_titles&&(m.alternative_titles.titles||m.alternative_titles.results)||[];for(var i=0;i<alt.length&&aliases.length<12;i++)add(alt[i]&&(alt[i].title||alt[i].name));var imdb=s(m.external_ids&&m.external_ids.imdb_id||m.imdb_id);if(imdb&&!q.imdbId)q.imdbId=imdb}add(title);if(q.tmdbId){if(!b){try{if(q.tmdbMetadata)b=project(q.tmdbMetadata);else if(q.metadata)b=project(q.metadata)}catch(_e){}}if(!b){try{var ctx=g.__nuvioMediaContext;if(ctx&&ctx.tmdbMetadata&&(!ctx.tmdbId||String(ctx.tmdbId)===String(q.tmdbId)))b=project(ctx.tmdbMetadata)}catch(_e){}}if(!b){try{var cache=g.__nuvioTmdbMetadataCacheV1,raw=cache&&(cache[k+":"+q.tmdbId]||cache[k+":"+q.tmdbId+":fr-FR"]);if(raw&&typeof raw.then==="function")raw=await raw;b=project(raw)}catch(_e){}}if(!b){try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function")b=project(await getter({tmdbId:String(q.tmdbId),mediaType:k,tmdbNamespace:k,season:q.season,episode:q.episode}))}catch(_e){}}if(b)applyMeta(b)}title=s(title).replace(/\s*\(\d{4}\)\s*$/,"");add(title);return{title:title,year:year,aliases:aliases.slice(0,12)}}'''

URL_OLD = (
    'var target=new URL(u);Object.keys(params).forEach(function(k)'
    '{target.searchParams.set(k,s(params[k]))});u=target.toString()'
)
URL_NEW = (
    'var target=String(u),hash="",hi=target.indexOf("#");'
    'if(hi>=0){hash=target.slice(hi);target=target.slice(0,hi)}'
    'var qi=target.indexOf("?"),root=qi>=0?target.slice(0,qi):target,'
    'baseQ=qi>=0?target.slice(qi+1):"",pairs=[];if(baseQ)pairs.push(baseQ);'
    'Object.keys(params).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(s(params[k])))});'
    'u=root+(pairs.length?"?"+pairs.join("&"):"")+hash'
)


HANDOFF_JS = r"""
/* NIAKVIO_ACCEPTED_HANDOFF_PROTOCOL_V1 */
;(function(g,c){
  "use strict";
  var CFG=c||{};
  var U=CFG.ua||"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36";
  var TIMEOUT=Number(CFG.timeoutMs||9000)||9000;
  function s(v){return String(v==null?"":v).trim()}
  function pad2(n){return (Number(n)<10?"0":"")+Number(n)}
  function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
  function htmlText(html){
    var src=s(html),out="",tag=false,quote="";
    for(var i=0;i<src.length;i++){
      var ch=src.charAt(i);
      if(tag){ if(quote){if(ch===quote)quote="";} else if(ch==="\""||ch==="'")quote=ch; else if(ch===">"){tag=false;out+=" ";} continue; }
      if(ch==="<"){tag=true;quote="";continue;}
      out+=ch;
    }
    return out.replace(/&amp;/gi,"&").replace(/&quot;|&#34;/gi,"\"").replace(/&#0?39;|&#39;|&apos;/gi,"'").replace(/&nbsp;|&#160;/gi," ").replace(/\s+/g," ").trim();
  }
  function aliasHit(text,aliases){
    var n=norm(text);if(!n)return "";
    for(var i=0;i<aliases.length;i++){var a=norm(aliases[i]);if(!a)continue;if(n.indexOf(a)>=0)return s(aliases[i]);if(n.length>=4&&a.indexOf(n)>=0)return s(aliases[i]);}
    return "";
  }
  function episodeMarker(text,season,episode){
    var t=s(text).toLowerCase(),ss=String(Number(season)),ee=String(Number(episode));
    var re=new RegExp("(?:^|[^a-z0-9])s0*"+ss+"[^a-z0-9]?e0*"+ee+"(?=[^a-z0-9]|$)","i");
    if(re.test(t))return true;
    var re2=new RegExp("(?:^|[^a-z0-9])"+ss+"x0*"+ee+"(?=[^a-z0-9]|$)","i");
    return re2.test(t);
  }
  function stripSuffixTitle(v){
    var x=s(v);
    var i=x.indexOf(" - "); if(i>1)x=x.slice(0,i);
    var j=x.indexOf(" | "); if(j>1)x=x.slice(0,j);
    return s(x);
  }
  function rand(){return Math.random().toString(36).slice(2)+Date.now().toString(36)}
  async function getRes(url,opt){
    opt=opt||{};
    var h={"User-Agent":U,"Accept":opt.accept||"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"en-US,en;q=0.9,fr-FR;q=0.8"};
    if(opt.referer)h["Referer"]=opt.referer;
    if(opt.origin)h["Origin"]=opt.origin;
    if(opt.cookie)h["Cookie"]=opt.cookie;
    var ctrl=null,tid=null;
    try{
      if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(e){}},Math.min(TIMEOUT,opt.timeout||TIMEOUT));}
      var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:h,signal:ctrl?ctrl.signal:undefined});
      var text="";try{text=await r.text()}catch(e){text=""}
      return {ok:!!r.ok,status:Number(r.status)||0,url:s(r.url||url),text:s(text)};
    }catch(e){return null}
    finally{if(tid)clearTimeout(tid)}
  }
  var K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  var W=new Array(64);
  function rotr(x,n){return (x>>>n)|(x<<(32-n))}
  function shaFirst32(seed,n){
    var str=seed+":"+n,len=str.length;
    if(len>55)return -1;
    var i;for(i=0;i<16;i++)W[i]=0;
    for(i=0;i<len;i++)W[i>>2]|=str.charCodeAt(i)<<(24-((i&3)<<3));
    W[len>>2]|=0x80<<(24-((len&3)<<3));
    W[15]=len*8;
    for(i=16;i<64;i++){var x=W[i-15],y=W[i-2];var s0=rotr(x,7)^rotr(x,18)^(x>>>3);var s1=rotr(y,17)^rotr(y,19)^(y>>>10);W[i]=(W[i-16]+s0+W[i-7]+s1)|0;}
    var a=0x6a09e667,b=0xbb67ae85,c=0x3c6ef372,d=0xa54ff53a,e=0x510e527f,f=0x9b05688c,g=0x1f83d9ab,h=0x5be0cd19;
    for(var j=0;j<64;j++){
      var S1=rotr(e,6)^rotr(e,11)^rotr(e,25),ch=(e&f)^((~e)&g),t1=(h+S1+ch+K[j]+W[j])|0;
      var S0=rotr(a,2)^rotr(a,13)^rotr(a,22),maj=(a&b)^(a&c)^(b&c),t2=(S0+maj)|0;
      h=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a;a=(t1+t2)|0;
    }
    return (0x6a09e667+a)>>>0;
  }
  function solvePow(seed,bits){
    if(bits<=0)return 0;
    if(bits>=32)bits=31;
    var target=Math.pow(2,32-bits),start=Date.now(),n=0,limit=bits<=18?2000000:5000000;
    while(n<limit){
      n++;
      if(shaFirst32(seed,n)<target)return n;
      if((n&4095)===0&&Date.now()-start>6500)return 0;
    }
    return 0;
  }
  function requestInfo(args){
    var first=args&&args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};
    try{ctx=g&&g.__nuvioMediaContext||{}}catch(e){}
    var raw=s((o&&(o.nuvioInputMediaType||o.mediaType||o.type||o.canonicalMediaType||o.semanticType))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"tv").toLowerCase();
    if(raw==="series"||raw==="show")raw="tv";
    if(raw==="movie")return null;
    var semantic=raw==="anime"?"anime":"tv";
    var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
    if(!/^\d{1,12}$/.test(id))return null;
    var sr=(o&&o.season!=null?o.season:(args[2]!=null?args[2]:ctx.season)),er=(o&&o.episode!=null?o.episode:(args[3]!=null?args[3]:ctx.episode));
    var season=(sr!=null&&s(sr)!==""&&Number.isInteger(Number(sr))&&Number(sr)>=0)?Number(sr):1;
    var episode=(er!=null&&s(er)!==""&&Number.isInteger(Number(er))&&Number(er)>=1)?Number(er):1;
    var md=(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||{};
    var aliases=[];
    function add(v){v=stripSuffixTitle(v);if(v&&aliases.indexOf(v)<0)aliases.push(v);}
    add(md.title);add(md.name);add(md.original_title);add(md.original_name);add(md.english_title);
    add(o&&o.title);add(o&&o.name);add(ctx.title);
    try{var alts=md.alternative_titles&&(md.alternative_titles.titles||md.alternative_titles.results)||[];for(var i=0;i<alts.length&&aliases.length<12;i++)add(alts[i]&&(alts[i].title||alts[i].name));}catch(e){}
    try{var xs=[];if(Array.isArray(o&&o.aliases))xs=o.aliases;else if(Array.isArray(ctx.aliases))xs=ctx.aliases;else if(Array.isArray(md.aliases))xs=md.aliases;for(var j=0;j<xs.length&&aliases.length<16;j++)add(xs[j]);}catch(e){}
    if(!aliases.length)return null;
    return {id:id,semantic:semantic,season:season,episode:episode,aliases:aliases,md:md};
  }
  async function resolveHandoff(args){
    var q=requestInfo(args);if(!q)return null;
    var base=s(CFG.base).replace(/\/+$/,"");
    if(!/^https?:\/\//i.test(base))return null;
    var watchPath="/watch/tv/"+q.id+"/"+q.season+"/"+q.episode;
    // Worker transport follows the provider's dv1 loader + signed handoff and solves Quick check.
    var page=await getRes(base+"/home-v1?to="+watchPath+"?dv1=1",{referer:base+"/",accept:"text/html,application/xhtml+xml,*/*"});
    var decoded=page&&page.ok?page.text.replace(/\\\//g,"/"):"";
    var km=/https?:\/\/keepfast\.st\/embed\/tv\/(\d+)\/(\d+)\/(\d+)/i.exec(decoded);
    if(!km){
      var origin=base;
      if(page&&page.url){try{origin=new URL(page.url).origin}catch(e){}}
      if(page&&page.text){
        var ht=page.text.replace(/\\\//g,"/");
        var m=/window\.location\.replace\(\s*["'](https?:\/\/[^"'\\\s]+)/i.exec(ht)||/href=["'](https?:\/\/[^"']*\/__handoff[^"']*)/i.exec(ht)||/(https?:\/\/[a-z0-9.-]+\/__handoff[^"'\\\s<]*)/i.exec(ht);
        if(m){try{origin=new URL(m[1]).origin}catch(e){}}
      }
      var direct=await getRes(origin+watchPath,{referer:origin+"/",accept:"text/html,application/xhtml+xml,*/*",cookie:"hv=1; hv2=1"});
      var ddec=direct&&direct.ok?direct.text.replace(/\\\//g,"/"):"";
      km=/https?:\/\/keepfast\.st\/embed\/tv\/(\d+)\/(\d+)\/(\d+)/i.exec(ddec);
      if(km){page=direct;decoded=ddec;}
      else if(ddec&&/Quick check/i.test(ddec)){
        var seedRes=await getRes(origin+watchPath+"?__hvtok=1&s=1&r=0&z="+rand(),{referer:origin+watchPath,accept:"application/json,text/plain,*/*",cookie:"hv=1; hv2=1"});
        var sj=null;try{sj=JSON.parse(seedRes&&seedRes.text||"")}catch(e){}
        if(sj&&!sj.stop){
          var seed=s(sj.seed),bits=Number(sj.bits||0),n=0;
          if(seed&&bits>0)n=solvePow(seed,bits);
          if(n||!(seed&&bits>0)){
            var tokUrl=origin+watchPath+"?__hvtok=1"+(n?("&seed="+encodeURIComponent(seed)+"&n="+n):"&nc=1")+"&r=0&z="+rand();
            var tr=await getRes(tokUrl,{referer:origin+watchPath,accept:"*/*",cookie:"hv=1; hv2=1"});
            var tok=tr&&tr.ok?s(tr.text):"";
            if(/^[0-9a-f]{32}/i.test(tok)){
              var fr=await getRes(origin+watchPath,{referer:origin+"/",accept:"text/html,application/xhtml+xml,*/*",cookie:"hv=1; hv2=1; hv3="+tok.slice(0,32)});
              if(fr&&fr.ok){ddec=fr.text.replace(/\\\//g,"/");km=/https?:\/\/keepfast\.st\/embed\/tv\/(\d+)\/(\d+)\/(\d+)/i.exec(ddec);if(km){page=fr;decoded=ddec;}}
            }
          }
        }
      }
    }
    if(!km||km[1]!==q.id||Number(km[2])!==q.season||Number(km[3])!==q.episode)return null;
    var keepfastEmbed=km[0];
    var tm=/<title[^>]*>([\s\S]{1,300}?)<\/title>/i.exec(decoded);
    var pageTitle=tm?htmlText(tm[1]):"";
    var h1m=/<h1[^>]*>([\s\S]{1,400}?)<\/h1>/i.exec(decoded);
    var h1=h1m?htmlText(h1m[1]):"";
    var sourceTitle="";
    if(h1&&aliasHit(h1,q.aliases)){
      var clean=h1.replace(/\s+season\s*\d+\s*$/i,"").replace(/\s+s\d+\s*e\d+\s*$/i,"").replace(/\s+s\d+e\d+\s*$/i,"").replace(/\s*[-|].*$/,"").trim();
      sourceTitle=aliasHit(clean,q.aliases)?clean:aliasHit(h1,q.aliases);
    }
    if(!sourceTitle){
      var om=/<meta[^>]+property=["']og:title["'][^>]+content=["']([^"']+)/i.exec(decoded);
      var og=om?htmlText(om[1]):"";
      if(og&&aliasHit(og,q.aliases)){
        var clean2=og.replace(/^Watch\s+/i,"").replace(/\s*-\s*s\d+\s*e\d+\s*$/i,"");
        clean2=stripSuffixTitle(clean2);
        sourceTitle=aliasHit(clean2,q.aliases)?clean2:aliasHit(og,q.aliases);
      }
    }
    if(!sourceTitle&&pageTitle&&aliasHit(pageTitle,q.aliases)){
      var clean3=pageTitle.replace(/^Watch\s+/i,"").replace(/\s*-\s*s\d+\s*e\d+\s*$/i,"");
      clean3=stripSuffixTitle(clean3);
      sourceTitle=aliasHit(clean3,q.aliases)?clean3:aliasHit(pageTitle,q.aliases);
    }
    if(!sourceTitle||!aliasHit(sourceTitle,q.aliases))return null;
    if(!episodeMarker(h1+" "+pageTitle,q.season,q.episode))return null;
    // Resolve the provider's own KeepFast player -> signed LightServ player -> edge HLS.
    var dataUrl="https://data.keepfast.st/embed/src?type=tv&id="+encodeURIComponent(q.id)+"&s="+q.season+"&e="+q.episode;
    var kj=await getRes(dataUrl,{referer:keepfastEmbed,accept:"application/json,text/plain,*/*"});
    if(!kj||!kj.ok||!kj.text)return null;
    var kd=null;try{kd=JSON.parse(kj.text)}catch(e){kd=null}
    if(!kd||!kd.src)return null;
    if(kd.meta&&s(kd.meta.title)&&!aliasHit(s(kd.meta.title),q.aliases))return null;
    var srcUrl=s(kd.src);
    if(!/^https?:\/\//i.test(srcUrl))return null;
    var embed=await getRes(srcUrl,{referer:keepfastEmbed,accept:"text/html,application/xhtml+xml,*/*"});
    if(!embed||!embed.ok||!embed.text)return null;
    var etm=/<title[^>]*>([\s\S]{1,300}?)<\/title>/i.exec(embed.text);
    var embedTitle=etm?htmlText(etm[1]):"";
    if(!aliasHit(embedTitle,q.aliases)||!episodeMarker(embedTitle,q.season,q.episode))return null;
    var lsvm=/window\.__LSV=(\[[\s\S]*?\]);<\/script>/i.exec(embed.text);
    if(!lsvm)return null;
    var lsv=null;try{lsv=JSON.parse(lsvm[1])}catch(e){lsv=null}
    if(!Array.isArray(lsv)||!Array.isArray(lsv[0])||!lsv[1]||typeof lsv[1]!=="object")return null;
    var metaMap={};
    for(var mk in lsv[1])if(Object.prototype.hasOwnProperty.call(lsv[1],mk))metaMap[s(mk).toUpperCase()]=lsv[1][mk];
    var srcOrigin="https://stellardraftnexus.com";try{srcOrigin=new URL(srcUrl).origin}catch(e){}
    var out=[];
    for(var si=0;si<lsv[0].length&&out.length<2;si++){
      var entry=lsv[0][si]||{},magnet=s(entry.m);
      var ihm=/btih:([0-9a-f]{40})/i.exec(magnet);
      if(!ihm)continue;
      var infohash=ihm[1].toUpperCase(),meta=metaMap[infohash]||lsv[1][infohash]||null;
      var pkey=s(meta&&meta.k);
      if(!pkey)continue;
      var edge=await getRes(srcOrigin+"/lightserv/edge?h="+encodeURIComponent(infohash)+"&p="+encodeURIComponent(pkey),{referer:srcUrl,accept:"application/json,text/plain,*/*"});
      if(!edge||!edge.ok||!edge.text)continue;
      var ej=null;try{ej=JSON.parse(edge.text)}catch(e){ej=null}
      var urls=ej&&Array.isArray(ej.u)?ej.u:[];
      for(var ui=0;ui<urls.length;ui++){
        var cand=s(urls[ui]);
        if(!/^https?:\/\//i.test(cand))continue;
        var pr=await getRes(cand,{referer:srcUrl,accept:"application/vnd.apple.mpegurl,*/*"});
        if(!pr||!pr.ok||!/^\s*#EXTM3U/i.test(pr.text))continue;
        var rm=/RESOLUTION=\d+x(\d+)/i.exec(pr.text);
        var quality=rm?(rm[1]+"p"):(s(entry.q||entry.label)||"HD");
        var lang=/LANGUAGE=["']fre?["']/i.test(pr.text)?"VOSTFR":"VO";
        out.push({
          name:(s(CFG.brand)||q.semantic)+" - "+quality,
          title:sourceTitle+" S"+pad2(q.season)+"E"+pad2(q.episode)+" ["+quality+"]",
          url:cand,
          quality:quality,
          language:lang,
          provider:s(CFG.provider)||"",
          isDirect:true,
          headers:{"User-Agent":U,"Referer":srcUrl,"Accept":"*/*"},
          niakvioIdentityAuthority:"provider-source-coordinate-v1",
          niakvioIdentitySourceTitle:sourceTitle,
          niakvioIdentityMediaType:q.semantic,
          niakvioIdentitySeason:q.season,
          niakvioIdentityEpisode:q.episode,
          niakvioPresentationOnly:true
        });
        break;
      }
    }
    return out.length?out:null;
  }
  function install(container,key){
    if(!container||typeof container[key]!=="function"||container[key].__niakvioAcceptedHandoffProtocolV1)return false;
    var native=container[key];
    var wrapped=async function(){
      try{
        var rows=await resolveHandoff(arguments);
        if(rows&&rows.length)return rows;
      }catch(e){}
      return await native.apply(this,arguments);
    };
    wrapped.__niakvioAcceptedHandoffProtocolV1=true;
    container[key]=wrapped;
    return true;
  }
  var ok=false;
  try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")||install(module.exports,"streams")}catch(e){}
  try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);

"""


def apply(
    text: str,
    options: dict[str, Any] | None = None,
    context: dict[str, Any] | None = None,
    **_kwargs: Any,
) -> str:
    raw = dict(options or {})
    provider_id = str(
        raw.get("provider")
        or raw.get("providerId")
        or (context or {}).get("provider_id")
        or ""
    ).strip().casefold().replace("_", "-")
    if not provider_id:
        raise ValueError("accepted program Lego requires provider")
    context_provider = str((context or {}).get("provider_id") or "").strip().casefold().replace("_", "-")
    if context_provider and context_provider != provider_id:
        raise ValueError(
            f"accepted program Lego provider mismatch: {provider_id} != {context_provider}"
        )
    base_url = str(raw.get("base_url") or raw.get("baseUrl") or "").strip().rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        raise ValueError("accepted program Lego requires HTTP(S) base_url")
    cfg = dict(raw)
    cfg["provider_name"] = str(raw.get("provider_name") or raw.get("providerName") or provider_id)
    cfg["base_url"] = base_url
    current_paths = cfg.get("direct_paths") if isinstance(cfg.get("direct_paths"), list) else []
    cfg["direct_paths"] = list(HANDOFF_DIRECT_PATHS) + [
        str(path) for path in current_paths if str(path) not in HANDOFF_DIRECT_PATHS
    ]
    origins = raw.get("endpoint_origins") if isinstance(raw.get("endpoint_origins"), list) else []
    if not origins:
        cfg["endpoint_origins"] = [base_url]
    wrapper = _v5.apply("", options=cfg).strip()
    meta_start = wrapper.find("async function meta(q){")
    meta_end = wrapper.find("\nfunction jsLiteral(", meta_start)
    if meta_start < 0 or meta_end < 0:
        raise ValueError("accepted program Lego lost TMDB metadata function")
    wrapper = wrapper[:meta_start] + META_JS + wrapper[meta_end:]
    if wrapper.count(ABS_OLD) != 1:
        raise ValueError("accepted program Lego lost URL resolver anchor")
    wrapper = wrapper.replace(ABS_OLD, ABS_NEW, 1)
    if wrapper.count(URL_OLD) != 1:
        raise ValueError("accepted program Lego lost URL parameter builder")
    wrapper = wrapper.replace(URL_OLD, URL_NEW, 1)
    # The accepted program runtime already owns the proven recovery path. Do not
    # spend the provider fetch budget on the pre-repair native getStreams first.
    native_start = 'var nativeTimedOut=false;try{native=await Promise.race(['
    native_end = '])}catch(_){}finally{'
    if wrapper.count(native_start) != 1 or wrapper.count(native_end) < 1:
        raise ValueError("accepted program Lego lost native call anchor")
    start = wrapper.index(native_start)
    finish = wrapper.index(native_end, start)
    wrapper = wrapper[:start] + 'var nativeTimedOut=false;try{native=[]}catch(_){}finally{' + wrapper[finish + len(native_end):]
    if "searchParams.set(" in wrapper or "searchParams.delete(" in wrapper:
        raise ValueError("accepted program Lego retains QuickJS-incompatible URLSearchParams mutation")
    if "NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:" not in wrapper:
        raise ValueError("accepted program Lego lost V5 marker")
    handoff_cfg = {
        "provider": provider_id,
        "base": base_url,
        "brand": str(raw.get("brand") or raw.get("provider_name") or raw.get("providerName") or provider_id),
        "ua": str(
            raw.get("handoff_user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "timeoutMs": max(3000, min(int(raw.get("timeout_ms") or 9000), 15000)),
    }
    wrapper = wrapper + "\n" + HANDOFF_JS.replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(handoff_cfg, ensure_ascii=False, separators=(",", ":")),
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtimeFamily": "brain-accepted-adaptive-runtime-v1",
            "source": "strict-brain-accepted-runtime-program",
            "terminalProofRequired": True,
            "genericReusable": True,
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
