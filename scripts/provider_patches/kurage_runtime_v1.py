#!/usr/bin/env python3
"""NiakVIO-owned Kurage AniList/tRPC runtime.

Clean-room adapter from the observed public request contract:
Core metadata -> season-aware AniList identity -> Kurage tRPC catalogue+sub+dub
source batch -> source rows. The upstream obfuscated bundle is never embedded or
executed. Core owns timeout, cancellation, terminal HTTP/media validation and
final output.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.KURAGE.RUNTIME.V1"
MARKER = "NIAKVIO_KURAGE_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_KURAGE_RUNTIME_V1 */
/* NIAKVIO_KURAGE_SOURCE_COORDINATE_V2 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function txt(v){return String(v==null?"":v).trim()}
function uniq(v){return Array.from(new Set((v||[]).filter(Boolean)))}
function req(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}var raw=txt((obj&&(obj.canonicalMediaType||obj.semanticType||obj.mediaType||obj.type))||args[1]||ctx.canonicalMediaType||ctx.mediaType||"anime").toLowerCase();if(raw==="series")raw="tv";if(raw!=="tv"&&raw!=="anime")return null;var id=txt((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"?first:"")||ctx.tmdbId);if(!/^\d+$/.test(id))return null;var sr=(obj&&obj.season)!=null?obj.season:args[2],er=(obj&&obj.episode)!=null?obj.episode:args[3];var season=sr==null||txt(sr)===""?1:Number(sr),episode=er==null||txt(er)===""?1:Number(er);if(!Number.isInteger(season)||season<0||season>99||!Number.isInteger(episode)||episode<1||episode>2000)return null;/* S00 has no independently verified AniList specials identity in this adapter; never route it to S01. */if(season===0)return null;return{type:raw,transport:"tv",tmdbId:id,season:season,episode:episode}}
function norm(v){return txt(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[’']/g,"").replace(/[^a-z0-9]+/g," ").replace(/\s+/g," ").trim()}
async function fetchJson(url,opt){var timer=null,controller=null;try{var options=opt||{};options.headers=Object.assign({"User-Agent":c.userAgent,"Accept":"application/json, text/plain, */*","Accept-Language":"en-US,en;q=0.9","Origin":c.base,"Referer":c.base+"/"},options.headers||{});if(typeof AbortController==="function"){controller=new AbortController();options.signal=controller.signal;timer=setTimeout(function(){try{controller.abort()}catch(_e){}},Number(c.timeoutMs)||16000)}var r=typeof _fetch==="function"?await _fetch(url,options):await g.fetch(url,options);if(!r||r.ok===false)return null;return await r.json()}catch(_e){return null}finally{if(timer)try{clearTimeout(timer)}catch(_e2){}}}
async function metadata(q){var show=null,episode=null;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var z=await fn({tmdbId:String(q.tmdbId),mediaType:"tv",tmdbNamespace:"tv",season:q.season,episode:q.episode});show=z&&z.metadata||null;episode=z&&z.episodeMetadata||null}}catch(_e){}if(!show){try{if(typeof _tmdb==="function")show=await _tmdb(q.tmdbId,"tv")}catch(_e){}}if(!show){try{var ctx=g&&g.__nuvioMediaContext||{};show=ctx.tmdbMetadata||ctx.fixtureMetadata||null;episode=episode||ctx.episodeMetadata||null}catch(_e){}}return{show:show,episode:episode}}
function titles(meta){var out=[];if(meta){out.push(meta.name,meta.title,meta.original_name,meta.original_title);if(Array.isArray(meta.aliases))out=out.concat(meta.aliases)}return uniq(out.map(txt).filter(Boolean)).slice(0,6)}
function metaYear(md,q){var ep=md&&md.episode,show=md&&md.show,epYear=Number(txt(ep&&(ep.air_date||ep.release_date||ep.year)).slice(0,4))||0;if(q&&Number(q.season)>1&&epYear)return epYear;return Number(txt(show&&(show.first_air_date||show.release_date||show.year)).slice(0,4))||epYear||0}
function aniNames(row){return[row&&row.title&&row.title.english,row&&row.title&&row.title.romaji,row&&row.title&&row.title.native].map(txt).filter(Boolean)}
/* Reusable family predicate: a season/part marker is NOT title identity. */
function sourceTitleMatch(value,title,season){var n=norm(value),t=norm(title);if(!n||!t)return 0;if(n===t)return 2;if(Number(season)<2||n.indexOf(t+" ")!==0)return 0;var tail=n.slice(t.length).trim(),s=Number(season);if(tail==="season "+s||tail==="part "+s||tail===s+"st season"||tail===s+"nd season"||tail===s+"rd season"||tail===s+"th season")return 1;return 0}
function seasonMarker(row){var names=aniNames(row);for(var i=0;i<names.length;i++){var value=names[i],m=/\bseason\s*(\d{1,2})\b/i.exec(value)||/\b(\d{1,2})(?:st|nd|rd|th)\s+season\b/i.exec(value)||/\bpart\s*(\d{1,2})\b/i.exec(value);if(m){var n=Number(m[1]);if(Number.isInteger(n)&&n>0&&n<50)return n}}return 0}
function sequel(row){var edges=row&&row.relations&&Array.isArray(row.relations.edges)?row.relations.edges:[];for(var i=0;i<edges.length;i++){var e=edges[i]||{},node=e.node||{};if(txt(e.relationType).toUpperCase()==="SEQUEL"&&node&&node.id)return node}return null}
var MEDIA_FIELDS="id type format title{romaji english native} startDate{year month day} endDate{year month day} episodes relations{edges{relationType node{id type format title{romaji english native} startDate{year month day} endDate{year month day} episodes}}}";
async function aniById(id){var query="query($id:Int){Media(id:$id,type:ANIME){"+MEDIA_FIELDS+"}}",data=await fetchJson(c.anilist,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({query:query,variables:{id:Number(id)}})});return data&&data.data&&data.data.Media||null}
async function advanceSeason(row,wantedSeason){var current=row,currentSeason=seasonMarker(row)||1;if(currentSeason>wantedSeason)return null;while(current&&currentSeason<wantedSeason){var next=sequel(current);if(!next&&current.id){var hydrated=await aniById(current.id);next=sequel(hydrated)}if(!next||!next.id)return null;current=next;currentSeason+=1}return currentSeason===wantedSeason?current:null}
async function anilist(title,year,season){var query="query($search:String){Page(perPage:20){media(search:$search,type:ANIME){"+MEDIA_FIELDS+"}}}",data=await fetchJson(c.anilist,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({query:query,variables:{search:title}})}),rows=data&&data.data&&data.data.Page&&data.data.Page.media;if(!Array.isArray(rows))return null;var target=norm(title),wanted=Math.max(1,Number(season)||1),best=null,bestScore=-1,bestMarker=0;for(var i=0;i<rows.length;i++){var r=rows[i]||{},names=aniNames(r),score=0,marker=seasonMarker(r),match=0;for(var j=0;j<names.length;j++)match=Math.max(match,sourceTitleMatch(names[j],target,wanted));if(!match)continue;score=match===2?300:180;if(marker===wanted)score+=600;else if(marker>0&&marker!==wanted)score-=260;var rowYear=Number(r.startDate&&r.startDate.year)||0;/* Source catalogue year cannot contradict an independently known initial/explicit season year. A base AniList S1 remains eligible for SEQUEL traversal when S2 starts later. */if(year&&rowYear&&rowYear!==year&&(wanted<=1||marker===wanted))continue;if(year&&rowYear===year)score+=wanted>1?220:80;if(score>bestScore){best=r;bestScore=score;bestMarker=marker}}if(bestScore<80||!best)return null;if(wanted<=1)return best;if(bestMarker===wanted)return best;if(!bestMarker&&year&&Number(best.startDate&&best.startDate.year)===Number(year))return best;return await advanceSeason(best,wanted)}
function trpcQuery(path,payload){var root=/^https?:/i.test(c.trpcBase)?c.trpcBase.replace(/\/$/,""):c.base+(String(c.trpcBase||"/api/trpc").charAt(0)==="/"?c.trpcBase:"/"+c.trpcBase);return root+"/"+path+"?input="+encodeURIComponent(JSON.stringify({json:payload}))}
function trpcCatalogueUrl(id){return trpcQuery("catalog.anilistInfo",{id:Number(id)})}
function trpcUrl(id,episode,language){return trpcQuery("episodes.source",{animeId:Number(id),episode:Number(episode),language:txt(language).toLowerCase()})}
function audioLang(v){var raw=txt(v),u=raw.toUpperCase();if(!raw)return"";if(/DUB|ENGLISH|\bEN\b|\bENG\b/.test(u))return"en";if(/SUB|JAPANESE|\bJA\b|\bJP\b|\bJPN\b/.test(u))return"ja";return raw}
/* Positive proof requires an independent catalogue ID in the source batch
 * AND explicit S/E coordinates in the SOURCE media path, never request JSON. */
function trpcJson(data){if(Array.isArray(data))data=data[0];var x=data&&data.result&&data.result.data&&data.result.data.json;return x&&typeof x==="object"?x:null}
function sourceCatalogueBound(data,anilistId){var x=trpcJson(data);if(!x)return false;return Number(x.anilistId)===Number(anilistId)||Number(x.id)===Number(anilistId)}
function sourceEpisodeCoordinates(url){var path="";try{path=decodeURIComponent(new URL(txt(url),c.base+"/").pathname)}catch(_e){return null}var a=/(?:^|[-_/.])s(?:eason)?[-_ ]*0*(\d{1,2})[-_ ]*e(?:p(?:isode)?)?[-_ ]*0*(\d{1,4})(?=[-_/.]|$)/i.exec(path)||/(?:^|[-_/.])0*(\d{1,2})x0*(\d{1,4})(?=[-_/.]|$)/i.exec(path);if(!a)return null;var s=Number(a[1]),e=Number(a[2]);return Number.isInteger(s)&&s>0&&s<=99&&Number.isInteger(e)&&e>0&&e<=2000?{season:s,episode:e}:null}
function independentAniTitle(row,aliases){var names=aniNames(row),expected=(aliases||[]).map(norm);for(var i=0;i<names.length;i++){if(expected.indexOf(norm(names[i]))>=0)return names[i]}return ""}
function mediaLike(url){return /\.(?:m3u8|mpd|mp4|mkv|webm)(?:[?#]|$)|\/api\/proxy\//i.test(txt(url))}
function absoluteUrl(url){var u=txt(url);if(!u)return"";try{return new URL(u,c.base+"/").toString()}catch(_e){return""}}
function headerObject(obj){if(!obj||typeof obj!=="object"||Array.isArray(obj))return{};var src=obj.headers&&typeof obj.headers==="object"&&!Array.isArray(obj.headers)?obj.headers:{};var out={};for(var k in src){if(/^(?:referer|referrer|user-agent|origin|accept-language)$/i.test(k))out[k]=txt(src[k])}return out}
function walk(value,out,ctx,depth){if(depth>12||out.length>=40||value==null)return;if(Array.isArray(value)){for(var i=0;i<value.length;i++)walk(value[i],out,ctx,depth+1);return}if(typeof value!=="object")return;var localHeaders=Object.assign({},ctx.headers||{},headerObject(value));var lang=audioLang(value.language||value.lang||ctx.language||"");var quality=txt(value.quality||value.resolution||ctx.quality||"Auto");var label=txt(value.label||value.server||ctx.label||"");var keys=["url","file","src","source","stream","link","playbackUrl","playback_url"];for(var i=0;i<keys.length;i++){var u=value[keys[i]];if(typeof u==="string"){var resolved=absoluteUrl(u);if(resolved&&(mediaLike(resolved)||keys[i]!=="source"))out.push({url:resolved,headers:localHeaders,language:lang,quality:quality,label:label})}}for(var k in value){var child=value[k];if(child&&typeof child==="object")walk(child,out,{headers:localHeaders,language:lang||(/dub/i.test(k)?"en":/sub/i.test(k)?"ja":""),quality:quality,label:label},depth+1)}}
function dedupe(rows){var seen={},out=[];for(var i=0;i<rows.length;i++){var r=rows[i];if(!r||!/^https?:/i.test(txt(r.url)))continue;var key=txt(r.url);if(seen[key]){if(weakQuality(seen[key].quality)&&!weakQuality(r.quality))seen[key].quality=r.quality;continue}seen[key]=r;out.push(r)}return out}
function weakQuality(v){var x=txt(v).toLowerCase();if(!x||x==="auto"||x==="unknown"||x==="inconnu"||x==="inconnue"||x==="n/a"||x==="na"||x==="none"||x==="null"||x==="undefined")return true;return x.replace(/-/g,"")===""}
function heightQuality(h){h=Number(h||0);if(h>=4000)return"4320p";if(h>=2000)return"2160p";if(h>=1350)return"1440p";if(h>=900)return"1080p";if(h>=650)return"720p";if(h>=550)return"576p";if(h>=450)return"480p";if(h>=330)return"360p";if(h>=220)return"240p";return""}
function beU32(b,o){return ((b[o]<<24)|(b[o+1]<<16)|(b[o+2]<<8)|b[o+3])>>>0}
function mp4Dimensions(bytes){var b=bytes||new Uint8Array(0),best=null;for(var i=4;i+4<=b.length;i++){if(b[i]!==116||b[i+1]!==107||b[i+2]!==104||b[i+3]!==100)continue;var start=i-4,size=beU32(b,start);if(size<92||start+Math.min(size,104)>b.length)continue;var version=b[start+8],wo=start+(version===1?96:84),ho=start+(version===1?100:88);if(ho+4>b.length)continue;var w=beU32(b,wo)/65536,h=beU32(b,ho)/65536;if(w>=64&&w<=16384&&h>=64&&h<=16384){var rh=Math.round(h);if(!best||rh>best.height)best={width:Math.round(w),height:rh}}}return best}
async function readPrefix(response,limit){try{if(response&&response.body&&typeof response.body.getReader==="function"){var reader=response.body.getReader(),chunks=[],total=0;while(total<limit){var part=await reader.read();if(part&&part.value){var value=part.value,take=Math.min(value.byteLength||value.length||0,limit-total),slice=value.subarray?value.subarray(0,take):value;chunks.push(slice);total+=take}if(!part||part.done||total>=limit)break}try{if(typeof reader.cancel==="function")await reader.cancel()}catch(_e){}var out=new Uint8Array(total),offset=0;for(var i=0;i<chunks.length;i++){out.set(chunks[i],offset);offset+=chunks[i].byteLength||chunks[i].length||0}return out}}catch(_e){}try{if(response&&typeof response.arrayBuffer==="function"){var ab=await response.arrayBuffer(),all=new Uint8Array(ab);return all.length>limit?all.slice(0,limit):all}}catch(_e){}return new Uint8Array(0)}
async function mp4DimensionsFor(item){var url=txt(item&&item.url),baseHeaders=Object.assign({},item&&item.headers||{});if(!url)return null;async function request(range){var controller=typeof AbortController==="function"?new AbortController():null,timer=null,options={method:"GET",redirect:"follow",headers:Object.assign({},baseHeaders,{"Range":range,"Accept":"video/*,*/*"})};try{if(controller){options.signal=controller.signal;timer=setTimeout(function(){try{controller.abort()}catch(_e){}},Number(c.probeTimeoutMs)||6000)}var resp=typeof _fetch==="function"?await _fetch(url,options):await g.fetch(url,options);if(!resp||(!resp.ok&&resp.status!==206))return null;return resp}catch(_e){return null}finally{if(timer)try{clearTimeout(timer)}catch(_e){}}}try{var resp=await request("bytes=0-131071");if(!resp)return null;var len=Number(resp.headers&&resp.headers.get?resp.headers.get("content-length")||0:0);if(resp.status===200&&len>262144)return null;var bytes=await readPrefix(resp,131072),dim=mp4Dimensions(bytes);if(dim)return dim;var cr=String(resp.headers&&resp.headers.get?resp.headers.get("content-range")||"":""),slash=cr.lastIndexOf("/"),total=slash>=0?Number(cr.slice(slash+1)):0;if(total>131072){var tailSize=2097152,tail=await request("bytes="+Math.max(0,total-tailSize)+"-"+(total-1));if(!tail)return null;return mp4Dimensions(await readPrefix(tail,tailSize))}return null}catch(_e){return null}}
async function resolve(args,_ctx){var q=req(args);if(!q)return[];var md=await metadata(q),meta=md&&md.show,tt=titles(meta);if(!tt.length)return[];var year=metaYear(md,q),ani=null;for(var i=0;i<tt.length&&!ani;i++)ani=await anilist(tt[i],year,q.season);if(!ani||!ani.id)return[];var trpcHeaders={"trpc-accept":"application/json","x-trpc-source":"nextjs-react"};var parts=await Promise.all([fetchJson(trpcCatalogueUrl(ani.id),{headers:trpcHeaders}),fetchJson(trpcUrl(ani.id,q.episode,"sub"),{headers:trpcHeaders}),fetchJson(trpcUrl(ani.id,q.episode,"dub"),{headers:trpcHeaders})]);var catData=parts[0],subData=parts[1],dubData=parts[2];if(!subData&&!dubData)return[];var rows=[];if(subData)walk(subData,rows,{language:"ja"},0);if(dubData)walk(dubData,rows,{language:"en"},0);rows=dedupe(rows);var out=[],sourceTitle=independentAniTitle(ani,tt),catalogueBound=sourceCatalogueBound(catData,ani.id);for(var j=0;j<rows.length&&out.length<c.targetStreams;j++){var r=rows[j],url=r.url,coordinates=sourceEpisodeCoordinates(url),headers=Object.assign({Origin:c.base,Referer:c.base+"/"},r.headers||{});/* An explicit source S/E conflict must never reach the reader. */if(coordinates&&(coordinates.season!==q.season||coordinates.episode!==q.episode))continue;var lang=audioLang(r.language||""),label=txt(r.label||"");var item={name:"Kurage"+(label?" · "+label:"")+(lang?" · "+lang:""),title:"Kurage"+(label?" · "+label:"")+(lang?" · "+lang:""),url:url,quality:r.quality||"Auto",language:lang,headers:headers,provider:"kurage",season:q.season,episode:q.episode,anilistId:Number(ani.id)};if(label){item.sourceProvider=label;item.sourceName=label;item.server=label}if(sourceTitle&&catalogueBound&&coordinates){item.niakvioIdentityAuthority="provider-source-coordinate-v1";item.niakvioIdentitySourceTitle=sourceTitle;item.niakvioIdentityMediaType="anime";item.niakvioIdentitySeason=coordinates.season;item.niakvioIdentityEpisode=coordinates.episode;item.niakvioPresentationOnly=true}out.push(item)}var probeRows=out.filter(function(item){return weakQuality(item.quality)});if(probeRows.length){var probed=await Promise.all(probeRows.map(mp4DimensionsFor));for(var pi=0;pi<probeRows.length;pi++){var dim=probed[pi];if(!dim)continue;var dimQuality=heightQuality(dim.height);if(!dimQuality)continue;probeRows[pi].quality=dimQuality;probeRows[pi].width=dim.width;probeRows[pi].height=dim.height;probeRows[pi].resolution=dim.width+"x"+dim.height}}return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"kurage",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "base": "https://kurage.live",
        "anilist": "https://graphql.anilist.co",
        "trpcBase": "/api/trpc",
        "timeoutMs": 16000,
        "probeTimeoutMs": 6000,
        "targetStreams": 6,
        "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    }
    cfg.update(dict(options or {}))
    cfg["base"] = str(cfg.get("base") or "").rstrip("/")
    cfg["trpcBase"] = str(cfg.get("trpcBase") or "/api/trpc").rstrip("/")
    cfg["timeoutMs"] = max(1000, min(30000, int(cfg.get("timeoutMs") or 16000)))
    cfg["targetStreams"] = max(1, min(8, int(cfg.get("targetStreams") or 6)))
    if not cfg["base"].startswith(("http://", "https://")):
        raise ValueError(f"{MANAGED_FIX_ID}: base must be http(s)")
    js = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(cfg, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtimeFamily": "anilist-kurage-trpc-v3-plain-source-audio",
            "sourceTransport": "plain-episodes-source-sub-dub-parallel",
            "audioLanguageBadges": True,
            "fetchTimeoutMs": 16000,
            "identity": "core-tmdb-season-episode-to-anilist-season-to-trpc",
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
            "runtimeResolverRegistration": True,
            "coreFinalOutputOwnership": True,
            "seasonAwareIdentity": True,
            "semanticLanes": ["anime"],
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
