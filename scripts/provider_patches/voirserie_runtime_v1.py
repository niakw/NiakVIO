#!/usr/bin/env python3
"""VoirSerie live-mirror runtime adapter (voirserie.shop direct VOD catalogue)."""
from __future__ import annotations
import json
from typing import Any
from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.VOIRSERIE.RUNTIME.V1"
MARKER = "NIAKVIO_VOIRSERIE_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_VOIRSERIE_RUNTIME_V1 */
;(function(g,c){
"use strict";
function s(v){return String(v==null?"":v).trim()}
function decode(v){return s(v).replace(/&quot;/g,'"').replace(/&#0?39;/g,"'").replace(/&#0?38;|&amp;/gi,"&")}
function args(a){
 var f=a[0],o=f&&typeof f==="object"&&!Array.isArray(f)?f:null,ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
 var md=(o&&(o.tmdbMetadata||o.metadata))||ctx.tmdbMetadata||null;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;md=md&&typeof md==="object"?md:{};
 var t=s((o&&(o.canonicalMediaType||o.mediaType||o.type))||ctx.canonicalMediaType||a[1]||"movie").toLowerCase(),date=s(md.release_date||md.first_air_date||md.year);
 var raw=s((o&&(o.tmdbId||o.tmdb_id||o.id))||ctx.tmdbId||f).slice(0,0)+s((o&&(o.tmdbId||o.tmdb_id||o.id))||ctx.tmdbId||f).replace(/^tmdb:/i,"").split(":")[0];
 return {id:raw,type:t==="movie"?"movie":"tv",season:Number((o&&o.season)!=null?o.season:a[2])||0,episode:Number((o&&o.episode)!=null?o.episode:a[3])||0,title:s(md.title||md.name||"VoirSerie"),originalTitle:s(md.original_title||md.original_name||""),year:date.slice(0,4)};
}
function headers(extra){var h={"Accept":"text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.8","Origin":c.base,"Referer":c.base+"/","User-Agent":c.userAgent};if(extra)for(var k in extra)h[k]=extra[k];return h}
function wait(ms){return new Promise(function(r){setTimeout(r,ms)})}
async function fetchRetry(url,opts){
 for(var attempt=0;attempt<3;attempt++){
  try{
   var r=await g.fetch(url,opts);
   if(r&&(r.ok||(r.status!==429&&r.status!==408&&r.status<500)))return r;
  }catch(_e){}
  if(attempt<2){try{await wait(attempt===0?1200:2500)}catch(_e){}}
 }
 return null
}
async function search(term,q){
 try{
  var r=await fetchRetry(c.base+"/search-route",{method:"POST",headers:headers({"Content-Type":"application/json"}),body:JSON.stringify({host:c.host,locale:"fr",searchTerm:term})});
  if(!r||!r.ok)return null;
  var j=await r.json();var list=j&&Array.isArray(j.data)?j.data:[];
  var want=q.type==="movie"?"movie":"serie",alt=q.type==="movie"?"serie":"movie";
  for(var pass=0;pass<2;pass++)for(var i=0;i<list.length;i++){var it=list[i]||{};if(String(it.tmdb_id||"")!==String(q.id))continue;if((it.type||"")===(pass===0?want:alt))return it;}
  return null;
 }catch(_e){return null}
}
async function one(term,q){
 try{
  var hit=await search(term,q);if(!hit||!hit.slug)return [];
  var pageUrl=c.base+"/films/"+encodeURIComponent(hit.slug);
  var r=await fetchRetry(pageUrl,{headers:headers()});if(!r||!r.ok)return [];
  var html=await r.text(),m=html.match(/<video[^>]+src=["']([^"']+)["']/i);if(!m)return [];
  var url=decode(m[1]);if(!/^https:\/\/voirserie\.shop\/vod-movie\//i.test(url))return [];
  return [{name:"VoirSerie - 1080p",title:q.title+(q.year?" ("+q.year+")":""),url:url,quality:"1080p",language:"VF",headers:{"Referer":pageUrl,"Origin":c.base,"User-Agent":c.playbackUserAgent},provider:"voirserie"}];
 }catch(_e){return []}
}
async function resolve(a){
 var q=args(a);if(!/^\d+$/.test(q.id)||q.type!=="movie")return [];
 var terms=[],seen={};[q.title,q.originalTitle,q.title.replace(/[:\-–—]/g," ")].forEach(function(t){t=s(t);if(t&&!seen[t.toLowerCase()]){seen[t.toLowerCase()]=1;terms.push(t)}});
 for(var i=0;i<terms.length;i++){var rows=await one(terms[i],q);if(rows.length)return rows;}
 return [];
}
function install(x,k){if(!x||typeof x[k]!=="function"||x[k].__niakvioVoirserieRuntimeV1)return false;var native=x[k];var w=async function(){var out=[];try{out=await resolve(arguments)}catch(_e){out=[]}if(out&&out.length)return out;return await native.apply(this,arguments)};w.__niakvioVoirserieRuntimeV1=true;x[k]=w;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")||install(module.exports,"streams")}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''
def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg=dict(options or {})
    payload={
      "base":str(cfg.get("base") or "https://voirserie.shop").rstrip("/"),
      "host":str(cfg.get("host") or "voirserie.shop"),
      "userAgent":str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/161.0.69.0 Safari/537.36"),
      "playbackUserAgent":str(cfg.get("playback_user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/161.0.69.0 Safari/537.36")
    }
    return replace_managed_fix(text,MANAGED_FIX_ID,WRAPPER.replace("CONFIG_PLACEHOLDER",json.dumps(payload,ensure_ascii=False,separators=(",",":"))),data={"runtime":payload,"identity":"tmdb-direct","legacyExecutableSeed":False})
if __name__ == "__main__": raise SystemExit("patch module only")
