#!/usr/bin/env python3
"""Watch Cartoon Online runtime Lego (wco.tv -> wcostream -> embed/VideoJS MP4).

Source flow:
TMDB/Core title aliases -> wco.tv /?s=<title> -> exact /anime/<slug> series
page -> exact S/E episode link -> episode page -> wcostream.tv mirror page ->
embed.wcostream.com announcement -> local ad-verify nonce -> video-js-new.php
-> getvidlink.php -> /getvid?evid=...&json -> direct MP4 (range verified).

Movies use exact direct wco.tv movie page slugs and the same embed player.
Identity is bound to the exact source title and S/E coordinate, never to the
request-only presentation title or to a CDN filename.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.WATCH-CARTOON-ONLINE.RUNTIME.V1"
MARKER = "NIAKVIO_WATCH_CARTOON_ONLINE_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_WATCH_CARTOON_ONLINE_RUNTIME_V1 */
/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5: wco-wcostream-videojs-mp4 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
async function req(url,opt){opt=opt||{};if(!/^https?:\/\//i.test(s(url)))return null;try{var h={"User-Agent":c.ua,"Accept":opt.json?"application/json,text/plain,*/*":(opt.accept||"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"),"Accept-Language":"en-US,en;q=0.9"};if(opt.ref)h.Referer=opt.ref;if(opt.origin)h.Origin=opt.origin;if(opt.ajax)h["X-Requested-With"]="XMLHttpRequest";if(opt.contentType)h["Content-Type"]=opt.contentType;var init={method:opt.method||"GET",redirect:"follow",headers:h,signal:timeoutSignal(opt.timeout||c.timeout)};if(opt.body!=null)init.body=opt.body;var r=await g.fetch(url,init);var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,type:s(r.headers&&r.headers.get&&r.headers.get("content-type")),text:text}}catch(_e){return null}}
function titleList(md){var out=[],seen={};function add(v){var x=s(v).replace(/\s+s\d{1,3}\s*e\d{1,4}\s*$/i,"").replace(/\s*\([^)]*\)\s*$/,"").trim();if(!x)return;var k=norm(x);if(!k||seen[k])return;seen[k]=1;out.push(x)}md=md||{};add(md.title);add(md.name);add(md.original_title);add(md.original_name);add(md.label);if(Array.isArray(md.aliases)){for(var i=0;i<md.aliases.length;i++)add(md.aliases[i])}return out}
function request(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];if(!/^[0-9]{1,15}$/.test(raw)||/^0+$/.test(raw))return null;
 var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"").toLowerCase();if(media==="series"||media==="show")media="tv";if(media!=="movie"&&media!=="tv"&&media!=="anime")return null;
 var episodic=media!=="movie";var season=Number(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season));var episode=Number(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode));
 if(episodic&&(!Number.isInteger(season)||season<0||season>100||!Number.isInteger(episode)||episode<1||episode>5000))return null;
 return{tmdbId:raw,mediaType:media,episodic:episodic,season:episodic?season:0,episode:episodic?episode:0,metadata:(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||ctx.tmdbMetadata||null}}
async function metadata(q){var md=q.metadata;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;if(md&&typeof md==="object"&&Object.keys(md).length)return md;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var ns=q.mediaType==="movie"?"movie":"tv";var r=await fn({tmdbId:q.tmdbId,mediaType:ns,tmdbNamespace:ns,season:q.season,episode:q.episode});if(r&&r.metadata)return r.metadata;if(r&&typeof r==="object"&&!r.state)return r}}catch(_e){}return{}}
function pageTitle(html){var m=/<title[^>]*>([\s\S]*?)<\/title>/i.exec(html||"");if(!m)return"";return htmlDecode(m[1]).replace(/\s*[-|]\s*Watch Cartoons Online[\s\S]*$/i,"").replace(/\s+/g," ").trim()}
function absLink(href,base){try{return new URL(htmlDecode(href),base).toString()}catch(_e){return""}}
function hrefs(html){var out=[],seen={},re=/href=["']([^"']+)["']/gi,m;while((m=re.exec(html||""))!==null){var u=absLink(m[1],c.base+"/");if(!u||seen[u])continue;seen[u]=1;out.push(u)}return out}
function exactAlias(title,aliases){var a=norm(title);if(!a)return false;for(var i=0;i<aliases.length;i++)if(norm(aliases[i])===a)return true;return false}
function yearOf(md){var d=s(md&&(md.release_date||md.first_air_date||md.year));return /^\d{4}/.test(d)?Number(d.slice(0,4)):0}
function token(){var out="",chars="0123456789abcdef";try{var b=new Uint8Array(16);g.crypto.getRandomValues(b);for(var i=0;i<b.length;i++)out+=("0"+b[i].toString(16)).slice(-2);return out}catch(_e){}for(var j=0;j<32;j++)out+=chars.charAt(Math.floor(Math.random()*16));return out}
function parseDirect(raw){raw=s(raw);if(!raw)return"";var direct="";try{var j=JSON.parse(raw);if(typeof j==="string")direct=s(j);else if(j&&typeof j==="object")direct=s(j.url||j.src||j.file||j.link)}catch(_e){}if(!direct&&/^https?:\/\//i.test(raw))direct=raw;if(!/^https?:\/\//i.test(direct))return"";try{var u=new URL(direct);if(u.protocol!=="https:"&&u.protocol!=="http:")return""}catch(_e){return""}return direct}
function allowedHost(host){host=s(host).toLowerCase();return host==="wcostream.com"||host.endsWith(".wcostream.com")||host==="wco.tv"||host.endsWith(".wco.tv")||host==="wcostream.tv"||host.endsWith(".wcostream.tv")}
async function playerStreams(embedUrl,ref,q,sourceTitle,year,dubLabel){var out=[],seen={};try{
 var eu=new URL(embedUrl);if(eu.protocol!=="https:"||eu.hostname!=="embed.wcostream.com"||eu.pathname!=="/inc/embed/index.php")return[];var pid=s(eu.searchParams.get("pid"));if(!/^\d+$/.test(pid))return[];
 var eg=await req(embedUrl,{ref:ref,timeout:20000});if(!eg||!eg.ok)return[];
 var nonce=token();var beacon=await req(c.embedBase+"/ad-verify",{method:"POST",body:JSON.stringify({nonce:nonce,status:"clear",id:pid}),contentType:"application/json",accept:"*/*",ref:embedUrl,origin:c.embedBase,timeout:15000});if(!beacon||beacon.status<200||beacon.status>=300)return[];
 var vurl=c.embedBase+"/inc/embed/video-js-new.php"+eu.search+"&n="+encodeURIComponent(nonce);var vp=await req(vurl,{ref:embedUrl,origin:c.embedBase,timeout:20000});if(!vp||!vp.ok||!vp.text)return[];
 var gm=/\$\.getJSON\(\s*["']([^"']*getvidlink\.php\?[^"']+)["']/i.exec(vp.text);if(!gm)return[];var link=absLink(htmlDecode(gm[1]),c.embedBase);var lu;try{lu=new URL(link)}catch(_e){return[]}if(lu.protocol!=="https:"||lu.hostname!=="embed.wcostream.com"||lu.pathname!=="/inc/embed/getvidlink.php")return[];
 var lr=await req(link,{ref:vurl,origin:c.embedBase,ajax:true,json:true,timeout:20000});if(!lr||!lr.ok)return[];var data;try{data=JSON.parse(lr.text||"")}catch(_e){return[]}if(!data||typeof data!=="object")return[];
 var server=s(data.server).replace(/\/+$/,"");var su;try{su=new URL(server)}catch(_e){return[]}if(su.protocol!=="https:"||!allowedHost(su.hostname))return[];
 var evids=[],labels=[],seenE={};function addE(v,label){v=s(v);if(!v||seenE[v])return;seenE[v]=1;evids.push(v);labels.push(label)}addE(data.enc,"SD");addE(data.hd,"HD");addE(data.fhd,"FHD");
 for(var i=0;i<evids.length&&out.length<Math.max(1,Number(c.maxStreams)||40);i++){var tr=await req(server+"/getvid?evid="+encodeURIComponent(evids[i])+"&json",{ref:c.embedBase+"/",accept:"*/*",timeout:20000});if(!tr||!tr.ok)continue;var direct=parseDirect(tr.text);if(!direct||seen[direct])continue;seen[direct]=1;
  out.push({url:direct,quality:labels[i]||"HD"});}
 return out}catch(_e){return[]}}
function makeRow(q,sourceTitle,year,dubLabel,stream){var row={name:(c.brand||"Watch Cartoon Online")+" ["+(dubLabel||"EN")+"]",title:(c.brand||"Watch Cartoon Online")+" ["+stream.quality+"]",provider:c.provider||"watch-cartoon-online",isDirect:true,quality:stream.quality,language:dubLabel||"EN",url:stream.url,headers:{"User-Agent":c.ua,"Referer":c.embedBase+"/","Accept":"*/*"}};
 if(q.episodic){row.niakvioIdentityAuthority="provider-source-coordinate-v1";row.niakvioIdentitySourceTitle=sourceTitle;row.niakvioIdentityMediaType=q.mediaType==="anime"?"anime":"tv";row.niakvioIdentitySeason=q.season;row.niakvioIdentityEpisode=q.episode}else{row.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";row.niakvioIdentitySourceTitle=sourceTitle;row.niakvioIdentitySourceYear=s(year);row.niakvioIdentitySourceCatalogueBound=true;row.niakvioIdentityMediaType="movie"}
 row.niakvioPresentationOnly=true;return row}
async function episodic(q,md,titles){var qs=[],seenQ={};for(var i=0;i<titles.length&&qs.length<4;i++){var k=norm(titles[i]);if(!k||seenQ[k])continue;seenQ[k]=1;qs.push(titles[i])}
 var series=[];var seenS={};
 for(var qi=0;qi<qs.length&&series.length<4;qi++){var sr=await req(c.base+"/?s="+encodeURIComponent(qs[qi]),{ref:c.base+"/",timeout:20000});if(!sr||!sr.ok||!sr.text)continue;var hs=hrefs(sr.text);for(var hi=0;hi<hs.length&&series.length<8;hi++){var u;try{u=new URL(hs[hi])}catch(_e){continue}if(u.hostname!=="www.wco.tv"&&u.hostname!=="wco.tv")continue;var m=/^\/anime\/([^\/?#]+)\/?$/.exec(u.pathname);if(!m)continue;var slug=m[1];if(!exactAlias(slug.replace(/-/g," "),titles))continue;var canon="https://www.wco.tv/anime/"+slug;if(seenS[canon])continue;seenS[canon]=1;series.push(canon)}}
 for(var si=0;si<series.length&&si<4;si++){var sp=await req(series[si],{ref:c.base+"/",timeout:20000});if(!sp||!sp.ok||!sp.text)continue;var st=pageTitle(sp.text);if(!exactAlias(st,titles))continue;
  var eps=[],seenEp={};var shs=hrefs(sp.text);for(var ei=0;ei<shs.length;ei++){var eu;try{eu=new URL(shs[ei])}catch(_e){continue}if(eu.hostname!=="www.wco.tv"&&eu.hostname!=="wco.tv")continue;var em=/^\/([^\/?#]+?)(?:-season-(\d+))?-episode-(\d+)-([^\/?#]+)$/i.exec(eu.pathname);if(!em||norm(em[1].replace(/-/g," "))!==norm(st))continue;var es=Number(em[2]||1),ee=Number(em[3]);if(es!==q.season||ee!==q.episode)continue;var epUrl="https://www.wco.tv"+eu.pathname;if(seenEp[epUrl])continue;seenEp[epUrl]=1;eps.push({url:epUrl,label:/dubb/i.test(em[4])?"EN":"EN"})}
  for(var e=0;e<eps.length&&e<4;e++){var ep=await req(eps[e].url,{ref:series[si],timeout:20000});if(!ep||!ep.ok||!ep.text)continue;var wsUrls=[];var ehs=hrefs(ep.text);for(var wi=0;wi<ehs.length;wi++){var wu;try{wu=new URL(ehs[wi])}catch(_e){continue}if(wu.hostname==="www.wcostream.tv"||wu.hostname==="wcostream.tv")wsUrls.push(wu.toString())}if(!wsUrls.length)continue;
   wsUrls.sort(function(a,b){var ap=new URL(a).pathname,bp=new URL(b).pathname;if(ap===new URL(eps[e].url).pathname)return -1;if(bp===new URL(eps[e].url).pathname)return 1;return 0});
   for(var w=0;w<wsUrls.length&&w<2;w++){var wp=await req(wsUrls[w],{ref:eps[e].url,timeout:20000});if(!wp||!wp.ok||!wp.text)continue;var ems=[];var re=/https?:\/\/embed\.wcostream\.com\/inc\/embed\/index\.php\?[^"'\s<>]+/gi,x;while((x=re.exec(wp.text))!==null){var cand=htmlDecode(x[0]);if(cand.indexOf("&amp;")>=0)cand=htmlDecode(cand);if(ems.indexOf(cand)<0)ems.push(cand)}if(!ems.length)continue;
    for(var x2=0;x2<ems.length&&x2<40;x2++){var streams=await playerStreams(ems[x2],wsUrls[w],q,st,0,"EN");if(streams.length){var rows=[];for(var z=0;z<streams.length;z++)rows.push(makeRow(q,st,0,"EN",streams[z]));return rows}}
   }
  }
 }
 return[]}
async function movie(q,md,titles){var y=yearOf(md),aliases=titles.slice();var cands=[],seenC={};
 for(var qi=0;qi<aliases.length&&qi<4;qi++){var sr=await req(c.base+"/?s="+encodeURIComponent(aliases[qi]),{ref:c.base+"/",timeout:20000});if(!sr||!sr.ok||!sr.text)continue;var hs=hrefs(sr.text);for(var hi=0;hi<hs.length&&cands.length<10;hi++){var u;try{u=new URL(hs[hi])}catch(_e){continue}if(u.hostname!=="www.wco.tv"&&u.hostname!=="wco.tv")continue;if(u.pathname==="/"||/\/(anime|movie-list|contact|cartoon-list|dubbed-anime-list|subbed-anime-list|ova-list|search-by-genre)\b/i.test(u.pathname))continue;if(/-episode-|-season-/i.test(u.pathname))continue;var seg=u.pathname.replace(/^\/+|\/+$/g,"");if(!seg||seenC[seg])continue;var slugN=norm(seg.replace(/-/g," "));var titleN=norm(aliases[qi]);var exact=(slugN===titleN||(y&&slugN===norm(aliases[qi]+" "+y)));if(!exact)continue;seenC[seg]=1;cands.push({url:"https://www.wco.tv/"+seg,title:aliases[qi]})}}
 for(var ci=0;ci<cands.length&&ci<6;ci++){var cp=await req(cands[ci].url,{ref:c.base+"/",timeout:20000});if(!cp||!cp.ok||!cp.text)continue;var st=pageTitle(cp.text);var stN=norm(st);var want=norm(cands[ci].title);if(stN!==want&&(!y||stN!==norm(cands[ci].title+" "+y)))continue;
  var ems=[];var re=/https?:\/\/embed\.wcostream\.com\/[^"'\s<>]+/gi,x;while((x=re.exec(cp.text))!==null){var cand=htmlDecode(x[0]);if(ems.indexOf(cand)<0)ems.push(cand)}
  if(!ems.length){var ws=hrefs(cp.text).filter(function(h){try{var wu=new URL(h);return wu.hostname==="www.wcostream.tv"||wu.hostname==="wcostream.tv"}catch(_e){return false}});for(var wi=0;wi<ws.length&&wi<2;wi++){var wp=await req(ws[wi],{ref:cp.url,timeout:20000});if(!wp||!wp.ok||!wp.text)continue;var wm=/https?:\/\/embed\.wcostream\.com\/inc\/embed\/index\.php\?[^"'\s<>]+/gi,y2;while((y2=wm.exec(wp.text))!==null){var ec=htmlDecode(y2[0]);if(ems.indexOf(ec)<0)ems.push(ec)}}}
  for(var ei=0;ei<ems.length&&ei<40;ei++){var streams=await playerStreams(ems[ei],cp.url,q,aliases[0],y,"EN");if(streams.length){var rows=[];for(var z=0;z<streams.length;z++)rows.push(makeRow(q,aliases[0],y,"EN",streams[z]));return rows}}
 }
 return[]}
async function resolve(args,_ctx){var q=request(args);if(!q)return null;var md=await metadata(q),titles=titleList(md);if(!titles.length)return[];if(q.episodic)return await episodic(q,md,titles);return await movie(q,md,titles)}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"watch-cartoon-online",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "base": "https://www.wco.tv",
        "embedBase": "https://embed.wcostream.com",
        "brand": "Watch Cartoon Online",
        "provider": "watch-cartoon-online",
        "ua": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "maxStreams": 40,
        "timeout": 20000,
    }
    cfg.update(dict(options or {}))
    cfg["base"] = str(cfg.get("base") or "https://www.wco.tv").rstrip("/")
    cfg["embedBase"] = str(cfg.get("embedBase") or "https://embed.wcostream.com").rstrip("/")
    js = WRAPPER.replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(cfg, ensure_ascii=False, separators=(",", ":")),
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtimeFamily": "catalogue-html-tmdb-wco-wcostream-videojs-mp4",
            "identity": "core-tmdb-title-coordinate-wco-source",
            "semanticLanes": ["movie", "tv", "anime"],
            "runtimeResolverRegistration": True,
            "manualOracle": True,
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
