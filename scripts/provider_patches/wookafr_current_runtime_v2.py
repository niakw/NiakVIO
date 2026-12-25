#!/usr/bin/env python3
"""NiakVIO-owned WookaFR current-site runtime.

Observable contract only:
TMDB metadata -> current Wooka search/detail -> optional episode page -> all
player/embed seeds -> bounded shared media crawl. A failing player host does not
prevent later discovered seeds from being tried. No upstream JavaScript is
embedded or executed.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.WOOKAFR.CURRENT.RUNTIME.V2"
MARKER = "NIAKVIO_WOOKAFR_CURRENT_RUNTIME_V2"

WRAPPER = r'''
/* NIAKVIO_WOOKAFR_CURRENT_RUNTIME_V2 */
/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5: wookafr-managed-source-page-imdb-crosswalk */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v);try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.toLowerCase().replace(/[’'\x60]/g,"").replace(/[^a-z0-9]+/g," ").replace(/\s+/g," ").trim()}
function slug(v){return norm(v).replace(/\s+/g,"-")}
function uniq(v){var out=[],seen={};for(var i=0;i<(v||[]).length;i++){var x=s(v[i]);if(x&&!seen[x]){seen[x]=1;out.push(x)}}return out}
function visibleHtml(v){var src=String(v==null?"":v),out="",tag=false,quote="";for(var i=0;i<src.length;i++){var ch=src[i];if(tag){if(quote){if(ch===quote)quote=""}else if(ch==="\""||ch==="'")quote=ch;else if(ch===">")tag=false;continue}if(ch==="<"){tag=true;continue}out+=ch}return s(out.replace(/&nbsp;|&#160;/gi," ").replace(/&quot;|&#34;/gi,'"').replace(/&#39;|&apos;/gi,"'").replace(/&amp;/gi,"&"))}
function req(a){var f=a[0],o=f&&typeof f==="object"&&!Array.isArray(f)?f:null,x={};try{x=g&&g.__nuvioMediaContext||{}}catch(_e){}
 var type=s((o&&(o.canonicalMediaType||o.semanticType||o.mediaType||o.type))||a[1]||x.canonicalMediaType||x.semanticType||x.mediaType||"movie").toLowerCase();if(type==="series")type="tv";if(type!=="movie"&&type!=="tv")return null;
 var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof f==="string"?f:"")||x.tmdbId).replace(/^tmdb:/i,"").split(":")[0];if(!/^\d+$/.test(id))return null;
 return{id:id,type:type,season:Number((o&&o.season)!=null?o.season:(a[2]!=null?a[2]:x.season))||1,episode:Number((o&&o.episode)!=null?o.episode:(a[3]!=null?a[3]:x.episode))||1,metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||x.tmdbMetadata||x.fixtureMetadata||null}}
function projected(v){if(v&&v.state==="ok"&&v.metadata)v=v.metadata;return v&&typeof v==="object"?v:null}
async function meta(q){var m=projected(q.metadata),ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}if(!m)try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function")m=projected(await fn({tmdbId:q.id,mediaType:q.type,tmdbNamespace:q.type}))}catch(_e){}if(!m&&ctx.tmdbMetadata)m=projected(ctx.tmdbMetadata);if(!m)return null;
 var vals=[m.title,m.name,m.original_title,m.original_name],alt=m.alternative_titles&&(m.alternative_titles.titles||m.alternative_titles.results||m.alternative_titles);if(Array.isArray(alt))for(var i=0;i<alt.length;i++)vals.push(alt[i]&&(alt[i].title||alt[i].name));
 var date=s(q.type==="movie"?(m.release_date||m.first_air_date):(m.first_air_date||m.release_date)),year=(date.match(/^(\d{4})/)||[])[1]||s(m.year),names=[];for(var j=0;j<vals.length;j++){var z=s(vals[j]);if(z&&names.indexOf(z)<0)names.push(z)}
 var imdbId=s(m.imdb_id||m.imdbId||(m.external_ids&&(m.external_ids.imdb_id||m.external_ids.imdbId))||(ctx.tmdbMetadata&&ctx.tmdbMetadata.external_ids&&ctx.tmdbMetadata.external_ids.imdb_id)||"").toLowerCase();
 return names.length?{title:names[0],aliases:names.slice(0,6),year:/^\d{4}$/.test(year)?year:"",imdbId:/^tt\d{7,12}$/.test(imdbId)?imdbId:""}:null}
function headers(ref){var h={"User-Agent":c.userAgent,"Accept":"text/html,application/xhtml+xml,application/json;q=0.9,*/*;q=0.8","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.7"};if(ref)h.Referer=ref;return h}
async function doc(url,ref){try{var r=await g.fetch(url,{headers:headers(ref),redirect:"follow"});if(!r||r.ok===false)return null;return{url:s(r.url)||url,text:await r.text(),status:Number(r.status)||200}}catch(_e){return null}}
async function jsonDoc(url,ref){try{var r=await g.fetch(url,{headers:headers(ref),redirect:"follow"});if(!r||r.ok===false)return null;return await r.json()}catch(_e){return null}}
function localize(u,base){try{var a=new URL(u),b=new URL(base);if(/(^|\.)wookafr\./i.test(a.hostname)&&a.hostname.toLowerCase()!==b.hostname.toLowerCase())a.hostname=b.hostname;return a.href}catch(_e){return u}}
function abs(href,base){try{return localize(new URL(href,base).href,base)}catch(_e){return""}}
function htmlDecode(v){return s(v).replace(/&#0*39;|&apos;/gi,"'").replace(/&quot;|&#34;/gi,'"').replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function anchors(html,base){var out=[],re=/<a\b[^>]*href\s*=\s*["']([^"']+)["'][^>]*>([\s\S]*?)<\/a>/gi,m;while((m=re.exec(html||""))!==null&&out.length<900){var u=abs(m[1],base),label=visibleHtml(m[2]);if(u)out.push({url:u,label:label})}return out}
function score(row,m,q){var z=norm((row.label||"")+" "+(row.url||"")),t=norm(m.title),lab=norm(row.label||"");if(!t||!z)return 0;var v=0;if(z.indexOf(t)>=0)v+=100;if(lab===t)v+=80;var parts=t.split(" ").filter(function(x){return x.length>=3}),hit=0;for(var i=0;i<parts.length;i++)if(z.indexOf(parts[i])>=0)hit++;v+=Math.round(50*hit/Math.max(1,parts.length));if(m.year&&z.indexOf(m.year)>=0)v+=25;if(q.type==="tv"&&/(?:serie|series|saison|episode)/i.test(z))v+=10;return v}
function candidateDetail(u,base){try{var a=new URL(u),b=new URL(base);if(a.origin!==b.origin)return false;var p=a.pathname.replace(/\/+$/,"");if(!/^\/streaming\/[^/]+\/[^/]+$/i.test(p))return false;return !/\/(?:episodes?|years?|genres?|categories?|production|country|language|quality|slider|type|tags?|actors?|directors?|studios?)\//i.test(p+"/")}catch(_e){return false}}
async function searchAt(base,m,q){base=base.replace(/\/$/,"");for(var ai=0;ai<m.aliases.length;ai++){var name=m.aliases[ai],paths=["/?s="+encodeURIComponent(name),"/search/"+encodeURIComponent(slug(name))+"/"];for(var pi=0;pi<paths.length;pi++){var p=await doc(base+paths[pi],base+"/");if(!p)continue;var rows=anchors(p.text,p.url).filter(function(x){return candidateDetail(x.url,base)}),best=null,bestScore=0;for(var i=0;i<rows.length;i++){var sc=score(rows[i],m,q);if(sc>bestScore){best=rows[i];bestScore=sc}}if(best&&bestScore>=c.minIdentityScore){var d=await doc(best.url,p.url);if(d)return d}}}
 var sl=slug(m.title),fallbacks=q.type==="tv"?["/streaming/series/"+sl+"/","/streaming/"+sl+"/"]:["/streaming/"+sl+"/","/streaming/aventure/"+sl+"/"];for(var fi=0;fi<fallbacks.length;fi++){var f=await doc(base+fallbacks[fi],base+"/");if(f)return f}return null}
function episodeScore(row,q){var z=norm((row.label||"")+" "+(row.url||"")),s1=Number(q.season)||1,e1=Number(q.episode)||1,v=0;if(new RegExp("(?:saison|season|s)[^0-9]*0?"+s1+"\\b","i").test(z))v+=60;if(new RegExp("(?:episode|ep|e)[^0-9]*0?"+e1+"\\b","i").test(z))v+=80;if(new RegExp("(?:saison|season)[-_ ]*0?"+s1+"[-_ ]*(?:episode|ep)[-_ ]*0?"+e1,"i").test(z))v+=80;return v}
async function episodePage(detail,q){if(q.type!=="tv")return detail;var rows=anchors(detail.text,detail.url),best=null,bestScore=0;for(var i=0;i<rows.length;i++){if(!/\/(?:episodes?|streaming)\//i.test(rows[i].url))continue;var sc=episodeScore(rows[i],q);if(sc>bestScore){best=rows[i];bestScore=sc}}if(best&&bestScore>=80){var p=await doc(best.url,detail.url);if(p)return p}
 var base="";try{base=new URL(detail.url).origin}catch(_e){}if(base){var sl=(detail.url.match(/\/streaming\/(?:series\/)?([^/?#]+)\/?$/i)||[])[1]||"";if(sl){var guesses=["/streaming/episodes/"+sl+"-saison-"+q.season+"-episode-"+q.episode+"/","/episodes/"+sl+"-saison-"+q.season+"-episode-"+q.episode+"/"];for(var gi=0;gi<guesses.length;gi++){var gdoc=await doc(base+guesses[gi],detail.url);if(gdoc)return gdoc}}}return detail}
function media(u){return /\.(?:m3u8|mpd|mp4|m4v|mkv|webm)(?:[?#]|$)/i.test(s(u))}
function bad(u){return /(?:googleads|doubleclick|googlesyndication|googletagmanager|facebook\.com\/plugins|cloudflareinsights|youtube\.com)/i.test(s(u))}
function playerSeeds(page){var out=[],seen={};function add(raw){var u=abs(raw,page.url);if(!u||bad(u)||seen[u])return;try{var a=new URL(u),b=new URL(page.url),x=(a.hostname+a.pathname).toLowerCase();if(a.origin!==b.origin||media(u)||/(?:embed|player|video|watch|stream|playlist|lecteurvideo|vidmoly|vidzy|streamtape|sendvid|vidoza|uqload|voe|sibnet|dailymotion|up4fun|lulustream|luluvid|filemoon|moonplayer)/i.test(x)){seen[u]=1;out.push(u)}}catch(_e){}}
 var h=page.text||"",re=/<iframe\b[^>]*(?:src|data-src)\s*=\s*["']([^"']+)["']/gi,m;while((m=re.exec(h))!==null)add(m[1]);var re2=/(?:src|url|file|embedUrl|playerUrl|data-src)\s*[:=]\s*["']([^"']+)["']/gi;while((m=re2.exec(h))!==null)add(m[1]);var rows=anchors(h,page.url);for(var i=0;i<rows.length;i++)add(rows[i].url);return out.slice(0,c.maxPlayers)}
function row(u,ref){return{name:"Wookafr",title:"Wookafr",url:u,provider:"wookafr",headers:{"Referer":ref||"","User-Agent":c.userAgent},isDirect:media(u)}}
async function crawlOne(seed,ref){if(media(seed))return[row(seed,ref)];try{if(typeof _crawlDirectMedia==="function"){var got=await _crawlDirectMedia([seed],ref,c.crawlDepth);if(Array.isArray(got)&&got.length){var out=[];for(var i=0;i<got.length;i++){var x=got[i]||{},u=s(x.url);if(!u)continue;var y=Object.assign({},x);y.url=u;y.provider="wookafr";y.name="Wookafr";if(!y.headers)y.headers={"Referer":seed,"User-Agent":c.userAgent};out.push(y)}return out}}}catch(_e){}return[]}
function origin(u){try{return new URL(s(u)).origin}catch(_e){return""}}
function sourceOwnedMoviePageIdentity(page,root,q,m){
 if(!page||origin(page.url)!==origin(root)||!/text\/html/i.test(s(page.type||"text/html")))return null;
 if(q.type!=="movie")return null;
 var raw=String(page.body||""),hit=/imdb\.com\/title\/(tt\d{7,12})/i.exec(raw),expected=s(q.imdbId).toLowerCase(),imdb=hit?hit[1].toLowerCase():"";
 if(!/^tt\d{7,12}$/.test(imdb))return null;if(/^tt\d{7,12}$/.test(expected)&&expected!==imdb)return null;
 var title=s(q.title||(m&&m.title));if(!title)return null;
 var plain=norm(visibleHtml(raw).slice(0,60000));if(plain.indexOf(norm(title))<0)return null;
 if(m&&m.year&&raw.indexOf(s(m.year))<0)return null;
 return{tmdbId:s(q.id),imdbId:imdb,mediaType:"movie"}
}
function smpConfig(page){var m=/data-smp\s*=\s*["']([^"']+)["']/i.exec(page.text||"");if(!m)return null;try{var d=JSON.parse(htmlDecode(m[1]));return{rest:s(d.rest),params:d.params&&typeof d.params==="object"?d.params:{}}}catch(_e){return null}}
function queryString(o){var out=[];for(var k in o)if(Object.prototype.hasOwnProperty.call(o,k)&&o[k]!=null)out.push(encodeURIComponent(k)+"="+encodeURIComponent(String(o[k])));return out.join("&")}
function seedScore(u){try{var h=new URL(u).hostname.toLowerCase();if(/(^|\.)lecteurvideo\.com$/.test(h))return 1000;if(/(^|\.)lulustream\.com$|(^|\.)luplaylu\.com$/.test(h))return 400;if(/(^|\.)waaw\.to$/.test(h))return 350;if(/(^|\.)coflix\.upn\.one$/.test(h))return 300;if(/(?:vidmoly|voe\.sx|veev\.to)/i.test(h))return 250;if(/emmmmbed/i.test(h))return 5;return 100}catch(_e){return 0}}
function mediaMime(v){return /(?:mpegurl|dash[+]xml|^video[/]|^audio[/]|application[/]octet-stream)/i.test(s(v))}
function hostPrio(u){try{var h=new URL(s(u)).hostname.toLowerCase();if(h.indexOf("uqload.")>=0)return 1000;if(h.indexOf("lecteurvideo")>=0)return 500;if(h.indexOf("emmmmbed")>=0)return -100;if(/megaup|lulustream|voe[.]sx|vidmoly/.test(h))return 0;return 10}catch(_e){return 0}}
async function fetchTimed(url,ref,ms){try{var call=g.fetch(url,{headers:headers(ref),redirect:"follow"});var wait=new Promise(function(resolve){try{if(typeof setTimeout==="function")setTimeout(function(){resolve(null)},ms)}catch(_e){}});var r=await Promise.race([call,wait]);return r||null}catch(_e){return null}}
function playerLikeUrl(u){try{var x=new URL(s(u)),h=x.hostname.toLowerCase(),p=(h+x.pathname).toLowerCase();if(!/^https?:$/.test(x.protocol))return false;if(media(u))return false;if(/[/]taunt[/]|[/]troll[/]/i.test(p))return false;if(h.indexOf("wookafr.")>=0)return false;if(/[.](?:css|js|jpe?g|png|gif|webp|svg|ico|woff2?|ttf)(?:[?#]|$)/i.test(p))return false;if(/google|facebook|twitter|instagram|youtube|doubleclick|googlesyndication|googletagmanager|cloudflare/.test(h))return false;return /embed|player|video|watch|stream|play|lecteurvideo|vidmoly|vidzy|streamtape|sendvid|vidoza|uqload|voe|sibnet|dailymotion|up4fun|lulustream|luluvid|filemoon|moonplayer|emmmmbed|megaup/.test(p)}catch(_e){return false}}
function pageUrls(html,base){var text=String(html==null?"":html),out=[],seen={};function add(u){u=abs(u,base);if(!u||seen[u]||bad(u))return;seen[u]=1;out.push(u)}try{if(typeof _spv186UnpackPackedPlayer==="function")text=_spv186UnpackPackedPlayer(text)}catch(_e){}try{if(typeof _spv241ExplicitPlayerPayloadUrls==="function"){var ex=_spv241ExplicitPlayerPayloadUrls(text,base)||[];for(var i=0;i<ex.length;i++)add(ex[i])}if(typeof _extractUrls==="function"){var ord=_extractUrls(text,base)||[];for(var j=0;j<ord.length;j++)add(ord[j])}}catch(_e){}var plain=text.split(String.fromCharCode(92)+"/").join("/").split(String.fromCharCode(92)+"u0026").join("&").replace(/&amp;/gi,"&");var re=/(?:src|href|data-src|file|url)[ ]*[:=][ ]*["']([^"']+)["']/gi,m;while((m=re.exec(plain))!==null)add(m[1]);var re2=/https?:[/][/][^"'<> ]+[.](?:m3u8|mpd|mp4|m4v|mkv|webm)(?:[?][^"'<> ]*)?/gi;while((m=re2.exec(plain))!==null)add(m[0]);return out}
function streamRows(urls,ref){if(typeof _streams==="function"){try{return _streams(urls,ref)}catch(_e){}}var z=[];for(var i=0;i<(urls||[]).length;i++){var u=s(urls[i]);if(u)z.push(row(u,ref))}return z}
async function targetCrawl(seeds,pageUrl){var queue=[],seen={},out=[];function add(u,ref,depth){u=abs(s(u),pageUrl);if(!u||seen[u])return;if(media(u)&&u.toLowerCase().indexOf("uqload.")<0){seen[u]=1;out=out.concat(streamRows([u],ref||pageUrl));return}if(media(u)||!playerLikeUrl(u))return;seen[u]=1;queue.push({url:u,ref:ref||pageUrl,depth:depth||0})}for(var i=0;i<(seeds||[]).length&&i<c.maxPlayers;i++){var sd=s(seeds[i]);if(sd)add(sd,pageUrl,0)}if(out.length)return out;var steps=0,started=Date.now();while(queue.length&&steps<10&&!out.length){if(Date.now()-started>9000)break;queue.sort(function(a,b){return hostPrio(b.url)-hostPrio(a.url)||a.depth-b.depth});var item=queue.shift();if(!item)break;steps++;var r=await fetchTimed(item.url,item.ref,3000);if(!r||r.ok===false)continue;var cu=s(r.url)||item.url;if(/[/]taunt[/]|[/]troll[/]/i.test(cu))continue;var ct="";try{ct=s(r.headers.get("content-type")).toLowerCase()}catch(_e){}if(mediaMime(ct)||(media(cu)&&cu.toLowerCase().indexOf("wookafr.")<0)){out=out.concat(streamRows([cu],item.ref||pageUrl));break}var html="";try{html=await r.text()}catch(_e){html=""}var urls=pageUrls(html,cu),found=[];for(var ui=0;ui<urls.length;ui++){if(media(urls[ui])&&!/[/]taunt[/]|[/]troll[/]/i.test(urls[ui]))found.push(urls[ui])}var manifests=[];for(var fi=0;fi<found.length;fi++){if(/[.](?:m3u8|mpd)(?:[?#]|$)/i.test(found[fi]))manifests.push(found[fi])}if(manifests.length){out=out.concat(streamRows(manifests.slice(0,3),cu));break}if(item.depth>=2)continue;var next=[];for(var ni=0;ni<urls.length;ni++){if(playerLikeUrl(urls[ni]))next.push(urls[ni])}next.sort(function(a,b){return hostPrio(b)-hostPrio(a)});for(var nj=0;nj<next.length&&nj<8;nj++){var nu=abs(next[nj],cu);if(!nu||seen[nu])continue;seen[nu]=1;queue.push({url:nu,ref:cu,depth:item.depth+1})}}return out}
async function resolveSeeds(page,base){var cfg=smpConfig(page);if(!cfg||!cfg.rest)return playerSeeds(page);var rest=abs(cfg.rest,base),j=await jsonDoc(rest+"?"+queryString(cfg.params),page.url);if(!j||!j.ok)return playerSeeds(page);var key=s(j.key),play=s(rest).replace(/\/resolve(?:\?.*)?$/i,"/play"),seeds=[],seen={};function add(u){u=abs(u,base);if(u&&!bad(u)&&!seen[u]){seen[u]=1;seeds.push(u)}}var directPlay=abs(s(j.play),base);if(/^https?:\/\//i.test(directPlay)&&!bad(directPlay)){add(directPlay)}var servers=Array.isArray(j.servers)?j.servers.slice(0):[];servers.sort(function(a,b){return seedScore(s(b&&b.host))-seedScore(s(a&&a.host))});if(j.url&&seedScore(j.url)>=100)add(j.url);var pending=[];for(var i=0;i<servers.length&&i<5;i++){var srv=servers[i]||{},idx=srv.i!=null?srv.i:i;if(!key||!play)continue;(function(serverIndex){var call=jsonDoc(play+"?"+queryString({k:key,i:serverIndex}),page.url);pending.push(new Promise(function(resolve){var done=false;function fin(v){if(done)return;done=true;resolve(v)}try{if(typeof setTimeout==="function")setTimeout(function(){fin(null)},4000)}catch(_e){}Promise.resolve(call).then(fin,function(){fin(null)})}))})(idx)}var played=await Promise.all(pending);for(var pi=0;pi<played.length;pi++){var pr=played[pi];if(pr&&pr.ok&&pr.url)add(pr.url)}var pageSeeds=playerSeeds(page);for(var ei=0;ei<pageSeeds.length;ei++)add(pageSeeds[ei]);if(!seeds.length)return playerSeeds(page);seeds.sort(function(a,b){return seedScore(b)-seedScore(a)});return seeds.slice(0,c.maxPlayers)}
async function resolve(a){var q=req(a);if(!q)return[];var m=await meta(q);if(!m)return[];q.title=m.title;q.imdbId=m.imdbId;for(var bi=0;bi<c.bases.length;bi++){var base=c.bases[bi].replace(/\/$/,""),detail=await searchAt(base,m,q);if(!detail)continue;var page=await episodePage(detail,q),seeds=await resolveSeeds(page,base),rows=[],out=[],seen={},identity=q.type==="movie"?sourceOwnedMoviePageIdentity({url:detail.url,type:"text/html",body:detail.text},base,q,m):null,directRows=[],crawlSeeds=[];for(var si=0;si<seeds.length;si++){var host="";try{host=new URL(seeds[si]).hostname.toLowerCase()}catch(_e){}if(media(seeds[si])&&host.indexOf("uqload.")<0&&seedScore(seeds[si])>=100)directRows.push(row(seeds[si],page.url));else if(!media(seeds[si]))crawlSeeds.push(seeds[si])}rows=directRows.slice(0);if(crawlSeeds.length){try{var crawled=await targetCrawl(crawlSeeds.slice(0,c.maxPlayers),page.url);if(Array.isArray(crawled))rows=rows.concat(crawled)}catch(_e){}}if(!Array.isArray(rows))rows=[];for(var ri=0;ri<rows.length&&out.length<c.maxStreams;ri++){var u=s(rows[ri]&&rows[ri].url);if(!u||seen[u])continue;seen[u]=1;var y=Object.assign({},rows[ri]);y.url=u;y.provider="wookafr";y.name=y.name||"Wookafr";y.title=y.title||"Wookafr";if(identity){y.niakvioIdentityAuthority="source-owned-reader-page-tmdb-v1";y.niakvioIdentityMediaType="movie";y.niakvioIdentityTmdbId=identity.tmdbId;y.niakvioIdentityImdbId=identity.imdbId;y.niakvioIdentitySourcePageMatched=true;y.niakvioPresentationOnly=true}out.push(y)}if(out.length)return out}return[]}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__niakvioWookafrCurrentV2)return false;var fn=async function(){try{return await resolve(arguments)}catch(_e){return[]}};fn.__niakvioWookafrCurrentV2=true;o[k]=fn;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports){ok=install(module.exports,"getStreams")||install(module.exports,"streams")}}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"wookafr",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "bases": ["https://wookafr.boston", "https://wookafr.center", "https://wookafr.plus"],
        "userAgent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36",
        "minIdentityScore": 80,
        "maxPlayers": 40,
        "maxStreams": 40,
        "crawlDepth": 4,
    }
    cfg.update(dict(options or {}))
    bases = []
    for value in cfg.get("bases") or []:
        base = str(value or "").rstrip("/")
        if base.startswith(("http://", "https://")) and base not in bases:
            bases.append(base)
    if not bases:
        raise ValueError(f"{MANAGED_FIX_ID}: at least one http(s) base is required")
    cfg["bases"] = bases[:8]
    cfg["minIdentityScore"] = max(50, min(int(cfg.get("minIdentityScore") or 80), 180))
    cfg["maxPlayers"] = max(1, min(int(cfg.get("maxPlayers") or 40), 40))
    cfg["maxStreams"] = max(1, min(int(cfg.get("maxStreams") or 40), 40))
    cfg["crawlDepth"] = max(1, min(int(cfg.get("crawlDepth") or 4), 5))
    js = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(cfg, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtimeFamily": "wookafr-current-smp-resolve-v3",
            "identity": "source-owned-reader-page-tmdb-v1",
            "identityProof": "source-detail-page-imdb-link-crosschecked-with-tmdb-external-id",
            "sourcePageIdentityFunction": "sourceOwnedMoviePageIdentity",
            "upstreamJsExecuted": False,
            "coreFinalOutputOwnership": True,
            "terminalResolution": "all-player-seeds-sequential-bounded-crawl",
            "semanticLanes": ["movie", "tv"],
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
