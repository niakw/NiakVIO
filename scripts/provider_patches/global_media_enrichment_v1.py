#!/usr/bin/env python3
"""Globally enrich embed/player rows with proven direct media and playback context.

The enrichment is intentionally bounded and does not transcode or proxy media.
When a provider returns a public player/embed page, Niakvio follows only a small
candidate graph, proves direct HLS/DASH/container media, and emits a direct row.
The direct row carries the same browser request context used to resolve it
(Referer, Origin, User-Agent and domain/path-scoped session cookies), so native
players do not lose information that was implicitly present inside the web
player. Cookies are ephemeral per source row and never shared between providers
or unrelated domains.

NuvioTV's native QuickJS Response can be text-oriented and lack arrayBuffer().
Opaque binary media therefore cannot rely only on body signatures. The resolver
also proves direct containers from trustworthy final response metadata
(Content-Type, Content-Disposition and final redirect URL) without consuming the
binary body. This preserves signed/one-shot media for the real native reader.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from provider_patch_blocks import has_managed_fix, render_managed_fix, replace_managed_fix
try:
    import multihost_player_resolution_v1 as multihost
except ModuleNotFoundError:
    from provider_patches import multihost_player_resolution_v1 as multihost

MARKER = "NUVIO_GLOBAL_MEDIA_ENRICHMENT_V1"
MANAGED_FIX_ID = "CORE.MEDIA_ENRICHMENT.V1"
SAFETY_MARKER = "NUVIO_GLOBAL_RUNTIME_MEDIA_SAFETY_V1"
SAFETY_MANAGED_START = "/* START NIAKVIO_FIX:CORE.RUNTIME_MEDIA_SAFETY.V4 */"


def _strip_existing_wrapper(text: str) -> str:
    old = text.find(f"/* {MARKER}:")
    if old < 0:
        return text
    call = text.find('})(typeof globalThis!=="undefined"?globalThis:this,', old)
    end = text.find(");", call) if call >= 0 else -1
    if call < 0 or end < 0:
        raise ValueError("unterminated global media enrichment wrapper")
    return (text[:old] + text[end + 2 :]).rstrip()


def _insert_before_runtime_safety(text: str, wrapper: str) -> str:
    """Keep recovery/enrichment inside the final runtime safety wrapper.

    Patch reapplication must not silently reorder wrappers. The final media
    safety guard validates rows produced by enrichment, so enrichment must be
    installed before that guard when it is already present.
    """
    safety = text.find(SAFETY_MANAGED_START)
    if safety < 0:
        safety = text.find(f"/* {SAFETY_MARKER}:")
    clean_wrapper = wrapper.lstrip().rstrip()
    if safety < 0:
        end_marker = "/* END NIAKVIO_PROVIDER */"
        if text.count(end_marker) == 1:
            before = text[:text.index(end_marker)].rstrip()
            after = text[text.index(end_marker):].lstrip()
            return before + "\n" + clean_wrapper + "\n" + after
        return text.rstrip() + "\n" + clean_wrapper + "\n"
    before = text[:safety].rstrip()
    after = text[safety:].lstrip()
    return before + "\n" + clean_wrapper + "\n" + after


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "maxRows": max(1, min(int(cfg.get("max_rows", 40)), 40)),
        "maxDepth": max(1, min(int(cfg.get("max_depth", 4)), 4)),
        "maxCandidates": max(2, min(int(cfg.get("max_candidates", 40)), 40)),
        "timeoutMs": max(2500, min(int(cfg.get("timeout_ms", 6500)), 12000)),
        "preserveOriginal": bool(cfg.get("preserve_original", True)),
        "defaultUserAgent": str(cfg.get("default_user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"),
        "implementationRevision": "scoped-playback-context-v11-hls-proof-handoff",
    }
    serialized = json.dumps(payload, separators=(",", ":"))
    marker = f"{MARKER}:{hashlib.sha256(serialized.encode()).hexdigest()[:12]}"
    owned = has_managed_fix(text, MANAGED_FIX_ID)
    if not owned:
        text = _strip_existing_wrapper(text)

    js = r'''
/* MARKER_PLACEHOLDER */
;(function(g,c){"use strict";
/* MULTIHOST_HELPER_ANCHOR */
var ASSET=/\.(?:css|js|mjs|map|png|jpe?g|gif|svg|ico|woff2?|ttf|otf|eot|json|xml|vtt|srt)(?:[?#]|$)/i;
var NONMEDIA_NAV=/(?:\/cdn-cgi\/l\/email-protection(?:[?#]|$)|\/(?:about(?:-us)?|privacy(?:-policy)?|terms(?:-conditions)?|contact(?:-us)?)\/?(?:[?#]|$))/i;
var BADHOST=/(?:^|\.)(?:youtube\.com|youtu\.be|twitter\.com|x\.com|twimg\.com|facebook\.com|instagram\.com|googletagmanager\.com|google-analytics\.com|doubleclick\.net)$/i;
var DEFAULT_UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36";
function s(v){return String(v==null?"":v).replace(/\\\//g,"/").trim()}
function urlOf(row){var v=row&&row.url;if(v&&typeof v==="object")v=v.url||v.href||v.src;return s(v||(row&&(row.streamUrl||row.stream||row.link||row.file)))}
function abs(v,b){try{return new URL(s(v),b).toString()}catch(_){return""}}
function host(v){try{return new URL(v).hostname.toLowerCase()}catch(_){return""}}
function rejected(v){var h=host(v);return !/^https?:\/\//i.test(v)||!h||BADHOST.test(h)||ASSET.test(v)||NONMEDIA_NAV.test(v)||/(?:trailer|bande-annonce|big[_-]?buck[_-]?bunny|sample[-_]?video|\/troll\/master\.m3u8)/i.test(v)}
function directByName(v){return /\.(?:m3u8|mpd|mp4|m4v|mkv|webm|ts)(?:[?#]|$)|\/hls2?\//i.test(v)}
function declaredDirect(row,v){var t=s(row&&(row.type||row.format||row.mimeType||row.contentType)).toLowerCase();return !!(row&&row.isDirect===true)||directByName(v)||/hls|mpegurl|m3u8|dash|mpd|mp4|m4v|matroska|mkv|webm|mpegts|mp2t|video\//i.test(t)}
function timeout(){try{return typeof AbortSignal!=="undefined"&&AbortSignal.timeout?AbortSignal.timeout(c.timeoutMs):undefined}catch(_){return undefined}}
function providerDeadlineExpired(){try{var d=Number(g&&g.__nuvioProviderDeadlineMs);return Number.isFinite(d)&&d>0&&Date.now()>=d}catch(_){return false}}
function keyOf(o,name){var keys=Object.keys(o||{}),want=String(name||"").toLowerCase();for(var i=0;i<keys.length;i++)if(String(keys[i]).toLowerCase()===want)return keys[i];return""}
function setHeader(o,name,value){if(!value)return;var k=keyOf(o,name);if(k&&k!==name)delete o[k];o[name]=String(value)}
function responseHeader(r,name){try{return r&&r.headers&&typeof r.headers.get==="function"?s(r.headers.get(name)):""}catch(_e){return""}}
function baseHeaders(row){
  var out={};
  function merge(src){if(src&&typeof src==="object")Object.keys(src).forEach(function(k){if(String(k).toLowerCase()!=="range"&&s(src[k]))out[k]=s(src[k])})}
  try{merge(row&&row.url&&typeof row.url==="object"&&row.url.headers)}catch(_e){}
  try{merge(row&&row.headers)}catch(_e){}
  try{merge(row&&row.requestHeaders)}catch(_e){}
  try{merge(row&&row.behaviorHints&&row.behaviorHints.proxyHeaders&&row.behaviorHints.proxyHeaders.request)}catch(_e){}
  return out;
}
function normalizeRow(row){var u=urlOf(row);if(!u)return row;return Object.assign({},row,{url:u,headers:baseHeaders(row)})}
function splitSetCookie(value){
  var raw=s(value);if(!raw)return[];
  return raw.split(/,(?=\s*[^;,=\s]+\s*=)/g).map(function(x){return x.trim()}).filter(Boolean);
}
function defaultPath(url){try{var p=new URL(url).pathname||"/";if(p.charAt(0)!=="/")return"/";var i=p.lastIndexOf("/");return i<=0?"/":p.slice(0,i+1)}catch(_e){return"/"}}
function rememberCookie(jar,setCookie,url){
  if(!jar||!setCookie)return;
  var parsed;try{parsed=new URL(url)}catch(_e){return}
  splitSetCookie(setCookie).forEach(function(line){
    var parts=line.split(";"),first=s(parts.shift()),eq=first.indexOf("=");if(eq<=0)return;
    var name=s(first.slice(0,eq)),value=s(first.slice(eq+1));if(!name)return;
    var item={name:name,value:value,domain:parsed.hostname.toLowerCase(),hostOnly:true,path:defaultPath(url),secure:false,expired:false};
    parts.forEach(function(part){var x=s(part),i=x.indexOf("="),ak=(i>=0?x.slice(0,i):x).trim().toLowerCase(),av=i>=0?s(x.slice(i+1)):"";
      if(ak==="domain"&&av){item.domain=av.replace(/^\./,"").toLowerCase();item.hostOnly=false}
      else if(ak==="path"&&av.charAt(0)==="/")item.path=av;
      else if(ak==="secure")item.secure=true;
      else if(ak==="max-age"&&Number(av)<=0)item.expired=true;
      else if(ak==="expires"){var ts=Date.parse(av);if(Number.isFinite(ts)&&ts<=Date.now())item.expired=true}
    });
    var id=item.name.toLowerCase()+"|"+item.domain+"|"+item.path;
    for(var i=jar.length-1;i>=0;i--){var old=jar[i],oldId=old.name.toLowerCase()+"|"+old.domain+"|"+old.path;if(oldId===id)jar.splice(i,1)}
    if(!item.expired&&item.value)jar.push(item);
  });
}
function captureCookies(jar,response,url){
  try{if(!response||!response.headers||typeof response.headers.get!=="function")return;var v=response.headers.get("set-cookie")||response.headers.get("Set-Cookie");if(v)rememberCookie(jar,v,url)}catch(_e){}
}
function cookieHeader(jar,target){
  var u;try{u=new URL(target)}catch(_e){return""}
  var h=u.hostname.toLowerCase(),p=u.pathname||"/",secure=u.protocol==="https:",out=[];
  (jar||[]).forEach(function(x){var domainOk=x.hostOnly?h===x.domain:(h===x.domain||h.endsWith("."+x.domain));if(!domainOk)return;if(x.secure&&!secure)return;if(p.indexOf(x.path)!==0)return;out.push(x.name+"="+x.value)});
  return out.join("; ");
}
function mergeCookies(a,b){
  var order=[],map={};function add(raw){s(raw).split(";").forEach(function(part){var x=s(part),i=x.indexOf("=");if(i<=0)return;var n=s(x.slice(0,i)),v=s(x.slice(i+1)),k=n.toLowerCase();if(!map[k])order.push(k);map[k]={n:n,v:v}})}add(a);add(b);return order.map(function(k){return map[k].n+"="+map[k].v}).join("; ")
}
function headers(row,referer,target,jar){
  var out=baseHeaders(row);
  if(referer){setHeader(out,"Referer",referer);try{setHeader(out,"Origin",new URL(referer).origin)}catch(_e){}}
  if(c.defaultUserAgent&&!keyOf(out,"User-Agent"))setHeader(out,"User-Agent",c.defaultUserAgent);
  var scoped=cookieHeader(jar,target),existing=keyOf(out,"Cookie");if(scoped)setHeader(out,"Cookie",mergeCookies(existing?out[existing]:"",scoped));
  if(!directByName(target)&&!keyOf(out,"Range"))out.Range="bytes=0-262143";
  return out;
}
function kindBytes(bytes){if(!bytes||bytes.length<4)return null;if(bytes.length>=12&&String.fromCharCode(bytes[4],bytes[5],bytes[6],bytes[7])==="ftyp")return"mp4";if(bytes[0]===26&&bytes[1]===69&&bytes[2]===223&&bytes[3]===163)return"mkv";if(bytes[0]===71&&(bytes.length<189||bytes[188]===71))return"mpegts";return null}
function extensionKind(value){var m=s(value).toLowerCase().match(/\.(m3u8|mpd|mp4|m4v|mkv|webm|ts)(?:[?&#"'\s;]|$)/);if(!m)return null;return m[1]==="m3u8"?"hls":m[1]==="mpd"?"dash":m[1]==="m4v"?"mp4":m[1]==="ts"?"mpegts":m[1]}
function metadataKind(type,disposition,url){
  var ct=s(type).toLowerCase(),byName=extensionKind(s(disposition)+" "+s(url));
  if(/application\/(?:vnd\.apple\.mpegurl|x-mpegurl)|audio\/(?:mpegurl|x-mpegurl)/i.test(ct))return"hls";
  if(/application\/dash\+xml/i.test(ct))return"dash";
  if(/video\/(?:x-)?matroska|application\/(?:x-)?matroska/i.test(ct))return"mkv";
  if(/video\/(?:mp4|x-m4v|quicktime)/i.test(ct))return"mp4";
  if(/video\/webm/i.test(ct))return"webm";
  if(/video\/(?:mp2t|mpegts)/i.test(ct))return"mpegts";
  if(/^video\//i.test(ct))return byName||"video";
  if(/application\/(?:octet-stream|force-download)/i.test(ct)&&byName&&byName!=="hls"&&byName!=="dash")return byName;
  return byName&&byName!=="hls"&&byName!=="dash"?byName:null;
}
function decode(bytes){try{return new TextDecoder("utf-8").decode(bytes)}catch(_){var x="";for(var i=0;i<Math.min(bytes.length,262144);i++)x+=String.fromCharCode(bytes[i]);return x}}
async function fetchResource(url,row,referer,jar){if(providerDeadlineExpired())return null;try{
  var requestHeaders=headers(row,referer,url,jar),r=await g.fetch(url,{headers:requestHeaders,redirect:"follow",signal:timeout()});if(!r)return null;
  var finalUrl=s(r.url||url);captureCookies(jar,r,finalUrl);
  var type=responseHeader(r,"content-type"),disposition=responseHeader(r,"content-disposition"),bytes=null,text="",meta=metadataKind(type,disposition,finalUrl);
  if(r.ok&&meta&&meta!=="hls"&&meta!=="dash")return{ok:true,status:r.status,url:finalUrl,type:type,disposition:disposition,bytes:null,text:"",metadataKind:meta,headers:headers(row,referer,finalUrl,jar)};
  if(typeof r.arrayBuffer==="function"){var buf=await r.arrayBuffer();bytes=new Uint8Array(buf);text=decode(bytes.slice(0,300000))}
  else if(typeof r.text==="function"){text=String(await r.text()||"").slice(0,300000)}
  return{ok:!!r.ok,status:r.status,url:finalUrl,type:type,disposition:disposition,bytes:bytes,text:text,metadataKind:meta,headers:headers(row,referer,finalUrl,jar)}
}catch(_){return null}}
function proof(r){if(!r||!r.ok)return null;var t=s(r.text).trimStart();if(t.indexOf("#EXTM3U")===0)return"hls";if(/<MPD[\s>]/i.test(t.slice(0,4096))||/application\/dash\+xml/i.test(r.type))return"dash";var b=kindBytes(r.bytes);if(b)return b;if(r.metadataKind)return r.metadataKind;if(/^video\//i.test(r.type)&&r.bytes&&r.bytes.length>12)return"video";return null}
function candidates(text,base){var out=[],seen={};function add(v){var u=abs(v,base);if(!u||rejected(u)||seen[u])return;seen[u]=1;out.push(u)}var body=s(text),patterns=[/(https?:\/\/[^"'<>\s\\]+\.(?:m3u8|mpd|mp4|m4v|mkv|webm|ts)(?:[?#][^"'<>\s\\]*)?)/gi,/(?:file|source|src|url|playlist|hls|stream|contentUrl)\s*[:=]\s*["'](https?:\/\/[^"']+)["']/gi,/(?:data-src|data-url|data-embed|data-player|data-file|src)=["']([^"']+)["']/gi,/(?:href)=["']([^"']*(?:\.m3u8|\.mpd|\.mp4|\.m4v|\.mkv|\.webm|\.ts|\/embed(?:[\/?#.-]|$)|\/player(?:[\/?#.-]|$)|\/e\/|\/hls2?\/)[^"']*)["']/gi,/(https?:\/\/[^"'<>\s\\]+(?:embed|player|\/e\/|\/hls2?\/)[^"'<>\s\\]*)/gi],m;for(var i=0;i<patterns.length;i++){patterns[i].lastIndex=0;while((m=patterns[i].exec(body))!==null){add(m[1]);if(out.length>=c.maxCandidates)return out}}return out}
async function resolve(url,row,referer,depth,seen,jar){if(providerDeadlineExpired()||depth>c.maxDepth||rejected(url))return[];seen=seen||{};if(seen[url])return[];seen[url]=1;var r=await fetchResource(url,row,referer,jar);if(!r)return[];var k=proof(r);if(k)return[{url:r.url||url,kind:k,headers:r.headers,proofBody:k==="hls"?s(r.text):""}];if(!/html|text|json|javascript|xml/i.test(r.type)&&!/[<>{}\[\]"']/.test(r.text||""))return[];var next=candidates(r.text,r.url||url),out=[];for(var i=0;i<next.length&&out.length<c.maxCandidates;i++){var found=await resolve(next[i],row,r.url||url,depth+1,seen,jar);for(var j=0;j<found.length;j++)if(!out.some(function(x){return x.url===found[j].url}))out.push(found[j])}return out}
function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
function clone(row,media){var proof={url:media.url,kind:media.kind};if(media.kind==="hls"&&s(media.proofBody).indexOf("#EXTM3U")===0)proof.body=s(media.proofBody);var out=Object.assign({},normalizeRow(row),{url:media.url,headers:media.headers||baseHeaders(row),isDirect:true,type:media.kind,__nuvioCoreMediaProofV1:proof});if(media.kind==="hls"&&"format" in out)out.format="m3u8";if(media.kind==="dash"&&"format" in out)out.format="mpd";return out}
function refererOf(row,u){var h=baseHeaders(row),k=keyOf(h,"Referer");return s(k?h[k]:(row&&(row.referer||row.referrer||row.playerUrl||row.embedUrl||row.pageUrl))||u)}
async function enrich(list){if(providerDeadlineExpired())return[];var out=[],seen={},results=new Array(list.length),next=0;function add(row){row=normalizeRow(row);var u=urlOf(row);if(!u||seen[u])return;seen[u]=1;out.push(row)}async function one(i){var row=list[i];if(!row||typeof row!=="object")return[];var u=urlOf(row);if(!u||rejected(u))return[];if(declaredDirect(row,u))return[normalizeRow(row)];if(i>=c.maxRows||providerDeadlineExpired())return[];var ref=refererOf(row,u),found=[];if(typeof mhResolveEmbedAll==="function"){var mhGot=await mhResolveEmbedAll(u,ref,{host:s(row.host||row.hoster||row.player||row.embedHost||""),timeout:Math.min(c.timeoutMs,7000),parentRef:ref,maxResults:c.maxRows});for(var mi=0;mhGot&&mi<mhGot.length;mi++){var g=mhGot[mi];if(!g||!g.url)continue;var kh=g.kind==="hls"?"hls":(g.kind==="mp4"?"mp4":"video");var hh=Object.assign({},baseHeaders(row));hh["Referer"]=g.referer||ref;if(!keyOf(hh,"User-Agent")&&c.defaultUserAgent)hh["User-Agent"]=c.defaultUserAgent;found.push({url:g.url,kind:kh,headers:hh,proofBody:kh==="hls"?s(g.text):""})}}if(!found.length){var jar=[];found=await resolve(u,row,ref,0,{},jar)}var rows=[];for(var j=0;j<found.length;j++)rows.push(clone(row,found[j]));return rows}async function worker(){while(true){var i=next++;if(i>=list.length)return;try{results[i]=await one(i)}catch(_e){results[i]=[]}}}var workers=[],conc=Math.min(4,list.length||1);for(var w=0;w<conc;w++)workers.push(worker());await Promise.all(workers);for(var r=0;r<list.length;r++){var rows=results[r]||[];for(var k=0;k<rows.length;k++)add(rows[k])}/* Unresolved player/download pages are not playable streams. */return out}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalMediaEnrichmentV1)return false;var native=o[k];var wrap=async function(){var v=await native.apply(this,arguments),x=slot(v);if(!x||!x.list.length)return v;var list=await enrich(x.list);return rebuild(v,x,list)};wrap.__nuvioGlobalMediaEnrichmentV1=true;o[k]=wrap;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")}catch(_){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''.replace("MARKER_PLACEHOLDER", marker).replace("/* MULTIHOST_HELPER_ANCHOR */", multihost.JS).replace("CONFIG_PLACEHOLDER", serialized)
    clean_v3 = (
        text.count("/* BEGIN NIAKVIO_PROVIDER */") == 1
        and text.count("/* END NIAKVIO_PROVIDER */") == 1
        and "NIAKVIO_PROVIDER_BASE_OWNED_V3" in text
    )
    if clean_v3 or owned:
        # In Provider v3, Core placement belongs exclusively to the compositor.
        # media_enrichment_policy is already executed before runtime safety, so
        # this Lego must never inspect another Lego's marker to choose a byte
        # position of its own.
        return replace_managed_fix(
            text,
            MANAGED_FIX_ID,
            js,
            data=payload,
        )
    managed = render_managed_fix(MANAGED_FIX_ID, js, data=payload)
    return _insert_before_runtime_safety(text, managed)
