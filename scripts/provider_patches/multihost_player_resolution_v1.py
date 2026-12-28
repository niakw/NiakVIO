#!/usr/bin/env python3
"""Shared bounded resolver for multi-hoster embed pages.

The helper is injected inside provider runtime wrappers. It never executes
upstream JavaScript: Dean Edwards packing, base64/reverse/XOR obfuscation and
Voe JSON transforms are decoded structurally. Every candidate URL must pass a
live 2xx proof (#EXTM3U for HLS, video content/range proof for direct MP4).

A single embed page can expose several distinct source URLs (different paths
or query strings). They are all returned as separate streams by
``mhResolveEmbedAll``.
"""
from __future__ import annotations

MARKER = "NIAKVIO_MULTIHOST_PLAYER_RESOLUTION_V1"

JS = r'''
/* NIAKVIO_MULTIHOST_PLAYER_RESOLUTION_V1 */
function mhS(v){return String(v==null?"":v).trim()}
function mhHost(u){try{return new URL(u).hostname.toLowerCase()}catch(_e){return""}}
function mhHeaders(accept,ref,extra){var h={"User-Agent":(typeof c!=="undefined"&&c&&(c.ua||c.userAgent||c.user_agent))||"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/145 Safari/537.36","Accept":accept||"*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7"};if(ref)h.Referer=ref;if(extra)for(var k in extra)if(Object.prototype.hasOwnProperty.call(extra,k))h[k]=extra[k];return h}
function mhAbort(timeout){var ctrl=typeof AbortController!=="undefined"?new AbortController():null,tid=ctrl?setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||8000):null;return{ctrl:ctrl,tid:tid}}
function mhDec(v){return mhS(v).replace(/\\\//g,"/").replace(/\\u002f/gi,"/").replace(/\\x2f/gi,"/").replace(/\\u003d/gi,"=").replace(/\\x3d/gi,"=").replace(/&quot;/gi,'"').replace(/&#0?39;|&#x27;/gi,"'").replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;|\\u0026|\\x26/gi,"&")}
function mhRot13(v){return String(v||"").replace(/[a-zA-Z]/g,function(ch){var c=ch.charCodeAt(0),b=c<91?65:97;return String.fromCharCode(((c-b+13)%26)+b)})}
function mhB64(v){var x=mhS(v).replace(/-/g,"+").replace(/_/g,"/").replace(/[^A-Za-z0-9+/=]/g,"");var pad=x.length%4;if(pad)x+="=".repeat(4-pad);try{if(typeof atob==="function")return atob(x);if(typeof Buffer!=="undefined")return Buffer.from(x,"base64").toString("binary")}catch(_e){}return""}
function mhToBase(n,a){var d="0123456789abcdefghijklmnopqrstuvwxyz",o="";while(true){o=d.charAt(n%a)+o;n=Math.floor(n/a);if(n<=0)break}return o}
function mhSkipWs(src,pos){while(pos<src.length&&/\s/.test(src.charAt(pos)))pos++;return pos}
function mhReadQuote(src,pos){pos=mhSkipWs(src,pos);var q=src.charAt(pos);if(q!=="'"&&q!=='"')return null;var out="",i=pos+1;for(;i<src.length&&i-pos<262144;i++){var ch=src.charAt(i);if(ch==="\\"){out+=ch;if(i+1<src.length)out+=src.charAt(++i);continue}if(ch===q)return{value:out,next:i+1};out+=ch}return null}
function mhReadInt(src,pos){pos=mhSkipWs(src,pos);var st=pos;while(pos<src.length&&/[0-9]/.test(src.charAt(pos)))pos++;return pos>st?{value:src.slice(st,pos),next:pos}:null}
function mhUnpackOne(text){
  try{
    var full=String(text||"").slice(0,262144),hm=/eval\s*\(\s*function\s*\(\s*p\s*,\s*a\s*,\s*c\s*,\s*k\s*,\s*e\s*,\s*d\s*\)\s*\{/.exec(full);
    if(!hm)return"";
    var call=-1,scan=hm.index+hm[0].length;while(scan<full.length){var close=full.indexOf("}",scan);if(close<0)break;var after=mhSkipWs(full,close+1);if(full.charAt(after)==="("){call=after;break}scan=close+1}
    if(call<0)return"";
    var i=call+1,payload=mhReadQuote(full,i);if(!payload)return"";i=mhSkipWs(full,payload.next);if(full.charAt(i)!==",")return"";i++;
    var radix=mhReadInt(full,i);if(!radix)return"";i=mhSkipWs(full,radix.next);if(full.charAt(i)!==",")return"";i++;
    var count=mhReadInt(full,i);if(!count)return"";i=mhSkipWs(full,count.next);if(full.charAt(i)!==",")return"";i++;
    var words=mhReadQuote(full,i);if(!words)return"";i=mhSkipWs(full,words.next);if(full.slice(i,i+6)!==".split")return"";i=mhSkipWs(full,i+6);if(full.charAt(i)!=="(")return"";i=mhSkipWs(full,i+1);
    var sep=mhReadQuote(full,i);if(!sep||sep.value!=="|")return"";
    var p=payload.value.replace(/\\'/g,"'").replace(/\\\\/g,"\\"),a=parseInt(radix.value,10)||36,c=parseInt(count.value,10)||0,k=words.value.split("|");
    if(!a||!c||!k.length||c>10000)return"";
    while(c>0){c--;if(k[c]){try{p=p.replace(new RegExp("\\b"+mhToBase(c,a).replace(/[.*+?^${}()|[\]\\]/g,"\\$&")+"\\b","g"),function(){return k[c]})}catch(_e){}}}
    return p;
  }catch(_e2){return""}
}
function mhUnpack(text){
  var full=mhS(text),out=full,cur=full;
  for(var i=0;i<4;i++){var dec=mhUnpackOne(cur);if(!dec)break;out+="\n"+dec;cur=dec}
  return out===full?"":out.slice(full.length);
}
function mhRejected(u){return !u||!/^https?:\/\//i.test(u)||/test-videos\.co\.uk|big_buck_bunny|\/troll\/|troll\.m3u8|_fsvHls|doubleclick|googlesyndication|googleadservices|googletagmanager|facebook\.com\/plugins|cloudflareinsights|\.js(?:[?#]|$)|\.mjs(?:[?#]|$)|\.css(?:[?#]|$)|\.map(?:[?#]|$)|\.(?:png|jpe?g|gif|svg|ico|webp|woff2?|ttf|otf|eot|vtt|srt|ass|ssa|json|xml|txt|html?)(?:[?#]|$)/i.test(u)}
function mhAbs(u,base){var x=mhDec(u).replace(/^\/\//,"https://").replace(/[),;\]'"<>]+$/g,"");if(!x)return"";try{var b=base||"https://localhost/",r=new URL(x,b).toString();if(!/^(?:[a-z][a-z0-9+.-]*:)?\/\//i.test(x)){var bu=new URL(b),ru=new URL(r);if(bu.search&&!ru.search&&ru.origin===bu.origin)ru.search=bu.search;r=ru.toString()}return r}catch(_e){return""}}
function mhAdd(out,seen,u,base){var x=mhAbs(u,base);if(mhRejected(x)||seen[x])return;seen[x]=1;out.push(x)}
function mhPatternUrls(text,base){
  var full=mhDec(text||""),out=[],seen={},i=0,m,regs=[
    /https?:\/\/[^\s"'<>\\]+\.(?:m3u8|mp4|m4v|mkv|webm|mov)(?:[?#][^\s"'<>\\]*)?/gi,
    /(?:file|source|src|url|playlist|hls|dash|stream|contentUrl|content_url|video_url|videoUrl|stream_url|streamUrl|link|wurl|path)\s*[:=]\s*["']((?:https?:)?\/\/[^"']+)["']/gi,
    /(?:data-src|data-url|data-file|data-embed|data-player|data-hls)\s*=\s*["']([^"']+)["']/gi,
    /["']((?:https?:)?\/\/[^"']+\.(?:m3u8|mp4|m4v|mkv|webm|mov)(?:[?#][^"']*)?)["']/gi,
    /["'](\/[^"']*(?:\.m3u8|\.mp4|\.m4v|\.mkv|\.webm|\/hls2?\/|\/master\.m3u8)[^"']*)["']/gi
  ];
  for(i=0;i<regs.length;i++){regs[i].lastIndex=0;while((m=regs[i].exec(full))!==null){mhAdd(out,seen,m[1]||m[0],base)}}
  return out;
}
function mhPctUrls(text,base){
  var out=[],seen={},re=/(https?%3A%2F%2F[^"'<>]+)/gi,m,n=0;
  while((m=re.exec(text||""))!==null&&n<40){
    var d="";try{d=decodeURIComponent(m[1])}catch(_e){continue}
    if(d.length>5000)continue;
    var urls=mhPatternUrls(d,base);for(var i=0;i<urls.length;i++)mhAdd(out,seen,urls[i],base);
    n++;
  }
  return out;
}
function mhB64Urls(text,base){
  var out=[],seen={},full=mhS(text),reB=/["']([A-Za-z0-9+/=_-]{28,})["']/g,m,n=0;
  while((m=reB.exec(full))!==null&&n<40){
    var s=m[1],d=mhB64(s);if(!d||d.length<16)continue;
    var variants=[d,d.split("").reverse().join("")];
    for(var v=0;v<variants.length;v++){
      var cur=variants[v];
      if(!/https?:|\.m3u8|\.mp4|file|source|src/i.test(cur))continue;
      var urls=mhPatternUrls(cur,base);for(var i=0;i<urls.length;i++)mhAdd(out,seen,urls[i],base);
      try{var obj=JSON.parse(cur);var stack=[obj];while(stack.length&&out.length<40){var x=stack.pop();if(!x)continue;if(Array.isArray(x)){for(var a=0;a<x.length;a++)stack.push(x[a]);continue}if(typeof x==="object"){for(var k in x)if(Object.prototype.hasOwnProperty.call(x,k))stack.push(x[k]);continue}if(typeof x==="string"){var z=mhAbs(x,base);if(z&&/\.(?:m3u8|mp4|m4v|mkv|webm|mov)(?:[?#]|$)/i.test(z))mhAdd(out,seen,z,base)}}      }catch(_e){}
    }
    n++;
  }
  return out;
}
function mhVoeDecode(html){
  try{
    var m=/<script[^>]*type=["']application\/json["'][^>]*>([\s\S]*?)<\/script>/i.exec(html||"");if(!m)return null;
    var raw=JSON.parse(m[1]),payload=Array.isArray(raw)?raw[0]:(typeof raw==="string"?raw:null);if(!payload)return null;
    var s1=mhRot13(String(payload)),bin=mhB64(s1),shifted="",i;
    for(i=0;i<bin.length;i++)shifted+=String.fromCharCode((bin.charCodeAt(i)-3)&255);
    var dec=mhB64(shifted.split("").reverse().join(""));if(!dec)return null;
    var obj=null;try{obj=JSON.parse(dec)}catch(_e){}
    if(obj&&typeof obj==="object")return obj;
    if(/^https?:\/\//i.test(dec))return{source:dec};
  }catch(_e2){}
  return null;
}
function mhXorDecode(text,hostname){
  var out=[],txt=mhS(text||"");
  var host=mhS(hostname).toLowerCase(),H=0,i,j;for(i=0;i<host.length;i++)H=(H+host.charCodeAt(i))&255;
  var b64re=/["']([A-Za-z0-9+/=_-]{32,})["']/g,m,cands=[];
  if(/reverse\(\)\.join|atob\s*\(/.test(txt)){while((m=b64re.exec(txt))!==null)cands.push(m[1])}
  var kres=/(?:var|let|const)\s*k\s*=\s*\[([0-9,\s]+)\][\s\S]{0,1600}?["']([A-Za-z0-9+/=_-]{32,})["']/g;
  while((m=kres.exec(txt))!==null){
    var key=m[1].split(",").map(function(x){return parseInt(x,10)||0}),bin=mhB64(m[2]),dec="";
    for(i=0;i<bin.length;i++)dec+=String.fromCharCode(bin.charCodeAt(i)^key[i%key.length]);
    if(/^https?:\/\//i.test(dec)&&!mhRejected(dec)&&/\.(?:m3u8|mp4|m4v|mkv|webm)/i.test(dec))out.push(dec);
  }
  for(j=0;j<cands.length&&j<40;j++){
    var b=mhB64(cands[j]);if(b.length<16)continue;
    var rev=b.split("").reverse().join("");
    for(var bc=0;bc<256;bc++){
      var r="";
      for(i=0;i<rev.length;i++){var kk=(0x3d+i*89+H+bc)&255;r+=String.fromCharCode(rev.charCodeAt(i)^kk)}
      if(/^https?:\/\//i.test(r)&&!mhRejected(r)&&/\.(?:m3u8|mp4|m4v|mkv|webm)/i.test(r)){out.push(r);break}
    }
  }
  return out;
}
async function mhGetText(url,ref,accept,timeout,extra){
  var ab=mhAbort(timeout),ctrl=ab.ctrl,tid=ab.tid;
  try{
    var h=mhHeaders(accept,ref,extra);
    var cur=url,r=null,st=0,hops=0;
    while(true){
      r=await g.fetch(cur,{method:"GET",redirect:"manual",headers:h,signal:ctrl?ctrl.signal:undefined});
      if(!r)return null;
      st=Number(r.status)||0;
      if(st>=301&&st<=308){
        var loc="";try{loc=r.headers&&typeof r.headers.get==="function"?mhS(r.headers.get("location")):""}catch(_e){}
        try{await r.text()}catch(_e2){}
        var nx=mhAbs(loc,cur);
        if(!nx||nx===cur||hops>=28)return null;
        cur=nx;hops++;continue;
      }
      break;
    }
    var text=await r.text();
    return{ok:!!r.ok,status:st,url:mhS(r.url)||cur,text:text||"",headers:r.headers||null};
  }catch(_e2){return null}finally{if(tid)clearTimeout(tid)}
}
async function mhPostJson(url,body,ref,timeout){
  var ab=mhAbort(timeout),ctrl=ab.ctrl,tid=ab.tid;
  try{
    var h=mhHeaders("application/json,text/plain,*/*",ref,{"Content-Type":"application/json"});
    if(ref){try{h.Origin=new URL(ref).origin}catch(_e){}}
    var r=await g.fetch(url,{method:"POST",redirect:"follow",headers:h,body:JSON.stringify(body||{}),signal:ctrl?ctrl.signal:undefined});
    if(!r||!r.ok)return null;
    var text=await r.text(),data=null;try{data=JSON.parse(text)}catch(_e2){}
    return{ok:true,status:Number(r.status)||0,url:mhS(r.url)||url,text:text||"",data:data};
  }catch(_e3){return null}finally{if(tid)clearTimeout(tid)}
}
async function mhVidaraStream(html,finalUrl,timeout){
  if(!/\/api\/stream|abouttext:\s*["']Vidara["']|globalFilecode/i.test(html||""))return"";
  var u;try{u=new URL(finalUrl)}catch(_e){return""}
  var parts=u.pathname.split("/").filter(Boolean),i=parts.indexOf("e");
  if(i<0||i+1>=parts.length)return"";
  var code=parts[i+1];if(!/^[A-Za-z0-9_-]{4,64}$/.test(code))return"";
  var api=new URL("/api/stream",u.origin);
  u.searchParams.forEach(function(v,k){if(k!=="filecode")api.searchParams.append(k,v)});
  var res=await mhPostJson(api.toString(),{filecode:code,device:"web",codecs:[]},finalUrl,timeout);
  if(!res||!res.data)return"";
  var stream=mhS(res.data.streaming_url||res.data.streamingUrl||res.data.url||"");
  if(!stream)return"";
  var abs=mhAbs(stream,finalUrl);if(!abs||mhRejected(abs))return"";
  return abs;
}
async function mhCheckPlayable(url,ref,timeout){
  var low=mhS(url).toLowerCase(),nameHls=low.indexOf(".m3u8")>=0;
  var refs=[ref,""],i,budget=Math.min(timeout||8000,7000),started=Date.now();
  for(i=0;i<refs.length;i++){
    var remaining=budget-(Date.now()-started);if(remaining<=0)break;
    var slice=i===0&&refs.length>1?Math.max(1200,Math.floor(remaining*0.6)):remaining;
    var r=await mhGetText(url,refs[i],nameHls?"application/vnd.apple.mpegurl,application/x-mpegURL,*/*":"video/*,*/*",slice,nameHls?{}:{"Range":"bytes=0-2047"});
    if(!r||!r.ok)continue;
    var ct="";try{if(r.headers&&typeof r.headers.get==="function")ct=mhS(r.headers.get("content-type")).toLowerCase()}catch(_e){}
    var head=(r.text||"").slice(0,4096);
    if(/^\s*#EXTM3U/i.test(head))return{url:r.url||url,text:r.text||"",referer:refs[i]||"",kind:"hls"};
    if(/<(!doctype|html|head|body)\b/i.test(head)||mhRejected(url))continue;
    var namedMedia=/\.(?:mp4|m4v|webm|mkv|mov)(?:[?#]|$)/i.test(low)||/\/hls2?\//i.test(low);
    if(ct.indexOf("video/")===0||/ftyp|webm|matroska/i.test(head.slice(0,64))||((r.status===206||r.status===200)&&namedMedia&&ct.indexOf("text/")!==0&&ct.indexOf("json")<0))return{url:r.url||url,text:head,referer:refs[i]||"",kind:"mp4"};
  }
  return null;
}
async function mhDoodDirect(html,finalUrl,timeout){
  var txt=mhS(html||"");
  var m=/pass_md5\/([^"'\s<>]+)/i.exec(txt);if(!m)return"";
  var u;try{u=new URL(finalUrl)}catch(_e){return""}
  if(/turnstile\.render|captcha-player|Just a moment|cf-browser-verification/i.test(txt))return"";
  var pr=await mhGetText(u.origin+"/pass_md5/"+m[1],finalUrl,"*/*",timeout);
  if(!pr||!pr.ok||!pr.text)return"";
  var part=mhS(pr.text);if(!/^https?:\/\//i.test(part))return"";
  var tok="";var tm=/[?&]token=([A-Za-z0-9_-]+)/i.exec(txt);if(tm)tok=tm[1];
  return part+Math.random().toString(36).slice(2,12)+"?token="+tok+"&expiry="+Date.now();
}
function mhNestedLinks(html,base){
  var out=[],seen={},re=/<iframe\b[^>]*(?:src|data-src)\s*=\s*["']([^"']+)["']/gi,m,b=null;
  try{b=new URL(base||"https://localhost/")}catch(_e){}
  while((m=re.exec(html||""))!==null){
    var u=mhAbs(m[1],base);if(!u||mhRejected(u)||seen[u])continue;
    try{
      var a=new URL(u);
      if((b&&a.origin===b.origin)||/(?:vidzy|uqload|voe|mixdrop|filemoon|filmoon|vidara|fsvid|netu|multiup|dood|playmogo|kokoflix|trakx|streamtape|vidmoly|sibnet|sendvid|vidoza|lulustream|streamwish|filelions|vidhide|ok\.ru|vk\.com|dailymotion|vidsrc|embed|player|\/e\/)/i.test(a.hostname+a.pathname)){seen[u]=1;out.push(u)}
    }catch(_e){}
    if(out.length>=40)break;
  }
  return out;
}
async function mhResolveEmbedAll(url,ref,opts){
  opts=opts||{};
  var depth=Number(opts._depth)||0;
  var maxResults=Math.max(1,Math.min(Number(opts.maxResults||opts.limit||40),40));
  var low=mhS(url).toLowerCase(),host=mhHost(url),out=[],seen={},verifiedSeen={};
  if(/\.(?:m3u8|mp4|m4v|mkv|webm|mov)(?:[?#]|$)/i.test(low)&&low.indexOf("embed")<0&&low.indexOf("/e/")<0){
    var direct=await mhCheckPlayable(url,ref,opts.timeout);
    if(direct){direct.host=opts.host||host;direct.pageUrl=url;return[direct]}
  }
  var hostRef=ref||("https://"+host+"/");
  var isFsvid=/vidzy|fsvid|premium/i.test(host+(opts.host||"")),isUq=/uqload/i.test(host+(opts.host||""));
  var page=await mhGetText(url,isFsvid?(opts.parentRef||hostRef):hostRef,"text/html,application/xhtml+xml,*/*",opts.timeout);
  if(isUq&&page&&page.text&&page.text.length<260&&/restricted for this domain/i.test(page.text))page=await mhGetText(url,"","text/html,*/*",opts.timeout);
  if(!page||!page.ok||!page.text)return[];
  if(/we can't find the video|video not found|video record missing|file is no longer available|expired or has been deleted|file no longer exists/i.test(page.text)&&page.text.length<200000)return[];
  if(/<title>\s*Just a moment\.\.\.|cf-browser-verification|challenge-platform|turnstile\.render|commentsmodule\.com\/js\/js\.load/i.test(page.text))return[];
  var finalUrl=page.url||url,html=page.text;
  var hop,m;
  for(hop=0;hop<4;hop++){
    m=/window\.location\.(?:href|replace)\s*(?:=|\()\s*["']([^"']+)["']/i.exec(html);
    if(!m)m=/location\.(?:href|replace)\s*(?:=|\()\s*["']([^"']+)["']/i.exec(html);
    if(!m)break;
    var nxt=mhAbs(m[1],finalUrl);if(!nxt||nxt===finalUrl)break;
    var np=await mhGetText(nxt,finalUrl,"text/html,*/*",opts.timeout);if(!np||!np.ok)break;
    finalUrl=np.url||nxt;html=np.text||"";page=np;
    host=mhHost(finalUrl)||host;
  }
  var full=mhDec(html),un=mhUnpack(full),all=un?full+"\n"+un:full;
  var vidara=await mhVidaraStream(html,finalUrl,opts.timeout);if(vidara)mhAdd(out,seen,vidara,finalUrl);
  var directList=mhPatternUrls(all,finalUrl),i;
  for(i=0;i<directList.length;i++)mhAdd(out,seen,directList[i],finalUrl);
  var pctList=mhPctUrls(all,finalUrl);for(i=0;i<pctList.length;i++)mhAdd(out,seen,pctList[i],finalUrl);
  var b64List=mhB64Urls(all,finalUrl);for(i=0;i<b64List.length;i++)mhAdd(out,seen,b64List[i],finalUrl);
  var voe=mhVoeDecode(html);
  if(voe){if(voe.source)mhAdd(out,seen,voe.source,finalUrl);if(voe.direct_access_url)mhAdd(out,seen,voe.direct_access_url,finalUrl);if(voe.file)mhAdd(out,seen,voe.file,finalUrl)}
  var xorList=mhXorDecode(all,host);for(i=0;i<xorList.length;i++)mhAdd(out,seen,xorList[i],finalUrl);
  if(/dood|playmogo|ds2play|kokoflix|bigwar5|filemoon/i.test(host+(opts.host||""))||/pass_md5\//i.test(all)){
    var dd=await mhDoodDirect(all,finalUrl,opts.timeout);if(dd)mhAdd(out,seen,dd,finalUrl);
  }
  function rank(u){var x=u.toLowerCase();if(/master\.m3u8\?/.test(x))return 0;if(/master\.m3u8/.test(x))return 1;if(/\.m3u8/.test(x))return 2;if(/\.(?:mp4|m4v|webm|mkv)/.test(x))return 3;return 4}
  out.sort(function(a,b){return rank(a)-rank(b)});
  var playRef=finalUrl,verified=[];
  for(i=0;i<out.length&&verified.length<maxResults&&i<Math.max(maxResults*2,8);i++){
    var got=await mhCheckPlayable(out[i],playRef,opts.timeout);
    if(!got||!got.url||verifiedSeen[got.url])continue;
    verifiedSeen[got.url]=1;got.host=opts.host||host;got.pageUrl=finalUrl;if(!got.referer&&playRef)got.referer=playRef;verified.push(got);
  }
  if(depth<2&&verified.length<maxResults){
    var nested=mhNestedLinks(all,finalUrl),nestedCap=verified.length?8:nested.length;
    for(i=0;i<nested.length&&i<nestedCap&&verified.length<maxResults;i++){
      var sub=await mhResolveEmbedAll(nested[i],finalUrl,{host:mhHost(nested[i])||opts.host,timeout:opts.timeout,parentRef:finalUrl,maxResults:maxResults-verified.length,_depth:depth+1});
      for(var j=0;j<sub.length&&verified.length<maxResults;j++){var x=sub[j];if(!x||!x.url||verifiedSeen[x.url])continue;verifiedSeen[x.url]=1;verified.push(x)}
    }
  }
  return verified;
}
'''

_ANCHOR = "\n})(typeof globalThis!==\"undefined\"?globalThis:this,CONFIG_PLACEHOLDER);"


def inject(wrapper: str) -> str:
    """Insert the shared helpers inside a runtime wrapper IIFE."""
    if MARKER in wrapper:
        return wrapper
    if _ANCHOR in wrapper:
        return wrapper.replace(_ANCHOR, "\n" + JS + _ANCHOR, 1)
    # Some wrappers end with a slightly different closing line; inject before it.
    marker = "})(typeof globalThis!==\"undefined\"?globalThis:this,"
    idx = wrapper.rfind(marker)
    if idx < 0:
        raise ValueError("runtime wrapper closing IIFE not found")
    return wrapper[:idx] + JS + "\n" + wrapper[idx:]
