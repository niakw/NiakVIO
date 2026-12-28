#!/usr/bin/env python3
"""Conservative cross-client identity guard and shared catalogue identity policy.

CORE.STREAM_IDENTITY.V1 is the single owner of identity acceptance semantics for
TV, Mobile and Desktop. ProviderBase catalogue selection delegates to the policy
exported by this Lego; providers must not reimplement year/type/title rejection.

Final stream rows remain conservative: generic/opaque rows survive and only
explicit contradictory identity evidence is rejected. For episodic requests,
identity is title/type + season/episode. Release year is deliberately ignored for
tv/series/anime and is considered only for movies.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from provider_patch_blocks import has_managed_fix, replace_managed_fix

MARKER = "NUVIO_GLOBAL_STREAM_IDENTITY_V1"
MANAGED_FIX_ID = "CORE.STREAM_IDENTITY.V1"


def _strip_existing(text: str) -> str:
    start = text.find(f"/* {MARKER}:")
    if start < 0:
        return text
    call = text.find('})(typeof globalThis!=="undefined"?globalThis:this,', start)
    end = text.find(");", call) if call >= 0 else -1
    if call < 0 or end < 0:
        raise ValueError("unterminated global stream identity wrapper")
    return (text[:start] + text[end + 2 :]).rstrip()


def apply(text: str, options: dict[str, Any] | None = None, **kwargs: Any) -> str:
    context = kwargs.get("context") if isinstance(kwargs.get("context"), dict) else {}
    cfg = dict(options or {})
    payload = {
        "providerId": str(context.get("provider_id") or "").strip().casefold(),
        "tmdbRuntimeKeyRequired": True,
        "tmdbTimeoutMs": max(350, min(int(cfg.get("tmdb_timeout_ms", 1200)), 2500)),
        "implementationRevision": "cross-client-player-page-identity-v20-url-path-consistency-v21-all-coordinates",
        "catalogueYearPolicy": "movie-only",
        "playerPageIdentity": True,
        "playerIdentityProbeLimit": 2,
        "playerIdentityTimeoutMs": 2500,
    }
    serialized = json.dumps(payload, separators=(",", ":"))
    marker = f"{MARKER}:{hashlib.sha256(serialized.encode()).hexdigest()[:12]}"
    if not has_managed_fix(text, MANAGED_FIX_ID):
        text = _strip_existing(text)

    js = r'''
/* MARKER_PLACEHOLDER */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).replace(/\\\//g,"/").trim()}
function norm(v){try{return s(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim()}catch(_e){return s(v).toLowerCase()}}
function uniq(values){var out=[],seen={};(values||[]).forEach(function(v){var x=s(v),k=norm(x);if(x&&k&&!seen[k]){seen[k]=1;out.push(x)}});return out}
function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
function req(a){var f=a[0],q=f&&typeof f==="object"&&!Array.isArray(f)?Object.assign({},f):{tmdbId:f,mediaType:a[1],season:a[2],episode:a[3]};var raw=s(q.tmdbId||q.tmdb_id||q.id||f).replace(/^tmdb:/i,"");q.tmdbId=(raw.match(/^\d+/)||[])[0]||"";q.imdbId=s(q.imdbId||q.imdb_id||"").toLowerCase();q.mediaType=s(q.mediaType||q.type||a[1]||"movie").toLowerCase();q.title=s(q.title||q.name||q.label);q.year=Number(q.year||0)||0;q.hasSeason=(q.season!==undefined&&q.season!==null&&s(q.season)!=="")||(a.length>2&&a[2]!==undefined&&a[2]!==null&&s(a[2])!=="");q.season=Number(q.season!==undefined?q.season:(a[2]||0))||0;q.episode=Number(q.episode||a[3]||0)||0;return q}
function episodic(q){return q.mediaType==="tv"||q.mediaType==="series"||q.mediaType==="anime"}
function providerMedia(v){var x=s(v).toLowerCase();return x==="movie"?"movie":((x==="tv"||x==="series"||x==="show"||x==="anime")?"tv":"")}
function catalogueScore(e){
  e=e&&typeof e==="object"?e:{};
  var title=norm(e.title),expected=uniq(e.expectedTitles||[]).map(norm).filter(Boolean),actualMedia=providerMedia(e.actualMedia),expectedMedia=providerMedia(e.expectedMedia),providerId=s(e.providerId),strict=e.strictIdentity===true;
  var movie=expectedMedia==="movie",year=s(e.year).slice(0,4),expectedYear=s(e.expectedYear).slice(0,4);
  if(actualMedia&&expectedMedia&&actualMedia!==expectedMedia)return-1;
  if(e.requireProviderTypeEvidence===true&&(!actualMedia||!expectedMedia))return-1;
  if(strict){
    if(!providerId||!title||!expected.length||expected.indexOf(title)<0)return-1;
    if(movie&&expectedYear){
      if(!/^\d{4}$/.test(year))return-1;
      if(Math.abs(Number(year)-Number(expectedYear))>1)return-1;
    }
    return 120+(movie&&year===expectedYear?20:0);
  }
  if(movie&&year&&expectedYear&&year!==expectedYear)return-1;
  var score=0,primary=expected[0]||"";
  if(title&&expected.indexOf(title)>=0)score+=200;
  else if(title&&primary&&(title.indexOf(primary)>=0||primary.indexOf(title)>=0))score+=90;
  if(title&&primary){primary.split(" ").filter(function(v){return v.length>=3}).forEach(function(token){if(title.indexOf(token)>=0)score+=10})}
  if(movie&&year&&expectedYear&&year===expectedYear)score+=40;
  if(actualMedia&&expectedMedia&&actualMedia===expectedMedia)score+=60;
  if(providerId)score+=15;
  return score;
}
function htmlIdentityOk(e){
  e=e&&typeof e==="object"?e:{};
  if(e.strictIdentity!==true)return true;
  var visible=norm(e.visibleText),expected=uniq(e.expectedTitles||[]).map(norm).filter(Boolean),media=providerMedia(e.mediaType);
  if(!visible||!expected.length||!expected.some(function(title){return visible.indexOf(title)>=0}))return false;
  if(media==="movie"){
    var expectedYear=s(e.expectedYear).slice(0,4),html=s(e.html),years=html.match(/\b(?:19|20)\d{2}\b/g)||[];
    if(expectedYear&&/^\d{4}$/.test(expectedYear)&&years.length&&years.indexOf(expectedYear)<0)return false;
  }
  return true;
}
try{if(g)g.__nuvioIdentityPolicyV1=Object.freeze({catalogueScore:catalogueScore,htmlIdentityOk:htmlIdentityOk,yearPolicy:"movie-only"})}catch(_e){}
function kind(q){return episodic(q)?"tv":"movie"}
function nativeFetchBridge(){try{return !!(g&&typeof g.__native_fetch==="function")}catch(_e){return false}}
function runtimeTmdbKey(){try{return s(g&&g.TMDB_API_KEY)}catch(_e){return""}}
function runtimeTmdbAllowed(){return !!runtimeTmdbKey()}
async function cachedTmdb(q){try{var cache=g&&g.__nuvioTmdbMetadataCacheV1,key=kind(q)+":"+s(q.tmdbId);if(cache&&Object.prototype.hasOwnProperty.call(cache,key)){var value=await cache[key];if(value&&value.state==="ok"&&value.metadata)return value.metadata}}catch(_e){}return null}
function signal(ms){try{if(typeof AbortSignal!=="undefined"&&typeof AbortSignal.timeout==="function")return AbortSignal.timeout(Number(ms||c.tmdbTimeoutMs)||c.tmdbTimeoutMs)}catch(_e){}return null}
async function jsonFetch(url){if(!g||typeof g.fetch!=="function"||!runtimeTmdbAllowed())return null;var nb=nativeFetchBridge(),sig=nb?null:signal(c.tmdbTimeoutMs);if(!nb&&!sig)return null;var init={headers:{Accept:"application/json"}};if(sig)init.signal=sig;try{var r=await g.fetch(url,init);if(!r||!r.ok)return null;return await r.json()}catch(_e){return null}}
/* NUVIO_IDENTITY_SHARED_TMDB_CAPABILITY_V1 */
async function tmdb(q){var titles=uniq([q.title]),episodeTitles=[],year=q.year,imdb=q.imdbId,key=runtimeTmdbKey();if(!/^\d+$/.test(q.tmdbId||""))return{titles:titles,episodeTitles:episodeTitles,year:year,imdbId:imdb};var k=kind(q),base="https://api.themoviedb.org/3/"+k+"/"+encodeURIComponent(q.tmdbId),d=await cachedTmdb(q),shared=false;if(!d){try{var getter=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){shared=true;var result=await getter({tmdbId:q.tmdbId,mediaType:k,tmdbNamespace:k,season:q.season,episode:q.episode});if(result&&result.state==="ok"&&result.metadata)d=result.metadata}}catch(_e){}}if(!d&&!shared&&key)d=await jsonFetch(base+"?api_key="+encodeURIComponent(key)+"&language=fr-FR&append_to_response=external_ids");if(d){var date=s(d.release_date||d.first_air_date);titles=uniq(titles.concat([d.title,d.name,d.original_title,d.original_name]));var cachedEpisodeTitle=s(d.expectedEpisodeTitle||d.episodeTitle||d.episode_title);if(cachedEpisodeTitle)episodeTitles=uniq(episodeTitles.concat([cachedEpisodeTitle]));year=year||Number((date.match(/(?:19|20)\d{2}/)||[])[0]||0)||0;imdb=imdb||s(d.external_ids&&d.external_ids.imdb_id).toLowerCase()}return{titles:titles,episodeTitles:episodeTitles,year:year,imdbId:imdb}}
async function episodeJson(q,language){if(!episodic(q)||!q.hasSeason||q.season<0||q.episode<=0||!/^\d+$/.test(q.tmdbId||""))return null;var cache=null,cacheKey="episode:tv:"+q.tmdbId+":"+q.season+":"+q.episode+":"+language;try{cache=g&&g.__nuvioTmdbMetadataCacheV1;if(cache&&Object.prototype.hasOwnProperty.call(cache,cacheKey))return await cache[cacheKey]}catch(_e){}var key=runtimeTmdbKey();if(!key)return null;var url="https://api.themoviedb.org/3/tv/"+encodeURIComponent(q.tmdbId)+"/season/"+encodeURIComponent(q.season)+"/episode/"+encodeURIComponent(q.episode)+"?api_key="+encodeURIComponent(key)+"&language="+encodeURIComponent(language),pending=jsonFetch(url);try{if(cache)cache[cacheKey]=pending}catch(_e){}var value=await pending;try{if(cache){if(value)cache[cacheKey]=value;else delete cache[cacheKey]}}catch(_e){}return value}
async function ensureEpisodeTitles(q,m){if(!episodic(q)||!q.hasSeason||q.season<0||q.episode<=0||m.__episodeTitlesLoaded)return m;m.__episodeTitlesLoaded=true;var eps=await Promise.all([episodeJson(q,"fr-FR"),episodeJson(q,"en-US")]);eps.forEach(function(ep){if(ep)m.episodeTitles=uniq((m.episodeTitles||[]).concat([ep.name,ep.original_name]))});return m}
function episodeMarkers(v){
  var text=s(v).slice(0,16384),out=[],patterns=[
    /(?:^|[^a-z0-9])s(?:eason|aison)?\s*0*(\d{1,3})\s*[-_. /]*e(?:p(?:isode)?)?\s*0*(\d{1,4})(?=[^a-z0-9]|$)/gi,
    /(?:^|[^a-z0-9])(?:season|saison)\s*0*(\d{1,3})[^\d]{0,12}(?:episode|ep)\s*0*(\d{1,4})(?=[^a-z0-9]|$)/gi,
    /(?:^|[^a-z0-9])0*(\d{1,2})\s*x\s*0*(\d{1,4})(?=[^a-z0-9]|$)/gi
  ];
  for(var i=0;i<patterns.length;i++){var m;while((m=patterns[i].exec(text))!==null&&out.length<128)out.push(m)}
  return out;
}
function episode(v){return episodeMarkers(v)[0]||null}
function episodeCoordinateContradicts(v,q){
  if(!episodic(q)||q.episode<=0)return false;
  return episodeMarkers(v).some(function(m){return(q.hasSeason&&Number(m[1])!==q.season)||Number(m[2])!==q.episode});
}
function explicitQueryEpisodeContradicts(params,q){
  if(!params||!episodic(q)||q.episode<=0)return false;
  var pairs=[{keys:["season","season_number"],expected:q.season,required:q.hasSeason},{keys:["episode","episode_number"],expected:q.episode,required:true}];
  for(var i=0;i<pairs.length;i++){var p=pairs[i];if(!p.required)continue;for(var j=0;j<p.keys.length;j++){var values=typeof params.getAll==="function"?params.getAll(p.keys[j]):[params.get(p.keys[j])];if(values.some(function(v){return v!=null&&/^\d{1,4}$/.test(s(v))&&Number(v)!==p.expected}))return true}}
  return false;
}
function explicitObjectEpisodeContradicts(row,q){
  if(!row||!episodic(q)||q.episode<=0)return false;
  var pairs=[{keys:["season","seasonNumber","season_number","niakvioIdentitySeason"],expected:q.season,required:q.hasSeason},{keys:["episode","episodeNumber","episode_number","niakvioIdentityEpisode"],expected:q.episode,required:true}];
  return pairs.some(function(p){return p.required&&p.keys.some(function(k){var n=observedEpisodeNumber(row,[k]);return n!==null&&n!==p.expected})});
}
function observedEpisodeNumber(obj,keys){if(!obj||typeof obj!=="object")return null;for(var i=0;i<keys.length;i++){var v=obj[keys[i]];if(v==null||!/^\d{1,4}$/.test(s(v)))continue;var n=Number(v);if(Number.isInteger(n))return n}return null}
function structuredEpisodeMismatch(row,q){if(!episodic(q)||q.episode<=0||!row||typeof row!=="object")return false;if(explicitObjectEpisodeContradicts(row,q))return true;var sources=identitySources(row);for(var i=0;i<sources.length;i++){try{var u=new URL(sources[i]),path=u.pathname;try{path=decodeURIComponent(path)}catch(_e){}if(episodeCoordinateContradicts(path,q)||explicitQueryEpisodeContradicts(u.searchParams,q))return true}catch(_e){}}return false}
function standaloneEpisode(v){return/(?:^|[^a-z0-9])(?:episode|ep)[\s._#:-]*0*(\d{1,4})(?:\D|$)/i.exec(s(v))}
function explicitIds(row){var out={tmdbId:"",imdbId:""};var tv=s(row&&(row.tmdbId||row.tmdb_id||row.tmdb||row.niakvioIdentityTmdbId)).replace(/^tmdb:/i,"").split(":")[0];if(/^\d+$/.test(tv))out.tmdbId=tv;var iv=s(row&&(row.imdbId||row.imdb_id||row.imdb||row.niakvioIdentityImdbId)).toLowerCase();if(/^tt\d+$/.test(iv))out.imdbId=iv;try{var u=new URL(s(row&&row.url)),qp=u.searchParams,t=s(qp.get("tmdbId")||qp.get("tmdb")||"");if(!out.tmdbId&&/^\d+$/.test(t))out.tmdbId=t;var i=s(qp.get("imdbId")||qp.get("imdb")||"").toLowerCase();if(!out.imdbId&&/^tt\d+$/.test(i))out.imdbId=i}catch(_e){}return out}
function tokens(v){var noise={the:1,a:1,an:1,le:1,la:1,les:1,un:1,une:1,de:1,des:1,du:1,and:1,et:1,film:1,movie:1,episode:1,season:1,saison:1,stream:1,streaming:1,source:1,server:1,serveur:1,player:1,video:1,watch:1,play:1,direct:1,download:1,quality:1,unknown:1,inconnu:1,inconnue:1,fallback:1};var tech={vcloud:1,hubcloud:1,file:1,web:1,dl:1,webrip:1,webdl:1,bluray:1,remux:1,hdr:1,dv:1,dolby:1,atmos:1,aac:1,ac3:1,eac3:1,ddp:1,x264:1,x265:1,h264:1,h265:1,hevc:1,av1:1,multi:1,vf:1,vff:1,vfq:1,vostfr:1,vo:1,french:1,english:1,truefrench:1,hd:1,uhd:1,fhd:1,sd:1};var provider=norm(c.providerId).split(" ");return norm(v).split(" ").filter(function(x){return x.length>1&&!noise[x]&&!tech[x]&&provider.indexOf(x)<0&&!/^\d{4}$/.test(x)&&!/^\d{3,4}p$/.test(x)&&!/^s\d+e\d+$/.test(x)})}
function expectedTokens(m){var map={};uniq((m.titles||[]).concat(m.episodeTitles||[])).forEach(function(t){tokens(t).forEach(function(x){map[x]=1})});return map}
function overlapsExpected(text,expected){var w=tokens(text);for(var i=0;i<w.length;i++)if(expected[w[i]])return true;return false}
function pathText(v){return s(v).replace(/%(20|2d|2e|5f)/ig,function(_m,code){code=String(code).toLowerCase();return code==="2d"?"-":code==="2e"?".":code==="5f"?"_":" "})}
function provenanceText(raw){try{var u=new URL(s(raw)),parts=u.pathname.split("/").filter(Boolean).map(pathText),markers={film:1,movie:1,films:1,movies:1,serie:1,series:1,show:1,shows:1,anime:1,title:1,titles:1};for(var i=0;i<parts.length-1;i++){if(!markers[norm(parts[i])])continue;var value=s(parts[i+1]).replace(/\.(?:html?|php)$/i,"").replace(/[-_. ]+(?:vf|vff|vfq|vostfr|truefrench|french)$/i,"").replace(/[-_. ]+(?:s(?:eason|aison)?[-_. ]*\d+[-_. ]*e(?:p(?:isode)?)?[-_. ]*\d+|\d+x\d+)$/i,"");if(tokens(value).length)return value}return""}catch(_e){return""}}
function hostWords(row){var out={};function add(raw){try{new URL(s(raw)).hostname.toLowerCase().split(/[^a-z0-9]+/).forEach(function(part){if(part.length>=3&&part!=="www")out[part]=1})}catch(_e){}}add(row&&row.url);identitySources(row).forEach(add);return out}
function withoutHosts(text,row){var h=hostWords(row);if(!Object.keys(h).length)return s(text);return s(text).split(/\s+/).filter(function(part){return !h[norm(part)]}).join(" ")}
function explicitCandidates(row){var out=[],title=withoutHosts(row&&row.title,row);if(title)out.push({text:title,kind:"title"});var filename=s(row&&row.filename);if(filename)out.push({text:filename,kind:"filename"});try{var base=pathText(new URL(s(row&&row.url)).pathname.split("/").filter(Boolean).pop()||"").replace(/\.(?:m3u8|mpd|mp4|mkv|webm|m4v|ts)$/i,"");if(base)out.push({text:base,kind:"url"})}catch(_e){}var name=withoutHosts(row&&row.name,row);if(name&&norm(name)!==norm(c.providerId))out.push({text:name,kind:"name"});var headers=row&&row.headers&&typeof row.headers==="object"?row.headers:{},sources=[row&&row.pageUrl,row&&row.sourceUrl,row&&row.referrer,row&&row.referer,row&&row.playerUrl,row&&row.embedUrl];Object.keys(headers).forEach(function(k){if(String(k).toLowerCase()==="referer")sources.push(headers[k])});for(var i=0;i<sources.length;i++){var p=provenanceText(sources[i]);if(p)out.push({text:p,kind:"provenance"})}return out}
function contentLike(candidate,q){var w=tokens(candidate.text),se=episode(candidate.text),years=norm(candidate.text).match(/\b(?:19|20)\d{2}\b/g)||[];if(se)return true;if(!episodic(q)&&years.length&&w.length>=1)return true;if((candidate.kind==="title"||candidate.kind==="filename"||candidate.kind==="provenance"||candidate.kind==="player-page")&&w.length>=2)return true;return false}
function identitySources(row){var out=[],seen={},headers=row&&row.headers&&typeof row.headers==="object"?row.headers:{},values=[row&&row.playerUrl,row&&row.embedUrl,row&&row.referrer,row&&row.referer,row&&row.pageUrl,row&&row.sourceUrl];Object.keys(headers).forEach(function(k){if(String(k).toLowerCase()==="referer")values.unshift(headers[k])});for(var i=0;i<values.length;i++){var u=s(values[i]);if(!/^https?:\/\//i.test(u)||seen[u])continue;seen[u]=1;out.push(u)}return out}
function playerLikeUrl(raw){try{var u=new URL(s(raw)),p=u.pathname.toLowerCase();return /\/(?:embed(?:[-./]|$)|player(?:[-./]|$)|watch(?:[-./]|$)|e\/|f\/|video\.php(?:$|\/))/i.test(p)||/[?&](?:id|v|video|file|embed)=/i.test(u.search)}catch(_e){return false}}
function decodeHtml(v){var src=s(v),out="",tag=false,quote="";for(var i=0;i<src.length;i++){var ch=src[i];if(tag){if(quote){if(ch===quote)quote=""}else if(ch==="\\\""||ch==="'")quote=ch;else if(ch===">"){tag=false;out+=" "}continue}if(ch==="<"){tag=true;continue}out+=ch}return out.replace(/&nbsp;|&#160;/gi," ").replace(/&quot;|&#34;/gi,'"').replace(/&#39;|&apos;/gi,"'").replace(/&amp;/gi,"&").replace(/\s+/g," ").trim()}
function explicitPlayerTitle(html){var src=String(html||"").slice(0,220000),patterns=[/<meta\b[^>]*(?:property|name)=["'](?:og:title|twitter:title)["'][^>]*content=["']([^"']+)["'][^>]*>/i,/<meta\b[^>]*content=["']([^"']+)["'][^>]*(?:property|name)=["'](?:og:title|twitter:title)["'][^>]*>/i,/<title\b[^>]*>([\s\S]{1,500}?)<\/title>/i,/<h1\b[^>]*>([\s\S]{1,500}?)<\/h1>/i];for(var i=0;i<patterns.length;i++){var m=patterns[i].exec(src),v=m&&decodeHtml(m[1]);if(v&&tokens(v).length)return v}return""}
async function playerPageTitle(row,state){if(!c.playerPageIdentity||!g||typeof g.fetch!=="function")return"";state=state||{playerProbes:0,playerCache:{}};var sources=identitySources(row);for(var i=0;i<sources.length;i++){var u=sources[i];if(provenanceText(u)||!playerLikeUrl(u))continue;if(Object.prototype.hasOwnProperty.call(state.playerCache,u))return state.playerCache[u]||"";if(state.playerProbes>=Number(c.playerIdentityProbeLimit||2))return"";state.playerProbes++;var nb=nativeFetchBridge(),sig=nb?null:signal(c.playerIdentityTimeoutMs),init={headers:{Accept:"text/html,application/xhtml+xml;q=0.9,*/*;q=0.2"}};if(sig)init.signal=sig;try{var r=await g.fetch(u,init);if(!r||!r.ok||typeof r.text!=="function"){state.playerCache[u]="";continue}var ct=s(r.headers&&r.headers.get&&r.headers.get("content-type")).toLowerCase();if(ct&&!/html|text\//i.test(ct)){state.playerCache[u]="";continue}var title=explicitPlayerTitle(await r.text());state.playerCache[u]=title;return title}catch(_e){state.playerCache[u]=""}}return""}
function queryTitle(text){return tokens(text).join(" ").trim()}
function strongNameMatch(query,result){var a=tokens(query),names=uniq([result&&result.name,result&&result.original_name,result&&result.title,result&&result.original_title]);if(!a.length)return false;for(var n=0;n<names.length;n++){var b=tokens(names[n]);if(!b.length)continue;if(a.length===1&&b.length===1&&a[0]===b[0])return true;var hit=0;a.forEach(function(x){if(b.indexOf(x)>=0)hit++});var ratio=hit/Math.max(a.length,b.length);if(a.length>=2&&ratio>=0.67)return true}return false}
async function confirmOtherTitle(candidate,q){var key=runtimeTmdbKey();if(!key||!/^\d+$/.test(q.tmdbId||""))return false;var query=queryTitle(candidate.text),qt=tokens(query),singleExplicit=(candidate.kind==="player-page"||candidate.kind==="provenance")&&qt.length===1&&qt[0].length>=4;if(qt.length<2&&!singleExplicit)return false;var endpoint=episodic(q)?"tv":"movie",d=await jsonFetch("https://api.themoviedb.org/3/search/"+endpoint+"?api_key="+encodeURIComponent(key)+"&language=fr-FR&query="+encodeURIComponent(query)+"&include_adult=false");if(!d||!Array.isArray(d.results))return false;for(var i=0;i<Math.min(5,d.results.length);i++){var row=d.results[i];if(!strongNameMatch(query,row))continue;var id=s(row&&row.id);if(id===q.tmdbId)return false;return /^\d+$/.test(id)&&id!==q.tmdbId}return false}
async function candidateContradicts(candidate,q,m,expected){var text=candidate.text,se=episode(text),solo=standaloneEpisode(text);if(episodeCoordinateContradicts(text,q))return true;if(episodic(q)&&q.episode>0&&!se&&solo&&Number(solo[1])!==q.episode)return true;if(q.mediaType==="movie"&&se)return true;if(se&&episodic(q)){var ss=Number(se[1])||0,ee=Number(se[2])||0;if((q.hasSeason&&ss!==q.season)||(q.episode&&ee&&ee!==q.episode))return true;if(overlapsExpected(text,expected))return false;m=await ensureEpisodeTitles(q,m);expected=expectedTokens(m);if(overlapsExpected(text,expected))return false;return await confirmOtherTitle(candidate,q)}var years=norm(text).match(/\b(?:19|20)\d{2}\b/g)||[];if(!episodic(q)&&m.year&&years.length&&!years.some(function(y){return Math.abs(Number(y)-Number(m.year))<=1}))return true;if(overlapsExpected(text,expected))return false;var w=tokens(text),explicit=(candidate.kind==="title"||candidate.kind==="filename"||candidate.kind==="provenance"||candidate.kind==="player-page");if(!contentLike(candidate,q)){if(!explicit||!w.length)return false;if(episodic(q)&&q.hasSeason&&q.season>=0&&q.episode>0){m=await ensureEpisodeTitles(q,m);expected=expectedTokens(m);if(overlapsExpected(text,expected))return false}if(w.length===1&&w[0].length>=4){if(await confirmOtherTitle(candidate,q))return true;if(candidate.kind==="title"&&Object.keys(expected).length)return true}return false}if(candidate.kind==="player-page"&&w.length>=1)return await confirmOtherTitle(candidate,q);if(w.length<2)return false;if(explicit&&w.length>=3)return await confirmOtherTitle(candidate,q);return false}
function trustedSpecialRoute(row,q){
  if(!row||typeof row!=="object")return false;
  if(s(row.niakvioIdentityAuthority)!=="tmdb-direct-route-v1")return false;
  if(s(row.niakvioIdentityTmdbId)!==s(q.tmdbId))return false;
  var mt=s(row.niakvioIdentityMediaType).toLowerCase();if(mt==="series")mt="tv";if(mt&&mt!=="tv"&&mt!=="anime")return false;
  if(row.niakvioIdentitySeason==null||row.niakvioIdentityEpisode==null)return false;
  return Number(row.niakvioIdentitySeason)===0&&Number(row.niakvioIdentityEpisode)===Number(q.episode);
}
function exactSpecialEpisodeEvidence(row,q){
  // A provider can manufacture the *display title* "S00E01" from the caller
  // while returning an opaque S03 player. Display labels are NOT independent
  // episode identity evidence, so never promote title/name-only markers.
  if(!episodic(q)||!q.hasSeason||q.season!==0||q.episode<=0)return true;
  if(!row||typeof row!=="object")return false;
  if(trustedSpecialRoute(row,q))return true;
  // An actual source/file URL can carry an explicit episode path or query
  // coordinate. An opaque URL cannot establish S00 identity.
  var sources=identitySources(row).concat([s(row.url)]);
  if(typeof row.filename==="string")sources.push(s(row.filename));
  for(var i=0;i<sources.length;i++){
    try{
      var source=sources[i],url=new URL(source),path=url.pathname;
      var marker=episode(path);
      if(marker&&Number(marker[1])===0&&Number(marker[2])===q.episode)return true;
      var p=url.searchParams;
      var us=observedEpisodeNumber({season:p.get("season"),season_number:p.get("season_number"),seasonId:p.get("seasonId"),seasonNumber:p.get("seasonNumber")},["season","season_number","seasonId","seasonNumber"]);
      var ue=observedEpisodeNumber({episode:p.get("episode"),episode_number:p.get("episode_number"),episodeId:p.get("episodeId"),episodeNumber:p.get("episodeNumber")},["episode","episode_number","episodeId","episodeNumber"]);
      if(us===0&&ue===q.episode)return true;
    }catch(_e){
      // Filename is not always a URL, but an explicit source filename may
      // provide a coordinate. Generic result titles never reach this branch.
      if(i===sources.length-1&&typeof row.filename==="string"){
        var fileMarker=episode(sources[i]);
        if(fileMarker&&Number(fileMarker[1])===0&&Number(fileMarker[2])===q.episode)return true;
      }
    }
  }
  // Provider-declared season/episode fields (including niakvioIdentitySeason)
  // can be copied from the caller. They are NOT independent source proof.
  // Accept a special only when the provider exposes a real source episode
  // title that names the requested TMDB episode (never the series title).
  var expectedLists=Array.isArray(q.__niakvioExpectedEpisodeTokens)?q.__niakvioExpectedEpisodeTokens:[];
  if(!expectedLists.length)return false;
  var fields=["sourceEpisodeTitle","episodeTitle","sourceTitle","sourceName","sourceLabel","player"];
  for(var fi=0;fi<fields.length;fi++){
    var text=withoutHosts(s(row[fields[fi]]),row);if(!text)continue;
    var words=tokens(text);if(!words.length)continue;
    for(var wi=0;wi<expectedLists.length;wi++){
      var wanted=expectedLists[wi];if(!wanted.length)continue;
      var all=true;for(var wj=0;wj<wanted.length;wj++)if(words.indexOf(wanted[wj])<0){all=false;break}
      if(all)return true;
    }
  }
  return false;
}

function subtitleContradictsEpisode(sub,q,m){
  if(!episodic(q)||q.episode<=0||sub==null)return false;
  var fields=[];
  if(typeof sub==="string")fields.push(sub);
  else if(typeof sub==="object"){
    if(structuredEpisodeMismatch(sub,q))return true;
    var ids=explicitIds(sub);
    if(ids.tmdbId&&q.tmdbId&&ids.tmdbId!==q.tmdbId)return true;
    if(ids.imdbId&&(q.imdbId||m.imdbId)&&ids.imdbId!==(q.imdbId||m.imdbId))return true;
    ["filename","title","name","sourceUrl","pageUrl","playerUrl","url"].forEach(function(k){
      var value=sub[k];
      if(k==="url"&&value&&typeof value==="object")value=value.url;
      if(typeof value==="string")fields.push(value);
    });
  }
  for(var i=0;i<fields.length;i++){
    var marker=episode(fields[i]);
    if(episodeCoordinateContradicts(fields[i],q))return true;
    var solo=standaloneEpisode(fields[i]);
    if(!marker&&solo&&Number(solo[1])!==q.episode)return true;
  }
  return false;
}
function keepEpisodeBoundSubtitles(row,q,m){
  // A stream accepted for one episode must not ship explicitly contradictory
  // detached captions. Preserve unknown/opaque captions associated with this
  // stream: only proven contradictions are removed (no fabricated exactness).
  if(!episodic(q)||q.episode<=0||!row||typeof row!=="object")return row;
  var out=row;
  ["subtitles","extCaptions","captions"].forEach(function(key){
    var source=row[key];
    if(!Array.isArray(source)||!source.length)return;
    var kept=source.filter(function(sub){
      if(subtitleContradictsEpisode(sub,q,m))return false;
      // Season-zero specials require positive source-coordinate evidence for
      // detachable subtitles too; an opaque caption URL might belong to S03.
      if(q.hasSeason&&q.season===0&&!exactSpecialEpisodeEvidence(sub,q))return false;
      return true;
    });
    if(kept.length!==source.length){
      if(out===row)out=Object.assign({},row);
      out[key]=kept;
    }
  });
  return out;
}
function mediaUrlEpisodeContradicts(row,q){
  // A catalogue may label a row S00E01 while its terminal media URL is S03E01.
  // Explicit source path/query evidence beats provider metadata and display labels.
  if(!episodic(q)||q.episode<=0||!row||typeof row!=="object")return false;
  var sources=[row.url,row.streamUrl,row.videoUrl,row.fileUrl,row.sourceUrl,row.playerUrl,row.embedUrl,row.pageUrl];
  for(var i=0;i<sources.length;i++){
    var raw=s(sources[i]);if(!raw)continue;
    var url;
    try{url=new URL(raw)}catch(_e){continue}
    if(!/^https?:$/i.test(url.protocol))continue;
    var path=url.pathname||"";
    try{path=decodeURIComponent(path)}catch(_e){}
    if(episodeCoordinateContradicts(path,q)||explicitQueryEpisodeContradicts(url.searchParams,q))return true;
  }
  return false;
}
async function mismatch(row,q,m,state){if(episodic(q)&&q.hasSeason&&q.season===0&&q.episode>0){await ensureEpisodeTitles(q,m);var showWords={},epTokens=[];(m.titles||[]).forEach(function(t){tokens(t).forEach(function(x){showWords[x]=1})});(m.episodeTitles||[]).forEach(function(t){var w=tokens(t).filter(function(x){return !showWords[x]});if(w.length)epTokens.push(w)});try{q.__niakvioExpectedEpisodeTokens=epTokens}catch(_e){}}if(!exactSpecialEpisodeEvidence(row,q))return true;if(structuredEpisodeMismatch(row,q))return true;if(mediaUrlEpisodeContradicts(row,q))return true;if([row.sourceTitle,row.sourceDescription,row.sourceLabel,row.sourceName].some(function(v){return episodeCoordinateContradicts(v,q)}))return true;var ids=explicitIds(row);if(ids.tmdbId&&q.tmdbId&&ids.tmdbId!==q.tmdbId)return true;if(ids.imdbId&&(q.imdbId||m.imdbId)&&ids.imdbId!==(q.imdbId||m.imdbId))return true;var idType=s(row&&row.niakvioIdentityMediaType).toLowerCase(),qType=s(q.mediaType).toLowerCase();if(idType==="series"||idType==="anime")idType="tv";if(qType==="series"||qType==="anime")qType="tv";if(idType&&qType&&idType!==qType)return true;var sourceYear=Number(row&&row.niakvioIdentitySourceYear||0);if(q.mediaType==="movie"&&sourceYear>0&&Number(m.year||0)>0&&Math.abs(sourceYear-Number(m.year))>1)return true;var sourceTitle=s(row&&row.niakvioIdentitySourceTitle);if(sourceTitle){var idCand={text:sourceTitle,kind:"title"};var expected2=expectedTokens(m);if(await candidateContradicts(idCand,q,m,expected2))return true}var expected=expectedTokens(m),cands=explicitCandidates(row);for(var i=0;i<cands.length;i++)if(await candidateContradicts(cands[i],q,m,expected))return true;var pt=await playerPageTitle(row,state);if(pt&&await candidateContradicts({text:pt,kind:"player-page"},q,m,expected))return true;return false}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalStreamIdentityV1)return false;var native=o[k];var wrap=async function(){var q=req(arguments),v=await native.apply(this,arguments),x=slot(v);if(!x||!x.list.length)return v;var m=await tmdb(q),kept=[],state={playerProbes:0,playerCache:{}};for(var i=0;i<x.list.length;i++)if(!(await mismatch(x.list[i],q,m,state)))kept.push(keepEpisodeBoundSubtitles(x.list[i],q,m));return rebuild(v,x,kept)};wrap.__nuvioGlobalStreamIdentityV1=true;o[k]=wrap;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports){ok=install(module.exports,"getStreams")||install(module.exports,"streams")}}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''.replace("MARKER_PLACEHOLDER", marker).replace("CONFIG_PLACEHOLDER", serialized)
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js,
        data=payload,
    )
