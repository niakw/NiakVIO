#!/usr/bin/env python3
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix
import anime_catalogue_runtime_common as common
from catalogue_json_anime_runtime_common import CATALOGUE_JSON_SEASONS_JS

MANAGED_FIX_ID = "PROVIDER.NEKO-SAMA.RUNTIME.V1"
MARKER = "NIAKVIO_NEKO_SAMA_RUNTIME_V2"
CONTRACT_MARKER = "NIAKVIO_NEKO_SEARCH_SEASON_EPLISTER_V3_TERMINAL_CRAWL"

NEKO_BLOCK = r'''  /* NIAKVIO_NEKO_SEARCH_SEASON_EPLISTER_V3_TERMINAL_CRAWL */
  /* NIAKVIO_NEKO_SOURCE_EPLISTER_COORDINATE_V4 */
  function nekoEpisodes(html){
    var out=[],seen={},src=s(html),start=src.indexOf("eplister");if(start<0)return out;
    var end=src.indexOf("</ul>",start),block=end>=0?src.slice(start,end):src.slice(start,start+100000);
    var re=/<a[^>]+href=["']([^"']*episode-(\d+)(?:-saison-(\d+))?[^"'?]*)["'][^>]*>[\s\S]{0,500}?<(?:div|span)[^>]*class=["'][^"']*epl-num[^"']*["'][^>]*>\s*([^<]{0,30})<\/(?:div|span)>/gi,m;
    while((m=re.exec(block))!==null&&out.length<500){var u=abs(m[1],c.base),urlNum=parseInt(m[2],10),visibleNum=parseInt(s(m[4]),10),num=urlNum,sn=m[3]?parseInt(m[3],10):nekoSourceSeason(u);/* A requested E01 must never select an href for E02 because the visible list number claimed E01. */if(!u||!num||(visibleNum&&visibleNum!==urlNum)||seen[num])continue;seen[num]=1;out.push({url:u,num:num,season:sn,label:"Épisode "+num})}
    return out
  }
  function nekoRootSlug(url){
    var path=catalogueOwnedPath(url).toLowerCase(),m=path.match(/^\/anime\/([a-z0-9-]+)\/?$/);
    return m?m[1].replace(/-(?:saison|saga)-\d+$/,""):""
  }
  /* Source-coordinates are taken only from provider-owned catalogue and
   * eplister URLs, NEVER from the TMDB request or the media-player UI label. */
  function nekoSourceSeason(url){var path=catalogueOwnedPath(url),m=path&&/-saison-(\d{1,2})(?=[-/]|$)/i.exec(path);return m&&Number(m[1])>=1&&Number(m[1])<=99?Number(m[1]):null}
  function nekoEpisodeMatches(e,meta){return !!(e&&e.num===meta.episode&&(e.season==null||e.season===meta.season))}
  function nekoSiblingPages(html,sourceUrl,wantedSeason){
    var out=[],seen={},root=nekoRootSlug(sourceUrl),re=/href=["']([^"']*\/anime\/([a-z0-9-]+?)\/?)['"]/gi,m;
    while((m=re.exec(html||""))!==null&&out.length<40){var u=abs(m[1],c.base),sl=s(m[2]).toLowerCase();if(!u||!catalogueOwnedPath(u)||seen[u]||sl===root||!(sl.indexOf(root+"-")===0))continue;seen[u]=1;var sm=sl.match(/-(?:saison|saga)-(\d+)/),sn=sm?parseInt(sm[1],10):null,rank=0;if(wantedSeason&&sn===wantedSeason)rank+=40;else if(wantedSeason&&sn)rank-=Math.min(20,Math.abs(sn-wantedSeason)*2);else if(sn==null)rank-=10;if(/(^|-)(oav|special|film|films|movie|recap|fan-letter)(-|$)/.test(sl))rank-=25;out.push({url:u,season:sn,score:rank})}
    out.sort(function(a,b){return b.score-a.score});return out
  }
  function nekoSeasonCompatible(url,wantedSeason){
    try{
      var path=catalogueOwnedPath(url);if(!path)return false;
      var m=path.match(/-saison-(\d{1,3})(?:\/|$)/i);
      return !m||Number(m[1])===wantedSeason;
    }catch(_e){return false}
  }
  async function nekoFollowHub(url,html,meta){
    var pages=nekoSiblingPages(html,url,meta.season);
    for(var i=0;i<pages.length&&i<5;i++){
      if(!nekoSeasonCompatible(pages[i].url,meta.season))continue;
      var h=await text(pages[i].url,"text/html,*/*");
      var sourceTitle=catalogueSourceTitle(h,meta.aliases);
      if(!sourceTitle)continue;
      var eps=nekoEpisodes(h);
      if(eps.some(function(e){return nekoEpisodeMatches(e,meta)}))
        return {url:pages[i].url,episodes:eps,sourceTitle:sourceTitle};
    }
    return null
  }
  function nekoCandidateScore(url,title,wantedSeason){
    var path=catalogueOwnedPath(url).toLowerCase(),match=path.match(/^\/anime\/([a-z0-9-]+)\/?$/);
    if(!match)return -1000;
    var sl=match[1],sm=sl.match(/-(?:saison|saga)-(\d+)/),sn=sm?parseInt(sm[1],10):null,clean=sl.replace(/-(?:saison|saga)-\d+$/,"").replace(/-/g," "),v=score(clean,title);
    if(wantedSeason&&sn===wantedSeason)v+=40;else if(wantedSeason&&sn)v-=Math.min(60,Math.abs(sn-wantedSeason)*20);else if(sn==null)v-=5;if(/(^|-)(oav|special|film|films|movie|recap|fan-letter)(-|$)/.test(sl))v-=25;return v
  }
  async function nekoSearch(query){
    var h=await text(c.base+"/?s="+encodeURIComponent(query),"text/html,*/*");if(h.length<500)return [];
    var out=[],seen={},re=/href=["']([^"']*\/anime\/[^"']+)["']/gi,m;while((m=re.exec(h))!==null&&out.length<40){var u=abs(m[1],c.base);if(!u||!catalogueOwnedPath(u)||seen[u])continue;seen[u]=1;out.push(u)}return out
  }
  async function nekoFindSeries(meta){
    for(var ai=0;ai<meta.aliases.length&&ai<5;ai++){
      var title=meta.aliases[ai],words=norm(title).split(/\s+/).filter(Boolean),queries=[title];if(words.length>2)queries.push(words.slice(0,2).join(" "));if(words.length>3)queries.push(words.slice(0,3).join(" "));
      var links=[];for(var qi=0;qi<queries.length&&!links.length;qi++)links=await nekoSearch(queries[qi]);
      links.sort(function(a,b){return nekoCandidateScore(b,title,meta.season)-nekoCandidateScore(a,title,meta.season)});
      for(var i=0;i<links.length&&i<7;i++){
        var u=links[i];
        // A season-rank bonus must not turn unrelated search results into
        // another show; the upstream source sometimes returns a default list.
        if(nekoCandidateScore(u,title,meta.season)<65||!nekoSeasonCompatible(u,meta.season))continue;
        var h=await text(u,"text/html,*/*");if(h.length<1000)continue;
        var sourceTitle=catalogueSourceTitle(h,meta.aliases);if(!sourceTitle)continue;
        var eps=nekoEpisodes(h);
        if(!eps.length){
          var hub=await nekoFollowHub(u,h,meta);
          if(hub)return hub;
          continue;
        }
        if(eps.some(function(e){return nekoEpisodeMatches(e,meta)}))
          return {url:u,episodes:eps,sourceTitle:sourceTitle};
      }
      var direct=c.base+"/anime/"+slug(title)+"/",dh=await text(direct,"text/html,*/*");
      if(dh.length>1000){
        var directTitle=catalogueSourceTitle(dh,meta.aliases);
        if(!directTitle)continue;
        var deps=nekoEpisodes(dh);
        if(deps.some(function(e){return nekoEpisodeMatches(e,meta)}))
          return {url:direct,episodes:deps,sourceTitle:directTitle};
        var found=await nekoFollowHub(direct,dh,meta);
        if(found)return found;
      }
    }
    return null
  }
  function nekoVisibleText(v){var src=String(v==null?"":v),out="",inTag=false;for(var i=0;i<src.length;i++){var ch=src.charAt(i);if(ch==="<"){inTag=true;out+=" ";continue}if(ch===">"){inTag=false;continue}if(!inTag)out+=ch}return s(out).replace(/&(?:nbsp|amp|quot|#0*39);/gi," ").replace(/\s+/g," ").trim()}
  function nkK(n,r){var z="0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ";return n<r?z.charAt(n):nkK(Math.floor(n/r),r)+z.charAt(n%r)}
  function nkQ(src,pos){while(pos<src.length&&/\s/.test(src.charAt(pos)))pos++;var q=src.charAt(pos);if(q!=="'"&&q!=='"')return null;var out="",i=pos+1;for(;i<src.length;i++){var ch=src.charAt(i);if(ch===q)return{v:out,p:i+1};if(ch==="\\"&&i+1<src.length){i++;var e=src.charAt(i);out+=e==="n"?"\n":e==="r"?"\r":e==="t"?"\t":e}else out+=ch}return null}
  function nkU(src,off){var mark="eval(function(p,a,c,k,e,d)",st=src.indexOf(mark,off||0);if(st<0)return null;var call=src.indexOf("}(",st);if(call<0)return null;var p=nkQ(src,call+2);if(!p)return null;var pos=p.p;while(pos<src.length&&/\s/.test(src.charAt(pos)))pos++;if(src.charAt(pos)!==",")return null;var m=/^\s*(\d+)\s*,\s*(\d+)\s*,/.exec(src.slice(pos+1));if(!m)return null;var radix=Number(m[1]),count=Number(m[2]);if(radix<2||radix>62||count>10000)return null;pos=pos+1+m[0].length;var w=nkQ(src,pos);if(!w)return null;var vals=w.v.split("|"),d={};for(var n=count-1;n>=0;n--){var k=nkK(n,radix);d[k]=(n<vals.length&&vals[n])?vals[n]:k}return{decoded:p.v.replace(/\b\w+\b/g,function(x){return Object.prototype.hasOwnProperty.call(d,x)?d[x]:x}),next:call+2}}
  function nkE(src){var full=s(src),pos=0;for(var i=0;i<8;i++){var row=nkU(full,pos);if(!row)break;full+="\n"+row.decoded;pos=row.next}return full}
  function nkHls(text){var full=nkE(text),out=[],seen={},re=/https?:\/\/[^\s"'<>\\]+\.m3u8[^\s"'<>\\]*/gi,m;while((m=re.exec(full))!==null){var u=m[0].replace(/[),;\]]+$/,"");if(!u||seen[u])continue;seen[u]=1;out.push(u)}return out}
  async function nekoExtract(embed,ref){var h=await text(embed,"text/html,*/*");if(!h||h.length<100)return null;var xs=nkHls(h);for(var i=0;i<xs.length&&i<3;i++){var u=xs[i];try{var r=await g.fetch(u,{headers:{"User-Agent":c.userAgent,"Accept":"application/vnd.apple.mpegurl,*/*","Referer":c.base+"/"}});if(!r||!r.ok)continue;var t=await r.text();if(!/^\s*#EXTM3U/i.test(t))continue;var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(t))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return{url:u,quality:best?best+"p":"HD"}}catch(_e){}}return null}
  function nekoButtons(html){
    var out=[],groupRe=/<div[^>]*class=["'][^"']*server-group[^"']*["'][^>]*>([\s\S]*?)(?=<div[^>]*class=["'][^"']*server-group|<div[^>]*class=["'][^"']*server-divider|<!--\s*VF SERVERS|$)/gi,gm;
    while((gm=groupRe.exec(html||""))!==null&&out.length<40){var block=gm[1],lm=block.match(/<label[^>]*>([\s\S]*?)<\/label>/i),label=lm?nekoVisibleText(lm[1]).toUpperCase():"",language=/^(?:VF|FRENCH)\b/.test(label)?"VF":"VOSTFR",re=/loadMi\(\{\s*value\s*:\s*['"]([A-Za-z0-9+/=]{20,})['"]\s*\}\)/g,m;
      while((m=re.exec(block))!==null&&out.length<40){try{var decoded=atob(m[1]),sm=decoded.match(/src=["']([^"']+)["']/i),u=sm?abs(sm[1].replace(/&#0*38;/g,"&"),c.base):"";if(u)out.push({url:u,language:language})}catch(_e){}}}
    return out
  }
  async function neko(meta){
    var series=await nekoFindSeries(meta);if(!series||!series.episodes||!series.episodes.length)return [];
    var ep=null;for(var i=0;i<series.episodes.length;i++)if(nekoEpisodeMatches(series.episodes[i],meta)){ep=series.episodes[i];break}if(!ep)return [];
    var eh=await text(ep.url,"text/html,*/*"),buttons=nekoButtons(eh),ordered=buttons.filter(function(b){return b.language==="VF"}).concat(buttons.filter(function(b){return b.language==="VOSTFR"})),out=[],have={};
    for(var j=0;j<ordered.length&&out.length<40;j++){var btn=ordered[j],language=btn.language;if(have[language])continue;var u=btn.url;if(catalogueOwnedPath(u)){var ph=await text(u,"text/html,*/*"),im=ph.match(/class=["'][^"']*player-iframe[^"']*["'][\s\S]{0,400}?src=["']([^"']+)["']/i)||ph.match(/<iframe[^>]*src=["']([^"']+)["']/i);if(!im)continue;u=abs(im[1].replace(/&#0*38;/g,"&"),btn.url)}if(!u)continue;var direct=[];try{if(typeof _crawlDirectMedia==="function")direct=await _crawlDirectMedia([u],ep.url,2)}catch(_e){direct=[]}if(!Array.isArray(direct)||!direct.length){try{var nkEx=await nekoExtract(u,ep.url);if(nkEx)direct=[{url:nkEx.url,quality:nkEx.quality,name:c.name,title:c.name,language:language,provider:"neko-sama",headers:{"Referer":c.base+"/"}}]}catch(_e2){}}if(!Array.isArray(direct)||!direct.length)continue;var st=Object.assign({},direct[0]);st.name=c.name+" ["+language+"]";st.title=(st.title||c.name)+" ["+language+"] "+(ep.label||("Épisode "+meta.episode));st.language=language;st.provider="neko-sama";if(!st.headers)st.headers={"Referer":ep.url};/* Independent HTML catalogue title + explicit same-source S/E is authority only for this exact eplister link. */var pageSeason=nekoSourceSeason(series.url),epSeason=ep.season!=null?ep.season:nekoSourceSeason(ep.url);if(pageSeason!=null&&epSeason!=null&&pageSeason!==epSeason)continue;var sourceSeason=epSeason!=null?epSeason:pageSeason;if(series.sourceTitle&&sourceSeason===meta.season&&ep.num===meta.episode){st.niakvioIdentityAuthority="provider-source-coordinate-v1";st.niakvioIdentitySourceTitle=series.sourceTitle;st.niakvioIdentityMediaType="anime";st.niakvioIdentitySeason=sourceSeason;st.niakvioIdentityEpisode=ep.num;st.niakvioPresentationOnly=true}out.push(st);have[language]=1}
    return out
  }'''


