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
