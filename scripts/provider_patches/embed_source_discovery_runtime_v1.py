#!/usr/bin/env python3
"""Reusable Provider Lego for discovered external player source lists.

The Brain source-discovery oracle supplies validated TMDB page templates and
source URL templates.  At runtime this Lego validates the provider page title,
probes the configured sources with a bounded HTML/JSON/iframe crawl, and returns
only a verified ``#EXTM3U`` manifest or direct video stream.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.GENERIC.EMBED_SOURCE_DISCOVERY.RUNTIME.V1"
GENERIC_REUSABLE = True
MARKER = "NIAKVIO_EMBED_SOURCE_DISCOVERY_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_EMBED_SOURCE_DISCOVERY_RUNTIME_V1 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){return s(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/&[^;]+;/g," ").replace(/[^a-z0-9]+/g," ").trim()}
function uniq(v){var out=[],seen={};for(var i=0;i<v.length;i++){var x=s(v[i]);if(!x||seen[x])continue;seen[x]=1;out.push(x)}return out}
function coord(v,d){var n=Number(v);return Number.isInteger(n)&&n>=0?n:d}
function request(args){var first=args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
var md=(obj&&(obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata))||(args[4]&&typeof args[4]==="object"?args[4]:null)||ctx.tmdbMetadata||{};
var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
var media=s((obj&&(obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.mediaType||ctx.type||"").toLowerCase();
var season=coord(obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season),1);
var episode=coord(obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode),1);
var isTv=/tv|serie|series|anime|show/.test(media)||(obj&&obj.season!=null)||(typeof args[2]==="number"&&args[2]>=0&&media!=="movie");
var title=s(md.title||md.name||md.original_title||md.original_name||obj&&(obj.title||obj.name)||ctx.title||"");
return{tmdbId:id,isTv:isTv,season:season,episode:episode,title:title}}
async function fillTitle(q){if(q.title)return;
try{var cache=g.__nuvioTmdbMetadataCacheV1;if(cache&&typeof cache==="object"){var row=cache["tv:"+q.tmdbId]||cache["movie:"+q.tmdbId];if(row&&row.metadata){q.title=s(row.metadata.title||row.metadata.name||row.metadata.original_title||row.metadata.original_name);return}}}catch(_e){}
try{var getter=g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function"){var res=await getter({tmdbId:q.tmdbId,mediaType:q.isTv?"tv":"movie",tmdbNamespace:q.isTv?"tv":"movie",season:q.season,episode:q.episode});if(res&&res.metadata)q.title=s(res.metadata.title||res.metadata.name||res.metadata.original_title||res.metadata.original_name)}}catch(_e){}}
function fill(tpl,q,query){var out=s(tpl).replace(/\{tmdbId\}|\{id\}/g,encodeURIComponent(q.tmdbId)).replace(/\{mediaType\}|\{type\}/g,q.isTv?"tv":"movie").replace(/\{season\}/g,String(q.season)).replace(/\{episode\}/g,String(q.episode)).replace(/\{imdbId\}/g,"");if(query!=null)out=out.replace(/\{(?:query|search|q)\}/g,encodeURIComponent(s(query)));return out}
function H(ref,extra){var h={"User-Agent":c.ua,"Accept":"text/html,application/xhtml+xml,application/json,*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7","Referer":ref||c.siteBase+"/"};if(extra&&typeof extra==="object")for(var k in extra)if(extra[k]!=null)h[k]=String(extra[k]);return h}
async function get(url,ref,opt){opt=opt||{};var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},opt.timeout||c.timeout)}
var r=await g.fetch(url,{method:opt.method||"GET",redirect:"follow",headers:H(ref,opt.headers),signal:ctrl?ctrl.signal:undefined});var text=await r.text();var ct="";try{ct=(r.headers&&typeof r.headers.get==="function"&&(r.headers.get("content-type")||""))||""}catch(_e){}return{ok:!!r.ok,status:Number(r.status)||0,url:s(r.url)||url,text:text||"",ct:s(ct).toLowerCase()}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function toBase(n,b){var d="0123456789abcdefghijklmnopqrstuvwxyz",out="";while(n>0){out=d.charAt(n%b)+out;n=Math.floor(n/b)}return out||"0"}
function unpack(text){try{var m=/eval\(function\(p,a,c,k,e,d\)\{[\s\S]*?\}\('([\s\S]*?)',(\d+),(\d+),'([\s\S]*?)'\.split\('\|'\)/.exec(text||"");if(!m)return"";
var p=m[1],a=parseInt(m[2],10),c=parseInt(m[3],10),k=m[4].split("|");if(!a||!c||!k.length)return"";
for(var i=c-1;i>=0;i--){var rep=k[i];if(!rep)continue;var tok=toBase(i,a);p=p.replace(new RegExp("\\b"+tok.replace(/[.*+?^${}()|[\]\\]/g,"\\$&")+"\\b","g"),function(){return rep})}
return p}catch(_e){return""}}
function clean(u,base){var x=s(u).replace(/&amp;/gi,"&");if(!x||x.indexOf("data:")===0||x.indexOf("javascript:")===0||x.indexOf("#")===0)return"";try{var z=new URL(x,base||c.siteBase);if(z.protocol!=="http:"&&z.protocol!=="https:")return"";return z.toString()}catch(_e){return""}}
function mediaCandidate(u){return /\.(?:m3u8|mp4|webm)(?:[?#]|$)/i.test(s(u))}
function jsonMedia(text,base){var out=[],urls=[];try{var root=JSON.parse(text||"")}catch(_e){return{media:out,urls:urls}}
function walk(node,key){if(!node)return;if(Array.isArray(node)){for(var i=0;i<node.length&&i<12;i++)walk(node[i],key);return}
if(typeof node==="object"){for(var k in node){if(!Object.prototype.hasOwnProperty.call(node,k))continue;walk(node[k],String(k).toLowerCase())}return}
if(typeof node==="string"){var v=clean(node,base);if(!v||!/^https?:\/\//i.test(v))return;var k=String(key||"");if(mediaCandidate(v)||/^(file|src|url|source|link|stream|hls|mp4|video)$/.test(k)){if(mediaCandidate(v))out.push(v);else urls.push(v)}}}
    walk(root,"");return{media:uniq(out).slice(0,40),urls:uniq(urls).slice(0,40)}}
function scanMedia(text,base){var out=[],full=s(text)+"\n"+unpack(s(text)),re=/https?:\/\/[^"'<>\s\\]+\.(?:m3u8|mp4|webm)[^"'<>\s\\]*/gi,m;
while((m=re.exec(full))!==null){var u=clean(m[0],base);if(u)out.push(u);if(out.length>=8)break}
var fileRe=/["']?(?:file|src|source)["']?\s*[:=]\s*["'](https?:\/\/[^"']+)["']/gi;while((m=fileRe.exec(full))!==null){var f=clean(m[1],base);if(f&&mediaCandidate(f))out.push(f);if(out.length>=12)break}
return uniq(out).slice(0,12)}
function seeds(text,base){var out=[],full=s(text)+"\n"+unpack(s(text)),m,re=/<(?:iframe|video|source)\b[^>]*>/gi;
while((m=re.exec(full))!==null){var tag=m[0],a=/(?:src|data-src)\s*=\s*["']([^"']+)["']/i.exec(tag);if(a){var u=clean(a[1],base);if(u)out.push(u)}var api=/\bdata-api\s*=\s*["']([^"']+)["']/i.exec(tag);if(api){var au=clean(api[1],base);if(au)out.push(au)}}
var loc=/(?:window\.)?location(?:\.href)?\s*=\s*["']([^"']+)["']|location\.replace\(\s*["']([^"']+)["']/gi;while((m=loc.exec(full))!==null){var lu=clean(m[1]||m[2],base);if(lu)out.push(lu)}
var jm=jsonMedia(text,base);out=out.concat(jm.media,jm.urls);out=out.concat(scanMedia(text,base));return uniq(out).filter(function(u){return /^https?:\/\//i.test(u)}).slice(0,16)}
function queryVariants(t){var out=[],raw=s(t),base=raw.split(":")[0].trim();if(base&&base!==raw)out.push(base);if(raw&&out.indexOf(raw)<0)out.push(raw);return out}
function searchLinks(text,base){var out=[],origin="";try{origin=new URL(base).hostname}catch(_e){}var re=/<a\b([^>]*)>([\s\S]{0,240}?)<\/a>/gi,m;while((m=re.exec(s(text)))!==null){var hm=/href\s*=\s*["']([^"']+)["']/i.exec(m[1]);if(!hm)continue;var u=clean(hm[1],base);if(!u)continue;var z;try{z=new URL(u)}catch(_e){continue}if(z.hostname!==origin)continue;var path=z.pathname.toLowerCase();if(path==="/"||/\/(?:category|tag|genre|search|wp-|feed|contact|dmca|privacy|about|author|page)\//.test(path))continue;if(/[?&](?:s|q)=/i.test(z.search))continue;var t=s(m[2]).replace(/<[^>]*>/g," ").replace(/&[^;]+;/g," ");out.push({url:u,text:t})}return out.slice(0,80)}
function playerLinks(text,base){var out=[],origin="";try{origin=new URL(base).hostname}catch(_e){}var re=/<a\b([^>]*)>([\s\S]{0,240}?)<\/a>/gi,m;while((m=re.exec(s(text)))!==null){var hm=/href\s*=\s*["']([^"']+)["']/i.exec(m[1]);if(!hm)continue;var u=clean(hm[1],base);if(!u)continue;var z;try{z=new URL(u)}catch(_e){continue}if(z.hostname===origin)continue;if(/(?:\/e\/|\/embed|embed-|\/player|\/watch|\/stream|\/video|\/shell\.php|getvid|sibnet|uqload|upstream|vudeo|vvide|filemoon|streamtape|vidmoly|sendvid|mixdrop|mp4upload|dood|okru|vidsrc|multiembed|[?&](?:data|file|url|v)=)/i.test(u))out.push(u)}return uniq(out).slice(0,48)}
async function terminal(url,ref){var isHls=/\.m3u8(?:[?#]|$)/i.test(url),opt={timeout:c.timeout};if(!isHls)opt.headers={Range:"bytes=0-2047"};
var r=await get(url,ref,opt);if(!r||!r.ok)return null;var head=s(r.text).slice(0,64);if(/^#EXTM3U/i.test(head))return{url:r.url||url,kind:"hls",text:r.text,referer:ref};
if(/^video\//i.test(r.ct)||/mpegurl/i.test(r.ct)||/ftyp/i.test(r.text.slice(0,64))||(mediaCandidate(url)&&/\.(?:mp4|webm)(?:[?#]|$)/i.test(url)))return{url:r.url||url,kind:"mp4",text:r.text||"",referer:ref};return null}
function quality(text){var best=0,re=/RESOLUTION=\d+x(\d+)/gi,m;while((m=re.exec(text||""))!==null){var n=parseInt(m[1],10)||0;if(n>best)best=n}return best?best+"p":"HD"}
async function probe(candidate,pageUrl){var first=await get(candidate,pageUrl,{timeout:c.timeout});if(!first||!first.ok)return null;
var head=s(first.text).slice(0,64);if(/^#EXTM3U/i.test(head))return{url:first.url||candidate,kind:"hls",text:first.text,referer:pageUrl};
if(/^video\//i.test(first.ct)||/mpegurl/i.test(first.ct)||(mediaCandidate(first.url||candidate)&&/\.(?:mp4|webm)(?:[?#]|$)/i.test(first.url||candidate)))return{url:first.url||candidate,kind:"mp4",text:first.text||"",referer:pageUrl};
var queue=[],seen={},i;var direct=scanMedia(first.text||"",first.url||candidate),jm=jsonMedia(first.text||"",first.url||candidate);direct=uniq(direct.concat(jm.media));
for(i=0;i<direct.length;i++){var t=await terminal(direct[i],first.url||candidate);if(t)return t}
var nextSeeds=seeds(first.text||"",first.url||candidate);for(i=0;i<nextSeeds.length;i++)queue.push({url:nextSeeds[i],depth:0,ref:first.url||candidate});
var hops=0,maxDepth=Math.max(0,Math.min(2,Number(c.maxDepth)||2));
while(queue.length&&hops<12&&queue[0].depth<=maxDepth){var item=queue.shift(),key=item.url;if(seen[key])continue;seen[key]=1;hops++;
 var r=await get(item.url,item.ref,{timeout:c.timeout});if(!r||!r.ok)continue;
 var h=s(r.text).slice(0,64);if(/^#EXTM3U/i.test(h))return{url:r.url||item.url,kind:"hls",text:r.text,referer:item.ref};
 if(/^video\//i.test(r.ct)||/mpegurl/i.test(r.ct)||mediaCandidate(r.url||item.url)){var vt=await terminal(r.url||item.url,item.ref);if(vt)return vt}
 var med=uniq(scanMedia(r.text||"",r.url||item.url).concat(jsonMedia(r.text||"",r.url||item.url).media));
 for(var j=0;j<med.length;j++){var tt=await terminal(med[j],r.url||item.url);if(tt)return tt}
 if(item.depth<maxDepth){var ss=seeds(r.text||"",r.url||item.url);for(var k=0;k<ss.length;k++){if(!seen[ss[k]])queue.push({url:ss[k],depth:item.depth+1,ref:r.url||item.url})}}
}
return null}
async function resolve(args){var q=request(args),out=[],seen={};if(!/^\d+$/.test(q.tmdbId||""))return out;await fillTitle(q);if(c.requireTitle&&!q.title)return out;
var page=null,pageUrl="",i,vi,variants;
async function identityOk(text){var n=norm(text||""),tn=norm(q.title);if(!tn)return true;if(n.indexOf(tn)>=0)return true;var list=queryVariants(q.title);for(var x=0;x<list.length;x++){var vn=norm(list[x]);if(vn.length>=6&&vn.split(" ").length>=2&&n.indexOf(vn)>=0)return true}return false}
var searchTpl=s(c.searchTemplate||"");
if(searchTpl&&q.title){variants=queryVariants(q.title);
for(vi=0;vi<variants.length&&!page;vi++){var query=variants[vi],su=clean(fill(searchTpl,q,query),c.siteBase+"/");if(!su)continue;
 var sp=await get(su,c.siteBase+"/",{timeout:c.timeout});if(!sp||!sp.ok)continue;
 var links=searchLinks(sp.text||"",sp.url||su),best=null,bestScore=0;
 for(i=0;i<links.length;i++){var link=links[i],an=norm(link.text),sl=norm(link.url.replace(/^https?:\/\/[^/]+/,"").replace(/[-_\/]+/g," ")),cand=norm(query),score=0;
  if(cand&&(an.indexOf(cand)>=0||sl.indexOf(cand)>=0))score=100+cand.length;
  else{var tks=cand.split(" ").filter(function(t){return t.length>=3});if(tks.length>=2){var hay=an+" "+sl,hit=0;for(var ti=0;ti<tks.length;ti++)if(hay.indexOf(tks[ti])>=0)hit++;var ratio=hit/tks.length;if(ratio>=0.8)score=Math.floor(50+ratio*10+hit)}}
  if(score>bestScore){bestScore=score;best=link}}
 if(!best||bestScore<50)continue;
 var cp=await get(best.url,sp.url||su,{timeout:c.timeout});if(!cp||!cp.ok)continue;
 if(!(await identityOk(cp.text||"")))continue;
 page={ok:true,status:cp.status,url:cp.url||best.url,text:cp.text||"",ct:cp.ct};pageUrl=best.url}
}
if(!page){var tpl=q.isTv?(c.tvPageTemplate||c.pageTemplate):c.pageTemplate,url=clean(fill(tpl,q),c.siteBase);if(!url)return out;
 var direct=await get(url,c.siteBase+"/",{timeout:c.timeout});if(!direct||!direct.ok)return out;
 if(q.title&&norm(direct.text||"").indexOf(norm(q.title))<0)return out;
 page=direct;pageUrl=url}
var entries=[],i2;
if(c.dynamicSources!==false){var dyn=playerLinks(page.text||"",pageUrl);for(i2=0;i2<dyn.length;i2++){var host="";try{host=new URL(dyn[i2]).hostname.replace(/^www\./,"")}catch(_e){}entries.push({url:dyn[i2],label:host||"Auto",language:"Auto"})}}
var templates=Array.isArray(c.sourceTemplates)?c.sourceTemplates:[];
for(i2=0;i2<templates.length;i2++){var row=templates[i2],tplText=typeof row==="string"?row:(row&&(row.template||row.url))||"";if(!tplText)continue;var built=fill(tplText,q);if(!/^https?:\/\//i.test(built))built=c.siteBase+"/"+s(built).replace(/^\//,"");entries.push({url:built,label:s(row&&typeof row==="object"&&(row.label||row.name)||"Auto"),language:s(row&&typeof row==="object"&&row.language)||"Auto"})}
var cands=[];for(i2=0;i2<entries.length;i2++){var en=entries[i2];if(!en.url||seen["cand:"+en.url])continue;seen["cand:"+en.url]=1;cands.push(en)}
cands=cands.slice(0,Math.max(1,Number(c.maxSources)||12));
for(i=0;i<cands.length&&out.length<c.maxStreams;i++){var entry=cands[i],candidate=entry.url;
 var media=await probe(candidate,pageUrl);if(!media)continue;var key=(media.url||"").trim();if(seen["media:"+key])continue;seen["media:"+key]=1;
 var title=c.name+" ["+(entry.label||"Auto")+"] "+q.title;
 out.push({name:title,title:title,url:media.url,quality:quality(media.text),language:entry.language||"Auto",headers:{"User-Agent":c.ua,"Referer":media.referer||pageUrl},provider:c.provider,isDirect:true})}
return out}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:c.provider,resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def _templates(value: Any) -> list[dict[str, str]]:
    out: list[dict[str, str]] = []
    for item in value if isinstance(value, (list, tuple)) else []:
        if isinstance(item, str):
            text = item.strip()
            if text:
                out.append({"template": text, "label": "Auto", "language": ""})
        elif isinstance(item, dict):
            text = str(item.get("template") or item.get("url") or "").strip()
            if text:
                out.append({
                    "template": text,
                    "label": str(item.get("label") or item.get("name") or "Auto").strip(),
                    "language": str(item.get("language") or "").strip(),
                })
        if len(out) >= 24:
            break
    return out


def apply(text: str, options: dict[str, Any] | None = None, context: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    raw = dict(options or {})
    provider = str(raw.get("provider") or raw.get("providerId") or (context or {}).get("provider_id") or "").strip().casefold().replace("_", "-")
    if not provider:
        raise ValueError("embed source discovery Lego requires provider")
    context_provider = str((context or {}).get("provider_id") or "").strip().casefold().replace("_", "-")
    if context_provider and context_provider != provider:
        raise ValueError(f"embed source discovery Lego provider mismatch: {provider} != {context_provider}")
    site_base = str(raw.get("siteBase") or raw.get("site_base") or raw.get("base") or "").strip().rstrip("/")
    if not site_base.startswith(("http://", "https://")):
        raise ValueError("embed source discovery Lego requires HTTP(S) siteBase")
    templates = _templates(raw.get("sourceTemplates") or raw.get("source_templates"))
    if not templates:
        raise ValueError("embed source discovery Lego requires sourceTemplates")
    cfg = {
        "provider": provider,
        "name": str(raw.get("name") or raw.get("brand") or provider).strip() or provider,
        "siteBase": site_base,
        "searchTemplate": str(raw.get("searchTemplate") or raw.get("search_template") or "").strip(),
        "dynamicSources": bool(raw.get("dynamicSources", raw.get("dynamic_sources", True))),
        "pageTemplate": str(raw.get("pageTemplate") or raw.get("page_template") or "/movies/{tmdbId}?streaming=true").strip(),
        "tvPageTemplate": str(raw.get("tvPageTemplate") or raw.get("tv_page_template") or "/tv/{tmdbId}?streaming=true").strip(),
        "sourceTemplates": templates,
        "maxSources": max(1, min(int(raw.get("maxSources") or raw.get("max_sources") or 12), 24)),
        "maxStreams": max(1, min(int(raw.get("maxStreams") or raw.get("max_streams") or 40), 40)),
        "maxDepth": max(0, min(int(raw.get("maxDepth") or raw.get("max_depth") or 2), 2)),
        "timeout": max(1000, min(int(raw.get("timeoutMs") or raw.get("timeout_ms") or 9000), 20000)),
        "requireTitle": bool(raw.get("requireTitle", True)),
        "ua": str(raw.get("userAgent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(cfg, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtimeFamily": "embed-source-discovery-v1",
            "provider": provider,
            "identity": "tmdb-page-title-before-source-probe",
            "sourceTemplatesConfigured": len(templates),
            "terminalProofRequired": True,
            "runtimeResolverRegistration": True,
            "genericReusable": True,
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