ACTIVE_SITE_WRAPPER = r'''
/* NIAKVIO_NEKO_SAMA_ACTIVE_SITE_RUNTIME_V3 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&[^;]+;/g," ").replace(/[^a-z0-9]+/g," ").trim()}
function slug(v){return s(v).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||ctx.tmdbMetadata||{};
var raw=s((obj&&(obj.nuvioInputMediaType||obj.mediaType||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.mediaType||"tv").toLowerCase();
if(raw==="movie")return null;
var rawSeason=obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season);var season=rawSeason==null||s(rawSeason)===""?1:Number(rawSeason);if(!Number.isInteger(season)||season<1)return null;
var episode=Number((obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode))||1);if(!Number.isInteger(episode)||episode<1)episode=1;
var aliases=uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title]).filter(function(x){return slug(x).length>=2});
if(!aliases.length)return null;return{alias:aliases,season:season,episode:episode}}
function H(ref){return{"User-Agent":c.ua,"Accept":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7","Referer":ref||c.site+"/"}}
async function get(url,ref,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:H(ref),signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text||""}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function stripHtml(v){var src=s(v),out="",tag=false;for(var i=0;i<src.length;i++){var ch=src.charAt(i);if(tag){if(ch===">")tag=false;continue}if(ch==="<"){tag=true;continue}out+=ch}return out.replace(/&amp;/gi,"&").replace(/&quot;/gi,'"').replace(/&#0?39;|&apos;/gi,"'").replace(/\s+/g," ").trim()}
function pageHeading(html){var m=/<h1[^>]*>([\s\S]{1,400}?)<\/h1>/i.exec(html||"")||/<title[^>]*>([\s\S]{1,400}?)<\/title>/i.exec(html||"");return m?stripHtml(m[1]):""}
function titleMatches(heading,aliases){var h=norm(heading);if(!h)return false;for(var i=0;i<aliases.length;i++){var a=norm(aliases[i]);if(a&&(h.indexOf(a)>=0||a.indexOf(h)>=0))return true}return false}
function parseSeasons(html){var m=/<script[^>]*id=["']js-seasons-data["'][^>]*>([\s\S]*?)<\/script>/i.exec(html||"");if(!m)return null;try{var data=JSON.parse(s(m[1]));return Array.isArray(data)?data:null}catch(_e){return null}}
function pickSeason(seasons,season){if(!Array.isArray(seasons))return null;for(var i=0;i<seasons.length;i++){var name=s(seasons[i]&&seasons[i].name),m=/saison\s*(\d+)/i.exec(name);if(m&&Number(m[1])===season)return seasons[i]}return seasons[season-1]||null}
function pickEpisode(season,episode){var lists=season&&season.episods||{};var langs=["vf","vostfr","en","vo"];for(var li=0;li<langs.length;li++){var lang=langs[li],rows=lists[lang];if(!Array.isArray(rows)||!rows.length)continue;for(var i=0;i<rows.length;i++){if(Number(rows[i]&&rows[i].num)===episode)return{lang:lang,row:rows[i]}}}return null}
function hlsFrom(html){var text=s(html).replace(/\\\//g,"/"),m=/file\s*:\s*['"](https?:\/\/[^'"]+\.m3u8[^'"]*)['"]/i.exec(text)||/https?:\/\/[^"'<>\s\\]+\.m3u8[^"'<>\s\\]*/i.exec(text);return m?m[1].replace(/&amp;/gi,"&"):""}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
async function resolve(args){var q=request(args);if(!q)return[];var base=c.site.replace(/\/+$/,"");
for(var ai=0;ai<q.alias.length&&ai<6;ai++){var sl=slug(q.alias[ai]);if(!sl)continue;var page=await get(base+"/anime/"+encodeURIComponent(sl),base+"/",c.timeout);if(!page||!page.ok||!page.text)continue;var heading=pageHeading(page.text);if(!titleMatches(heading,q.alias))continue;var seasons=parseSeasons(page.text);if(!seasons)continue;var season=pickSeason(seasons,q.season);if(!season)continue;var ep=pickEpisode(season,q.episode);if(!ep)continue;var players=Array.isArray(ep.row.players)?ep.row.players:[];
for(var pi=0;pi<players.length&&pi<8;pi++){var src=s(players[pi]&&players[pi].src);if(!/^https?:\/\//i.test(src))continue;var embed=await get(src,page.url||base+"/",c.timeout);if(!embed||!embed.ok||!embed.text)continue;var hls=hlsFrom(embed.text);if(!/^https?:\/\//i.test(hls))continue;var pl=await get(hls,base+"/",c.timeout);if(!pl||!pl.ok||pl.text.indexOf("#EXTM3U")<0)continue;var lang=s(ep.lang).toLowerCase()==="vf"?"VF":(s(ep.lang).toLowerCase()==="vostfr"?"VOSTFR":"VO");return[{name:"Neko-Sama",title:"Neko-Sama | "+(heading||"")+" S"+String(q.season).padStart(2,"0")+"E"+String(q.episode).padStart(2,"0"),url:hls,quality:quality(pl.text),language:lang,provider:"neko-sama",isDirect:true,headers:{"User-Agent":c.ua,"Referer":base+"/","Accept":"*/*"},niakvioIdentityAuthority:"provider-source-coordinate-v1",niakvioIdentitySourceTitle:heading,niakvioIdentityMediaType:"anime",niakvioIdentitySeason:q.season,niakvioIdentityEpisode:q.episode,niakvioPresentationOnly:true}]}
}
return[]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"neko-sama",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER_V3);
'''


