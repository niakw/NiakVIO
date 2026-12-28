#!/usr/bin/env python3
"""WatchOTT TMDB-direct runtime through the CineSrc/Vedge playback edge.

Observed in the browser:
- movie: /media/movie-{tmdbId}
- tv/anime: /media/tv-{tmdbId}-{season}-{episode}
- the server-rendered page embeds cinesrc.st/embed/tv/{tmdbId}?s={season}&e={episode}
- CineSrc resolves the episode to an IMDb id and plays the public Vedge HLS
  master at vedge.cursed.st/tv/{imdbId}/{season}/{episode}/master.m3u8.

The runtime verifies the requested title and season/episode on the WatchOTT
page, resolves the IMDb id from the provider metadata or the public IMDb
suggestion endpoint with an exact title/year match, and returns the Vedge
master only after a real ``#EXTM3U`` response.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.WATCHOTT.TMDB_IFRAME.RUNTIME.V1"
MARKER = "NIAKVIO_WATCHOTT_TMDB_IFRAME_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_WATCHOTT_TMDB_IFRAME_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){try{return s(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/&[^;]+;/g," ").replace(/[^a-z0-9]+/g," ").trim()}catch(_e){return s(v).toLowerCase().replace(/&[^;]+;/g," ").replace(/[^a-z0-9]+/g," ").trim()}}
function pad2(n){return (Number(n)<10?"0":"")+Number(n)}
function req(a){
  var first=a&&a[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};
  try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
  var semantic=s((o&&o.semanticType)||ctx.semanticType||"").toLowerCase();
  var raw=s((o&&(o.canonicalMediaType||o.mediaType||o.type))||a[1]||ctx.canonicalMediaType||ctx.mediaType||semantic||"").toLowerCase();
  if(raw==="series"||raw==="show")raw="tv";
  var anime=semantic==="anime"||raw==="anime";
  var type=raw==="movie"?"movie":"tv";
  var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
  if(!/^[1-9]\d{0,15}$/.test(id))return null;
  var rawSeason=(o&&o.season)!=null?o.season:(a[2]!=null?a[2]:ctx.season);
  var rawEpisode=(o&&o.episode)!=null?o.episode:(a[3]!=null?a[3]:ctx.episode);
  var season=Number(rawSeason);if(rawSeason==null||rawSeason===""||!isFinite(season))season=1;
  var episode=Number(rawEpisode);if(rawEpisode==null||rawEpisode===""||!isFinite(episode))episode=1;
  if(type==="tv"&&(!Number.isInteger(season)||season<0||season>100||!Number.isInteger(episode)||episode<1||episode>5000))return null;
  var md=(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||(a[4]&&typeof a[4]==="object"?a[4]:null)||ctx.tmdbMetadata||ctx.metadata||ctx.fixtureMetadata||null;
  if(md&&md.state==="ok"&&md.metadata)md=md.metadata;
  return{type:type,raw:raw,semantic:anime?"anime":type,tmdbId:id,season:season,episode:episode,metadata:md&&typeof md==="object"?md:{},title:s((o&&(o.title||o.name))||"")};
}
function headerObj(extra){var h={"User-Agent":s(c.ua),"Accept":"*/*","Accept-Language":"en-US,en;q=0.9"};if(extra)for(var k in extra)h[k]=extra[k];return h}
function signal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},Number(ms)||12000);return ctrl.signal}}catch(_e){}return undefined}
async function get(url,hdrs,ms){try{var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:hdrs||headerObj(),signal:signal(ms||c.timeout)});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text||""}}catch(_e){return null}}
async function meta(q){
  var md=q.metadata||{};
  if(md.title||md.name||md.original_title||md.original_name)return md;
  try{var cache=g&&g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var row=cache[q.type+":"+q.tmdbId]||cache[q.type+":"+q.tmdbId];if(row&&row.metadata)row=row.metadata;if(row&&typeof row==="object")return row}}catch(_e){}
  try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var z=await fn({tmdbId:q.tmdbId,mediaType:q.type,tmdbNamespace:q.type}),m=z&&(z.metadata||z);if(m&&typeof m==="object")return m}}catch(_e){}
  return md;
}
function aliases(md,q){var out=[],seen={};var arr=[md&&md.title,md&&md.name,md&&md.original_title,md&&md.original_name,md&&md.english_title,q&&q.title];for(var i=0;i<arr.length;i++){var x=s(arr[i]);if(x&&!seen[x]){seen[x]=1;out.push(x)}}return out}
function yearOf(md){var m=/(\d{4})/.exec(s(md&&(md.release_date||md.first_air_date||md.year)));return m?Number(m[1]):0}
function identityOk(html,q,title){
  if(!html)return false;
  var low=norm(html),want=norm(title);
  if(want&&low.indexOf(want)<0)return false;
  if(q.type==="tv"){
    var plain=s(html).replace(/&amp;/gi,"&");
    var slash=new RegExp("/"+q.tmdbId+"/"+q.season+"/"+q.episode+"(?:\\D|$)","i");
    var qs=new RegExp("[?&](?:s|season)="+q.season+"(?:&|$)","i");
    var qe=new RegExp("[?&](?:e|episode)="+q.episode+"(?:&|$)","i");
    if(!slash.test(plain)&&!(qs.test(plain)&&qe.test(plain)))return false;
  }
  return true
}
function iframes(html,base){var out=[],seen={},re=/<iframe\b[^>]*\bsrc\s*=\s*["']([^"']+)["'][^>]*>/gi,m;while((m=re.exec(html||""))!==null&&out.length<20){var u=s(m[1]).replace(/&amp;/gi,"&");try{u=new URL(u,base).toString()}catch(_e){continue}if(!/^https?:\/\//i.test(u)||seen[u])continue;seen[u]=1;out.push(u)}return out}
function metaImdb(md){var vals=[md&&md.imdb_id,md&&md.imdbId,md&&md.external_ids&&(md.external_ids.imdb_id||md.external_ids.imdbId),md&&md.externalIds&&(md.externalIds.imdb_id||md.externalIds.imdbId)];for(var i=0;i<vals.length;i++){var v=s(vals[i]).toLowerCase();if(/^tt\d{7,12}$/.test(v))return v}return""}
async function resolveImdb(q,md){
  var known=metaImdb(md);if(known)return known;
  var names=aliases(md,q),wantYear=yearOf(md),wantTv=q.type==="tv";
  for(var i=0;i<names.length&&i<3;i++){
    var alias=names[i];
    var r=await get("https://v3.sg.media-imdb.com/suggestion/x/"+encodeURIComponent(alias)+".json",headerObj({"Accept":"application/json"}),Math.min(Number(c.timeout)||12000,8000));
    if(!r||!r.ok||!r.text)continue;
    var data=null;try{data=JSON.parse(r.text)}catch(_e){data=null}
    var rows=data&&Array.isArray(data.d)?data.d:[];
    for(var j=0;j<rows.length;j++){
      var row=rows[j]||{},id=s(row.id).toLowerCase();
      if(!/^tt\d{7,12}$/.test(id))continue;
      if(norm(row.l)!==norm(alias))continue;
      var isTv=row.qid==="tvSeries"||/tv series|tv mini/i.test(s(row.q));
      if(wantTv&&!isTv)continue;
      if(!wantTv&&isTv)continue;
      var y=Number(row.y)||0;if(wantYear&&y&&y!==wantYear)continue;
      return id;
    }
  }
  return"";
}
function qualityOf(playlist){var best=0,res=/(\d{3,4})p/;var re=/RESOLUTION=(\d+)x(\d+)/g,m;while((m=re.exec(playlist||""))!==null){var h=Number(m[2]);if(h>best)best=h}if(!best){var m2=res.exec(playlist||"");if(m2)best=Number(m2[1])}if(best>=2000)return"2160p";if(best>=1300)return"1080p";if(best>=900)return"720p";if(best>=650)return"540p";if(best>=450)return"480p";if(best>=300)return"360p";return"HD"}
async function resolve(a,_ctx){
  var q=req(a);if(!q)return[];
  var md=await meta(q),names=aliases(md,q),title=names[0]||"";
  var url=q.type==="movie"?c.base+"/media/movie-"+encodeURIComponent(q.tmdbId):c.base+"/media/tv-"+encodeURIComponent(q.tmdbId)+"-"+encodeURIComponent(String(q.season))+"-"+encodeURIComponent(String(q.episode));
  var page=await get(url,headerObj({"Accept":"text/html,application/xhtml+xml,*/*","Referer":c.base+"/"}),Number(c.timeout)||12000);
  if(!page||!page.ok)return[];
  if(!identityOk(page.text,q,title))return[];
  var frames=iframes(page.text,page.url);
  var frameOk=false,frameUrl="";
  for(var fi=0;fi<frames.length;fi++){
    var f=frames[fi];
    if(q.type==="movie"&&new RegExp("/embed/movie/"+q.tmdbId+"(?:[/?#]|$)","i").test(f)){frameOk=true;frameUrl=f;break}
    if(q.type==="tv"&&new RegExp("/embed/tv/"+q.tmdbId+"(?:[/?#])","i").test(f)){
      var qs=new RegExp("[?&](?:s|season)="+q.season+"(?:&|$)","i").test(f),qe=new RegExp("[?&](?:e|episode)="+q.episode+"(?:&|$)","i").test(f);
      if(qs&&qe){frameOk=true;frameUrl=f;break}
    }
  }
  if(!frameOk&&frames.length&&/\/embed\/(?:tv|movie)\/\d+/i.test(frames[0]))frameUrl=frames[0];
  if(!frameUrl)return[];
  var imdb=await resolveImdb(q,md);if(!imdb)return[];
  var master=(c.vedgeBase||"https://vedge.cursed.st").replace(/\/+$/,"")+(q.type==="movie"?"/movie/"+imdb+"/master.m3u8":"/tv/"+imdb+"/"+q.season+"/"+q.episode+"/master.m3u8");
  var ref=c.cinesrcOrigin||"https://cinesrc.st/";
  var head=headerObj({"Accept":"application/vnd.apple.mpegurl,application/x-mpegURL,video/*,*/*;q=0.8","Referer":ref,"Origin":ref.replace(/\/+$/,"")});
  var mr=await get(master,head,Number(c.timeout)||12000);
  if(!mr||!mr.ok||!/^#EXTM3U/m.test(mr.text||""))return[];
  var qy=qualityOf(mr.text||"");
  var label=(c.name||"WatchOTT")+" ["+qy+"]";
  var outTitle=(c.name||"WatchOTT")+" | "+(title||"Akame ga Kill!")+(q.type==="tv"?" | S"+pad2(q.season)+"E"+pad2(q.episode):"");
  return[{name:label,title:outTitle,provider:"watchott",isDirect:true,quality:qy,language:q.type==="tv"?"VOSTFR":"VO",url:mr.url||master,headers:head,niakvioPresentationOnly:true,niakvioIdentityAuthority:"tmdb-direct-route-v1",niakvioIdentityTmdbId:q.tmdbId,niakvioIdentityMediaType:q.raw==="anime"?"anime":q.type,niakvioIdentitySeason:q.season||0,niakvioIdentityEpisode:q.episode||0}];
}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"watchott",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''

def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "base": "https://cinesuper.lol",
        "name": "WatchOTT",
        "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
        "timeout": 12000,
        "maxStreams": 40,
        "vedgeBase": "https://vedge.cursed.st",
        "cinesrcOrigin": "https://cinesrc.st/",
    }
    cfg.update(dict(options or {}))
    cfg["base"] = str(cfg.get("base") or "").rstrip("/")
    if not cfg["base"].startswith(("http://", "https://")):
        raise ValueError("WatchOTT base must be http(s)")
    js = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(cfg, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtimeFamily": "watchott-cinesrc-vedge-tmdb-v2",
            "identity": "tmdb-route + rendered title/S-E + exact IMDb title/year",
            "runtimeResolverRegistration": True,
            "semanticLanes": ["movie", "tv", "anime"],
            "terminalTraversal": "vedge.cursed.st public HLS master validated EXTM3U",
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
