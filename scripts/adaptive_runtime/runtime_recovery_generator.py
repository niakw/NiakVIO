#!/usr/bin/env python3
"""Internal provider-agnostic generator for the current adaptive V5 repair wrapper.\n\nThis is Brain/Core implementation, not a publishable provider patch revision.\nHistorical V4 wrappers may be stripped as migration input, but this module never\npublishes a V4 marker.\n"""
from __future__ import annotations

import hashlib
import json
from typing import Any

MARKER = "NUVIO_ADAPTIVE_RUNTIME_CORE_V7"


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    cfg = dict(options or {})
    payload = {
        "providerName": str(cfg.get("provider_name") or "Provider"),
        "baseUrl": str(cfg.get("base_url") or "").rstrip("/"),
        "runtimeRevision": "generic-core-v4-current-contract-probe",
        "repairFocus": str(cfg.get("repair_focus") or "generic"),
        "censusStatus": str(cfg.get("census_status") or ""),
        "experimentVariant": max(0, min(int(cfg.get("experiment_variant", 0)), 4)),
        "experimentGeneration": max(1, min(int(cfg.get("experiment_generation", 1)), 5)),
        "newStrategyId": str(cfg.get("new_strategy_id") or ""),
        "experimentFailureClass": str(cfg.get("experiment_failure_class") or ""),
        "negativeMemoryMatches": max(0, int(cfg.get("negative_memory_matches", 0))),
        "aliasSearch": bool(cfg.get("alias_search", False)),
        "runtimeResponseSalvage": bool(cfg.get("runtime_response_salvage", False)),
        # Published base-owned providers embed a monolithic legacy runtime that
        # consumes the worker fetch budget before this adaptive wrapper runs.
        # Skip that legacy layer only for sandbox repair candidates; the native
        # provider body and its metadata stay unchanged.
        "skipLegacyBaseRuntime": ("NIAKVIO_PROVIDER_BASE_RUNTIME_V" in text or "PROVIDER.FRENCHSTREAM.DLE.RUNTIME.V1" in text or "dleFilmApiMediaRows" in text),
        "documentRequestMining": bool(cfg.get("document_request_mining", False)),
        "scriptedRequestMining": bool(cfg.get("scripted_request_mining", False)),
        "dleLiveSearch": bool(cfg.get("dle_live_search", False)),
        "sessionBootstrap": bool(cfg.get("session_bootstrap", False)),
        "endpointOrigins": [str(value).rstrip("/") for value in cfg.get("endpoint_origins", []) if str(value).startswith(("http://", "https://"))][:32],
        # Curated provider terminal *candidates*: only source-owned script
        # discovery, never direct playback authority or terminal override.
        "sourceReaderOrigins": [str(value).rstrip("/") for value in cfg.get("source_reader_origins", [])
                                if str(value).startswith(("http://", "https://"))][:3],
        "maxReaderAttempts": max(1, min(int(cfg.get("max_reader_attempts", 18)), 24)),
        "maxReaderRouteVisits": max(4, min(int(cfg.get("max_reader_route_visits", 12)), 24)),
        "types": [
            value
            for value in cfg.get("types", ["movie", "tv", "anime"])
            if value in {"movie", "tv", "anime"}
        ],
        "searchPaths": [str(value) for value in cfg.get("search_paths", []) if str(value).strip()],
        "directPaths": [str(value) for value in cfg.get("direct_paths", []) if str(value).strip()],
        "transitionPrefixes": [
            str(value) for value in cfg.get("transition_prefixes", [])
            if str(value).startswith("/") and len(str(value)) <= 240
        ][:24],
        "requestRecipes": [
            value for value in cfg.get("request_recipes", [])
            if isinstance(value, dict)
        ][:32],
        "contractProbes": [
            {
                "origin": str(value.get("origin") or "").rstrip("/"),
                "route": str(value.get("route") or ""),
                "role": str(value.get("role") or "other")[:80],
                "requestKeys": [str(key) for key in (value.get("requestKeys") or [])[:24] if str(key) and len(str(key)) <= 48],
                "methodCandidates": [method for method in (value.get("methodCandidates") or [])[:4] if method in {"GET", "POST"}],
                "bodyKindCandidates": [kind for kind in (value.get("bodyKindCandidates") or [])[:4] if kind in {"form", "json"}],
                "proofAuthority": False,
                "executionAuthority": False,
                "executable": False,
                "source": "current-structure-observation",
            }
            for value in cfg.get("contract_probes", [])
            if isinstance(value, dict)
            and value.get("proofAuthority") is False
            and value.get("executionAuthority") is False
            and value.get("executable") is False
            and str(value.get("origin") or "").startswith(("http://", "https://"))
            and str(value.get("route") or "").startswith("/")
            and not str(value.get("route") or "").startswith("//")
        ][:6],
        "maxPages": max(2, min(int(cfg.get("max_pages", 10)), 40)),
        "maxEmbeds": max(2, min(int(cfg.get("max_embeds", 40)), 40)),
        "maxDepth": max(1, min(int(cfg.get("max_depth", 3)), 6)),
        "maxRecipePasses": max(1, min(int(cfg.get("max_recipe_passes", 3)), 6)),
        "timeoutMs": max(2000, min(int(cfg.get("timeout_ms", 12000)), 20000)),
        "callBudgetMs": max(2000, min(int(cfg.get("call_budget_ms", 30000)), 45000)),
        "userAgent": str(cfg.get("user_agent") or "").strip()[:320],
        "blockedHosts": list(dict.fromkeys([str(value).lower().lstrip(".") for value in cfg.get("blocked_hosts", [])] + ["cinextream.cc", "embedbandit.com", "multiembed.mov", "embed.vidrift.net", "stellarconductornexus.com"])),
        "blockedPaths": [str(value).lower() for value in cfg.get("blocked_path_patterns", [])],
    }
    if cfg.get("retain_verified_predecessor_runtime") is True:
        payload["retainVerifiedPredecessor"] = True
    if not payload["baseUrl"]:
        raise ValueError("adaptive_runtime_recovery: base_url required")

    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    marker = f"{MARKER}:{hashlib.sha256(serialized.encode()).hexdigest()[:12]}"
    if marker in text:
        return text

    legacy_index = text.find("/* NUVIO_ADAPTIVE_RUNTIME_RECOVERY_V")
    if legacy_index >= 0:
        call = text.find('})(typeof globalThis!=="undefined"?globalThis:this,', legacy_index)
        end = text.find(");", call) if call >= 0 else -1
        if call < 0 or end < 0:
            raise ValueError("unterminated adaptive runtime recovery wrapper")
        text = (text[:legacy_index] + text[end + 2 :]).rstrip()

    javascript = r'''
/* MARKER_PLACEHOLDER */
;(function(g,c){"use strict";
var K=(g&&g.TMDB_API_KEY)?String(g.TMDB_API_KEY).trim():"";
var J={},C={},U={},P={},W={},BS={},BQ=0,__DL=0;
function s(v){return String(v==null?"":v).replace(/&amp;|&#038;/gi,"&").replace(/\\\//g,"/").trim()}
function n(v){try{return s(v).normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase().replace(/[^a-z0-9]+/g," ").trim()}catch(_){return s(v).toLowerCase()}}
function slug(v){return n(v).replace(/\s+/g,"-")}
function abs(v,b){try{return new URL(s(v),b).toString()}catch(_){return""}}
function origin(v){try{return new URL(v).origin}catch(_){return""}}
function inputUrl(v){try{return typeof v==="string"?v:s(v&&v.url||v)}catch(_){return""}}
function suffix2(h){var p=s(h).toLowerCase().split(".").filter(Boolean);return p.length>=2?p.slice(-2).join("."):p.join(".")}
function alphaStem(h){var p=s(h).toLowerCase().split(".").filter(Boolean);if(p.length>2)p=p.slice(0,-2);return p.join("").replace(/[^a-z]/g,"")}
function commonPrefix(a,b){var n=Math.min(a.length,b.length),i=0;while(i<n&&a[i]===b[i])i++;return i}
function endpointFamily(a,b){try{var ah=new URL(a).hostname.toLowerCase(),bh=new URL(b).hostname.toLowerCase(),as=suffix2(ah),bs=suffix2(bh);if(!as||as!==bs)return false;if(!/^(?:workers\.dev|pages\.dev|vercel\.app|onrender\.com|railway\.app|hf\.space)$/.test(as))return true;var ap=alphaStem(ah),bp=alphaStem(bh);return commonPrefix(ap,bp)>=6||(ap.length>=6&&bp.indexOf(ap)>=0)||(bp.length>=6&&ap.indexOf(bp)>=0)}catch(_){return false}}
function peerUrls(u){var out=[],seen={};try{var src=new URL(u);for(var i=0;i<c.endpointOrigins.length;i++){var o=s(c.endpointOrigins[i]);if(!o||o===src.origin||!endpointFamily(src.origin,o))continue;try{var target=new URL(o);target.pathname=src.pathname;target.search=src.search;target.hash=src.hash;var v=target.toString();if(!seen[v]){seen[v]=1;out.push(v)}}catch(_e){}}}catch(_e){}return out}
function bad(u){try{var x=new URL(u),h=x.hostname.toLowerCase(),p=x.pathname.toLowerCase();if(!/^https?:$/.test(x.protocol))return true;/* One shared URL boundary must protect every fallback, not only typed hosters. URL() canonicalizes numeric/hex IPv4. Block non-public literals and sensitive local suffixes before all media probes. */if(x.username||x.password||h.charAt(0)==="["||/(?:^localhost$|\.localhost$|\.local$|\.internal$|\.invalid$)/i.test(h))return true;var ip=h.match(/^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/);if(ip){var a=+ip[1],b=+ip[2],d=+ip[3];if(a===0||a===10||a===127||a>=224||a===169&&b===254||a===172&&b>=16&&b<=31||a===192&&(b===168||b===0&&d===0||b===0&&d===2)||a===100&&b>=64&&b<=127||a===198&&(b===18||b===19||b===51&&d===100)||a===203&&b===0&&d===113)return true}for(var i=0;i<c.blockedHosts.length;i++)if(h===c.blockedHosts[i]||h.endsWith("."+c.blockedHosts[i]))return true;for(var j=0;j<c.blockedPaths.length;j++)if(p.indexOf(c.blockedPaths[j])>=0)return true;return /(?:google-analytics|googletagmanager|cloudflareinsights|telegram\.org\/img|datatracker\.ietf\.org)/i.test(u)||/\.(?:js|css|woff2?|ttf|png|jpe?g|gif|svg)(?:[?#]|$)/i.test(p)}catch(_){return true}}
function mediaExt(u){var raw=s(u),path=raw;try{path=new URL(raw,c.baseUrl+"/").pathname||""}catch(_e){path=raw.split(/[?#]/,1)[0]}return /\.(?:m3u8?|mpd|mp4|m4v|mov|mkv|webm|ts|m2ts|mpeg|mpg|ogv)$/i.test(path)||/\/manifest\/?$/i.test(path)}
function mediaType(t){return /(?:application\/(?:vnd\.apple\.mpegurl|x-mpegurl|dash\+xml|mp4|x-matroska|ogg)|audio\/(?:mpegurl|x-mpegurl)|video\/)/i.test(s(t))}
function mediaBody(b){var v=s(b);return /^#EXTM3U/i.test(v)||/^<\?xml[\s\S]{0,300}<MPD[\s>]/i.test(v)||/^<MPD[\s>]/i.test(v)}
function mediaDisposition(d){return /filename\*?=(?:UTF-8''|["']?)[^;\r\n]*\.(?:m3u8?|mpd|mp4|m4v|mov|mkv|webm|ts|m2ts|mpeg|mpg|ogv)(?:["';\r\n]|$)/i.test(s(d))}
function binaryProof(bytes){if(!bytes||!bytes.length)return"";if(bytes.length>=8&&String.fromCharCode(bytes[4],bytes[5],bytes[6],bytes[7])==="ftyp")return"mp4-signature";if(bytes.length>=4&&bytes[0]===0x1a&&bytes[1]===0x45&&bytes[2]===0xdf&&bytes[3]===0xa3)return"ebml-signature";if(bytes.length>=4&&bytes[0]===0x4f&&bytes[1]===0x67&&bytes[2]===0x67&&bytes[3]===0x53)return"ogg-signature";var end=Math.min(bytes.length,16384),t="";for(var i=0;i<end;i++)t+=String.fromCharCode(bytes[i]);if(/^\s*#EXTM3U/i.test(t))return"hls-prefix";if(/^\s*(?:<\?xml[\s\S]{0,300})?<MPD[\s>]/i.test(t))return"dash-prefix";return""}
async function prefixBytes(r,a){if(r&&r.body&&typeof r.body.getReader==="function"){var reader=r.body.getReader(),chunks=[],total=0;try{while(total<16384){var row=await reader.read();if(!row||row.done)break;if(row.value&&row.value.length){chunks.push(row.value);total+=row.value.length}}}finally{try{await reader.cancel()}catch(_e){};try{a.abort()}catch(_e){}}var out=new Uint8Array(Math.min(total,16384)),off=0;for(var i=0;i<chunks.length&&off<out.length;i++){var chunk=chunks[i],take=Math.min(chunk.length,out.length-off);out.set(chunk.slice(0,take),off);off+=take}return out}var len=Number(r&&r.headers&&typeof r.headers.get==="function"?r.headers.get("content-length")||0:0);if(!len||len>65536||!r||typeof r.arrayBuffer!=="function")return new Uint8Array(0);var buf=await r.arrayBuffer();try{a.abort()}catch(_e){}return new Uint8Array(buf.slice(0,16384))}
function mediaProof(u,t,b,d){if(bad(u))return"";if(mediaExt(u))return"extension";if(mediaType(t))return"mime";if(mediaDisposition(d))return"disposition";if(mediaBody(b))return"body";return""}
function media(u,t,b,d){return !!mediaProof(u,t,b,d)}
function parseCookies(values){var out={};for(var i=0;i<values.length;i++){var line=s(values[i]),pair=line.split(";",1)[0],p=pair.indexOf("=");if(p>0)out[pair.slice(0,p).trim()]=pair.slice(p+1).trim()}return out}
function saveCookies(u,h){try{var o=origin(u),values=[];if(h&&typeof h.getSetCookie==="function")values=h.getSetCookie()||[];if(!values.length&&h&&typeof h.get==="function"){var one=h.get("set-cookie");if(one)values=[one]}var next=parseCookies(values),cur=J[o]||{};Object.keys(next).forEach(function(k){cur[k]=next[k]});J[o]=cur}catch(_){}}
function cookieHeader(u,ref){/* Referer is not cookie authority for another origin. Keep each session on its own response origin. */var bag=J[origin(u)]||{},parts=[];Object.keys(bag).forEach(function(k){parts.push(k+"="+bag[k])});return parts.join("; ")}
function hdr(ref,target){var h={Referer:ref,"Accept-Language":"fr-FR,fr;q=0.9,en;q=0.5","sec-ch-ua":"\"Chromium\";v=\"145\", \"Not-A.Brand\";v=\"24\"","sec-ch-ua-mobile":"?0","sec-ch-ua-platform":"\"Windows\""};if(c.userAgent)h["User-Agent"]=c.userAgent;try{h.Origin=new URL(ref).origin}catch(_){}var ck=cookieHeader(target||ref,ref);if(ck)h.Cookie=ck;return h}
function challengeKind(body,h){try{if(h&&typeof h.get==="function"&&s(h.get("cf-mitigated")).toLowerCase()==="challenge")return "cloudflare";var clipped=s(body).slice(0,50000);if(/<title[^>]*>[\s\S]{0,200}?(?:just a moment|checking your browser|verify you are human|attention required|security check)/i.test(clipped))return "cloudflare";if(/\bcf-chl-[a-z0-9_-]+\b|\bcf-browser-verification\b|id=["']challenge-form["']|\/cdn-cgi\/challenge-platform\//i.test(clipped))return "cloudflare";return ""}catch(_){return ""}}
async function warmOrigin(u){var o=origin(u);if(!o||W[o])return false;W[o]=1;try{var home=c.baseUrl&&origin(c.baseUrl)===o?c.baseUrl+"/":o+"/",headers=hdr(home,home);headers.Accept="text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8";headers["Upgrade-Insecure-Requests"]="1";headers["Sec-Fetch-Dest"]="document";headers["Sec-Fetch-Mode"]="navigate";headers["Sec-Fetch-Site"]="none";headers["Sec-Fetch-User"]="?1";var r=await g.fetch(home,{redirect:"follow",headers:headers});if(r&&r.ok){var before=cookieHeader(home,home);saveCookies(r.url||home,r.headers);var after=cookieHeader(home,home);if(after)return true}}catch(_){}return false}
function quickCheck(body){var t=s(body);return /__hvtok=1/i.test(t)&&(/(?:Quick check|Checking your browser|hv2=1|location\.pathname\s*\+\s*"\?__hvtok=1")/i.test(t))}
function decodeEscapedUrl(v){return s(v).split(String.fromCharCode(92)+"/").join("/").replace(/&amp;/gi,"&").replace(/\\u0026/gi,"&").replace(/\\u003d/gi,"=")}
function documentRedirect(body,page){try{var source=s(body).slice(0,12000);if(!source||source.length>11999)return "";var next="",meta=source.match(/<meta[^>]+http-equiv=["']?refresh["']?[^>]+content=["'][^"']*?url=([^"']+)["']/i);if(meta)next=decodeEscapedUrl(meta[1]);if(!next){var loc=source.match(/(?:window\.)?location\.(?:replace|assign)\s*\(\s*["']([^"']+)["']\s*\)/i)||source.match(/(?:window\.)?location(?:\.href)?\s*=\s*["']([^"']+)["']/i);if(loc)next=decodeEscapedUrl(loc[1])}if(!next)return "";var u=abs(next,page);if(!u||bad(u)||u===s(page))return "";return u}catch(_){return ""}}
function sha256First32(str){var K=[0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2],H=[0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];function rotr(x,n){return (x>>>n)|(x<<(32-n))}var bytes=[],len=str.length;for(var i=0;i<len;i++)bytes.push(str.charCodeAt(i)&255);var bitLen=len*8;bytes.push(128);while(bytes.length%64!==56)bytes.push(0);bytes.push(0,0,0,0);bytes.push((bitLen>>>24)&255,(bitLen>>>16)&255,(bitLen>>>8)&255,bitLen&255);var W=new Array(64);for(var off=0;off<bytes.length;off+=64){for(var i=0;i<16;i++){var j=off+i*4;W[i]=((bytes[j]<<24)|(bytes[j+1]<<16)|(bytes[j+2]<<8)|bytes[j+3])|0}for(i=16;i<64;i++){var s0=rotr(W[i-15],7)^rotr(W[i-15],18)^(W[i-15]>>>3),s1=rotr(W[i-2],17)^rotr(W[i-2],19)^(W[i-2]>>>10);W[i]=(W[i-16]+s0+W[i-7]+s1)|0}var a=H[0],b=H[1],c=H[2],d=H[3],e=H[4],f=H[5],g=H[6],h=H[7];for(i=0;i<64;i++){var S1=rotr(e,6)^rotr(e,11)^rotr(e,25),ch=(e&f)^(~e&g),t1=(h+S1+ch+K[i]+W[i])|0,S0=rotr(a,2)^rotr(a,13)^rotr(a,22),maj=(a&b)^(a&c)^(b&c),t2=(S0+maj)|0;h=g;g=f;f=e;e=(d+t1)|0;d=c;c=b;b=a;a=(t1+t2)|0}H[0]=(H[0]+a)|0;H[1]=(H[1]+b)|0;H[2]=(H[2]+c)|0;H[3]=(H[3]+d)|0;H[4]=(H[4]+e)|0;H[5]=(H[5]+f)|0;H[6]=(H[6]+g)|0;H[7]=(H[7]+h)|0}return H[0]>>>0}
async function solveQuickCheck(u){try{var o=origin(u);if(!o)return false;var path=new URL(u).pathname||"/",bag=J[o]||(J[o]={});bag.hv="1";bag.hv2="1";var ep=o+path+"?__hvtok=1";function rnd(){return Math.random().toString(36).slice(2)+Math.random().toString(36).slice(2)}for(var round=0;round<3;round++){var h=hdr(ep,ep);h.Accept="application/json,text/plain,*/*";var r=await g.fetch(ep+"&s=1&r=0&z="+rnd(),{redirect:"follow",headers:h});if(!r||!r.ok)return false;saveCookies(r.url||ep,r.headers);var j=null;try{j=await r.json()}catch(_e){return false}if(!j||typeof j!=="object")return false;if(j.stop){await wait(Math.min(3000,Math.max(200,Number(j.wait)||600)));continue}var seed=s(j.seed),bits=Number(j.bits)||0;if(!seed||seed.length>256||bits<=0||bits>24)return false;var target=Math.pow(2,32-bits),max=Math.min(4000000,Math.max(50000,target*6)),n=0;for(n=1;n<=max;n++){if(sha256First32(seed+":"+n)<target)break}if(n>max)return false;var h2=hdr(ep,ep);h2.Accept="*/*";var r2=await g.fetch(ep+"&seed="+encodeURIComponent(seed)+"&n="+n+"&r=0&z="+rnd(),{redirect:"follow",headers:h2});if(!r2||!r2.ok)return false;saveCookies(r2.url||ep,r2.headers);var t=await r2.text();return /^[0-9a-f]{32}/i.test(s(t))}return false}catch(_e){return false}}
function wait(ms){return new Promise(function(resolve){setTimeout(resolve,ms)})}
function opaqueProbeCandidate(u,ref){if(mediaExt(u))return false;try{var x=new URL(u),p=(x.pathname+x.search).toLowerCase();if(/(?:\/|^)(?:api|ajax|sources?|episodes?|servers?|links?|load)(?:[\/?#._-]|$)/i.test(p))return false;if(/(?:embed|player|watch|\/e\/|\/v\/)/i.test(p))return false;var ro=ref?origin(ref):"";return (!!ro&&x.origin!==ro)||/(?:media|video|stream|file|download|token|cdn|hls|manifest)/i.test(p)}catch(_){return false}}
async function probeOpaque(u,ref){var left=__DL?Math.max(0,__DL-Date.now()):c.timeoutMs;if(left<=0)return null;var a=typeof AbortController!=="undefined"?new AbortController():{signal:void 0,abort:function(){}},timer=setTimeout(function(){try{a.abort()}catch(_e){}},Math.min(c.timeoutMs,left));try{var headers=Object.assign({Accept:"application/vnd.apple.mpegurl,application/dash+xml,video/*,application/octet-stream,*/*;q=0.5",Range:"bytes=0-16383"},ref?hdr(ref,u):{}),r=await g.fetch(u,{method:"GET",redirect:"follow",headers:headers,signal:a.signal});if(!r||!r.ok)return null;saveCookies(r.url||u,r.headers);var finalUrl=s(r.url||u),type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",disposition=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-disposition")):"",proof=mediaProof(finalUrl,type,"",disposition);if(proof)return{url:finalUrl,proof:proof};if(/(?:text\/html|application\/(?:json|javascript|xml)|text\/(?:plain|xml|javascript))/i.test(type))return null;var bytes=await prefixBytes(r,a),binary=binaryProof(bytes);if(binary)return{url:finalUrl,proof:binary};if(/application\/(?:octet-stream|binary)/i.test(type)){U[u]=true;U[finalUrl]=true}return null}catch(_){return null}finally{clearTimeout(timer);try{a.abort()}catch(_e){}}}
async function req(u,json,ref,attempt){attempt=attempt||0;var key=(json?"j":"t")+"|"+u+"|"+s(ref);/* A cached anonymous response is not authoritative after a session cookie appears. */if(C[key]&&!cookieHeader(u,ref))return C[key];var left=__DL?Math.max(0,__DL-Date.now()):c.timeoutMs;if(left<=0)return null;var a=new AbortController(),t=setTimeout(function(){a.abort()},Math.min(c.timeoutMs,left)),headers=Object.assign({Accept:json?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,application/vnd.apple.mpegurl,application/dash+xml,video/*,application/octet-stream,*/*"},ref?hdr(ref,u):{});if(!json){try{var same=origin(u)===origin(ref||c.baseUrl);headers["Sec-Fetch-Dest"]="document";headers["Sec-Fetch-Mode"]="navigate";headers["Sec-Fetch-Site"]=same?"same-origin":"cross-site";headers["Sec-Fetch-User"]="?1";headers["Upgrade-Insecure-Requests"]="1"}catch(_){}}var r=null;try{try{r=await g.fetch(u,{redirect:"follow",headers:headers,signal:a.signal})}catch(e){if(headers.Cookie){delete headers.Cookie;r=await g.fetch(u,{redirect:"follow",headers:headers,signal:a.signal})}else throw e}if(!r)return null;saveCookies(r.url||u,r.headers);if(r.status===429&&attempt<1){clearTimeout(t);var ra=Number((r.headers&&typeof r.headers.get==="function"?r.headers.get("retry-after"):"")||0);var raMs=Math.max(1000,Math.min(30000,ra>0?ra*1000:2500));if(__DL&&Date.now()+raMs>=__DL)return null;await wait(raMs+Math.floor(Math.random()*1200));return req(u,json,ref,attempt+1)}if(!r.ok&&r.status===404&&headers["Sec-Fetch-Dest"]==="document"){delete headers["Sec-Fetch-Dest"];delete headers["Sec-Fetch-Mode"];delete headers["Sec-Fetch-Site"];delete headers["Sec-Fetch-User"];delete headers["Upgrade-Insecure-Requests"];clearTimeout(t);var left404=__DL?Math.max(1,__DL-Date.now()):c.timeoutMs;if(left404<=1)return null;t=setTimeout(function(){a.abort()},Math.min(c.timeoutMs,left404));r=await g.fetch(u,{redirect:"follow",headers:headers,signal:a.signal});if(!r)return null;saveCookies(r.url||u,r.headers)}if(!r.ok){var ch=r.headers&&typeof r.headers.get==="function"&&s(r.headers.get("cf-mitigated")).toLowerCase()==="challenge";if((ch||r.status===403||r.status===503)&&attempt<4){clearTimeout(t);if(await warmOrigin(u))return req(u,json,ref,attempt+1)}return null}var finalUrl=s(r.url||u),type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",disposition=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-disposition")):"",contentRange=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-range")):"",body=null,proof=mediaProof(finalUrl,type,"",disposition);if(json){body=await r.json()}else if(proof){body=""}else if((Number(r.status)===206||contentRange)&&!/(?:text\/|application\/(?:json|javascript|xml))/i.test(type)){proof="range";body=""}else if(/application\/(?:octet-stream|binary)/i.test(type)){var bytes=await prefixBytes(r,a),binary=binaryProof(bytes);if(binary){proof=binary;body=""}else{U[u]=true;U[finalUrl]=true;body=""}}else{body=await r.text()}var result={body:body,url:finalUrl,type:type,disposition:disposition,contentRange:contentRange,status:r.status,proof:proof};if(!json){var challenged=challengeKind(body,r.headers);if(challenged){if(attempt<4){clearTimeout(t);if(await warmOrigin(u))return req(u,json,ref,attempt+1)}return null}if(quickCheck(body)){if(attempt<4&&await solveQuickCheck(finalUrl||u)){clearTimeout(t);return req(finalUrl||u,json,ref,attempt+1)}return null}if(body&&body.length<12000){var nav=documentRedirect(body,finalUrl||u);if(nav&&attempt<4){clearTimeout(t);return req(nav,json,finalUrl||u,attempt+1)}}}/* Do not cache session-scoped bodies under the anonymous request key. */if(!cookieHeader(u,ref))C[key]=result;return result}catch(_){return null}finally{clearTimeout(t)}}
function args(a){var q=a[0]&&typeof a[0]==="object"?Object.assign({},a[0]):{tmdbId:a[0],mediaType:a[1],season:a[2],episode:a[3],settings:a[4]||{}};q.tmdbId=s(q.tmdbId||q.id);q.mediaType=s(q.mediaType||q.type||"movie").toLowerCase();return q}
async function meta(q){var title=s(q.title||q.name||q.label),year=Number(q.year)||0,aliases=[];function add(v){v=s(v).replace(/\s*\(\d{4}\)\s*$/,"");if(!v)return;var key=n(v);for(var ai=0;ai<aliases.length;ai++)if(n(aliases[ai])===key)return;aliases.push(v)}add(title);if(q.tmdbId){var k=(q.mediaType==="tv"||q.mediaType==="anime")?"tv":"movie",d=await req("https://api.themoviedb.org/3/"+k+"/"+encodeURIComponent(q.tmdbId)+"?api_key="+K+"&language=fr-FR&append_to_response=alternative_titles,external_ids",true);if(d&&d.body){var b=d.body;title=title||s(b.title||b.name);year=Number(s(b.release_date||b.first_air_date).slice(0,4))||year;add(title);add(b.title);add(b.name);add(b.original_title);add(b.original_name);var alt=b.alternative_titles&&(b.alternative_titles.titles||b.alternative_titles.results)||[];for(var i=0;i<alt.length&&aliases.length<12;i++)add(alt[i]&&(alt[i].title||alt[i].name));var imdb=s(b.external_ids&&b.external_ids.imdb_id);if(imdb&&!q.imdbId)q.imdbId=imdb}}title=s(title).replace(/\s*\(\d{4}\)\s*$/,"");add(title);return{title:title,year:year,aliases:aliases.slice(0,12)}}
function jsLiteral(raw){raw=s(raw);if(raw.length<2)return"";var q=raw[0];if((q!=='"'&&q!=="'")||raw[raw.length-1]!==q)return"";var body=raw.slice(1,-1);return body.replace(/\\u([0-9a-f]{4})/gi,function(_m,h){return String.fromCharCode(parseInt(h,16))}).replace(/\\x([0-9a-f]{2})/gi,function(_m,h){return String.fromCharCode(parseInt(h,16))}).replace(/\\(["'\\\/bfnrt])/g,function(_m,ch){return ch==="b"?"\b":ch==="f"?"\f":ch==="n"?"\n":ch==="r"?"\r":ch==="t"?"\t":ch})}
function jsStaticUnwrap(expr){var value=s(expr).trim();for(var pass=0;pass<3;pass++){if(value[0]!=="("||value[value.length-1]!==")")break;var depth=0,quote="",escaped=false,whole=true;for(var i=0;i<value.length;i++){var ch=value[i];if(escaped){escaped=false;continue}if(quote){if(ch==="\\"){escaped=true;continue}if(ch===quote)quote="";continue}if(ch==="\""||ch==="'"||ch==="\`"){quote=ch;continue}if(ch==="(")depth++;else if(ch===")"){depth--;if(depth===0&&i<value.length-1){whole=false;break}if(depth<0){whole=false;break}}}if(!whole||depth!==0)break;value=value.slice(1,-1).trim()}return value}
function staticExpr(expr,vars){expr=jsStaticUnwrap(expr);if(!expr||expr.length>800)return"";if(c.newStrategyId==="player_response_continuation_v1"){var joined=jsLiteralArrayJoin(expr,vars);if(joined)return joined}var token=/\s*(?:(["'])(?:\\.|(?!\1)[^\\])*\1|[A-Za-z_$][A-Za-z0-9_$]*)\s*/gy,out="",pos=0,count=0;while(pos<expr.length&&count<16){token.lastIndex=pos;var m=token.exec(expr);if(!m||m.index!==pos)return"";var raw=m[0].trim(),value="";if(raw[0]==='"'||raw[0]==="'")value=jsLiteral(raw);else if(Object.prototype.hasOwnProperty.call(vars,raw))value=s(vars[raw]);else return"";out+=value;if(out.length>1600)return"";pos=token.lastIndex;while(pos<expr.length&&/\s/.test(expr[pos]))pos++;if(pos>=expr.length)break;if(expr[pos]!=="+")return"";pos++;count++}return pos>=expr.length?out:""}
function deterministicJsUrls(text,base){var t=s(text),vars={},out=[],seen={};function add(v){v=s(v);if(!v||v.length>1600)return;var u=abs(v,base);if(!u||bad(u)||seen[u])return;if(!/^(?:https?:\/\/|\/)/i.test(v)&&!/(?:embed|player|watch|stream|source|server|playlist|manifest|media|video|\.m3u8|\.mpd|\.mp4)/i.test(v))return;seen[u]=1;out.push(u)}var decl=/(?:^|[;{}>])\s*(?:const|let|var)\s+([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*([^;\n]{1,800})/g;for(var pass=0;pass<4;pass++){decl.lastIndex=0;var changed=false,m;while((m=decl.exec(t))!==null&&Object.keys(vars).length<96){var value=staticExpr(m[2],vars);if(value&&vars[m[1]]!==value){vars[m[1]]=value;changed=true}}if(!changed)break}Object.keys(vars).forEach(function(k){if(/(?:url|src|file|source|stream|hls|dash|media|video|player|embed|endpoint|api|manifest|playlist)/i.test(k))add(vars[k])});var assign=/["']?(?:file|source|sources?|url|src|stream|hls|dash|media|video|playlist|manifest|endpoint|embedUrl|embed_url|contentUrl|content_url|apiUrl|api_url|ajaxUrl|ajax_url)["']?\s*[:=]\s*([^,;\n}]{1,800})/gi,m;while((m=assign.exec(t))!==null)add(staticExpr(m[1],vars));var tick=String.fromCharCode(96),tpl=new RegExp(tick+"([^"+tick+"$]{1,1600})"+tick,"g");while((m=tpl.exec(t))!==null)add(m[1]);var atobRe=/\batob\s*\(\s*(["'])([A-Za-z0-9+/]{8,}={0,2})\1\s*\)/gi;while((m=atobRe.exec(t))!==null){try{if(g&&typeof g.atob==="function")add(g.atob(m[2]))}catch(_e){}}return out}
function unpackPackedPlayer(code){var source=s(code);if(source.indexOf("p,a,c,k,e,d")<0)return source;try{function blocks(input){var out=[],pos=0;while(true){var start=input.indexOf("eval(function(p,a,c,k,e,d)",pos);if(start<0)break;var depth=0,single=false,double=false,escaped=false,i=start;for(;i<input.length;i++){var ch=input[i];if(escaped){escaped=false;continue}if(ch==="\\"){escaped=true;continue}if(!double&&ch==="'")single=!single;else if(!single&&ch==='"')double=!double;if(single||double)continue;if(ch==="(")depth++;else if(ch===")"){depth--;if(depth===0){i++;break}}}if(i>start)out.push(input.slice(start,i));pos=Math.max(i,start+1);if(out.length>=8)break}return out}function decodeString(src,start){var quote=src[start];if(quote!=="'"&&quote!=='"')return null;var out="",escaped=false,i=start+1;for(;i<src.length;i++){var ch=src[i];if(escaped){if(ch==="n")out+="\n";else if(ch==="r")out+="\r";else if(ch==="t")out+="\t";else out+=ch;escaped=false;continue}if(ch==="\\"){escaped=true;continue}if(ch===quote)return{value:out,end:i+1};out+=ch;if(out.length>262144)return null}return null}function ws(src,i){while(i<src.length&&/\s/.test(src[i]))i++;return i}function integer(src,i){i=ws(src,i);var m=src.slice(i).match(/^\d+/);return m?{value:parseInt(m[0],10),end:i+m[0].length}:null}function decodeBlock(block){var call=block.indexOf("}(");if(call<0)return null;var i=ws(block,call+2),payload=decodeString(block,i);if(!payload)return null;i=ws(block,payload.end);if(block[i]!==",")return null;var radixRow=integer(block,i+1);if(!radixRow||radixRow.value<2||radixRow.value>62)return null;var radix=radixRow.value;i=ws(block,radixRow.end);if(block[i]!==",")return null;var countRow=integer(block,i+1);if(!countRow||countRow.value>10000)return null;var count=countRow.value;i=ws(block,countRow.end);if(block[i]!==",")return null;var wordsRow=decodeString(block,ws(block,i+1));if(!wordsRow||!/^\s*\.split\(\s*['"]\|['"]\s*\)/.test(block.slice(wordsRow.end,wordsRow.end+32)))return null;var words=wordsRow.value.split("|").slice(0,10000);function key(value){return(value<radix?"":key(parseInt(value/radix,10)))+((value=value%radix)>35?String.fromCharCode(value+29):value.toString(36))}var dictionary={};while(count-->0)dictionary[key(count)]=words[count]||key(count);return payload.value.replace(/\b\w+\b/g,function(word){return dictionary[word]||word})}var result=source,bs=blocks(source);for(var bi=0;bi<bs.length;bi++){var decoded=decodeBlock(bs[bi]);if(decoded)result=result.replace(bs[bi],decoded)}return result}catch(_e){return source}}
function jsCallArgs(source,open){if(source[open]!=="(")return[];var out=[],start=open+1,round=0,curly=0,square=0,quote="",escaped=false;for(var i=open;i<source.length&&i-open<12000;i++){var ch=source[i];if(escaped){escaped=false;continue}if(quote){if(ch==="\\"){escaped=true;continue}if(ch===quote)quote="";continue}if(ch==="\""||ch==="'"){quote=ch;continue}if(ch==="(")round++;else if(ch===")")round--;else if(ch==="{")curly++;else if(ch==="}")curly--;else if(ch==="[")square++;else if(ch==="]")square--;if(ch===","&&round===1&&curly===0&&square===0){out.push(source.slice(start,i).trim());start=i+1;continue}if(ch===")"&&round===0){out.push(source.slice(start,i).trim());return out.filter(function(v){return!!v})}}return[]}
function jsObjectParts(expr){expr=s(expr).trim();if(expr[0]!=="{"||expr[expr.length-1]!=="}")return{};var raw=expr.slice(1,-1),parts=[],start=0,round=0,curly=0,square=0,quote="",escaped=false;for(var i=0;i<raw.length;i++){var ch=raw[i];if(escaped){escaped=false;continue}if(quote){if(ch==="\\"){escaped=true;continue}if(ch===quote)quote="";continue}if(ch==="\""||ch==="'"){quote=ch;continue}if(ch==="(")round++;else if(ch===")")round--;else if(ch==="{")curly++;else if(ch==="}")curly--;else if(ch==="[")square++;else if(ch==="]")square--;if(ch===","&&round===0&&curly===0&&square===0){parts.push(raw.slice(start,i));start=i+1}}parts.push(raw.slice(start));var out={};for(var p=0;p<parts.length&&p<32;p++){var part=parts[p],colon=-1,qr="",esc=false,r=0,cx=0,sq=0;for(var j=0;j<part.length;j++){var cc=part[j];if(esc){esc=false;continue}if(qr){if(cc==="\\"){esc=true;continue}if(cc===qr)qr="";continue}if(cc==="\""||cc==="'"){qr=cc;continue}if(cc==="(")r++;else if(cc===")")r--;else if(cc==="{")cx++;else if(cc==="}")cx--;else if(cc==="[")sq++;else if(cc==="]")sq--;else if(cc===":"&&r===0&&cx===0&&sq===0){colon=j;break}}if(colon<1)continue;var key=s(part.slice(0,colon)).trim().replace(/^["']|["']$/g,"");if(!/^[A-Za-z_$][A-Za-z0-9_$-]{0,63}$/.test(key))continue;out[key]=part.slice(colon+1).trim()}return out}
function jsStaticDeclarationRows(text){var out=[],re=/(?:^|[;{}>])\s*(?:const|let|var)\s+([^;\n]{1,4000})/g,m,groups=0;while((m=re.exec(text))!==null&&groups++<128&&out.length<256){var raw=m[1],parts=[],start=0,round=0,curly=0,square=0,quote="",escaped=false;for(var i=0;i<raw.length;i++){var ch=raw[i];if(escaped){escaped=false;continue}if(quote){if(ch==="\\"){escaped=true;continue}if(ch===quote)quote="";continue}if(ch==="\""||ch==="'"){quote=ch;continue}if(ch==="(")round++;else if(ch===")")round--;else if(ch==="{")curly++;else if(ch==="}")curly--;else if(ch==="[")square++;else if(ch==="]")square--;if(ch===","&&round===0&&curly===0&&square===0){parts.push(raw.slice(start,i));start=i+1}}parts.push(raw.slice(start));for(var p=0;p<parts.length&&out.length<256;p++){var row=parts[p].match(/^\s*([A-Za-z_$][A-Za-z0-9_$]*)\s*=\s*([\s\S]{1,1000})\s*$/);if(row)out.push([row[1],row[2]])}}return out}
function jsStaticVars(text){var vars={},rows=jsStaticDeclarationRows(text);for(var pass=0;pass<4;pass++){var changed=false;for(var i=0;i<rows.length&&Object.keys(vars).length<128;i++){var v=staticExpr(rows[i][1],vars);if(v&&vars[rows[i][0]]!==v){vars[rows[i][0]]=v;changed=true}}if(!changed)break}return vars}
function jsStaticScalar(expr,vars){expr=s(expr).trim();var e=expr.match(/^encodeURIComponent\s*\(([\s\S]{1,1000})\)$/);if(e)expr=e[1].trim();var v=staticExpr(expr,vars);if(v)return v;if(/^-?\d+(?:\.\d+)?$/.test(expr))return Number(expr);if(expr==="true")return true;if(expr==="false")return false;if(expr==="null")return null;return void 0}
function jsStaticObject(expr,vars){var fields=jsObjectParts(expr),keys=Object.keys(fields);if(!keys.length||keys.length>24)return null;var out={};for(var i=0;i<keys.length;i++){var v=jsStaticScalar(fields[keys[i]],vars);if(v===void 0)return null;out[keys[i]]=v}return out}
function jsStaticUrl(expr,vars,page){var v=jsStaticScalar(expr,vars);if(typeof v!=="string"||!v||v.length>1600)return"";var u=abs(v,page);if(!u||bad(u))return"";try{var a=new URL(u),b=new URL(page);return a.origin===b.origin?a.toString():""}catch(_e){return""}}
function jsStaticConditionalParts(expr){expr=jsStaticUnwrap(expr);if(!expr||expr.length>1000)return null;var quote="",escaped=false,round=0,curly=0,square=0,q=-1,nested=0;for(var i=0;i<expr.length;i++){var ch=expr[i];if(escaped){escaped=false;continue}if(quote){if(ch==="\\"){escaped=true;continue}if(ch===quote)quote="";continue}if(ch==="\""||ch==="'"||ch==="\`"){quote=ch;continue}if(ch==="(")round++;else if(ch===")")round--;else if(ch==="{")curly++;else if(ch==="}")curly--;else if(ch==="[")square++;else if(ch==="]")square--;if(round||curly||square)continue;if(ch==="?"&&expr[i+1]!=="?"&&expr[i+1]!=="."){if(q<0){q=i;nested=0}else nested++;continue}if(ch===":"&&q>=0){if(nested>0){nested--;continue}var condition=expr.slice(0,q).trim(),yes=expr.slice(q+1,i).trim(),no=expr.slice(i+1).trim();return condition&&yes&&no?[condition,yes,no]:null}}return null}
function jsStaticConditionalValues(expr,vars,depth,decls,source){depth=Number(depth||0);if(depth>2)return[];var parts=jsStaticConditionalParts(expr);if(!parts)return[];var out=[],seen={};for(var i=1;i<=2&&out.length<2;i++){var branch=jsStaticUnwrap(parts[i]),value=staticExpr(branch,vars);if(!value&&c.newStrategyId==="player_response_continuation_v1")value=jsStaticLiteralMember(branch,vars,decls,source);if(value&&!seen[value]){seen[value]=1;out.push(value);continue}var nested=jsStaticConditionalValues(branch,vars,depth+1,decls,source);for(var j=0;j<nested.length&&out.length<2;j++)if(nested[j]&&!seen[nested[j]]){seen[nested[j]]=1;out.push(nested[j])}}return out}
/* NIAKVIO_PLAYER_SAFE_DOCUMENT_ATTRIBUTE_BINDING_V1 */
function jsStaticDomUrl(expr,pageHtml,page){if(c.newStrategyId!=="player_response_continuation_v1"||!s(pageHtml))return"";var raw=jsStaticUnwrap(expr);if(!raw||raw.length>256)return"";var m=raw.match(/^document\.(getElementById|querySelector)\s*\(\s*(["'])([A-Za-z0-9_-]{1,64}|#[A-Za-z0-9_-]{1,64})\2\s*\)\s*\.\s*(.+)$/);if(!m)return"";var id=m[1]==="querySelector"?m[3].slice(1):m[3];if(!/^[A-Za-z0-9_-]{1,64}$/.test(id))return"";var tail=s(m[4]).trim(),dm=tail.match(/^dataset\.([A-Za-z][A-Za-z0-9]{0,40})$/),attr="";if(dm)attr="data-"+dm[1].replace(/[A-Z]/g,function(ch){return"-"+ch.toLowerCase()});else{var am=tail.match(/^getAttribute\s*\(\s*(["'])(data-[A-Za-z0-9_-]{1,40})\1\s*\)$/);if(am)attr=am[2]}if(!attr)return"";function attrOf(tag,name){if(!/^[a-z][a-z0-9-]{0,70}$/i.test(name))return"";var m=tag.match(new RegExp("(?:^|\\s)"+name+"\\s*=\\s*([\"'])([\\s\\S]{1,1600}?)\\1","i"));return m?m[2].replace(/&quot;/gi,"\"").replace(/&#39;/gi,"'").replace(/&amp;/gi,"&"):""}var tags=s(pageHtml).slice(0,262144).match(/<[a-z][a-z0-9:-]*\b[^>]{0,2048}>/gi)||[];for(var i=0;i<tags.length&&i<160;i++){if(attrOf(tags[i],"id")!==id)continue;var value=attrOf(tags[i],attr);if(!value||value.length>1600)return"";var resolved=jsStaticUrl(JSON.stringify(value),{},page);if(resolved){brainCausal("continuation_external_dom_binding");return resolved}return""}return""}
function jsStaticUrlCandidates(expr,vars,decls,page,source,pageHtml){var direct=jsStaticUrl(expr,vars,page);if(direct)return[direct];var raw=jsStaticUnwrap(expr),rhs=raw;/* NIAKVIO_DIRECT_LITERAL_MEMBER_START */if(c.newStrategyId==="player_response_continuation_v1"){var directMember=jsStaticLiteralMember(raw,vars,decls,source);if(directMember){var memberTarget=jsStaticUrl(JSON.stringify(directMember),vars,page);if(memberTarget){brainCausal("continuation_external_direct_literal_member_resolved");return[memberTarget]}}}/* NIAKVIO_DIRECT_LITERAL_MEMBER_END */if(/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(raw)){for(var i=0;i<(decls||[]).length;i++)if(decls[i][0]===raw){rhs=decls[i][1];break}/* NIAKVIO_PLAYER_RESPONSE_LITERAL_RHS_START */if(c.newStrategyId==="player_response_continuation_v1"){var member=jsStaticLiteralMember(raw,vars,decls,source);if(!member&&rhs!==raw)member=jsStaticLiteralMember(rhs,vars,decls,source);if(member){var memberUrl=jsStaticUrl(JSON.stringify(member),vars,page);if(memberUrl)return[memberUrl]}var joined=jsLiteralArrayJoin(rhs,vars);if(joined){var resolved=jsStaticUrl(JSON.stringify(joined),vars,page);if(resolved)return[resolved]}}/* NIAKVIO_PLAYER_RESPONSE_LITERAL_RHS_END */}var dom=jsStaticDomUrl(rhs,pageHtml,page);if(dom)return[dom];var values=jsStaticConditionalValues(rhs,vars,0,decls,source),out=[],seen={};for(var j=0;j<values.length&&out.length<2;j++){var u=abs(values[j],page);if(!u||bad(u)||seen[u])continue;try{var a=new URL(u),b=new URL(page);if(a.origin!==b.origin)continue;seen[u]=1;out.push(a.toString())}catch(_e){}}return out}
function jsStaticBody(expr,vars,preferred){expr=s(expr).trim();if(!expr)return{kind:"none",value:""};var m=expr.match(/^JSON\.stringify\s*\(([\s\S]{1,5000})\)$/);if(m){var obj=jsStaticObject(m[1],vars);return obj?{kind:"json",value:obj}:null}m=expr.match(/^(?:new\s+)?URLSearchParams\s*\(([\s\S]{1,5000})\)(?:\.toString\s*\(\s*\))?$/);if(m){var obj=jsStaticObject(m[1],vars);return obj?{kind:"form",value:obj}:null}var obj=jsStaticObject(expr,vars);if(obj)return{kind:preferred==="form"?"form":"json",value:obj};var v=jsStaticScalar(expr,vars);return typeof v==="string"&&v.length<=4096?{kind:"raw",value:v}:null}
function bootstrapPlayerPathIntent(path){return /(?:^|[\/._-])(?:watch|embed|play)(?:[\/?#._-]|$)/i.test(s(path))}
function bootstrapMediaIntent(url,body){try{var parsed=new URL(url),path=(parsed.pathname+parsed.search).toLowerCase();if(/(?:login|logout|auth|account|profile|payment|purchase|checkout|delete|remove|comment|report|vote|subscribe|register|password)/i.test(path))return false;if(/(?:api|ajax|source|stream|player|video|link|server|load|resolve|episode|file|media|manifest|playlist)/i.test(path)||bootstrapPlayerPathIntent(path))return true;var keys=body&&body.value&&typeof body.value==="object"?Object.keys(body.value).join(" ").toLowerCase():"";return /(?:source|stream|player|video|link|server|episode|file|media|manifest|playlist)/i.test(keys)}catch(_e){return false}}
function bootstrapRows(html,page,documentHtml){var source=unpackPackedPlayer(s(html).slice(0,1048576)),vars=jsStaticVars(source),decls=jsStaticDeclarationRows(source),out=[],seen={};function add(urlExpr,method,body){method=s(method||"GET").toUpperCase();if(method!=="GET"&&method!=="POST")return;body=body||{kind:"none",value:""};if(method==="GET"&&body.kind!=="none")return;var urls=jsStaticUrlCandidates(urlExpr,vars,decls,page,source,documentHtml||html);for(var ui=0;ui<urls.length&&out.length<8;ui++){var url=urls[ui];if(!bootstrapMediaIntent(url,body))continue;var fp=method+"|"+url+"|"+body.kind+"|"+JSON.stringify(body.value);if(seen[fp])continue;seen[fp]=1;out.push({url:url,method:method,bodyKind:body.kind,body:body.value})}}var re=/\bfetch\s*\(/gi,m,n=0;while((m=re.exec(source))!==null&&n++<24&&out.length<8){var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var f=args[1]?jsObjectParts(args[1]):{},method=f.method?jsStaticScalar(f.method,vars):"GET",body=f.body?jsStaticBody(f.body,vars,s(f.headers).toLowerCase().indexOf("application/x-www-form-urlencoded")>=0?"form":"json"):{kind:"none",value:""};if(body)add(args[0],method,body)}var ax=/\baxios\s*\.\s*(get|post)\s*\(/gi;n=0;while((m=ax.exec(source))!==null&&n++<16&&out.length<8){var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var method=s(m[1]).toUpperCase(),body=method==="POST"&&args[1]?jsStaticBody(args[1],vars,"json"):{kind:"none",value:""};if(body)add(args[0],method,body)}var member=/\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\.\s*(get|post)\s*\(/gi;n=0;while((m=member.exec(source))!==null&&n++<32&&out.length<8){var owner=s(m[1]),method=s(m[2]).toUpperCase();if(owner.toLowerCase()==="axios")continue;var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var body=method==="POST"&&args[1]?jsStaticBody(args[1],vars,"json"):{kind:"none",value:""};if(body)add(args[0],method,body)}var jq=/\$\s*\.\s*ajax\s*\(/gi;n=0;while((m=jq.exec(source))!==null&&n++<16&&out.length<8){var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var f=jsObjectParts(args[0]),method=jsStaticScalar(f.method||f.type||"'GET'",vars),body=f.data?jsStaticBody(f.data,vars,"form"):{kind:"none",value:""};if(body)add(f.url||f.endpoint||"",method,body)}var xhr=/\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\.\s*open\s*\(/gi,nx=0;while((m=xhr.exec(source))!==null&&nx++<16&&out.length<8){var open=source.indexOf("(",m.index),args=jsCallArgs(source,open);if(args.length<2)continue;var method=jsStaticScalar(args[0],vars),body={kind:"none",value:""},tail=source.slice(open,Math.min(source.length,open+3000)),xhrName=m[1].split("$").join("\\$"),send=new RegExp("\\b"+xhrName+"\\s*\\.\\s*send\\s*\\(").exec(tail);if(send&&s(method).toUpperCase()==="POST"){var sendArgs=jsCallArgs(tail,tail.indexOf("(",send.index));if(sendArgs.length){body=jsStaticBody(sendArgs[0],vars,"raw");if(!body)continue}}add(args[1],method,body)}return out}
async function executeBootstrap(row,page){if(!row||!row.url)return null;var bkT=s(row.method||"GET")+"|"+s(row.url);if(BS[bkT])return null;var bL=Number(c.maxBootstrapRequests)>0?Number(c.maxBootstrapRequests):8;if(BQ>=bL)return null;BS[bkT]=1;BQ++;var a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs),headers=Object.assign({Accept:"application/json,text/plain,text/html,*/*"},hdr(page,row.url)),init={method:row.method,redirect:(c.newStrategyId==="external_player_script_request_bootstrap_v1"||c.newStrategyId==="player_response_continuation_v1")?"manual":"follow",headers:headers,signal:a.signal};if(row.method==="POST"){if(row.bodyKind==="json"){headers["Content-Type"]="application/json";init.body=JSON.stringify(row.body)}else if(row.bodyKind==="form"){headers["Content-Type"]="application/x-www-form-urlencoded";var pairs=[];Object.keys(row.body||{}).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(s(row.body[k]))) });init.body=pairs.join("&")}else if(row.bodyKind==="raw")init.body=s(row.body)}try{var r=await g.fetch(row.url,init);if(!r||!r.ok)return null;saveCookies(r.url||row.url,r.headers);var finalUrl=s(r.url||row.url),type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",disposition=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-disposition")):"",bootProof=mediaProof(finalUrl,type,"",disposition),body=null;if(bootProof==="extension"){if(mediaType(type))bootProof="mime";else if(mediaDisposition(disposition))bootProof="disposition";else bootProof=""}if(bootProof)body="";else if(/application\/(?:[^;]+\+)?json/i.test(type)){try{body=await r.json()}catch(_e){body=await r.text()}}else body=await r.text();return{body:body,url:finalUrl,type:type,disposition:disposition,status:r.status,proof:bootProof,documentBootstrap:true}}catch(_e){return null}finally{clearTimeout(timer);try{a.abort()}catch(_e){}}}
/* NIAKVIO_EXTERNAL_PLAYER_SCRIPT_START */
function externalScriptOwned(u,page){try{var a=new URL(u),b=new URL(page),h=a.hostname.toLowerCase();if(a.origin!==b.origin||!/^https?:$/.test(a.protocol)||a.username||a.password||/(?:^localhost$|\.localhost$|\.local$|\.internal$)/i.test(h)||/^(?:0\.|10\.|127\.|169\.254\.|192\.168\.|172\.(?:1[6-9]|2\d|3[01])\.)/.test(h))return false;for(var i=0;i<c.blockedHosts.length;i++)if(h===c.blockedHosts[i]||h.endsWith("."+c.blockedHosts[i]))return false;for(var j=0;j<c.blockedPaths.length;j++)if(a.pathname.toLowerCase().indexOf(c.blockedPaths[j])>=0)return false;return true}catch(_e){return false}}
/* NIAKVIO_PLAYER_SCRIPT_ROLE_RANK_V1: select at most four source-owned
   external scripts from a bounded DOM scan; do not assume the first four
   <script> tags contain the reader. A script URL only orders a static probe
   and never grants identity, request, media or playback authority. */
/* NIAKVIO_SOURCE_OWNED_INLINE_MODULE_IMPORTS_V1:
   Network response_structure exposes src_attribute AND inline_import;
   runtime bootstrap must consume statically literal module imports too.
   Neither module JS nor its imported code is ever evaluated. */
function staticModuleImportLiterals(code){
 var source=s(code).slice(0,65536),tokens=[],pos=0;
 while(pos<source.length&&tokens.length<8192){
  var ch=source[pos],next=source[pos+1];
  if(/\s/.test(ch)){pos++;continue}
  if(ch==="/"&&next==="/"){var e=source.indexOf("\n",pos+2);pos=e<0?source.length:e+1;continue}
  if(ch==="/"&&next==="*"){var e=source.indexOf("*/",pos+2);pos=e<0?source.length:e+2;continue}
  if(ch==="'"||ch==='"'||ch===String.fromCharCode(96)){
   var quote=ch,value="",safe=ch!==String.fromCharCode(96),closed=false;pos++;
   while(pos<source.length){
    var current=source[pos++];
    if(current===quote){closed=true;break}
    if(current==="\\"){safe=false;pos++;continue}
    value+=current;
   }
   tokens.push({type:closed&&safe?"str":"opaque",value:closed&&safe?value:""});
   continue;
  }
  var previous=tokens[tokens.length-1];
  var regexStart=!previous||previous.value==="="||previous.value==="("||previous.value===":"||
   previous.value===","||previous.value==="["||previous.value==="!"||previous.value===";"||
   previous.value==="{"||previous.value==="return"||previous.value==="throw";
  if(ch==="/"&&regexStart){
   var inClass=false;pos++;
   while(pos<source.length){
    var current=source[pos++];
    if(current==="\\"){pos++;continue}
    if(current==="[")inClass=true;
    else if(current==="]")inClass=false;
    else if(current==="/"&&!inClass)break;
    else if(current==="\n"||current==="\r")break;
   }
   while(pos<source.length&&/[a-z]/i.test(source[pos]))pos++;
   tokens.push({type:"opaque",value:""});
   continue;
  }
  var name=source.slice(pos,pos+128).match(/^[A-Za-z_$][\w$]*/);
  if(name){tokens.push({type:"id",value:name[0]});pos+=name[0].length;continue}
  tokens.push({type:"punct",value:ch});pos++;
 }
 var out=[],seen={};
 function add(value){
  if(typeof value!=="string"||!value||value.length>1024||seen[value])return;
  seen[value]=1;out.push(value);
 }
 for(var i=0;i<tokens.length&&out.length<16;i++){
  if(tokens[i].type!=="id"||tokens[i].value!=="import"||(i&&tokens[i-1].value==="."))continue;
  var next=tokens[i+1];
  if(next&&next.type==="str"){add(next.value);continue}
  if(next&&next.value==="("&&tokens[i+2]&&tokens[i+2].type==="str"&&tokens[i+3]&&tokens[i+3].value===")"){
   add(tokens[i+2].value);continue;
  }
  if(next&&next.value===".")continue;
  for(var j=i+1;j<tokens.length&&j<i+65;j++){
   if(tokens[j].value===";"||tokens[j].value==="import")break;
   if(tokens[j].value==="from"&&tokens[j+1]&&tokens[j+1].type==="str"){add(tokens[j+1].value);break}
  }
 }
 return out;
}
function externalScriptUrls(html,page,diagnostics){
 var source=s(html).slice(0,262144),rows=[],seen={},
  re=/<!--[\s\S]*?(?:-->|$)|<script\b((?:"[^"]*"|'[^']*'|[^'">]){0,8192})>([\s\S]*?)(?:<\/script\b[^>]*>|$)/gi,
  m,scanned=0;
 function add(raw,order,fromImport){
  if(!raw||raw.length>1024)return;
  var u=abs(raw,page);if(!u){if(diagnostics)diagnostics.urlInvalid++;return}
  if(seen[u]){if(diagnostics)diagnostics.duplicates++;return}
  if(!externalScriptOwned(u,page)){if(diagnostics)diagnostics.originRejected++;return}
  var path="";try{path=new URL(u).pathname.toLowerCase()}catch(_e){return}
  if(fromImport&&!(/\.m?js$/i.test(path)||/(?:\/_app\/|\/assets\/|\/chunks\/)/i.test(path)))return;
  seen[u]=1;
  if(diagnostics&&fromImport)diagnostics.inlineImportSeen=(diagnostics.inlineImportSeen||0)+1;
  var score=0;
  if(/(?:^|[\/._-])(?:player|video|stream|source|embed|hls|media|resolver|watch|episode|reader)(?:[\/._-]|$)/.test(path))score+=8;
  if(/(?:^|[\/._-])(?:app|main|bundle|site|frontend)(?:[\/._-]|$)/.test(path))score+=3;
  if(/(?:^|[\/._-])(?:analytics|gtag|recaptcha|ads?|cookie|consent|tracking|monitor|vendor|runtime|polyfill)(?:[\/._-]|$)/.test(path))score-=4;
  rows.push({url:u,score:score,order:order});
 }
 while((m=re.exec(source))!==null&&scanned<96){
  if(m[1]===undefined)continue;
  scanned++;if(diagnostics)diagnostics.tags++;
  var raw=htmlAttr(m[1],"src");
  if(raw&&raw.length<=1024){if(diagnostics)diagnostics.srcSeen++;add(raw,scanned,false);continue}
  if(diagnostics)diagnostics.srcMissing++;
  var imports=staticModuleImportLiterals(m[2]||"");
  for(var j=0;j<imports.length&&j<16;j++)add(imports[j],scanned,true);
 }
 rows.sort(function(a,b){return b.score-a.score||a.order-b.order});
 return rows.slice(0,4).map(function(row){return row.url});
}
async function externalPlayerScriptBootstrap(html,page){
 var diag={tags:0,srcMissing:0,srcSeen:0,urlInvalid:0,duplicates:0,originRejected:0},scripts=externalScriptUrls(html,page,diag),docs=[];for(var dk=0;dk<Math.min(16,diag.tags);dk++)brainCausal("external_script_tags_seen");for(var dk=0;dk<Math.min(16,diag.srcMissing);dk++)brainCausal("external_script_src_missing");for(var dk=0;dk<Math.min(16,diag.srcSeen);dk++)brainCausal("external_script_src_seen");for(var dk=0;dk<Math.min(16,diag.urlInvalid);dk++)brainCausal("external_script_url_invalid");for(var dk=0;dk<Math.min(16,diag.originRejected);dk++)brainCausal("external_script_origin_rejected");for(var dk=0;dk<Math.min(16,diag.duplicates);dk++)brainCausal("external_script_duplicate");
 brainCausal(scripts.length?"external_script_candidates_found":"external_script_candidates_empty");
 for(var i=0;i<scripts.length&&i<4&&docs.length<6;i++){
  brainCausal("external_script_fetch_attempted");
  var u=scripts[i],a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs);
  try{
   var headers=Object.assign({Accept:"text/javascript,application/javascript,*/*;q=0.2"},hdr(page,u));
   var r=await g.fetch(u,{method:"GET",redirect:"manual",headers:headers,signal:a.signal});
   if(!r){brainCausal("external_script_response_missing");continue}
   if(!r.ok){
    var status=Number(r.status||0);
    brainCausal(status>=400&&status<500?"external_script_response_4xx":status>=500&&status<600?"external_script_response_5xx":"external_script_response_other");
    continue;
   }
   if(!externalScriptOwned(s(r.url||u),page)){brainCausal("external_script_redirect_rejected");continue}
   brainCausal("external_script_response_2xx");
   var type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"";
   var length=r.headers&&typeof r.headers.get==="function"?Number(r.headers.get("content-length")||0):0;
   if(type&&!/(?:javascript|ecmascript|text\/plain)/i.test(type)){brainCausal("external_script_type_rejected");continue}
   // Share the existing strictly verified 206-prefix reader with the next
   // causal stage. An overlarge 200 body is NEVER mined unless the server
   // independently honors Range with exact Content-Range and decoded bytes.
   var code="";
   if(length>131072){
    code=await continuationRangedScriptPrefix(u,page,headers,a.signal);
    if(!code){brainCausal("external_script_length_rejected");continue}
    brainCausal("external_script_ranged_prefix_accepted");
   }else{
    code=await r.text();
    if(typeof code!=="string"){brainCausal("external_script_length_rejected");continue}
    if(code.length>131072){
     code=await continuationRangedScriptPrefix(u,page,headers,a.signal);
     if(!code){brainCausal("external_script_length_rejected");continue}
     brainCausal("external_script_ranged_prefix_accepted");
    }
   }
   if(/^\s*<(?:!doctype|html)\b/i.test(code)){brainCausal("external_script_html_rejected");continue}
   brainCausal("external_script_code_accepted");
   var rows=bootstrapRows(code,page);
   if(!rows.length)brainCausal("external_script_static_requests_empty");
   for(var j=0;j<rows.length&&j<4&&docs.length<6;j++){
    brainCausal("external_script_request_candidate");
    if(!externalScriptOwned(rows[j].url,page)){brainCausal("external_script_request_origin_rejected");continue}
    brainCausal("external_script_request_executed");
    var doc=await executeBootstrap(rows[j],page);
    if(doc&&externalScriptOwned(doc.url,page)){brainCausal("external_script_request_response_accepted");docs.push(doc)}
    else brainCausal("external_script_request_response_missing");
   }
  }catch(_e){brainCausal("external_script_fetch_or_parse_error")}
  finally{clearTimeout(timer);try{a.abort()}catch(_e){}}
 }
 return docs
}
/* NIAKVIO_EXTERNAL_PLAYER_SCRIPT_END */
/* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_START */
function jsStaticLiteralMember(expr,vars,decls,source){if(c.newStrategyId!=="player_response_continuation_v1")return"";var raw=jsStaticUnwrap(expr),seen={},count=0;function declaration(name){if(!/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(name))return"";var matches=[],rhs="";for(var i=0;i<decls.length;i++)if(decls[i][0]===name)matches.push(decls[i][1]);if(matches.length!==1)return"";var esc=name.replace(/[.*+?^${}()|[\]\\]/g,"\\$&"),assign=new RegExp("\\b"+esc+"\\s*=","g"),uses=source.match(assign)||[];return uses.length===1?matches[0]:""}for(var depth=0;depth<4;depth++){if(!raw||raw.length>1000||seen[raw])return"";seen[raw]=1;var member=raw.replace(/\[\s*(["'])([A-Za-z_$][A-Za-z0-9_$]*)\1\s*\]/g,".$2").replace(/\s*\.\s*/g,".");if(/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(member)){raw=declaration(member);if(!raw)return"";var scalar=staticExpr(raw,vars);if(scalar&&typeof scalar==="string")return scalar;continue}if(!/^[A-Za-z_$][A-Za-z0-9_$]*(?:\.[A-Za-z_$][A-Za-z0-9_$]*){1,3}$/.test(member))return"";var parts=member.split("."),value=declaration(parts.shift());if(!value)return"";for(var i=0;i<parts.length;i++){if(/^(?:__proto__|prototype|constructor)$/.test(parts[i]))return"";var fields=jsObjectParts(value);if(!Object.prototype.hasOwnProperty.call(fields,parts[i]))return"";value=fields[parts[i]]}var resolved=staticExpr(value,vars);if(resolved&&typeof resolved==="string")return resolved;raw=jsStaticUnwrap(value)}return""}
function jsLiteralArrayJoin(expr,vars){var m=s(expr).trim().match(/^\[\s*([\s\S]{1,600}?)\s*\]\s*\.join\s*\(\s*(["'])([\/_.-]{0,2})\2\s*\)$/);if(!m)return"";var args=jsCallArgs("("+m[1]+")",0),parts=[];if(args.length<2||args.length>8||/^\s*,|,\s*$|,\s*,/.test(m[1]))return"";for(var i=0;i<args.length;i++){var raw=s(args[i]).trim(),value="";if(/^"(?:\\.|[^"\\])*"$/.test(raw)||/^'(?:\\.|[^'\\])*'$/.test(raw))value=jsLiteral(raw);else if(/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(raw)&&Object.prototype.hasOwnProperty.call(vars,raw))value=s(vars[raw]);else return"";parts.push(value)}var joined=parts.join(m[3]);return joined.length<=1600?joined:""}
function brainCausal(k){try{var f=g&&g.__nuvioBrainCausalEvent;if(typeof f==="function")f(k)}catch(_e){}}
function continuationRow404Path(url){try{var u=new URL(url),path=s(u.pathname||"/"),lower=path.toLowerCase(),query=!!u.search;brainCausal(query?"continuation_external_row_404_query_present":"continuation_external_row_404_query_absent");if(/^\/(?:watch|embed|play)\/?$/.test(lower)){brainCausal("continuation_external_row_404_path_player_root_bare");return}var single=path.match(/^\/(?:watch|embed|play)\/+(?:([^/]+))\/?$/i);if(single){var tail=s(single[1]);if(/^\d+$/.test(tail))brainCausal("continuation_external_row_404_path_player_root_single_numeric");else if(/^[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}$/i.test(tail)||/^[A-Za-z0-9_-]{20,}$/.test(tail))brainCausal("continuation_external_row_404_path_player_root_single_idlike");else brainCausal("continuation_external_row_404_path_player_root_single_slug");return}if(/^\/(?:watch|embed|play)\/+.+/i.test(path)){brainCausal("continuation_external_row_404_path_player_root_multi");return}if(/(?:^|\/)(?:watch|embed|play)(?:\/|$)/i.test(path)){brainCausal("continuation_external_row_404_path_player_nested");return}brainCausal("continuation_external_row_404_path_other")}catch(_e){brainCausal("continuation_external_row_404_query_absent");brainCausal("continuation_external_row_404_path_other")}}
async function continuationExecuteBootstrap(row,page){if(!row||!row.url)return null;var a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs),headers=Object.assign({Accept:"application/json,text/plain,text/html,*/*"},hdr(page,row.url)),init={method:row.method,redirect:"manual",headers:headers,signal:a.signal};if(row.method==="POST"){if(row.bodyKind==="json"){headers["Content-Type"]="application/json";init.body=JSON.stringify(row.body)}else if(row.bodyKind==="form"){headers["Content-Type"]="application/x-www-form-urlencoded";var pairs=[];Object.keys(row.body||{}).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(s(row.body[k]))) });init.body=pairs.join("&")}else if(row.bodyKind==="raw")init.body=s(row.body)}brainCausal(row.method==="POST"?"continuation_external_row_method_post":"continuation_external_row_method_get");var bodyKind=s(row.bodyKind||"none").toLowerCase();brainCausal(bodyKind==="json"?"continuation_external_row_body_json":bodyKind==="form"?"continuation_external_row_body_form":bodyKind==="raw"?"continuation_external_row_body_raw":bodyKind==="none"?"continuation_external_row_body_none":"continuation_external_row_body_other");brainCausal(headers.Cookie?"continuation_external_row_cookie_present":"continuation_external_row_cookie_absent");try{var r=await g.fetch(row.url,init);if(!r){brainCausal("continuation_external_row_network_error");return null}var status=Number(r.status||0);if(status>=200&&status<300)brainCausal("continuation_external_row_response_2xx");else if(status>=300&&status<400){brainCausal("continuation_external_row_response_3xx");var location=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("location")):"";if(!location)brainCausal("continuation_external_row_redirect_invalid");else try{var ra=new URL(location,s(r.url||row.url)),rb=new URL(row.url);brainCausal(ra.origin===rb.origin?"continuation_external_row_redirect_same_origin":"continuation_external_row_redirect_cross_origin")}catch(_re){brainCausal("continuation_external_row_redirect_invalid")}}else if(status>=400&&status<500){brainCausal("continuation_external_row_response_4xx");brainCausal(status===401?"continuation_external_row_response_401":status===403?"continuation_external_row_response_403":status===404?"continuation_external_row_response_404":status===405?"continuation_external_row_response_405":status===409?"continuation_external_row_response_409":status===422?"continuation_external_row_response_422":status===429?"continuation_external_row_response_429":"continuation_external_row_response_4xx_other");if(status===404)continuationRow404Path(row.url)}else if(status>=500&&status<600)brainCausal("continuation_external_row_response_5xx");else brainCausal("continuation_external_row_response_other");if(!r.ok)return null;saveCookies(r.url||row.url,r.headers);var finalUrl=s(r.url||row.url),type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",disposition=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-disposition")):"",bootProof=mediaProof(finalUrl,type,"",disposition),body=null;if(bootProof==="extension"){if(mediaType(type))bootProof="mime";else if(mediaDisposition(disposition))bootProof="disposition";else bootProof=""}if(bootProof)body="";else if(/application\/(?:[^;]+\+)?json/i.test(type)){try{body=await r.json()}catch(_je){body=await r.text()}}else body=await r.text();return{body:body,url:finalUrl,type:type,disposition:disposition,status:r.status,proof:bootProof,documentBootstrap:true}}catch(_e){brainCausal("continuation_external_row_network_error");return null}finally{clearTimeout(timer);try{a.abort()}catch(_e){}}}
function continuationIntentRejected(url){try{var path=(new URL(url)).pathname.toLowerCase();if(/(?:login|logout|auth|account|profile|payment|purchase|checkout|delete|remove|comment|report|vote|subscribe|register|password)/i.test(path)){brainCausal("continuation_external_intent_sensitive_rejected");return}if(/(?:^|[\/._-])(?:watch|embed|play)(?:[\/?#._-]|$)/i.test(path)){brainCausal("continuation_external_intent_player_path_rejected");return}brainCausal("continuation_external_intent_other_rejected")}catch(_e){brainCausal("continuation_external_intent_other_rejected")}}
function continuationUrlShape(expr){expr=s(expr).trim();if(!expr)return"other";if(expr[0]==="`")return"template";if(expr.indexOf("?")>=0&&expr.indexOf(":")>expr.indexOf("?"))return"conditional";if(expr.indexOf("+")>=0)return"concat";if(/^[A-Za-z_$][A-Za-z0-9_$]*(?:\s*\.\s*[A-Za-z_$][A-Za-z0-9_$]*)*\s*\(/.test(expr))return"call";if(/^[A-Za-z_$][A-Za-z0-9_$]*\s*(?:\.|\[)/.test(expr))return"member";if(/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(expr))return"identifier";return"other"}
function continuationIdentifierBinding(name,source){if(!/^[A-Za-z_$][A-Za-z0-9_$]*$/.test(name))return;var rows=jsStaticDeclarationRows(source),rhs="";for(var i=0;i<rows.length;i++)if(rows[i][0]===name){rhs=rows[i][1];break}if(rhs){brainCausal("continuation_external_url_identifier_collected_unresolved");brainCausal("continuation_external_url_identifier_rhs_"+continuationUrlShape(rhs));return}var esc=name.replace(/[.*+?^${}()|[\]\\]/g,"\\$&"),loose=new RegExp("\\b(?:const|let|var)\\b[^;\\n]{0,4000}\\b"+esc+"\\s*=");brainCausal(loose.test(source)?"continuation_external_url_identifier_declaration_uncollected":"continuation_external_url_identifier_no_declaration")}
function continuationUrlRejected(urlExpr,vars,page,source){var raw=s(urlExpr).trim(),value=jsStaticScalar(raw,vars);if(typeof value!=="string"||!value){brainCausal("continuation_external_url_value_unresolved");var shape=continuationUrlShape(raw);brainCausal("continuation_external_url_shape_"+shape);if(shape==="identifier")continuationIdentifierBinding(raw,source);return}var u=abs(value,page);if(!u||bad(u)){brainCausal("continuation_external_url_address_rejected");return}try{var a=new URL(u),b=new URL(page);if(a.origin!==b.origin){brainCausal("continuation_external_url_origin_rejected");return}}catch(_e){brainCausal("continuation_external_url_address_rejected");return}brainCausal("continuation_external_url_address_rejected")}
function continuationBootstrapDiagnostics(html,page,documentHtml){var source=unpackPackedPlayer(s(html).slice(0,1048576)),vars=jsStaticVars(source),decls=jsStaticDeclarationRows(source);function inspect(urlExpr,method,body,bodyRequired){brainCausal("continuation_external_call_seen");method=s(method||"GET").toUpperCase();var urls=jsStaticUrlCandidates(urlExpr,vars,decls,page,source,documentHtml||html);if(!urls.length){brainCausal("continuation_external_static_url_rejected");continuationUrlRejected(urlExpr,vars,page,source);return}if(bodyRequired&&!body){brainCausal("continuation_external_body_rejected");return}body=body||{kind:"none",value:""};if(method!=="GET"&&method!=="POST"){brainCausal("continuation_external_body_rejected");return}if(method==="GET"&&body.kind!=="none"){brainCausal("continuation_external_body_rejected");return}for(var ui=0;ui<urls.length;ui++){if(!bootstrapMediaIntent(urls[ui],body)){brainCausal("continuation_external_intent_rejected");continuationIntentRejected(urls[ui]);continue}brainCausal("continuation_external_static_candidate_accepted")}}var m,n=0,re=/\bfetch\s*\(/gi;while((m=re.exec(source))!==null&&n++<24){brainCausal("continuation_external_fetch_call_seen");var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var f=args[1]?jsObjectParts(args[1]):{},method=f.method?jsStaticScalar(f.method,vars):"GET",body=f.body?jsStaticBody(f.body,vars,s(f.headers).toLowerCase().indexOf("application/x-www-form-urlencoded")>=0?"form":"json"):{kind:"none",value:""};inspect(args[0],method,body,!!f.body)}var member=/\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\.\s*(get|post)\s*\(/gi;n=0;while((m=member.exec(source))!==null&&n++<32){brainCausal("continuation_external_member_call_seen");var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var method=s(m[2]).toUpperCase(),hasBody=method==="POST"&&!!args[1],body=hasBody?jsStaticBody(args[1],vars,"json"):{kind:"none",value:""};inspect(args[0],method,body,hasBody)}var jq=/\$\s*\.\s*ajax\s*\(/gi;n=0;while((m=jq.exec(source))!==null&&n++<16){brainCausal("continuation_external_ajax_call_seen");var args=jsCallArgs(source,source.indexOf("(",m.index));if(!args.length)continue;var f=jsObjectParts(args[0]),method=jsStaticScalar(f.method||f.type||"'GET'",vars),hasBody=!!f.data,body=hasBody?jsStaticBody(f.data,vars,"form"):{kind:"none",value:""};inspect(f.url||f.endpoint||"",method,body,hasBody)}var xhr=/\b([A-Za-z_$][A-Za-z0-9_$]*)\s*\.\s*open\s*\(/gi,nx=0;while((m=xhr.exec(source))!==null&&nx++<16){brainCausal("continuation_external_xhr_call_seen");var open=source.indexOf("(",m.index),args=jsCallArgs(source,open);if(args.length<2)continue;var method=jsStaticScalar(args[0],vars),body={kind:"none",value:""},hasBody=false,tail=source.slice(open,Math.min(source.length,open+3000)),xhrName=m[1].split("$").join("\\$"),send=new RegExp("\\b"+xhrName+"\\s*\\.\\s*send\\s*\\(").exec(tail);if(send&&s(method).toUpperCase()==="POST"){var sendArgs=jsCallArgs(tail,tail.indexOf("(",send.index));if(sendArgs.length){hasBody=true;body=jsStaticBody(sendArgs[0],vars,"raw")}}inspect(args[1],method,body,hasBody)}}
/* Large JavaScript bundles remain untrusted. Only a source-owned 206 prefix
   with a bounded Content-Range is eligible for the existing static compiler.
   Never execute the downloaded script or accept an ignored Range request. */
/* Validate actual decoded script prefix bytes against the exact advertised
   byte range.  JS .length is UTF-16 code units, not HTTP bytes.  Stop counting
   at the bounded received range; no remote script is evaluated. */
function continuationUtf8ByteLength(code,limit){var bytes=0;for(var i=0;i<code.length;i++){var cp=code.charCodeAt(i);if(cp<128)bytes++;else if(cp<2048)bytes+=2;else if(cp>=55296&&cp<=56319&&i+1<code.length&&code.charCodeAt(i+1)>=56320&&code.charCodeAt(i+1)<=57343){bytes+=4;i++}else bytes+=3;if(bytes>limit)return -1}return bytes}
async function continuationRangedScriptPrefix(u,page,headers,signal){try{var rangedHeaders=Object.assign({},headers,{Range:"bytes=0-131071"}),r=await g.fetch(u,{method:"GET",redirect:"manual",headers:rangedHeaders,signal:signal});if(!r||Number(r.status)!==206||!externalScriptOwned(s(r.url||u),page))return"";var type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"";if(type&&!/(?:javascript|ecmascript|text\/plain)/i.test(type))return"";var range=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-range")):"",m=range.match(/^bytes\s+0-([0-9]+)\/([0-9]+)$/i);if(!m)return"";var end=Number(m[1]),total=Number(m[2]);if(!Number.isSafeInteger(end)||end<0||end>=131072||!Number.isSafeInteger(total)||total<=131072||total<=end)return"";var len=r.headers&&typeof r.headers.get==="function"?Number(r.headers.get("content-length")||0):0;if(!Number.isSafeInteger(len)||len<0||len>131072||(len>0&&len!==end+1))return"";var code=await r.text();if(typeof code!=="string"||!code||code.length>131072||/^\s*<(?:!doctype|html)\b/i.test(code))return"";if(continuationUtf8ByteLength(code,end+1)!==end+1)return"";return code}catch(_e){return""}}
async function continuationExternalPlayerScriptBootstrap(html,page){var scripts=externalScriptUrls(html,page),docs=[];for(var i=0;i<scripts.length&&i<4&&docs.length<6;i++){brainCausal("continuation_external_script_seen");var u=scripts[i],a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs);try{var headers=Object.assign({Accept:"text/javascript,application/javascript,*/*;q=0.2"},hdr(page,u)),r=await g.fetch(u,{method:"GET",redirect:"manual",headers:headers,signal:a.signal});if(!r||!r.ok||!externalScriptOwned(s(r.url||u),page))continue;brainCausal("continuation_external_fetch_accepted");var type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",length=r.headers&&typeof r.headers.get==="function"?Number(r.headers.get("content-length")||0):0;if(type&&!/(?:javascript|ecmascript|text\/plain)/i.test(type)){brainCausal("continuation_external_type_rejected");continue}var code="";if(length>131072){code=await continuationRangedScriptPrefix(u,page,headers,a.signal);if(!code){brainCausal("continuation_external_length_rejected");continue}}else{code=await r.text();if(typeof code!=="string")continue;if(code.length>131072){code=await continuationRangedScriptPrefix(u,page,headers,a.signal);if(!code){brainCausal("continuation_external_length_rejected");continue}}}if(/^\s*<(?:!doctype|html)\b/i.test(code)){brainCausal("continuation_external_html_rejected");continue}brainCausal("continuation_external_code_accepted");continuationBootstrapDiagnostics(code,page,html);var rows=bootstrapRows(code,page,html);for(var j=0;j<rows.length&&j<6&&docs.length<6;j++){brainCausal("continuation_external_row_extracted");if(!externalScriptOwned(rows[j].url,page)){brainCausal("continuation_external_row_origin_rejected");continue}brainCausal("continuation_external_row_executed");var doc=await continuationExecuteBootstrap(rows[j],page);if(doc&&externalScriptOwned(doc.url,page)){brainCausal("continuation_external_doc_produced");docs.push(doc)}}}catch(_e){}finally{clearTimeout(timer);try{a.abort()}catch(_e){}}}return docs}
function playerResponseContinuationRows(doc){if(!doc||!doc.url||doc.proof)return[];var body=doc.body,source="";if(typeof body==="string")source=body;else if(body&&typeof body==="object"){var candidates=[body.html,body.script,body.nextScript,body.template,body.data&&body.data.html];for(var k=0;k<candidates.length;k++){if(typeof candidates[k]==="string"&&candidates[k].length<=131072){source=candidates[k];break}}}if(!source||source.length>131072)return[];var rows=bootstrapRows(source,doc.url,source),allowed=[];for(var i=0;i<rows.length&&allowed.length<4;i++){brainCausal("continuation_row_extracted");if(externalScriptOwned(rows[i].url,doc.url))allowed.push(rows[i]);else brainCausal("continuation_row_origin_rejected")}return allowed}
async function playerResponseContinuation(docs,page){brainCausal("continuation_invoked");var out=[],seen={},seenUrl={},queue=[],qi=0;for(var di=0;di<docs.length&&queue.length<8;di++){var doc=docs[di];if(!doc||!externalScriptOwned(doc.url,page))continue;brainCausal("continuation_doc_seen");seenUrl[s(doc.url)]=1;queue.push({doc:doc,depth:0})}while(qi<queue.length&&qi<12&&out.length<8){var current=queue[qi++],source=current.doc,rows=playerResponseContinuationRows(source);for(var ri=0;ri<rows.length&&ri<4&&out.length<8;ri++){var row=rows[ri],fp=row.method+"|"+row.url+"|"+row.bodyKind+"|"+JSON.stringify(row.body);if(seen[fp]){brainCausal("continuation_row_duplicate_fingerprint");continue}if(seenUrl[s(row.url)]){brainCausal("continuation_row_duplicate_url");continue}seen[fp]=1;seenUrl[s(row.url)]=1;brainCausal("continuation_row_executed");var next=await executeBootstrap(row,source.url);if(!next||!externalScriptOwned(next.url,source.url))continue;out.push(next);seenUrl[s(next.url)]=1;if(current.depth<1&&queue.length<12)queue.push({doc:next,depth:current.depth+1})}}return out}
/* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_END */
/* NIAKVIO_RESOLVED_PLAYER_SCRIPT_ATTESTATION_V1
   The actual player page is fetched by the bounded source-attested resolve()
   traversal, rather than the old native getStreams request. Its upstream
   Referer may be a previous player host, not the original provider origin.
   Player-specific path intent plus a same-origin static script is sufficient
   to inspect it, but never to confer media or identity proof. */
function resolvedPlayerScriptScope(html,page,ref){
 try{
  if(!ref||!externalScriptOwned(page,page)||!/^https?:\/\//.test(s(ref)))return false;
  var a=new URL(page),r=new URL(ref),base=new URL(c.baseUrl);
  /* Never elevate an arbitrary Referer into provider authority. */
  if(r.origin!==base.origin&&c.endpointOrigins.indexOf(r.origin)<0)return false;
  var p=a.pathname.toLowerCase(),body=s(html).slice(0,131072);
  if(!/(?:^|\/)(?:e|v|embed|watch|player|video|stream)(?:\/|$)/i.test(p)&&
     playerScore(page,ref)<160)return false;
  var assets=externalScriptUrls(body,page);
  return assets.some(function(url){try{
   return /(?:^|[\/._-])(?:player|source|stream|video|hls|media|reader|resolver|embed)(?:[\/._-]|$)/i.test(new URL(url).pathname)
  }catch(_e){return false}})
 }catch(_e){return false}
}
async function documentRequestBootstrap(html,page,q,ref,runtimeResolved){if(!c.scriptedRequestMining)return[];var rows=bootstrapRows(html,page),docs=[],bFam={};for(var i=0;i<rows.length&&docs.length<6;i++){var bRow=rows[i]||{},bKey="";try{var bUrl=new URL(bRow.url);bKey=bUrl.origin+bUrl.pathname}catch(_e){bKey=s(bRow.url)}if((bFam[bKey]||0)>=2)continue;bFam[bKey]=(bFam[bKey]||0)+1;var doc=await executeBootstrap(bRow,page);if(doc)docs.push(doc)}/* NIAKVIO_EXTERNAL_PLAYER_SCRIPT_START */if(c.newStrategyId==="external_player_script_request_bootstrap_v1"&&docs.length<6&&(observedReaderHtmlOwned(page,ref||"",html)||(runtimeResolved===true&&resolvedPlayerScriptScope(html,page,ref)))){var external=await externalPlayerScriptBootstrap(html,page);for(var ei=0;ei<external.length&&docs.length<6;ei++)docs.push(external[ei])}/* NIAKVIO_EXTERNAL_PLAYER_SCRIPT_END *//* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_START */if(c.newStrategyId==="player_response_continuation_v1"){var scripts=await continuationExternalPlayerScriptBootstrap(html,page);var continuation=await playerResponseContinuation(scripts.concat(docs),page);docs=continuation.concat(scripts,docs).slice(0,12)}/* NIAKVIO_PLAYER_RESPONSE_CONTINUATION_END */return docs}
function explicitPlayerPayloadUrls(text,base){var source=s(text).slice(0,524288),out=[],seen={},re=/(?:showVideo|loadVideo|setVideo|playVideo)\s*\(\s*["']([A-Za-z0-9+/_=-]{12,4096})["']\s*(?:,\s*["']?\d{1,4}["']?)?\s*\)/gi,m,scanned=0;function add(v){var u=abs(s(v),base);if(!u||bad(u)||seen[u])return;seen[u]=1;out.push(u)}while((m=re.exec(source))!==null&&scanned++<24){var encoded=s(m[1]).replace(/-/g,"+").replace(/_/g,"/");while(encoded.length%4)encoded+="=";var decoded="";try{if(g&&typeof g.atob==="function")decoded=g.atob(encoded)}catch(_e){continue}if(!decoded||decoded.length>16384)continue;add(decoded.trim());var nested=urlsBasic(decoded,base);for(var i=0;i<nested.length;i++)add(nested[i]);if(out.length>=48)break}return out.slice(0,48)}
function decodedObfuscatedHls(html,pageUrl){var source=s(html).slice(0,1048576);if(!source||!/^https?:\/\//i.test(s(pageUrl)))return"";var hostname="";try{hostname=new URL(pageUrl).hostname||""}catch(_e){return""}var videoUrl="",dynamic=source.match(/\}\)\(["']([A-Za-z0-9+/=_-]{50,})["']\)/);if(dynamic&&source.indexOf("reverse().join")>=0){var encoded=dynamic[1].replace(/-/g,"+").replace(/_/g,"/"),binary="";try{if(g&&typeof g.atob==="function")binary=g.atob(encoded)}catch(_e){}if(binary){var hostHash=0;for(var hi=0;hi<hostname.length;hi++)hostHash=(hostHash+hostname.charCodeAt(hi))&255;var reversed=binary.split("").reverse().join(""),decoded="";for(var di=0;di<reversed.length;di++){var key=(0x3d+di*89+hostHash)&255;decoded+=String.fromCharCode(reversed.charCodeAt(di)^key)}if(/^https?:\/\//i.test(decoded)&&/\.m3u8(?:[?#]|$)/i.test(decoded)&&!/\/troll\//i.test(decoded))videoUrl=decoded}}if(!videoUrl){var legacy=/(?:var|let|const)\s+k=\[([0-9,\s]+)\],b=atob\(s\)[\s\S]*?return\s+\w+\}\)\(["']([A-Za-z0-9+/=_-]+)["']\)/g,match,scanned=0;while((match=legacy.exec(source))!==null&&scanned++<8){var keys=match[1].split(",").map(function(value){return parseInt(value.trim(),10)}).filter(function(value){return Number.isFinite(value)}).slice(0,64);if(!keys.length)continue;var enc=match[2].replace(/-/g,"+").replace(/_/g,"/"),bin="";try{if(g&&typeof g.atob==="function")bin=g.atob(enc)}catch(_e){continue}var dec="";for(var li=0;li<bin.length;li++)dec+=String.fromCharCode(bin.charCodeAt(li)^keys[li%keys.length]);if(/^https?:\/\//i.test(dec)&&/\.m3u8(?:[?#]|$)/i.test(dec)&&!/\/troll\//i.test(dec)){videoUrl=dec;break}}}return videoUrl}
function atobDecodedUrls(html,base){var t=s(html),out=[],seen={},re=/atob\s*\(\s*["']([A-Za-z0-9+/_=-]{24,20000})["']\s*\)/gi,m,count=0;while((m=re.exec(t))!==null&&count++<8){try{var raw=m[1].replace(/-/g,"+").replace(/_/g,"/");while(raw.length%4)raw+="=";var dec=g&&typeof g.atob==="function"?g.atob(raw):"";if(!dec||dec.length>65536)continue;var re2=/(?:src|href|data-src|data-url|data-api)=["']([^"']+)["']|(https?:\/\/[^"'<>\s]+)/gi,u,uc=0;while((u=re2.exec(dec))!==null&&uc++<32){var raw2=decodeEscapedUrl(u[1]||u[2]).replace(/[),;]+$/g,""),u2=abs(raw2,base);if(u2&&!bad(u2)&&!seen[u2]){seen[u2]=1;out.push(u2)}}}catch(_e){}}return out}
function serverUrls(html,base){var t=s(html).slice(0,524288),out=[],seen={};function add(raw){var v=decodeEscapedUrl(raw).replace(/\\\//g,"/").replace(/&amp;/gi,"&");if(!/^https?:\/\//i.test(v))return;var u=abs(v,base);if(!u||bad(u)||seen[u])return;seen[u]=1;out.push(u)}var block=t.match(/\b(?:SRV_MAP|srvMap|serverMap)\s*=\s*\{([\s\S]{0,60000}?)\}\s*[,;]/i);if(block){var re=/["'][^"']{1,80}["']\s*:\s*["']([^"']{1,1500})["']/g,m,count=0;while((m=re.exec(block[1]))!==null&&count++<80)add(m[1])}var attrs=/\bdata-srv-url\s*=\s*["']([^"']{1,1500})["']/gi,am,ac=0;while((am=attrs.exec(t))!==null&&ac++<40)add(am[1]);return out.slice(0,80)}
function urlsBasic(html,base){var out=[],seen={};function add(v){v=decodeEscapedUrl(v);var u=abs(v,base);if(!u||bad(u)||seen[u]||/\/troll\/master\.m3u8(?:[?#]|$)/i.test(u))return;seen[u]=1;out.push(u)}var t=htmlEntityJson(s(html)).split(String.fromCharCode(92)+"/").join("/"),res=[/(?:onclick|onmousedown)\s*=\s*["'][^"']{0,200}?(?:location\.href\s*=|location\.replace\(\s*|window\.open\(\s*)["']([^"']{1,600})["']/gi,/(?:href|src|data-src|data-url|data-api|data-file|data-stream|data-hls|data-m3u8|data-source|data-servers?|data-embed|data-player|data-video|data-link)=["']([^"']+)["']/gi, /["']?(?:file|src|source|sources?|url|metaApi|playerUrl|embedUrl|embed_url|streamUrl|stream_url|videoUrl|video_url|contentUrl|content_url|playlist|endpoint|apiUrl|api_url|ajaxUrl|ajax_url|hls|link|links|embed|embeds|iframe|iframeSrc|fileUrl|file_url)["']?\s*[:=]\s*["']([^"']+)["']/gi,/(?:fetch|axios\.get|\$\.get|\$\.getJSON)\s*\(\s*["']([^"']+)["']/gi,/(https?:\/\/[^"'<>\s]+(?:m3u8?|mpd|mp4|m4v|mov|mkv|webm|ts|m2ts|mpeg|mpg|ogv)(?=[?#"'<>\s]|$)(?:[?#][^"'<>\s]*)?)/gi],m;for(var i=0;i<res.length;i++)while((m=res[i].exec(t))!==null)add(m[1]);var deterministic=deterministicJsUrls(t,base);for(var j=0;j<deterministic.length;j++)add(deterministic[j]);var srv=serverUrls(t,base);for(var sv=0;sv<srv.length;sv++)add(srv[sv]);var decoded=atobDecodedUrls(t,base);for(var ad=0;ad<decoded.length;ad++)add(decoded[ad]);return out}
function urls(html,base){var out=[],seen={};function add(v){var u=abs(v,base);if(!u||bad(u)||seen[u]||/\/troll\/master\.m3u8(?:[?#]|$)/i.test(u))return;seen[u]=1;out.push(u)}var original=s(html),t=unpackPackedPlayer(original);if(t!==original){var packedRe=/https?:\/\/[^"'<>\s]+/gi,pm,packedSeen=0;while((pm=packedRe.exec(t))!==null&&packedSeen++<48){var pv=pm[0].replace(/[),;]+$/g,"");if(mediaExt(pv))add(pv)}}var obfuscated=decodedObfuscatedHls(t,base);if(obfuscated)add(obfuscated);var explicit=explicitPlayerPayloadUrls(t,base);if(explicit.length){for(var j=0;j<explicit.length;j++)add(explicit[j]);var transitionsEarly=transitionUrls(t,base);for(var te=0;te<transitionsEarly.length;te++)add(transitionsEarly[te]);return out}var basic=urlsBasic(t,base);for(var i=0;i<basic.length;i++)add(basic[i]);var transitions=transitionUrls(t,base);for(var ti=0;ti<transitions.length;ti++)add(transitions[ti]);return out}
function contextualSearchUrls(html,base,m,q){var src=s(html).slice(0,262144),re=/<a\b([^>]{1,2048})>([\s\S]{1,2048}?)<\/a\s*>/gi,out=[],seen={},scanned=0,contradicted=false,titles=[s(m&&m.title)].concat(Array.isArray(m&&m.aliases)?m.aliases:[]);while(scanned<400&&out.length<24){var hit=re.exec(src);if(!hit)break;scanned++;var href=hit[1].match(/\bhref\s*=\s*(["'])([^"']{1,1000})\1/i);if(!href)continue;var attrLabels=(hit[1].match(/\b(?:alt|title|aria-label)\s*=\s*["'][^"']{1,300}["']/gi)||[]).map(function(x){return x.replace(/^\w[\w-]*\s*=\s*["']|["']$/g," ")}).join(" ");var label=n(s(hit[2]).replace(/<[^>]{0,256}>/g," ")+" "+attrLabels);if(!label)continue;var u=abs(href[2],base);if(!u||bad(u)||seen[u])continue;var matched=false;for(var i=0;i<titles.length;i++){var term=n(titles[i]);if(term.length>=4&&(" "+label+" ").indexOf(" "+term+" ")>=0){matched=true;break}}var years=label.match(/\b(?:19|20)\d{2}\b/g)||[];if(years.length&&/\/(?:watch|movie|film|series|anime|episode)\//i.test(u)&&(!matched||(m&&m.year&&years.indexOf(String(m.year))<0)))contradicted=true;if(!matched)continue;if(q&&/^(?:tv|anime)$/.test(s(q.mediaType).toLowerCase())){var seasonLabel=label.match(/\b(?:saison|season)\s*0*(\d{1,3})\b/);if(seasonLabel&&Number(seasonLabel[1])!==Math.max(1,Number(q.season)||1))continue}if(m&&m.year&&years.length&&years.indexOf(String(m.year))<0)continue;seen[u]=1;out.push(u)}var filtered=episodeFilter(out,q);filtered.identityContradiction=contradicted;return filtered}
function episodeMarker(raw,q){var lane=s(q&&q.mediaType).toLowerCase(),wantedSeason=Math.max(1,Number(q&&q.season)||1),wantedEpisode=Math.max(1,Number(q&&q.episode)||1);if(lane!=="tv"&&lane!=="anime")return{marked:false,matches:true,strength:0};var value="";try{var parsed=new URL(s(raw),c.baseUrl+"/");value=decodeURIComponent((parsed.pathname||"")+(parsed.search||"")).toLowerCase()}catch(_e){return{marked:false,matches:true,strength:0}}var patterns=[{re:/[?&](?:season|s)=0*(\d{1,3})[^#]{0,120}?[&](?:episode|ep|e)=0*(\d{1,4})(?:[&#]|$)/i,strength:5},{re:/[?&](?:episode|ep|e)=0*(\d{1,4})[^#]{0,120}?[&](?:season|s)=0*(\d{1,3})(?:[&#]|$)/i,strength:5,reversed:true},{re:/(?:^|[-_/])s(?:eason|aison)?[-_ ]*0*(\d{1,3})[-_ /]*(?:e|ep|episode)[-_ ]*0*(\d{1,4})(?:[-_/.]|$)/i,strength:4},{re:/(?:season|saison)[-_ /]*0*(\d{1,3})[^?#]{0,80}?(?:episode|ep)[-_ /]*0*(\d{1,4})(?:[-_/.]|$)/i,strength:4},{re:/(?:^|[-_/])0*(\d{1,3})x0*(\d{1,4})(?:[-_/.]|$)/i,strength:4}];for(var i=0;i<patterns.length;i++){var row=patterns[i],match=value.match(row.re);if(!match)continue;var actualSeason=row.reversed?Number(match[2]):Number(match[1]),actualEpisode=row.reversed?Number(match[1]):Number(match[2]);return{marked:true,matches:actualSeason===wantedSeason&&actualEpisode===wantedEpisode,strength:row.strength}}var ep=value.match(/(?:^|[-_/])(?:episode|ep)[-_ ]*0*(\d{1,4})(?:[-_/.]|$)/i);if(ep)return{marked:true,matches:wantedSeason===1&&Number(ep[1])===wantedEpisode,strength:2};return{marked:false,matches:true,strength:0}}
function episodeFilter(rows,q){var out=[];for(var i=0;i<rows.length;i++){var marker=episodeMarker(rows[i],q);if(marker.marked&&!marker.matches)continue;out.push(rows[i])}return out}
function score(u,m,q){var z=n(u),titles=[s(m&&m.title)].concat(Array.isArray(m&&m.aliases)?m.aliases:[]),best=0;for(var ti=0;ti<titles.length;ti++){var w=n(titles[ti]),v=0;if(!w)continue;if(z.indexOf(w)>=0)v+=80;w.split(" ").filter(function(x){return x.length>2}).forEach(function(x){if(z.indexOf(x)>=0)v+=8});if(v>best)best=v}if(m.year&&z.indexOf(String(m.year))>=0)best+=20;var marker=episodeMarker(u,q);if(marker.marked&&marker.matches)best+=60+marker.strength*10;return best}
function unwrapTerminalUrl(u){var current=s(u);for(var pass=0;pass<3;pass++){var next="";try{var z=new URL(current),host=z.hostname.toLowerCase(),path=z.pathname;if(/(?:^|\.)pixeldrain\.(?:net|dev)$/.test(host)){var pm=path.match(/^\/u\/([A-Za-z0-9_-]{2,160})(?:\/|$)/i);if(pm){next="https://pixeldrain.net/api/file/"+pm[1]}}if(!next){var keys=["link","url","target","dest","destination","redirect","redirect_url"];for(var i=0;i<keys.length;i++){var raw=z.searchParams.get(keys[i]);if(!raw)continue;var candidate=s(raw);for(var d=0;d<2;d++){try{var decoded=decodeURIComponent(candidate);if(decoded===candidate)break;candidate=decoded}catch(_e){break}}if(/^https?:\/\//i.test(candidate)&&!bad(candidate)){next=candidate;break}}}}catch(_e){}if(!next||next===current)break;current=next}return current}
function transitionMatch(u,parent){if(!Array.isArray(c.transitionPrefixes)||!c.transitionPrefixes.length)return false;try{var a=new URL(u),b=new URL(parent);if(a.origin!==b.origin)return false;var value=(a.pathname||"/")+(a.search||"");for(var i=0;i<c.transitionPrefixes.length;i++){var prefix=s(c.transitionPrefixes[i]);if(prefix&&prefix!=="/"&&value.indexOf(prefix)===0)return true}return false}catch(_e){return false}}
function transitionUrls(html,base){if(!Array.isArray(c.transitionPrefixes)||!c.transitionPrefixes.length)return[];var source=s(html).replace(/&quot;|&#34;/gi,'"').replace(/&#39;|&apos;/gi,"'").replace(/&#47;|&#x2f;/gi,"/").replace(/\\\//g,"/"),out=[],seen={};function add(raw,prefix){raw=s(raw).replace(/[),;]+$/g,"");if(!raw)return;if(raw.charAt(0)!=="/"&&prefix.charAt(0)==="/")raw="/"+raw;var u=abs(raw,base);if(!u||seen[u]||!transitionMatch(u,base))return;seen[u]=1;out.push(u)}for(var pi=0;pi<c.transitionPrefixes.length&&out.length<48;pi++){var prefix=s(c.transitionPrefixes[pi]);if(!prefix||prefix==="/")continue;var needles=[prefix];if(prefix.charAt(0)==="/"&&prefix.length>1)needles.push(prefix.slice(1));for(var ni=0;ni<needles.length&&out.length<48;ni++){var needle=needles[ni],pos=0,hits=0;while(pos<source.length&&hits<24&&out.length<48){var at=source.indexOf(needle,pos);if(at<0)break;var end=at+needle.length;while(end<source.length&&end-at<1200&&/[A-Za-z0-9._~!$&'()*+,;=:@%/?#-]/.test(source[end]))end++;add(source.slice(at,end),prefix);pos=Math.max(end,at+needle.length);hits++}}}return out}
function playerScore(u,parent){if(media(u,"",""))return 1000;try{var a=new URL(u),b=new URL(parent),v=0,path=a.pathname+a.search;if(transitionMatch(u,parent))v+=140;var crossPlay=/(?:^|\/)(?:embed|player|video|watch|stream|playlist|movie|movies|film|films|series|episode|episodes|tv|anime|handoff|play|swish|media|token|file|source|sources|cdn|api|e|v)(?:[\/?#._-]|$)/i.test(path)||/(?:^|\.)(?:cdn|media|video|stream|player|embed|hls|token)/i.test(a.hostname);if(a.origin!==b.origin&&crossPlay)v+=80;if(/(?:^|[\/._-])(?:embed|player|video|watch|stream|playlist)(?:[\/?#._-]|$)|\/e\/|\/v\//i.test(path)&&a.pathname!=="/watchlist"&&a.pathname!=="/most-watched")v+=160;if(/(?:\/|^)(?:movie|movies|film|films|series|episode|episodes|tv|anime|shows?)(?:[\/?#._-]|$)/i.test(path))v+=120;if(/(?:\/|^)[^\/?#]*(?:src|source|player|embed)[^\/?#]*\.(?:php|json|html?)(?:[?#]|$)/i.test(path))v+=110;if(/(?:\/|^)(?:api|ajax|sources?|episodes?|servers?|links?|load|play)(?:[\/?#._-]|$)/i.test(path))v+=110;if(/[?&](?:id|vid|tmdb|imdb|key|token)=/i.test(a.search))v+=70;if(/[?&](?:to|next|dest|destination|redirect|redirect_url|target)=/i.test(a.search)){try{for(var qk of ["to","next","dest","destination","redirect","redirect_url","target"]){var qv=a.searchParams.get(qk);if(!qv)continue;var dec=s(qv);for(var qd=0;qd<2;qd++){try{var nx=decodeURIComponent(dec);if(nx===dec)break;dec=nx}catch(_e){break}}if(/^(?:https?:\/\/|\/)/i.test(dec)&&/(?:^|\/)(?:embed|player|video|watch|stream|playlist|movie|movies|film|films|series|episode|episodes|tv|anime|play|handoff|e|v)(?:[\/?#._-]|$)/i.test(dec)){v+=140;break}}}catch(_e){}}for(var key of a.searchParams.keys())if(/^(?:video|videoid|video_id|file|fileid|file_id|embed|embedid|embed_id|player|playerid|player_id|stream|streamid|stream_id|source|sourceid|source_id|playback)$/i.test(key)){v+=140;break}if(/(?:dailymotion|lecteurvideo|sharecloudy|sibnet|vidmoly|vidzy|streamtape|sendvid|vidoza|uqload|voe)/i.test(a.hostname))v+=220;if(a.pathname==="/movies"||a.pathname==="/tv"||a.pathname==="/watchlist"||a.pathname==="/most-watched")v=0;return v}catch(_){return-1}}
function htmlAttr(tag,name){var source=s(tag),key=s(name);if(!/^[A-Za-z][A-Za-z0-9_-]*$/.test(key))return"";var quoted=source.match(new RegExp("\\b"+key+"\\s*=\\s*([\\\"'])([\\s\\S]*?)\\1","i"));if(quoted)return quoted[2].replace(/&quot;/gi,'"').replace(/&#39;/gi,"'").replace(/&amp;/gi,"&");var bare=source.match(new RegExp("\\b"+key+"\\s*=\\s*([^\\s>]+)","i"));return bare?bare[1]:""}
function playerForm(html,pageUrl){var source=s(html).slice(0,524288);if(!source||!/^https?:\/\//i.test(s(pageUrl)))return null;var forms=/<form\b([^>]*)>([\s\S]*?)<\/form\s*>/gi,m,scanned=0;while((m=forms.exec(source))!==null&&scanned++<8){var attrs=m[1]||"";if(htmlAttr(attrs,"id").toUpperCase()!=="F1")continue;var method=htmlAttr(attrs,"method").toUpperCase();if(method&&method!=="POST")continue;var page,target;try{page=new URL(pageUrl);target=new URL(htmlAttr(attrs,"action")||page.toString(),page.toString())}catch(_e){return null}if(!/^https?:$/i.test(target.protocol)||target.origin!==page.origin)return null;var pairs=[],inputs=m[2].match(/<input\b[^>]*>/gi)||[],hasFile=false;for(var i=0;i<inputs.length&&i<32;i++){var type=htmlAttr(inputs[i],"type").toLowerCase();if(type&&type!=="hidden")continue;var name=htmlAttr(inputs[i],"name");if(!/^[A-Za-z0-9_.:-]{1,64}$/.test(name))continue;var value=htmlAttr(inputs[i],"value").slice(0,2048);if(name==="file_code")hasFile=true;pairs.push(encodeURIComponent(name)+"="+encodeURIComponent(value))}if(!hasFile){var code=page.pathname.split("/").filter(Boolean).pop()||"";if(/^[A-Za-z0-9_-]{3,160}$/.test(code))pairs.push("file_code="+encodeURIComponent(code))}if(!pairs.length)return null;target.hash="";return{url:target.toString(),body:pairs.join("&")}}return null}
function documentForms(html,pageUrl){var source=htmlEntityJson(s(html)).slice(0,786432),out=[],seen={};if(!source||!/^https?:\/\//i.test(s(pageUrl)))return out;var forms=/<form\b([^>]*)>([\s\S]*?)<\/form\s*>/gi,m,scanned=0;while((m=forms.exec(source))!==null&&scanned++<20&&out.length<8){var attrs=m[1]||"",method=(htmlAttr(attrs,"method")||"GET").toUpperCase();if(method!=="GET"&&method!=="POST")continue;var page,target;try{page=new URL(pageUrl);target=new URL(htmlAttr(attrs,"action")||page.toString(),page.toString())}catch(_e){continue}if(!/^https?:$/i.test(target.protocol)||target.origin!==page.origin)continue;var pairs=[],signals=0,inputs=m[2].match(/<input\b[^>]*>/gi)||[];for(var i=0;i<inputs.length&&i<40;i++){var type=htmlAttr(inputs[i],"type").toLowerCase();if(type&&type!=="hidden"&&type!=="submit")continue;var name=htmlAttr(inputs[i],"name");if(!/^[A-Za-z0-9_.:-]{1,64}$/.test(name))continue;var value=htmlAttr(inputs[i],"value").slice(0,2048);if(/(?:id|token|hash|key|file|source|stream|episode|server|link|player|movie|series|show|type|tmdb|bd|x)/i.test(name))signals++;if(type!=="submit")pairs.push(encodeURIComponent(name)+"="+encodeURIComponent(value))}var signature=(target.pathname+" "+htmlAttr(attrs,"id")+" "+htmlAttr(attrs,"class")).toLowerCase();if(/(?:api|ajax|source|stream|player|embed|link|server|cache|load|episode|video|\/go(?:[/?#]|$))/i.test(signature))signals+=2;if(signals<2||!pairs.length)continue;target.hash="";var params=pairs.join("&");if(method==="GET")target.search=target.search?target.search+"&"+params:params;var key=target.toString()+"|"+method;if(seen[key])continue;seen[key]=1;out.push({url:target.toString(),body:method==="POST"?params:"",method:method})}return out}
async function postPlayerForm(form,ref){if(!form||!form.url)return null;var method=s(form.method||"POST").toUpperCase();if(method!=="GET"&&method!=="POST")return null;var a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs);try{var headers=Object.assign({Accept:"text/html,application/xhtml+xml,*/*;q=0.8"},hdr(ref,form.url)),init={method:method,headers:headers,redirect:"follow",signal:a.signal};if(method==="POST"){headers["Content-Type"]="application/x-www-form-urlencoded";init.body=form.body||""}var r=await g.fetch(form.url,init);if(!r||!r.ok)return null;saveCookies(r.url||form.url,r.headers);var finalUrl=s(r.url||form.url),type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"",disposition=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-disposition")):"",contentRange=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-range")):"",proof=mediaProof(finalUrl,type,"",disposition),body="";if(proof)body="";else if((Number(r.status)===206||contentRange)&&!/(?:text\/|application\/(?:json|javascript|xml))/i.test(type)){proof="range"}else body=await r.text();if(!proof&&typeof body==="string"&&body.length<12000){var nav=documentRedirect(body,finalUrl);if(nav){var followed=await req(nav,false,ref||finalUrl,0);if(followed)return followed}}return{body:body,url:finalUrl,type:type,disposition:disposition,contentRange:contentRange,status:r.status,proof:proof}}catch(_e){return null}finally{clearTimeout(timer)}}
function playerRouteVariants(raw){var out=[];try{var parsed=new URL(s(raw)),original=parsed.toString(),next=s(parsed.pathname).replace(/^\/(?:embed|e|f|d|file|download)\/([^/?#]+)\/?$/i,"/v/$1");if(!next||next===parsed.pathname)return out;parsed.pathname=next;parsed.hash="";var value=parsed.toString();if(value!==original&&!bad(value))out.push(value)}catch(_e){}return out}
function htmlEntityJson(raw){return s(raw).replace(/&quot;|&#34;/gi,'"').replace(/&#39;|&apos;|&#x27;/gi,"'").replace(/&lt;/gi,"<").replace(/&gt;/gi,">").replace(/&amp;/gi,"&")}
function contractScalar(v){if(typeof v!=="string"&&typeof v!=="number"&&typeof v!=="boolean")return null;var x=s(v);if(!x||x.length>160||/<redacted>/i.test(x))return null;return x}
function contractTargetMatches(raw,probe,page){try{var got=new URL(s(raw),page),origin=s(probe&&probe.origin).replace(/\/$/,""),wanted=new URL(s(probe&&probe.route),origin+"/");return got.origin===wanted.origin&&got.pathname===wanted.pathname}catch(_e){return false}}
function contractFixtureCompatible(params,q){if(!params||typeof params!=="object"||Array.isArray(params))return false;function val(names){for(var i=0;i<names.length;i++){var k=names[i];if(Object.prototype.hasOwnProperty.call(params,k))return s(params[k])}return""}var tmdb=val(["tmdb","tmdbId","tmdb_id"]),want=s(q&&q.tmdbId||q&&q.id);if(tmdb&&want&&tmdb!==want)return false;var type=val(["type","mediaType","media_type"]).toLowerCase(),lane=s(q&&q.mediaType||q&&q.type||"movie").toLowerCase();if(type&&lane){if(lane==="anime"){if(type!=="anime"&&type!=="tv")return false}else if(type!==lane)return false}var year=val(["year"]),wantYear=s(q&&q.year);if(year&&wantYear&&year!==wantYear)return false;var season=val(["season"]),wantSeason=s(q&&q.season);if(season&&wantSeason&&season!==wantSeason)return false;var episode=val(["episode","ep"]),wantEpisode=s(q&&q.episode);if(episode&&wantEpisode&&episode!==wantEpisode)return false;return true}
function collectContractPayloads(value,probe,page,q,out,depth){if(depth>5||!value||typeof value!=="object"||out.length>=12)return;var keys=Object.keys(value).slice(0,80),endpoint="";for(var i=0;i<keys.length;i++){var lk=keys[i].toLowerCase();if(!/^(?:rest|url|endpoint|api|route|resolver)$/.test(lk))continue;var candidate=contractScalar(value[keys[i]]);if(candidate&&contractTargetMatches(candidate,probe,page)){endpoint=candidate;break}}if(endpoint){var containers=["params","body","data","query","payload","request"],params=null;for(var ci=0;ci<containers.length;ci++){var row=value[containers[ci]];if(row&&typeof row==="object"&&!Array.isArray(row)){params=row;break}}if(params){var wanted=Array.isArray(probe.requestKeys)?probe.requestKeys:[],safe={},ok=wanted.length>0;for(var wi=0;wi<wanted.length;wi++){var name=s(wanted[wi]);if(!/^[A-Za-z][A-Za-z0-9_-]{0,47}$/.test(name)||/(?:api[_-]?key|token|auth|signature|secret|password|cookie|session|nonce|hash)/i.test(name)||!Object.prototype.hasOwnProperty.call(params,name)){ok=false;break}var scalar=contractScalar(params[name]);if(scalar==null){ok=false;break}safe[name]=scalar}if(ok&&contractFixtureCompatible(safe,q))out.push({endpoint:endpoint,params:safe})}}for(var j=0;j<keys.length&&out.length<12;j++){var child=value[keys[j]];if(child&&typeof child==="object")collectContractPayloads(child,probe,page,q,out,depth+1)}}
function contractConfigs(html,page,probe,q){var source=s(html).slice(0,786432),out=[],seen={},re=/\bdata-[A-Za-z0-9_-]+\s*=\s*(["'])([\s\S]*?)\1/gi,m,scanned=0;while((m=re.exec(source))!==null&&scanned++<80&&out.length<12){var decoded=htmlEntityJson(m[2]);if(!decoded||decoded[0]!=="{"&&decoded[0]!=="[")continue;try{var parsed=JSON.parse(decoded),rows=[];collectContractPayloads(parsed,probe,page,q,rows,0);for(var i=0;i<rows.length;i++){var fp=rows[i].endpoint+"|"+JSON.stringify(rows[i].params);if(!seen[fp]){seen[fp]=1;out.push(rows[i])}}}catch(_e){}}return out}
async function contractRequest(probe,row,mode,page){if(!probe||!row||!row.endpoint)return null;var originBase=s(probe.origin).replace(/\/$/,""),u=abs(row.endpoint,originBase+"/");if(!u||bad(u)||!contractTargetMatches(u,probe,page))return null;var method=mode==="GET"?"GET":"POST",bodyKind=mode==="POST_JSON"?"json":mode==="POST_FORM"?"form":"none",headers=Object.assign({Accept:"application/json,text/plain,text/html,*/*"},hdr(page,u)),init={method:method,redirect:"follow",headers:headers},params=row.params||{};if(method==="GET"){var target=new URL(u);Object.keys(params).forEach(function(k){target.searchParams.set(k,s(params[k]))});u=target.toString()}else if(bodyKind==="json"){headers["Content-Type"]="application/json";init.body=JSON.stringify(params)}else if(bodyKind==="form"){headers["Content-Type"]="application/x-www-form-urlencoded";var pairs=[];Object.keys(params).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(s(params[k]))) });init.body=pairs.join("&")}else return null;var fp=method+"|"+u+"|"+s(init.body);if(P[fp])return null;P[fp]=1;var a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs);init.signal=a.signal;try{var response=await g.fetch(u,init);if(!response||!response.ok)return null;saveCookies(response.url||u,response.headers);var finalUrl=s(response.url||u),type=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-type")):"",disposition=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-disposition")):"",proof=mediaProof(finalUrl,type,"",disposition),body=null;if(proof)body="";else if(/application\/(?:[^;]+\+)?json/i.test(type)){try{body=await response.json()}catch(_e){body=await response.text()}}else body=await response.text();return{body:body,url:finalUrl,type:type,disposition:disposition,status:response.status,proof:proof,contractProbe:true}}catch(_e){return null}finally{clearTimeout(timer);try{a.abort()}catch(_e){}}}
async function probeCurrentContracts(html,page,q){var probes=Array.isArray(c.contractProbes)?c.contractProbes:[],docs=[];for(var pi=0;pi<probes.length&&docs.length<6;pi++){var probe=probes[pi];if(!probe||probe.executable===true||probe.proofAuthority!==false||probe.executionAuthority!==false)continue;var rows=contractConfigs(html,page,probe,q);for(var ri=0;ri<rows.length&&docs.length<6;ri++){var methods=Array.isArray(probe.methodCandidates)?probe.methodCandidates:[],modes=[];if(methods.indexOf("POST")>=0){var kinds=Array.isArray(probe.bodyKindCandidates)?probe.bodyKindCandidates:[];if(kinds.indexOf("form")>=0)modes.push("POST_FORM");if(kinds.indexOf("json")>=0)modes.push("POST_JSON")}if(methods.indexOf("GET")>=0)modes.push("GET");for(var mi=0;mi<modes.length&&docs.length<6;mi++){var doc=await contractRequest(probe,rows[ri],modes[mi],page);if(doc)docs.push(doc)}}}return docs}
function isMissingPage(u,body){try{var x=new URL(s(u)),path=s(x.pathname).toLowerCase(),search=s(x.search).toLowerCase();if(/(?:^|\/)(?:not-?found|page-?not-?found|page-?introuvable|introuvable|404)(?:\.php|\/|$)/i.test(path))return true;if(/[?&](?:p|page|error|code|status)=404(?:&|$)/i.test(search))return true}catch(_e){}var source=s(body).slice(0,262144),title=(source.match(/<title[^>]*>([\s\S]{0,200}?)<\/title>/i)||[])[1]||"";return /(?:^|\W)(?:404(?:\W|$)|page\s+not\s+found|not\s+found|page\s+introuvable|introuvable|aucun\s+r[eé]sultat|no\s+results?)/i.test(title)}
function followable(u,parent){if(bad(u))return false;if(media(u,"",""))return true;try{var a=new URL(u),b=new URL(parent),host=a.hostname.toLowerCase(),path=(a.pathname+a.search).toLowerCase();if(/(?:^|\.)(?:t\.me|telegram\.me|telegram\.org|facebook\.com|fb\.com|instagram\.com|twitter\.com|x\.com|youtube\.com|youtu\.be|whatsapp\.com|whatsapp\.net|pinterest\.com|reddit\.com|linkedin\.com|tumblr\.com|vk\.com|discord\.com|discord\.gg|play\.google\.com|apps\.apple\.com|itunes\.apple\.com|github\.com|githubusercontent\.com|gitlab\.com|bitbucket\.org|cinextream\.cc|embedbandit\.com|multiembed\.mov|embed\.vidrift\.net|stellarconductornexus\.com|googleapis\.com|gstatic\.com|google-analytics\.com|googletagmanager\.com|cloudflareinsights\.com|jsdelivr\.net|unpkg\.com|cdnjs\.cloudflare\.com|bootstrapcdn\.com|jquery\.com|w3\.org|schema\.org|creativecommons\.org|gnu\.org|mozilla\.org|wikipedia\.org|wordpress\.org)$/i.test(host))return false;if(a.origin!==b.origin&&/(?:^|\/)(?:send|sharer|share|intent|download|redirect|out|signup|register|login|signin|sign-in|logout|privacy|terms|dmca|contact|about|help|docs?|licen[cs]e|cookies?|legal|pricing)(?:[/?#._-]|$)/i.test(path))return false;if(/\/(?:feed|comments?\/feed|wp-json\/oembed|assets?|static|images?|icons?|fonts?)(?:[/?#.-]|$)/i.test(path))return false;if(/\.(?:css|js|jpe?g|png|gif|webp|svg|avif|ico|woff2?|ttf)(?:[?#]|$)/i.test(path))return false;var rootOnly=(a.pathname==="/"||a.pathname==="")&&!a.search&&!a.hash;if(rootOnly&&a.origin!==b.origin)return false;return playerScore(u,parent)>=80}catch(_){return false}}
/* Named source-owned reader budget must not be consumed by unrelated
   anchors merely because their URL contains /video/ or /watch/. A reader
   can advertise documentation/ad links as well as a genuinely nested player.
   Follow only structural player/video attributes and explicitly declared
   playback links. This is a traversal priority, never an identity/media
   proof, and the general provider resolver is deliberately unchanged. */
function namedReaderEvidenceUrls(body,page){
 var source=s(body).slice(0,262144),out=[],seen={};
 function add(value){
  var u=abs(s(value),page);if(!u||bad(u)||seen[u])return;
  seen[u]=1;out.push(u);
 }
 var tags=/<(?:iframe|video|source|embed)\b[^>]{0,2048}>/gi,tag,m,scanned=0;
 while((m=tags.exec(source))!==null&&scanned++<72){
  tag=m[0];add(htmlAttr(tag,"src"));add(htmlAttr(tag,"data-src"));
  add(htmlAttr(tag,"data-url"));add(htmlAttr(tag,"data-file"));
 }
 /* A deliberate player/server link, rather than an arbitrary article or
    external documentation anchor, may transition into a player iframe. */
 var anchors=/<a\b[^>]{0,2048}>/gi,anchor,checked=0;
 while((m=anchors.exec(source))!==null&&checked++<100){
  anchor=m[0];
  var role=[htmlAttr(anchor,"class"),htmlAttr(anchor,"id"),
    htmlAttr(anchor,"role"),htmlAttr(anchor,"data-player"),
    htmlAttr(anchor,"data-server")].join(" ");
  if(/(?:player|stream|server|source|embed|lecteur|play-button)/i.test(role))
   add(htmlAttr(anchor,"href")||htmlAttr(anchor,"data-href"));
  /* Inline server-menu handlers such as onclick="go('https://host/embed/...')"
     expose deliberate player alternatives. Only player/embed/stream/watch
     routes qualify; arbitrary inline URLs stay ignored. */
  var handler=htmlAttr(anchor,"onclick");
  if(handler&&out.length<64){
   var handlerUrl=/\bhttps?:\/\/[^"'()<>\s]{6,1200}/gi,hu,handlerCount=0;
   while((hu=handlerUrl.exec(handler))!==null&&handlerCount++<4){
    var candidate=s(hu[0]).replace(/[),;]+$/g,"");
    if(/(?:\/(?:embed|player|stream|watch|playlist|e|v)\/|\/(?:embed|player|stream|watch)(?:[?#/]|$))/i.test(candidate))add(candidate);
   }
  }
 }
 /* Literal player-API URLs and direct media remain provisional candidates.
    HTTP and segment bytes are still checked by terminal verification. */
 var scripted=/(?:\b(?:file|source|stream|videoUrl|video_url|playUrl|iframeUrl|embedUrl)\s*[:=]\s*)(["'])(https?:\/\/[^"'<>\s]{6,1200})\1/gi;
 while((m=scripted.exec(source))!==null&&out.length<64)add(m[2]);
 var redirects=/(?:\b(?:window\.)?location(?:\.href)?\s*=\s*)(["'])(https?:\/\/[^"'<>\s]{6,1200})\1/gi;
 while((m=redirects.exec(source))!==null&&out.length<64)add(m[2]);
 var srv=serverUrls(source,page);
 for(var si=0;si<srv.length&&si<64;si++)add(srv[si]);
 var all=urls(source,page).concat(normalizedPlayers(source,page)),ignored=0;
 for(var i=0;i<all.length&&i<200;i++){
  if(mediaExt(all[i]))add(all[i]);
  else if(!seen[all[i]])ignored++;
 }
 /* A single bounded causal event per document, no URL or host persisted.
    "Unowned" means no page-level player declaration, not host OFF. */
 if(ignored>0)brainCausal("source_owned_named_reader_unowned_links_ignored");
 return out.slice(0,64);
}
function unique(rows){var out=[],seen={};for(var i=0;i<rows.length;i++){var row=rows[i],u=s(row&&row.url);if(!u)continue;if(seen[u]!=null){if(row&&row.direct===true)out[seen[u]].direct=true;continue}seen[u]=out.length;out.push(row)}return out}
/* NIAKVIO_TYPED_HOST_PLAYER_LEGO_V1
   Static Video.js player.src() contracts only. An advertised type is a probe
   hint, never a playable/direct claim. No remote JavaScript is evaluated. */
function typedHosterSources(html,page,q){
 var source=s(html).slice(0,262144),scripts=[],scriptRe=/<script\b[^>]{0,2048}>([\s\S]{0,65536}?)<\/script\b[^>]*>/gi,match,count=0;
 while((match=scriptRe.exec(source))!==null&&count++<24)scripts.push(match[1]);
 if(!scripts.length&&source.indexOf("<")<0)scripts.push(source.slice(0,65536));
 var out=[],seen={};
 function codeMask(code){
  var chars=code.split(""),quote="",escaped=false,line=false,block=false;
  for(var i=0;i<chars.length;i++){
   var ch=code[i],next=code[i+1];
   if(line){chars[i]=" ";if(ch==="\n"||ch==="\r")line=false;continue}
   if(block){chars[i]=" ";if(ch==="*"&&next==="/"){chars[i+1]=" ";i++;block=false}continue}
   if(quote){chars[i]=" ";if(escaped)escaped=false;else if(ch==="\\")escaped=true;else if(ch===quote)quote="";continue}
   if(ch==="/"&&next==="/"){chars[i]=" ";chars[++i]=" ";line=true;continue}
   if(ch==="/"&&next==="*"){chars[i]=" ";chars[++i]=" ";block=true;continue}
   if(ch==='"'||ch==="'"||ch==="\`"){quote=ch;chars[i]=" "}
  }
  return chars.join("");
 }
 for(var si=0;si<scripts.length&&out.length<6;si++){
  var code=scripts[si],mask=codeMask(code),calls=/\b[A-Za-z_$][A-Za-z0-9_$]*\s*\.\s*src\s*\(/g,m,scanned=0;
  while((m=calls.exec(mask))!==null&&scanned++<16&&out.length<6){
   var open=m.index+m[0].lastIndexOf("("),args=jsCallArgs(code,open);
   if(args.length!==1)continue;
   var arg=s(args[0]),objects=[];
   if(arg[0]==="{"&&arg[arg.length-1]==="}")objects=[arg];
   else if(arg[0]==="["&&arg[arg.length-1]==="]"){
    var objRe=/\{[^{}]{1,640}\}/g,hit;
    while((hit=objRe.exec(arg))!==null&&objects.length<12)objects.push(hit[0]);
   }
   for(var oi=0;oi<objects.length&&out.length<6;oi++){
    var row=objects[oi],
     srcMatch=row.match(/(?:^|[,{\s])(?:["']?src["']?)\s*:\s*(["'])([^"'<>]{1,1600})\1/i),
     typeMatch=row.match(/(?:^|[,{\s])(?:["']?type["']?)\s*:\s*(["'])([^"'<>]{1,100})\1/i);
    if(!srcMatch||!typeMatch||!(/^(?:video\/(?:mp4|webm|ogg)|application\/(?:vnd\.apple\.mpegurl|x-mpegurl|dash\+xml))$/i.test(s(typeMatch[2]))))continue;
    var u=abs(srcMatch[2],page);if(!u||bad(u)||seen[u]||!externalScriptOwned(u,u))continue;/* Never fetch literal IPv6 private/link-local targets through a media hint. */try{if(new URL(u).hostname.charAt(0)==="[")continue}catch(_e){continue}
    var marker=episodeMarker(u,q);if(marker.marked&&!marker.matches)continue;
    seen[u]=1;out.push(u);
   }
  }
 }
 return out;
}
function normalizedPlayers(body,page){var out=[],seen={};function add(u){u=abs(u,page);if(!u||bad(u)||seen[u])return;seen[u]=1;out.push(u)}var h="";try{h=new URL(page).hostname.toLowerCase()}catch(_){}if(/(?:^|\.)dailymotion\.com$/.test(h)){var t=s(body),res=[/(?:videoId|video_id|video)\s*["']?\s*[:=]\s*["']([a-zA-Z0-9]+)["']/g,/\/video\/([a-zA-Z0-9]+)/g],m;for(var i=0;i<res.length;i++)while((m=res[i].exec(t))!==null)add("https://www.dailymotion.com/embed/video/"+m[1])}return out}
/* NIAKVIO_SOURCE_OWNED_READER_PLAY_API_V1
   Some named readers keep only a short-lived token and a server list in the
   document, then mint a media URL from their own same-origin play endpoint.
   Read that declared contract statically, call the same-origin endpoint for a
   bounded set of named servers, and keep every result provisional until the
   ordinary manifest/segment byte proof accepts it. No remote JS runs. */
function readerPlaySpace(ch){var code=ch.charCodeAt(0);return code===32||code===9||code===10||code===13}
function readerPlayConfig(source){
 if(source.indexOf("api.php?a=play&ref=")<0||source.indexOf("encodeURIComponent(Q.t)")<0)return null;
 var at=-1,search=0;
 while(search<source.length){
  var p=source.indexOf("Q",search);if(p<0)break;search=p+1;
  if(p>0&&/[A-Za-z0-9_$]/.test(source.charAt(p-1)))continue;
  var k=p+1;while(k<source.length&&readerPlaySpace(source.charAt(k)))k++;
  if(source.charAt(k)!=="=")continue;
  k++;while(k<source.length&&readerPlaySpace(source.charAt(k)))k++;
  if(source.charAt(k)==="{"){at=k;break}
 }
 if(at<0)return null;
 var depth=0,inString=false,escaped=false,end=-1;
 for(var i=at;i<source.length&&i<at+300000;i++){
  var code=source.charCodeAt(i);
  if(inString){
   if(escaped)escaped=false;
   else if(code===92)escaped=true;
   else if(code===34)inString=false;
   continue;
  }
  if(code===34)inString=true;
  else if(code===123)depth++;
  else if(code===125){depth--;if(depth===0){end=i;break}}
 }
 if(end<0)return null;
 var parsed=null;try{parsed=JSON.parse(source.slice(at,end+1))}catch(_e){return null}
 if(!parsed||typeof parsed!=="object"||typeof parsed.t!=="string"||!parsed.t||parsed.t.length>4096)return null;
 var servers=parsed.ssr&&Array.isArray(parsed.ssr.servers)?parsed.ssr.servers:(Array.isArray(parsed.servers)?parsed.servers:[]);
 return{token:parsed.t,servers:servers};
}
async function namedReaderPlayApiRows(body,page,firstOnly){
 var source=s(body).slice(0,262144),config=readerPlayConfig(source);
 if(!config)return[];
 var lower=source.toLowerCase(),baseAt=lower.indexOf("<base"),baseTag="";
 if(baseAt>=0){var baseEnd=source.indexOf(">",baseAt);if(baseEnd>baseAt&&baseEnd-baseAt<600)baseTag=source.slice(baseAt,baseEnd+1)}
 var baseHref=baseTag?htmlAttr(baseTag,"href"):"";
 var base=baseHref?abs(baseHref,page):page;
 var api=base?abs("api.php",base):"";
 if(!api||bad(api)||origin(api)!==origin(page))return[];
 var rows=[],seen={},tokens=[],seenToken={};
 for(var ti=0;ti<config.servers.length&&tokens.length<4;ti++){
  var tk=s((config.servers[ti]||{}).ref);
  if(!tk||tk.length>4096||seenToken[tk])continue;
  seenToken[tk]=1;tokens.push(tk);
 }
 var attempt=async function(token){
  var target=api+"?a=play&ref="+encodeURIComponent(token)+"&t="+encodeURIComponent(config.token);
  var abort=new AbortController(),timer=setTimeout(function(){try{abort.abort()}catch(_e){}},Math.max(Number(c.timeoutMs)||9000,14000));
  try{
   var headers=Object.assign({Accept:"application/json,text/plain,*/*","X-Requested-With":"XMLHttpRequest","Sec-Fetch-Dest":"empty","Sec-Fetch-Mode":"cors","Sec-Fetch-Site":"same-origin"},hdr(page,target));
   var response=await g.fetch(target,{method:"GET",redirect:"follow",headers:headers,signal:abort.signal});
   if(!response||!response.ok)return[];
   saveCookies(response.url||target,response.headers);
   var type=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-type")):"";
   var lowerType=type.toLowerCase();
   if(lowerType&&lowerType.indexOf("json")<0&&lowerType.indexOf("text/plain")<0)return[];
   var raw=await response.text();
   if(!raw||raw.length>200000)return[];
   var payload=null;try{payload=JSON.parse(raw)}catch(_e){return[]}
   if(!payload||typeof payload!=="object")return[];
   var values=[payload.url,payload.file,payload.src,payload.stream,payload.source].filter(function(v){return typeof v==="string"&&v.length>=2&&v.length<=1600});
   if(Array.isArray(payload.sources))for(var si=0;si<payload.sources.length&&si<8;si++){
    var item=payload.sources[si];
    if(typeof item==="string")values.push(item);
    else if(item&&typeof item.url==="string")values.push(item.url);
    else if(item&&typeof item.file==="string")values.push(item.file);
   }
   var got=[];
   for(var vi=0;vi<values.length;vi++){
    var candidate=abs(values[vi],page);
    if(!candidate||bad(candidate)||got.indexOf(candidate)>=0)continue;
    got.push(candidate);
    if(firstOnly&&got.length)break;
   }
   return got;
  }catch(_e){return[]}finally{clearTimeout(timer);try{abort.abort()}catch(_e){}}
 };
 if(firstOnly&&tokens.length){
  rows=await new Promise(function(resolveFirst){
   var pending=Math.min(tokens.length,2),settled=false;
   var done=function(got){
    if(settled)return;
    if(got&&got.length){settled=true;resolveFirst(got);return}
    pending--;
    if(pending<=0){settled=true;resolveFirst([])}
   };
   for(var fi=0;fi<pending;fi++)(function(token){attempt(token).then(done,function(){done([])})})(tokens[fi]);
  });
 }else{
  for(var i=0;i<tokens.length&&rows.length<6;i++){
   var got=await attempt(tokens[i]);
   for(var gi=0;gi<got.length&&rows.length<6;gi++){
    if(seen[got[gi]])continue;
    seen[got[gi]]=1;rows.push(got[gi]);
   }
  }
 }
 if(rows.length)brainCausal("source_owned_named_reader_play_api");
 return rows;
}

async function dleLiveSearchUrls(title){
 var api=abs("/engine/ajax/search.php",c.baseUrl+"/");if(!api||bad(api))return[];
 var h=Object.assign({},hdr(c.baseUrl+"/",api),{"Content-Type":"application/x-www-form-urlencoded; charset=UTF-8","X-Requested-With":"XMLHttpRequest","Accept":"text/html, */*; q=0.01"});
 try{var r=await g.fetch(api,{method:"POST",redirect:"follow",headers:h,body:"query="+encodeURIComponent(title)+"&page=1"});if(!r||!r.ok)return[];saveCookies(r.url||api,r.headers);var raw=await r.text();if(!raw||raw.length>300000)return[];return urls(raw,r.url||api)}catch(_e){return[]}
}
async function dleEpisodesApiUrls(page,body,q){
 var lane=s(q&&q.mediaType).toLowerCase();if(lane!=="tv"&&lane!=="anime")return[];
 if(!/manga_episodes_api/i.test(body))return[];
 var idm=body.match(/data-(?:news|post)[-_]?id\s*=\s*["']?(\d{1,12})/i)||body.match(/[?&](?:newsid|id)=(\d{1,12})/i);if(!idm)return[];
 var api=abs("/engine/ajax/manga_episodes_api.php?id="+encodeURIComponent(idm[1]),c.baseUrl+"/");if(!api||bad(api))return[];
 var h=Object.assign({},hdr(page,api),{"X-Requested-With":"XMLHttpRequest","Accept":"application/json, text/javascript, */*; q=0.01"});
 try{
  var r=await g.fetch(api,{method:"GET",redirect:"follow",headers:h});if(!r||!r.ok)return[];saveCookies(r.url||api,r.headers);
  var payload=null;try{payload=JSON.parse(await r.text())}catch(_e){return[]}
  var ep=String(Math.max(1,Number(q.episode)||1)),season=String(Math.max(1,Number(q.season)||1));
  var pick=function(node,depth){if(!node||typeof node!=="object"||depth>4)return null;if(Object.prototype.hasOwnProperty.call(node,ep)&&node[ep]&&typeof node[ep]==="object")return node[ep];var ks=["vf","vostfr","VF","VOSTFR","data","episodes",season,"season-"+season,"s"+season];for(var i=0;i<ks.length;i++)if(Object.prototype.hasOwnProperty.call(node,ks[i])){var got=pick(node[ks[i]],depth+1);if(got)return got}return null};
  var chosen=pick(payload,0);if(!chosen)return[];
  var rows=[];try{rows=jsonUrls(chosen,api,0,[],{})}catch(_e){rows=[]}
  if(!rows.length)rows=urls(JSON.stringify(chosen),api);
  return rows;
 }catch(_e){return[]}
}
function packerDecodeTexts(raw){
 var src=s(raw).slice(0,262144),out=[],re=/eval\(function\(p,a,c,k,e,d\)\{[\s\S]{0,600}?\}\('([\s\S]*?)',([0-9]+),([0-9]+),'([\s\S]*?)'\.split\('\|'\)/gi,m;
 while((m=re.exec(src))!==null){
  var p=m[1],radix=parseInt(m[2],10),count=parseInt(m[3],10),keys=m[4].split('|');
  if(!(radix>=2&&radix<=62)||!(count>0&&count<=4096))continue;
  for(var c=count-1;c>=0;c--){var token=c.toString(radix);if(!keys[c])continue;try{p=p.replace(new RegExp('\\b'+token+'\\b','g'),keys[c])}catch(_e){}}
  p=p.replace(/\\'/g,"'").replace(/\\"/g,'"').replace(/\\\//g,'/').replace(/&amp;/g,'&');
  out.push(p);
 }
 return out.slice(0,4);
}
function decodedMediaUrls(raw,base){
 var source=s(raw).slice(0,262144),texts=[source.replace(/\\\//g,'/').replace(/&amp;/g,'&')].concat(packerDecodeTexts(source)),out=[],seen={};
 for(var ti=0;ti<texts.length;ti++){
  var re=/https?:\/\/[^\s"'<>\\]+/gi,m;
  while((m=re.exec(texts[ti]))!==null){
   var u=m[0].replace(/[),;\]}]+$/,'');if(!mediaExt(u))continue;var a=abs(u,base);if(!a||seen[a]||bad(a))continue;seen[a]=1;out.push(a);
  }
 }
 return out.slice(0,6);
}
async function dleFilmApiMediaRows(body,page,q){
 var lane=s(q&&q.mediaType).toLowerCase();if(lane!=="movie"&&lane!=="tv"&&lane!=="anime")return[];
 var episodic=lane!=="movie";
 var html=s(body);if(!(episodic?/id=["']serie-data["']/i:/id=["']film-data["']/i).test(html))return[];
 var tagMatch=html.match(episodic?/<[^>]*\bid=["']serie-data["'][^>]*>/i:/<[^>]*\bid=["']film-data["'][^>]*>/i);var tag=tagMatch?tagMatch[0]:"";
 var dataTitle=(tag.match(/\bdata-title\s*=\s*["']([^"']{1,300})["']/i)||[])[1]||"";
 dataTitle=s(dataTitle).replace(/&#0?39;|&apos;|&#x27;/g,"'").replace(/&quot;/g,'"').replace(/&#x2f;/gi,'/').replace(/&amp;/g,'&');
 var newsid=(tag.match(/\bdata-newsid\s*=\s*["']?([0-9]{1,12})/i)||[])[1]||"";
 if(!newsid){var nm=s(page).match(/[?&]newsid=([0-9]{1,12})/i);if(nm)newsid=nm[1]}
 if(!newsid)return [];
 var m=q.__meta||await meta(q);if(!m||!m.title)return [];
 if(responseIdentityStrictLabelScore({title:dataTitle},m,q)<100)return [];
 var wanted=s(q.tmdbId);if(!/^[1-9][0-9]{0,14}$/.test(wanted))return [];
 var wantedSeason=Math.max(1,Math.floor(Number(q.season)||1)),wantedEpisode=Number(q.episode);
 if(episodic&&(!Number.isInteger(wantedEpisode)||wantedEpisode<1))return [];
 var api=abs('/engine/ajax/film_api.php?id='+encodeURIComponent(newsid),page);if(!api||bad(api))return [];
 var apiDoc=await req(api,false,page);if(!apiDoc||!apiDoc.body)return [];
 var parsed=null;try{parsed=JSON.parse(s(apiDoc.body))}catch(_e){return []}
 if(!parsed||typeof parsed!=="object")return [];
 var meta=parsed.meta&&typeof parsed.meta==="object"?parsed.meta:{};
 var ids=[],tagz=s(meta.tagz),links=[],identity="";
 if(episodic){
  if(tagz!==('s-'+wanted))return [];
  var pageTag=(html.match(/sd-tagz[\s\S]{0,800}?\bs-([0-9]{1,15})\b/i)||[])[1]||"";
  if(pageTag&&pageTag!==wanted)return [];
  ["tmdb_id","tmdbId"].forEach(function(k){var v=s(meta[k]||parsed[k]);if(/^[1-9][0-9]{0,14}$/.test(v))ids.push(v)});
  if(ids.some(function(id){return id!==wanted}))return [];
  var epsDoc=await req(abs('/static/series/'+encodeURIComponent(newsid)+'.js',page),false,page);
  var eps=null;if(epsDoc&&epsDoc.body){try{eps=JSON.parse(s(epsDoc.body))}catch(_e){eps=null}}
  if(!eps||typeof eps!=="object"){var altDoc=await req(abs('/ep-data.php?id='+encodeURIComponent(newsid)+'&format=js',page),false,page);if(altDoc&&altDoc.body){try{eps=JSON.parse(s(altDoc.body))}catch(_e2){eps=null}}}
  if(!eps||typeof eps!=="object")return [];
  var epKey=String(wantedEpisode),vers=["vf","vostfr","vo"],players=["uqload","vidzy","mov","voe","netu","premium"];
  for(var vi=0;vi<vers.length;vi++){
   var vrow=eps[vers[vi]]&&typeof eps[vers[vi]]==="object"?eps[vers[vi]]:null;if(!vrow)continue;
   var erow=vrow[epKey]&&typeof vrow[epKey]==="object"?vrow[epKey]:null;if(!erow)continue;
   for(var pi=0;pi<players.length;pi++){var val=s(erow[players[pi]]).replace(/&amp;/g,"&");if(/^https?:\/\//i.test(val)&&val.length<=800&&!bad(val))links.push(val)}
  }
  identity={tmdbId:wanted,mediaType:lane==="anime"?"anime":"tv",season:wantedSeason,episode:wantedEpisode};
 } else {
  if(/^f-[0-9]{1,15}$/.test(tagz))ids.push(tagz.slice(2));
  var mov=s(parsed.players&&parsed.players.mov&&(parsed.players.mov.default||parsed.players.mov.vff||parsed.players.mov.vostfr)||"");
  var movId=mov.match(/(?:moviez\.ac|tmdb\.org|themoviedb\.org)[^0-9]{0,24}([1-9][0-9]{0,14})/i);
  if(movId)ids.push(movId[1]);
  ["tmdb_id","tmdbId"].forEach(function(k){var v=s(meta[k]||parsed[k]);if(/^[1-9][0-9]{0,14}$/.test(v))ids.push(v)});
  ids=Array.from(new Set(ids.filter(Boolean)));
  if(!ids.length||ids.some(function(id){return id!==wanted}))return [];
  identity={tmdbId:wanted,mediaType:"movie"};
  var pobj=parsed.players&&typeof parsed.players==="object"?parsed.players:{};Object.keys(pobj).slice(0,16).forEach(function(k){var row=pobj[k],pick="";if(typeof row==="string")pick=row;else if(row&&typeof row==="object"){var order=["default","vff","vf","vfq","vostfr","vfq"];for(var oi=0;oi<order.length&&!pick;oi++){var val=s(row[order[oi]]).replace(/&amp;/g,"&");if(/^https?:\/\//i.test(val))pick=val}if(!pick){var ks=Object.keys(row).slice(0,8);for(var ki=0;ki<ks.length&&!pick;ki++){var av=s(row[ks[ki]]).replace(/&amp;/g,"&");if(/^https?:\/\//i.test(av))pick=av}}}pick=s(pick).replace(/&amp;/g,"&");if(pick&&/^https?:\/\//i.test(pick)&&pick.length<=800&&!bad(pick))links.push(pick)});
 }
 links=Array.from(new Set(links)).filter(function(u){return /(?:embed|player|\/e\/|\/v\/|\/serie\/|\/movie\/)/i.test(u)&&!/\.(?:jpg|jpeg|png|gif|webp|css|js)(?:[?#]|$)/i.test(u)});
 var out=[];
 for(var li=0;li<links.length&&li<8&&!out.length;li++){
  var embed=links[li];
  var edoc=await req(embed,false,page);if(!edoc)continue;
  var ePage=edoc.url||embed;if(isMissingPage(ePage,edoc.body))continue;
  var eProof=s(edoc.proof)||mediaProof(ePage,edoc.type,edoc.body,edoc.disposition);
  if(eProof&&eProof!=="extension"){out.push({url:ePage,referer:page,direct:true,proof:eProof,dleIdentity:identity});break}
  var hints=decodedMediaUrls(edoc.body,ePage);
  for(var hi=0;hi<hints.length&&hi<4;hi++){var probed=await probeOpaque(hints[hi],ePage);if(probed){out.push({url:probed.url,referer:ePage,direct:true,proof:probed.proof,dleIdentity:identity});break}}
 }
 return out;
}
function titleScopedLink(u,q){try{var a=new URL(u),raw=(a.pathname+a.search).toLowerCase();try{raw=decodeURIComponent(raw)}catch(_e){}var norm=raw.normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,'-');var names=[s(q&&q.title)].concat(Array.isArray(q&&q.aliases)?q.aliases:[],Array.isArray(q&&q.alternativeTitles)?q.alternativeTitles:[]);for(var i=0;i<names.length;i++){var slug=s(names[i]).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/[^a-z0-9]+/g,'-').replace(/^-+|-+$/g,'');if(slug.length>=2&&norm.indexOf(slug)>=0)return true}return false}catch(_e){return false}}
function localPlayerEndpoint(u){try{var a=new URL(u);if(/(?:^|\/)(?:embed|player|play|watch|api|ajax|sources?|streams?|videos?|hls|playlist|files?|load)(?:\/|\.|$)/i.test(a.pathname))return true;for(var k of ["to","next","dest","destination","redirect","redirect_url","target"]){var raw=a.searchParams.get(k);if(!raw)continue;var dec=s(raw);for(var d=0;d<2;d++){try{var nx=decodeURIComponent(dec);if(nx===dec)break;dec=nx}catch(_e){break}}if(/^\/(?!\/)/.test(dec)&&/(?:^|\/)(?:embed|player|video|watch|stream|playlist|movie|movies|film|films|series|episode|episodes|tv|anime|play|handoff|e|v)(?:\/|[?#._-]|$)/i.test(dec))return true}return false}catch(_e){return false}}
async function resolve(u,ref,depth,seen,q,seedDoc){if(depth>c.maxDepth||bad(u))return[];seen=seen||{};if(seen.__niakDeadline&&Date.now()>seen.__niakDeadline)return[];
/* Named source-owned readers are probed once as a fair first pass. Their
   already-observed GET result (even null/OFF) is passed into depth-zero
   traversal. Do not spend a duplicate Range/HTML probe on each root embed. */
var seededNamedReader=depth===0&&arguments.length>=6;
/* Only the source-owned named-reader cohort passes this scoped budget.
   Stop per-reader recursive fanout, not enumeration of other reader names.
   Deep Repair may increase the budget explicitly; regular replay is bounded. */
var namedBudget=seen.__niakNamedReaderRouteBudget;
if(namedBudget){
 if(namedBudget.remaining<=0){
  if(!namedBudget.reported){namedBudget.reported=true;brainCausal("source_owned_named_reader_route_budget_exhausted")}
  return[];
 }
 namedBudget.remaining--;
}
var requested=u,unwrapped=unwrapTerminalUrl(requested);if(unwrapped&&unwrapped!==requested){if(seen[requested])return[];seen[requested]=1;return await resolve(unwrapped,ref,depth,seen,q)}if(seen[requested])return[];seen[requested]=1;var staticProof=mediaProof(requested,"","","");if(staticProof)return[{url:requested,referer:ref||requested,direct:true,proof:staticProof}];if(!seededNamedReader&&opaqueProbeCandidate(requested,ref)){var probed=await probeOpaque(requested,ref);if(probed)return[{url:probed.url,referer:ref||requested,direct:true,proof:probed.proof}];if(U[requested])return[]}var doc=seededNamedReader?seedDoc:await req(requested,false,ref);if(!doc){var peerFallback=[],peers=peerUrls(requested);for(var pi=0;pi<peers.length&&peerFallback.length<c.maxEmbeds;pi++)peerFallback=peerFallback.concat(await resolve(peers[pi],ref,depth+1,seen,q));return unique(peerFallback).slice(0,c.maxEmbeds)}var page=doc.url||requested;if(seen[page]&&page!==requested)return[];seen[page]=1;if(isMissingPage(page,doc.body))return[];var proof=s(doc.proof)||mediaProof(page,doc.type,doc.body,doc.disposition);if(proof)return[{url:page,referer:ref||requested,direct:true,proof:proof}];var body=s(doc.body),out=[],typedHints=typedHosterSources(body,page,q);var dleFilmApi=await dleFilmApiMediaRows(body,page,q);if(dleFilmApi.length)return unique(dleFilmApi).slice(0,c.maxEmbeds);var scopedRows=await resolvedResponseIdentityRows(doc.body,page,q);if(scopedRows!==null&&(scopedRows.length||/["'](?:title|name|original_title|release_date|year|tmdbId|tmdb_id|imdb_id)["']\s*:/i.test(body)||!/["'](?:src|file|source|stream|hls|m3u8|url|playlist|manifest)["']\s*:/i.test(body))){var scopedOut=[];for(var si=0;si<scopedRows.length&&scopedOut.length<c.maxEmbeds;si++)scopedOut=scopedOut.concat(await resolve(scopedRows[si],page,depth+1,seen,q));return unique(scopedOut).slice(0,c.maxEmbeds)}
if(c.dleLiveSearch){var dleRows=await dleEpisodesApiUrls(page,body,q);for(var dlei=0;dlei<dleRows.length&&dlei<4&&!out.length;dlei++){var dleU=s(dleRows[dlei]);if(!dleU||bad(dleU)||!mediaExt(dleU)&&!/(?:^|\/)(?:embed|e|player|watch)\b/i.test(dleU))continue;out=out.concat(await resolve(dleU,page,depth+1,seen,q))}if(out.length)return unique(out).slice(0,c.maxEmbeds)}
for(var thi=0;thi<typedHints.length&&thi<4&&!out.length;thi++){
 var typedProbe=await probeOpaque(typedHints[thi],page);
 if(typedProbe){out.push({url:typedProbe.url,referer:page,direct:true,proof:typedProbe.proof});brainCausal("typed_hoster_terminal_media_probed")}
}
if(out.length)return unique(out).slice(0,c.maxEmbeds);
var contractDocs=await probeCurrentContracts(body,page,q);for(var cp=0;cp<contractDocs.length&&!out.length;cp++){var contractDoc=contractDocs[cp]||{},contractPage=contractDoc.url||page,contractProof=s(contractDoc.proof)||mediaProof(contractPage,contractDoc.type,contractDoc.body,contractDoc.disposition);if(contractProof){out.push({url:contractPage,referer:page,direct:true,proof:contractProof});continue}var contractRows=[];if(contractDoc.body&&typeof contractDoc.body==="object")contractRows=jsonUrls(contractDoc.body,contractPage,0,[],{});else{var contractRaw=s(contractDoc.body);try{contractRows=jsonUrls(JSON.parse(contractRaw),contractPage,0,[],{})}catch(_e){contractRows=urls(contractRaw,contractPage)}}contractRows=episodeFilter(Array.from(new Set(contractRows)),q);for(var cpi=0;cpi<contractRows.length&&!out.length;cpi++){var cpr=await resolve(contractRows[cpi],contractPage,depth+1,seen,q);out=out.concat(cpr)}}if(out.length)return unique(out).slice(0,c.maxEmbeds);var form=playerForm(body,page);if(form){var handed=await postPlayerForm(form,page);if(handed){var handPage=handed.url||form.url,handProof=s(handed.proof)||mediaProof(handPage,handed.type,handed.body,handed.disposition);if(handProof)return[{url:handPage,referer:page,direct:true,proof:handProof}];var handXs=urls(s(handed.body),handPage).concat(normalizedPlayers(s(handed.body),handPage)).concat(serverUrls(body,page));handXs=episodeFilter(Array.from(new Set(handXs)),q).sort(function(a,b){return playerScore(b,handPage)-playerScore(a,handPage)});for(var hd=0;hd<handXs.length;hd++){var hp=mediaProof(handXs[hd],"","","");if(hp)out.push({url:handXs[hd],referer:handPage,direct:true,proof:hp})}for(var hi=0;hi<handXs.length&&hi<c.maxEmbeds&&!out.length;hi++){if(media(handXs[hi],"",""))continue;var handEpisode=episodeMarker(handXs[hi],q);if(!(handEpisode.marked&&handEpisode.matches)&&!followable(handXs[hi],handPage))continue;var hr=await resolve(handXs[hi],handPage,depth+1,seen,q);out=out.concat(hr)}if(out.length)return unique(out).slice(0,c.maxEmbeds)}}if(c.scriptedRequestMining&&!out.length){var bootDocs=await documentRequestBootstrap(body,page,q,ref||c.baseUrl+"/",true);for(var bd=0;bd<bootDocs.length&&out.length<c.maxEmbeds;bd++){var boot=bootDocs[bd]||{},bootPage=boot.url||page,bootProof=s(boot.proof)||mediaProof(bootPage,boot.type,boot.body,boot.disposition);if(bootProof){out.push({url:bootPage,referer:page,direct:true,proof:bootProof});continue}var bootRows=[];if(boot.body&&typeof boot.body==="object")bootRows=jsonUrls(boot.body,bootPage,0,[],{});else{var bootRaw=s(boot.body);try{bootRows=jsonUrls(JSON.parse(bootRaw),bootPage,0,[],{})}catch(_e){bootRows=urls(bootRaw,bootPage)}}bootRows=episodeFilter(Array.from(new Set(bootRows)),q);for(var bi=0;bi<bootRows.length&&!out.length;bi++){var candidateUrl=bootRows[bi];if(c.newStrategyId==="player_response_continuation_v1"&&/(?:text\/html|application\/xhtml\+xml)/i.test(s(boot.type))){var alreadyExecuted=bootDocs.some(function(row){return s(row&&row.url)===s(candidateUrl)});if(alreadyExecuted)continue;var candidatePath="";try{candidatePath=new URL(candidateUrl).pathname.toLowerCase()}catch(_e){continue}if(/\/(?:login|signin|sign-in|signup|register|logout|account|auth)(?:\/|$)/i.test(candidatePath))continue;if(!externalScriptOwned(candidateUrl,bootPage)&&!mediaProof(candidateUrl,"","",""))continue}out=out.concat(await resolve(candidateUrl,bootPage,depth+1,seen,q))}}if(out.length)return unique(out).slice(0,c.maxEmbeds)}if(!out.length){var mined=documentForms(body,page);for(var mf=0;mf<mined.length&&out.length<c.maxEmbeds;mf++){var minedDoc=await postPlayerForm(mined[mf],page);if(!minedDoc)continue;var minedPage=minedDoc.url||mined[mf].url,minedProof=s(minedDoc.proof)||mediaProof(minedPage,minedDoc.type,minedDoc.body,minedDoc.disposition);if(minedProof){out.push({url:minedPage,referer:page,direct:true,proof:minedProof});continue}var minedXs=episodeFilter(Array.from(new Set(urls(s(minedDoc.body),minedPage).concat(serverUrls(body,page)))),q).sort(function(a,b){return playerScore(b,minedPage)-playerScore(a,minedPage)});for(var mx=0;mx<minedXs.length&&!out.length;mx++){var mr=await resolve(minedXs[mx],minedPage,depth+1,seen,q);out=out.concat(mr)}}if(out.length)return unique(out).slice(0,c.maxEmbeds)}if(!out.length){var playXs=await namedReaderPlayApiRows(body,page,!namedBudget);for(var px=0;px<playXs.length&&(namedBudget?out.length<c.maxEmbeds:!out.length);px++){out=out.concat(await resolve(playXs[px],page,depth+1,seen,q))}if(out.length)return unique(out).slice(0,c.maxEmbeds)}var xs=namedBudget?namedReaderEvidenceUrls(body,page):urls(body,page).concat(normalizedPlayers(body,page)).concat(serverUrls(body,page));xs=episodeFilter(Array.from(new Set(xs)),q).sort(function(a,b){return playerScore(b,page)-playerScore(a,page)});for(var d=0;d<xs.length;d++){var directProof=mediaProof(xs[d],"","","");if(directProof)out.push({url:xs[d],referer:page,direct:true,proof:directProof})}var famCount=seen.__niakFam||(seen.__niakFam={});for(var i=0;i<xs.length&&i<c.maxEmbeds&&out.length<c.maxEmbeds;i++){if(media(xs[i],"",""))continue;var nestedEpisode=episodeMarker(xs[i],q),ps=playerScore(xs[i],page);var famKey=xs[i];try{var famUrl=new URL(xs[i]);famKey=famUrl.origin+famUrl.pathname}catch(_e){}if((famCount[famKey]||0)>=3)continue;var sameOrigin=false;try{sameOrigin=new URL(xs[i]).origin===new URL(page).origin}catch(_e){sameOrigin=true}if(sameOrigin&&!titleScopedLink(xs[i],q)&&!localPlayerEndpoint(xs[i]))continue;famCount[famKey]=(famCount[famKey]||0)+1;if(!(nestedEpisode.marked&&nestedEpisode.matches)){if(!followable(xs[i],page)||ps<80)continue}var r=await resolve(xs[i],page,depth+1,seen,q);out=out.concat(r)}if(!out.length){var variants=playerRouteVariants(page);for(var vi=0;vi<variants.length&&out.length<c.maxEmbeds;vi++)if(!seen[variants[vi]])out=out.concat(await resolve(variants[vi],page,depth,seen,q))}if(!out.length){var peers=peerUrls(requested);for(var pi=0;pi<peers.length&&out.length<c.maxEmbeds;pi++)out=out.concat(await resolve(peers[pi],ref,depth+1,seen,q))}return unique(out).slice(0,c.maxEmbeds)}
async function normalizeNative(rows,q){if(!Array.isArray(rows)||!rows.length)return[];var resolved=[];for(var i=0;i<rows.length&&i<c.maxEmbeds;i++){var row=rows[i];if(!row||!s(row.url))continue;var url=s(row.url),ref=s(row.headers&&(row.headers.Referer||row.headers.referer))||c.baseUrl+"/";var directProof=mediaProof(url,s(row.mimeType||row.contentType||row.type||row.format),"","");if(directProof){var directRow=Object.assign({},row,{isDirect:true});resolved.push(directRow);continue}var mediaRows=await resolve(url,ref,0,{},q);for(var j=0;j<mediaRows.length&&resolved.length<c.maxEmbeds;j++){var target=mediaRows[j],copy=Object.assign({},row,{url:target.url,isDirect:true});copy.headers=Object.assign({},row.headers||{},hdr(target.referer||ref,target.url));resolved.push(copy)}}return unique(resolved).slice(0,c.maxEmbeds)}
function bindingValue(bound,key){return s(bound&&bound[s(key).toLowerCase()])}
function expandRoute(p,q,m,sl,bound){var out=s(p),query=encodeURIComponent(m.title||"");out=out.replace(/\{binding:([A-Za-z0-9_.-]+)\}/gi,function(_m,key){return encodeURIComponent(bindingValue(bound,key))});return out.replace(/\{query\}/gi,query).replace(/\{slug\}/gi,sl).replace(/\{(?:id|tmdbId)\}/gi,s(q.tmdbId||q.id)).replace(/\{imdbId\}/gi,s(q.imdbId||q.imdb_id)).replace(/\{year\}/gi,String(m.year||"")).replace(/\{season\}/gi,String(Number(q.season)||1)).replace(/\{episode\}/gi,String(Number(q.episode)||1)).replace(/\{(?:mediaType|type)\}/gi,s(q.mediaType||"movie"))}
function expandValue(v,q,m,sl,bound){var out=s(v),title=s(m.title||""),dots=title.replace(/\s+/g,".");out=out.replace(/\{binding:([A-Za-z0-9_.-]+)\}/gi,function(_m,key){return bindingValue(bound,key)});return out.replace(/\{queryDots\}/gi,dots).replace(/\{query\}/gi,title).replace(/\{slug\}/gi,sl).replace(/\{(?:id|tmdbId)\}/gi,s(q.tmdbId||q.id)).replace(/\{imdbId\}/gi,s(q.imdbId||q.imdb_id)).replace(/\{year\}/gi,String(m.year||"")).replace(/\{season\}/gi,String(Number(q.season)||1)).replace(/\{episode\}/gi,String(Number(q.episode)||1)).replace(/\{(?:mediaType|type)\}/gi,s(q.mediaType||"movie"))}
function recipeBody(recipe,q,m,sl,bound){var src=recipe&&recipe.body&&typeof recipe.body==="object"?recipe.body:{},out={};Object.keys(src).forEach(function(k){out[k]=expandValue(src[k],q,m,sl,bound)});return out}
function bindingsReady(recipe,bound){var names=Array.isArray(recipe&&recipe.requiredBindings)?recipe.requiredBindings:[];for(var i=0;i<names.length;i++)if(!bindingValue(bound,names[i]))return false;return true}
function addBinding(grouped,key,value){key=s(key).toLowerCase().replace(/-/g,"_");value=s(value);if(!/^(?:id|_id|pid|media_id|mediaid|post_id|postid|content_id|contentid|movie_id|movieid|series_id|seriesid|show_id|showid|slug)$/.test(key)||!value||value.length>160)return;if(!grouped[key])grouped[key]={};grouped[key][value]=1}
function collectBindingJson(value,grouped,depth){if(depth>5||value==null)return;if(Array.isArray(value)){for(var i=0;i<value.length&&i<40;i++)collectBindingJson(value[i],grouped,depth+1);return}if(typeof value!=="object")return;var keys=Object.keys(value);for(var j=0;j<keys.length&&j<80;j++){var key=keys[j],child=value[key];if(typeof child==="string"||typeof child==="number")addBinding(grouped,key,child);if(child&&typeof child==="object")collectBindingJson(child,grouped,depth+1)}}
function identityLabelScore(label,m){var got=n(label);if(!got)return-1;var year=Number(m&&m.year)||0,years=s(label).match(/\b(?:19|20)\d{2}\b/g)||[];if(year&&years.length&&years.every(function(v){return Number(v)!==year}))return-1;var titles=[s(m&&m.title)].concat(Array.isArray(m&&m.aliases)?m.aliases:[]),best=-1;for(var ti=0;ti<titles.length;ti++){var want=n(titles[ti]);if(!want)continue;if(got===want){best=Math.max(best,140);continue}if(got.indexOf(want)>=0){best=Math.max(best,120);continue}var tokens=want.split(" ").filter(function(v){return v.length>2}),hits=0;for(var i=0;i<tokens.length;i++)if((" "+got+" ").indexOf(" "+tokens[i]+" ")>=0)hits++;if(tokens.length>=2&&hits===tokens.length)best=Math.max(best,105)}return best}
function bindableName(key){key=s(key).toLowerCase().replace(/-/g,"_");return /^(?:id|_id|pid|media_id|mediaid|post_id|postid|content_id|contentid|movie_id|movieid|series_id|seriesid|show_id|showid|slug)$/.test(key)?key:""}
function bindingChoice(best,key,value,scoreValue){key=bindableName(key);value=s(value);if(!key||!value||value.length>160||!/^[A-Za-z0-9._~-]+$/.test(value))return;var prior=best[key];if(!prior||scoreValue>prior.score){best[key]={value:value,score:scoreValue,ambiguous:false};return}if(scoreValue===prior.score&&value!==prior.value)prior.ambiguous=true}
function correlatedJson(value,m,best,depth){if(depth>5||value==null)return;if(Array.isArray(value)){for(var i=0;i<value.length&&i<80;i++)correlatedJson(value[i],m,best,depth+1);return}if(typeof value!=="object")return;var label=s(value.title||value.name||value.label||value.original_title||value.originalTitle||value.original_name||value.originalName),identity=identityLabelScore(label,m),keys=Object.keys(value);if(identity>=100){for(var j=0;j<keys.length;j++){var child=value[keys[j]];if(typeof child==="string"||typeof child==="number")bindingChoice(best,keys[j],child,identity)}}for(var k=0;k<keys.length&&k<80;k++){var nested=value[keys[k]];if(nested&&typeof nested==="object")correlatedJson(nested,m,best,depth+1)}}
/* HTML search anchors must be source-correlated work labels, not arbitrary title substrings. */
function correlatedHtml(text,m,best){var source=s(text).slice(0,786432),re=/<a\b([^>]*)>([\s\S]*?)<\/a>/gi,match,scanned=0;while((match=re.exec(source))!==null&&scanned++<400){var label=s((function(raw){var out="",tag=false;raw=String(raw==null?"":raw);for(var i=0;i<raw.length;i++){var c=raw.charAt(i);if(tag){if(c===">")tag=false;continue}if(c==="<"){tag=true;continue}out+=c}return out})(match[2])).replace(/\s+/g," ").trim(),identity=responseIdentityStrictLabelScore({title:label.replace(/^(?:watch|regarder)\s+/i,'')},m,null);if(identity<100)continue;var attrs=s(match[1]),idMatch=attrs.match(/\bdata-(?:id|post-id|media-id|anime-id|movie-id|series-id|show-id)\s*=\s*["']?([A-Za-z0-9._~-]{1,160})/i);if(idMatch)bindingChoice(best,"id",idMatch[1],identity);var hrefMatch=attrs.match(/\bhref\s*=\s*(["'])([^"']{1,900})\1/i);if(!hrefMatch)continue;try{var parsed=new URL(hrefMatch[2],"https://invalid.local/"),raw=parsed.pathname.split("/").filter(Boolean).pop()||"",segment=decodeURIComponent(raw).replace(/\.html?$/i,"");if(/^[A-Za-z0-9._~-]{2,160}$/.test(segment)){bindingChoice(best,"slug",segment,identity);var numeric=segment.match(/^(\d{2,})[-_.]/);if(numeric)bindingChoice(best,"id",numeric[1],identity)}}catch(_e){}}}
function correlatedBindings(body,m){var best={};if(body&&typeof body==="object")correlatedJson(body,m,best,0);else{var text=s(body);if(text){try{correlatedJson(JSON.parse(text),m,best,0)}catch(_e){}correlatedHtml(text,m,best)}}var out={};Object.keys(best).forEach(function(key){var row=best[key];if(row&&!row.ambiguous&&row.score>=100)out[key]=row.value});return out}
/* NIAKVIO_RECIPE_BINDING_IDENTITY_GATE: never bind IDs from labelled unrelated work or episode. */
/* HTML documents with labelled anchors may contribute IDs only via correlatedHtml, not generic raw data-id scraping. */
function collectRecipeBindings(doc,bound,m,q){if(!doc)return;var grouped={},body=doc.body,parsed=body;if(typeof parsed==="string"){try{parsed=JSON.parse(parsed)}catch(_e){}}if(parsed&&typeof parsed==="object"){var scoped=responseIdentityScope(parsed,m,q,0);if(scoped.explicit){if(!scoped.matched||scoped.value==null)return;body=scoped.value}}if(body&&typeof body==="object")collectBindingJson(body,grouped,0);else{var text=s(body);if(text){try{collectBindingJson(JSON.parse(text),grouped,0)}catch(_e){}if(!/<a\b[^>]*>[\s\S]*?<\/a>/i.test(text)){var re=/(?:data[-_])?(id|media[-_]id|post[-_]id|content[-_]id|movie[-_]id|series[-_]id|show[-_]id|slug)[\s"'=:\-]+([A-Za-z0-9._~-]{2,160})/gi,match;while((match=re.exec(text))!==null)addBinding(grouped,match[1],match[2])}}}Object.keys(grouped).forEach(function(key){var values=Object.keys(grouped[key]);if(values.length===1&&!bound[key])bound[key]=values[0]});var correlated=correlatedBindings(body,m);Object.keys(correlated).forEach(function(key){if(!bound[key])bound[key]=correlated[key]})}
function recipeHeaders(recipe,ref,target){var base=hdr(ref,target),names=Array.isArray(recipe&&recipe.headerNames)?recipe.headerNames:[],allowed={};for(var i=0;i<names.length;i++){var key=s(names[i]).toLowerCase();if(key==="accept")allowed.Accept=recipe.response==="json"?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,application/json,*/*";else if(key==="accept-language")allowed["Accept-Language"]=base["Accept-Language"]||"fr-FR,fr;q=0.9,en;q=0.5";else if(key==="user-agent"&&base["User-Agent"])allowed["User-Agent"]=base["User-Agent"];else if(key==="referer"&&base.Referer)allowed.Referer=base.Referer;else if(key==="origin"&&base.Origin)allowed.Origin=base.Origin;else if(key==="content-type")allowed["Content-Type"]=recipe.bodyKind==="json"?"application/json":"application/x-www-form-urlencoded"}if(base.Cookie)allowed.Cookie=base.Cookie;return allowed}
async function requestRecipe(recipe,q,m,sl,bound){if(!recipe||recipe.executable!==true||!bindingsReady(recipe,bound))return null;var method=s(recipe.method||"GET").toUpperCase();if(method!=="GET"&&method!=="POST")return null;if(recipe.semanticType&&s(recipe.semanticType).toLowerCase()!==q.mediaType)return null;var base=s(recipe.origin||c.baseUrl).replace(/\/$/,""),route=expandRoute(s(recipe.route||""),q,m,sl,bound),u=abs(route,base+"/");if(!u||bad(u)||/\{binding:/i.test(u))return null;var a=new AbortController(),timer=setTimeout(function(){try{a.abort()}catch(_e){}},c.timeoutMs),ref=base+"/",headers=recipeHeaders(recipe,ref,u),init={method:method,redirect:"follow",headers:headers,signal:a.signal};if(method==="POST"){var body=recipeBody(recipe,q,m,sl,bound);if(!Object.keys(body).length)return null;if(recipe.bodyKind==="json")init.body=JSON.stringify(body);else if(recipe.bodyKind==="form"){var pairs=[];Object.keys(body).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(body[k]))});init.body=pairs.join("&")}else return null}try{var response=await g.fetch(u,init);if(!response||!response.ok)return null;saveCookies(response.url||u,response.headers);var finalUrl=s(response.url||u),type=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-type")):"",disposition=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-disposition")):"",body=null;if(media(finalUrl,type,"",disposition)){body=""}else if(recipe.response==="json"||/application\/(?:[^;]+\+)?json/i.test(type)){try{body=await response.json()}catch(_e){body=await response.text()}}else body=await response.text();return{body:body,url:finalUrl,type:type,disposition:disposition,status:response.status,recipe:true}}catch(_e){return null}finally{clearTimeout(timer)}}
function episodeNumber(row){if(!row||typeof row!=="object"||Array.isArray(row))return 0;var keys=["episode","episode_number","episodeNumber","ep","number","num"];for(var i=0;i<keys.length;i++){var value=Number(row[keys[i]]);if(Number.isFinite(value)&&value>0&&value<=10000)return Math.floor(value)}return 0}
function seasonNumber(row){if(!row||typeof row!=="object"||Array.isArray(row))return 0;var keys=["season","season_number","seasonNumber"];for(var i=0;i<keys.length;i++){var value=Number(row[keys[i]]);if(Number.isFinite(value)&&value>0&&value<=1000)return Math.floor(value)}return 0}
function episodeScopedValue(value,q,depth){var lane=s(q&&q.mediaType).toLowerCase(),wantedEpisode=Math.floor(Number(q&&q.episode)||0),wantedSeason=Math.max(1,Math.floor(Number(q&&q.season)||1));depth=Number(depth)||0;if((lane!=="tv"&&lane!=="anime")||wantedEpisode<=0||depth>10||value==null)return value;if(Array.isArray(value)){var tagged=value.filter(function(row){return episodeNumber(row)>0});if(tagged.length){var exact=tagged.filter(function(row){var ep=episodeNumber(row),season=seasonNumber(row);return ep===wantedEpisode&&(!season||season===wantedSeason)});return exact.length?exact:null}return value.map(function(row){return episodeScopedValue(row,q,depth+1)}).filter(function(row){return row!=null})}if(typeof value!=="object")return value;var rowEpisode=episodeNumber(value),rowSeason=seasonNumber(value);if(rowEpisode>0&&rowEpisode!==wantedEpisode)return null;if(rowSeason>0&&rowSeason!==wantedSeason)return null;var out={},keys=Object.keys(value).slice(0,256);for(var i=0;i<keys.length;i++){var scoped=episodeScopedValue(value[keys[i]],q,depth+1);if(scoped!=null)out[keys[i]]=scoped}return out}
/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_START */
function responseIdentityLabel(row){if(!row||typeof row!=="object"||Array.isArray(row))return"";return s(row.title||row.name||row.label||row.original_title||row.originalTitle||row.original_name||row.originalName||row.movie_title||row.movieTitle||row.series_title||row.seriesTitle||row.display_title||row.displayTitle)}
function responseIdentityYear(row){if(!row||typeof row!=="object"||Array.isArray(row))return 0;var direct=[row.year,row.release_year,row.releaseYear,row.first_air_year,row.firstAirYear];for(var i=0;i<direct.length;i++){var n=Number(direct[i]);if(Number.isFinite(n)&&n>=1880&&n<=2200)return Math.floor(n)}var dated=[row.release_date,row.releaseDate,row.first_air_date,row.firstAirDate];for(var j=0;j<dated.length;j++){var m=s(dated[j]).match(/\b(19|20)\d{2}\b/);if(m)return Number(m[0])}return 0}
/* NIAKVIO_STRUCTURED_WORK_LABEL_GATE: explicit title must match a whole work alias, not a sequel substring. */
function responseIdentityStrictLabelScore(row,m,q){var label=responseIdentityLabel(row),got=n(label),titles=[s(m&&m.title)].concat(Array.isArray(m&&m.aliases)?m.aliases:[]),wantedYear=Number(m&&m.year)||0;if(!got)return-1;for(var i=0;i<titles.length;i++){var want=n(titles[i]);if(!want)continue;if(got===want)return 140;if(got.indexOf(want+" ")!==0)continue;var rest=got.slice(want.length+1),parts=rest.split(" ").filter(Boolean),acceptable=parts.length>0&&parts.length<=6;for(var j=0;j<parts.length&&acceptable;j++){var token=parts[j];if(/^(?:vf|vostfr|vost|fr|french|multi|hd|full|uhd|fhd|sd|720p|1080p|2160p|4k|8k|webrip|webdl|bluray|bdrip|hdr|dv)$/.test(token))continue;if(/^(?:19|20)\d{2}$/.test(token)&&wantedYear&&Number(token)===wantedYear)continue;acceptable=false}if(acceptable)return 120;if(q&&/^(?:tv|anime)$/.test(s(q.mediaType).toLowerCase())){var episode=rest.match(/^(?:season|saison)\s+([0-9]{1,3})(?:\s+(?:episode|ep)\s+([0-9]{1,4}))?$/);if(episode&&Number(episode[1])===Number(q.season||1)&&(!episode[2]||Number(episode[2])===Number(q.episode||0)))return 120}}return-1}
/* Explicit movie catalogue coordinates can contradict a title match. Local
   provider IDs and ambiguous TV episode IDs are not TMDB/IMDb coordinates.
   This veto is not a positive identity proof and never promotes a stream. */
function responseCatalogueId(value,kind){if(kind==="tmdb"){if(typeof value!=="string"&&typeof value!=="number")return"";var text=String(value).trim();return /^[1-9][0-9]{0,14}$/.test(text)?text:""}if(typeof value!=="string")return"";var text=value.trim().toLowerCase();return /^tt[0-9]{7,12}$/.test(text)?text:""}
function responseIdentityCatalogueRelation(row,q){if(!row||typeof row!=="object"||Array.isArray(row)||!q||!/^(?:movie|anime_movie)$/.test(s(q.mediaType).toLowerCase()))return 0;var matched=false,pairs=[["tmdb",q.tmdbId,["tmdbId","tmdb_id"]],["imdb",q.imdbId,["imdbId","imdb_id"]]];for(var i=0;i<pairs.length;i++){var pair=pairs[i],want=responseCatalogueId(pair[1],pair[0]);if(!want)continue;for(var j=0;j<pair[2].length;j++){var field=pair[2][j];if(!Object.prototype.hasOwnProperty.call(row,field))continue;var actual=responseCatalogueId(row[field],pair[0]);if(actual&&actual!==want)return -1;if(actual===want)matched=true}}return matched?1:0}
function responseIdentityCatalogueConflict(row,q){return responseIdentityCatalogueRelation(row,q)<0}
function responseIdentityCatalogueMatch(row,q){return responseIdentityCatalogueRelation(row,q)>0}
function responseIdentityScore(row,m,q){if(responseIdentityCatalogueConflict(row,q))return-1;var identity=responseIdentityCatalogueMatch(row,q)?160:responseIdentityStrictLabelScore(row,m,q);if(identity<100)return identity;var wanted=Number(m&&m.year)||0,actual=responseIdentityYear(row);if(wanted&&actual&&actual!==wanted)return-1;if(wanted&&actual===wanted)identity+=15;return identity}
/* Prune nested other-work recommendations and labelled work mismatches before URL/ID extraction. */
function responseIdentityPruneNestedAux(value,m,q,depth){depth=depth||0;if(depth>10||value==null)return value;if(Array.isArray(value)){var arr=[];for(var i=0;i<value.length&&i<120;i++){var part=responseIdentityPruneNestedAux(value[i],m,q,depth+1);if(part!=null)arr.push(part)}return arr}if(typeof value!=="object")return value;if(responseIdentityCatalogueConflict(value,q))return null;if(depth>0){var labelled=responseIdentityLabel(value),workMarked=Object.prototype.hasOwnProperty.call(value,"year")||Object.prototype.hasOwnProperty.call(value,"releaseYear")||Object.prototype.hasOwnProperty.call(value,"release_year")||Object.prototype.hasOwnProperty.call(value,"imdbId")||Object.prototype.hasOwnProperty.call(value,"imdb_id")||Object.prototype.hasOwnProperty.call(value,"tmdbId")||Object.prototype.hasOwnProperty.call(value,"tmdb_id");var sequelWithoutYear=false;if(labelled&&(!q||s(q.mediaType).toLowerCase()==="movie")&&responseIdentityStrictLabelScore(value,m,q)<100){var got=n(labelled),titles=[s(m&&m.title)].concat(Array.isArray(m&&m.aliases)?m.aliases:[]);for(var ti=0;ti<titles.length;ti++){var want=n(titles[ti]);if(want&&got.indexOf(want+" ")===0){sequelWithoutYear=true;break}}}if(labelled&&(workMarked||sequelWithoutYear)&&responseIdentityScore(value,m,q)<100)return null}var out={},keys=Object.keys(value).slice(0,256);for(var j=0;j<keys.length;j++){var key=keys[j];if(responseMediaAuxKey(key))continue;var child=responseIdentityPruneNestedAux(value[key],m,q,depth+1);if(child!=null)out[key]=child}return out}
function responseIdentityScope(value,m,q,depth){depth=Number(depth)||0;var miss={matched:false,explicit:false,value:null};if(depth>8||value==null)return miss;if(Array.isArray(value)){var out=[],matched=false,explicit=false;for(var i=0;i<value.length&&i<120;i++){var row=value[i],label=responseIdentityLabel(row);if(label||responseIdentityCatalogueMatch(row,q)){explicit=true;if(responseIdentityScore(row,m,q)>=100){var exact=episodeScopedValue(row,q,0);if(exact!=null&&q&&/^(?:movie|anime_movie)$/.test(s(q.mediaType).toLowerCase()))exact=responseIdentityPruneNestedAux(exact,m,q,0);if(exact!=null){matched=true;out.push(exact)}}continue}var child=responseIdentityScope(row,m,q,depth+1);explicit=explicit||child.explicit;if(child.matched&&child.value!=null){matched=true;out.push(child.value)}}return{matched:matched,explicit:explicit,value:matched?out:null}}if(typeof value!=="object")return miss;if(responseIdentityCatalogueConflict(value,q))return{matched:false,explicit:true,value:null};var label=responseIdentityLabel(value);if(label||responseIdentityCatalogueMatch(value,q)){if(responseIdentityScore(value,m,q)<100)return{matched:false,explicit:true,value:null};var exact=episodeScopedValue(value,q,0);if(exact!=null)exact=responseIdentityPruneNestedAux(exact,m,q,0);return{matched:exact!=null,explicit:true,value:exact}}var obj={},keys=Object.keys(value).slice(0,256),matched=false,explicit=false;for(var j=0;j<keys.length;j++){var child=responseIdentityScope(value[keys[j]],m,q,depth+1);explicit=explicit||child.explicit;if(child.matched&&child.value!=null){matched=true;obj[keys[j]]=child.value}}return{matched:matched,explicit:explicit,value:matched?obj:null}}
function responseMediaAuxKey(key){key=s(key).toLowerCase().replace(/[-_ ]/g,"");return /(?:poster|backdrop|image|img|thumb|thumbnail|logo|artwork|fanart|subtitle|caption|trailer|teaser|preview|avatar|icon|cover|related|recommend|similar|suggest|morelikethis|youmightlike|sponsor|advert|banner)/.test(key)}
function responseMediaFieldKey(key){key=s(key).toLowerCase().replace(/[-_ ]/g,"");return /(?:stream|source|src|file|player|embed|server|playlist|hls|dash|media|video|iframe)/.test(key)}
function responseMediaGenericKey(key){key=s(key).toLowerCase().replace(/[-_ ]/g,"");return /^(?:url|uri|link|href)$/.test(key)}
function responseMediaValue(value){var v=s(value);if(!v||v.length>1200)return false;return /^(?:https?:\/\/|\/)/i.test(v)||/(?:embed|player|watch|stream|source|server|\.m3u8(?:[?#]|$)|\.mpd(?:[?#]|$)|\.mp4(?:[?#]|$))/i.test(v)}
function responseMediaRows(value,base,depth,out,seen,mediaContext,key){depth=depth||0;out=out||[];seen=seen||{};mediaContext=mediaContext===true;key=s(key);if(depth>7||out.length>=c.maxPages*3||value==null||responseMediaAuxKey(key)||/^(?:title|name|label|description|id|year|language|quality|resolution|codec|format|size)$/i.test(key))return out;if(typeof value==="string"){var explicit=responseMediaFieldKey(key),generic=responseMediaGenericKey(key);if(!(explicit||mediaContext||(generic&&/(?:embed|player|watch|stream|source|server|\.m3u8(?:[?#]|$)|\.mpd(?:[?#]|$)|\.mp4(?:[?#]|$))/i.test(value))))return out;if(!responseMediaValue(value))return out;var u=abs(value,base);if(u&&!bad(u)&&!seen[u]){seen[u]=1;out.push(u)}return out}if(Array.isArray(value)){for(var i=0;i<value.length&&out.length<c.maxPages*3;i++)responseMediaRows(value[i],base,depth+1,out,seen,mediaContext,key);return out}if(typeof value==="object"){var keys=Object.keys(value).slice(0,256);for(var j=0;j<keys.length&&out.length<c.maxPages*3;j++){var childKey=keys[j];if(responseMediaAuxKey(childKey))continue;var childContext=mediaContext||responseMediaFieldKey(childKey);responseMediaRows(value[childKey],base,depth+1,out,seen,childContext,childKey)}return out}return out}
function responseShapeRows(body,base,m,q){var parsed=body,structured=!!body&&typeof body==="object";if(!structured){var raw=s(body);if(!raw)return[];try{parsed=JSON.parse(raw);structured=!!parsed&&typeof parsed==="object"}catch(_e){structured=false}}if(!structured)return[];var scoped=responseIdentityScope(parsed,m,q,0);if(!scoped.matched||scoped.value==null)return[];var rows=responseMediaRows(scoped.value,base,0,[],{},false,"");return episodeFilter(rows,q).sort(function(a,b){return score(b,m,q)-score(a,m,q)})}
function identityScopedSalvageRows(body,base,m,q){var parsed=body,structured=!!body&&typeof body==="object";if(!structured){var raw=s(body);if(!raw)return null;try{parsed=JSON.parse(raw);structured=!!parsed&&typeof parsed==="object"}catch(_e){return null}}if(!structured)return null;var scoped=responseIdentityScope(parsed,m,q,0);if(!scoped.explicit)return null;if(!scoped.matched||scoped.value==null)return[];return episodeFilter(responseMediaRows(scoped.value,base,0,[],{},false,""),q)}
/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_END */
/* Do not reopen an explicitly scoped movie response through generic URL
   scraping. A catalogue contradiction must remain a rejection. */
function responseHasMovieCoordinates(value,q,depth,budget){if(!value||typeof value!=="object"||depth>8||budget.left--<=0)return false;if(responseIdentityCatalogueRelation(value,q)!==0)return true;var keys=Object.keys(value).slice(0,120);for(var i=0;i<keys.length;i++){if(responseMediaAuxKey(keys[i]))continue;if(responseHasMovieCoordinates(value[keys[i]],q,depth+1,budget))return true}return false}
async function resolvedResponseIdentityRows(body,base,q){if(!q||!/^(?:movie|anime_movie)$/.test(s(q.mediaType).toLowerCase()))return null;var parsed=body;if(typeof parsed==="string"){if(parsed.length>786432)return null;try{parsed=JSON.parse(parsed)}catch(_e){return null}}if(!parsed||typeof parsed!=="object"||!responseHasMovieCoordinates(parsed,q,0,{left:1500}))return null;return identityScopedSalvageRows(parsed,base,await meta(q),q)}
function jsonUrls(value,base,depth,out,seen){depth=depth||0;out=out||[];seen=seen||{};if(depth>4||out.length>=c.maxPages*3)return out;if(typeof value==="string"){var v=s(value);if(!v||v.length>1200)return out;if(/^(?:https?:\/\/|\/)/i.test(v)||/(?:embed|player|watch|stream|source|server|episode|movie|film|anime|\.m3u8|\.mpd|\.mp4)/i.test(v)){var u=abs(v,base);if(u&&!bad(u)&&!seen[u]){seen[u]=1;out.push(u)}}return out}if(Array.isArray(value)){for(var i=0;i<value.length&&out.length<c.maxPages*3;i++)jsonUrls(value[i],base,depth+1,out,seen);return out}if(value&&typeof value==="object"){var keys=Object.keys(value);for(var j=0;j<keys.length&&out.length<c.maxPages*3;j++)jsonUrls(value[keys[j]],base,depth+1,out,seen)}return out}
/* NIAKVIO_RECIPE_RESPONSE_IDENTITY_GATE: reuse captured JSON work/episode scope; preserve unlabelled/HTML fallback. */
function recipeCandidates(doc,m,q){if(!doc)return[];var base=doc.url||c.baseUrl+"/",rows=[],scopedRows=identityScopedSalvageRows(doc.body,base,m,q);if(scopedRows!==null){rows=scopedRows}else{var body=episodeScopedValue(doc.body,q,0);if(body&&typeof body==="object")rows=jsonUrls(body,base,0,[],{});else if(body)rows=urls(body,base)}rows=episodeFilter(Array.from(new Set(rows)),q);return rows.sort(function(a,b){return score(b,m,q)-score(a,m,q)}).slice(0,c.maxPages)}

/* NIAKVIO_SOURCE_OWNED_NAMED_READER_FANOUT_V1
   A React/Next.js provider's source selectors may exist only in the public
   shared app-layout chunk, not its server-rendered detail HTML. The curated
   current terminal is read from the Brain's address registry, never guessed
   from a media-host domain or a similarly named directory.
   Parse bounded URL constructors only; no remote code is evaluated and no
   iframe/HTTP 200 is a terminal-media success. All source-owned candidates
   are probed, up to 24, with max four concurrent network traversals. */
function sourceOwnedNamedReaderRows(code,q){
 var source=s(code).slice(0,262144),out=[],seen={};
 if(source.indexOf("streamingProvider:")<0||
    source.indexOf(',source:"tv"!==')<0)return [];
 var vars=source.match(/\bmedia_type:([A-Za-z_$][\w$]*),id:([A-Za-z_$][\w$]*),imdb_id:([A-Za-z_$][\w$]*)(?:,season:([A-Za-z_$][\w$]*),episode:([A-Za-z_$][\w$]*))?/);
 if(!vars)return[];
 var typeVar=vars[1],idVar=vars[2],imdbVar=vars[3],seasonVar=vars[4],episodeVar=vars[5];
 var lane=s(q.mediaType).toLowerCase(),episodic=lane==="tv"||lane==="anime";
 if(episodic&&(!seasonVar||!episodeVar))return[];
 var season=Number(q.season),episode=Number(q.episode);
 if(episodic&&(!Number.isInteger(season)||season<1||!Number.isInteger(episode)||episode<1))return[];
 function readString(text,pos){
  if(text.charAt(pos)!=='"')return null;
  var i=pos+1,value="";
  while(i<text.length){
   var ch=text.charAt(i);
   if(ch==="\\"){i+=2;continue}
   if(ch==='"')return{value:value,next:i+1};
   value+=ch;i++;
  }
  return null;
 }
 function readExpr(text,pos,stops){
  var i=pos,parts=[],first=readString(text,i);
  if(!first)return null;
  parts.push({literal:first.value});i=first.next;
  while(text.slice(i,i+8)===".concat("){
   i+=8;
   while(true){
    while(/\s/.test(text.charAt(i)))i++;
    var arg=readString(text,i);
    if(arg){parts.push({literal:arg.value});i=arg.next}
    else{
     var id=/^[A-Za-z_$][\w$]*/.exec(text.slice(i,i+80));
     if(!id)return null;
     parts.push({variable:id[0]});i+=id[0].length;
    }
    while(/\s/.test(text.charAt(i)))i++;
    var sep=text.charAt(i);
    if(sep===","){i++;continue}
    if(sep===")"){i++;break}
    return null;
   }
  }
  while(/\s/.test(text.charAt(i)))i++;
  if(stops.indexOf(text.charAt(i))<0)return null;
  return{parts:parts,next:i};
 }
 function render(parts){
  var value="";
  for(var i=0;i<parts.length;i++){
   var part=parts[i];
   if(part.literal!=null){value+=part.literal;continue}
   var name=part.variable,sub="";
   if(name===idVar){sub=s(q.tmdbId);if(!/^[1-9][0-9]{0,13}$/.test(sub))return ""}
   else if(name===imdbVar){sub=s(q.imdbId);if(!/^tt[0-9]{7,12}$/i.test(sub))return ""}
   else if(episodic&&name===seasonVar)sub=String(season);
   else if(episodic&&name===episodeVar)sub=String(episode);
   else return "";
   value+=sub;
  }
  return value;
 }
 var marker='source:"tv"!==',at=0;
 while((at=source.indexOf(marker,at))>=0&&out.length<48){
  var start=at;at+=marker.length;
  var typeMatch=/^([A-Za-z_$][\w$]*)\?/.exec(source.slice(at,at+80));
  if(!typeMatch)continue;
  var typeName=typeMatch[1];
  var titleStart=source.lastIndexOf('{title:"',start);
  if(titleStart<0||start-titleStart>140)continue;
  var titleRead=readString(source,titleStart+7);
  if(!titleRead||source.slice(titleRead.next,start)!==",")continue;
  var label=titleRead.value;
  if(!label||label.length>100||typeName!==typeVar||seen[label])continue;
  var movieExpr=readExpr(source,at+typeMatch[0].length,[":","}"]);
  if(!movieExpr)continue;
  var tvStart=movieExpr.next;
  if(source.charAt(tvStart)!==":")continue;
  var tvExpr=readExpr(source,tvStart+1,[",","}"]);
  if(!tvExpr)continue;
  var chosen=episodic?tvExpr:movieExpr;
  var url=render(chosen.parts);
  if(!url||bad(url))continue;
  try{var parsed=new URL(url);if(!parsed.hostname||parsed.username||parsed.password)continue}catch(_e){continue}
  seen[label]=1;
  out.push({label:label,url:url});
 }
 return out.length>=2?out:[];
}
/* A template, player iframe, .mp4 filename and 200 HTML are not proof.
   Every named-reader success needs a SECOND real media-response observation.
   Probe only 16 KiB, retaining no body, signed URL or cookie in memory. */
/* A source-owned MIME playlist is not a playable media terminal until
   an actual bounded child segment prefix has been fetched. */
async function namedReaderBytes(target,referer){
 if(!target||bad(target))return null;
 var abort=new AbortController(),timer=setTimeout(function(){try{abort.abort()}catch(_){}},c.timeoutMs);
 try{
  var headers=Object.assign({Range:"bytes=0-16383",Accept:"application/vnd.apple.mpegurl,application/dash+xml,video/*,application/octet-stream,*/*"},
   hdr(referer,target)),r=await g.fetch(target,{method:"GET",redirect:"follow",headers:headers,signal:abort.signal});
  if(!r||!r.ok||bad(s(r.url||target)))return null;
  var type=r.headers&&typeof r.headers.get==="function"?s(r.headers.get("content-type")):"";
  if(/text\/html|application\/(?:json|javascript)/i.test(type))return null;
  return{url:s(r.url||target),type:type,bytes:await prefixBytes(r,abort)};
 }catch(_e){return null}
 finally{clearTimeout(timer);try{abort.abort()}catch(_e){}}
}
function namedReaderSegmentBytes(bytes,kind){
 if(!bytes||bytes.length<12)return false;
 var tag=String.fromCharCode(bytes[4],bytes[5],bytes[6],bytes[7]);
 /* DASH WebM SegmentTemplate media chunks start with an EBML Cluster ID,
    unlike the separate initialization that starts with an EBML header.
    A Cluster is not a valid standalone initialization and is only accepted
    when a separately proved init segment has already been fetched. */
 if(kind==="dash-media"&&bytes[0]===0x1f&&bytes[1]===0x43&&bytes[2]===0xb6&&bytes[3]===0x75)return true;
 if(/^(?:ftyp|moof|moov|styp|mdat)$/.test(tag))return true;
 if(bytes.length>=377&&bytes[0]===71&&bytes[188]===71&&bytes[376]===71)return true;
 return /^(?:mp4-signature|ebml-signature|ogg-signature)$/.test(binaryProof(bytes));
}
function namedReaderSourceText(bytes){
 var out="";if(!bytes)return out;
 for(var i=0;i<bytes.length&&i<16384;i++)out+=String.fromCharCode(bytes[i]);
 return out;
}
function namedReaderManifestAttr(tag,name){
 var escaped=name.replace(/[^A-Za-z0-9_-]/g,""),m=s(tag).match(new RegExp("\\b"+escaped+"\\s*=\\s*([\"'])([^\"']{1,1000})\\1","i"));
 return m?s(m[2]):"";
}
function namedReaderManifestUrl(raw,base){
 raw=s(raw).replace(/&amp;/gi,"&");if(!raw||raw.length>1000||raw.indexOf("$")>=0)return"";
 var target=abs(raw,base);return target&&!bad(target)?target:"";
}
async function namedReaderManifestProof(mediaUrl,referer,type,firstBytes){
 var initial=namedReaderSourceText(firstBytes);
 if(/(?:mpegurl|\.m3u8?(?:[?#]|$))/i.test(type+" "+mediaUrl)){
  var text=initial,url=mediaUrl;
  for(var hop=0;hop<3;hop++){
   if(!/^\s*#EXTM3U/i.test(text))return"";
   var lines=text.split(/\r?\n/).map(function(x){return x.trim()}).filter(Boolean),next="";
   for(var i=0;i<lines.length;i++)if(/^#EXT-X-STREAM-INF:/i.test(lines[i])){
    for(var j=i+1;j<lines.length;j++)if(lines[j][0]!=="#"){next=lines[j];break}
    if(next)break;
   }
   if(next){
    var childUrl=namedReaderManifestUrl(next,url);
    if(!childUrl)return"";
    var child=await namedReaderBytes(childUrl,referer);if(!child)return"";
    url=child.url;text=namedReaderSourceText(child.bytes);continue;
   }
   var media="";
   for(var k=0;k<lines.length;k++)if(/^#EXTINF:/i.test(lines[k])){
    for(var m=k+1;m<lines.length;m++)if(lines[m][0]!=="#"){media=lines[m];break}
    if(media)break;
   }
   if(!media)return"";
   var segmentUrl=namedReaderManifestUrl(media,url);if(!segmentUrl)return"";
   var segment=await namedReaderBytes(segmentUrl,referer);
   return segment&&namedReaderSegmentBytes(segment.bytes)?"hls-segment-prefix":"";
  }
  return"";
 }
 if(/(?:dash\+xml|\.mpd(?:[?#]|$))/i.test(type+" "+mediaUrl)){
  if(!/(?:<MPD[\s>]|<\?xml[\s\S]{0,500}<MPD[\s>])/i.test(initial))return"";
  var template=(initial.match(/<SegmentTemplate\b[^>]{0,2000}>/i)||[])[0]||"",
      representation=(initial.match(/<Representation\b[^>]{0,2000}>/i)||[])[0]||"";
  if(!template)return"";
  var init=namedReaderManifestAttr(template,"initialization"),media=namedReaderManifestAttr(template,"media"),
      repId=namedReaderManifestAttr(representation,"id");
  if(!init||!media)return"";
  var num=Number(namedReaderManifestAttr(template,"startNumber")||1),time=(initial.match(/<S\b[^>]*\bt="(\d{1,15})"/)||[])[1]||"0";
  if(!Number.isSafeInteger(num)||num<0)return"";
  function expand(value){
   var v=value.replace(/\$RepresentationID\$/g,repId).replace(/\$Number(?:%0(\d+)d)?\$/g,function(_match,width){return width?String(num).padStart(Math.min(10,Number(width)),"0"):String(num)}).replace(/\$Time\$/g,time);
   return namedReaderManifestUrl(v,mediaUrl);
  }
  var initUrl=expand(init),mediaSegment=expand(media);
  if(!initUrl||!mediaSegment)return"";
  var initResponse=await namedReaderBytes(initUrl,referer),mediaResponse=await namedReaderBytes(mediaSegment,referer);
  return initResponse&&mediaResponse&&namedReaderSegmentBytes(initResponse.bytes)&&namedReaderSegmentBytes(mediaResponse.bytes,"dash-media")?"dash-segment-prefix":"";
 }
 return"";
}
async function verifyNamedReaderTerminal(row){
 var u=s(row&&row.url),ref=s(row&&row.referer)||c.baseUrl+"/";
 if(!u||bad(u))return null;
 var abort=new AbortController(),timer=setTimeout(function(){try{abort.abort()}catch(_e){}},Math.max(Number(c.timeoutMs)||9000,14000));
 try{
  var headers=Object.assign({Accept:"application/vnd.apple.mpegurl,application/dash+xml,video/*,application/octet-stream,*/*;q=0.5",
    Range:"bytes=0-16383"},hdr(ref,u));
  var response=await g.fetch(u,{method:"GET",redirect:"follow",headers:headers,signal:abort.signal});
  if(!response||!response.ok)return null;
  var resultUrl=s(response.url||u),type=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-type")):"";
  var disposition=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-disposition")):"";
  if(bad(resultUrl)||/(?:text\/html|application\/(?:json|javascript))/i.test(type))return null;
  /* HLS/DASH MIME alone cannot prove a reachable segment. Require a real
     segment prefix only on Brain-generated candidate readers; native rows
     remain untouched. */
  if(/(?:mpegurl|dash\+xml|\.m3u8?(?:[?#]|$)|\.mpd(?:[?#]|$))/i.test(type+" "+resultUrl)){
   var manifestBytes=await prefixBytes(response,abort);
   var terminal=await namedReaderManifestProof(resultUrl,ref,type,manifestBytes);
   if(!terminal){brainCausal("source_owned_named_reader_manifest_segment_unverified");return null}
   brainCausal("source_owned_named_reader_manifest_segment_verified");
   return{url:resultUrl,referer:ref,direct:true,proof:terminal};
  }
  /* A server-declared video MIME, filename or HTTP 206 is not playable
     authority by itself. A separate bounded byte prefix must identify an
     actual container or transport payload, never HTML with video/mp4 headers.
     HLS/DASH manifests were checked above, including the first segment. */
  var bytes=await prefixBytes(response,abort);
  if(!namedReaderSegmentBytes(bytes))return null;
  var signature=binaryProof(bytes)||"observed-transport-prefix";
  return{url:resultUrl,referer:ref,direct:true,proof:signature};
 }catch(_e){return null}
 finally{clearTimeout(timer);try{abort.abort()}catch(_e){}}
}
/* Work identity belongs to the provider-owned page that offers readers,
   NOT to the independent CDN/video host. The request TMDB ID and an IMDb
   crosswalk are verified against the page's own Next.js movie record, never
   merely a route parameter, image, title, player label or stream URL. */
function sourceOwnedMoviePageIdentity(page,root,q,m){
 if(!page||origin(s(page.url))!==root||!/text\/html/i.test(s(page.type)))return null;
 var lane=s(q.mediaType).toLowerCase(),episodic=lane==="tv"||lane==="anime";
 var route;
 try{route=new URL(s(page.url)).pathname.match(episodic?/^\/tv\/([1-9][0-9]{0,14})(?:-[a-z0-9-]+)?\/?$/i:/^\/movies\/([1-9][0-9]{0,14})(?:-[a-z0-9-]+)?\/?$/i)}catch(_e){return null}
 if(!route||route[1]!==s(q.tmdbId))return null;
 var raw=s(page.body);
 if(raw.length<150||raw.length>1572864)return null;
 /* An independently serialized source record is required. A reflected URL
    segment and a suggested link are not authority. */
 if(!/<script\b[^>]{0,600}type=["']application\/ld\+json["'][^>]*>[\s\S]{0,10000}"@type"\s*:\s*"Movie"/i.test(raw))return null;
 var decoded=raw.replace(/\\(["'])/g,"$1");
 if(!episodic){
  var record=/"id"\s*:\s*([1-9][0-9]{0,14})\s*,\s*"imdb_id"\s*:\s*(?:"(tt[0-9]{7,12})"|null)/gi,found;
  while((found=record.exec(decoded))!==null){
   if(found[1]!==s(q.tmdbId))continue;
   if(s(q.imdbId)&&(!found[2]||found[2].toLowerCase()!==s(q.imdbId).toLowerCase()))continue;
   return{tmdbId:found[1],imdbId:s(found[2]).toLowerCase(),mediaType:"movie"};
  }
  return null;
 }
 var season=Number(q.season),episode=Number(q.episode);
 if(!Number.isInteger(season)||season<1||!Number.isInteger(episode)||episode<1)return null;
 var labels=[],seen={};
 function addLabel(v){v=s(v).replace(/\s*\(\d{4}\)\s*$/,"");if(!v)return;var key=n(v);if(!key||seen[key])return;seen[key]=1;labels.push(key)}
 addLabel(q.title);addLabel(q.name);addLabel(q.label);
 if(m){addLabel(m.title);for(var ai=0;ai<(m.aliases||[]).length;ai++)addLabel(m.aliases[ai])}
 if(!labels.length)return null;
 var idRe=new RegExp('"id"\\s*:\\s*'+s(q.tmdbId)+'(?![0-9])','g'),hit;
 while((hit=idRe.exec(decoded))!==null){
  var window=decoded.slice(hit.index,hit.index+1400);
  if(!/"first_air_date"\s*:/.test(window)&&!/"number_of_seasons"\s*:/.test(window))continue;
  var nameMatch=/"name"\s*:\s*"([^"]{1,300})"/.exec(window);
  if(!nameMatch)continue;
  var sourceName=s(nameMatch[1]);
  if(!sourceName||labels.indexOf(n(sourceName))<0)continue;
  return{tmdbId:s(q.tmdbId),imdbId:"",mediaType:lane,season:season,episode:episode};
 }
 return null;
}
async function sourceOwnedMoviePage(root,q){
 if(!/^[1-9][0-9]{0,13}$/.test(s(q.tmdbId)))return null;
 /* Prefer the source site's actual TMDB-only route when supported. Official
    Nuvio requests can contain only the catalogue ID; a title/slug fetched
    from third-party metadata must NOT be required to reach readers. The HTTP
    route itself is never identity proof; the same verified page record gate
    applies to both the short route and slug fallbacks. Resolve the
    independently known IMDb crosswalk FIRST when possible: accepting a source
    page before a reachable TMDB/IMDb contradiction is checked would
    incorrectly authorize the wrong film's reader templates. */
 var lane=s(q.mediaType).toLowerCase(),episodic=lane==="tv"||lane==="anime";
 var routeName=episodic?"tv":"movies";
 var pageStarted=Date.now(),pageBudget=Math.max(8000,Math.min(16000,Number(c.timeoutMs||9000)*2));
 var m=await meta(q);
 var shortUrl=root+"/"+routeName+"/"+encodeURIComponent(q.tmdbId)+"?streaming=true";
 var direct=await req(shortUrl,false,root+"/");
 var shortProof=sourceOwnedMoviePageIdentity(direct,root,q,m);
 if(shortProof)return{page:direct,identity:shortProof};
 var labels=[m.title].concat(Array.isArray(m.aliases)?m.aliases:[]),seen={},count=0;
 for(var i=0;i<labels.length&&count<4;i++){
  if(Date.now()-pageStarted>pageBudget)break;
  var part=slug(labels[i]);if(!part||seen[part]||part.length>140)continue;
  seen[part]=1;count++;
  var url=root+"/"+routeName+"/"+encodeURIComponent(q.tmdbId)+"-"+part+"?streaming=true";
  var page=await req(url,false,root+"/");
  var siteProof=sourceOwnedMoviePageIdentity(page,root,q,m);
  if(siteProof)return{page:page,identity:siteProof};
 }
 return null;
}
/* An observed page identity proof travels with a working media row; a
   third-party player never has to provide or assert the film catalogue ID. */
function namedReaderStream(row,work){
 var value={name:c.providerName+" - "+s(row.readerLabel),
   title:c.providerName+" - "+s(work&&work.title),url:row.url,quality:"HD",
   headers:hdr(row.referer||c.baseUrl+"/",row.url),isDirect:true};
 var identity=row&&row.sourceOwnedPageIdentity;
 if(identity&&/^[1-9][0-9]{0,14}$/.test(s(identity.tmdbId))){
  var mediaType=s(identity.mediaType||"movie").toLowerCase();
  if(mediaType!=="movie"&&mediaType!=="tv"&&mediaType!=="anime")mediaType="movie";
  value.niakvioIdentityAuthority="source-owned-reader-page-tmdb-v1";
  value.niakvioIdentityMediaType=mediaType;
  value.niakvioIdentityTmdbId=s(identity.tmdbId);
  value.niakvioIdentitySourcePageMatched=true;
  if(/^tt[0-9]{7,12}$/i.test(s(identity.imdbId)))
   value.niakvioIdentityImdbId=s(identity.imdbId).toLowerCase();
  if(mediaType!=="movie"){
   value.niakvioIdentitySeason=Number(identity.season);
   value.niakvioIdentityEpisode=Number(identity.episode);
  }
  value.niakvioPresentationOnly=true;
 }
 return value;
}
async function sourceOwnedNamedReaderRecovery(q){
 var lane=s(q.mediaType).toLowerCase();
 if(!c.scriptedRequestMining||(lane!=="movie"&&lane!=="tv"&&lane!=="anime")||!Array.isArray(c.sourceReaderOrigins)||
    !c.sourceReaderOrigins.length)return[];
 if(lane!=="movie"){
  var season=Number(q.season),episode=Number(q.episode);
  if(!Number.isInteger(season)||season<1||!Number.isInteger(episode)||episode<1)return[];
 }
 var started=Date.now(),budget=Math.max(12000,Math.min(26000,Number(c.timeoutMs||9000)*3));
 function outOfTime(extra){return Date.now()-started>budget+Number(extra||0)}
 var rootsSeen={},roots=c.sourceReaderOrigins.slice(0,3),results=[];
 for(var ri=0;ri<roots.length;ri++){
  var root=origin(s(roots[ri]));if(!root||root==="null"||rootsSeen[root]||bad(root+"/"))continue;
  rootsSeen[root]=1;
  var sourcePage=await sourceOwnedMoviePage(root,q);
  if(!sourcePage){brainCausal("source_owned_named_reader_page_identity_unverified");continue}
  brainCausal("source_owned_named_reader_page_identity_verified");
  if(outOfTime(0))break;
  /* A source-owned movie record can carry its independently resolved IMDb
     crosswalk. Use it to construct IMDb-addressed named reader URLs when the
     optional TMDB external_ids call failed; never infer it from a player or
     overwrite a conflicting request IMDb (the page verifier rejects that). */
  if(!s(q.imdbId)&&/^tt[0-9]{7,12}$/i.test(s(sourcePage.identity.imdbId)))
   q.imdbId=s(sourcePage.identity.imdbId).toLowerCase();
  var landing=await req(root+"/",false,root+"/");
  if(!landing||origin(landing.url)!==root||!/text\/html/i.test(s(landing.type)))continue;
  var html=s(landing.body).slice(0,262144),assetUrls=[],seenAssets={},match;
  var scripts=/<script\b[^>]{0,1024}\bsrc\s*=\s*(["'])([^"']{1,800})\1/gi,scanned=0;
  while((match=scripts.exec(html))!==null&&scanned++<72&&assetUrls.length<2){
   var asset=abs(match[2],landing.url);
   // Static JS is not a playable media URL; nevertheless a same-origin,
   // explicitly linked script is safe to READ as inert source evidence.
   // bad() intentionally rejects .js for MEDIA traversal, so it must not
   // veto this distinct source-observation capability.
   if(!asset||seenAssets[asset]||origin(asset)!==root||
      !externalScriptOwned(asset,landing.url))continue;
   try{if(!/^\/_next\/static\/chunks\/app\/layout-[A-Za-z0-9._-]{6,120}\.js$/.test(new URL(asset).pathname))continue}
   catch(_e){continue}
   seenAssets[asset]=1;assetUrls.push(asset);
  }
  for(var ai=0;ai<assetUrls.length;ai++){
   if(outOfTime(0))break;
   var scriptDoc=await req(assetUrls[ai],false,landing.url);
   if(!scriptDoc||origin(scriptDoc.url)!==root||!/javascript|text\/plain/i.test(s(scriptDoc.type)))continue;
   var code=s(scriptDoc.body);
   if(code.length<100||code.length>262144)continue;
   var candidates=sourceOwnedNamedReaderRows(code,q);
   if(!candidates.length)continue;
   brainCausal("source_owned_named_reader_candidates");
   var limit=Math.min(candidates.length,c.maxReaderAttempts),ordered=new Array(limit),next=0;
   /* First make ONE bounded source-document request for EVERY named reader,
      before any rich iframe can exhaust the shared worker fetch budget.
      Cache even negative responses for this invocation; OFF players are not
      retried or repaired, but their existing authorized peer fallback remains.
      No media is announced until the ordinary terminal-byte verification. */
   var firstPass=new Array(limit),firstNext=0;
   async function probeReaderHead(){
    while(true){
     var index=firstNext++;if(index>=limit||outOfTime(0))return;
     brainCausal("source_owned_named_reader_attempted");
     var reader=candidates[index];
     firstPass[index]=reader&&!bad(reader.url)?await req(reader.url,false,landing.url):null;
    }
   }
   var firstWorkers=[];
   for(var fi=0;fi<Math.min(4,limit);fi++)firstWorkers.push(probeReaderHead());
   await Promise.all(firstWorkers);
   /* The cheapest reader first: a page with a concrete <video>/<source>
      transport URL must not be starved by early iframe-heavy (possibly OFF)
      siblings. Ranking is only scheduling evidence: no title/identity/media
      proof is promoted until verifyNamedReaderTerminal fetches real bytes. */
   var resolveOrder=[];
   function headMediaPriority(index){
    var doc=firstPass[index];if(!doc)return 0;
    if(doc.proof&&/^(?:mime|range|body|mp4-signature|hls-prefix|dash-prefix)$/.test(s(doc.proof)))return 30;
    var body=s(doc.body).slice(0,20000);
    if(/<(?:video|source)\b[^>]{0,800}\b(?:src|data-src)\s*=/i.test(body))return 20;
    if(/<iframe\b/i.test(body))return 5;
    return 1;
   }
   for(var ro=0;ro<limit;ro++)resolveOrder.push(ro);
   resolveOrder.sort(function(a,b){return headMediaPriority(b)-headMediaPriority(a)||a-b});
   async function worker(){
    while(true){
     var position=next++;
     if(position>=limit||outOfTime(4000))return;
     var index=resolveOrder[position];
     var reader=candidates[index];
     if(firstPass[index]===undefined&&outOfTime(0))continue;
     var readerScope={__niakNamedReaderRouteBudget:{remaining:c.maxReaderRouteVisits,reported:false},__niakDeadline:started+budget+5000};
     var hits=await resolve(reader.url,landing.url,0,readerScope,q,firstPass[index]);
     ordered[index]=[];
     for(var hi=0;hi<hits.length&&ordered[index].length<4;hi++){
      if(!hits[hi]||hits[hi].direct!==true||!hits[hi].proof)continue;
      var independentlyVerified=await verifyNamedReaderTerminal(hits[hi]);
      if(!independentlyVerified)continue;
      var row=Object.assign({},hits[hi],independentlyVerified,
       {readerLabel:reader.label,sourceOwnedPageIdentity:sourcePage.identity});
      ordered[index].push(row);
      brainCausal("source_owned_named_reader_terminal");
     }
    }
   }
   var workers=[];
   for(var wi=0;wi<Math.min(4,limit);wi++)workers.push(worker());
   await Promise.all(workers);
   for(var oi=0;oi<ordered.length;oi++){
    var accepted=ordered[oi]||[];
    for(var pi=0;pi<accepted.length&&results.length<c.maxEmbeds;pi++)results.push(accepted[pi]);
   }
   if(results.length)return unique(results).slice(0,c.maxEmbeds);
  }
 }
 return [];
}
async function recover(q,sourceReaderAlreadyAttempted){if(c.types.indexOf(q.mediaType)<0)return[];var m=await meta(q);if(!m.title)return[];q.__meta=m;if(c.sessionBootstrap)try{await req(c.baseUrl+"/",false,c.baseUrl+"/")}catch(_e){}var cand=[],directRank={},sl=slug(m.title),sharedSeen={},scriptBootstrapped=0;for(var i=0;i<c.directPaths.length;i++){var dp=c.directPaths[i],qm=s(q.mediaType).toLowerCase();if(/\{(?:season|episode)\}/i.test(dp)&&qm==="movie")continue;if(/(?:^|\/)(?:movie|movies|film|films)(?:\/|$)/i.test(dp)&&qm!=="movie")continue;if(/(?:^|\/)(?:tv|series)(?:\/|$)/i.test(dp)&&qm==="movie")continue;var du=abs(expandRoute(dp,q,m,sl,{}),c.baseUrl+"/");if(du){cand.push(du);directRank[du]=/\{(?:tmdbId|imdbId|id)\}/i.test(dp)?2:1}}var recipes=Array.isArray(c.requestRecipes)?c.requestRecipes.slice():[];recipes.sort(function(a,b){var ap=a&&a.streamProof?1:0,bp=b&&b.streamProof?1:0;if(ap!==bp)return bp-ap;var ar=s(a&&a.role),br=s(b&&b.role),order={player:0,source:1,api:2,episode:3,detail:4,search:5};return (order[ar]==null?9:order[ar])-(order[br]==null?9:order[br])});var bound={},executed={};for(var pass=0;pass<c.maxRecipePasses&&cand.length<c.maxPages*2;pass++){var progressed=false;for(var x=0;x<recipes.length&&cand.length<c.maxPages*2;x++){if(executed[x]||!bindingsReady(recipes[x],bound))continue;executed[x]=1;progressed=true;var rd=await requestRecipe(recipes[x],q,m,sl,bound);if(rd){collectRecipeBindings(rd,bound,m,q);cand=cand.concat(recipeCandidates(rd,m,q));
/* NIAKVIO_RECIPE_PLAYER_SCRIPT_BOOTSTRAP_V1
  A successful, explicitly owned player recipe can return its HTML directly.
  Its <script src> assets are otherwise treated as navigation candidates
  and never enter the static request miner (which only ran from resolve()).
  Inspect at most TWO response documents, only while the profile explicitly
  enables script mining. No foreign redirect receives script authority.
  Media is still verified by the ordinary resolve/probe and identity gates. */
if(scriptBootstrapped<2&&c.scriptedRequestMining&&
   (c.newStrategyId==="external_player_script_request_bootstrap_v1"||
    c.newStrategyId==="player_response_continuation_v1")&&
   typeof rd.body==="string"&&rd.body.length<=262144&&/<script\b/i.test(rd.body)){
  var playerRecipeOrigin=false;
  try{
    var currentPage=new URL(s(rd.url)),recipeOrigin=new URL(s(recipes[x].origin||c.baseUrl));
    playerRecipeOrigin=(
      currentPage.origin===recipeOrigin.origin||
      c.endpointOrigins.indexOf(currentPage.origin)>=0
    )&&externalScriptOwned(currentPage.toString(),currentPage.toString())
  }catch(_e){}
  if(playerRecipeOrigin){
    scriptBootstrapped++;
    var scriptDocs=await documentRequestBootstrap(rd.body,rd.url,q,recipes[x].origin||c.baseUrl+"/");
    for(var sd=0;sd<scriptDocs.length&&sd<6;sd++){
      var scriptDoc=scriptDocs[sd];
      if(!scriptDoc||!scriptDoc.url)continue;
      if(scriptDoc.proof&&mediaProof(scriptDoc.url,scriptDoc.type,"",scriptDoc.disposition))
        cand.push(scriptDoc.url);
      else cand=cand.concat(recipeCandidates(scriptDoc,m,q));
    }
  }
}
}}if(!progressed)break}var searchPaths=(c.searchPaths||[]).slice().sort(function(a,b){function r(p){p=s(p).toLowerCase();return /do=search|engine\/ajax\/search/.test(p)?0:/\/search\/|\/recherche\//.test(p)?2:1}return r(a)-r(b)});var searchTitles=c.aliasSearch&&Array.isArray(m.aliases)&&m.aliases.length?m.aliases.slice(0,6):[m.title],searchAttempts=0,searchLimit=Math.min(12,Math.max(1,c.maxPages));for(var st=0;st<searchTitles.length&&searchAttempts<searchLimit;st++){var searchTitle=s(searchTitles[st]);if(!searchTitle)continue;var searchMeta={title:searchTitle,year:m.year,aliases:m.aliases};var remaining=searchLimit-searchAttempts,reserved=Math.min(searchTitles.length-st-1,remaining-1),titleBudget=Math.max(1,remaining-reserved);for(var j=0;j<searchPaths.length&&j<titleBudget&&searchAttempts<searchLimit;j++){searchAttempts++;var u=abs(expandRoute(searchPaths[j],q,searchMeta,slug(searchTitle),bound),c.baseUrl+"/"),doc=await req(u,false,c.baseUrl+"/");if(doc&&doc.body){var titleScoped=contextualSearchUrls(doc.body,doc.url||u,m,q);if(titleScoped.length){for(var tsi=0;tsi<titleScoped.length;tsi++)directRank[titleScoped[tsi]]=Math.max(directRank[titleScoped[tsi]]||0,2)}var searchRows=titleScoped.length?titleScoped:titleScoped.identityContradiction?[]:episodeFilter(urls(doc.body,doc.url||u),q);cand=cand.concat(searchRows.sort(function(a,b){return score(b,m,q)-score(a,m,q)}).slice(0,c.maxPages));if(titleScoped.length)break;}}}if(c.dleLiveSearch&&!cand.length){for(var ds=0;ds<searchTitles.length&&ds<4;ds++){var dq=s(searchTitles[ds]);if(!dq)continue;var drows=episodeFilter(await dleLiveSearchUrls(dq),q).sort(function(a,b){return score(b,m,q)-score(a,m,q)});var dkept=0;for(var di=0;di<drows.length&&di<c.maxPages;di++){if(score(drows[di],m,q)>0){cand.push(drows[di]);dkept++}}if(dkept)break}}cand=Array.from(new Set(cand)).filter(Boolean).sort(function(a,b){return (directRank[b]||0)-(directRank[a]||0)||score(b,m,q)-score(a,m,q)}).slice(0,c.maxPages);var found=[];for(var k=0;k<cand.length&&found.length<c.maxEmbeds;k++){var r=await resolve(cand[k],c.baseUrl+"/",0,sharedSeen,q);found=found.concat(r)}if(!found.length&&!sourceReaderAlreadyAttempted&&c.scriptedRequestMining&&c.sourceReaderOrigins.length){var sourceReaders=await sourceOwnedNamedReaderRecovery(q);found=found.concat(sourceReaders)}return unique(found).slice(0,c.maxEmbeds).map(function(row,i){if(row.readerLabel)return namedReaderStream(row,m);var rowOut={name:c.providerName+(i?" #"+(i+1):""),title:c.providerName+" - "+m.title,url:row.url,quality:"HD",headers:hdr(row.referer||c.baseUrl+"/",row.url),isDirect:row.direct===true||media(row.url,"","")};if(row.dleIdentity&&/^[1-9][0-9]{0,14}$/.test(s(row.dleIdentity.tmdbId))){var dIdentityType=s(row.dleIdentity.mediaType).toLowerCase();if(dIdentityType==="movie"){rowOut.niakvioIdentityAuthority="source-owned-reader-page-tmdb-v1";rowOut.niakvioIdentityMediaType="movie";rowOut.niakvioIdentityTmdbId=s(row.dleIdentity.tmdbId);rowOut.niakvioIdentitySourcePageMatched=true;rowOut.niakvioPresentationOnly=true}else if((dIdentityType==="tv"||dIdentityType==="anime")&&Number.isInteger(Number(row.dleIdentity.season))&&Number(row.dleIdentity.season)>=0&&Number.isInteger(Number(row.dleIdentity.episode))&&Number(row.dleIdentity.episode)>=1){rowOut.niakvioIdentityAuthority="source-owned-reader-page-tmdb-v1";rowOut.niakvioIdentityMediaType=dIdentityType;rowOut.niakvioIdentityTmdbId=s(row.dleIdentity.tmdbId);rowOut.niakvioIdentitySeason=Number(row.dleIdentity.season);rowOut.niakvioIdentityEpisode=Number(row.dleIdentity.episode);rowOut.niakvioIdentitySourcePageMatched=true;rowOut.niakvioPresentationOnly=true}}return rowOut})}
function captureCandidate(u){if(!u||bad(u))return false;return playerScore(u,c.baseUrl+"/")>=120}
function requestHeader(init,name){var h=init&&init.headers;if(!h)return"";name=s(name).toLowerCase();try{if(typeof h.get==="function")return s(h.get(name)||h.get(name[0].toUpperCase()+name.slice(1)))}catch(_e){}if(Array.isArray(h)){for(var i=0;i<h.length;i++){var row=h[i];if(Array.isArray(row)&&s(row[0]).toLowerCase()===name)return s(row[1])}return""}if(typeof h==="object"){var keys=Object.keys(h);for(var j=0;j<keys.length;j++)if(s(keys[j]).toLowerCase()===name)return s(h[keys[j]])}return""}
function capturedRows(rows){return unique(rows).slice(0,c.maxEmbeds).map(function(row,i){return{name:c.providerName+" Captured"+(i?" #"+(i+1):""),title:c.providerName+" Captured Player",url:row.url,quality:"HD",headers:hdr(row.referer||c.baseUrl+"/",row.url),isDirect:row.direct===true||media(row.url,"","")}})}
async function salvageRuntimeResponses(docs,q){if(!Array.isArray(docs)||!docs.length)return[];var m=await meta(q),cand=[],seen={},out=[];for(var i=0;i<docs.length&&i<12;i++){var doc=docs[i]||{},body=doc.body,base=s(doc.url)||c.baseUrl+"/",rows=[];
/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_START */
if(c.newStrategyId==="media_response_shape_inference_v1"){rows=responseShapeRows(body,base,m,q)}
else
/* NIAKVIO_RESPONSE_SHAPE_IDENTITY_CORRELATION_END */
{var scopedIdentityRows=identityScopedSalvageRows(body,base,m,q);if(scopedIdentityRows!==null){rows=scopedIdentityRows}else if(body&&typeof body==="object"){rows=jsonUrls(body,base,0,[],{})}else{var raw=s(body);try{rows=jsonUrls(JSON.parse(raw),base,0,[],{})}catch(_e){rows=urls(raw,base)}}}rows=episodeFilter(rows,q).sort(function(a,b){return score(b,m,q)-score(a,m,q)});for(var j=0;j<rows.length&&cand.length<c.maxPages*2;j++){var u=s(rows[j]);if(!u||seen[u])continue;seen[u]=1;cand.push({url:u,referer:base})}}for(var k=0;k<cand.length&&out.length<c.maxEmbeds;k++)out=out.concat(await resolve(cand[k].url,cand[k].referer,0,{},q));return unique(out).slice(0,c.maxEmbeds)}
/* NIAKVIO_OBSERVED_READER_HTML_SCRIPT_CAPTURE_V1
   The provider's *native* reader may fetch an opaque owned player page before
   returning zero rows. Route recovery never sees this response: captureCandidate
   requires lexical URL intent and requestRecipe does not own native fetches.
   Capture only bounded HTML via clone() during the original getStreams call,
   and compile same-origin static requests after the native reader has failed.
   No remote script is evaluated and no page body survives this invocation. */
/* Bounded reader HTML prefix: unlike rejecting >128 KiB pages outright,
   inspect the same first 128 KiB that the worker's responseStructure sees.
   Do not evaluate remote scripts, persist response bodies or consume the
   original response stream. Stream reading is bounded even for huge pages. */
/* NIAKVIO_OBSERVED_READER_INDEPENDENT_TAIL_SAMPLES_V1
   The structure observer checks both HTML head/tail. The executable reader
   must have the same bounded opportunity to inspect late script src tags.
   Independent fragments NEVER get concatenated: doing so could fabricate
   tags/imports across an unobserved gap. No address or HTML is persisted. */
async function observedReaderHtmlSamples(response){
 var clone=response.clone(),headLimit=131072,tailLimit=65536,readCap=524288;
 if(clone.body&&typeof clone.body.getReader==="function"&&typeof TextDecoder==="function"){
  var reader=clone.body.getReader(),decoder=new TextDecoder(),head="",tail="",chars=0,bytes=0,complete=false;
  try{
   while(bytes<readCap){
    var part=await reader.read();
    if(!part||part.done){complete=true;break}
    var chunk=part.value;if(!chunk||!chunk.byteLength)continue;
    var take=Math.min(chunk.byteLength,readCap-bytes);
    var piece=decoder.decode(chunk.subarray(0,take),{stream:true});
    bytes+=take;chars+=piece.length;
    if(head.length<headLimit)head+=(piece.slice(0,headLimit-head.length));
    tail=(tail+piece).slice(-tailLimit);
    if(take<chunk.byteLength)break;
   }
   if(complete){
    var last=decoder.decode();chars+=last.length;
    if(head.length<headLimit)head+=last.slice(0,headLimit-head.length);
    tail=(tail+last).slice(-tailLimit);
   }
  }finally{
   try{var cancelled=reader.cancel();if(cancelled&&typeof cancelled.catch==="function")cancelled.catch(function(){})}catch(_e){}
   try{reader.releaseLock()}catch(_e){}
  }
  if(!complete)return[head];
  return chars>131072?[head.slice(0,65536),tail]:[head];
 }
 var body=await clone.text();
 if(typeof body!=="string")return[];
 if(body.length>readCap)return[body.slice(0,headLimit)];
 return body.length>131072?[body.slice(0,65536),body.slice(-tailLimit)]:[body];
}
/* Separate ephemeral navigational player trust from provider ownership:
   a provider-owned Referer and explicit player path may authorize bounded
   same-origin script inspection on a reached third-party player page.
   This NEVER marks the external host provider-owned or grants media proof. */
/* An external player URL can be opaque; its lack of /embed or /watch
   is not evidence that the actual observed HTML is unrelated.
   Require a REAL explicit provider-owned request Referer and a source-owned
   static player/reader script in that precise HTML response before allowing
   third-party script mining. No foreign URL gains provider authority. */
function observedReaderHtmlProviderRefAnchored(u,ref){try{
 var a=new URL(s(u)),r=new URL(s(ref)),b=new URL(c.baseUrl);
 return a.origin!==b.origin&&c.endpointOrigins.indexOf(a.origin)<0&&
  (r.origin===b.origin||c.endpointOrigins.indexOf(r.origin)>=0)&&
  externalScriptOwned(a.toString(),a.toString())
}catch(_e){return false}}
function observedReaderHtmlOwned(u,ref,html){try{
 var a=new URL(s(u)),b=new URL(c.baseUrl);
 if(!externalScriptOwned(a.toString(),a.toString()))return false;
 if(a.origin===b.origin||c.endpointOrigins.indexOf(a.origin)>=0)return true;
 if(!observedReaderHtmlProviderRefAnchored(u,ref))return false;
 if(bootstrapPlayerPathIntent(a.pathname)||
    /(?:^|[\/._-])(?:player|stream|video|reader)(?:[\/._-]|$)/i.test(a.pathname))
   return true;
 /* Generic third-party HTML documents can contain a reader-named asset.
    Without a player path marker, require an opaque *instance* identifier
    rather than granting all /page or generic content URLs reader authority. */
 var leaf=a.pathname.split("/").filter(Boolean).pop()||"";
 if(!/^[A-Za-z0-9_-]{4,80}$/.test(leaf)||!/[0-9]/.test(leaf))return false;
 var body=typeof html==="string"&&html.length<=131072?html:"";
 if(!body)return false;
 var scripts=externalScriptUrls(body,a.toString());
 var strong=scripts.some(function(url){try{
  return /(?:^|[\/._-])(?:player|source|stream|video|hls|media|reader|resolver|embed)(?:[\/._-]|$)/i.test(new URL(url).pathname)
 }catch(_e){return false}});
 var markup=/<(?:video|source|iframe)\b/i.test(body)&&scripts.length>0;
 return strong||markup
}catch(_e){return false}}
/* NIAKVIO_OBSERVED_READER_STATIC_EMBED_HANDOFF_V1:
   Static DOM from the actually reached native reader, not unrelated script
   hints. Never evaluate scripts or treat an iframe URL as media proof. */
function readerStaticEmbeds(html,page){
 var source=s(html).slice(0,131072)
  .replace(/<!--[\s\S]*?(?:-->|$)/g,"")
  .replace(/<script\b[\s\S]*?(?:<\/script\b[^>]*>|$)/gi,""),
  re=/<(iframe|video|source)\b((?:"[^"]*"|'[^']*'|[^'">]){0,2048})>/gi,
  m,out=[],seen={},scanned=0;
 while((m=re.exec(source))!==null&&scanned++<24&&out.length<4){
  var raw=htmlAttr(m[2],"src")||htmlAttr(m[2],"data-src");
  if(!raw||raw.length>1024)continue;
  var url=abs(raw,page);if(!url||seen[url]||bad(url)||!externalScriptOwned(url,url))continue;
  try{
   var path=new URL(url).pathname+new URL(url).search;
   if(m[1].toLowerCase()==="iframe"&&!/(?:^|[\/._-])(?:embed|player|watch|play|stream|video|reader|source|e|v)(?:[\/?#._-]|$)/i.test(path))continue;
   seen[url]=1;out.push(url);
  }catch(_e){}
 }
 return out;
}
async function observedReaderScriptReplay(docs,q){
  var out=[],seen={},metaRow=null; for(var i=0;i<docs.length&&out.length<c.maxEmbeds;i++){
  var entry=docs[i];if(!entry||!observedReaderHtmlOwned(entry.url,entry.ref,entry.body))continue;brainCausal("observed_reader_html_selected");if(externalScriptUrls(entry.body,entry.url).length)brainCausal("observed_reader_script_candidates");else brainCausal("observed_reader_script_empty");
  /* Reader-owned Video.js source objects may contain opaque CDN paths.
     Probe the exact observed bytes, never accept a type label alone. */
  if(!out.length){
   var ownedTyped=typedHosterSources(entry.body,entry.url,q);
   for(var ti=0;ti<ownedTyped.length&&out.length<c.maxEmbeds;ti++){
    var witnessed=await probeOpaque(ownedTyped[ti],entry.url);
    if(!witnessed)continue;
    out.push({url:witnessed.url,referer:entry.url,direct:true,proof:witnessed.proof});
    brainCausal("typed_hoster_reader_terminal_probed");
   }
  }
  var responses=await documentRequestBootstrap(entry.body,entry.url,q,entry.ref);if(responses.length)brainCausal("observed_reader_bootstrap_docs");
  for(var j=0;j<responses.length&&out.length<c.maxEmbeds;j++){
   var response=responses[j];if(!response||!response.url)continue;
   var proof=s(response.proof)||mediaProof(response.url,response.type,response.body,response.disposition);
   if(proof&&proof!=="extension"){
    out.push({url:response.url,referer:entry.url,direct:true,proof:proof});
    continue;
   }
   if(metaRow===null)metaRow=await meta(q);
   var urlsToTry=recipeCandidates(response,metaRow,q);
   for(var k=0;k<urlsToTry.length&&out.length<c.maxEmbeds;k++){
    var url=urlsToTry[k];if(seen[url])continue;seen[url]=1;
    out=out.concat(await resolve(url,response.url,0,{},q));
   }
  }
  /* A source-owned iframe may lead to a terminal response without a script
     src. Require independently observed MIME/body proof, not URL extension. */
  if(!out.length&&c.newStrategyId==="external_player_script_request_bootstrap_v1"){
   var embeds=episodeFilter(readerStaticEmbeds(entry.body,entry.url),q);
   for(var ei=0;ei<embeds.length&&out.length<c.maxEmbeds;ei++){
    brainCausal("observed_reader_embedded_candidate");
    var reached=await resolve(embeds[ei],entry.url,0,{},q);
    for(var ri=0;ri<reached.length&&out.length<c.maxEmbeds;ri++){
     var hit=reached[ri];
     if(!hit||hit.direct!==true||!hit.proof||hit.proof==="extension")continue;
     out.push(hit);brainCausal("observed_reader_embedded_terminal");
    }
   }
  }
 }
 return unique(out).slice(0,c.maxEmbeds)
}
function install(o,k){if(!o||typeof o[k]!=="function")return false;var depth=o[k].__nuvioAdaptive?Number(o[k].__nuvioAdaptiveDepth||1):0;if(depth&&(!c.retainVerifiedPredecessor||depth!==1))return false;var old=o[k];var w=async function(){__DL=Date.now()+Math.max(2000,Math.min(45000,Number(c.callBudgetMs||30000)));BS={};BQ=0;var native=[],captured=[],capturedSeen={},runtimeDocs=[],observedReaderHtml=[],observedReaderHtmlSeen={},observedReaderHtmlInspected=0,originalFetch=g.fetch,self=this,callArgs=arguments,sourceFirstRows=null,sourceFirstQuery=null;
 /* Source-owned reader discovery must precede legacy Core delegates that may
    asynchronously supersede their own request token. Keep the results for
    this call and NEVER retry an OFF host just to gain an identity label. */
 if(c.scriptedRequestMining&&c.sourceReaderOrigins.length){
  var firstQuery=args(callArgs);
  if(/^(?:movie|tv|anime)$/.test(firstQuery.mediaType)){
   sourceFirstQuery=firstQuery;
   try{sourceFirstRows=await sourceOwnedNamedReaderRecovery(firstQuery)}catch(_e){sourceFirstRows=[]}
  }
 }
 if(typeof originalFetch==="function")g.fetch=async function(input,init){var requestRef=requestHeader(init,"referer"),u=inputUrl(input),ref=requestRef||c.baseUrl+"/",captureKey=u+"|"+ref;if(captureCandidate(u)&&!capturedSeen[captureKey]){capturedSeen[captureKey]=1;captured.push({url:u,referer:ref})}var response=await originalFetch.apply(this,arguments);
if(c.scriptedRequestMining&&response&&response.ok&&typeof response.clone==="function"&&observedReaderHtmlInspected<32){
 try{
  var observedUrl=s(response.url||u),observedType=response.headers&&typeof response.headers.get==="function"?s(response.headers.get("content-type")):"";

  if((observedReaderHtmlOwned(observedUrl,requestRef)||observedReaderHtmlProviderRefAnchored(observedUrl,requestRef))&&!observedReaderHtmlSeen[observedUrl]&&
     (!observedType||/(?:text\/html|application\/xhtml\+xml|text\/plain)/i.test(observedType))){
    observedReaderHtmlInspected++;
   var observedTexts=await observedReaderHtmlSamples(response),observedAccepted=false;
   for(var oi=0;oi<observedTexts.length&&oi<2;oi++){
   var observedText=observedTexts[oi];
   if(typeof observedText==="string"&&observedText.length<=131072&&/<script\b/i.test(observedText)&&observedReaderHtmlOwned(observedUrl,requestRef,observedText)){
    observedAccepted=true;

    /* NIAKVIO_OBSERVED_READER_PAGE_PRIORITY_V1:
       Keep just the three strongest same-origin HTML response documents.
       Native readers commonly fetch several generic pages before their
       actual player. A first-three queue loses the only useful script.
       Score only static, source-owned script URLs and generic path intent.
       The score does not confer any terminal-media or identity proof. */
    var knownScripts=externalScriptUrls(observedText,observedUrl),pageScore=0;
    for(var pi=0;pi<knownScripts.length&&pi<4;pi++){
     var scriptPath="";
     try{scriptPath=new URL(knownScripts[pi]).pathname.toLowerCase()}catch(_e){}
     pageScore+=2;
     if(/(?:^|[\/._-])(?:player|source|stream|video|hls|media|reader|resolver|embed)(?:[\/._-]|$)/.test(scriptPath))pageScore+=12;
     else if(/(?:^|[\/._-])(?:app|main|bundle|chunk|chunks)(?:[\/._-]|$)/.test(scriptPath))pageScore+=3;
     if(/(?:^|[\/._-])(?:analytics|vendor|ads?|cookie|tracking|polyfill)(?:[\/._-]|$)/.test(scriptPath))pageScore-=5;
    }
    try{if(bootstrapPlayerPathIntent(new URL(observedUrl).pathname))pageScore+=10}catch(_e){}
    observedReaderHtml.push({url:observedUrl,body:observedText,score:pageScore,ref:requestRef||""});
    observedReaderHtml.sort(function(a,b){return b.score-a.score});
    if(observedReaderHtml.length>3)observedReaderHtml.pop();
   }
   }
   if(observedAccepted)observedReaderHtmlSeen[observedUrl]=1;
  }
 }catch(_e){}
}
if(c.runtimeResponseSalvage&&response&&response.ok&&runtimeDocs.length<12&&typeof response.clone==="function"){try{var copy=response.clone(),type=copy.headers&&typeof copy.headers.get==="function"?s(copy.headers.get("content-type")):"";if(/(?:json|text|javascript|xml|html)/i.test(type)||!type){var body=await copy.text();if(body&&body.length<=786432)runtimeDocs.push({url:s(copy.url||u),type:type,body:body,referer:ref})}}catch(_e){}}return response};var nativeTimedOut=false;try{native=await Promise.race([Promise.resolve().then(function(){return (c.skipLegacyBaseRuntime||c.newStrategyId==="identity_alias_search_traversal_v1")?[]:old.apply(self,callArgs)}).catch(function(){return []}),new Promise(function(res){var t=setTimeout(function(){nativeTimedOut=true;res([])},Math.max(6000,Math.min(15000,Number(c.timeoutMs||9000)+3000)));if(t&&typeof t.unref==="function")t.unref()})])}catch(_){}finally{if(typeof originalFetch==="function")g.fetch=originalFetch}var query=sourceFirstQuery||args(callArgs),normalized=await normalizeNative(native,query);
 /* An already-observed native source must not prevent enumerating other
    source-owned named readers. Preserve native result order/identity and only
    append independently terminal-verified readers, within the shared cap.
    Restrict this added fanout to explicitly curated movie origins. */
 if(normalized.length){
  if(c.scriptedRequestMining&&c.sourceReaderOrigins.length&&
     /^(?:movie|tv|anime)$/.test(query.mediaType)&&normalized.length<c.maxEmbeds){
   // The existing-native path did not previously call meta(), so its IMDb
   // coordinate must be populated before the 18-reader source fanout.
   var work=await meta(query),extras=sourceFirstRows!==null?sourceFirstRows:await sourceOwnedNamedReaderRecovery(query);
   if(extras.length){
    var named=extras.map(function(row){return namedReaderStream(row,work)});
    return unique(normalized.concat(named)).slice(0,c.maxEmbeds);
   }
  }
  return normalized;
 }
 if(sourceFirstRows&&sourceFirstRows.length){
  var earlyWork=await meta(query),earlyNamed=sourceFirstRows.map(function(row){return namedReaderStream(row,earlyWork)});
  return unique(earlyNamed).slice(0,c.maxEmbeds);
 }
 if(c.scriptedRequestMining&&observedReaderHtml.length){var observed=await observedReaderScriptReplay(observedReaderHtml,query);if(observed.length)return capturedRows(observed)}if(c.runtimeResponseSalvage&&runtimeDocs.length){var salvaged=await salvageRuntimeResponses(runtimeDocs,query);if(salvaged.length)return capturedRows(salvaged)}if(captured.length){var resolved=[];for(var ci=0;ci<captured.length&&resolved.length<c.maxEmbeds;ci++){var cap=captured[ci]||{};resolved=resolved.concat(await resolve(s(cap.url),s(cap.referer)||c.baseUrl+"/",0,{},query))}if(resolved.length)return capturedRows(resolved)}var r=nativeTimedOut?[]:await recover(query,sourceFirstRows!==null);var safeNative=Array.isArray(native)?native.filter(function(row){var u=row&&s(row.url);return !!u&&!U[u]&&!bad(u)}):[];return r.length?r:safeNative};w.__nuvioAdaptive=true;w.__nuvioAdaptiveDepth=depth+1;o[k]=w;return true}
/* Keep the published Core global entrypoint untouched when CommonJS is
    available. Earlier Core layers may deliberately make both entrypoints the
    SAME function: replacing global with the new decorator reenters the Core
    request-token owner and aborts its in-flight source discovery. */
 var ok=false;
 try{if(typeof module!=="undefined"&&module.exports)ok=install(module.exports,"getStreams")}catch(_){}
 try{if(!ok&&g&&typeof g.getStreams==="function")install(g,"getStreams")}catch(_){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''.replace("MARKER_PLACEHOLDER", marker).replace("CONFIG_PLACEHOLDER", serialized)
    return text.rstrip() + "\n" + javascript.lstrip()
