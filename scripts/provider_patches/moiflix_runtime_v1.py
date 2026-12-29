#!/usr/bin/env python3
"""Moiflix live runtime adapter (moiflix.fans catalogue -> xtremestream cast HLS).

Moiflix embeds its historical sources through lecteur1.xtremestream.xyz.  The
player page exposes an XSFTK boot tuple (data id + vt); the castmaster endpoint
returns a standard HLS master playlist once the per-session castsign token has
been issued.  Recent titles on emmmmbed are skipped because they stay behind an
interactive Turnstile gate.
"""
from __future__ import annotations
import json
from typing import Any
from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.MOIFLIX.RUNTIME.V1"
MARKER = "NIAKVIO_MOIFLIX_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_MOIFLIX_RUNTIME_V1 */
;(function(g,c){
"use strict";
function s(v){return String(v==null?"":v).trim()}
function decode(v){return s(v).replace(/&amp;/g,"&").replace(/&#038;/g,"&").replace(/&quot;/g,'"').replace(/&#39;/g,"'").replace(/&#x2F;/g,"/")}
function stripTags(v){var src=String(v==null?"":v),low=src.toLowerCase(),out="",i=0;while(i<src.length){if(src.charAt(i)!=="<"){out+=src.charAt(i);i++;continue}if(low.slice(i,i+7)==="<script"){var cs=low.indexOf("</script",i+7);if(cs<0)break;var es=src.indexOf(">",cs+8);i=es<0?src.length:es+1;out+=" ";continue}if(low.slice(i,i+6)==="<style"){var ct=low.indexOf("</style",i+6);if(ct<0)break;var et=src.indexOf(">",ct+7);i=et<0?src.length:et+1;out+=" ";continue}var end=src.indexOf(">",i+1);if(end<0){out+=src.slice(i);break}out+=" ";i=end+1}return out.replace(/\s+/g," ")}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function seasonNumber(v){if(v===null||v===undefined||v==="")return 1;var n=Number(v);return Number.isInteger(n)&&n>=0?n:1}
function score(source,targets){
 var ns=norm(source);if(!ns)return 0;var best=0;
 for(var i=0;i<targets.length;i++){
  var nt=norm(targets[i]);if(!nt)continue;
  if(ns===nt)return 100;
  if(ns.indexOf(nt)>=0||nt.indexOf(ns)>=0)best=Math.max(best,80);
  var ts=ns.split(" "),tt=nt.split(" "),all=true;
  for(var j=0;j<tt.length;j++){if(ts.indexOf(tt[j])<0){all=false;break}}
  if(all)best=Math.max(best,70);
 }
 return best;
}
function args(a){
 var f=a[0],o=f&&typeof f==="object"&&!Array.isArray(f)?f:null,ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
 var md=(o&&(o.tmdbMetadata||o.metadata))||ctx.tmdbMetadata||ctx.fixtureMetadata||null;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;md=md&&typeof md==="object"?md:{};
 var t=s((o&&(o.canonicalMediaType||o.mediaType||o.type))||ctx.canonicalMediaType||a[1]||"movie").toLowerCase();
 var date=s(md.release_date||md.first_air_date||md.year);
 var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||ctx.tmdbId||f).replace(/^tmdb:/i,"").split(":")[0];
 return {id:id,type:t==="movie"?"movie":"tv",season:seasonNumber((o&&o.season)!=null?o.season:a[2]),episode:Number((o&&o.episode)!=null?o.episode:a[3])||1,
   title:s(md.title||md.name||""),originalTitle:s(md.original_title||md.original_name||""),year:date.slice(0,4)};
}
function headers(extra){
 var h={"Accept":"text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.8","User-Agent":c.userAgent};
 if(extra)for(var k in extra)h[k]=extra[k];return h;
}
function cards(html){
 var out=[],re=/<div class="list-caption">([\s\S]*?)<\/div>/g,m;
 while((m=re.exec(html))){
  var block=m[1];
  var a=block.match(/href="(https:\/\/moiflix\.fans\/(movie|show)\/[A-Za-z0-9]+)"[^>]*class="list-title"[^>]*>([\s\S]*?)<\/a>/i);
  if(!a)continue;
  var names=[decode(stripTags(a[3]))];
  var cr=/class="list-category"[^>]*>([\s\S]*?)<\/a>/gi,cm;
  while((cm=cr.exec(block))){var nm=decode(stripTags(cm[1]));if(nm&&names.indexOf(nm)<0)names.push(nm)}
  out.push({url:a[1],kind:a[2].toLowerCase(),names:names});
 }
 return out;
}
async function search(term,q){
 try{
  var r=await g.fetch(c.base+"/search/"+encodeURIComponent(term),{method:"GET",headers:headers({Referer:c.base+"/"})});
  if(!r||!r.ok)return null;
  var list=cards(await r.text()),want=q.type==="movie"?"movie":"show",best=null,bestScore=0;
  for(var i=0;i<list.length;i++){
   var it=list[i];if(it.kind!==want)continue;
   var sc=0;for(var j=0;j<it.names.length;j++)sc=Math.max(sc,score(it.names[j],[q.title,q.originalTitle]));
   if(sc>=70&&(!best||sc>bestScore)){best=it;bestScore=sc;if(sc===100)break}
  }
  return best;
 }catch(_e){return null}
}
async function embedIds(pageUrl){
 try{
  var r=await g.fetch(pageUrl,{headers:headers({Referer:c.base+"/"})});if(!r||!r.ok)return [];
  var html=await r.text(),ids=[],seen={},m,re=/data-embed=["'](\d+)["']/gi;
  while((m=re.exec(html))){if(!seen[m[1]]){seen[m[1]]=1;ids.push(m[1])}}
  return ids;
 }catch(_e){return []}
}
async function embedIframe(id,pageUrl){
 try{
  var body="id="+encodeURIComponent(id)+"&self="+encodeURIComponent(id);
  var r=await g.fetch(c.base+"/ajax/embed",{method:"POST",headers:headers({"Content-Type":"application/x-www-form-urlencoded; charset=UTF-8","X-Requested-With":"XMLHttpRequest","Origin":c.base,"Referer":pageUrl}),body:body});
  if(!r||!r.ok)return "";
  var html=await r.text(),m=html.match(/<iframe[^>]+src=["']([^"']+)["']/i);return m?decode(m[1]):"";
 }catch(_e){return ""}
}
async function xsResolve(src){
 try{
  if(!/^https:\/\/lecteur1\.xtremestream\.xyz\/player\//i.test(src))return "";
  var dm=src.match(/[?&]data=([A-Za-z0-9]+)/i);if(!dm)return "";
  var data=dm[1],playerUrl="https://lecteur1.xtremestream.xyz/player/index.php?data="+data;
  var r=await g.fetch(playerUrl,{headers:headers({Accept:"text/html,*/*",Referer:c.base+"/"})});
  if(!r||!r.ok)return "";
  var html=await r.text(),bm=html.match(/XSFTK\.boot\(\s*["']([A-Za-z0-9]+)["']\s*,\s*["']([^"']+)["']/i);
  if(!bm)return "";
  var dataId=bm[1],vt=bm[2],api="https://lecteur1.xtremestream.xyz/player/proto_api.php";
  var xh={"Accept":"*/*","Referer":playerUrl,"Origin":"https://lecteur1.xtremestream.xyz","X-XS-P":"1","User-Agent":c.userAgent};
  var r1=await g.fetch(api+"?data="+encodeURIComponent(dataId)+"&op=castsign&vt="+encodeURIComponent(vt),{headers:xh});
  if(!r1||!r1.ok)return "";
  var ct=s(await r1.text());
  if(!/^[A-Za-z0-9+\/=_-]+~[A-Za-z0-9.:_-]+$/.test(ct))return "";
  return "https://lecteur1.xtremestream.xyz/player/proto_api%2Ephp?data="+encodeURIComponent(dataId)+"&op=castmaster&vt="+encodeURIComponent(vt)+"&ct="+encodeURIComponent(ct);
 }catch(_e){return ""}
}
async function one(term,q){
 var hit=await search(term,q);if(!hit)return [];
 var pageUrl=hit.url;
 if(hit.kind==="show"){
  try{
   var r=await g.fetch(pageUrl,{headers:headers({Referer:c.base+"/"})});if(!r||!r.ok)return [];
   var html=await r.text(),needle="/season-"+q.season+"-episode-"+q.episode,re=/href="(https:\/\/moiflix\.fans\/episode\/[^"]+)"/gi,m,finalUrl="";
   while((m=re.exec(html))){if(m[1].toLowerCase().indexOf(needle)>=0){finalUrl=m[1];break}}
   if(!finalUrl)return [];pageUrl=finalUrl;
  }catch(_e){return []}
 }
 var ids=await embedIds(pageUrl);
 for(var i=0;i<ids.length;i++){
  var src=await embedIframe(ids[i],pageUrl);if(!src)continue;
  var url=await xsResolve(src);if(!url)continue;
  return [{name:"Moiflix - 1080p",title:q.title+(q.year?" ("+q.year+")":""),url:url,quality:"1080p",language:"VF",provider:"moiflix",
    headers:{"Referer":"https://lecteur1.xtremestream.xyz/","Origin":"https://lecteur1.xtremestream.xyz","X-XS-P":"1","User-Agent":c.playbackUserAgent}}];
 }
 return [];
}
async function resolve(a){
 var q=args(a);if(!/^\d+$/.test(q.id))return [];
 var terms=[],seen={};[q.title,q.originalTitle,q.title.replace(/[:\-–—]/g," ")].forEach(function(t){t=s(t);if(t&&!seen[t.toLowerCase()]){seen[t.toLowerCase()]=1;terms.push(t)}});
 for(var i=0;i<terms.length;i++){var rows=await one(terms[i],q);if(rows.length)return rows;}
 return [];
}
function install(x,k){if(!x||typeof x[k]!=="function"||x[k].__niakvioMoiflixRuntimeV1)return false;var native=x[k];var w=async function(){var out=[];try{out=await resolve(arguments)}catch(_e){out=[]}if(out&&out.length)return out;return await native.apply(this,arguments)};w.__niakvioMoiflixRuntimeV1=true;x[k]=w;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")||install(module.exports,"streams")}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''
def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg=dict(options or {})
    payload={
      "base":str(cfg.get("base") or "https://moiflix.fans").rstrip("/"),
      "userAgent":str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"),
      "playbackUserAgent":str(cfg.get("playback_user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36")
    }
    return replace_managed_fix(text,MANAGED_FIX_ID,WRAPPER.replace("CONFIG_PLACEHOLDER",json.dumps(payload,ensure_ascii=False,separators=(",",":"))),data={"runtime":payload,"identity":"tmdb-direct","legacyExecutableSeed":False})
if __name__ == "__main__": raise SystemExit("patch module only")
