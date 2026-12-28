#!/usr/bin/env python3
"""AniDB (anidb.pics) runtime Lego: search -> watch -> TryEmbed signed HLS.

The current AniDB frontend resolves episodes through tryembed.us.cc, whose
bootstrap and stream APIs are gated by a lightweight proof-of-work, an AES-CBC
encrypted JSON envelope and a per-session nonce. This Lego reproduces that
public client flow without cookies and returns the final verified HLS master.
Identity is bound to the exact source title and explicit S/E coordinate.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.ANIDB.RUNTIME.V2"
MARKER = "NIAKVIO_ANIDB_RUNTIME_V2"

WRAPPER = r'''/* NIAKVIO_ANIDB_RUNTIME_V2 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function stripHtml(v){var src=String(v==null?"":v),out="",tag=false;for(var i=0;i<src.length;i++){var c=src.charAt(i);if(tag){if(c===">")tag=false;continue}if(c==="<"){tag=true;continue}out+=c}return out}
function u32(v){return v>>>0}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&#0*34;|&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&#0*38;|&amp;/gi,"&")}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
function asciiBytes(str){var out=new Uint8Array(str.length);for(var i=0;i<str.length;i++)out[i]=str.charCodeAt(i)&255;return out}
var cryptoObj=(g&&g.crypto&&g.crypto.subtle)?g.crypto:(typeof crypto!=="undefined"?crypto:null);
async function sha256Hex(str){if(!cryptoObj||!cryptoObj.subtle)return"";var buf=await cryptoObj.subtle.digest("SHA-256",asciiBytes(str));var a=new Uint8Array(buf),hx="";for(var i=0;i<a.length;i++)hx+=(a[i]<16?"0":"")+a[i].toString(16);return hx}
function zeroBits(hex){var z=0;for(var i=0;i<hex.length;i++){var v=parseInt(hex.charAt(i),16);if(v===0){z+=4;continue}z+=v<2?3:v<4?2:v<8?1:0;break}return z}
function b64Bytes(b64){try{var bin=atob(b64);var out=new Uint8Array(bin.length);for(var i=0;i<bin.length;i++)out[i]=bin.charCodeAt(i);return out}catch(_e){return null}}
function bytesToUtf8(bytes){try{if(typeof TextDecoder!=="undefined")return new TextDecoder("utf-8").decode(bytes)}catch(_e){}var out="";for(var i=0;i<bytes.length;i++)out+=String.fromCharCode(bytes[i]);try{return decodeURIComponent(escape(out))}catch(_e2){return out}}
function parsePowPre(body){var retAt=body.indexOf("return");if(retAt<0)return null;var head=body.slice(0,retAt);var ret=body.slice(retAt+6).trim().replace(/;$/,"");var stmts=head.split(";"),ops=[];for(var i=0;i<stmts.length;i++){var st=stmts[i].trim();if(!st||st.indexOf("var x")===0)continue;var m;if((m=/^x=\(x\^(\d+)\)>>>0$/.exec(st)))ops.push({t:"xor",v:Number(m[1])});else if((m=/^x=Math\.imul\(x,(\d+)\)>>>0$/.exec(st)))ops.push({t:"imul",v:Number(m[1])});else if((m=/^x=\(x\^\(x>>>(\d+)\)\)>>>0$/.exec(st)))ops.push({t:"xorshift",v:Number(m[1])});else if((m=/^x=\(\(x<<(\d+)\)\|\(x>>>(\d+)\)\)>>>0$/.exec(st)))ops.push({t:"rotl",a:Number(m[1]),b:Number(m[2])});else if((m=/^x=\(x\+(\d+)\)>>>0$/.exec(st)))ops.push({t:"add",v:Number(m[1])});else return null}
 var tokens=[],re=/"([^"]*)"|\bx\b|\bn\b/g,m2;while((m2=re.exec(ret))!==null){if(m2[1]!==undefined)tokens.push({t:"str",v:m2[1]});else tokens.push({t:m2[0]})}if(tokens.length<3)return null;return{ops:ops,tokens:tokens}}
function evalPow(parsed,n){var x=u32(n);for(var i=0;i<parsed.ops.length;i++){var op=parsed.ops[i];if(op.t==="xor")x=u32(x^op.v);else if(op.t==="imul")x=u32(Math.imul(x,op.v));else if(op.t==="xorshift")x=u32(x^(x>>>op.v));else if(op.t==="rotl")x=u32((x<<op.a)|(x>>>op.b));else if(op.t==="add")x=u32(x+op.v)}var out="";for(var j=0;j<parsed.tokens.length;j++){var tk=parsed.tokens[j];if(tk.t==="str")out+=tk.v;else if(tk.t==="x")out+=String(x);else out+=String(n)}return out}
async function solvePow(parsed,bits){for(var n=0;n<200000;n++){var pre=evalPow(parsed,n);var hx=await sha256Hex(pre);if(!hx)return"";if(zeroBits(hx)>=bits)return String(n)}return""}
async function aesDecrypt(obj,ticket){if(!cryptoObj||!cryptoObj.subtle)return null;var keyHex=await sha256Hex(ticket);if(!keyHex)return null;var kb=new Uint8Array(32);for(var i=0;i<32;i++)kb[i]=parseInt(keyHex.slice(i*2,i*2+2),16);var iv=b64Bytes(obj.iv),ct=b64Bytes(obj.data);if(!iv||!ct)return null;var key=await cryptoObj.subtle.importKey("raw",kb,{name:"AES-CBC"},false,["decrypt"]);var pt=await cryptoObj.subtle.decrypt({name:"AES-CBC",iv:iv},key,ct);return JSON.parse(bytesToUtf8(new Uint8Array(pt)))}
async function decodePayload(raw,ticket){var j=JSON.parse(raw);if(j&&j._enc===1)return await aesDecrypt(j,ticket);return j}
async function req(url,opt){opt=opt||{};if(!/^https?:\/\//i.test(s(url)))return null;try{var h={"User-Agent":c.ua,"Accept":opt.accept||"text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8","Accept-Language":"en-US,en;q=0.9"};if(opt.ref)h.Referer=opt.ref;if(opt.origin)h.Origin=opt.origin;if(opt.headers){for(var k in opt.headers){if(Object.prototype.hasOwnProperty.call(opt.headers,k))h[k]=opt.headers[k]}}var init={method:opt.method||"GET",headers:h,redirect:"follow",signal:timeoutSignal(opt.timeout||c.timeout)};if(opt.body!=null)init.body=opt.body;var r=await g.fetch(url,init);var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text||""}}catch(_e){return null}}
function reqArgs(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"anime").toLowerCase();
 if(media==="series"||media==="show"||media==="tv")media="anime";if(media!=="anime")return null;
 var seasonRaw=obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season);var episodeRaw=obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode);
 var season=Number(seasonRaw),episode=Number(episodeRaw);if(!Number.isInteger(season)||season<0||season>100)season=1;if(!Number.isInteger(episode)||episode<1||episode>5000)return null;
 return{tmdbId:raw,mediaType:"anime",season:season,episode:episode,metadata:(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||ctx.tmdbMetadata||null};
}
async function metadata(q){var md=q.metadata;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;if(md&&typeof md==="object"&&Object.keys(md).length)return md;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:"tv",tmdbNamespace:"tv",season:q.season,episode:q.episode});if(r&&r.metadata)return r.metadata;if(r&&typeof r==="object"&&!r.state)return r}}catch(_e){}return{}}
function titleList(md,q){var out=[],seen={};function add(v){var x=s(v).replace(/\s+s\d{1,3}\s*e\d{1,4}\s*$/i,"").trim();if(!x)return;var k=norm(x);if(!k||seen[k])return;seen[k]=1;out.push(x)}var md=md||{};add(md.title);add(md.name);add(md.original_title);add(md.original_name);add(md.label);if(Array.isArray(md.aliases)){for(var i=0;i<md.aliases.length;i++)add(md.aliases[i])}return out}
function searchCards(html){var out=[],re=/<a\b([^>]*class=["'][^"']*anime-card[^"']*["'][^>]*)>([\s\S]*?)<\/a>/gi,m;while((m=re.exec(html||""))!==null&&out.length<40){var attrs=m[1],body=m[2];var hm=/href=["']([^"']+)["']/i.exec(attrs);var am=/<img\b[^>]*\balt=["']([^"']*)["']/i.exec(body);if(!hm)continue;var href=htmlDecode(hm[1]);if(href.indexOf("/watch/")<0)continue;var title=htmlDecode(am?am[1]:"");if(!title)continue;out.push({href:href,title:title})}return out}
function pickExact(cards,titles){for(var i=0;i<cards.length;i++){var cn=norm(cards[i].title);if(!cn)continue;for(var j=0;j<titles.length;j++){if(norm(titles[j])===cn)return cards[i]}}return null}
function iframeAudio(html,watchUrl){var re=/<iframe\b[^>]*\bsrc=["']([^"']+)["']/gi,m;while((m=re.exec(html||""))!==null){var u=htmlDecode(m[1]).trim();if(u.indexOf("//")===0)u="https:"+u;if(u.indexOf("/")===0){try{u=new URL(u,watchUrl).href}catch(_e){continue}}try{var p=new URL(u);if(!/(^|\.)tryembed\.(?:us\.cc|site)$/i.test(p.hostname))continue;var em=/^\/embed\/anime\/(\d+)\/(\d+)\/(sub|dub)\/?$/i.exec(p.pathname);if(em)return{url:"https://tryembed.site/embed/anime/"+em[1]+"/"+em[2]+"/"+em[3].toLowerCase(),id:em[1],episode:Number(em[2]),audio:em[3].toLowerCase()}}catch(_e){}}return null}
async function tryembedStream(embed,watchUrl,q){var er=await req(embed.url,{ref:watchUrl,timeout:Math.max(Number(c.timeout)||12000,18000)});if(!er||!er.ok||!er.text)return null;var ticket=(/window\.BOOTSTRAP_TICKET="([^"]+)"/.exec(er.text)||[])[1];var bits=Number((/window\.POW_BITS=(\d+)/.exec(er.text)||[])[1]||0);var preBody=(/window\.POW_PRE=function\(n\)\{([\s\S]*?)\};/.exec(er.text)||[])[1];var host=(/window\.HOST="([^"]+)"/.exec(er.text)||[])[1]||"https://tryembed.site";if(!ticket||!bits||!preBody)return null;var parsed=parsePowPre(preBody);if(!parsed)return null;var pow=await solvePow(parsed,bits);if(!pow)return null;var env=JSON.stringify({wd:false,pl:3,lg:2,hc:8});var br=await req(host+"/api/bootstrap",{method:"POST",ref:embed.url,origin:host,body:"",headers:{"X-TryEmbed-Bootstrap":ticket,"X-TryEmbed-Pow":pow,"X-TryEmbed-Env":env,"Content-Type":"application/json","Accept":"application/json, text/plain, */*","Sec-Fetch-Site":"same-origin","Sec-Fetch-Mode":"cors","Sec-Fetch-Dest":"empty"},timeout:22000});if(!br||!br.ok||!br.text)return null;var bj=null;try{bj=await decodePayload(br.text,ticket)}catch(_e){return null}var nonce=s(bj&&bj.embedNonce);if(!nonce)return null;var qs="id="+encodeURIComponent(embed.id)+"&episode="+encodeURIComponent(embed.episode)+"&audio="+encodeURIComponent(embed.audio)+"&player=jw&server=tango&fresh=1&nonce="+encodeURIComponent(nonce);var sr=await req(host+"/api/stream_data?"+qs,{ref:embed.url,origin:host,headers:{"X-Embed-Nonce":nonce,"Accept":"application/json, text/plain, */*","Sec-Fetch-Site":"same-origin","Sec-Fetch-Mode":"cors","Sec-Fetch-Dest":"empty"},timeout:22000});if(!sr||!sr.ok||!sr.text)return null;var sj=null;try{sj=await decodePayload(sr.text,ticket)}catch(_e){return null}var providers=Array.isArray(sj&&sj.providers)?sj.providers:[];var token="";for(var i=0;i<providers.length;i++){var pv=providers[i];if(!pv||pv.status!=="ready"||!Array.isArray(pv.qualities)||!pv.qualities.length)continue;var tk=s(pv.qualities[0]&&pv.qualities[0].token);if(tk){token=tk;break}}if(!token)return null;var streamUrl=host+"/s/"+encodeURIComponent(token)+".m3u8";var mr=await req(streamUrl,{ref:embed.url,accept:"application/vnd.apple.mpegurl,application/x-mpegURL,*/*",timeout:22000});if(!mr||!mr.ok||!mr.text||mr.text.indexOf("#EXTM3U")<0)return null;return{url:mr.url||streamUrl,embed:embed.url}}
async function resolve(args){var q=reqArgs(args);if(!q)return[];var md=await metadata(q);var titles=titleList(md,q);if(!titles.length)return[];var base=s(c.base).replace(/\/+$/,"");if(!/^https?:\/\//i.test(base))return[];var card=null;for(var ti=0;ti<titles.length&&ti<4&&!card;ti++){var sr=await req(base+"/?search="+encodeURIComponent(titles[ti]),{ref:base+"/"});if(!sr||!sr.ok||!sr.text)continue;card=pickExact(searchCards(sr.text),titles)}if(!card)return[];var href=card.href;if(href.indexOf("/watch/")!==0){try{href=new URL(href,base+"/").pathname}catch(_e){return[]}}var audios=["sub","dub"];for(var ai=0;ai<audios.length;ai++){var audio=audios[ai];var watchUrl=base+href+"?ep="+encodeURIComponent(q.episode)+"&srv="+audio;var wr=await req(watchUrl,{ref:base+"/"});if(!wr||!wr.ok||!wr.text)continue;var pageTitle=s(stripHtml((wr.text.match(/<title[^>]*>([\s\S]*?)<\/title>/i)||[])[1]));if(!new RegExp("\\bEpisode\\s+"+q.episode+"\\b","i").test(pageTitle))continue;if(norm(pageTitle).indexOf(norm(card.title))<0)continue;var embed=iframeAudio(wr.text,watchUrl);if(!embed||embed.episode!==q.episode)continue;if(embed.audio!==audio&&ai===0){/* page may normalize audio */}var got=await tryembedStream(embed,watchUrl,q);if(!got)continue;var label=embed.audio==="dub"?"EN Dub":"JP Sub";return[{name:"AniDB | "+label,title:"AniDB | "+label,provider:"anidb",isDirect:true,quality:"HD",language:label,url:got.url,headers:{"User-Agent":c.ua,"Referer":got.embed,"Origin":"https://tryembed.us.cc","Accept":"*/*"},niakvioIdentityAuthority:"provider-source-coordinate-v1",niakvioIdentitySourceTitle:card.title,niakvioIdentityMediaType:"anime",niakvioIdentitySeason:q.season,niakvioIdentityEpisode:q.episode,niakvioPresentationOnly:true}]}
 return[]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"anidb",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://anidb.pics").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "timeout": int(cfg.get("timeout_ms") or 15000),
    }
    wrapper = WRAPPER.replace(
        "CONFIG_PLACEHOLDER",
        json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
    )
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtime": payload,
            "search": "/?search={title}",
            "watch": "/watch/{slug}?ep={episode}&srv=sub|dub",
            "terminal": "tryembed PoW bootstrap -> AES-CBC stream_data -> /s/token.m3u8 EXTM3U",
            "identityAuthority": "provider-source-coordinate-v1",
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
