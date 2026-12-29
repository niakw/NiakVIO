#!/usr/bin/env python3
"""iHaveNoTV runtime Lego: site search -> documentary page -> Abyss/Hydrax iframe.

Resolves Abyss/Hydrax embeds locally (base64 datas -> AES-CTR media JSON ->
Sora token URL) and emits the first probed 2xx media stream. Movie identity is
bound to the exact source title/year parsed from the documentary page and uses
provider-source-catalogue-movie-v1.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.IHAVENOTV.RUNTIME.V1"
MARKER = "NIAKVIO_IHAVENOTV_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_IHAVENOTV_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function stripHtml(v){var src=String(v==null?"":v),out="",tag=false;for(var i=0;i<src.length;i++){var ch=src.charAt(i);if(tag){if(ch===">")tag=false;continue}if(ch==="<"){tag=true;continue}out+=ch}return out}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&#0*34;|&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&#8211;|&ndash;/gi,"-").replace(/&#8217;|&rsquo;/gi,"'").replace(/&#0*38;|&amp;/gi,"&")}
function norm(v){var x=htmlDecode(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function utf8(v){var str=String(v),out=[];for(var i=0;i<str.length;i++){var ch=str.charCodeAt(i);if(ch<128){out.push(ch)}else if(ch<2048){out.push(192|(ch>>6),128|(ch&63))}else if(ch>=55296&&ch<=56319&&i+1<str.length){var lo=str.charCodeAt(++i),cp=65536+((ch-55296)<<10)+(lo-56320);out.push(240|(cp>>18),128|((cp>>12)&63),128|((cp>>6)&63),128|(cp&63))}else{out.push(224|(ch>>12),128|((ch>>6)&63),128|(ch&63))}}return new Uint8Array(out)}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
async function req(url,opt){opt=opt||{};if(!/^https?:\/\//i.test(s(url)))return null;try{var h={"User-Agent":c.ua,"Accept":opt.accept||"text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8","Accept-Language":"en-US,en;q=0.9"};if(opt.ref)h.Referer=opt.ref;if(opt.origin)h.Origin=opt.origin;var r=await g.fetch(url,{method:opt.method||"GET",headers:h,redirect:"follow",signal:timeoutSignal(opt.timeout||c.timeout)});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text||""}}catch(_e){return null}}
function reqArgs(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
 if(media==="series"||media==="show")media="tv";
 if(media!=="movie")return null;
 var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||ctx.tmdbMetadata||null;
 return{tmdbId:raw,mediaType:"movie",metadata:md};
}
async function metadata(q){var md=q.metadata;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;if(md&&typeof md==="object"&&Object.keys(md).length)return md;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:"movie",tmdbNamespace:"movie"});if(r&&r.metadata)return r.metadata;if(r&&typeof r==="object"&&!r.state)return r}}catch(_e){}return{}}
function titleList(md,q){var out=[],seen={};function add(v){var x=s(v).replace(/\s*\(\d{4}\)\s*$/,"").trim();if(!x)return;var k=norm(x);if(!k||seen[k])return;seen[k]=1;out.push(x)}var md=md||{};add(md.title);add(md.name);add(md.original_title);add(md.original_name);add(md.label);if(Array.isArray(md.aliases)){for(var i=0;i<md.aliases.length;i++)add(md.aliases[i])}return out}
function yearOf(md){var d=s(md&&(md.release_date||md.first_air_date||md.year));var m=/^(\d{4})/.exec(d);return m?Number(m[1]):(Number(md&&md.year)||0)}
function md5(bytes){var K=[],i;for(i=0;i<64;i++)K[i]=Math.floor(Math.abs(Math.sin(i+1))*4294967296);var S=[7,12,17,22,7,12,17,22,7,12,17,22,7,12,17,22,5,9,14,20,5,9,14,20,5,9,14,20,5,9,14,20,4,11,16,23,4,11,16,23,4,11,16,23,4,11,16,23,6,10,15,21,6,10,15,21,6,10,15,21,6,10,15,21];var len=bytes.length,bitLen=len*8,padLen=(((len+8)>>6)+1)<<6,msg=new Uint8Array(padLen);msg.set(bytes);msg[len]=128;var lo=(bitLen>>>0),hi=Math.floor(bitLen/4294967296)>>>0;msg[padLen-8]=lo&255;msg[padLen-7]=(lo>>>8)&255;msg[padLen-6]=(lo>>>16)&255;msg[padLen-5]=(lo>>>24)&255;msg[padLen-4]=hi&255;msg[padLen-3]=(hi>>>8)&255;msg[padLen-2]=(hi>>>16)&255;msg[padLen-1]=(hi>>>24)&255;var a0=1732584193,b0=4023233417,c0=2562383102,d0=271733878;for(var off=0;off<padLen;off+=64){var M=[];for(i=0;i<16;i++){var j=off+i*4;M[i]=(msg[j]|(msg[j+1]<<8)|(msg[j+2]<<16)|(msg[j+3]<<24))>>>0}var A=a0,B=b0,C=c0,D=d0;for(i=0;i<64;i++){var F,gi;if(i<16){F=(B&C)|(~B&D);gi=i}else if(i<32){F=(D&B)|(~D&C);gi=(5*i+1)%16}else if(i<48){F=B^C^D;gi=(3*i+5)%16}else{F=C^(B|~D);gi=(7*i)%16}F=(F+A+K[i]+M[gi])>>>0;var tmp=D,sh=S[i];D=C;C=B;B=(B+((F<<sh)|(F>>>(32-sh))))>>>0;A=tmp}a0=(a0+A)>>>0;b0=(b0+B)>>>0;c0=(c0+C)>>>0;d0=(d0+D)>>>0}var out=new Uint8Array(16),vals=[a0,b0,c0,d0];for(var vi=0;vi<4;vi++){var v=vals[vi];out[vi*4]=v&255;out[vi*4+1]=(v>>>8)&255;out[vi*4+2]=(v>>>16)&255;out[vi*4+3]=(v>>>24)&255}return out}
function hexOf(bytes){var out="";for(var i=0;i<bytes.length;i++){var h=bytes[i].toString(16);out+=h.length<2?"0"+h:h}return out}
function deriveKey(seed){var cleaned=s(seed),dot=cleaned.indexOf(".");if(dot>=0)cleaned=cleaned.slice(0,dot)+cleaned.slice(dot+1);cleaned=cleaned.replace(/[:]/g,"").replace(/-/g,"");var src;if(cleaned&&/^\d+$/.test(cleaned)){var arr=[];for(var i=0;i<seed.length;i++){var ch=seed.charAt(i);arr.push(/\d/.test(ch)?Number(ch):seed.charCodeAt(i)&255)}src=new Uint8Array(arr)}else{src=utf8(seed)}var hex=hexOf(md5(src)),out=new Uint8Array(32);for(var k=0;k<32;k++)out[k]=hex.charCodeAt(k);return out}
async function aesCtr(mode,data,seed){var subtle=(g.crypto&&g.crypto.subtle)||(typeof crypto!=="undefined"&&crypto.subtle);if(!subtle)throw new Error("subtle");var keyBytes=deriveKey(seed);var key=await subtle.importKey("raw",keyBytes,{name:"AES-CTR"},false,[mode]);var res=await subtle[mode]({name:"AES-CTR",counter:keyBytes.slice(0,16),length:64},key,data);return new Uint8Array(res)}
function b64(bytes){var bin="";for(var i=0;i<bytes.length;i++)bin+=String.fromCharCode(bytes[i]&255);return g.btoa(bin)}
function stripEq(v){return s(v).replace(/=+$/,"")}
async function soraUrl(d,src,domains){var size=s(src.size),resId=s(src.res_id),md5id=s(d.md5_id),slug=s(d.slug),sub=s(src.sub);if(!size||!resId||!md5id||!slug||!sub)return"";var path="/mp4/"+md5id+"/"+resId+"/"+size+"?v="+slug;var enc=await aesCtr("encrypt",utf8(path),size);var token=stripEq(b64(utf8(stripEq(b64(enc)))));var dom="";for(var i=0;i<domains.length;i++){if(s(domains[i]).indexOf(sub)>=0){dom=s(domains[i]);break}}if(!dom&&sub.indexOf(".")>0)dom=sub;return dom?("https://"+dom+"/sora/"+size+"/"+token):""}
function resolveRel(baseUrl,u){var x=s(u);if(!x)return"";if(/^https?:\/\//i.test(x))return x;if(x.indexOf("//")===0)return "https:"+x;try{return new URL(x,baseUrl).href}catch(_e){return""}}
function sssrrHost(u){try{var h=new URL(s(u)).hostname.toLowerCase();return h==="sssrr.org"||h.slice(-10)===".sssrr.org"}catch(_e){return false}}
function qualityOf(v){var t=s(v).toLowerCase();if(/4k|2160/.test(t))return"4K";if(/1080/.test(t))return"1080p";if(/720/.test(t))return"720p";if(/480/.test(t))return"480p";if(/360/.test(t))return"360p";return s(v)}
async function probe(url,ref,quality){try{var r=await g.fetch(url,{method:"GET",headers:{"User-Agent":c.ua,"Referer":ref,"Accept":"*/*","Range":"bytes=0-1023"},redirect:"follow",signal:timeoutSignal(16000)});var st=Number(r.status)||0;if(st!==200&&st!==206)return null;var ct="";try{ct=String(r.headers&&r.headers.get?r.headers.get("content-type")||"":"")}catch(_e){}var ab=await r.arrayBuffer(),u8=new Uint8Array(ab);var isM3u=u8.length>6&&u8[0]===35&&u8[1]===69&&u8[2]===88&&u8[3]===84;if(/mpegurl/i.test(ct)||isM3u){try{var txt=new TextDecoder().decode(u8.slice(0,32));if(/^#EXTM3U/.test(txt))return{url:url,mime:"application/vnd.apple.mpegurl",quality:quality||"HD"}}catch(_e){}return null}if(/video\//i.test(ct)||(u8.length>8&&u8[4]===102&&u8[5]===116&&u8[6]===121&&u8[7]===112))return{url:url,mime:"video/mp4",quality:quality||"HD"};if(st===206){try{var cr=String(r.headers&&r.headers.get?r.headers.get("content-range")||"":"")}catch(_e2){var cr=""}if(/^bytes\s+\d+-\d+\//i.test(cr))return{url:url,mime:"video/mp4",quality:quality||"HD"}}return null}catch(_e){return null}}
async function abyssResolve(frameUrl,pageRef){var page=await req(frameUrl,{ref:pageRef,accept:"text/html",timeout:16000});if(!page||!page.ok||!page.text)return null;var m=/const\s+datas\s*=\s*["']([^"']+)["']/i.exec(page.text)||/datas\s*=\s*["']([^"']+)["']/i.exec(page.text);if(!m)return null;var raw="";try{raw=g.atob(s(m[1]))}catch(_e){return null}var d=null;try{d=JSON.parse(raw)}catch(_e2){return null}if(!d||typeof d!=="object")return null;var mediaObj=d.media;try{if(typeof mediaObj==="string"){var mb=new Uint8Array(mediaObj.length);for(var i=0;i<mediaObj.length;i++)mb[i]=mediaObj.charCodeAt(i)&255;var dec=await aesCtr("decrypt",mb,s(d.user_id)+":"+s(d.slug)+":"+s(d.md5_id));mediaObj=JSON.parse(new TextDecoder().decode(dec))}}catch(_e3){return null}if(!mediaObj||typeof mediaObj!=="object")return null;var base=page.url||frameUrl,cands=[],seen={};function add(u,q){var full=resolveRel(base,u);if(!/^https?:\/\//i.test(full))return;var key=full.toLowerCase();if(seen[key])return;seen[key]=1;cands.push({url:full,quality:qualityOf(q)})}
 var hls=mediaObj.hls;if(hls&&typeof hls==="object"){add(hls.file||hls.url||hls.src||"",hls.label||"");var hs=Array.isArray(hls.sources)?hls.sources:[];for(var hi=0;hi<hs.length;hi++){var hrow=hs[hi]||{};add(hrow.file||hrow.url||hrow.src||"","")}}
 var mp4=mediaObj.mp4||{},domains=Array.isArray(mp4.domains)?mp4.domains:[],rows=(Array.isArray(mp4.sources)?mp4.sources:[]).slice(0,8);for(var si=0;si<rows.length;si++){var src=rows[si]||{},lab=s(src.label||src.quality||""),direct=s(src.file||"");if(!direct&&src.url&&src.path&&!sssrrHost(src.url))direct=s(src.url).replace(/\/+$/,"")+"/"+s(src.path).replace(/^\/+/,"");if(direct)add(direct,lab);try{var sora=await soraUrl(d,src,domains);if(sora)add(sora,lab)}catch(_e4){}}if(!cands.length)return null;cands.sort(function(a,b){function rank(q){return /4k/i.test(q)?4:/1080/.test(q)?3:/720/.test(q)?2:/480|360/.test(q)?1:0}return rank(b.quality)-rank(a.quality)});var tried=0;for(var ci=0;ci<cands.length&&tried<4;ci++){if(!cands[ci].url||cands[ci].url===frameUrl)continue;tried++;var ok=await probe(cands[ci].url,page.url||frameUrl,cands[ci].quality);if(ok)return{url:ok.url,mime:ok.mime,quality:ok.quality,ref:page.url||frameUrl}}return null}
function searchRows(html,base){var out=[],re=/<a\b[^>]*href=["']([^"']+)["'][^>]*>([\s\S]{0,300}?)<\/a>/gi,m;while((m=re.exec(html||""))!==null&&out.length<60){var href=htmlDecode(m[1]);if(!href||/^(?:#|javascript:)/i.test(href))continue;if(/\/(?:search|tag|topics|listofalldocumentaries|series|random|mylist|rss|File|css|img)\b/i.test(href))continue;var text=htmlDecode(stripHtml(m[2])).replace(/\s+/g," ").trim();if(!text)continue;var full=resolveRel(base,href);if(!/^https?:\/\//i.test(full))continue;var path=href.replace(/^https?:\/\/[^/]+/i,"").replace(/[?#].*$/,"");out.push({href:full,text:text,slug:norm(path)})}return out}
function pickRow(rows,titles){var best=null,bs=-1;for(var i=0;i<rows.length;i++){var r=rows[i],sc=0;for(var j=0;j<titles.length;j++){var nt=norm(titles[j]);if(!nt)continue;if(r.slug===nt)sc=Math.max(sc,120);else if(norm(r.text)===nt)sc=Math.max(sc,110);else if(norm(r.text).indexOf(nt)===0)sc=Math.max(sc,70);else if(r.slug.indexOf(nt)>=0)sc=Math.max(sc,50)}if(sc&&sc>bs){bs=sc;best=r}}return best}
async function resolve(args){var q=reqArgs(args);if(!q)return[];var md=await metadata(q);var titles=titleList(md,q);if(!titles.length)return[];var wantYear=yearOf(md);var base=s(c.base).replace(/\/+$/,"");if(!/^https?:\/\//i.test(base))return[];var row=null;for(var ti=0;ti<titles.length&&ti<3&&!row;ti++){var sr=await req(base+"/search?q="+encodeURIComponent(titles[ti]),{ref:base+"/",timeout:Math.max(Number(c.timeout)||12000,15000)});if(!sr||!sr.ok||!sr.text)continue;row=pickRow(searchRows(sr.text,sr.url||base),titles)}if(!row)return[];var page=await req(row.href,{ref:base+"/",timeout:Math.max(Number(c.timeout)||12000,15000)});if(!page||!page.ok||!page.text)return[];var h1m=/<h1\b[^>]*>([\s\S]*?)<\/h1>/i.exec(page.text);if(!h1m)return[];var h1Text=htmlDecode(stripHtml(h1m[1])).replace(/\s+/g," ").trim();var ym=/^(.*?)\s*((?:19|20)\d{2})\s*$/.exec(h1Text);if(!ym)return[];var pageTitle=s(ym[1]),pageYear=s(ym[2]);var nt=norm(pageTitle),matched=false;for(var ti2=0;ti2<titles.length;ti2++){var cand=norm(titles[ti2]);if(cand&&(nt===cand||nt.indexOf(cand)>=0||cand.indexOf(nt)>=0)){matched=true;break}}if(!matched)return[];if(wantYear&&Number(pageYear)!==Number(wantYear))return[];var fm=/<iframe\b[^>]*\bsrc=["']([^"']+)["']/gi,im,frame="";while((im=fm.exec(page.text))!==null){var fu=htmlDecode(im[1]).trim();if(/(?:^|\.)abyssplayer\.com$|(?:^|\.)playhydrax\.com$|(?:^|\.)abyss\.to$/i.test((function(){try{return new URL(resolveRel(page.url||base,fu)).hostname}catch(_e){return""}})())){frame=resolveRel(page.url||base,fu);break}}if(!frame)return[];var res=await abyssResolve(frame,page.url||row.href);if(!res)return[];return[{name:"iHaveNoTV",title:"iHaveNoTV",provider:"ihavenotv",isDirect:true,quality:res.quality||"HD",language:"Original",url:res.url,headers:{"User-Agent":c.ua,"Referer":res.ref||frame,"Accept":"*/*"},mimeType:res.mime,type:/mpegurl/i.test(res.mime||"")?"hls":"mp4",niakvioIdentityAuthority:"provider-source-catalogue-movie-v1",niakvioIdentitySourceTitle:pageTitle,niakvioIdentitySourceYear:pageYear,niakvioIdentitySourceCatalogueBound:true,niakvioIdentityMediaType:"movie",niakvioPresentationOnly:true}]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"ihavenotv",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "base": str(cfg.get("base") or "https://ihavenotv.com").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
        "timeout": int(cfg.get("timeout_ms") or 12000),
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
            "search": "/search?q={title}",
            "player": "abyssplayer/playhydrax iframe -> base64 datas -> AES-CTR media -> Sora token URL",
            "identityAuthority": "provider-source-catalogue-movie-v1",
            "terminal": "2xx video/mp4 or EXTM3U from sora domain",
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
