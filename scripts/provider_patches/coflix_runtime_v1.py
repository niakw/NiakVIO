#!/usr/bin/env python3
"""Clean provider-local Coflix WordPress REST catalogue/player runtime."""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.COFLIX.RUNTIME.V1"
MARKER = "NIAKVIO_COFLIX_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_COFLIX_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&[a-z0-9#]+;/gi," ").replace(/[^a-z0-9]+/g," ").trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<(v||[]).length;i++){var x=s(v[i]);if(x&&!seen[x]){seen[x]=1;out.push(x)}}return out}
function request(args){var first=args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
  var semantic=s((o&&(o.semanticType||o.canonicalMediaType||o.mediaType||o.type))||ctx.semanticType||ctx.canonicalMediaType||args[1]||"movie").toLowerCase();if(semantic==="series")semantic="tv";if(semantic!=="movie"&&semantic!=="tv"&&semantic!=="anime")return null;
  var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];if(!/^\d+$/.test(id))return null;
  return{semantic:semantic,transport:semantic==="movie"?"movie":"tv",tmdbId:id,season:Number((o&&o.season)!=null?o.season:(args[2]!=null?args[2]:ctx.season))||1,episode:Number((o&&o.episode)!=null?o.episode:(args[3]!=null?args[3]:ctx.episode))||1,metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||null}}
