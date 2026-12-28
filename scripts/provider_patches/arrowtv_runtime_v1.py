#!/usr/bin/env python3
"""ArrowTV runtime Lego (source-owned TMDB page + Cinezo reader HLS).

Representative chain:
TMDB id -> arrowtv.net /movie|/tv/<tmdbId> source-owned catalogue record
(inline "t" prop with id/type/title/year) -> arrowtv.net /watch/... page
embeds player.cinezo.live /embed/<type>/<tmdbId>[/<season>/<episode>] ->
the player bundle declares the Cinezo source endpoints ->
punkflix JSON HLS (primary) or vidgold HLS (fallback).

Only a 2xx HLS manifest announced by the verified reader is returned.  The
work identity comes from the ArrowTV catalogue page and watch embed, never
from request labels or CDN filenames.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.ARROWTV.RUNTIME.V1"
MARKER = "NIAKVIO_ARROWTV_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_ARROWTV_RUNTIME_V1 */
/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5: arrowtv-managed-source-page-tmdb-provenance */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function abs(u,base){try{return new URL(htmlDecode(u),base).toString()}catch(_e){return""}}
function hostIs(url,suffix){try{var h=new URL(url).hostname.toLowerCase();return h===suffix||h.slice(-(suffix.length+1))==="."+suffix}catch(_e){return false}}
function coord(v){var n=Number(v);return isFinite(n)&&n>0?Math.floor(n):0}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
async function req(url,opt){opt=opt||{};if(!/^https?:\/\//i.test(s(url)))return null;try{var h={"User-Agent":c.ua,"Accept":opt.json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"en-US,en;q=0.9"};if(opt.ref)h.Referer=opt.ref;if(opt.origin)h.Origin=opt.origin;var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:h,signal:timeoutSignal(opt.timeout||c.timeout)});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,type:s(r.headers&&r.headers.get&&r.headers.get("content-type")),text:text}}catch(_e){return null}}
function request(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 if(!/^[0-9]{1,15}$/.test(raw)||/^0+$/.test(raw))return null;
 var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"").toLowerCase();
 if(media==="series"||media==="show")media="tv";
 var seasonRaw=obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season);
 var episodeRaw=obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode);
 var episodic=/anime|tv|show|serie|series/.test(media)||(seasonRaw!=null&&seasonRaw!=="");
 var lane=episodic?(/anime/.test(media)?"anime":"tv"):"movie";
 var season=coord(seasonRaw),episode=coord(episodeRaw);
 if(episodic&&(!Number.isInteger(season)||season<0||!Number.isInteger(episode)||episode<1))return null;
 return{tmdbId:raw,mediaType:lane,episodic:episodic,season:episodic?season:0,episode:episodic?episode:0};
}
/* Work identity belongs to the provider-owned ArrowTV catalogue page that
   carries the serialized TMDB title record ("t" prop: id/type/title/year).
   The request id, watch route, reader embed and terminal CDN never prove it. */
function sourceOwnedMoviePageIdentity(page,root,q,m){
 if(!page||!page.url||!page.body||!root)return null;
 var pageUrl=null,rootUrl=null;
 try{pageUrl=new URL(s(page.url));rootUrl=new URL(s(root))}catch(_e){return null}
 if(pageUrl.origin!==rootUrl.origin)return null;
 if(!/text\/html/i.test(s(page.type)))return null;
 var id=s(q&&q.tmdbId);
 if(!/^[1-9][0-9]{0,14}$/.test(id))return null;
 var lane=s(q&&q.mediaType).toLowerCase();
 var episodic=lane==="tv"||lane==="anime";
 var kind=episodic?"tv":"movie";
 var routeRe=new RegExp("^/"+kind+"/"+id+"(?:-[a-z0-9-]+)?/?$","i");
 if(!routeRe.test(pageUrl.pathname||""))return null;
 var raw=s(page.body);
 if(raw.length<150||raw.length>1572864)return null;
 var decoded=raw.replace(/\\"/g,'"');
 var recordRe=/"t":\{"id":([0-9]{1,15}),"type":"(tv|movie)","title":"((?:\\.|[^"\\])*)","year":"((?:19|20)[0-9]{2})"/g,hit;
 while((hit=recordRe.exec(decoded))!==null){
  if(hit[1]!==id||hit[2]!==kind)continue;
  var title="";
  try{title=s(JSON.parse('"'+hit[3]+'"'))}catch(_e){continue}
  if(!title)continue;
  return{tmdbId:id,mediaType:episodic?(lane==="anime"?"anime":"tv"):"movie",title:title,year:hit[4]};
 }
 return null;
}
async function watchReaderProof(q,root){
 var catalogUrl=root+"/"+(q.episodic?"tv/":"movie/")+q.tmdbId;
 var catalog=await req(catalogUrl,{ref:root+"/"});
 if(!catalog||!catalog.ok||!/text\/html/i.test(catalog.type))return null;
 var identity=sourceOwnedMoviePageIdentity({url:catalog.url||catalogUrl,type:catalog.type,body:catalog.text},root,q,null);
 if(!identity)return null;
 var watchUrl=root+(q.episodic?("/watch/tv/"+q.tmdbId+"?season="+q.season+"&episode="+q.episode):("/watch/movie/"+q.tmdbId));
 var watch=await req(watchUrl,{ref:catalog.url||catalogUrl});
 if(!watch||!watch.ok||!/text\/html/i.test(watch.type))return null;
 var embed=q.episodic?(c.readerOrigin+"/embed/tv/"+q.tmdbId+"/"+q.season+"/"+q.episode):(c.readerOrigin+"/embed/movie/"+q.tmdbId);
 var iframeRe=/<iframe\b[^>]{0,1600}?\bsrc\s*=\s*["']([^"']+)["']/gi,hit,found="";
 while((hit=iframeRe.exec(watch.text||""))!==null){if(htmlDecode(hit[1])===embed){found=embed;break}}
 if(!found)return null;
 var reader=await req(found,{ref:watch.url||watchUrl});
 if(!reader||!reader.ok||!/text\/html/i.test(reader.type)||s(reader.text).length<2000)return null;
 var scriptRe=/<script\b[^>]{0,600}?\bsrc\s*=\s*["']([^"']+)["']/gi,sm,bundleUrl="";
 while((sm=scriptRe.exec(reader.text||""))!==null){var cand=abs(sm[1],found);if(cand.indexOf(c.readerOrigin+"/assets/index-")===0&&/\.js(?:[?#]|$)/i.test(cand)){bundleUrl=cand;break}}
 if(!bundleUrl)return null;
 var bundle=await req(bundleUrl,{ref:found,timeout:Math.max(Number(c.timeout)||9000,Number(c.assetTimeout)||15000)});
 if(!bundle||!bundle.ok||s(bundle.text).length<5000)return null;
 var js=s(bundle.text);
 var canJennifer=/https:\/\/punkflix\.net\/tv\//i.test(js)&&/https:\/\/punkflix\.net\/movie\//i.test(js);
 var canAnne=/https:\/\/q\.vidgold\.vip\/pk\//i.test(js);
 var canSadie=/https:\/\/proxy1\.flikhub\.net/i.test(js);
 if(!canJennifer&&!canAnne&&!canSadie)return null;
 return{identity:identity,embedUrl:found,watchUrl:watch.url||watchUrl,canJennifer:canJennifer,canAnne:canAnne,canSadie:canSadie};
}
function qualityFromWidth(w){var n=Number(w);if(!isFinite(n)||n<=0)return"";if(n>=3600)return"2160p";if(n>=1800)return"1080p";if(n>=1200)return"720p";if(n>=800)return"480p";return""}
function qualityFromJson(j){try{var m=/^(\d+)x(\d+)$/i.exec(s(j&&j.quality&&j.quality.resolution));return m?qualityFromWidth(Number(m[1])):""}catch(_e){return""}}
function baseStream(q,info,label){var row={name:label,title:label,provider:c.provider||"arrowtv",isDirect:true,headers:{"User-Agent":c.ua,"Referer":c.readerOrigin+"/","Origin":c.readerOrigin},niakvioIdentityAuthority:"source-owned-reader-page-tmdb-v1",niakvioIdentityMediaType:info.identity.mediaType,niakvioIdentityTmdbId:info.identity.tmdbId,niakvioIdentitySourcePageMatched:true,niakvioPresentationOnly:true};if(q.episodic){row.niakvioIdentitySeason=q.season;row.niakvioIdentityEpisode=q.episode}return row}
function usableHls(text,base){var lines=s(text).split(/\r?\n/),variantLines=0,mediaLines=0,master=text.indexOf("#EXT-X-STREAM-INF")>=0;for(var i=0;i<lines.length;i++){var line=s(lines[i]);if(!line||line.charAt(0)==="#")continue;if(/^data:/i.test(line))return false;if(/^https?:\/\//i.test(line)||line.charAt(0)==="/"){if(master)variantLines++;else mediaLines++}}return master?variantLines>0:mediaLines>0}
async function resolve(args,_ctx){
 var q=request(args);if(!q)return null;
 var root=c.base;
 var info=await watchReaderProof(q,root);
 if(!info)return[];
 var out=[],seen={};
 function add(row){if(!row||!row.url||seen[row.url])return;seen[row.url]=1;out.push(row)}
 var brand=c.brand||"ArrowTV";
 if(info.canJennifer){
  var jurl=c.readerJsonOrigin+(q.episodic?("/tv/"+q.tmdbId+"/"+q.season+"/"+q.episode+".json"):("/movie/"+q.tmdbId+".json"));
  var jr=await req(jurl,{ref:c.readerOrigin+"/",origin:c.readerOrigin,json:true});
  if(jr&&jr.ok){
   var j=null;try{j=JSON.parse(jr.text||"")}catch(_e){}
   if(j&&j.stream){
    var hu=s(j.stream.hls||j.stream.original||"");
    var ok=false;
    if(/^https:\/\//i.test(hu)&&hostIs(hu,"punkflix.net")){
     if(q.episodic)ok=norm(j.series)===norm(info.identity.title)&&Number(j.season)===q.season&&Number(j.episode)===q.episode;
     else ok=norm(j.title)===norm(info.identity.title)&&Number(j.year)===Number(info.identity.year);
    }
    if(ok){
     var master=await req(hu,{ref:c.readerOrigin+"/",origin:c.readerOrigin});
     if(master&&master.ok&&/^#EXTM3U/.test(s(master.text))){
      /* Keep the display label free of non-title words: Core stream identity
         treats unknown title tokens as title claims and probes TMDB for them. */
      var quality=qualityFromJson(j)||"HD";
      var row=baseStream(q,info,brand+" "+quality);
      row.quality=quality;
      row.url=hu;
      add(row);
     }
    }
   }
  }
 }
 if(out.length<1&&q.mediaType==="anime"&&info.canSadie){
  var surl=c.flikhubOrigin+"/tv?id="+q.tmdbId+"&season="+q.season+"&episode="+q.episode+"&mode=json&sources=sadie&hevc=1";
  var sr=await req(surl,{ref:c.readerOrigin+"/",origin:c.readerOrigin,json:true});
  if(sr&&sr.ok){
   var sj=null;try{sj=JSON.parse(sr.text||"")}catch(_e){}
   if(sj&&sj.source&&sj.meta&&Number(sj.meta.season_number)===q.season&&Number(sj.meta.episode_number)===q.episode){
    var su=s(sj.source.url||"");
    if(!su&&sj.source.qualities&&typeof sj.source.qualities==="object"){for(var qk in sj.source.qualities){var qc=s(sj.source.qualities[qk]&&sj.source.qualities[qk].url||"");if(/^https:\/\//i.test(qc)){su=qc;break}}}
    if(/^https:\/\//i.test(su)&&su.indexOf(c.flikhubOrigin+"/")===0){
     var sp=await req(su,{ref:c.readerOrigin+"/",origin:c.readerOrigin,timeout:Math.max(Number(c.timeout)||9000,Number(c.assetTimeout)||15000)});
     if(sp&&sp.ok&&/^#EXTM3U/.test(s(sp.text))&&usableHls(sp.text,sp.url||su)){
      var srow=baseStream(q,info,brand+" HD");
      srow.quality="HD";
      srow.url=sp.url||su;
      add(srow);
     }
    }
   }
  }
 }
 if(out.length<1&&info.canAnne){
  var aurl=c.anneOrigin+(q.episodic?("/pk/tv/"+q.tmdbId+"/"+q.season+"/"+q.episode+"/index.m3u8"):("/pk/movie/"+q.tmdbId+"/index.m3u8"));
  var ar=await req(aurl,{ref:c.readerOrigin+"/",origin:c.readerOrigin});
  if(ar&&ar.ok&&/^#EXTM3U/.test(s(ar.text))&&usableHls(ar.text,ar.url||aurl)){
   var arow=baseStream(q,info,brand+" HD");
   arow.quality="HD";
   arow.url=ar.url||aurl;
   add(arow);
  }
 }
 if(out.length<1)return[];
 return out.slice(0,Number(c.maxStreams)||40);
}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:c.provider||"arrowtv",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "provider": "arrowtv",
        "brand": str(cfg.get("brand") or "ArrowTV"),
        "base": str(cfg.get("base") or "https://arrowtv.net").rstrip("/"),
        "readerOrigin": str(cfg.get("reader_origin") or "https://player.cinezo.live").rstrip("/"),
        "readerJsonOrigin": str(cfg.get("reader_json_origin") or "https://punkflix.net").rstrip("/"),
        "anneOrigin": str(cfg.get("fallback_origin") or "https://q.vidgold.vip").rstrip("/"),
        "flikhubOrigin": str(cfg.get("flikhub_origin") or "https://proxy1.flikhub.net").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        ),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 12000),
        "assetTimeout": 16000,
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
            "discovery": "tmdb-direct-source-catalogue-record",
            "sourceIdentity": "arrowtv.net /movie|/tv/<tmdbId> inline t-record",
            "reader": "arrowtv.net /watch/... -> player.cinezo.live embed -> declared punkflix JSON / vidgold HLS / flikhub sadie HLS",
            "identityAuthority": "source-owned-reader-page-tmdb-v1",
            "terminal": "2xx + EXTM3U announced by verified reader",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
