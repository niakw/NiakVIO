#!/usr/bin/env python3
"""Vidnest direct API runtime adapter (v2 nonce/AES-GCM flow via its own playback gateway)."""
from __future__ import annotations
import json
from typing import Any
from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.VIDNEST.RUNTIME.V1"
MARKER = "NIAKVIO_VIDNEST_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_VIDNEST_RUNTIME_V1 */
;(function(g,c){
"use strict";
function s(v){return String(v==null?"":v).trim()}
function args(a){
 var f=a[0],o=f&&typeof f==="object"&&!Array.isArray(f)?f:null,ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
 var md=(o&&(o.tmdbMetadata||o.metadata))||ctx.tmdbMetadata||null;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;md=md&&typeof md==="object"?md:{};
 var t=s((o&&(o.canonicalMediaType||o.mediaType||o.type))||ctx.canonicalMediaType||a[1]||"movie").toLowerCase(),date=s(md.release_date||md.first_air_date||md.year);
 var raw=s((o&&(o.tmdbId||o.tmdb_id||o.id))||ctx.tmdbId||f).replace(/^tmdb:/i,"").split(":")[0];
 return {id:raw,type:t==="movie"?"movie":"tv",season:Number((o&&o.season)!=null?o.season:a[2])||0,episode:Number((o&&o.episode)!=null?o.episode:a[3])||0,title:s(md.title||md.name||md.original_title||md.original_name||"Vidnest"),year:date.slice(0,4)};
}
function apiHeaders(){return {"Accept":"application/json,text/plain,*/*","Origin":"https://vidnest.fun","Referer":"https://vidnest.fun/","User-Agent":c.userAgent}}
function b64url(bytes){var bin="";for(var i=0;i<bytes.length;i++)bin+=String.fromCharCode(bytes[i]);return btoa(bin).replace(/\+/g,"-").replace(/\//g,"_").replace(/=+$/g,"")}
function nonce(){var b=new Uint8Array(16);g.crypto.getRandomValues(b);return b64url(b)}
function fromB64Url(t){t=s(t).replace(/-/g,"+").replace(/_/g,"/");while(t.length%4)t+="=";var x=atob(t),r=new Uint8Array(x.length);for(var i=0;i<x.length;i++)r[i]=x.charCodeAt(i);return r}
async function decryptV2(d,n){
 var enc=new TextEncoder().encode(n+"|"+c.secret),hash=await g.crypto.subtle.digest("SHA-256",enc),key=await g.crypto.subtle.importKey("raw",hash,"AES-GCM",false,["decrypt"]),ct=fromB64Url(d),iv=ct.slice(0,12),body=ct.slice(12),pt=await g.crypto.subtle.decrypt({name:"AES-GCM",iv:iv},key,body);
 return new TextDecoder().decode(pt);
}
async function decryptLegacy(payload){
 try{var r=await g.fetch(c.decryptUrl,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({encryptedData:payload,passphrase:c.passphrase})});if(!r||!r.ok)return null;var j=await r.json();return j&&!j.error&&j.decrypted?s(j.decrypted):null}catch(_e){return null}
}
function push(out,seen,rawUrl,server,q,quality,language,headers){
 var url=s(rawUrl);if(!/^https?:\/\//i.test(url)||seen[url])return;seen[url]=1;
 var label=server==="flixhq"?"FlixHQ":server==="primesrc"?"PrimeSrc":server==="yflix"?"Yflix":server;
 var row={name:"Vidnest "+label,title:q.title+(q.type==="tv"?" S"+q.season+"E"+q.episode:(q.year?" ("+q.year+")":"")),url:url,quality:s(quality)||"auto",language:s(language),provider:"vidnest"};
 if(headers&&typeof headers==="object")row.headers=headers;
 out.push(row);
}
function rows(data,server,q){
 var out=[],seen=Object.create(null);
 if(!data||typeof data!=="object")return out;
 if(typeof data.url==="string"&&data.url)push(out,seen,data.url,server,q,data.quality||"auto","",data.headers);
 var list=Array.isArray(data.sources)?data.sources:Array.isArray(data.streams)?data.streams:[];
 for(var i=0;i<list.length;i++){var row=list[i]||{};push(out,seen,row.file||row.url||row.src||row.link,server,q,row.quality||row.label||"auto",row.language,row.headers);}
 return out;
}
async function one(server,q){
 var target=c.apiBase+"/"+server+"/"+q.type+"/"+encodeURIComponent(q.id);
 if(q.type==="tv")target+="/"+q.season+"/"+q.episode;
 if(server==="flixhq")target+="?server=upcloud";
 target+=(target.indexOf("?")>=0?"&":"?")+"_n="+nonce();
 var reqUrl=c.fetchProxy+"?url="+encodeURIComponent(target)+"&ref="+encodeURIComponent(c.referer);
 try{
   var r=await g.fetch(reqUrl,{headers:apiHeaders(),redirect:"follow"});if(!r||!r.ok)return [];
   var txt=await r.text(),data;try{data=JSON.parse(txt)}catch(_e){return []}
   if(data&&data.d&&data.n){var clear2=await decryptV2(data.d,data.n);data=JSON.parse(clear2)}
   else if(data&&data.encrypted&&data.data){var clear=await decryptLegacy(data.data);if(!clear)return [];try{data=JSON.parse(clear)}catch(_e){return []}}
   return rows(data,server,q);
 }catch(_e){return []}
}
async function resolve(a){
 var q=args(a);if(!/^\d+$/.test(q.id))return [];
 if(q.type==="tv"&&(q.season<0||!Number.isInteger(q.season)||!Number.isInteger(q.episode)||q.episode<1||q.episode>5000))return [];
 var out=[],seen=Object.create(null);
 for(var i=0;i<c.servers.length;i++){
   var part=await one(c.servers[i],q);
   for(var j=0;j<part.length;j++){var r=part[j];if(!seen[r.url]){seen[r.url]=1;out.push(r)}}
   if(out.length>=12)break;
 }
 return out.slice(0,40);
}
function install(x,k){if(!x||typeof x[k]!=="function"||x[k].__niakvioVidnestRuntimeV1)return false;var w=async function(){return await resolve(arguments)};w.__niakvioVidnestRuntimeV1=true;x[k]=w;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")||ok}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''
def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg=dict(options or {})
    payload={
      "apiBase":str(cfg.get("api_base") or "https://promox.vidnest.fun").rstrip("/"),
      "fetchProxy":str(cfg.get("fetch_proxy") or "https://megacloud.animanga.fun/fetch"),
      "hlsProxy":str(cfg.get("hls_proxy") or "https://megacloud.animanga.fun/proxy"),
      "referer":"https://vidnest.fun/",
      "secret":str(cfg.get("secret") or "K3p8vQ2mX9rL5wZ0fN7bG1sH4tJ6dC9_y8S3wM1nQ5pL2"),
      "servers":list(cfg.get("servers") or ["flixhq","primesrc","yflix"]),
      "userAgent":str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"),
      "playbackUserAgent":str(cfg.get("playback_user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/137.0.0.0 Safari/537.36"),
      "decryptUrl":str(cfg.get("decrypt_url") or "https://aesdec.nuvioapp.space/decrypt"),
      "passphrase":str(cfg.get("passphrase") or "A7kP9mQeXU2BWcD4fRZV+Sg8yN0/M5tLbC1HJQwYe6o=")
    }
    return replace_managed_fix(text,MANAGED_FIX_ID,WRAPPER.replace("CONFIG_PLACEHOLDER",json.dumps(payload,ensure_ascii=False,separators=(",",":"))),data={"runtime":payload,"identity":"tmdb-direct","legacyExecutableSeed":False})
if __name__ == "__main__": raise SystemExit("patch module only")
