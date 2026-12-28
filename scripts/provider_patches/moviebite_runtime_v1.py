#!/usr/bin/env python3
"""MovieBite runtime through its public Vidy/Wecollege source backend.

The MovieBite frontend (moviebite.org) is HTTP/2-only and protects its own
``/api/watch`` behind a proof-of-work gate.  Its fallback source chain, visible
in the published client bundle, calls the provider's public backend:

* ``db.wecollege.net/3/{movie|tv}/{tmdbId}`` -> catalogue title + year
* ``api.wecollege.net/seed?mediaId=`` -> short-lived per-media seed
* ``api.wecollege.net/{city}/sources?...&enc=2&seed=`` -> encrypted source list

The source list is decrypted with the provider's own PRNG-XOR envelope
(magic ``mvm1``) and yields signed HLS variant playlists.  Identity is strict
and fail-closed: the catalogue title/year must match the requested TMDB
metadata before any source is requested, and every stream carries the exact
catalogue title (movie: title+year, episodic: title+S/E).
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.MOVIEBITE.RUNTIME.V1"
MARKER = "NIAKVIO_MOVIEBITE_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_MOVIEBITE_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&amp;/g," and ").replace(/[^a-z0-9]+/g," ").trim()}
function yearOf(v){var m=/(\d{4})/.exec(s(v));return m?Number(m[1]):0}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function request(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var raw=s((obj&&(obj.nuvioInputMediaType||obj.mediaType||obj.media_type||obj.canonicalMediaType||obj.semanticType||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
if(raw==="series"||raw==="show")raw="tv";if(raw!=="movie"&&raw!=="tv"&&raw!=="anime")return null;
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
if(!/^[1-9]\d{0,11}$/.test(id))return null;
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||contextMeta(ctx)||{};
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
return{tmdbId:id,mediaType:raw,transport:raw==="movie"?"movie":"tv",season:season,episode:episode,metadata:md,aliases:uniq([md.title,md.name,md.original_title,md.original_name,md.english_title,obj&&obj.title,obj&&obj.name,ctx.title]),year:yearOf(md.release_date||md.first_air_date||md.year||ctx.year||(obj&&obj.year))}}
function contextMeta(ctx){try{if(ctx&&ctx.tmdbMetadata&&typeof ctx.tmdbMetadata==="object")return ctx.tmdbMetadata}catch(_e){}return{}}
async function fillMeta(q){if(q.aliases.length&&q.year)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var row=cache["tv:"+q.tmdbId]||cache["movie:"+q.tmdbId];if(row&&row.metadata){var m=row.metadata;q.aliases=uniq(q.aliases.concat([m.title,m.name,m.original_title,m.original_name]));if(!q.year)q.year=yearOf(m.release_date||m.first_air_date||m.year)}}}catch(_e){}
if(!q.aliases.length||!q.year){try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.mediaType||"movie",tmdbNamespace:q.transport});var pick=res&&(res.metadata||res);if(pick&&typeof pick==="object"){q.aliases=uniq(q.aliases.concat([pick.title,pick.name,pick.original_title,pick.original_name]));if(!q.year)q.year=yearOf(pick.release_date||pick.first_air_date||pick.year)}}}catch(_e){}}}
async function get(url,headers,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}
var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers,signal:ctrl?ctrl.signal:undefined});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function exactAlias(value,q){var n=norm(value);if(!n)return false;for(var i=0;i<q.aliases.length;i++){if(norm(q.aliases[i])===n)return true}return false}
/* Provider envelope PRNG-XOR (magic mvm1); mirrors the published client. */
var Q=[1116352408,1899447441,3049323471,3921009573,961987163,1508970993,2453635748,2870763221,3624381080,310598401,607225278,1426881987,1925078388,2162078206,2614888103,3248222580];
var I=[109,118,109,49];
function evenPerm(e){return (e*(e+1)&1)===0}
function oddPerm(e){return (e*(e+1)&1)===1}
function p(e){return e>>>=0,e^=e>>>16,e=Math.imul(e,2246822507)>>>0,e^=e>>>13,e=Math.imul(e,3266489909)>>>0,(e^=e>>>16)>>>0}
function k(e,t){return e>>>=0,t&=31,t===0?e>>>0:(e<<t|e>>>32-t)>>>0}
function Te(e){var t=2166136261;for(var i=0;i<e.length;i++)t=Math.imul(t^e.charCodeAt(i),16777619)>>>0;return p(t)}
function xe(e){var t=1732584193;for(var i=0;i<e.length;i++)t=k((t^Math.imul(e.charCodeAt(i),Q[15&i]))>>>0,5);return p(t)}
function Me(e){var t=[];for(var n=0;n<256;n++)t[n]=n;var i=0;for(var m=0;m<256;m++){i=i+t[m]+e.charCodeAt(m%e.length)&255;var r=t[m];t[m]=t[i];t[i]=r}return t}
function seedState(e,t){if(oddPerm(e.length))return{S:Me(e),acc:xe(e)};var i=[];var n=p(Te(e)^p(t>>>0^2654435769))>>>0;for(var r=0;r<8;r++){if(evenPerm(r)){var q2=n%61;n=k(n+2654435769>>>0,7+(7&r));i[q2]=(n^p(n))>>>0;n=p(n+q2>>>0)}else i[r]=Q[15&r]}return{S:i,acc:p(2779096485^n)>>>0}}
function nextWord(e,t){var i=e.S,n=e.acc,r=n%61,s=0-+(r in i),a=i[r]>>>0,o=n,f=(a^Math.imul(2654435769,t+1)>>>0)>>>0;var d=((o^f)>>>0|(o&f&s)>>>0)>>>0;d=(k(d+n>>>0,31&r)^k(n,31&Math.imul(r,7)))>>>0;n=p(d+2654435769>>>0);i[r]=n>>>0;e.acc=n;return n>>>0}
function streamBytes(e,t,i){var n=seedState(String(e),Number(t)>>>0),r=[],s=0;while(r.length<i){var o=nextWord(n,s++);r.push(o&255);if(r.length<i)r.push((o>>>8)&255);if(r.length<i)r.push((o>>>16)&255);if(r.length<i)r.push((o>>>24)&255)}return r}
function b64u(e){var t=s(e).replace(/-/g,"+").replace(/_/g,"/");while(t.length%4)t+="=";var bin=atob(t),out=[];for(var i=0;i<bin.length;i++)out.push(bin.charCodeAt(i)&255);return out}
function decryptEnvelope(text,seed,tmdbId){var n=b64u(text);if(!n.length)return null;var r=streamBytes(seed,tmdbId,n.length),out=[];for(var i=0;i<n.length;i++)out.push(n[i]^r[i]);for(var j=0;j<I.length;j++){if(out[j]!==I[j])return null}var bytes=new Uint8Array(out.slice(I.length));return new TextDecoder().decode(bytes)}
async function catalogue(q){var base=s(c.db).replace(/\/+$/,"");var r=await get(base+"/"+q.transport+"/"+q.tmdbId,{"User-Agent":c.ua,"Accept":"application/json","Accept-Language":"en-US,en;q=0.9","Origin":s(c.site).replace(/\/+$/,""),"Referer":s(c.site)},c.timeout);if(!r||!r.ok||!r.text)return null;var data=null;try{data=JSON.parse(r.text)}catch(_e){data=null}if(!data||typeof data!=="object")return null;
var names=q.transport==="movie"?uniq([data.title,data.original_title]):uniq([data.name,data.original_name]);if(!names.length)return null;
var title="";for(var i=0;i<names.length;i++){if(exactAlias(names[i],q)){title=names[i];break}}if(!title&&!q.aliases.length)title=names[0];if(!title)return null;
var yr=yearOf(data.release_date||data.first_air_date||data.year);return{title:title,year:yr}}
async function fetchSources(q,srcTitle,srcYear){var api=s(c.api).replace(/\/+$/,"");var site=s(c.site).replace(/\/+$/,"");
var sr=await get(api+"/seed?mediaId="+encodeURIComponent(q.tmdbId),{"User-Agent":c.ua,"Accept":"application/json","Accept-Language":"en-US,en;q=0.9","Origin":site,"Referer":s(c.site)},c.timeout);
if(!sr||!sr.ok||!sr.text)return[];var seed="";try{var sj=JSON.parse(sr.text);seed=s(sj&&sj.seed)}catch(_e){seed=""}
if(!seed||seed.length>200)return[];
var configured=Array.isArray(c.cities)&&c.cities.length?c.cities:["miami","boise","seattle","phoenix"];
var cities=["phoenix"];for(var cfgIdx=0;cfgIdx<configured.length;cfgIdx++){var cfgCity=s(configured[cfgIdx]);if(cfgCity&&cfgCity!=="phoenix")cities.push(cfgCity)}
for(var ci=0;ci<cities.length&&ci<4;ci++){var city=s(cities[ci]);if(!city)continue;
var qs="title="+encodeURIComponent(srcTitle)+"&mediaType="+encodeURIComponent(q.transport)+"&tmdbId="+encodeURIComponent(q.tmdbId)+"&enc=2&seed="+encodeURIComponent(seed);
if(q.transport==="movie"&&srcYear)qs+="&year="+encodeURIComponent(String(srcYear));
if(q.transport!=="movie")qs+="&seasonId="+encodeURIComponent(String(q.season))+"&episodeId="+encodeURIComponent(String(q.episode));
var res=await get(api+"/"+encodeURIComponent(city)+"/sources?"+qs,{"User-Agent":c.ua,"Accept":"*/*","Accept-Language":"en-US,en;q=0.9","Origin":site,"Referer":s(c.site)},c.timeout);
if(!res||!res.ok||!res.text)continue;var dec=decryptEnvelope(res.text,seed,q.tmdbId);if(!dec)continue;
var payload=null;try{payload=JSON.parse(dec)}catch(_e){payload=null}if(!payload||!Array.isArray(payload.sources))continue;
var rows=payload.sources,out=[];for(var i=0;i<rows.length;i++){var row=rows[i]||{},u=s(row.url);if(!/^https?:\/\//i.test(u))continue;out.push({url:u,quality:s(row.quality)||"HD"})}
if(out.length)return out}
return[]}
function scoreQuality(q){var l=s(q).toLowerCase();if(/1080/.test(l))return 5;if(/720/.test(l))return 4;if(/2160|4k/.test(l))return 3;if(/480/.test(l))return 2;return 1}
async function resolve(args){var q=request(args);if(!q)return[];/* The Vidy/Wecollege backend does not expose verified TMDB specials (season 0) and returns a regular-season source for seasonId=0. Never relabel it as S00. */if(q.transport==="tv"&&q.season===0)return[];await fillMeta(q);
var cat=await catalogue(q);if(!cat)return[];var srcTitle=s(cat.title),srcYear=Number(cat.year)||0;
if(!srcTitle)return[];
if(q.aliases.length&&!exactAlias(srcTitle,q))return[];
if(q.transport==="movie"){if(!(srcYear>=1900&&srcYear<=2099))return[];if(q.year&&srcYear!==q.year)return[]}
var rows=await fetchSources(q,srcTitle,srcYear);if(!rows.length)return[];
rows.sort(function(a,b){return scoreQuality(b.quality)-scoreQuality(a.quality)});
var out=[],seen={};for(var i=0;i<rows.length&&out.length<c.maxStreams;i++){var row=rows[i],url=s(row.url);if(!/^https?:\/\//i.test(url)||seen[url])continue;seen[url]=1;
var stream={name:"MovieBite [HD]",title:"MovieBite [HD]",provider:"moviebite",isDirect:true,quality:row.quality||"HD",language:"en",url:url,headers:{"User-Agent":c.ua,"Referer":s(c.site),"Accept":"*/*"},niakvioPresentationOnly:true};
if(q.transport==="movie"){stream.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";stream.niakvioIdentitySourceTitle=srcTitle;stream.niakvioIdentitySourceYear=String(srcYear);stream.niakvioIdentitySourceCatalogueBound=true;stream.niakvioIdentityMediaType="movie"}
else{stream.niakvioIdentityAuthority="provider-source-coordinate-v1";stream.niakvioIdentitySourceTitle=srcTitle;stream.niakvioIdentityMediaType=q.mediaType;stream.niakvioIdentitySeason=q.season;stream.niakvioIdentityEpisode=q.episode}
out.push(stream)}return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"moviebite",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "api": str(cfg.get("api_base") or "https://api.wecollege.net").rstrip("/"),
        "db": str(cfg.get("db_base") or "https://db.wecollege.net/3").rstrip("/"),
        "site": str(cfg.get("site") or "https://www.vidy.st/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "timeout": int(cfg.get("timeout_ms") or 12000),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "cities": list(cfg.get("cities") or ["miami", "boise", "seattle", "phoenix"]),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "catalogueApi": "https://db.wecollege.net/3/{movie|tv}/{tmdbId}",
            "sourceApi": "https://api.wecollege.net/seed + /{city}/sources (PRNG-XOR envelope mvm1)",
            "identity": "provider-source-catalogue-movie-v1 / provider-source-coordinate-v1",
            "terminal": "signed HLS variant playlists (Referer https://www.vidy.st/)",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
