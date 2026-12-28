#!/usr/bin/env python3
"""Nakios current search -> work page -> declared player terminal runtime.

Movie work pages are reachable at ``/movie/{slug}`` and list current players.
Uqload exposes a packed HLS manifest; Vidzy exposes a direct HLS reference that
can be slow, so it is tried after Uqload with a short bounded timeout. A stream
is returned only after a 2xx response whose body begins with #EXTM3U.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.NAKIOS.SEARCH.RUNTIME.V2"
MARKER = "NIAKVIO_NAKIOS_SEARCH_RUNTIME_V2"

WRAPPER = r'''/* NIAKVIO_NAKIOS_SEARCH_RUNTIME_V2 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function slug(v){return s(v).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")}
function dec(v){return s(v).replace(/&quot;/g,'"').replace(/&#0?39;|&#x27;/g,"'").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&amp;/g,"&").replace(/\\\//g,"/").replace(/\\u002[fF]/g,"/").replace(/\\u0026/g,"&").replace(/\\u003[dD]/g,"=")}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var raw=s((obj&&(obj.canonicalMediaType||obj.semanticType||obj.mediaType||obj.type))||args[1]||ctx.canonicalMediaType||ctx.mediaType||"").toLowerCase();var semantic=raw==="anime"?"anime":(raw==="movie"?"movie":"tv");if(raw==="series"||raw==="anime")raw="tv";if(raw!=="movie"&&raw!=="tv")return null;
var meta=(obj&&(obj.tmdbMetadata||obj.metadata))||ctx.tmdbMetadata||{};
var title=s((obj&&(obj.title||obj.name))||meta.title||meta.name||meta.original_title||meta.original_name||args[2]||"");if(!title)return null;
var tmdbId=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof args[0]==="string"||typeof args[0]==="number"?args[0]:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
var rawSeason=(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season));var season=(rawSeason!=null&&s(rawSeason)!==""&&Number.isInteger(Number(rawSeason))&&Number(rawSeason)>=0)?Number(rawSeason):1;
var episode=Number((obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode))||0)||1;
return{tmdbId:tmdbId,title:title,slug:slug(title),type:raw,semantic:semantic,season:season,episode:episode}}
function H(ref){return{"User-Agent":c.ua,"Accept":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7","Referer":ref||c.site+"/"}}
async function get(url,ref,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:H(ref),signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:r.status,text:text,url:r.url||url}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function K(n,r){var z="0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ";return n<r?z.charAt(n):K(Math.floor(n/r),r)+z.charAt(n%r)}
function Q(src,pos){while(pos<src.length&&/\s/.test(src.charAt(pos)))pos++;var q=src.charAt(pos);if(q!=="'"&&q!=='"')return null;var out="",i=pos+1;for(;i<src.length;i++){var ch=src.charAt(i);if(ch===q)return{v:out,p:i+1};if(ch==="\\"&&i+1<src.length){i++;var e=src.charAt(i);out+=e==="n"?"\n":e==="r"?"\r":e==="t"?"\t":e}else out+=ch}return null}
function U(src,off){var mark="eval(function(p,a,c,k,e,d)",st=src.indexOf(mark,off||0);if(st<0)return null;var call=src.indexOf("}(",st);if(call<0)return null;var p=Q(src,call+2);if(!p)return null;var pos=p.p;while(pos<src.length&&/\s/.test(src.charAt(pos)))pos++;if(src.charAt(pos)!==",")return null;var m=/^\s*(\d+)\s*,\s*(\d+)\s*,/.exec(src.slice(pos+1));if(!m)return null;var radix=Number(m[1]),count=Number(m[2]);if(radix<2||radix>62||count>10000)return null;pos=pos+1+m[0].length;var w=Q(src,pos);if(!w)return null;var vals=w.v.split("|"),d={};for(var n=count-1;n>=0;n--){var k=K(n,radix);d[k]=(n<vals.length&&vals[n])?vals[n]:k}return{decoded:p.v.replace(/\b\w+\b/g,function(x){return Object.prototype.hasOwnProperty.call(d,x)?d[x]:x}),next:call+2}}
function E(src){var full=s(src),pos=0;for(var i=0;i<8;i++){var row=U(full,pos);if(!row)break;full+="\n"+row.decoded;pos=row.next}return full}
function hlsList(text){var full=dec(E(text)),out=[],seen={},re=/https?:\/\/[^\s"'<>\\]+\.m3u8[^\s"'<>\\]*/gi,m;while((m=re.exec(full))!==null){var u=m[0].replace(/[),;\]]+$/,"");if(!seen[u]){seen[u]=1;out.push(u)}}return out}
function embeds(html){var d=dec(html),out=[],seen={},re=/https?:\/\/[^\s"'<>\\]+/gi,m;while((m=re.exec(d))!==null){var u=m[0].replace(/[),;\]]+$/,"");if(!/vidzy\.(?:org|live|cc)\/embed-|uqload\.cx\/embed-|filemoon|doply|multiup|sandratableother/i.test(u))continue;if(!seen[u]){seen[u]=1;out.push(u)}}out.sort(function(a,b){var au=/uqload/i.test(a)?0:(/vidzy/i.test(a)?1:2),bu=/uqload/i.test(b)?0:(/vidzy/i.test(b)?1:2);return au-bu});return out}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
async function terminal(url,ref,timeout){try{var r=await get(url,ref,timeout||c.timeout);if(!r||!r.ok)return null;if(!/^\s*#EXTM3U/i.test(r.text||""))return null;return{url:url,text:r.text}}catch(_e){return null}}
async function player(embed,detail){var page=await get(embed,detail,c.timeout);if(!page||!page.ok)return null;var xs=hlsList(page.text);for(var i=0;i<xs.length&&i<3;i++){var ok=await terminal(xs[i],embed,/vidzy/i.test(xs[i])?Math.min(c.timeout,3500):c.timeout);if(ok)return{url:ok.url,text:ok.text,referer:embed}}return null}
async function postJson(url,body,origin,referer,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}var r=await g.fetch(url,{method:"POST",redirect:"follow",headers:{"User-Agent":c.ua,"Content-Type":"application/json","Accept":"application/json,text/plain,*/*","Origin":origin,"Referer":referer},body:JSON.stringify(body),signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:r.status,text:text}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
async function moviezStream(url,q,ref){var page=await get(url,ref||"https://api.moviez.ac/",c.timeout);if(!page||!page.ok||!page.text)return null;var m=/window\.P2\s*=\s*(\{[\s\S]*?\})\s*;/i.exec(page.text);if(!m)return null;var token="";try{token=s(JSON.parse(m[1]).t)}catch(_e){token=""}if(!token)return null;var origin="https://api.moviez.ac";var api=await postJson(origin+"/api/v2/stream",{t:token},origin,page.url||url,c.timeout);if(!api||!api.ok||!api.text)return null;var data=null;try{data=JSON.parse(api.text)}catch(_e){data=null}var hls=s(data&&data.hls);if(!/^https?:\/\//i.test(hls))return null;return{url:hls,referer:origin+"/"}}
async function forkEmbedMoviez(q,base){if(!/^\d+$/.test(q.tmdbId||""))return null;var fb=await get(base+"/api/fork-embeds/tv/"+encodeURIComponent(q.tmdbId)+"/"+q.season+"/"+q.episode,base+"/",c.timeout);if(!fb||!fb.ok||!fb.text)return null;var data=null;try{data=JSON.parse(fb.text)}catch(_e){data=null}var players=data&&Array.isArray(data.players)?data.players:[];var exact=new RegExp("/serie/"+q.tmdbId+"/"+q.season+"/"+q.episode+"(?:[/?#]|$)","i");for(var i=0;i<players.length&&i<8;i++){var pu=s(players[i]&&players[i].url);if(!/^https?:\/\//i.test(pu))continue;var pr=await get(pu,base+"/",c.timeout);if(!pr||!pr.ok||!pr.text)continue;var text=dec(pr.text),urls=[],seen={},re=/https?:\/\/api\.moviez\.ac\/[^"'<>\s\\]+/gi,m;while((m=re.exec(text))!==null){var u=m[0].replace(/[),;]+$/,"");if(!seen[u]){seen[u]=1;urls.push(u)}}for(var j=0;j<urls.length;j++){if(!exact.test(urls[j]))continue;var media=await moviezStream(urls[j],q,pr.url||pu);if(media)return media}}return null}
function pathMatches(path,title){var p=s(path).split("?")[0].split("#")[0].split("/").filter(Boolean).pop()||"",a=slug(p),b=slug(title);if(!a||!b)return 0;if(a===b)return 120;if(a.indexOf(b)===0||b.indexOf(a)===0)return 85;return 0}
async function resolve(args){var q=request(args);if(!q)return[];var base=c.site.replace(/\/$/,""),detail=null;
if(q.type==="tv"){var fm=await forkEmbedMoviez(q,base);if(fm){var frow={name:"Nakios",title:"Nakios | "+(q.title||"")+" S"+String(q.season).padStart(2,"0")+"E"+String(q.episode).padStart(2,"0"),url:fm.url,quality:"1080p",language:"VF",headers:H(fm.referer),provider:"nakios",isDirect:true,niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.semantic==="anime"?"anime":"tv",niakvioIdentitySeason:q.season,niakvioIdentityEpisode:q.episode,niakvioPresentationOnly:true};return[frow]}}
if(q.type==="movie"){var sr=await get(base+"/movie/"+encodeURIComponent(q.slug),base+"/",c.timeout);if(sr&&sr.ok&&/embed-|vidzy|uqload/i.test(sr.text||""))detail=sr;
if(!detail){var search=await get(base+"/search/"+encodeURIComponent(q.title),base+"/",c.timeout);if(search&&search.ok){var d=dec(search.text),paths=[],seen={},re=/href=["'](\/movie\/[^"'?#]+)["']/gi,m;while((m=re.exec(d))!==null&&paths.length<8){var p=m[1];if(!seen[p]){seen[p]=1;paths.push({p:p,score:pathMatches(p,q.title)})}}paths.sort(function(a,b){return b.score-a.score});for(var j=0;j<paths.length&&!detail;j++){if(paths[j].score<85)continue;var cand=await get(base+paths[j].p,base+"/",c.timeout);if(cand&&cand.ok)detail=cand}}}
}else{var tvSearch=await get(base+"/search/"+encodeURIComponent(q.title),base+"/",c.timeout);var tvSlug="";if(tvSearch&&tvSearch.ok){var td=dec(tvSearch.text),rows=[],seenT={},tre=/href=["'](\/tv-show\/[^"'?#]+)["']/gi,tm;while((tm=tre.exec(td))!==null){var tp=tm[1];if(!seenT[tp]){seenT[tp]=1;rows.push({p:tp,score:pathMatches(tp,q.title)})}}rows.sort(function(a,b){return b.score-a.score});if(rows.length&&rows[0].score>=85)tvSlug=rows[0].p.split("/").filter(Boolean).pop()}
if(!tvSlug){var direct=await get(base+"/episode/"+encodeURIComponent(q.slug)+"/"+q.season+"-"+q.episode,base+"/",c.timeout);if(direct&&direct.ok&&/embed-|vidzy|uqload/i.test(direct.text||"")){detail=direct;tvSlug=q.slug}}
if(!detail&&tvSlug){var epUrl=base+"/episode/"+encodeURIComponent(tvSlug)+"/"+q.season+"-"+q.episode;var ep=await get(epUrl,base+"/",c.timeout);if(ep&&ep.ok)detail=ep}}
if(!detail)return[];var list=embeds(detail.text),out=[],seenUrl={};for(var i=0;i<list.length&&i<c.maxPlayers;i++){var media=await player(list[i],detail.url);if(!media||seenUrl[media.url])continue;seenUrl[media.url]=1;var row={name:"Nakios | HLS",title:"Nakios | "+(q.title||"HLS")+(q.type==="tv"?" S"+String(q.season).padStart(2,"0")+"E"+String(q.episode).padStart(2,"0"):""),url:media.url,quality:quality(media.text),language:"VF",headers:H(media.referer),provider:"nakios",isDirect:true,niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.type==="movie"?"movie":(q.semantic==="anime"?"anime":"tv"),niakvioIdentitySeason:q.type==="tv"?q.season:0,niakvioIdentityEpisode:q.type==="tv"?q.episode:0,niakvioPresentationOnly:true};if(q.type==="tv"){row.season=q.season;row.episode=q.episode}out.push(row);if(out.length>=c.maxStreams)break}return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"nakios",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''

def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "site": str(cfg.get("site") or "https://nakios.live").rstrip("/"),
        "ua": str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/151 Safari/537.36"),
        "maxPlayers": max(1, min(int(cfg.get("max_players") or 40), 40)),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "timeout": int(cfg.get("timeout_ms") or 7000),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "movieDetail": "/movie/{slug}",
            "playerPriority": ["uqload", "vidzy"],
            "packedDecodeNoEval": True,
            "terminal": "2xx + EXTM3U",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
