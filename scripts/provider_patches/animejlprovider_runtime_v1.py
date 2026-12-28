#!/usr/bin/env python3
"""Anime-JL runtime Lego (source catalogue search -> episode -> packed HLS).

Representative chain:
TMDB/Core title aliases -> anime-jl.net /animes?q=<title> -> exact catalogue
/anime/<id>/<slug> page with var anime_info / var episodes -> episode page
/anime/<id>/<slug>/episodio-<n> -> player iframe -> packed
eval(function(p,a,c,k,e,d)) unpack -> HLS master -> #EXTM3U.

The work identity comes from the provider-owned anime catalogue title and its
explicit S/E coordinates, never from the request or CDN filename.  Only a
source title that exactly matches a requested title alias, and a source season
that is explicit or season 1, is allowed to return a stream.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.ANIMEJLPROVIDER.RUNTIME.V1"
MARKER = "NIAKVIO_ANIMEJL_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_ANIMEJL_RUNTIME_V1 */
/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5: animejl-source-catalogue-coordinate */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&quot;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function abs(u,base){try{return new URL(htmlDecode(u),base).toString()}catch(_e){return""}}
function timeoutSignal(ms){try{if(typeof AbortController!=="undefined"){var ctrl=new AbortController();setTimeout(function(){try{ctrl.abort()}catch(_e){}},ms);return ctrl.signal}}catch(_e){}return undefined}
async function req(url,opt){opt=opt||{};if(!/^https?:\/\//i.test(s(url)))return null;try{var h={"User-Agent":c.ua,"Accept":opt.json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,*/*","Accept-Language":"es-ES,es;q=0.9,en;q=0.7"};if(opt.ref)h.Referer=opt.ref;if(opt.origin)h.Origin=opt.origin;var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:h,signal:timeoutSignal(opt.timeout||c.timeout)});var text=await r.text();return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,type:s(r.headers&&r.headers.get&&r.headers.get("content-type")),text:text}}catch(_e){return null}}
function pickTitle(md,q){
 var list=[],seen={};function add(v){var x=s(v).replace(/\s+s\d{1,3}\s*e\d{1,4}\s*$/i,"").trim();if(!x)return;var key=norm(x);if(!key||seen[key])return;seen[key]=1;list.push(x)}
 var md=md||{};add(md.label);add(md.title);add(md.name);add(md.original_title);add(md.original_name);if(Array.isArray(md.aliases)){for(var i=0;i<md.aliases.length;i++)add(md.aliases[i])}return list;
}
function request(args){var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var raw=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
 if(!/^[0-9]{1,15}$/.test(raw)||/^0+$/.test(raw))return null;
 var media=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.semanticType||ctx.canonicalMediaType||ctx.mediaType||ctx.type||"").toLowerCase();
 if(media==="series"||media==="show")media="tv";
 if(!/anime|tv|show|serie|series/.test(media))return null;
 var seasonRaw=obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season);
 var episodeRaw=obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode);
 var season=Number(seasonRaw),episode=Number(episodeRaw);
 if(!Number.isInteger(season)||season<0||season>100||!Number.isInteger(episode)||episode<1||episode>5000)return null;
 return{tmdbId:raw,mediaType:"anime",season:season,episode:episode,metadata:(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||ctx.tmdbMetadata||null};
}
async function metadata(q){var md=q.metadata;if(md&&md.state==="ok"&&md.metadata)md=md.metadata;if(md&&typeof md==="object"&&Object.keys(md).length)return md;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:"tv",tmdbNamespace:"tv",season:q.season,episode:q.episode});if(r&&r.metadata)return r.metadata;if(r&&typeof r==="object"&&!r.state)return r}}catch(_e){}return{}}
function queries(titles){var out=[],seen={};function add(v){var x=s(v);if(x.length<2||x.length>160)return;var k=x.toLowerCase();if(seen[k])return;seen[k]=1;out.push(x)}
 for(var i=0;i<titles.length;i++){var t=titles[i],plain=t.replace(/\s*\([^)]*\)\s*$/,"").replace(/\s*:\s*.*$/,"").trim();add(plain);var words=plain.split(/\s+/).filter(Boolean);if(words.length>3)add(words.slice(0,3).join(" "));if(words.length>2)add(words.slice(0,2).join(" "));add(t)}
 return out.slice(0,4);
}
function slugScore(link,titles,season){var m=/\/anime\/(\d+)\/([^\/?#]+)/i.exec(link||"");if(!m)return-999;var sl=norm(m[2]),best=-999;for(var i=0;i<titles.length;i++){var toks=norm(titles[i]).split(/\s+/).filter(function(x){return x.length>=2&&x!=="the"&&x!=="and"&&x!=="of"});if(!toks.length)continue;var hit=0;for(var j=0;j<toks.length;j++)if(sl.indexOf(toks[j])>=0)hit++;var score=hit*12-toks.length;if(hit===toks.length)score+=40;if(season>1&&/(temporada|season)[-\s]*(\d+)/i.test(m[2])&&Number(RegExp.$2)===season)score+=50;if(score>best)best=score}if(best<0)return best;var extra=sl.split(/\s+/).length;return best-extra;}
function parseLoose(txt){try{return JSON.parse(txt)}catch(_e){try{return JSON.parse(txt.replace(/,\s*([\]}])/g,"$1"))}catch(_e2){return null}}}
function extractArray(src,marker){var from=0;while(from<src.length){var at=src.indexOf(marker,from);if(at<0)return null;var st=src.indexOf("[",at+marker.length);if(st<0)return null;var gap=src.slice(at+marker.length,st);if(!/^[\s=]*$/.test(gap)){from=at+marker.length;continue}var depth=0,quote="",esc=false;for(var i=st;i<src.length&&i<st+400000;i++){var ch=src.charAt(i);if(quote){if(esc){esc=false;continue}if(ch==="\\"){esc=true;continue}if(ch===quote)quote="";continue}if(ch==='"'||ch==="'"){quote=ch;continue}if(ch==="[")depth++;else if(ch==="]"){depth--;if(depth===0){var arr=parseLoose(src.slice(st,i+1));if(Array.isArray(arr)&&arr.length)return arr;break}}}from=at+marker.length}return null}
function canonicalTitle(v){
 var x=s(v).replace(/\s*[-|]\s*Anime-JL.*$/i,"").trim();
 var drop={espanol:1,castellano:1,latino:1,latina:1,subtitulado:1};
 for(var i=0;i<4;i++){
  var parts=x.split(/\s+/);if(parts.length<2)break;
  var last=parts[parts.length-1].toLowerCase();
  try{last=last.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}
  if(!drop[last])break;
  parts.pop();x=parts.join(" ").trim();
 }
 return x;
}
function detailInfo(html,url){
 var eps=extractArray(html,"var episodes");
 var info=extractArray(html,"var anime_info");
 var title="",id="",slug="";
 if(Array.isArray(info)&&info.length>=3&&/^\d+$/.test(s(info[0]))&&s(info[2])){title=s(info[1]);id=s(info[0]);slug=s(info[2]);}
 else{
  var um=/\/anime\/(\d+)\/([^\/?#]+)/i.exec(url||"");if(!um)return null;
  id=um[1];slug=um[2];
  var tm=/<title[^>]*>([\s\S]*?)<\/title>/i.exec(html||"");
  if(tm)title=htmlDecode(tm[1]).replace(/\s*[-|]\s*Anime-JL[\s\S]*$/i,"").trim();
  if(!title){var om=/<meta[^>]+(?:property|name)=["']og:title["'][^>]+content=["']([^"']+)["']/i.exec(html||"");if(om)title=htmlDecode(om[1]).replace(/\s*[-|]\s*Anime-JL[\s\S]*$/i,"").trim();}
 }
 title=canonicalTitle(title);
 if(!/^\d+$/.test(id)||!slug||!title)return null;
 return{id:id,slug:slug,title:title,episodes:Array.isArray(eps)?eps:[]};
}
function voeRedirectUrl(html){var m=/window\.location\.href\s*=\s*["'](https?:\/\/[^"']+)["']/i.exec(html||"");return m?htmlDecode(m[1]):""}
function voeConfig(text){
 var src=String(text||""),key='type="application/json"',at=src.indexOf(key);if(at<0)return null;
 var gt=src.indexOf(">",at);if(gt<0)return null;var end=src.indexOf("</script>",gt);if(end<0)return null;
 var arr;try{arr=JSON.parse(src.slice(gt+1,end))}catch(_e){return null}
 if(!Array.isArray(arr)||!arr.length||typeof arr[0]!=="string")return null;
 var x=arr[0].replace(/[a-zA-Z]/g,function(ch){var code=ch.charCodeAt(0),base=code<=90?65:97;return String.fromCharCode((code-base+13)%26+base)});
 var toks=["@$","^^","~@","%?","*~","!!","#&"];
 for(var i=0;i<toks.length;i++)x=x.split(toks[i]).join("_");
 x=x.split("_").join("");
 var a;try{a=atob(x)}catch(_e){return null}
 var b="";for(var j=0;j<a.length;j++)b+=String.fromCharCode(a.charCodeAt(j)-3);
 var c=b.split("").reverse().join(""),d;
 try{d=atob(c)}catch(_e){return null}
 try{return JSON.parse(d)}catch(_e){return null}
}
async function voeRows(embedUrl,refUrl,sourceTitle){
 var page=await req(embedUrl,{ref:refUrl||c.base+"/",timeout:20000});if(!page||!page.ok||!page.text)return[];
 var target=page.url||embedUrl,html=page.text,red=voeRedirectUrl(html);
 if(red&&red!==target){var next=await req(red,{ref:target,timeout:20000});if(!next||!next.ok||!next.text)return[];target=next.url||red;html=next.text}
 var cfg=voeConfig(html);if(!cfg)return[];
 var cfgTitle=s(cfg.title);
 if(cfgTitle&&norm(canonicalTitle(cfgTitle.replace(/\.(?:mkv|mp4|avi|mov)\b[\s\S]*$/i,""))).indexOf(norm(sourceTitle))<0)return[];
 var targetOrigin="";try{targetOrigin=new URL(target).origin}catch(_e){}
 var candidates=[s(cfg.source)],fb=Array.isArray(cfg.fallback)?cfg.fallback:[];
 for(var i=0;i<fb.length;i++){var f=fb[i];candidates.push(s(f&&typeof f==="object"?(f.file||f.url||f.src):f))}
 var out=[],seen={};
 for(var ci=0;ci<candidates.length&&out.length<3;ci++){
  var mediaUrl=candidates[ci];if(!/^https?:\/\//i.test(mediaUrl)||seen[mediaUrl])continue;seen[mediaUrl]=1;
  if(/\.mp4(?:[?#]|$)/i.test(mediaUrl)){var mp=await req(mediaUrl,{ref:target,origin:targetOrigin,timeout:16000});if(!mp||!mp.ok)continue;out.push({url:mp.url||mediaUrl,quality:"HD",headers:{"User-Agent":c.ua,"Referer":target,"Origin":targetOrigin,"Accept":"*/*"}});continue}
  var master=await req(mediaUrl,{ref:target,origin:targetOrigin,timeout:16000});
  if(!master||!master.ok||!/^#EXTM3U/.test(s(master.text))||master.text.indexOf("#EXT-X-STREAM-INF")<0)continue;
  out.push({url:master.url||mediaUrl,quality:"HD",headers:{"User-Agent":c.ua,"Referer":target,"Origin":targetOrigin,"Accept":"*/*"}});
 }
 return out;
}
function explicitSeason(title,slug){var pair=[s(title),s(slug)];for(var i=0;i<pair.length;i++){var m=/(?:temporada|season|temporada\s+completa)[-\s]*(\d{1,2})\b/i.exec(pair[i]);if(m)return Number(m[1]);var m2=/\bs(\d{1,2})\b/i.exec(pair[i]);if(m2)return Number(m2[1])}return 0}
function episodePresent(eps,n){if(!Array.isArray(eps)||!eps.length)return false;for(var i=0;i<eps.length;i++){var row=eps[i];if(!Array.isArray(row))continue;if(Number(row[0])===n)return true;if(Number(row[0])>0&&s(row[1]).toLowerCase()==="episodio-"+n)return true}return false}
function key(n,radix){var chars="0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ";if(n<radix)return chars.charAt(n);return key(Math.floor(n/radix),radix)+chars.charAt(n%radix)}
function jsstr(src,pos){while(pos<src.length&&/\s/.test(src.charAt(pos)))pos++;var q=src.charAt(pos);if(q!=="'"&&q!=='"')return null;var out="",i=pos+1;for(;i<src.length;i++){var ch=src.charAt(i);if(ch===q)return{v:out,p:i+1};if(ch==="\\"&&i+1<src.length){i++;var e=src.charAt(i);out+=e==="n"?"\n":e==="r"?"\r":e==="t"?"\t":e}else out+=ch}return null}
function unpack(src){var mark="eval(function(p,a,c,k,e,d)",st=src.indexOf(mark);if(st<0)return src;var call=src.indexOf("}(",st);if(call<0)return src;var p=jsstr(src,call+2);if(!p)return src;var pos=p.p;while(pos<src.length&&/\s/.test(src.charAt(pos)))pos++;if(src.charAt(pos)!==",")return src;var mm=/^\s*(\d+)\s*,\s*(\d+)\s*,/.exec(src.slice(pos+1));if(!mm)return src;var radix=Number(mm[1]),count=Number(mm[2]);pos=pos+1+mm[0].length;var w=jsstr(src,pos);if(!w)return src;var vals=w.v.split("|"),dict={};for(var n=count-1;n>=0;n--){var k=key(n,radix);dict[k]=(n<vals.length&&vals[n])?vals[n]:k}return p.v.replace(/\b\w+\b/g,function(x){return Object.prototype.hasOwnProperty.call(dict,x)?dict[x]:x})}
function mediaUrls(text){var expanded=s(text).replace(/\\\//g,"/"),last="";for(var i=0;i<3&&expanded!==last;i++){last=expanded;var u=unpack(expanded);if(u!==expanded)expanded+="\n"+u;else break}var out=[],seen={},re=/https?:\/\/[^\s"'<>\\]+\.(?:m3u8|mp4)[^\s"'<>\\]*/gi,m;while((m=re.exec(expanded))!==null){var u=htmlDecode(m[0].replace(/[),;\]]+$/g,""));if(!seen[u]){seen[u]=1;out.push(u)}}return out}
function rowFor(q,candidate,epUrl,iframeUrl,masterUrl,quality){var origin="";try{origin=new URL(iframeUrl).origin}catch(_e){}return{name:(c.brand||"Anime-JL")+" "+quality,title:(c.brand||"Anime-JL")+" "+quality,provider:c.provider||"animejlprovider",isDirect:true,quality:quality,language:"VO",url:masterUrl,headers:{"User-Agent":c.ua,"Referer":iframeUrl,"Origin":origin,"Accept":"*/*"},niakvioIdentityAuthority:"provider-source-coordinate-v1",niakvioIdentitySourceTitle:candidate.title,niakvioIdentityMediaType:"anime",niakvioIdentitySeason:q.season,niakvioIdentityEpisode:q.episode,niakvioPresentationOnly:true}}
async function resolve(args,_ctx){
 var q=request(args);if(!q)return null;
 var md=await metadata(q),titles=pickTitle(md,q);if(!titles.length)return[];
 var qs=queries(titles),links=[],seen={};
 for(var qi=0;qi<qs.length&&links.length<40;qi++){var sr=await req(c.base+"/animes?q="+encodeURIComponent(qs[qi]),{ref:c.base+"/"});if(!sr||!sr.ok||!sr.text)continue;var re=/href=["']([^"']*\/anime\/\d+\/[^"']+)["']/gi,m;while((m=re.exec(sr.text))!==null){var u=abs(m[1],c.base);if(!u||u.indexOf(c.base+"/anime/")!==0||seen[u])continue;seen[u]=1;links.push(u)}}
 if(!links.length)return[];
 links.sort(function(a,b){return slugScore(b,titles,q.season)-slugScore(a,titles,q.season)});
 var candidates=[];
 for(var li=0;li<links.length&&li<6&&candidates.length<2;li++){
  var detail=await req(links[li],{ref:c.base+"/"});if(!detail||!detail.ok||!detail.text)continue;
  var info=detailInfo(detail.text,detail.url||links[li]);if(!info)continue;
  var es=explicitSeason(info.title,info.slug);if(es&&es!==q.season)continue;if(!es&&q.season!==1)continue;
  var exact=false;for(var ti=0;ti<titles.length;ti++){if(norm(info.title)===norm(titles[ti])){exact=true;break}}
  if(!exact)continue;
  if(!episodePresent(info.episodes,q.episode))continue;
  candidates.push({info:info,sourceTitle:info.title,epUrl:c.base+"/anime/"+encodeURIComponent(info.id)+"/"+encodeURIComponent(info.slug)+"/episodio-"+q.episode});
 }
 for(var cc=0;cc<candidates.length;cc++){
  var sourceTitle=candidates[cc].sourceTitle,epUrl=candidates[cc].epUrl;
  var ep=await req(epUrl,{ref:c.base+"/"});if(!ep||!ep.ok||!ep.text)continue;
  var ifr=[],im,ire=/<iframe\b[^>]{0,1200}?\bsrc\s*=\s*["']([^"']+)["']/gi;while((im=ire.exec(ep.text))!==null){var iu=abs(im[1],ep.url||epUrl);if(/^https?:\/\//i.test(iu)&&ifr.indexOf(iu)<0)ifr.push(iu)}
  for(var vi=0;vi<ifr.length&&vi<12;vi++){
   if(!/voe\.sx/i.test(ifr[vi]))continue;
   var vrows=await voeRows(ifr[vi],epUrl,sourceTitle);
   if(vrows.length){var vr=vrows[0],vrow=rowFor(q,{title:sourceTitle},epUrl,ifr[vi],vr.url,"HD");vrow.language="es";vrow.headers=vr.headers;return[vrow]}
  }
  var triedMedia={};
  for(var ii=0;ii<ifr.length&&ii<12;ii++){
   if(/voe\.sx/i.test(ifr[ii]))continue;
   var emb=await req(ifr[ii],{ref:epUrl});if(!emb||!emb.ok||!emb.text)continue;
   var urls=mediaUrls(emb.text);if(!urls.length)continue;
   for(var ui=0;ui<urls.length&&ui<3;ui++){
    var mediaUrl=urls[ui];if(triedMedia[mediaUrl])continue;triedMedia[mediaUrl]=1;
    if(/\.mp4(?:\?|$)/i.test(mediaUrl)){return[rowFor(q,{title:sourceTitle},epUrl,ifr[ii],mediaUrl,"SD")]}
    var master=await req(mediaUrl,{ref:ifr[ii],timeout:Math.max(Number(c.timeout)||12000,12000),hls:true});if(!master||!master.ok)continue;
    if(/^#EXTM3U/.test(s(master.text))&&master.text.indexOf("#EXT-X-STREAM-INF")>=0){return[rowFor(q,{title:sourceTitle},epUrl,ifr[ii],master.url||mediaUrl,"HD")]}
   }
  }
 }
 return[];
}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:c.provider||"animejlprovider",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "provider": "animejlprovider",
        "brand": str(cfg.get("brand") or "Anime-JL"),
        "base": str(cfg.get("base") or "https://www.anime-jl.net").rstrip("/"),
        "ua": str(
            cfg.get("user_agent")
            or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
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
            "discovery": "source-catalogue-search-exact-title-season",
            "sourceIdentity": "anime_jl anime_info title + episodes S/E",
            "reader": "/anime/<id>/<slug>/episodio-<n> -> iframe -> packed unpack -> HLS",
            "identityAuthority": "provider-source-coordinate-v1",
            "terminal": "2xx EXTM3U master from player iframe",
            "fixtureHardcodes": False,
            "runtimeResolverRegistration": True,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
