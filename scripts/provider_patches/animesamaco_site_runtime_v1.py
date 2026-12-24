#!/usr/bin/env python3
"""AnimeSamaCo current-site runtime Lego.

Observable clean-room contracts:
- catalogue GET /search.php?search={query} -> /catalogue/{slug}/ cards;
- anime series page -> /catalogue/{slug}/saison-{n}/ -> episode-{e}/;
- episode page exposes player options; the primary ansembed reader exposes an
  HLS master URL in its HTML or through the same-origin vr_extract_embed helper.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.ANIMESAMA-CO.SITE.RUNTIME.V1"
MARKER = "NIAKVIO_ANIMESAMACO_SITE_RUNTIME_V1"

WRAPPER = r'''
/* NIAKVIO_ANIMESAMACO_SITE_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function runtimeBase(){try{var m=typeof NIAKVIO_PROVIDER_MODEL!=="undefined"&&NIAKVIO_PROVIDER_MODEL,b=s(m&&(m.officialSite||m.knownSite)||c.base);return b.replace(/\/$/,"")}catch(_e){return s(c.base).replace(/\/$/,"")}}
function norm(v){return s(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[’'\x60]/g,"").replace(/[^a-z0-9]+/g," ").replace(/\s+/g," ").trim()}
function visible(v){var src=String(v==null?"":v),low=src.toLowerCase(),out="",i=0;while(i<src.length){if(src.charAt(i)!=="<"){out+=src.charAt(i);i++;continue}if(low.slice(i,i+7)==="<script"){var cs=low.indexOf("</script",i+7);if(cs<0)break;var es=src.indexOf(">",cs+8);i=es<0?src.length:es+1;out+=" ";continue}if(low.slice(i,i+6)==="<style"){var ct=low.indexOf("</style",i+6);if(ct<0)break;var et=src.indexOf(">",ct+7);i=et<0?src.length:et+1;out+=" ";continue}var end=src.indexOf(">",i+1);if(end<0){out+=src.slice(i);break}out+=" ";i=end+1}return out.replace(/&quot;/gi,'"').replace(/&#0*39;|&#x0*27;|&apos;/gi,"'").replace(/&nbsp;/gi," ").replace(/&amp;/gi,"&").replace(/\s+/g," ").trim()}
function request(a){
  var first=a[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g&&g.__nuvioMediaContext||{}}catch(_e){}
  var semantic=s((o&&o.semanticType)||ctx.semanticType||"").toLowerCase();
  var raw=s((o&&(o.canonicalMediaType||o.mediaType||o.type))||a[1]||ctx.canonicalMediaType||ctx.mediaType||semantic||"").toLowerCase();
  if(raw==="series")raw="tv";
  if(semantic==="anime"||(raw==="tv"&&!semantic))raw="anime";
  if(raw!=="anime")return null;
  var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"?first:"")||ctx.tmdbId);if(!/^\d+$/.test(id))return[];
  return{type:"anime",transport:"tv",tmdbId:id,season:(function(v){v=Number(v);return isFinite(v)&&v>=0?Math.floor(v):1})((o&&o.season)!=null?o.season:(a[2]!=null?a[2]:ctx.season)),episode:Number((o&&o.episode)!=null?o.episode:(a[3]!=null?a[3]:ctx.episode))||1,metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||ctx.tmdbMetadata||ctx.fixtureMetadata||null}
}
function headers(ref,accept){var h={"User-Agent":c.ua,"Accept":accept||"text/html,application/xhtml+xml,*/*","Accept-Language":"fr-FR,fr;q=0.9,en;q=0.7"};if(ref)h.Referer=ref;return h}
async function text(url,opt){try{var o=opt&&typeof opt==="object"?Object.assign({},opt):{};o.headers=Object.assign(headers(o.referer||""),o.headers||{});delete o.referer;o.redirect="follow";var r=await g.fetch(url,o);if(!r||!r.ok)return null;return{url:r.url||url,text:await r.text()}}catch(_e){return null}}
function projected(v){if(v&&v.state==="ok"&&v.metadata)v=v.metadata;return v&&typeof v==="object"?v:null}
async function meta(q){var direct=projected(q&&q.metadata);if(direct)return direct;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var z=await fn({tmdbId:q.tmdbId,mediaType:q.transport,tmdbNamespace:q.transport}),m=projected(z&&z.metadata||z);if(m)return m}}catch(_e){}try{var ctx=g&&g.__nuvioMediaContext||{};return projected(ctx.tmdbMetadata||ctx.fixtureMetadata)}catch(_e){return null}}
function aliases(m){var out=[],seen={};function add(v){var x=s(v);if(x&&!seen[x]){seen[x]=1;out.push(x)}}if(m){add(m.title);add(m.name);add(m.original_title);add(m.original_name);var alt=m.alternative_titles&&(m.alternative_titles.titles||m.alternative_titles.results||m.alternative_titles);if(Array.isArray(alt))for(var i=0;i<alt.length&&i<8;i++)add(alt[i]&&(alt[i].title||alt[i].name))}return out.slice(0,6)}
function resultRows(html,page){var out=[],seen={},re=/<a\b[^>]*href="([^"]*\/catalogue\/[^"\/?#]+\/)"[^>]*>([\s\S]{0,2000}?)<\/a>/gi,m;while((m=re.exec(html||""))!==null&&out.length<40){var href=s(m[1]);if(/\/catalogue\/(?:$|[\?])/.test(href))continue;var u;try{u=new URL(href,page).toString()}catch(_e){continue}if(seen[u])continue;seen[u]=1;var label=visible(m[2]),kind=/^film\b/i.test(label)?"film":"anime";out.push({url:u,label:label,kind:kind})}return out}
function choose(rows,expected,isMovie){var n=norm(expected),best=null,bestScore=9999;for(var i=0;i<rows.length;i++){var raw=rows[i].label,label=norm(raw),base=label.replace(/\s+(?:anime|film)$/,""),score=100;if(!n||!base)continue;if(base===n)score=0;else if(base==="anime "+n||base==="film "+n)score=1;else if(base.indexOf(n)===0)score=6+base.slice(n.length).split(" ").filter(Boolean).length*3;else if(n.indexOf(base)===0)score=12+n.slice(base.length).split(" ").filter(Boolean).length;else if(base.indexOf(" "+n)>=0)score=24;else if(base.indexOf(n)>=0)score=30;else continue;if(!isMovie&&rows[i].kind==="film")score+=60;if(isMovie&&rows[i].kind!=="film")score+=30;if(!isMovie&&/\b(?:film|movie|junior high|spin-off|spinoff)\b/.test(base))score+=45;if(/\b(?:saison|season)\b/.test(base)&&!/\b(?:saison|season)\b/.test(n))score+=25;if(/\b0\b/.test(base)&&!/\b0\b/.test(n))score+=15;if(score<bestScore){best=rows[i];bestScore=score}}return best}
function searchVariants(alias){var out=[],seen={},q=s(alias);function add(v){v=s(v);if(v&&!seen[v.toLowerCase()]){seen[v.toLowerCase()]=1;out.push(v)}}var cut=s(q.split(/\s*[:：|–—]\s*|\s+-\s+/)[0]||q),plain=cut.replace(/^l['’]\s*/i,"").replace(/^(?:the|le|la|les|un|une)\s+/i,"");add(cut);add(plain);if(q!==cut)add(q);var words=plain.split(/\s+/).filter(Boolean);if(words.length>3)add(words.slice(0,3).join(" "));return out.slice(0,4)}
async function findAnime(als,isMovie){var base=runtimeBase();for(var i=0;i<als.length&&i<6;i++){var q=als[i],rows=[],seen={},variants=searchVariants(q);for(var vi=0;vi<variants.length;vi++){var v=variants[vi];var post=await text(base+"/template-php/defaut/fetch.php",{referer:base+"/",method:"POST",headers:{"Content-Type":"application/x-www-form-urlencoded","X-Requested-With":"XMLHttpRequest"},body:"query="+encodeURIComponent(v)});var found=post?resultRows(post.text,base+"/"):[];if(!found.length){var search=await text(base+"/search.php?search="+encodeURIComponent(v),{referer:base+"/"});if(search)found=resultRows(search.text,search.url)}for(var fi=0;fi<found.length;fi++){if(!seen[found[fi].url]){seen[found[fi].url]=1;rows.push(found[fi])}}}var picked=choose(rows,q,isMovie);if(picked)return picked}return null}
function episodeUrl(seasonHtml,seasonUrl,season,episode){var re=/<a\b[^>]*href="([^"]*\/episode-(\d+)\/)"[^>]*>/gi,m;while((m=re.exec(seasonHtml||""))!==null){if(Number(m[2])===episode){try{return new URL(m[1],seasonUrl).toString()}catch(_e){}}}return""}
function sagaUrl(html,page,episode){var re=/<a\b[^>]*href="([^"]*\/saga-[^"\/]*episode-(\d+)-a-(\d+)\/)"[^>]*>/gi,m,best="",bestStart=0;while((m=re.exec(html||""))!==null){var a=Number(m[2]),b=Number(m[3]);if(episode>=a&&episode<=b&&a>=bestStart){best=m[1];bestStart=a}}if(!best)return"";try{return new URL(best,page).toString()}catch(_e){return""}}
function shellUrls(html,page){var out=[],seen={},re=/<option\b[^>]*value="([^"]+)"[^>]*>/gi,m;while((m=re.exec(html||""))!==null&&out.length<40){var raw=s(m[1]).replace(/&amp;/gi,"&");if(!/^https?:\/\//i.test(raw)||seen[raw])continue;seen[raw]=1;out.push(raw)}return out}
function safeM3u8(raw){var x=s(raw).replace(/&amp;/gi,"&").replace(/\\\//g,"/");if(!/^https?:\/\//i.test(x))return"";try{var u=new URL(x);if(!/^https?:$/.test(u.protocol)||u.username||u.password||u.port)return"";return u.toString()}catch(_e){return""}}
function extractM3u8(html){var src=s(html),m=/\bsources\s*:\s*\[\s*\{\s*file\s*:\s*["'](https?:\/\/[^"']+)["']/i.exec(src)||/["']file["']\s*:\s*["'](https?:\/\/[^"']+\.m3u8[^"']*)["']/i.exec(src)||/(https?:\/\/[a-zA-Z0-9.-]+\/[^\s"'<>]+\.m3u8[^\s"'<>]*)/i.exec(src);return m?safeM3u8(m[1]):""}
async function shellMedia(embedUrl,episodeUrl){if(/\.m3u8(?:[?#]|$)/i.test(embedUrl))return safeM3u8(embedUrl);var embed=await text(embedUrl,{referer:episodeUrl,headers:{"Accept":"text/html,application/xhtml+xml,*/*"}});if(embed){var m=extractM3u8(embed.text);if(m)return m}try{var sep=episodeUrl.indexOf("?")>=0?"&":"?";var proxy=episodeUrl+sep+"vr_extract_embed=1&url="+encodeURIComponent(embedUrl);var p=await text(proxy,{referer:episodeUrl,headers:{"Accept":"application/json,*/*","X-Requested-With":"XMLHttpRequest"}});if(p){var data=null;try{data=await Promise.resolve(JSON.parse(p.text))}catch(_e){}if(data&&data.ok&&data.m3u8)return safeM3u8(data.m3u8)}}catch(_e){}return""}
function streamFor(m3u8,embedUrl,episodeUrl,q,expectedTitle,lang){var origin="";try{origin=new URL(embedUrl).origin}catch(_e){}return{name:"AnimeSamaCo | "+lang,title:expectedTitle+" | S"+q.season+"E"+q.episode+" | "+lang,url:m3u8,quality:"HD",language:lang,provider:"animesama-co",isDirect:true,headers:{"User-Agent":c.ua,"Referer":origin?origin+"/":episodeUrl,"Origin":origin||runtimeBase(),"Accept":"*/*"},niakvioIdentityAuthority:"provider-source-coordinate-v1",niakvioIdentityMediaType:"anime",niakvioIdentitySourceTitle:expectedTitle,niakvioIdentitySeason:q.season,niakvioIdentityEpisode:q.episode,niakvioPresentationOnly:true}}
async function resolve(a,_ctx){var q=request(a);if(q===null)return null;if(!q||!q.tmdbId)return[];var m=await meta(q),als=aliases(m);if(!als.length)return[];var expected=s(m&&(m.title||m.name||m.original_title||m.original_name))||als[0];var picked=await findAnime(als,false);if(!picked)return[];var base=runtimeBase(),root=picked.url.replace(/\/?$/,"/"),seasonUrl=root+"saison-"+q.season+"/",epUrl="";var seasonPage=await text(seasonUrl,{referer:root});if(seasonPage)epUrl=episodeUrl(seasonPage.text,seasonPage.url,q.season,q.episode);if(!epUrl){var rootPage=await text(root,{referer:base});if(!rootPage)return[];epUrl=episodeUrl(rootPage.text,rootPage.url,q.season,q.episode);if(!epUrl){var saga=sagaUrl(rootPage.text,rootPage.url,q.episode);if(!saga)return[];var sagaPage=await text(saga,{referer:root});if(!sagaPage)return[];epUrl=episodeUrl(sagaPage.text,sagaPage.url,q.season,q.episode)}if(!epUrl)return[]}var ep=await text(epUrl,{referer:seasonPage?seasonUrl:root});if(!ep)return[];var identity=visible((ep.text.match(/<title[^>]*>([\s\S]*?)<\/title>/i)||[])[1]||""),ni=norm(identity),nt=norm(expected),pickedTitle=s(picked.label||"").replace(/\s+(?:anime|film)$/i,""),pt=norm(pickedTitle),titleOk=(nt.length>=3&&ni.indexOf(nt)>=0)||(pt.length>=3&&ni.indexOf(pt)>=0);if(!titleOk){for(var k=0;k<als.length;k++)if(ni.indexOf(norm(als[k]))>=0){titleOk=true;break}}var seasonOk=ni.indexOf("saison "+q.season)>=0||ni.indexOf("season "+q.season)>=0||!/\b(?:saison|season)\b/.test(ni);if(!titleOk||!seasonOk||ni.indexOf("episode "+q.episode)<0)return[];var langM=/class="[^"]*as-lang-btn[^"]*active[^"]*"[^>]*data-lang="(vf|vostfr)"/i.exec(ep.text),lang=langM?langM[1].toUpperCase():"VOSTFR";var shells=shellUrls(ep.text,ep.url),out=[],seen={};for(var i=0;i<shells.length&&out.length<40;i++){var media=await shellMedia(shells[i],ep.url);if(media&&!seen[media]){seen[media]=1;out.push(streamFor(media,shells[i],ep.url,q,expected,lang))}}return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"animesama-co",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = {
        "base": "https://animesama.co",
        "ua": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/145 Safari/537.36",
    }
    cfg.update(dict(options or {}))
    cfg["base"] = str(cfg.get("base") or "").rstrip("/")
    if not cfg["base"].startswith(("http://", "https://")):
        raise ValueError("AnimeSamaCo site runtime base must be http(s)")
    js = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(cfg, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        js.lstrip(),
        data={
            "runtimeFamily": "animesamaco-catalogue-search-season-episode-ansembed-hls-v5",
            "identity": "source-coordinate-exact-title-season-episode",
            "runtimeResolverRegistration": True,
            "coreFinalOutputOwnership": True,
            "semanticLanes": ["anime"],
            "transportFallback": "tv-without-semantic-maps-to-anime-provider-locally",
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