def _neko_wrapper() -> str:
    start = common.WRAPPER.find("  function nekoEpisodes(html){")
    end = common.WRAPPER.find("\n\n  function fullEpisodes(html){", start)
    if start < 0 or end < 0:
        raise ValueError("shared anime runtime Neko block anchors missing")
    wrapper = common.WRAPPER[:start] + NEKO_BLOCK + "\n" + CATALOGUE_JSON_SEASONS_JS + common.WRAPPER[end:]
    wrapper = wrapper.replace(
        "  var installed=false;",
        "  try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:\"neko-sama\",resolve:resolve}}catch(_e){}\n  var installed=false;",
        1,
    )
    return "/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */\n" + wrapper


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "mode": "neko_wp",
        "base": "https://animes-sama.su",
        "provider": "neko-sama",
        "name": "Neko-Sama",
        "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 NiakVIO/3",
    }
    cfg.update(dict(options or {}))
    cfg["base"] = str(cfg.get("base") or "https://animes-sama.su").rstrip("/")
    payload = dict(cfg)
    wrapper = _neko_wrapper().replace("MARKER_PLACEHOLDER", MARKER).replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    )
    active = {
        "site": str(cfg.get("active_site") or cfg.get("site") or "https://neko-sama.fr").rstrip("/"),
        "ua": payload["userAgent"],
        "timeout": 9000,
    }
    if not active["site"] or "animes-sama.su" in active["site"]:
        active["site"] = "https://neko-sama.fr"
    wrapper = wrapper + "\n" + ACTIVE_SITE_WRAPPER.replace(
        "CONFIG_PLACEHOLDER_V3",
        json.dumps(active, ensure_ascii=False, separators=(",", ":")),
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "identity": "core-tmdb-aliases-anime-only",
            "movieAliasAllowed": False,
            "animeTvTransportAliasAllowed": True,
            "legacyExecutableSeed": False,
            "runtimeRevision": CONTRACT_MARKER,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
