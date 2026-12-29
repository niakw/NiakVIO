#!/usr/bin/env python3
"""French-Anime runtime: resolve the real French-Anime catalogue page through its Wayback snapshot, then unpack its Uqload HLS stream."""
from __future__ import annotations

import json
from typing import Any
from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.FRENCH-ANIME.WAYBACK.UQLOAD.RUNTIME.V1"
MARKER = "NIAKVIO_FRENCH_ANIME_WAYBACK_UQLOAD_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_FRENCH_ANIME_WAYBACK_UQLOAD_RUNTIME_V1 */
;(function(g,c){
"use strict";
function s(v){return String(v==null?"":v).trim()}
function ent(v){return s(v).replace(/&quot;/g,'"').replace(/&#039;|&#39;/g,"'").replace(/&lt;/g,"<").replace(/&gt;/g,">").replace(/&amp;/g,"&").replace(/\\\//g,"/")}
function slug(v){return s(v).toLowerCase().normalize("NFD").replace(/[\u0300-\u036f]/g,"").replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")}
function sleep(ms){return new Promise(function(r){setTimeout(r,ms)})}
function hdr(accept,referer){return {"User-Agent":c.userAgent,"Accept":accept||"*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7","Referer":referer||c.site+"/"}}
function ahdr(accept){return {"User-Agent":c.userAgent,"Accept":accept||"text/html,application/xhtml+xml,*/*","Sec-Fetch-Mode":"cors","Sec-Fetch-Dest":"empty","Sec-Fetch-Site":"cross-site"}}
function altArchive(base){var a=s(base),u;try{u=new URL(a)}catch(_e){return a}var h=u.hostname.toLowerCase();if(h==="web.archive.org"||h.slice(-16)===".web.archive.org"){u.hostname="wayback.archive.org";return u.toString().replace(/\/+$/,"")}if(h==="wayback.archive.org"||h.slice(-20)===".wayback.archive.org"){u.hostname="web.archive.org";return u.toString().replace(/\/+$/,"")}return a}
function archiveBases(){var out=[],seen={},a=s(c.archive).replace(/\/+$/,"");function add(v){if(v&&!seen[v]){seen[v]=1;out.push(v)}}var https=/^https:/i.test(a)?a:a.replace(/^http:/i,"https:");add(https);add(altArchive(https));add(https.replace(/^https:/i,"http:"));return out}
function snapshotTargets(){var out=[],bases=archiveBases(),modes=["oe_","if_"];for(var m=0;m<modes.length;m++)for(var b=0;b<bases.length;b++)out.push({mode:modes[m],base:bases[b]});return out}
function translateUrl(target){return "https://translate.google.com/translate?sl=fr&tl=en&u="+encodeURIComponent(target)}
function archiveOffline(text){return /Internet Archive:\s*Temporarily Offline|Oops\.\.\. Request Timeout/i.test(text||"")}
function deadlineLeft(){try{var d=Number(g.__nuvioProviderDeadlineMs||0);return d>0?d-Date.now():60000}catch(_e){return 60000}}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},Math.max(1000,ms));return ctrl.signal}}catch(_e){}return undefined}
function seasonNumber(v){if(v===null||v===undefined||v==="")return 1;var n=Number(v);return Number.isInteger(n)&&n>=0?n:1}
async function fetchText(url,opts,ms){
 opts=opts||{};var left=deadlineLeft();if(left<1200)return null;
 var init=Object.assign({},opts);init.signal=timeoutSignal(Math.min(Number(ms)||9000,Math.max(1000,left-1500),10800));
 try{var r=await g.fetch(url,init);if(!r)return null;var text=await r.text();return {ok:!!r.ok,status:Number(r.status||0),text:text||""}}catch(_e){return null}
}
function argsOf(a){
 var first=a&&a[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var md=(obj&&(obj.tmdbMetadata||obj.metadata))||ctx.tmdbMetadata||ctx.fixtureMetadata||{};
 if(md&&md.state==="ok"&&md.metadata)md=md.metadata;
 if(!md||typeof md!=="object")md={};
 var semantic=s((obj&&obj.semanticType)||ctx.semanticType||"").toLowerCase();
 var type=s((obj&&(obj.canonicalMediaType||obj.mediaType||obj.type))||ctx.canonicalMediaType||ctx.mediaType||(a&&a[1])||semantic||"").toLowerCase();
 if(semantic==="anime")type="anime";
 var title=s((obj&&(obj.title||obj.name))||md.title||md.name||ctx.title||"");
 var orig=s((obj&&(obj.original_title||obj.original_name))||md.original_title||md.original_name||"");
 var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||ctx.tmdbId||first||"").replace(/^tmdb:/i,"").split(":")[0];
 var season=(obj&&obj.season!=null)?obj.season:(a&&a[2]!=null?a[2]:ctx.season);
 var episode=(obj&&obj.episode!=null)?obj.episode:(a&&a[3]!=null?a[3]:ctx.episode);
 return {id:id,type:type,title:title,originalTitle:orig,season:seasonNumber(season),episode:Number(episode)||1};
}
async function meta(q){
 if(q.title)return q;
 try{if(typeof _tmdb==="function"){var m=await _tmdb(q.id,"tv");if(m&&typeof m==="object"){q.title=s(m.title||m.name||m.original_title||m.original_name||(m.aliases&&m.aliases[0])||"");if(!q.originalTitle)q.originalTitle=s(m.original_title||m.original_name||"")}}}catch(_e){}
 if(!q.title){try{var ctx=g.__nuvioMediaContext||{},md=ctx.tmdbMetadata||ctx.fixtureMetadata||{};if(md&&md.state==="ok"&&md.metadata)md=md.metadata;q.title=s(md.title||md.name||md.original_title||md.original_name||"")}catch(_e2){}}
 return q;
}
function termsFor(q){
 var out=[],seen={};
 function add(t){t=slug(t);if(t.length>=3&&!seen[t]){seen[t]=1;out.push(t)}}
 var main=s(q.title),alt=s(q.originalTitle);
 var base=main.split(/[:\-–—(]/)[0];add(base);add(main);
 if(alt&&/^[\x20-\x7E]+$/.test(alt))add(alt);
 var toks=slug(base).split("-").filter(function(v){return v.length>=2});
 for(var n=Math.min(toks.length,4);n>=2;n--)add(toks.slice(0,n).join("-"));
 return out;
}
function parseCdx(text){
 var out=[];try{var j=JSON.parse(text);if(!Array.isArray(j))return out;for(var i=0;i<j.length;i++){var r=j[i];if(!Array.isArray(r))continue;var ts=s(r[0]),u=s(r[1]);if(!/^\d{14}$/.test(ts))continue;if(u.indexOf("french-anime.com/animes-vf/")<0)continue;out.push({ts:ts,url:u})}}catch(_e){}
 return out;
}
async function cdxGet(query,tries,timeoutMs){
 for(var i=0;i<tries;i++){
  if(deadlineLeft()<3500)break;
  var base=i%2===0?c.archive:altArchive(c.archive);
  var url=base+"/cdx/search/cdx?"+query;
  var res=await fetchText(url,{redirect:"follow",headers:ahdr("application/json,text/plain,*/*")},timeoutMs||9000);
  if(res&&res.ok&&res.text&&!archiveOffline(res.text))return {rows:parseCdx(res.text)};
  if(res&&res.status>=400&&res.status<500&&res.status!==429&&res.status!==408)break;
  await sleep(250);
 }
 return null;
}
async function lookup(term){
 for(var d=1;d<=9;d++){
  if(deadlineLeft()<5000)break;
  var wild=encodeURIComponent("french-anime.com/animes-vf/"+d+"*").replace(/\*/g,"%2A");
  var q="url="+wild+"&output=json&filter="+encodeURIComponent("original:.*"+term+".*")+"&filter=statuscode:200&fl=timestamp,original&limit=-1";
  var res=await cdxGet(q,2,6000);
  if(res&&res.rows&&res.rows.length)return res.rows;
 }
 return [];
}
async function latestRow(url){
 var q="url="+encodeURIComponent(url.replace(/^https?:\/\//i,""))+"&output=json&filter=statuscode=200&fl=timestamp,original&limit=-1";
 var res=await cdxGet(q,2,7000);
 if(res&&res.rows&&res.rows.length)return res.rows[res.rows.length-1];
 return null;
}
function scoreRow(row,q,term){
 var sl=row.url.toLowerCase().split("/").pop().replace(/\.html.*$/,""),score=0;
 if(sl.indexOf(term)>=0)score+=120;else score-=20;
 var toks=slug(q.title).split("-").filter(function(v){return v.length>=3});
 for(var i=0;i<toks.length;i++)if(sl.indexOf(toks[i])>=0)score+=6;
 if(q.season>1){if(sl.indexOf("saison-"+q.season)>=0||sl.indexOf("season-"+q.season)>=0)score+=25;else if(/(saison|season)-\d/.test(sl))score-=12}
 else if(/(saison|season)-([2-9]|\d{2})/.test(sl))score-=18;
 return score;
}
async function readSnapshot(rows,q,term){
 rows=rows.slice().sort(function(a,b){var d=scoreRow(b,q,term)-scoreRow(a,q,term);if(d)return d;return b.ts.localeCompare(a.ts)});
 var tried={},targets=snapshotTargets();
 for(var i=0;i<rows.length&&i<3;i++){
  var row=rows[i],key=row.ts+"|"+row.url;if(tried[key])continue;tried[key]=1;
  var primary=targets[0].base+"/web/"+row.ts+"oe_/"+row.url;
  var cands=[];
  for(var t=0;t<targets.length&&t<3;t++)cands.push({url:targets[t].base+"/web/"+row.ts+targets[t].mode+"/"+row.url,kind:"archive"});
  cands.push({url:translateUrl(primary),kind:"translate"});
  for(var ci=0;ci<cands.length;ci++){
   var cand=cands[ci];
   if(deadlineLeft()<3500)return null;
   var res=await fetchText(cand.url,{redirect:"follow",headers:ahdr("text/html,application/xhtml+xml,*/*")},cand.kind==="translate"?10000:9500);
   if(res&&res.ok&&res.text&&!archiveOffline(res.text)&&/<div[^>]*class=["'][^"']*\beps\b/i.test(res.text))return {html:res.text,row:row};
   await sleep(250);
  }
 }
 return null;
}
function episodeMap(html){
 var m=/<div[^>]*class=["'][^"']*\beps\b[^"']*["'][^>]*>([\s\S]*?)<\/div>/i.exec(html||"");if(!m)return {};
 var raw=ent(m[1]),parts=raw.split(/\s+(?=\d+\s*!)/),out={};
 for(var i=0;i<parts.length;i++){
  var pm=/^\s*(\d+)\s*!\s*([\s\S]*?)\s*$/.exec(parts[i]);if(!pm)continue;
  var n=Number(pm[1]),urls=s(pm[2]).split(",").map(function(u){u=u.replace(/^["']|["']$/g,"").trim();return u.indexOf("//")===0?"https:"+u:u}).filter(function(u){return /^https?:\/\//i.test(u)});
  if(n&&urls.length)out[n]=urls;
 }
 return out;
}
function key(n,radix){var chars="0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ";if(n<radix)return chars.charAt(n);return key(Math.floor(n/radix),radix)+chars.charAt(n%radix)}
function jsstr(src,pos){
 while(pos<src.length&&/\s/.test(src.charAt(pos)))pos++;
 var q=src.charAt(pos);if(q!=="'"&&q!=='"')return null;
 var out="",i=pos+1;
 for(;i<src.length;i++){
  var ch=src.charAt(i);if(ch===q)return {v:out,p:i+1};
  if(ch==="\\"&&i+1<src.length){i++;var e=src.charAt(i);out+=e==="n"?"\n":e==="r"?"\r":e==="t"?"\t":e}else out+=ch;
 }
 return null;
}
function unpack(src){
 var mark="eval(function(p,a,c,k,e,d)",st=src.indexOf(mark);if(st<0)return src;
 var call=src.indexOf("}(",st);if(call<0)return src;
 var p=jsstr(src,call+2);if(!p)return src;
 var pos=p.p;while(pos<src.length&&/\s/.test(src.charAt(pos)))pos++;if(src.charAt(pos)!==",")return src;
 var mm=/^\s*(\d+)\s*,\s*(\d+)\s*,/.exec(src.slice(pos+1));if(!mm)return src;
 var radix=Number(mm[1]),count=Number(mm[2]);pos=pos+1+mm[0].length;
 var w=jsstr(src,pos);if(!w)return src;
 var vals=w.v.split("|"),dict={};for(var n=count-1;n>=0;n--){var k=key(n,radix);dict[k]=(n<vals.length&&vals[n])?vals[n]:k}
 return p.v.replace(/\b\w+\b/g,function(x){return Object.prototype.hasOwnProperty.call(dict,x)?dict[x]:x});
}
function decodeUrls(text){
 var expanded=ent(text),last="";
 for(var i=0;i<3&&expanded!==last;i++){last=expanded;var u=unpack(expanded);if(u!==expanded)expanded+="\n"+u;else break}
 var out=[],seen={},re=/https?:\/\/[^\s"'<>\\]+\.m3u8[^\s"'<>\\]*/gi,m;
 while((m=re.exec(expanded))!==null){var u=m[0].replace(/[),;\]]+$/g,"");if(!seen[u]){seen[u]=1;out.push(u)}}
 return out;
}
function uqEmbedVariants(url){
 var out=[],seen={};
 function add(u){if(u&&!seen[u]){seen[u]=1;out.push(u)}}
 add(url);
 var m=/^https?:\/\/[^\/]+(\/embed-[A-Za-z0-9_-]+\.html)/i.exec(url);
 if(m){var p=m[1];add("https://uqload.vc"+p);add("https://uqload.bz"+p);add("https://uqload.com"+p)}
 return out;
}
async function resolveUq(embedUrl){
 var cands=uqEmbedVariants(embedUrl);
 for(var i=0;i<cands.length;i++){
  var er=await fetchText(cands[i],{redirect:"follow",headers:hdr("text/html,application/xhtml+xml,*/*","https://uqload.vc/")},7000);
  if(!er||!er.ok)continue;
  var html=er.text;if(html.length<800||/File is no longer available|expired or has been deleted/i.test(html))continue;
  var xs=decodeUrls(html);
  for(var k=0;k<xs.length&&k<3;k++){
   var mediaUrl=xs[k];
   var vr=await fetchText(mediaUrl,{redirect:"follow",headers:hdr("application/vnd.apple.mpegurl,application/x-mpegURL,*/*","https://uqload.vc/")},7000);
   if(vr&&vr.ok&&/^#EXTM3U/.test(vr.text))return {url:mediaUrl};
  }
 }
 return null;
}
async function resolve(a){
 var q=argsOf(a);if(!q)return [];if(q.type==="movie")return [];q=await meta(q);if(!q.title)return [];
 var terms=termsFor(q);
 for(var ti=0;ti<terms.length;ti++){
  if(deadlineLeft()<6000)break;
  var term=terms[ti],rows=await lookup(term);if(!rows.length)continue;
  var snap=await readSnapshot(rows,q,term);if(!snap)continue;
  var eps=episodeMap(snap.html),urls=eps[q.episode];if(!urls)continue;
  var uq=urls.filter(function(u){return /uqload\./i.test(u)});
  for(var i=0;i<uq.length;i++){
   var res=await resolveUq(uq[i]);if(!res)continue;
   var lang=/vostfr/i.test(snap.row.url)?"VOSTFR":/-vf(?:\.html|$)|vf-/i.test(snap.row.url)?"VF":"VOSTFR";
   return [{name:"French-Anime | Uqload",title:"French-Anime | Uqload",url:res.url,quality:"HD",language:lang,headers:hdr("application/vnd.apple.mpegurl,application/x-mpegURL,*/*","https://uqload.vc/"),provider:"french-anime",isDirect:true}];
  }
 }
 return [];
}
function install(x,k){if(!x||typeof x[k]!=="function"||x[k].__niakvioFrenchAnimeWaybackRuntimeV1)return false;var native=x[k];var w=async function(){var out=[];try{out=await resolve(arguments)}catch(_e){out=[]}if(out&&out.length)return out;return await native.apply(this,arguments)};w.__niakvioFrenchAnimeWaybackRuntimeV1=true;x[k]=w;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")||install(module.exports,"streams")}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''

def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "site": str(cfg.get("site") or "https://french-anime.com").rstrip("/"),
        "archive": str(cfg.get("archive") or "https://web.archive.org").rstrip("/"),
        "userAgent": str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"),
        "playbackUserAgent": str(cfg.get("playback_user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/159.0.0.0 Safari/537.36"),
        "retryMs": int(cfg.get("retry_ms") or 1200),
    }
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":"))),
        data={
            "runtime": payload,
            "identity": "tmdb-direct",
            "catalogueRoute": "wayback-cdx french-anime /animes-vf/* -> archived DLE .eps -> Uqload packed HLS",
            "legacyExecutableSeed": False,
        },
    )

if __name__ == "__main__":
    raise SystemExit("patch module only")
