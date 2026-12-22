#!/usr/bin/env python3
"""Frenchstream exact TMDB movie/series runtime through the site MOV player.

Movie identity is ``f-{tmdbId}``; episodic identity is ``s-{tmdbId}`` with
season/episode coordinates. The site API (``film_api.php`` / ``eps_*.txt``)
declares an ``mov`` player on ``api.moviez.ac``. That player exposes a signed
short-lived token in ``window.P2``; ``POST /api/v2/stream`` with the token
returns the current HLS manifest. Only a 2xx HLS response beginning with
``#EXTM3U`` is returned. Other players (Vidzy/FSVID/Uqload) are fallbacks.
"""
from __future__ import annotations

import json
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.FRENCHSTREAM.RUNTIME.V4"
MARKER = "NIAKVIO_FRENCHSTREAM_MOVIEZ_RUNTIME_V4"

WRAPPER = r'''/* NIAKVIO_FRENCHSTREAM_MOVIEZ_RUNTIME_V4 */
/* NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1 */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
function req(args){var first=args[0],o=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
 var semantic=s((o&&(o.semanticType||o.canonicalMediaType||o.mediaType||o.type))||ctx.semanticType||ctx.canonicalMediaType||args[1]||"movie").toLowerCase();if(semantic==="series")semantic="tv";if(semantic!=="movie"&&semantic!=="tv"&&semantic!=="anime")return null;
 var id=s((o&&(o.tmdbId||o.tmdb_id||o.id))||(typeof first==="string"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];if(!/^[1-9]\d{0,15}$/.test(id))return null;
 var season=Number((o&&o.season)!=null?o.season:(args[2]!=null?args[2]:ctx.season));if(!Number.isInteger(season)||season<0)season=1;
 var episode=Number((o&&o.episode)!=null?o.episode:(args[3]!=null?args[3]:ctx.episode));if(!Number.isInteger(episode)||episode<1)episode=1;
 return{semantic:semantic,type:semantic==="movie"?"movie":"tv",tmdbId:id,season:season,episode:episode,metadata:(o&&(o.tmdbMetadata||o.tmdb_metadata||o.metadata))||(ctx.tmdbMetadata||ctx.metadata)||null}}
function projected(row){if(row&&row.state==="ok"&&row.metadata)row=row.metadata;return row&&typeof row==="object"?row:null}
async function meta(q){var row=projected(q.metadata);if(row)return row;try{var fn=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof fn==="function"){var r=await fn({tmdbId:q.tmdbId,mediaType:q.type,tmdbNamespace:q.type});return projected(r)}}catch(_e){}return null}
function title(md){return s(md&&(md.title||md.name||md.original_title||md.original_name))}
function headers(ref,accept){var h={"User-Agent":c.ua,"Accept":accept||"*/*","Accept-Language":"fr-FR,fr;q=0.9,en-US;q=0.8,en;q=0.7"};if(ref)h.Referer=ref;return h}
async function get(url,ref,accept,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}var r=await g.fetch(url,{method:"GET",redirect:"follow",headers:headers(ref,accept),signal:ctrl&&ctrl.signal});if(!r||!r.ok)return null;var t=await r.text();return{ok:true,status:Number(r.status)||0,url:s(r.url)||url,text:t||""}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
async function postJson(url,payload,ref,timeout){var ctrl=null,tid=null;try{if(typeof AbortController!=="undefined"){ctrl=new AbortController();tid=setTimeout(function(){try{ctrl.abort()}catch(_e){}},timeout||c.timeout)}var h=headers(ref,"application/json,text/plain,*/*");h["Content-Type"]="application/json";h["Origin"]="https://api.moviez.ac";var r=await g.fetch(url,{method:"POST",redirect:"follow",headers:h,body:JSON.stringify(payload),signal:ctrl&&ctrl.signal});if(!r||!r.ok)return null;var t=await r.text();return{ok:true,status:Number(r.status)||0,url:s(r.url)||url,text:t||""}}catch(_e){return null}finally{if(tid)clearTimeout(tid)}}
function idsFrom(html){var out=[],seen={},re=/newsid[=/]+(\d+)/gi,m;while((m=re.exec(html||""))!==null&&out.length<8){if(!seen[m[1]]){seen[m[1]]=1;out.push(m[1])}}return out}
function seasons(rows,n){if(!Array.isArray(rows)||!rows.length)return"";for(var i=0;i<rows.length;i++){var m=/saison\s*(\d+)/i.exec(s(rows[i]&&rows[i].title));if(m&&Number(m[1])===n)return s(rows[i].id)}return""}
function movieRows(d){var out=[],seen={},langs=["default","vff","vfq","vostfr","vo"],players=d&&d.players;if(!players)return out;var mov=players.mov;var u=typeof mov==="string"?s(mov):s(mov&&(mov.default||mov.vf||mov.vff));if(/^https?:\/\//i.test(u)){seen[u]=1;out.push({url:u,lang:"vf",host:"mov"})}
 var list=[["vidzy","vidzy.org"],["premium","fsvid.lol"],["uqload","uqload.vc"]];for(var h=0;h<list.length;h++){var name=list[h][0],v=players[name];if(!v)continue;if(typeof v==="string"){if(/^https?:\/\//i.test(v)&&!seen[v]){seen[v]=1;out.push({url:v,lang:"default",host:name})}continue}for(var l=0;l<langs.length;l++){var x=s(v[langs[l]]);if(/^https?:\/\//i.test(x)&&!seen[x]){seen[x]=1;out.push({url:x,lang:langs[l],host:name})}}}return out.slice(0,8)}
function tvRows(d,ep){var out=[],seen={},langs=["vf","vostfr","vo"],hosts=["mov","premium","uqload","vidzy"];for(var l=0;l<langs.length;l++){var per=d&&d[langs[l]],players=per&&(per[String(ep)]||per[ep]);if(!players)continue;for(var h=0;h<hosts.length;h++){var u=s(players[hosts[h]]);if(/^https?:\/\//i.test(u)&&!seen[u]){seen[u]=1;out.push({url:u,lang:langs[l],host:hosts[h]})}}}return out.slice(0,8)}
function langLabel(v){var x=s(v).toLowerCase();if(x==="vf"||x==="vff"||x==="vfq"||x==="default")return"VF";if(x==="vostfr")return"VOSTFR";return x?x.toUpperCase():"VO"}
async function checkHls(url,ref){var r=await get(url,ref,"application/vnd.apple.mpegurl,application/x-mpegURL,*/*",Math.min(c.timeout,7000));if(!r)return null;if(!/^#EXTM3U/m.test(r.text||""))return null;return{url:r.url||url,text:r.text}}
async function moviez(page,lang,q){var p=await get(page,"https://api.moviez.ac/","text/html,application/xhtml+xml,*/*",c.timeout);if(!p)return null;var m=/window\.P2\s*=\s*(\{[\s\S]*?\})\s*;/i.exec(p.text||"");if(!m)return null;var tok="";try{var obj=JSON.parse(m[1]);tok=s(obj&&obj.t)}catch(_e){}if(!tok)return null;var api=await postJson("https://api.moviez.ac/api/v2/stream",{t:tok},p.url,c.timeout);if(!api)return null;var data=null;try{data=JSON.parse(api.text||"")}catch(_e2){}var hls=s(data&&data.hls);if(!/^https?:\/\//i.test(hls))return null;var ok=await checkHls(hls,p.url);if(!ok)return null;var stream={name:"Frenchstream",title:"Frenchstream",provider:"frenchstream",isDirect:true,quality:"HD",language:langLabel(lang),url:ok.url,headers:{"User-Agent":c.ua,"Referer":p.url,"Origin":"https://api.moviez.ac","Accept":"*/*"}};if(q.type!=="movie"){stream.season=q.season;stream.episode=q.episode}return stream}
function packerUnpack(html){var re=/eval\(function\(p,a,c,k,e,d\)\{[\s\S]*?\}\('((?:\\.|[^'])*)',\s*(\d+),\s*(\d+),\s*'((?:\\.|[^'])*)'\.split\('\|'\)/,m=re.exec(html||"");if(!m)return"";var p=m[1].replace(/\\'/g,"'").replace(/\\\\/g,"\\"),a=parseInt(m[2],10)||36,c=parseInt(m[3],10)||0,k=m[4].split("|");function enc(n){var d="0123456789abcdefghijklmnopqrstuvwxyz",o="";while(true){o=d.charAt(n%a)+o;n=Math.floor(n/a);if(n<=0)break}return o}while(c>0){c--;if(k[c]){try{p=p.replace(new RegExp("\\b"+enc(c)+"\\b","g"),k[c])}catch(_e){}}}return p}
function hlsList(text){var full=s(text).replace(/\\\//g,"/").replace(/&amp;/g,"&"),out=[],seen={},re=/https?:\/\/[^\s"'<>\\]+\.m3u8[^\s"'<>\\]*/gi,m;while((m=re.exec(full))!==null){var u=m[0].replace(/[),;\]]+$/,"");if(seen[u])continue;seen[u]=1;out.push(u)}return out}
async function otherPlayer(row,ref,q){try{if(row.host==="uqload"){var p=await get(row.url,ref,"text/html,*/*",Math.min(c.timeout,7000));if(!p)return null;var xs=hlsList((p.text||"")+"\n"+packerUnpack(p.text));for(var i=0;i<xs.length&&i<3;i++){var ok=await checkHls(xs[i],row.url);if(!ok)continue;var st={name:"Frenchstream",title:"Frenchstream",provider:"frenchstream",isDirect:true,quality:"HD",language:langLabel(row.lang),url:ok.url,headers:{"User-Agent":c.ua,"Referer":row.url,"Accept":"*/*"}};if(q.type!=="movie"){st.season=q.season;st.episode=q.episode}return st}return null}if(row.host==="vidzy"){var p=await get(row.url,ref,"text/html,*/*",c.timeout);if(!p)return null;var m=/\bSRC\s*=\s*"([^"]+)"/.exec(p.text||"");if(!m)return null;var u=m[1].replace(/\\\//g,"/");if(!/^https?:\/\//i.test(u)||/\/troll\//i.test(u))return null;var ok=await checkHls(u,row.url);if(!ok)return null;var st={name:"Frenchstream",title:"Frenchstream",provider:"frenchstream",isDirect:true,quality:"HD",language:langLabel(row.lang),url:ok.url,headers:{"User-Agent":c.ua,"Referer":row.url,"Accept":"*/*"}};if(q.type!=="movie"){st.season=q.season;st.episode=q.episode}return st}}catch(_e){}return null}
async function resolveRows(rows,ref,q){var out=[],seen={};for(var i=0;i<rows.length&&i<6&&out.length<c.maxStreams;i++){var row=rows[i],st=null;if(row.host==="mov")st=await moviez(row.url,row.lang,q);else st=await otherPlayer(row,ref,q);if(st&&!seen[st.url]){seen[st.url]=1;out.push(st)}}return out}
async function searchIds(base,tag){var sr=await get(base+"/index.php?do=xfsearch&xfname=tagz&xf="+encodeURIComponent(tag),base+"/","text/html,*/*",c.timeout);return sr?idsFrom(sr.text):[]}
async function MOV(base,q){var tag="f-"+q.tmdbId,ids=await searchIds(base,tag);for(var i=0;i<ids.length;i++){var api=await get(base+"/engine/ajax/film_api.php?id="+encodeURIComponent(ids[i]),base+"/index.php?newsid="+ids[i],"application/json,text/plain,*/*",c.timeout);if(!api)continue;var d=null;try{d=JSON.parse(api.text||"")}catch(_e){}if(!d||s(d.meta&&d.meta.tagz)!==tag)continue;var rows=movieRows(d);var got=await resolveRows(rows,api.url,q);if(got.length)return got}return[]}
async function TVTAG(base,q,tag){var sr=await get(base+"/engine/ajax/get_seasons.php?serie_tag="+encodeURIComponent(tag)+"&news_id=0",base+"/","application/json,text/plain,*/*",c.timeout);if(!sr)return[];var list=null;try{list=JSON.parse(sr.text||"")}catch(_e){}var sid=seasons(list,q.season);if(!sid)return[];var ep=await get(base+"/data/eps_"+encodeURIComponent(sid)+".txt?v="+Math.floor(Date.now()/30000),base+"/index.php?newsid="+encodeURIComponent(sid),"application/json,text/plain,*/*",c.timeout);if(!ep)return[];var d=null;try{d=JSON.parse(ep.text||"")}catch(_e2){}return d?await resolveRows(tvRows(d,q.episode),ep.url,q):[]}
async function TV(base,q){var direct=await TVTAG(base,q,"s-"+q.tmdbId);if(direct.length)return direct;var md=await meta(q),want=title(md);if(!want)return[];var sr=await get(base+"/?do=search&subaction=search&story="+encodeURIComponent(want),base+"/","text/html,*/*",c.timeout);if(!sr)return[];var ids=idsFrom(sr.text);for(var i=0;i<ids.length;i++){var page=await get(base+"/index.php?newsid="+ids[i],sr.url,"text/html,*/*",c.timeout);if(!page)continue;var tm=/xfname=tagz&xf=(s-\d+)/i.exec(page.text||"");if(!tm)continue;var rows=await TVTAG(base,q,tm[1]);if(rows.length)return rows}return[]}
async function resolve(args){var q=req(args);if(q===null)return null;if(!q||!q.tmdbId)return[];for(var i=0;i<c.bases.length;i++){var base=c.bases[i].replace(/\/+$/,""),x=q.type==="movie"?await MOV(base,q):await TV(base,q);if(x.length)return x}return[]}
try{if(g)g.__niakvioProviderRuntimeResolverV1={provider:"frenchstream",resolve:resolve}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    raw_bases = cfg.get("bases") if isinstance(cfg.get("bases"), list) else [
        cfg.get("base_url") or cfg.get("base") or "https://fs11.site",
        "https://fs16.lol",
        "https://fs27.lol",
    ]
    payload = {
        "bases": [str(v).rstrip("/") for v in raw_bases if str(v).strip()],
        "ua": str(cfg.get("user_agent") or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36"),
        "maxStreams": int(cfg.get("max_streams") or 4),
        "timeout": int(cfg.get("timeout_ms") or 8000),
    }
    wrapper = WRAPPER.replace("CONFIG_PLACEHOLDER", json.dumps(payload, ensure_ascii=False, separators=(",", ":")))
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "marker": MARKER,
            "runtime": payload,
            "movieIdentity": "f-{tmdbId}",
            "tvIdentity": "s-{tmdbId}",
            "playerPriority": ["mov", "vidzy", "premium", "uqload"],
            "terminal": "2xx + EXTM3U",
            "fixtureHardcodes": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
