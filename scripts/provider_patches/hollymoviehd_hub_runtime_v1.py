#!/usr/bin/env python3
"""Generic HollyMovieHD-hub runtime Lego (YESHD / NMovies / HollyMovieHD).

The three public mirrors share the same WordPress catalogue and AJAX flow:

1. Resolve the movie slug or exact TV episode slug (including season 0).
2. Read data-streamkey / data-wpnonce / data-tmdbid from the content page.
3. POST wp-admin/admin-ajax.php action=ajax_getlinkstream.
4. Collect streamsvr/hydrax embeds and let ProviderBase's bounded
   _crawlDirectMedia resolve the terminal media at request time.

No playback proof is created by this Lego. It only adds execution capability.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.GENERIC.HOLLYMOVIEHD_HUB.RUNTIME.V1"
GENERIC_REUSABLE = True
MARKER = "NIAKVIO_HOLLYMOVIEHD_HUB_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_HOLLYMOVIEHD_HUB_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function low(v){return s(v).toLowerCase()}
function slugify(v){var x=low(v);try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/&/g," and ").replace(/['\u2019`]/g,"").replace(/[^a-z0-9]+/g,"-").replace(/^-+|-+$/g,"")}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&quot;|&#34;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function origin(u){try{return new URL(u).origin}catch(_e){return""}}
function projected(row){if(row&&row.state==="ok"&&row.metadata)row=row.metadata;return row&&typeof row==="object"?row:null}
function req(args){
  var first=args&&args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};
  try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
  var media=s((o&&(o.nuvioInputMediaType||o.semanticType||o.canonicalMediaType||o.mediaType||o.media_type||o.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
  if(media==="series"||media==="show"||media==="anime")media="tv";
  if(media!=="movie"&&media!=="tv")return null;
  var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
  if(!/^\d+$/.test(id)||/^0+$/.test(id))return null;
  var seasonRaw=o&&o.season!=null?o.season:(args[2]!=null?args[2]:ctx.season);
  var episodeRaw=o&&o.episode!=null?o.episode:(args[3]!=null?args[3]:ctx.episode);
  var season=media==="tv"?Number(seasonRaw):0,episode=media==="tv"?Number(episodeRaw):0;
  if(media==="tv"){
    if(seasonRaw==null||s(seasonRaw)==="")return null;
    if(!Number.isInteger(season)||season<0||season>200)return null;
    if(!Number.isInteger(episode)||episode<1||episode>5000||episodeRaw==null||s(episodeRaw)==="")return null;
  }
  var md=projected((o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||null)||{};
  return{type:media,tmdbId:id,season:season,episode:episode,metadata:md};
}
async function metadata(q){
  var md=projected(q.metadata);
  if(md&&namesFromMetadata(md).length)return md;
  try{
    var fn=g&&g.__nuvioCoreGetTmdbDataV1;
    if(typeof fn==="function"){
      var ns=q.type==="movie"?"movie":"tv";
      var r=await fn({tmdbId:q.tmdbId,mediaType:ns,tmdbNamespace:ns,season:q.season,episode:q.episode});
      var x=projected(r);if(x)return x;
    }
  }catch(_e){}
  return md||{};
}
function namesFromMetadata(md){
  var out=[],seen={};
  function add(v){
    var x=s(v).replace(/\s*\(\d{4}\)\s*$/,"").trim();
    if(!x)return;var k=slugify(x);if(!k||seen[k])return;seen[k]=1;out.push(x);
  }
  if(md&&typeof md==="object"){
    add(md.title);add(md.name);add(md.original_title);add(md.original_name);
    if(Array.isArray(md.aliases))for(var i=0;i<md.aliases.length;i++)add(md.aliases[i]);
  }
  return out;
}
function yearOf(md){
  var y=s(md&&md.year);if(/^\d{4}$/.test(y))return y;
  var d=s(md&&(md.release_date||md.first_air_date));
  return /^\d{4}/.test(d)?d.slice(0,4):"";
}
function headers(ref,extra){
  var h={"User-Agent":c.userAgent,"Accept":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"en-US,en;q=0.9"};
  if(ref)h.Referer=ref;
  if(extra)for(var k in extra){if(Object.prototype.hasOwnProperty.call(extra,k))h[k]=extra[k]}
  return h;
}
async function get(url,ref){
  try{
    var r=await g.fetch(url,{headers:headers(ref),redirect:"follow"});
    var text="";try{text=await r.text()}catch(_e){}
    return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text||""};
  }catch(_e){return{ok:false,status:0,url:url,text:""}}
}
function isBlocked(r){return !r||r.status===0||r.status===403||r.status===429||r.status>=500}
function attrs(html){
  function a(name){
    var re=new RegExp("\\b"+name+"\\s*=\\s*[\"']([^\"']+)[\"']","i");
    var m=re.exec(html||"");return m?htmlDecode(m[1]):"";
  }
  return{streamkey:a("data-streamkey"),nonce:a("data-wpnonce"),tmdbId:a("data-tmdbid"),imdbId:a("data-imdbid")};
}
function stripTags(v){var src=String(v==null?"":v),out="",i=0;while(i<src.length){if(src.charAt(i)!=="<"){out+=src.charAt(i);i++;continue}var end=src.indexOf(">",i+1);if(end<0){out+=src.slice(i);break}out+=" ";i=end+1}return out}
function titleTag(html){var m=/<title[^>]*>([\s\S]*?)<\/title>/i.exec(html||"");return m?htmlDecode(stripTags(m[1])):""}
function h1(html){var m=/<h1[^>]*>([\s\S]*?)<\/h1>/i.exec(html||"");return m?htmlDecode(stripTags(m[1])):""}
function absolute(url,base){try{return new URL(url,base).href}catch(_e){return""}}
function sameHost(url,base){try{return new URL(url,base).hostname.toLowerCase()===new URL(base).hostname.toLowerCase()}catch(_e){return false}}
function episodePath(url,season,episode){
  try{
    var p=new URL(url).pathname;
    var m=/\/episode\/[^\/?#]+-season-(\d+)-episode-(\d+)(?:\/|$)/i.exec(p);
    return !!(m&&Number(m[1])===Number(season)&&Number(m[2])===Number(episode));
  }catch(_e){return false}
}
function episodeSuffix(url,season,episode){return new RegExp("-season-"+Number(season)+"-episode-"+Number(episode)+"(?:[/?#]|$)","i").test(s(url))}
function titleMatches(text,names){
  var n=slugify(text);if(!n)return false;
  for(var i=0;i<names.length;i++){var k=slugify(names[i]);if(k&&n.indexOf(k)>=0)return true}
  return false;
}
function verifyEpisode(html,finalUrl,q,names,md){
  if(!episodePath(finalUrl,q.season,q.episode))return false;
  var a=attrs(html);
  if(a.tmdbId&&a.tmdbId!==q.tmdbId)return false;
  if(a.imdbId&&md&&md.imdbId&&s(md.imdbId)!==a.imdbId)return false;
  if(a.tmdbId===q.tmdbId)return true;
  return titleMatches(titleTag(html),names)||titleMatches(h1(html),names);
}
function verifyMovie(html,finalUrl,q,names,md){
  var path="";try{path=new URL(finalUrl).pathname}catch(_e){path=""}
  var k=slugify(path).replace(/-\d{4}$/,"");
  var slugOk=false;
  for(var i=0;i<names.length;i++){
    var ks=slugify(names[i]);
    if(ks&&(k===ks||k.indexOf(ks)===0||ks.indexOf(k)===0)){slugOk=true;break}
  }
  if(!slugOk)return false;
  var pageT=titleTag(html)+" "+h1(html);
  var y=yearOf(md);
  if(y&&!new RegExp("\\b"+y+"\\b").test(pageT))return false;
  if(!titleMatches(pageT,names))return false;
  var a=attrs(html);
  if(a.tmdbId&&a.tmdbId!==q.tmdbId)return false;
  return true;
}
function anchors(html){
  var out=[],re=/<a\b[^>]*href\s*=\s*["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/gi,m;
  while((m=re.exec(html||""))!==null){
    out.push({href:htmlDecode(m[1]),text:htmlDecode(stripTags(m[2])),raw:m[0]});
  }
  return out;
}
function findEpisodeLink(html,pageUrl,q,names,base,requireTitle){
  var list=anchors(html);
  for(var i=0;i<list.length;i++){
    var a=list[i],abs=absolute(a.href,pageUrl);
    if(!abs||!sameHost(abs,base))continue;
    if(!episodePath(abs,q.season,q.episode))continue;
    if(requireTitle&&!titleMatches(a.href+" "+a.text,names))continue;
    return abs;
  }
  return "";
}
function findMovieLink(html,pageUrl,names,base,md){
  var list=anchors(html),y=yearOf(md),want={};
  for(var n=0;n<names.length;n++){
    var ks=slugify(names[n]);if(!ks)continue;
    want[ks]=1;if(y)want[ks+"-"+y]=1;
  }
  for(var i=0;i<list.length;i++){
    var a=list[i],abs=absolute(a.href,pageUrl);
    if(!abs||!sameHost(abs,base))continue;
    var p="";try{p=new URL(abs).pathname}catch(_e){p=""}
    var k=slugify(p);
    if(want[k])return abs;
    if(titleMatches(a.text,names)&&(!y||new RegExp("\\b"+y+"\\b").test(a.text)))return abs;
  }
  return "";
}
function qualityOf(text){
  var m=/(\d{3,4})p/i.exec(s(text));
  if(!m)return "";
  var n=Number(m[1]);
  if(n===2160||n===4320)return "4K";
  if(n===1440)return "1440p";
  if(n===1080)return "1080p";
  if(n===720)return "720p";
  if(n===480)return "480p";
  return m[1]+"p";
}
function directMedia(u){return /\.(?:m3u8|mpd|mp4|m4v|mkv|webm)(?:[?#]|$)|(?:\/hls\/|\/dash\/|master\.m3u8)/i.test(s(u))}
function isGoodstreamEmbed(u){try{var x=new URL(u);return /(?:^|\.)goodstream\.cc$/i.test(x.hostname)&&/^\/embed\/[^/?#]+/i.test(x.pathname)}catch(_e){return false}}
function playableGoodstreamUrl(raw){
  var u=s(raw);
  try{
    var x=new URL(u);
    if(!/(?:^|\.)goodstream\.cc$/i.test(x.hostname))return u;
    if(/^\/(?:streamsvr|pl)\//i.test(x.pathname)){
      var parts=x.pathname.split("/").filter(Boolean),last=parts.length?parts[parts.length-1]:"";
      if(last&&!/\.[a-z0-9]{2,5}$/i.test(last))x.pathname=x.pathname.replace(/\/+$/,"")+".m3u8";
    }
    return x.toString();
  }catch(_e){return u}
}
async function resolveGoodstream(embedUrl,pageUrl,quality){
  try{
    var page=await g.fetch(embedUrl,{headers:headers(pageUrl,{"Accept":"text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8"}),redirect:"follow"});
    if(!page||!page.ok)return [];
    var finalUrl=s(page.url)||embedUrl;
    var html=await page.text();
    var match=/id=["']csrf_token["'][^>]*value=["']([^"']+)["']/i.exec(html||"")
      ||/value=["']([^"']+)["'][^>]*id=["']csrf_token["']/i.exec(html||"");
    var csrf=match?htmlDecode(match[1]):"";
    if(!csrf)return [];
    var token="";
    var tokenMatch=/(?:[?&])e=([^&#]*)/.exec(embedUrl||"");
    if(tokenMatch){
      try{token=decodeURIComponent(tokenMatch[1].replace(/\+/g," "))}
      catch(_e){token=tokenMatch[1]||""}
    }
    var originUrl=origin(finalUrl)||"https://goodstream.cc";
    var response=await g.fetch(finalUrl,{
      method:"POST",
      headers:headers(finalUrl,{
        "Accept":"application/json, text/javascript, */*; q=0.01",
        "Content-Type":"application/x-www-form-urlencoded; charset=UTF-8",
        "Origin":originUrl,
        "X-Requested-With":"XMLHttpRequest"
      }),
      body:"token=&csrf_token="+encodeURIComponent(csrf),
      redirect:"follow"
    });
    if(!response||!response.ok)return [];
    var text=await response.text(),data;
    try{data=JSON.parse(text)}catch(_e){return []}
    var list=Array.isArray(data&&data.sources)?data.sources:[];
    var out=[];
    for(var i=0;i<list.length;i++){
      var row=list[i]||{},file=htmlDecode(s(row.file||row.url||row.src));
      if(!file)continue;
      var absoluteUrl="";
      if(/^https?:\/\//i.test(file))absoluteUrl=file;
      else if(file.indexOf("//")===0)absoluteUrl="https:"+file;
      else if(file.charAt(0)==="/")absoluteUrl=originUrl+file;
      else try{absoluteUrl=new URL(file,finalUrl).href}catch(_e){absoluteUrl=""}
      if(!/^https?:\/\//i.test(absoluteUrl))continue;
      if(token){
        try{
          var hash="";
          var hashAt=absoluteUrl.indexOf("#");
          if(hashAt>=0){hash=absoluteUrl.slice(hashAt);absoluteUrl=absoluteUrl.slice(0,hashAt)}
          if(/[?&]e=(?:[&#]|$)/.test(absoluteUrl)){
            absoluteUrl=absoluteUrl.replace(/([?&])e=(?=[&#]|$)/,"$1e="+encodeURIComponent(token));
          }else if(!/[?&]e=[^&#]+/.test(absoluteUrl)){
            absoluteUrl+=(absoluteUrl.indexOf("?")>=0?"&":"?")+"e="+encodeURIComponent(token);
          }
          absoluteUrl+=hash;
        }catch(_e){}
      }
      absoluteUrl=playableGoodstreamUrl(absoluteUrl);
      var sourceLabel=s(row.label||row.name||row.server);
      try{
        var sourcePath=new URL(absoluteUrl).pathname;
        if(/^\/streamsvr\//i.test(sourcePath))sourceLabel=sourceLabel||"LS-25";
        else if(/^\/pl\//i.test(sourcePath))sourceLabel=sourceLabel||"GS-25";
      }catch(_e){}
      out.push({
        url:absoluteUrl,
        quality:quality||"",
        label:sourceLabel,
        type:"hls",
        mimeType:"application/vnd.apple.mpegurl",
        isDirect:true,
        headers:{"Referer":finalUrl,"Origin":originUrl}
      });
    }
    return out;
  }catch(_e){return []}
}
function isAbyssEmbed(u){try{var h=new URL(u).hostname.toLowerCase();return /(^|\.)abyssplayer\.com$|(^|\.)playhydrax\.com$|(^|\.)abyss\.to$/i.test(h)}catch(_e){return false}}
function abUtf8(v){var str=String(v),out=[];for(var i=0;i<str.length;i++){var ch=str.charCodeAt(i);if(ch<128){out.push(ch)}else if(ch<2048){out.push(192|(ch>>6),128|(ch&63))}else if(ch>=55296&&ch<=56319&&i+1<str.length){var lo=str.charCodeAt(++i),cp=65536+((ch-55296)<<10)+(lo-56320);out.push(240|(cp>>18),128|((cp>>12)&63),128|((cp>>6)&63),128|(cp&63))}else{out.push(224|(ch>>12),128|((ch>>6)&63),128|(ch&63))}}return new Uint8Array(out)}
function abMd5(bytes){var K=[],i;for(i=0;i<64;i++)K[i]=Math.floor(Math.abs(Math.sin(i+1))*4294967296);var S=[7,12,17,22,7,12,17,22,7,12,17,22,7,12,17,22,5,9,14,20,5,9,14,20,5,9,14,20,5,9,14,20,4,11,16,23,4,11,16,23,4,11,16,23,4,11,16,23,6,10,15,21,6,10,15,21,6,10,15,21,6,10,15,21];var len=bytes.length,bitLen=len*8,padLen=(((len+8)>>6)+1)<<6,msg=new Uint8Array(padLen);msg.set(bytes);msg[len]=128;var lo=(bitLen>>>0),hi=Math.floor(bitLen/4294967296)>>>0;msg[padLen-8]=lo&255;msg[padLen-7]=(lo>>>8)&255;msg[padLen-6]=(lo>>>16)&255;msg[padLen-5]=(lo>>>24)&255;msg[padLen-4]=hi&255;msg[padLen-3]=(hi>>>8)&255;msg[padLen-2]=(hi>>>16)&255;msg[padLen-1]=(hi>>>24)&255;var a0=1732584193,b0=4023233417,c0=2562383102,d0=271733878;for(var off=0;off<padLen;off+=64){var M=[];for(i=0;i<16;i++){var j=off+i*4;M[i]=(msg[j]|(msg[j+1]<<8)|(msg[j+2]<<16)|(msg[j+3]<<24))>>>0}var A=a0,B=b0,C=c0,D=d0;for(i=0;i<64;i++){var F,gi;if(i<16){F=(B&C)|(~B&D);gi=i}else if(i<32){F=(D&B)|(~D&C);gi=(5*i+1)%16}else if(i<48){F=B^C^D;gi=(3*i+5)%16}else{F=C^(B|~D);gi=(7*i)%16}F=(F+A+K[i]+M[gi])>>>0;var tmp=D,sh=S[i];D=C;C=B;B=(B+((F<<sh)|(F>>>(32-sh))))>>>0;A=tmp}a0=(a0+A)>>>0;b0=(b0+B)>>>0;c0=(c0+C)>>>0;d0=(d0+D)>>>0}var out=new Uint8Array(16),vals=[a0,b0,c0,d0];for(var vi=0;vi<4;vi++){var v=vals[vi];out[vi*4]=v&255;out[vi*4+1]=(v>>>8)&255;out[vi*4+2]=(v>>>16)&255;out[vi*4+3]=(v>>>24)&255}return out}
function abHex(bytes){var out="";for(var i=0;i<bytes.length;i++){var h=bytes[i].toString(16);out+=h.length<2?"0"+h:h}return out}
function abDeriveKey(seed){var cleaned=s(seed),dot=cleaned.indexOf(".");if(dot>=0)cleaned=cleaned.slice(0,dot)+cleaned.slice(dot+1);cleaned=cleaned.replace(/[:]/g,"").replace(/-/g,"");var src;if(cleaned&&/^\d+$/.test(cleaned)){var arr=[];for(var i=0;i<seed.length;i++){var ch=seed.charAt(i);arr.push(/\d/.test(ch)?Number(ch):seed.charCodeAt(i)&255)}src=new Uint8Array(arr)}else{src=abUtf8(seed)}var hex=abHex(abMd5(src)),out=new Uint8Array(32);for(var k=0;k<32;k++)out[k]=hex.charCodeAt(k);return out}
async function abCtr(mode,data,seed){var subtle=(g.crypto&&g.crypto.subtle)||(typeof crypto!=="undefined"&&crypto.subtle);if(!subtle)throw new Error("subtle");var keyBytes=abDeriveKey(seed);var key=await subtle.importKey("raw",keyBytes,{name:"AES-CTR"},false,[mode]);var res=await subtle[mode]({name:"AES-CTR",counter:keyBytes.slice(0,16),length:64},key,data);return new Uint8Array(res)}
function abB64(bytes){var bin="";for(var i=0;i<bytes.length;i++)bin+=String.fromCharCode(bytes[i]&255);return g.btoa(bin)}
function abStripEq(v){return s(v).replace(/=+$/,"")}
function sssrrHost(u){try{var h=new URL(s(u)).hostname.toLowerCase();return h==="sssrr.org"||h.slice(-10)===".sssrr.org"}catch(_e){return false}}
async function abSoraUrl(d,src,domains){var size=s(src.size),resId=s(src.res_id),md5id=s(d.md5_id),slug=s(d.slug),sub=s(src.sub);if(!size||!resId||!md5id||!slug||!sub)return"";var path="/mp4/"+md5id+"/"+resId+"/"+size+"?v="+slug;var enc=await abCtr("encrypt",abUtf8(path),size);var token=abStripEq(abB64(abUtf8(abStripEq(abB64(enc)))));var dom="";for(var i=0;i<domains.length;i++){if(s(domains[i]).indexOf(sub)>=0){dom=s(domains[i]);break}}if(!dom&&sub.indexOf(".")>0)dom=sub;return dom?("https://"+dom+"/sora/"+size+"/"+token):""}
async function abProbe(url,ref){try{var r=await g.fetch(url,{method:"GET",headers:{"User-Agent":c.userAgent,"Referer":ref,"Accept":"*/*","Range":"bytes=0-1023"},redirect:"follow"});var st=Number(r.status)||0;if(st!==200&&st!==206)return null;var ct="";try{ct=String(r.headers&&r.headers.get?r.headers.get("content-type")||"":"")}catch(_e){}var ab=await r.arrayBuffer(),u8=new Uint8Array(ab);var isM=u8.length>6&&u8[0]===35&&u8[1]===69&&u8[2]===88&&u8[3]===84;if(/mpegurl/i.test(ct)||isM){try{if(/^#EXTM3U/.test(new TextDecoder().decode(u8.slice(0,32))))return{mime:"application/vnd.apple.mpegurl"}}catch(_e){}return null}if(/video\//i.test(ct)||(u8.length>8&&u8[4]===102&&u8[5]===116&&u8[6]===121&&u8[7]===112))return{mime:"video/mp4"};if(st===206){try{var cr=String(r.headers&&r.headers.get?r.headers.get("content-range")||"":"")}catch(_e2){var cr=""}if(/^bytes\s+\d+-\d+\//i.test(cr))return{mime:"video/mp4"}}return null}catch(_e){return null}}
async function resolveHubAbyss(embedUrl,pageUrl,qualityHint){try{
  var page=await get(embedUrl,pageUrl);if(!page||!page.ok||!page.text)return[];
  var m=/const\s+datas\s*=\s*["']([^"']+)["']/i.exec(page.text)||/datas\s*=\s*["']([^"']+)["']/i.exec(page.text);if(!m)return[];
  var raw="";try{raw=g.atob(s(m[1]))}catch(_e){return[]}
  var d=null;try{d=JSON.parse(raw)}catch(_e2){return[]}if(!d||typeof d!=="object")return[];
  var mediaObj=d.media;if(typeof mediaObj==="string"){var mb=new Uint8Array(mediaObj.length);for(var i=0;i<mediaObj.length;i++)mb[i]=mediaObj.charCodeAt(i)&255;mediaObj=JSON.parse(new TextDecoder().decode(await abCtr("decrypt",mb,s(d.user_id)+":"+s(d.slug)+":"+s(d.md5_id))))}
  if(!mediaObj||typeof mediaObj!=="object")return[];
  var baseUrl=page.url||embedUrl,cands=[],seen={};
  function add(u,q){var full=absolute(u,baseUrl);if(!/^https?:\/\//i.test(full))return;var key=full.toLowerCase();if(seen[key])return;seen[key]=1;cands.push({url:full,quality:qualityOf(q)||s(q)||qualityHint||""})}
  var hls=mediaObj.hls;if(hls&&typeof hls==="object"){add(hls.file||hls.url||hls.src||"",hls.label||"");var hs=Array.isArray(hls.sources)?hls.sources:[];for(var hi=0;hi<hs.length;hi++){var hrow=hs[hi]||{};add(hrow.file||hrow.url||hrow.src||"",hrow.label||"")}}
  var mp4=mediaObj.mp4||{},domains=Array.isArray(mp4.domains)?mp4.domains:[],srcs=(Array.isArray(mp4.sources)?mp4.sources:[]).slice(0,8);
  for(var si=0;si<srcs.length;si++){var src=srcs[si]||{},lab=s(src.label||src.quality||""),direct=s(src.file||"");if(!direct&&src.url&&src.path&&!sssrrHost(src.url))direct=s(src.url).replace(/\/+$/,"")+"/"+s(src.path).replace(/^\/+/,"");if(direct)add(direct,lab);try{var su=await abSoraUrl(d,src,domains);if(su)add(su,lab)}catch(_e3){}}
  if(!cands.length)return[];
  cands.sort(function(a,b){function rank(q){return /4k/i.test(q)?4:/1080/.test(q)?3:/720/.test(q)?2:/480|360/.test(q)?1:0}return rank(b.quality)-rank(a.quality)});
  var ref=page.url||embedUrl,tried=0;
  for(var ci=0;ci<cands.length&&tried<4;ci++){if(!cands[ci].url||cands[ci].url===embedUrl)continue;tried++;var ok=await abProbe(cands[ci].url,ref);if(ok){var isHls=/mpegurl/i.test(ok.mime);return[{url:cands[ci].url,quality:cands[ci].quality||qualityHint||"HD",label:"Abyss",server:"hydrax",type:isHls?"hls":"mp4",mimeType:ok.mime,isDirect:true,headers:{Referer:ref,"Accept":"*/*","User-Agent":c.userAgent}}]}}
  for(var fi=0;fi<cands.length;fi++){if(!cands[fi].url||cands[fi].url===embedUrl)continue;var ch=/^#EXTM3U/i.test(cands[fi].url)||/\.m3u8(?:[?#]|$)/i.test(cands[fi].url);return[{url:cands[fi].url,quality:cands[fi].quality||qualityHint||"HD",label:"Abyss",server:"hydrax",type:ch?"hls":"mp4",mimeType:ch?"application/vnd.apple.mpegurl":"video/mp4",isDirect:true,headers:{Referer:ref,"Accept":"*/*","User-Agent":c.userAgent}}]}
  return[];
}catch(_e){return[]}}
function seedRows(data){
  var rows=[],index={},bareIndex={};
  function add(url,quality,server){
    url=htmlDecode(s(url));
    if(!/^https?:\/\//i.test(url))return;
    var host="",path="",search="";
    try{var u=new URL(url);host=u.hostname.toLowerCase();path=u.pathname;search=u.search||""}catch(_e){host="";path="";search=""}
    var shared=/goodstream|streamsvr/i.test(host);
    var key=host?host+path+search:url;
    if(shared){
      var bareKey=host+path,existingBare=bareIndex[bareKey];
      if(existingBare){
        if(!search){if(quality&&!existingBare.quality)existingBare.quality=quality;return}
        if(!existingBare.query){
          var idx=rows.indexOf(existingBare);
          if(idx>=0){
            var replacement={url:url,quality:quality||existingBare.quality||"",server:server||existingBare.server||"streamsvr",query:search};
            rows[idx]=replacement;
            delete index[bareKey];
            index[key]=replacement;
            bareIndex[bareKey]=replacement;
            return;
          }
        }
      }
    }
    if(index[key]){
      if(quality&&!index[key].quality)index[key].quality=quality;
      return;
    }
    var item={url:url,quality:quality||"",server:server||"streamsvr",query:search};
    index[key]=item;
    if(shared)bareIndex[host+path]=item;
    rows.push(item);
  }
  function bag(value,quality,server){
    if(!value)return;
    if(typeof value==="string"){add(value,quality,server);return}
    if(Array.isArray(value)){
      for(var i=0;i<value.length;i++)bag(value[i],quality,server);
      return;
    }
    if(typeof value!=="object")return;
    if(typeof value.url==="string"||typeof value.file==="string"||typeof value.src==="string"){
      add(value.url||value.file||value.src,quality||qualityOf(value.quality||value.label||""),value.server||server);
    }
    var keys=["servers_iframe","servers","sources","streams","iframe","urls"];
    for(var k=0;k<keys.length;k++){
      var sub=value[keys[k]];
      if(sub==null)continue;
      if(typeof sub==="string"){add(sub,quality,keys[k]);continue}
      if(Array.isArray(sub)){
        for(var j=0;j<sub.length;j++){
          var item=sub[j];
          if(typeof item==="string")add(item,quality,keys[k]);
          else bag(item,quality,item&&item.server||keys[k]);
        }
        continue;
      }
      if(typeof sub==="object"){
        for(var name in sub){
          if(!Object.prototype.hasOwnProperty.call(sub,name))continue;
          var val=sub[name];
          if(typeof val==="string")add(val,quality,name);
          else bag(val,quality,val&&val.server||name);
        }
      }
    }
  }
  if(data&&data.servers_iframe)bag({servers_iframe:data.servers_iframe},"","streamsvr");
  var mq=data&&data.mq;
  if(mq){
    var list=Array.isArray(mq)?mq:(typeof mq==="object"?Object.keys(mq).map(function(k){return mq[k]}):[]);
    for(var i=0;i<list.length;i++){
      var row=list[i]||{},q=qualityOf(row.title||row.label||row.tag||"");
      if(row.url||row.file||row.src)add(row.url||row.file||row.src,q,row.server||"mq");
      if(row.servers_iframe)bag({servers_iframe:row.servers_iframe},q,"streamsvr");
    }
  }
  if(data&&typeof data.url==="string")add(data.url,qualityOf(data.label||data.quality||""),"direct");
  return rows;
}
async function ajax(base,pageUrl,a,q,md){
  var body="action=ajax_getlinkstream&streamkey="+encodeURIComponent(a.streamkey)
    +"&nonce="+encodeURIComponent(a.nonce)
    +"&imdbid="+encodeURIComponent(a.imdbId||s(md&&md.imdbId)||"")
    +"&tmdbid="+encodeURIComponent(a.tmdbId||q.tmdbId);
  try{
    var r=await g.fetch(base+"/wp-admin/admin-ajax.php",{
      method:"POST",
      headers:headers(pageUrl,{
        "Accept":"application/json,text/plain,*/*",
        "Content-Type":"application/x-www-form-urlencoded; charset=UTF-8",
        "Origin":origin(base),
        "X-Requested-With":"XMLHttpRequest"
      }),
      body:body,
      redirect:"follow"
    });
    if(!r||!r.ok)return null;
    var txt=await r.text();
    try{return JSON.parse(txt)}catch(_e){return null}
  }catch(_e){return null}
}
async function streamsFromPage(pageUrl,data,q,meta,names){
  var seeds=seedRows(data),out=[],seen={},max=Math.max(1,Number(c.maxStreams)||20);
  var epTag=q.type==="tv"?" - S"+q.season+"E"+q.episode:"";
  for(var i=0;i<seeds.length&&out.length<max;i++){
    var seed=seeds[i],u=s(seed.url);
    if(!/^https?:\/\//i.test(u))continue;
    var rows=[];
    if(isGoodstreamEmbed(u)){
      rows=await resolveGoodstream(u,pageUrl,seed.quality||"");
      if(!rows.length){
        try{
          if(typeof _crawlDirectMedia==="function"){
            rows=await _crawlDirectMedia([u],pageUrl,Math.max(1,Math.min(3,Number(c.maxDepth)||2)));
          }
        }catch(_e){rows=[]}
      }
    }else if(isAbyssEmbed(u)){
      try{
        if(typeof _crawlDirectMedia==="function"){
          rows=await _crawlDirectMedia([u],pageUrl,Math.max(1,Math.min(3,Number(c.maxDepth)||2)));
        }
      }catch(_e){rows=[]}
      if(!rows.length&&!out.length){
        rows=await resolveHubAbyss(u,pageUrl,seed.quality||"");
      }
    }else if(directMedia(u)){
      rows=[{url:playableGoodstreamUrl(u),isDirect:true,quality:seed.quality||"",headers:{"Referer":pageUrl,"User-Agent":c.userAgent}}];
    }else{
      try{
        if(typeof _crawlDirectMedia==="function"){
          rows=await _crawlDirectMedia([u],pageUrl,Math.max(1,Math.min(3,Number(c.maxDepth)||2)));
        }
      }catch(_e){rows=[]}
    }
    if(!Array.isArray(rows))continue;
    for(var j=0;j<rows.length&&out.length<max;j++){
      var row=rows[j]||{},url=playableGoodstreamUrl(s(row.url));
      if(!/^https?:\/\//i.test(url))continue;
      var rowLabel=s(row.label||row.sourceLabel||row.server||seed.server||"");
      var dedupeKey=url+"|"+rowLabel;
      if(seen[dedupeKey])continue;
      seen[dedupeKey]=1;
      var x=Object.assign({},row);
      x.url=url;
      x.provider=c.provider;
      var qual=qualityOf(x.quality||x.label||x.name||"")||s(seed.quality)||"";
      if(qual&&qual!=="auto")x.quality=qual;else delete x.quality;
      x.sourceLabel=rowLabel||s(seed.server)||"";
      x.server=s(seed.server)||rowLabel||"streamsvr";
      x.sourceName=x.server;
      x.sourceProvider=x.server;
      var streamLabel=x.sourceLabel;
      x.name=c.name+(streamLabel?" | "+streamLabel:"");
      x.title=x.name+(q.type==="tv"?" - S"+q.season+"E"+q.episode:"")+(x.quality?" - "+x.quality:"");
      x.language=s(x.language)||"en";
      if(q.type==="tv"){x.season=q.season;x.episode=q.episode}
      var inherited=(x.headers&&typeof x.headers==="object")?x.headers:{};
      x.headers=Object.assign({"User-Agent":c.userAgent,"Referer":finalReferer(row,u,pageUrl),"Origin":origin(u)||origin(pageUrl)},inherited);
      x.isDirect=x.isDirect===true||directMedia(url)||/\.m3u8(?:[?#]|$)/i.test(url);
      if(q.type==="movie"){
        x.niakvioIdentityAuthority="provider-source-catalogue-movie-v1";
        x.niakvioIdentityMediaType="movie";
        x.niakvioIdentitySourceTitle=s(names&&names.length?names[0]:"");
        x.niakvioIdentitySourceYear=yearOf(q.metadata||meta)||s(q.year||"");
        x.niakvioIdentitySourceCatalogueBound=true;
      }else{
        x.niakvioIdentityAuthority="provider-title-slug-v1";
        x.niakvioIdentityMediaType=q.type;
        x.niakvioIdentitySeason=q.type==="tv"?q.season:0;
        x.niakvioIdentityEpisode=q.type==="tv"?q.episode:0;
      }
      x.niakvioPresentationOnly=true;
      if(/goodstream\.cc\/streamsvr\//i.test(url)||/goodstream\.cc\/pl\//i.test(url)){x.mimeType="application/vnd.apple.mpegurl";x.type="hls"}
      out.push(x);
    }
  }
  return out;
}
function finalReferer(row,u,pageUrl){var h=row&&row.headers&&typeof row.headers==="object"?row.headers:{};var r=h.Referer||h.referer||"";return s(r)||u||pageUrl}
async function fromPage(base,pageUrl,html,q,meta,names){
  var a=attrs(html);
  if(!a.streamkey||!a.nonce)return{blocked:false,contentFound:false,streams:[]};
  var data=await ajax(base,pageUrl,a,q,meta);
  if(!data)return{blocked:false,contentFound:true,streams:[]};
  var streams=await streamsFromPage(pageUrl,data,q,meta,names);
  return{blocked:false,contentFound:true,streams:streams};
}
async function searchEpisode(base,q,meta,names){
  var title=names[0]||"";
  if(!title)return{blocked:false,contentFound:false,streams:[]};
  var sr=await get(base+"/?s="+encodeURIComponent(title),base+"/");
  if(isBlocked(sr))return{blocked:true,contentFound:false,streams:[]};
  if(!sr.ok)return{blocked:false,contentFound:false,streams:[]};
  var link=findEpisodeLink(sr.text,sr.url||base+"/",q,names,base,true);
  if(!link)return{blocked:false,contentFound:false,streams:[]};
  var er=await get(link,sr.url||base+"/");
  if(isBlocked(er))return{blocked:true,contentFound:false,streams:[]};
  if(er.ok&&verifyEpisode(er.text,er.url||link,q,names,meta)){
    var a=attrs(er.text);
    if(a.streamkey&&a.nonce)return await fromPage(base,er.url||link,er.text,q,meta,names);
  }
  return{blocked:false,contentFound:false,streams:[]};
}
async function searchMovie(base,q,meta,names){
  var title=names[0]||"",y=yearOf(meta);
  if(!title)return{blocked:false,contentFound:false,streams:[]};
  var sr=await get(base+"/?s="+encodeURIComponent(title+(y?" "+y:"")),base+"/");
  if(isBlocked(sr))return{blocked:true,contentFound:false,streams:[]};
  if(!sr.ok)return{blocked:false,contentFound:false,streams:[]};
  var link=findMovieLink(sr.text,sr.url||base+"/",names,base,meta);
  if(!link)return{blocked:false,contentFound:false,streams:[]};
  var mr=await get(link,sr.url||base+"/");
  if(isBlocked(mr))return{blocked:true,contentFound:false,streams:[]};
  if(mr.ok&&verifyMovie(mr.text,mr.url||link,q,names,meta)){
    var a=attrs(mr.text);
    if(a.streamkey&&a.nonce)return await fromPage(base,mr.url||link,mr.text,q,meta,names);
  }
  return{blocked:false,contentFound:false,streams:[]};
}
async function oneBase(base,q,meta,names){
  base=base.replace(/\/+$/,"");
  var slug0=slugify(names[0]||"");
  if(!slug0)return{blocked:false,contentFound:false,streams:[]};
  if(q.type==="movie"){
    var y=yearOf(meta),candidates=[];
    if(y)candidates.push(base+"/"+slug0+"-"+y);
    candidates.push(base+"/"+slug0);
    for(var i=0;i<candidates.length;i++){
      var cu=candidates[i],mr=await get(cu,base+"/");
      if(isBlocked(mr))return{blocked:true,contentFound:false,streams:[]};
      if(mr.ok&&verifyMovie(mr.text,mr.url||cu,q,names,meta)){
        var ma=attrs(mr.text);
        if(ma.streamkey&&ma.nonce)return await fromPage(base,mr.url||cu,mr.text,q,meta,names);
      }
      if(!mr.ok&&mr.status!==404)break;
    }
    return await searchMovie(base,q,meta,names);
  }
  var epUrl=base+"/episode/"+slug0+"-season-"+q.season+"-episode-"+q.episode;
  var er=await get(epUrl,base+"/");
  if(isBlocked(er))return{blocked:true,contentFound:false,streams:[]};
  if(er.ok&&verifyEpisode(er.text,er.url||epUrl,q,names,meta)){
    var ea=attrs(er.text);
    if(ea.streamkey&&ea.nonce)return await fromPage(base,er.url||epUrl,er.text,q,meta,names);
  }
  var slugs=[slug0];
  for(var n=1;n<names.length&&slugs.length<2;n++){
    var sn=slugify(names[n]);if(sn&&slugs.indexOf(sn)<0)slugs.push(sn);
  }
  for(var z=0;z<slugs.length;z++){
    var seriesUrl=base+"/series/"+slugs[z]+"-season-"+q.season;
    var sr=await get(seriesUrl,base+"/");
    if(isBlocked(sr))return{blocked:true,contentFound:false,streams:[]};
    if(!sr.ok)continue;
    var link=findEpisodeLink(sr.text,sr.url||seriesUrl,q,names,base,false);
    if(!link)continue;
    var lr=await get(link,sr.url||seriesUrl);
    if(isBlocked(lr))return{blocked:true,contentFound:false,streams:[]};
    if(lr.ok&&verifyEpisode(lr.text,lr.url||link,q,names,meta)){
      var la=attrs(lr.text);
      if(la.streamkey&&la.nonce)return await fromPage(base,lr.url||link,lr.text,q,meta,names);
    }
  }
  return await searchEpisode(base,q,meta,names);
}
async function resolve(args){
  var q=req(args);if(!q)return[];
  var meta=await metadata(q),names=namesFromMetadata(meta);
  if(!names.length)return[];
  var bases=Array.isArray(c.bases)&&c.bases.length?c.bases:[c.base];
  var limit=Math.max(1,Math.min(4,Number(c.maxBases)||bases.length||1));
  var maxStreams=Math.max(1,Number(c.maxStreams)||20),out=[],seen={},tried=0;
  for(var i=0;i<bases.length&&tried<limit&&out.length<maxStreams;i++){
    var base=s(bases[i]).replace(/\/+$/,"");
    if(!/^https?:\/\//i.test(base))continue;
    tried++;
    var result=await oneBase(base,q,meta,names);
    if(result&&Array.isArray(result.streams)){
      for(var si=0;si<result.streams.length&&out.length<maxStreams;si++){
        var row=result.streams[si]||{};
        var key=s(row.url)+"|"+s(row.sourceLabel||row.server||"");
        if(!s(row.url)||seen[key])continue;
        seen[key]=1;
        out.push(row);
      }
    }
  }
  return out;
}
function install(o,k){
  if(!o||typeof o[k]!=="function"||o[k].__niakvioHollymoviehdHubV1)return false;
  var fn=async function(){try{return await resolve(arguments)}catch(_e){return[]}};
  fn.__niakvioHollymoviehdHubV1=true;o[k]=fn;return true;
}
var installed=false;
try{if(typeof module!=="undefined"&&module.exports)installed=install(module.exports,"getStreams")||installed}catch(_e){}
try{
  if(g&&typeof g.getStreams==="function"){
    if(installed&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;
    else install(g,"getStreams");
  }
}catch(_e){}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:c.provider,resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    provider = str(cfg.get("provider") or "").strip().casefold().replace("_", "-")
    if not provider:
        raise ValueError("HollyMovieHD hub Lego requires options.provider")
    bases = cfg.get("bases")
    if not isinstance(bases, list) or not bases:
        base = str(cfg.get("base") or "").strip().rstrip("/")
        bases = [base] if base else []
    clean_bases: list[str] = []
    for value in bases:
        item = str(value or "").strip().rstrip("/")
        if item.startswith(("http://", "https://")) and item not in clean_bases:
            clean_bases.append(item)
    if not clean_bases:
        raise ValueError("HollyMovieHD hub Lego requires at least one http(s) base")
    payload = {
        "provider": provider,
        "name": str(cfg.get("name") or provider).strip() or provider,
        "bases": clean_bases,
        "maxBases": max(1, min(4, int(cfg.get("max_bases") or cfg.get("maxBases") or len(clean_bases)))),
        "maxDepth": max(1, min(3, int(cfg.get("max_depth") or cfg.get("maxDepth") or 2))),
        "maxStreams": max(1, min(40, int(cfg.get("max_streams") or cfg.get("maxStreams") or 20))),
        "userAgent": str(
            cfg.get("user_agent")
            or cfg.get("userAgent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"
        ),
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
            "runtimeFamily": "hollymoviehd-shared-wordpress-ajax-hub-v1",
            "identity": "tmdb-metadata-title-slug-plus-exact-season-episode-or-movie-year",
            "identityAuthority": "provider-owned-wordpress-catalogue-exact-slug-v1",
            "runtimeResolverRegistration": True,
            "terminal": "providerbase-bounded-direct-media-crawler",
            "seasonZeroSupported": True,
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
            "playbackProofClaimed": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