function projected(row){if(row&&row.state==="ok"&&row.metadata)row=row.metadata;return row&&typeof row==="object"?row:null}
async function metadata(q){var row=projected(q.metadata);if(row)return row;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:q.transport,tmdbNamespace:q.transport});return projected(r)}}catch(_e){}return null}
function aliases(md){if(!md)return[];var out=[md.title,md.name,md.original_title,md.original_name],alt=md.alternative_titles&&(md.alternative_titles.titles||md.alternative_titles.results||md.alternative_titles);if(Array.isArray(alt))for(var i=0;i<alt.length;i++)out.push(alt[i]&&(alt[i].title||alt[i].name));return uniq(out).slice(0,6)}
function headers(json,referer){return{"User-Agent":c.userAgent,"Accept":json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,*/*","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.7","Referer":referer||c.base+"/"}}
function sleep(ms){return new Promise(function(res){setTimeout(res,ms)})}
async function getText(url,referer){for(var a=0;a<3;a++){try{var r=await g.fetch(url,{headers:headers(false,referer),redirect:"follow"});if(r&&(r.status===429||r.status===503)&&a<2){await sleep(450*(a+1));continue}if(!r||!r.ok)return"";return await r.text()}catch(_e){return""}}return""}
async function getJson(url,referer){for(var a=0;a<3;a++){try{var r=await g.fetch(url,{headers:headers(true,referer),redirect:"follow"});if(r&&(r.status===429||r.status===503)&&a<2){await sleep(450*(a+1));continue}if(!r||!r.ok)return null;return await r.json()}catch(_e){return null}}return null}
async function probeHls(url,referer){try{var r=await g.fetch(url,{headers:headers(false,referer),redirect:"follow"});if(!r||!r.ok)return false;var t=await r.text();return /^#EXTM3U/m.test(String(t||""))}catch(_e){return false}}
function decodeEntities(v){return s(v).replace(/&#8211;|&#8212;/g,"-").replace(/&#0?39;|&#x27;|&apos;/g,"'").replace(/&quot;|&#0?34;/g,'"').replace(/&nbsp;/g," ").replace(/&amp;/g,"&")}
function cfpConfig(html){var m=/data-cfp="([^"]+)"/i.exec(html||"");if(!m)return null;var raw=m[1].replace(/&quot;/g,'"').replace(/&#0?34;/g,'"').replace(/&amp;/g,"&");try{return JSON.parse(raw)}catch(_e){return null}}
function slugify(v){return norm(v).replace(/\s+/g,"-")}
function score(text,query){var a=norm(text),b=norm(query);if(!a||!b)return 0;if(a===b)return 100;if(a.indexOf(b)>=0||b.indexOf(a)>=0)return 80;var aw=a.split(" "),bw=b.split(" "),hit=0;for(var i=0;i<bw.length;i++)if(bw[i].length>=3&&aw.indexOf(bw[i])>=0)hit++;return bw.length?Math.round(hit/bw.length*70):0}
function itemSlug(url){try{var p=new URL(url);var parts=(p.pathname||"/").split("/").filter(Boolean);return parts.length?parts[parts.length-1]:""}catch(_e){return""}}
async function searchCandidates(als,q){var wanted=q.semantic==="movie"?["movies"]:q.semantic==="anime"?["animes","series"]:["series"],out=[],seen={},tried={};async function collect(query,minScore){query=s(query);if(!query||tried[query])return;tried[query]=1;var data=await getJson(c.base+"/wp-json/wp/v2/search?search="+encodeURIComponent(query)+"&per_page=20",c.base+"/");if(!Array.isArray(data))return;for(var j=0;j<data.length;j++){var row=data[j]||{},subtype=s(row.subtype).toLowerCase(),u=s(row.url),title=decodeEntities(row.title||"");if(wanted.indexOf(subtype)<0||!/^https?:\/\//i.test(u)||seen[u])continue;var sc=score(title,query);if(sc<minScore)continue;seen[u]=1;out.push({url:u,title:title,slug:itemSlug(u),score:sc})}}for(var i=0;i<als.length&&i<5;i++)await collect(als[i],80);if(!out.length){var words=norm(als[0]).split(" ").filter(function(t){return t.length>=4&&["avec","dans","pour","that","this","with","from","toute","tous"].indexOf(t)<0});words.sort(function(a,b){return b.length-a.length});for(var w=words.length-1,seenTok=0;w>=0&&seenTok<1;w--){if(words[w].length<4)continue;seenTok++;await collect(words[w],70)}}if(!out.length){var dirs=q.semantic==="movie"?["film"]:q.semantic==="anime"?["anime","serie"]:["serie"];for(var d=0;d<dirs.length;d++){var slug=slugify(als[0]);if(!slug)continue;var du=c.base+"/"+dirs[d]+"/"+slug+"/";if(!seen[du]){seen[du]=1;out.push({url:du,title:als[0],slug:slug,score:50})}}}out.sort(function(a,b){return b.score-a.score});return out.slice(0,6)}
async function apiResolve(params,referer){var keys=Object.keys(params||{}).filter(function(k){return params[k]!=null&&params[k]!==""});if(!keys.length)return null;var qs=keys.map(function(k){return encodeURIComponent(k)+"="+encodeURIComponent(params[k])}).join("&");var d=await getJson(c.base+"/wp-json/coflix/v1/resolve?"+qs,referer);return d&&d.ok===true?d:null}
function edgeUrl(raw){try{var u=new URL(raw),b=new URL(c.base);if(u.hostname===b.hostname&&/^\/wp-json\/coflix\/v1\//.test(u.pathname)){var out=new URL(c.base+"/");out.searchParams.set("rest_route",u.pathname.replace(/^\/wp-json/,""));u.searchParams.forEach(function(v,k){out.searchParams.set(k,v)});return out.toString()}}catch(_e){}return raw}
function makeStream(url,q,lang,referer){return{name:"Coflix"+(lang?" | "+lang:""),title:"Coflix"+(lang?" | "+lang:""),url:url,quality:"HD",language:lang||"Original",provider:"coflix",isDirect:true,headers:{"User-Agent":c.userAgent,"Referer":referer||c.base+"/","Origin":c.base,"Accept":"*/*"}}}
async function streamsFor(d,q,referer){var out=[],seen={},lang=s(d.lang||"");if(d.mode==="direct"&&/^https?:\/\//i.test(s(d.play))){var play=edgeUrl(s(d.play));if(/^https?:/i.test(play)){seen[play]=1;out.push(makeStream(play,q,lang,referer))}}if(out.length)return out.slice(0,c.maxStreams);var embeds=[];if(/^https?:\/\//i.test(s(d.url)))embeds.push(s(d.url));for(var i=0;i<embeds.length&&out.length<c.maxStreams;i++){var u=edgeUrl(embeds[i]);if(seen[u])continue;seen[u]=1;if(/\.m3u8(?:\?|$)/i.test(u)||/\/hls(?:\?|\/|$)/i.test(u)){out.push(makeStream(u,q,lang,referer));continue}if(typeof _crawlDirectMedia==="function"){var direct=[];try{direct=await _crawlDirectMedia([u],referer,2)}catch(_e){direct=[]}if(Array.isArray(direct))for(var j=0;j<direct.length&&out.length<c.maxStreams;j++){var row=direct[j]||{},du=edgeUrl(s(row.url||row));if(!/^https?:\/\//i.test(du)||seen[du])continue;seen[du]=1;var st=makeStream(du,q,lang,referer);if(row.quality)st.quality=s(row.quality);out.push(st)}}}return out}
function attachMovieIdentity(streams,title,year){for(var i=0;i<streams.length;i++){streams[i].niakvioIdentityAuthority="provider-source-catalogue-movie-v1";streams[i].niakvioIdentityMediaType="movie";streams[i].niakvioIdentitySourceTitle=title;streams[i].niakvioIdentitySourceYear=year;streams[i].niakvioIdentitySourceCatalogueBound=true;streams[i].niakvioPresentationOnly=true}return streams}
function attachTvIdentity(streams,q,title){for(var i=0;i<streams.length;i++){streams[i].niakvioIdentityAuthority="provider-source-coordinate-v1";streams[i].niakvioIdentitySourceTitle=title;streams[i].niakvioIdentityMediaType=q.semantic;streams[i].niakvioIdentitySeason=q.season;streams[i].niakvioIdentityEpisode=q.episode;streams[i].niakvioPresentationOnly=true}return streams}
async function movieStreams(q,md,cand){var page=await getText(cand.url,c.base+"/");if(!page)return[];var cfg=cfpConfig(page),params=cfg&&cfg.params;if(!params||String(params.tmdb)!==String(q.tmdbId)||s(params.type).toLowerCase()!=="movie")return[];var d=await apiResolve(params,cand.url);if(!d)return[];var streams=await streamsFor(d,q,cand.url);if(!streams.length)return[];var display=decodeEntities(d.display||cand.title),year=s(params.year),mdYear=Number(s(md.release_date||md.first_air_date).slice(0,4))||0,titleOk=norm(display)&&(norm(display)===norm(md.title)||norm(display)===norm(md.original_title)||aliases(md).map(norm).indexOf(norm(display))>=0);if(titleOk&&/^(19|20)\d{2}$/.test(year)&&(!mdYear||Number(year)===mdYear))attachMovieIdentity(streams,display,year);return streams}
async function episodeUrl(page,cand,q){var html=page||"",re=/\/episode\/[^"'\s<>\\)]+/gi,m,seen={},rows=[],host="";try{host=new URL(c.base).hostname}catch(_e){}while((m=re.exec(html))!==null){var raw=s(m[0]).replace(/[.,;]+$/,""),u;try{u=new URL(raw,c.base)}catch(_e){continue}if(host&&u.hostname!==host)continue;var em=/\/episode\/([^/]+?)-(\d{1,3})x(\d{1,3})(?:-[a-z0-9]+)?\/?$/i.exec(u.pathname);if(!em||Number(em[2])!==q.season||Number(em[3])!==q.episode)continue;var full=c.base+u.pathname;if(!seen[full]){seen[full]=1;rows.push(full)}}if(rows.length)return rows[0];return c.base+"/episode/"+cand.slug+"-"+q.season+"x"+q.episode+"/"}
async function tvStreams(q,md,cand){var page=await getText(cand.url,c.base+"/");if(!page)return[];var epUrl=await episodeUrl(page,cand,q);if(!epUrl)return[];var epPage=await getText(epUrl,cand.url);if(!epPage)return[];var cfg=cfpConfig(epPage),params=cfg&&cfg.params;if(!params||String(params.tmdb)!==String(q.tmdbId)||s(params.type).toLowerCase()!=="tv"||Number(params.season)!==q.season||Number(params.episode)!==q.episode)return[];var d=await apiResolve(params,epUrl);if(!d)return[];var streams=await streamsFor(d,q,epUrl);if(!streams.length)return[];var title=decodeEntities(cand.title||md.title);if(title)attachTvIdentity(streams,q,title);return streams}
async function resolve(args){var q=request(args);if(!q)return null;var md=await metadata(q);if(!md)return[];var als=aliases(md);if(!als.length)return[];var cands=await searchCandidates(als,q);for(var i=0;i<cands.length&&i<3;i++){var cand=cands[i],streams=q.semantic==="movie"?await movieStreams(q,md,cand):await tvStreams(q,md,cand);if(streams.length)return streams.slice(0,c.maxStreams)}return[]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"coflix",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "base": "https://coflix.red",
        "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36",
        "maxStreams": 40,
    }
    cfg.update(dict(options or {}))
    cfg["base"] = str(cfg.get("base") or "").rstrip("/")
    cfg["maxStreams"] = max(1, min(40, int(cfg.get("maxStreams") or 40)))
    js = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(cfg, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(text, MANAGED_FIX_ID, js.lstrip(), data={
        "runtimeFamily": "coflix-wordpress-rest-cfp-player-v2",
        "identity": "source-catalogue-movie-or-coordinate-tv",
        "semanticLanes": ["movie", "tv", "anime"],
        "animeTransport": "tv",
        "runtimeResolverRegistration": True,
        "legacyExecutableSeed": False,
        "upstreamJsExecuted": False,
    })


if __name__ == "__main__":
    raise SystemExit("patch module only")
