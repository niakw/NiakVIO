#!/usr/bin/env python3
"""Frenchstream exact TMDB multi-hoster runtime.

Movie identity is ``f-{tmdbId}``; episodic identity is ``s-{tmdbId}`` with
season/episode coordinates. The site API (``film_api.php`` / ``eps_*.txt``)
declares all hosters for each language (MOV/Moviez, Vidzy, Uqload, Voe, Netu,
FSVID/Premium, Dood, ...). Every hoster is resolved through bounded structural
extractors; only a live 2xx proof (``#EXTM3U`` for HLS, video range proof for
MP4) is returned.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix
try:
    import multihost_player_resolution_v1 as multihost
except ModuleNotFoundError:
    from provider_patches import multihost_player_resolution_v1 as multihost

MANAGED_FIX_ID = "PROVIDER.FRENCHSTREAM.RUNTIME.V4"
MARKER = "NIAKVIO_FRENCHSTREAM_MOVIEZ_RUNTIME_V4"

WRAPPER = r'''/* NIAKVIO_FRENCHSTREAM_MOVIEZ_RUNTIME_V4 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function req(args){var first=args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var semantic=s((o&&(o.semanticType||o.canonicalMediaType||o.mediaType||o.type))||ctx.semanticType||ctx.canonicalMediaType||args[1]||"movie").toLowerCase();if(semantic==="series")semantic="tv";if(semantic!=="movie"&&semantic!=="tv"&&semantic!=="anime")return null;
 var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];if(!/^[1-9]\d{0,15}$/.test(id))return null;
 var season=Number((o&&o.season)!=null?o.season:(args[2]!=null?args[2]:ctx.season));if(!Number.isInteger(season)||season<0)season=1;
 var episode=Number((o&&o.episode)!=null?o.episode:(args[3]!=null?args[3]:ctx.episode));if(!Number.isInteger(episode)||episode<1)episode=1;
 return{semantic:semantic,type:semantic==="movie"?"movie":"tv",tmdbId:id,season:season,episode:episode,metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||(ctx.tmdbMetadata||ctx.metadata)||null}}
function projected(row){if(row&&row.state==="ok"&&row.metadata)row=row.metadata;return row&&typeof row==="object"?row:null}
async function meta(q){var row=projected(q.metadata);if(row)return row;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:q.type,tmdbNamespace:q.type});return projected(r)}}catch(_e){}return null}
function title(md){return s(md&&(md.title||md.name||md.original_title||md.original_name))}
function headers(ref,accept){var h={"User-Agent":c.ua,"Accept":accept||"*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7"};if(ref)h.Referer=ref;return h}
async function get(url,ref,accept,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers(ref,accept),signal:ctrl&&ctrl.signal});if(!r||!r.ok)return null;var t=await r.text();return{ok:true,status:Number(r.status)||0,url:s(r.url)||url,text:t||""}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
async function postJson(url,payload,ref,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}var h=headers(ref,"application/json,text/plain,*/*");h["Content-Type"]="application/json";h["Origin"]="https://api.moviez.ac";var r=await g.fetch(url,{method:"POST",redirect:"follow",headers:h,body:JSON.stringify(payload),signal:ctrl&&ctrl.signal});if(!r||!r.ok)return null;var t=await r.text();return{ok:true,status:Number(r.status)||0,url:s(r.url)||url,text:t||""}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function idsFrom(html){var out=[],seen={},re=/newsid[=/]+(\d+)/gi,m;while((m=re.exec(html||""))!==null&&out.length<40){if(!seen[m[1]]){seen[m[1]]=1;out.push(m[1])}}return out}
function seasons(rows,n){if(!Array.isArray(rows)||!rows.length)return"";for(var i=0;i<rows.length;i++){var m=/saison\s*(\d+)/i.exec(s(rows[i]&&rows[i].title));if(m&&Number(m[1])===n)return s(rows[i].id)}return""}
function hostRank(h){var x=s(h).toLowerCase();if(x==="mov"||x.indexOf("moviez")>=0)return 0;if(x.indexOf("vidzy")>=0)return 1;if(x.indexOf("uqload")>=0)return 2;if(x.indexOf("voe")>=0)return 3;if(x.indexOf("netu")>=0||x.indexOf("kakaflix")>=0)return 4;if(x.indexOf("premium")>=0)return 5;if(x.indexOf("fsvid")>=0)return 6;if(x.indexOf("dood")>=0||x.indexOf("playmogo")>=0)return 7;if(x.indexOf("filmoon")>=0)return 8;return 10}
function mediaValue(v){if(typeof v==="string"){var x=s(v);return /^https?:\/\//i.test(x)?x:""}if(v&&typeof v==="object"){var keys=["url","link","src","file","default","vf","vff","vostfr","vo"];for(var i=0;i<keys.length;i++){var x=mediaValue(v[keys[i]]);if(x)return x}}return""}
function pushRows(out,seen,host,lang,v,depth){
  if(depth>2||v==null)return;
  if(typeof v==="string"){var x=s(v);if(/^https?:\/\//i.test(x)&&!seen[x]){seen[x]=1;out.push({url:x,lang:lang||"default",host:host})}return}
  if(Array.isArray(v)){for(var i=0;i<v.length;i++)pushRows(out,seen,host,lang,v[i],depth+1);return}
  if(typeof v==="object"){
    for(var k in v){if(!Object.prototype.hasOwnProperty.call(v,k))continue;var nk=s(k).toLowerCase(),nextLang=lang;
      if(/^vf{0,2}q?$|^default$|^vostfr$|^vo$/.test(nk))nextLang=nk;
      pushRows(out,seen,host,nextLang,v[k],depth+1);
    }
  }
}
function movieRows(d){var out=[],seen={},players=d&&d.players;if(!players||typeof players!=="object")return out;
  var keys=Object.keys(players);keys.sort(function(a,b){return hostRank(a)-hostRank(b)});
  for(var i=0;i<keys.length;i++){var host=keys[i];pushRows(out,seen,host,"default",players[host],0)}
  return out.slice(0,160)}
function episodeTitle(d,ep){try{var m=d&&d.info&&(d.info[String(ep)]||d.info[ep]);return s(m&&(m.title||m.name))}catch(_e){return""}}
function tvRows(d,ep){var out=[],seen={};if(!d||typeof d!=="object")return out;
  var srcTitle=episodeTitle(d,ep);
  var langKeys=Object.keys(d).filter(function(k){return s(k).toLowerCase()!=="info"&&d[k]&&typeof d[k]==="object"});
  function lr(k){var x=s(k).toLowerCase();if(x==="vf")return 0;if(x==="vff"||x==="vfq")return 1;if(x==="default")return 2;if(x==="vostfr")return 3;if(x==="vo")return 4;return 10}
  langKeys.sort(function(a,b){return lr(a)-lr(b)});
  for(var l=0;l<langKeys.length;l++){var lang=langKeys[l],per=d[lang];if(!per||typeof per!=="object")continue;
    var pv=per[String(ep)];if(pv==null)pv=per[String(ep).padStart?String(ep).padStart(2,"0"):ep];if(pv==null)pv=per["0"+ep];
    if(pv==null)continue;
    if(typeof pv==="string"){pushRows(out,seen,"direct",lang,pv,0);continue}
    if(typeof pv!=="object")continue;
    var hosts=Object.keys(pv);hosts.sort(function(a,b){return hostRank(a)-hostRank(b)});
    for(var h=0;h<hosts.length;h++){var host=hosts[h],v=pv[host];if(v==null)continue;
      if(typeof v==="string"||typeof v==="number"){var u=mediaValue(v);if(u)pushRows(out,seen,host,lang,u,0)}
      else pushRows(out,seen,host,lang,v,0);
    }
  }
  if(srcTitle)for(var z=0;z<out.length;z++)out[z].sourceEpisodeTitle=srcTitle;
  return out.slice(0,160)}
function langLabel(v){var x=s(v).toLowerCase();if(x==="vf"||x==="vff"||x==="vfq"||x==="default"||x==="truefrench")return"VF";if(x.indexOf("vostfr")>=0)return"VOSTFR";if(x==="vo"||x.indexOf("vo")===0)return"VO";return x?x.toUpperCase():"VO"}
function hostLabel(v){var x=s(v).toLowerCase();if(x.indexOf("vidzy")>=0)return"Vidzy";if(x.indexOf("uqload")>=0)return"Uqload";if(x.indexOf("voe")>=0)return"Voe";if(x.indexOf("netu")>=0||x.indexOf("kakaflix")>=0)return"Netu";if(x.indexOf("premium")>=0)return"FSVID";if(x.indexOf("fsvid")>=0)return"FSVID";if(x.indexOf("dood")>=0||x.indexOf("playmogo")>=0)return"Dood";if(x.indexOf("filmoon")>=0)return"Filmoon";if(x==="mov"||x.indexOf("moviez")>=0)return"Moviez";return x?x.toUpperCase():"Direct"}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
async function checkHls(url,ref){var r=await get(url,ref,"application/vnd.apple.mpegurl,application/x-mpegURL,*/*",Math.min(c.timeout,7000));if(!r)return null;if(!/^#EXTM3U/m.test(r.text||""))return null;return{url:r.url||url,text:r.text}}
async function moviez(page,lang,q){var p=await get(page,"https://api.moviez.ac/","text/html,application/xhtml+xml,*/*",c.timeout);if(!p)return null;var m=/window\.P2\s*=\s*(\{[\s\S]*?\})\s*;/i.exec(p.text||"");if(!m)return null;var tok="";try{var obj=JSON.parse(m[1]);tok=s(obj&&obj.t)}catch(_e){}if(!tok)return null;var api=await postJson("https://api.moviez.ac/api/v2/stream",{t:tok},p.url,c.timeout);if(!api)return null;var data=null;try{data=JSON.parse(api.text||"")}catch(_e2){}var hls=s(data&&data.hls);if(!/^https?:\/\//i.test(hls))return null;var ok=await checkHls(hls,p.url);if(!ok)return null;var stream={name:"Frenchstream | Moviez",title:"Frenchstream | Moviez ["+langLabel(lang)+"]",provider:"frenchstream",isDirect:true,quality:quality(ok.text),language:langLabel(lang),url:ok.url,headers:{"User-Agent":c.ua,"Referer":p.url,"Origin":"https://api.moviez.ac","Accept":"*/*"},__nuvioCoreMediaProofV1:{url:ok.url,kind:"hls"}};if(q.type!=="movie"){stream.season=q.season;stream.episode=q.episode}return stream}
async function otherPlayer(row,ref,q){try{
  var blockingHost=!!(g&&g.__nuvioNonBlockingNativeFetchV1!==true&&typeof g.__native_fetch==="function");
  var found=await mhResolveEmbedAll(row.url,ref,{host:row.host,timeout:Math.min(c.timeout,c.hosterTimeout||5000),parentRef:ref,maxResults:blockingHost?1:c.maxStreams});
  if(!found||!found.length)return [];
  var label=hostLabel(row.host),out=[];
  for(var i=0;i<found.length&&i<c.maxStreams;i++){
    var got=found[i];if(!got||!got.url)continue;
    var st={name:"Frenchstream | "+label,title:"Frenchstream | "+label+" ["+langLabel(row.lang)+"]",provider:"frenchstream",isDirect:true,quality:quality(got.text),language:langLabel(row.lang),url:got.url,headers:{"User-Agent":c.ua,"Referer":got.referer||row.url,"Accept":"*/*"},__nuvioCoreMediaProofV1:{url:got.url,kind:got.kind==="hls"?"hls":"mp4"}};
    if(q.type!=="movie"){st.season=q.season;st.episode=q.episode;if(row.sourceEpisodeTitle)st.sourceEpisodeTitle=row.sourceEpisodeTitle}
    out.push(st);
  }
  return out;
}catch(_e){return []}}
function blockingHosterRank(row){var h=s(row&&row.host).toLowerCase();if(h.indexOf("uqload")>=0)return 0;if(h.indexOf("voe")>=0)return 1;if(h==="mov"||h.indexOf("moviez")>=0)return 2;if(h.indexOf("vidzy")>=0)return 3;if(h.indexOf("dood")>=0||h.indexOf("playmogo")>=0)return 4;if(h.indexOf("premium")>=0||h.indexOf("fsvid")>=0)return 6;return 5}
async function resolveRows(rows,ref,q){
  var limit=Math.min(rows.length,40),next=0,results=new Array(limit),out=[],seen={};
  if(!limit)return out;
  var blockingHost=!!(g&&g.__nuvioNonBlockingNativeFetchV1!==true&&typeof g.__native_fetch==="function");
  var order=rows;
  if(blockingHost)order=rows.slice().sort(function(a,b){return blockingHosterRank(a)-blockingHosterRank(b)||rows.indexOf(a)-rows.indexOf(b)});
  var started=Date.now(),firstResultAt=0,softMs=Math.max(1000,Math.min(Number(c.softCollectMs||20000),30000)),blockingMs=Math.max(500,Math.min(Number(c.blockingCollectMs||500),12000)),blockingMax=Math.max(1,Math.min(Number(c.blockingMaxStreams||3),8)),blockingWallMs=Math.max(3000,Math.min(Number(c.blockingWallMs||25000),35000)),stopped=false,remaining=limit,done=false,resolveRun=null;
  var completion=new Promise(function(resolve){resolveRun=resolve});
  function finish(){if(done)return;done=true;if(typeof resolveRun==="function")resolveRun()}
  function countResults(){var n=0;for(var z=0;z<limit;z++)if(results[z]&&results[z].length)n+=results[z].length;return n}
  async function worker(){
    while(!stopped){
      var i=next++;if(i>=limit)return;
      var row=order[i];
      if(blockingHost){
        if(countResults()>0&&blockingHosterRank(row)>=3){stopped=true;finish();return}
        if(Date.now()-started>=blockingWallMs){stopped=true;finish();return}
      }
      try{
        if(row.host==="mov"||/moviez/i.test(row.host)){var one=await moviez(row.url,row.lang,q);results[i]=one?[one]:[]}
        else results[i]=await otherPlayer(row,ref,q);
      }catch(_e){results[i]=[]}
      remaining--;
      if(remaining<=0){finish();return}
      var foundCount=countResults();
      if(foundCount>0&&!firstResultAt)firstResultAt=Date.now();
      if(blockingHost){
        if(Date.now()-started>=blockingWallMs){stopped=true;finish();return}
        if(foundCount>0&&(Date.now()-firstResultAt>=blockingMs||foundCount>=blockingMax)){stopped=true;finish();return}
      }else if(foundCount>0&&Date.now()-started>=softMs){stopped=true;finish();return}
    }
  }
  var workers=[],conc=blockingHost?1:Math.min(8,limit);
  for(var w=0;w<conc;w++)workers.push(worker());
  await completion;
  stopped=true;
  for(var r=0;r<limit&&out.length<c.maxStreams;r++){
    var list=results[r]||[];
    for(var k=0;k<list.length&&out.length<c.maxStreams;k++){
      var st=list[k];if(!st||!st.url)continue;
      var key=s(st.url);
      if(seen[key])continue;seen[key]=1;out.push(st);
    }
  }
  return out}
async function searchIds(base,tag){var sr=await get(base+"/index.php?do=xfsearch&xfname=tagz&xf="+encodeURIComponent(tag),base+"/","text/html,*/*",c.timeout);return sr?idsFrom(sr.text):[]}
async function MOV(base,q){var tag="f-"+q.tmdbId,ids=await searchIds(base,tag);for(var i=0;i<ids.length;i++){var api=await get(base+"/engine/ajax/film_api.php?id="+encodeURIComponent(ids[i]),base+"/index.php?newsid="+ids[i],"application/json,text/plain,*/*",c.timeout);if(!api)continue;var d=null;try{d=JSON.parse(api.text||"")}catch(_e){}if(!d||s(d.meta&&d.meta.tagz)!==tag)continue;var rows=movieRows(d);var got=await resolveRows(rows,api.url,q);if(got.length)return got}return[]}
async function TVTAG(base,q,tag){var sr=await get(base+"/engine/ajax/get_seasons.php?serie_tag="+encodeURIComponent(tag)+"&news_id=0",base+"/","application/json,text/plain,*/*",c.timeout);if(!sr)return[];var list=null;try{list=JSON.parse(sr.text||"")}catch(_e){}var sid=seasons(list,q.season);if(!sid)return[];var ep=await get(base+"/data/eps_"+encodeURIComponent(sid)+".txt?v="+Math.floor(Date.now()/30000),base+"/index.php?newsid="+encodeURIComponent(sid),"application/json,text/plain,*/*",c.timeout);var d=null;if(ep){try{d=JSON.parse(ep.text||"")}catch(_e2){}}if(!d){var fb=await get(base+"/engine/ajax/ep-data.php?id="+encodeURIComponent(sid),base+"/index.php?newsid="+encodeURIComponent(sid),"application/json,text/plain,*/*",c.timeout);if(fb){try{var raw=JSON.parse(fb.text||"");d=raw&&raw.data?raw.data:raw}catch(_e3){}}}return d?await resolveRows(tvRows(d,q.episode),ep?ep.url:base+"/",q):[]}
async function TV(base,q){var direct=await TVTAG(base,q,"s-"+q.tmdbId);if(direct.length)return direct;var md=await meta(q),want=title(md);if(!want)return[];var sr=await get(base+"/?do=search&subaction=search&story="+encodeURIComponent(want),base+"/","text/html,*/*",c.timeout);if(!sr)return[];var ids=idsFrom(sr.text);for(var i=0;i<ids.length;i++){var page=await get(base+"/index.php?newsid="+ids[i],sr.url,"text/html,*/*",c.timeout);if(!page)continue;var tm=/xfname=tagz&xf=(s-\d+)/i.exec(page.text||"");if(!tm)continue;var rows=await TVTAG(base,q,tm[1]);if(rows.length)return rows}return[]}
async function resolve(args){var q=req(args);if(q===null)return null;if(!q||!q.tmdbId)return[];for(var i=0;i<c.bases.length;i++){var base=c.bases[i].replace(/\/+$/,""),x=q.type==="movie"?await MOV(base,q):await TV(base,q);if(x.length)return x}return[]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"frenchstream",resolve:resolve}}catch(_e){}
/* MULTIHOST_HELPER_ANCHOR */
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    raw_bases = cfg.get("bases") if isinstance(cfg.get("bases"), list) else [
        cfg.get("base_url") or cfg.get("base") or "https://fs11.site",
        "https://fs16.lol",
        "https://fs27.lol",
    ]
    payload = {
        "bases": [str(v).rstrip("/") for v in raw_bases if str(v).strip()],
        "ua": str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"),
        "maxStreams": max(1, min(int(cfg.get("max_streams") or 40), 40)),
        "hosterTimeout": int(cfg.get("hoster_timeout_ms") or 5000),
        "timeout": int(cfg.get("timeout_ms") or 8000),
        "softCollectMs": max(1000, min(int(cfg.get("soft_collect_ms") or 20000), 30000)),
        "blockingCollectMs": max(1000, min(int(cfg.get("blocking_collect_ms") or 500), 12000)),
        "blockingMaxStreams": max(1, min(int(cfg.get("blocking_max_streams") or 3), 8)),
        "blockingWallMs": max(3000, min(int(cfg.get("blocking_wall_ms") or 25000), 35000)),
    }
    wrapper = WRAPPER.replace("/* MULTIHOST_HELPER_ANCHOR */", multihost.JS)
    wrapper = wrapper.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "marker": MARKER,
            "runtime": payload,
            "movieIdentity": "f-{tmdbId}",
            "tvIdentity": "s-{tmdbId}",
            "playerPriority": ["mov", "vidzy", "uqload", "voe", "netu", "premium", "fsvid", "dood", "filmoon"],
            "multiHosterDiscovery": "dynamic API keys, all languages, every distinct source URL preserved",
            "hostExtractors": ["moviez", "voe-json", "vidzy-fsvid-xor", "uqload-packed", "dood-pass-md5", "mixdrop", "nested-iframe", "direct-hls-mp4", "base64-obfuscated"],
            "terminal": "2xx + EXTM3U or video proof",
            "fixtureHardcodes": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
