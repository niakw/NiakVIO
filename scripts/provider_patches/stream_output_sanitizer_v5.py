#!/usr/bin/env python3
"""Upgrade the stream sanitizer with generic playback repair.

The base sanitizer validates fetched content instead of trusting suffixes. This
layer keeps the UTF-8 BOM fix and adds two transport repairs that apply to every
provider using the sanitizer:

* a structurally valid HLS playlist that is missing only the mandatory #EXTM3U
  line is rebuilt as HLS instead of being discarded; relative playlist URIs are
  absolutized before the repaired manifest is handed to the native reader;
* HTML/JSON resolver pages are treated as indirect player responses, not media.
  A bounded resolver follows explicit video/source/iframe/file URLs and preserves
  the parent Referer/Origin for the resolved media. Generic HTML/error pages that
  do not resolve to media are still rejected.

No authentication, token, DRM or access-control bypass is attempted. Explicit
provider headers are preserved, and legacy ``stream.headers`` are mirrored into
Stremio/Nuvio ``behaviorHints.proxyHeaders.request`` so native readers actually
receive them.

Reapplication is deliberately supported: durable provider overrides may change
probe policy later. The repair marker is separate from the historical V5 marker
so already-published V5 providers are upgraded on their next materialization.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

try:
    from media_height_probe_js import MEDIA_HEIGHT_JS
except ModuleNotFoundError:
    import importlib.util as _ilu

    _mh_spec = _ilu.spec_from_file_location("media_height_probe_js", Path(__file__).with_name("media_height_probe_js.py"))
    if _mh_spec is None or _mh_spec.loader is None:
        raise
    _mh_module = _ilu.module_from_spec(_mh_spec)
    _mh_spec.loader.exec_module(_mh_module)
    MEDIA_HEIGHT_JS = _mh_module.MEDIA_HEIGHT_JS

ROOT = Path(__file__).resolve().parent
BASE_PATH = ROOT / "stream_output_sanitizer.py"
MARKER = "NUVIO_STREAM_OUTPUT_SANITIZER_UTF8_BOM_V5"
MARKER_COMMENT = f"/* {MARKER} */"
REPAIR_MARKER = "NUVIO_STREAM_OUTPUT_HLS_HTML_REPAIR_V7"
REPAIR_MARKER_COMMENT = f"/* {REPAIR_MARKER} */"


def _load_base_apply():
    spec = importlib.util.spec_from_file_location("stream_output_sanitizer_v4", BASE_PATH)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot import {BASE_PATH}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.apply


BASE_APPLY = _load_base_apply()


def _replace_once(text: str, old: str, new: str, label: str) -> str:
    if new in text:
        return text
    count = text.count(old)
    if count != 1:
        raise ValueError(f"stream sanitizer {label} hook count={count}")
    return text.replace(old, new, 1)


def apply(text: str, options: dict[str, Any] | None = None, **kwargs: Any) -> str:
    # Let V4 decide first. Its marker is content-addressed, so changed probe policy
    # still regenerates the underlying wrapper. The V7 repair marker, not the old
    # V5 marker, proves that all generic playback repairs are present.
    patched = BASE_APPLY(text, options=options, **kwargs)
    if patched == text and REPAIR_MARKER_COMMENT in text:
        return text

    patched = patched.replace(MARKER_COMMENT, "").replace(REPAIR_MARKER_COMMENT, "").rstrip()

    # UTF-8 BOM may arrive either as U+FEFF or as the mojibake byte sequence.
    source = 'replace(/^\\uFEFF/,"").trimStart()'
    target = 'replace(/^(?:\\uFEFF|\\u00EF\\u00BB\\u00BF)/,"").trimStart()'
    if target not in patched:
        if source not in patched:
            raise ValueError("stream sanitizer HLS normalization hook not found")
        patched = patched.replace(source, target, 1)

    old_headers = r'''  function headersFor(stream){
    var output={"Accept":"application/vnd.apple.mpegurl,application/x-mpegURL,application/dash+xml,video/*,*/*;q=0.8","Range":"bytes=0-4095"};
    var source=stream&&stream.headers;
    if(source&&typeof source==="object"){
      try{Object.keys(source).forEach(function(key){if(source[key]!=null)output[key]=String(source[key])})}catch(_e){}
    }
    return output;
  }
'''
    new_headers = r'''  function hasHeader(headers,name){
    if(!headers||typeof headers!=="object")return false;
    var wanted=String(name||"").toLowerCase(),keys=[];
    try{keys=Object.keys(headers)}catch(_e){}
    for(var i=0;i<keys.length;i++)if(String(keys[i]).toLowerCase()===wanted)return true;
    return false;
  }
  function proxyRequestHeaders(stream){
    try{
      var hints=stream&&stream.behaviorHints;
      var proxy=hints&&hints.proxyHeaders;
      return proxy&&proxy.request&&typeof proxy.request==="object"?proxy.request:null;
    }catch(_e){return null}
  }
  function ensureProxyRequest(stream){
    if(!stream||typeof stream!=="object")return null;
    if(!stream.behaviorHints||typeof stream.behaviorHints!=="object")stream.behaviorHints={};
    if(!stream.behaviorHints.proxyHeaders||typeof stream.behaviorHints.proxyHeaders!=="object")stream.behaviorHints.proxyHeaders={};
    if(!stream.behaviorHints.proxyHeaders.request||typeof stream.behaviorHints.proxyHeaders.request!=="object")stream.behaviorHints.proxyHeaders.request={};
    stream.behaviorHints.notWebReady=true;
    return stream.behaviorHints.proxyHeaders.request;
  }
  function setHeaderIfMissing(headers,key,value){
    if(!headers||value==null||String(value).trim()===""||hasHeader(headers,key))return;
    headers[key]=String(value);
  }
  function syncPlaybackHeaders(stream){
    if(!stream||typeof stream!=="object")return;
    var legacy=stream.headers&&typeof stream.headers==="object"?stream.headers:null;
    if(!legacy)return;
    var request=ensureProxyRequest(stream);
    try{Object.keys(legacy).forEach(function(key){if(legacy[key]!=null)setHeaderIfMissing(request,key,legacy[key])})}catch(_e){}
  }
  function ensurePlaybackHeaders(stream,referer){
    if(!stream||typeof stream!=="object"||!referer)return;
    var request=ensureProxyRequest(stream);
    if(!stream.headers||typeof stream.headers!=="object")stream.headers={};
    setHeaderIfMissing(request,"Referer",referer);
    setHeaderIfMissing(stream.headers,"Referer",referer);
    try{
      var origin=new URL(String(referer)).origin;
      setHeaderIfMissing(request,"Origin",origin);
      setHeaderIfMissing(stream.headers,"Origin",origin);
    }catch(_e){}
  }
  function headersFor(stream,referer){
    var output={"Accept":"application/vnd.apple.mpegurl,application/x-mpegURL,application/dash+xml,video/*,*/*;q=0.8","Range":"bytes=0-32767","User-Agent":"Mozilla/5.0"};
    var legacy=stream&&stream.headers;
    if(legacy&&typeof legacy==="object"){
      try{Object.keys(legacy).forEach(function(key){if(legacy[key]!=null)output[key]=String(legacy[key])})}catch(_e){}
    }
    var proxy=proxyRequestHeaders(stream);
    if(proxy){try{Object.keys(proxy).forEach(function(key){if(proxy[key]!=null)output[key]=String(proxy[key])})}catch(_e){}}
    if(referer){
      setHeaderIfMissing(output,"Referer",referer);
      try{setHeaderIfMissing(output,"Origin",new URL(String(referer)).origin)}catch(_e){}
    }
    return output;
  }
'''
    patched = _replace_once(patched, old_headers, new_headers, "header propagation")

    old_prefix = r'''  async function prefixBytes(response,controller){
    if(response.body&&typeof response.body.getReader==="function"){
      var reader=response.body.getReader();
      try{var chunk=await reader.read();return chunk&&chunk.value?chunk.value:new Uint8Array(0)}
      finally{try{await reader.cancel()}catch(_e){};try{controller.abort()}catch(_e){}}
    }
    var buffer=await response.arrayBuffer();
    try{controller.abort()}catch(_e){}
    return new Uint8Array(buffer.slice(0,4096));
  }
'''
    new_prefix = r'''  async function prefixBytes(response,controller){
    if(response.body&&typeof response.body.getReader==="function"){
      var reader=response.body.getReader(),chunks=[],total=0;
      try{
        while(total<32768){
          var chunk=await reader.read();
          if(!chunk||chunk.done)break;
          var value=chunk.value||new Uint8Array(0);
          if(!value.length)continue;
          if(total+value.length>32768)value=value.slice(0,32768-total);
          chunks.push(value);total+=value.length;
        }
        var output=new Uint8Array(total),offset=0;
        for(var i=0;i<chunks.length;i++){output.set(chunks[i],offset);offset+=chunks[i].length}
        return output;
      }finally{try{await reader.cancel()}catch(_e){};try{controller.abort()}catch(_e){}}
    }
    if(typeof response.arrayBuffer==="function"){
      var buffer=await response.arrayBuffer();
      try{controller.abort()}catch(_e){}
      return new Uint8Array(buffer.slice(0,32768));
    }
    // NuvioTV's QuickJS fetch Response is text/json-only. Preserve strict HLS
    // validation there without requiring TextEncoder (also absent on TV).
    if(typeof response.text==="function"){
      var text=String(await response.text()||""),length=Math.min(text.length,32768);
      var output=new Uint8Array(length);
      for(var i=0;i<length;i++)output[i]=text.charCodeAt(i)&255;
      try{controller.abort()}catch(_e){}
      return output;
    }
    try{controller.abort()}catch(_e){}
    return new Uint8Array(0);
  }
'''
    patched = _replace_once(patched, old_prefix, new_prefix, "bounded response preview")
    patched = patched.replace(
        'var end=Math.min(bytes.length,16384),out="";',
        'var end=Math.min(bytes.length,32768),out="";',
        1,
    )

    valid_anchor = "  function validHls(text){\n"
    helpers = r'''  function absoluteMediaUri(raw,baseUrl){
    var value=String(raw||"").trim();
    if(!value||value.charAt(0)==="#")return value;
    if(/^(?:data:|blob:|skd:|urn:)/i.test(value))return value;
    try{
      var base=String(baseUrl||""),resolved=new URL(value,base).toString();
      if(!/^(?:[a-z][a-z0-9+.-]*:)?\/\//i.test(value)){
        var b=new URL(base),u=new URL(resolved);
        if(b.search&&!u.search&&u.origin===b.origin)u.search=b.search;
        resolved=u.toString();
      }
      return resolved;
    }catch(_e){return value}
  }
  function normalizeHlsText(text,baseUrl){
    var value=String(text||"").replace(/^(?:\uFEFF|\u00EF\u00BB\u00BF)/,"").trimStart();
    if(/^\s*(?:<!doctype|<html|<body|\{|\[)/i.test(value))return null;
    var hadHeader=value.indexOf("#EXTM3U")===0;
    if(!hadHeader){
      if(!/(?:^|\n)#EXT-(?:X-[A-Z0-9-]+|INF)\s*[:]/i.test(value))return null;
      value="#EXTM3U\n"+value;
    }
    if(!validHls(value))return null;
    var lines=value.split(/\r?\n/);
    for(var i=0;i<lines.length;i++){
      var line=String(lines[i]||"");
      if(line.charAt(0)==="#"){
        lines[i]=line.replace(/URI=(["'])([^"']+)\1/gi,function(_all,quote,uri){return "URI="+quote+absoluteMediaUri(uri,baseUrl)+quote});
      }else if(line.trim()){
        lines[i]=absoluteMediaUri(line.trim(),baseUrl);
      }
    }
    return {text:lines.join("\n"),repaired:!hadHeader};
  }
  /* NUVIO_STREAM_QUALITY_RECOVERY_V2 */
  function meaningfulQuality(value){return !/^(?:|unknown|inconnue?|n\/?a|null|undefined|none|-+)$/i.test(String(value==null?"":value).trim())}
  function qualityFromHeight(height,width){var h=Number(height||0),w=Number(width||0);if(h>=4000||w>=7600)return"4320p";if(h>=2000||w>=3600)return"2160p";if(h>=1350)return"1440p";if(h>=900||w>=1800)return"1080p";if(h>=650||w>=1150)return"720p";if(h>=550)return"576p";if(h>=450||w>=800)return"480p";if(h>=330||w>=600)return"360p";if(h>=220||w>=400)return"240p";return""}
  /* MEDIA_HEIGHT_PLACEHOLDER */
  function hlsResolutions(text){
    var out={},arr=[],re=/RESOLUTION\s*=\s*(\d{2,5})\s*[xX]\s*(\d{2,5})/gi,m;
    while((m=re.exec(String(text||"")))!==null){var h=Number(m[2])||0;if(h&&!out[h]){out[h]=1;arr.push(h)}}
    return arr;
  }
  function hlsDimensions(text){
    var out=[],seen={},re=/RESOLUTION\s*=\s*(\d{2,5})\s*[xX]\s*(\d{2,5})/gi,m;
    while((m=re.exec(String(text||"")))!==null){var w=Number(m[1])||0,h=Number(m[2])||0,key=w+"x"+h;if(h&&!seen[key]){seen[key]=1;out.push({width:w,height:h})}}
    return out;
  }
  function dashDimensions(text){
    var best=null,re=/<Representation\b[^>]*>/gi,m;
    while((m=re.exec(String(text||"")))!==null){
      var tag=m[0],w=/\bwidth\s*=\s*["']?(\d{2,5})/i.exec(tag),h=/\bheight\s*=\s*["']?(\d{2,5})/i.exec(tag);
      var ww=w?Number(w[1])||0:0,hh=h?Number(h[1])||0:0;if(hh<=0)continue;
      var q=qualityFromHeight(hh,ww),rank=parseInt(q,10)||0,brank=best?parseInt(best.q,10)||0:-1;
      if(!best||rank>brank)best={width:ww,height:hh,q:q};
    }
    return best;
  }
  function qualityFromHls(text,url){
    var hs=hlsDimensions(text);
    if(hs.length>1)return"Adaptive";
    if(hs.length===1)return qualityFromHeight(hs[0].height,hs[0].width);
    if(/#EXT-X-STREAM-INF\s*:/i.test(String(text||"")))return"Adaptive";
    return"";
  }
  function recoverQuality(stream,text,url){
    if(!stream||typeof stream!=="object")return;
    var hs=hlsDimensions(text),q=qualityFromHls(text,url);
    if(hs.length>1||q==="Adaptive"){stream.quality="Adaptive";stream.adaptive=true;stream.qualityMeasured=true;return}
    if(q){stream.quality=q;return}
    if(!meaningfulQuality(stream.quality))try{delete stream.quality}catch(_e){}
  }
  function hlsPlayableUrl(raw){
    var u=String(raw||"");if(!u)return u;
    try{
      var x=new URL(u),p=x.pathname;
      if(!/(?:^|\.)goodstream\.cc$/i.test(x.hostname))return u;
      if(!/^\/(?:streamsvr|pl)\//i.test(p))return u;
      if(/\.[a-z0-9]{2,5}$/i.test(p))return u;
      x.pathname=p.replace(/\/+$/,"")+".m3u8";
      return x.toString();
    }catch(_e){return u}
  }
  async function fetchWithBudget(url,headers,limit,textMode,timeoutMs){
    if(typeof g.fetch!=="function")return null;
    var controller=typeof AbortController!=="undefined"?new AbortController():null;
    var timer=controller?setTimeout(function(){try{controller.abort()}catch(_e){}},timeoutMs||3500):null;
    try{
      var requestHeaders=Object.assign({},headers||{});
      if(!textMode)requestHeaders.Range="bytes=0-"+String(Math.max(1,limit)-1);
      var response=await g.fetch(url,{method:"GET",headers:requestHeaders,redirect:"follow",signal:controller?controller.signal:void 0});
      if(!response||!response.ok)return null;
      var contentType=String(response.headers&&response.headers.get?response.headers.get("content-type")||"":"").toLowerCase();
      var finalUrl=String(response.url||url||"");
      if(textMode){
        if(typeof response.text!=="function")return null;
        var text=String(await response.text()||"");
        if(!/^#EXTM3U/m.test(text))return null;
        return{text:text,url:finalUrl,contentType:contentType};
      }
      var bytes=null;
      if(typeof response.arrayBuffer==="function"){
        var raw=new Uint8Array(await response.arrayBuffer());
        bytes=raw.length>limit?raw.slice(0,limit):raw;
      }else if(typeof response.text==="function"){
        var value=String(await response.text()||""),n=Math.min(value.length,limit);
        bytes=new Uint8Array(n);for(var i=0;i<n;i++)bytes[i]=value.charCodeAt(i)&255;
      }
      return{bytes:bytes,url:finalUrl,contentType:contentType,image:false};
    }catch(_e){return null}
    finally{if(timer)clearTimeout(timer);try{if(controller)controller.abort()}catch(_e){}}
  }
  function firstHlsSegment(text,baseUrl){
    var lines=String(text||"").split(/\r?\n/);
    for(var i=0;i<lines.length;i++){var line=String(lines[i]||"").trim();if(line&&line.charAt(0)!=="#")return absoluteMediaUri(line,baseUrl)}
    return"";
  }
  function hlsVariants(text,baseUrl){
    var lines=String(text||"").split(/\r?\n/),out=[],pending=null;
    for(var i=0;i<lines.length;i++){
      var line=String(lines[i]||"").trim();
      if(/^#EXT-X-STREAM-INF\s*:/i.test(line)){var m=/RESOLUTION\s*=\s*(\d{2,5})\s*[xX]\s*(\d{2,5})/i.exec(line),bm=/AVERAGE-BANDWIDTH\s*=\s*(\d+)/i.exec(line)||/BANDWIDTH\s*=\s*(\d+)/i.exec(line);pending={width:m?Number(m[1])||0:0,height:m?Number(m[2])||0:0,bandwidth:bm?Number(bm[1])||0:0};continue}
      if(!line||line.charAt(0)==="#"||!pending)continue;
      out.push({url:absoluteMediaUri(line,baseUrl),width:pending.width,height:pending.height,bandwidth:pending.bandwidth});pending=null;
    }
    out.sort(function(a,b){var aq=parseInt(qualityFromHeight(a.height,a.width),10)||0,bq=parseInt(qualityFromHeight(b.height,b.width),10)||0;return (bq-aq)||((b.bandwidth||0)-(a.bandwidth||0))});return out;
  }
  function shortPlaylistPlaceholder(text){
    var value=String(text||"").replace(/^[\s\uFEFF]+/,"");
    if(!/^#EXTM3U/i.test(value))return false;
    var durations=[],re=/#EXTINF\s*:\s*([0-9]+(?:\.[0-9]+)?)/gi,m,total=0;
    while((m=re.exec(value))!==null){var n=Number(m[1]);if(Number.isFinite(n)&&n>0){durations.push(n);total+=n}}
    if(!durations.length)return false;
    var finite=/#EXT-X-ENDLIST(?:\s|$)/i.test(value)||/#EXT-X-PLAYLIST-TYPE\s*:\s*VOD\b/i.test(value);
    var configured=Number(config.minVodDurationSeconds),minimum=Number.isFinite(configured)&&configured>=0?configured:60;
    if(minimum<=0)return false;
    if(finite)return total>0&&total<minimum;
    if(/#EXT-X-(?:PROGRAM-DATE-TIME|SERVER-CONTROL|PART|SKIP)\s*:/i.test(value))return false;
    return durations.length<=3&&total>0&&total<Math.min(minimum,30);
  }
  async function hlsKeyProof(text,baseUrl,headers){
    var lines=String(text||"").match(/#EXT-X-KEY\s*:[^\r\n]*/gi)||[],proved=0;
    for(var i=0;i<lines.length;i++){
      var line=lines[i],mm=line.match(/METHOD\s*=\s*([^,\s]+)/i),method=String(mm&&mm[1]||"").trim().toUpperCase();
      if(!method||method==="NONE")continue;
      var um=line.match(/URI\s*=\s*"([^"]+)"|URI\s*=\s*'([^']+)'|URI\s*=\s*([^,\s]+)/i),raw=String(um&&(um[1]||um[2]||um[3])||"").trim();
      if(!raw||/^skd:/i.test(raw))return"invalid";
      var keyUrl=absoluteMediaUri(raw,baseUrl);if(!/^https?:\/\//i.test(keyUrl))return"invalid";
      if(typeof g.fetch!=="function")return"unknown";
      var controller=typeof AbortController!=="undefined"?new AbortController():null,timer=controller?setTimeout(function(){try{controller.abort()}catch(_e){}},3000):null;
      try{
        var keyHeaders=Object.assign({},headers||{});keyHeaders.Range="bytes=0-255";
        var response=await g.fetch(keyUrl,{method:"GET",headers:keyHeaders,redirect:"follow",signal:controller?controller.signal:void 0});
        if(!response)return"unknown";
        if(!response.ok)return"invalid";
        var ct=String(response.headers&&response.headers.get?response.headers.get("content-type")||"":"").toLowerCase();
        if(/text\/html|application\/(?:json|xml)/i.test(ct))return"invalid";
        var bytes=null;
        if(typeof response.arrayBuffer==="function")bytes=new Uint8Array(await response.arrayBuffer());
        else if(typeof response.text==="function")bytes=new TextEncoder().encode(String(await response.text()||""));
        if(!bytes||!bytes.length)return"invalid";
        var head="";try{head=new TextDecoder("utf-8").decode(bytes.slice(0,48))}catch(_e){}
        if(/^\s*(?:<!doctype|<html|\{|\[)/i.test(head))return"invalid";
        proved++;
      }catch(_e){return"unknown"}
      finally{if(timer)clearTimeout(timer);try{if(controller)controller.abort()}catch(_e){}}
    }
    return proved?"valid":"none";
  }
  async function measureMediaPlaylist(stream,text,baseUrl,headers){
    if(shortPlaylistPlaceholder(text))return false;
    var keyState=await hlsKeyProof(text,baseUrl,headers);if(keyState==="invalid")return false;
    if(!/#EXTINF\s*:|#EXT-X-PART\s*:|#EXT-X-MAP\s*:/i.test(String(text||"")))return true;
    var dim={width:0,height:0},sawImage=false;
    function applyDim(d){
      if(!d)return false;
      if(d.image&&!d.video){sawImage=true;return false}
      if(Number(d.height)>0){
        dim=d;stream.height=Number(d.height);stream.measuredHeight=Number(d.height);
        if(Number(d.width)>0){stream.width=Number(d.width);stream.measuredWidth=Number(d.width);stream.resolution=Number(d.width)+"x"+Number(d.height)}
        stream.qualityMeasured=true;
        if(!stream.adaptive){var mq=qualityFromHeight(Number(d.height),Number(d.width));if(mq)stream.quality=mq}
        return true;
      }
      return false;
    }
    var mapRe=/#EXT-X-MAP\s*:[^\r\n]*/gi,mapLine,initUrl="";
    while((mapLine=mapRe.exec(String(text||"")))!==null){
      var um=mapLine[0].match(/URI\s*=\s*"([^"]+)"|URI\s*=\s*'([^']+)'|URI\s*=\s*([^,\s]+)/i);
      if(um&&(um[1]||um[2]||um[3])){initUrl=absoluteMediaUri(um[1]||um[2]||um[3],baseUrl);break}
    }
    if(initUrl){
      var initGot=await fetchWithBudget(initUrl,headers,65536,false,3500);
      if(initGot&&initGot.bytes&&initGot.bytes.length)applyDim(probeMediaDimensions(initGot.bytes));
    }
    if(!(Number(dim.height)>0)){
      var segment=firstHlsSegment(text,baseUrl);
      if(segment){
        var got=await fetchWithBudget(segment,headers,65536,false,3500);
        if(got){
          if(!got.bytes||!got.bytes.length){if(/^image\//i.test(String(got.contentType||"")))sawImage=true}
          else applyDim(probeMediaDimensions(got.bytes));
        }
      }
    }
    if(Number(dim.height)>0)return true;
    if(sawImage)return false;
    return true;
  }
  async function measureHlsPlaylist(stream,text,baseUrl,headers){
    var variants=hlsVariants(text,baseUrl),externalAudio=false,mediaRe=/#EXT-X-MEDIA\s*:[^\r\n]*/gi,mediaLine;
    while((mediaLine=mediaRe.exec(String(text||"")))!==null){if(/\bTYPE\s*=\s*["']?AUDIO["']?(?:\s*,|$)/i.test(mediaLine[0])&&/\bURI\s*=\s*["'][^"']+/i.test(mediaLine[0]))externalAudio=true}
    var audioGroup=/^#EXT-X-MEDIA\s*:[^\n]*TYPE\s*=\s*AUDIO/im.test(String(text||"")),adaptive=variants.length>1||audioGroup;
    if(variants.length){
      var resolutions=[],qualities=[],matrix=[],best=null,seenQ={},seenR={};
      for(var vi=0;vi<variants.length;vi++){
        var v=variants[vi];if(!v||!v.url)continue;
        var vq=qualityFromHeight(v.height,v.width),vres=v.width&&v.height?v.width+"x"+v.height:"",vrank=parseInt(vq,10)||0,brank=best?parseInt(best.q,10)||0:-1;
        if(vq&&!seenQ[vq]){seenQ[vq]=1;qualities.push(vq)}
        if(vres&&!seenR[vres]){seenR[vres]=1;resolutions.push(vres)}
        matrix.push({url:v.url,quality:vq,resolution:vres,width:v.width||0,height:v.height||0,bandwidth:v.bandwidth||0});
        if(!best||vrank>brank||(vrank===brank&&(v.bandwidth||0)>(best.bandwidth||0)))best={q:vq,res:vres,width:v.width||0,height:v.height||0,bandwidth:v.bandwidth||0};
      }
      stream.hlsMasterVariantCount=variants.length;stream.hlsMasterQualities=qualities;stream.hlsMasterResolutions=resolutions;stream.hlsMasterVariantMatrix=matrix;stream.hlsMasterExternalAudio=externalAudio;
      if(best){if(best.q)stream.hlsMasterMaxQuality=best.q;if(best.res)stream.hlsMasterMaxResolution=best.res;if(best.bandwidth)stream.hlsMasterMaxBandwidth=best.bandwidth}
      stream.adaptive=adaptive;
      if(adaptive){stream.quality="Adaptive";stream.qualityMeasured=true}
      var chosen=variants[0];if(!chosen||!chosen.url)return true;
      var sub=await fetchWithBudget(chosen.url,headers,32768,true,3500);
      if(!sub)return true;
      var subOk=await measureMediaPlaylist(stream,sub.text,sub.url,headers);
      if(subOk===false)return false;
      if(adaptive){stream.quality="Adaptive";stream.adaptive=true;stream.qualityMeasured=true}
      else{
        var q=Number(stream.measuredHeight)>0?qualityFromHeight(stream.measuredHeight,stream.measuredWidth||(best&&best.width)):qualityFromHeight(chosen.height,chosen.width);
        if(q){stream.quality=q;stream.qualityMeasured=Number(stream.measuredHeight)>0}
      }
      return true;
    }
    var mediaOk=await measureMediaPlaylist(stream,text,baseUrl,headers);
    if(mediaOk===false)return false;
    if(adaptive){stream.quality="Adaptive";stream.adaptive=true;stream.qualityMeasured=true}
    return true;
  }
  function repairedHlsUrl(text){
    return "data:application/vnd.apple.mpegurl;charset=utf-8,"+encodeURIComponent(String(text||""));
  }
  function looksHtml(text,contentType){
    return /text\/html|application\/xhtml\+xml/i.test(String(contentType||""))||/^\s*(?:<!doctype|<html|<head|<body)/i.test(String(text||""));
  }
  function looksJson(text,contentType){
    return /application\/(?:json|[^;]+\+json)/i.test(String(contentType||""))||/^\s*[\[{]/.test(String(text||""));
  }
  function mediaCandidatesFromPayload(text,baseUrl){
    var value=String(text||"").replace(/\\\//g,"/").replace(/&amp;/gi,"&").replace(/\\u0026/gi,"&"),rows=[],seen=Object.create(null);
    function push(raw,allowOpaque){
      var candidate=String(raw||"").trim().replace(/^['"]|['"]$/g,"");
      if(!candidate||candidate.length>4096)return;
      candidate=absoluteMediaUri(candidate,baseUrl);
      if(!candidate||candidate===baseUrl||blocked(candidate)||seen[candidate])return;
      var path="";try{path=new URL(candidate).pathname.toLowerCase()}catch(_e){}
      var embedLike=/\/(?:embed|e|player|watch)(?:[-/]|$)/i.test(path);
      if(!allowOpaque&&!directExtension(candidate)&&!embedLike)return;
      seen[candidate]=1;rows.push({url:candidate,direct:isDirect(null,candidate)?0:1});
    }
    var match,re=/<(?:video|source|iframe)\b[^>]*?\b(?:src|data-src)\s*=\s*["']([^"']+)["']/gi;
    while((match=re.exec(value))!==null)push(match[1],true);
    re=/(?:["']?(?:file|src|source|url)["']?\s*[:=]\s*)["']([^"']+)["']/gi;
    while((match=re.exec(value))!==null)push(match[1],true);
    re=/https?:\/\/[^\s"'<>\\]+/gi;
    while((match=re.exec(value))!==null)push(match[0],false);
    rows.sort(function(a,b){return a.direct-b.direct});
    return rows.slice(0,16).map(function(row){return row.url});
  }
'''
    helpers = helpers.replace("  /* MEDIA_HEIGHT_PLACEHOLDER */", MEDIA_HEIGHT_JS)
    if helpers not in patched:
        if valid_anchor not in patched:
            raise ValueError("stream sanitizer HLS helper anchor not found")
        patched = patched.replace(valid_anchor, helpers + valid_anchor, 1)

    patched = _replace_once(
        patched,
        "  async function probe(stream,url){\n",
        "  async function probeResolved(stream,url,depth,referer){\n",
        "recursive probe",
    )
    patched = patched.replace(
        'headers:headersFor(stream),redirect:"follow",signal:controller.signal',
        'headers:headersFor(stream,referer),redirect:"follow",signal:controller.signal',
        1,
    )

    old_hls = r'''      if(/(?:\.m3u8?)(?:[?#]|$)/i.test(url)||/(?:\.m3u8?)(?:[?#]|$)/i.test(finalUrl)||/(?:mpegurl|vnd\.apple)/.test(contentType)||/^\s*#EXTM3U/i.test(text)){
        if(!validHls(text))return false;
        markDirect(stream,finalUrl);
        return true;
      }
'''
    new_hls = r'''      if(/(?:\.m3u8?)(?:[?#]|$)/i.test(url)||/(?:\.m3u8?)(?:[?#]|$)/i.test(finalUrl)||/(?:mpegurl|vnd\.apple)/.test(contentType)||/^\s*#EXT(?:M3U|-(?:X-[A-Z0-9-]+|INF)\s*:)/i.test(text)){
        var hls=normalizeHlsText(text,finalUrl);
        if(!hls)return false;
        recoverQuality(stream,hls.text,finalUrl);
        var delimited=await measureHlsPlaylist(stream,hls.text,finalUrl,headersFor(stream,referer));
        if(delimited===false)return false;
        if(hls.repaired){
          stream.url=repairedHlsUrl(hls.text);
          if(!stream.type)stream.type="hls";
          if(!stream.mimeType)stream.mimeType="application/vnd.apple.mpegurl";
          stream.isDirect=true;
        }else{
          var playable=hlsPlayableUrl(finalUrl);
          markDirect(stream,playable);
          if(playable!==finalUrl){if(!stream.type)stream.type="hls";if(!stream.mimeType)stream.mimeType="application/vnd.apple.mpegurl";stream.isDirect=true}
        }
        syncPlaybackHeaders(stream);
        return true;
      }
'''
    patched = _replace_once(patched, old_hls, new_hls, "generic HLS repair")

    direct_anchor = "      if(/(?:\\.mpd)(?:[?#]|$)/i.test(url)"
    direct_probe = r'''      var directDim=probeMediaDimensions(bytes);
      if(directDim&&!directDim.image&&Number(directDim.height)>0&&(directDim.video||directDim.ts||Number(directDim.width)>0)){
        stream.height=Number(directDim.height);stream.measuredHeight=Number(directDim.height);stream.qualityMeasured=true;
        if(Number(directDim.width)>0)stream.resolution=Number(directDim.width)+"x"+Number(directDim.height);
        var directQ=qualityFromHeight(Number(directDim.height));if(directQ)stream.quality=directQ;
      }
'''
    patched = _replace_once(patched, direct_anchor, direct_probe + direct_anchor, "direct media height measurement")

    old_dash = r'''      if(/(?:\.mpd)(?:[?#]|$)/i.test(url)||/(?:\.mpd)(?:[?#]|$)/i.test(finalUrl)||/application\/dash\+xml/.test(contentType)||/^\s*(?:<\?xml[\s\S]{0,300})?<MPD[\s>]/i.test(text)){
        if(!validDash(text))return false;
        markDirect(stream,finalUrl);
        return true;
      }
'''
    new_dash = r'''      if(/(?:\.mpd)(?:[?#]|$)/i.test(url)||/(?:\.mpd)(?:[?#]|$)/i.test(finalUrl)||/application\/dash\+xml/.test(contentType)||/^\s*(?:<\?xml[\s\S]{0,300})?<MPD[\s>]/i.test(text)){
        if(!validDash(text))return false;
        var dashQ=dashDimensions(text);
        if(dashQ&&Number(dashQ.height)>0){
          stream.height=Number(dashQ.height);stream.measuredHeight=Number(dashQ.height);stream.qualityMeasured=true;
          if(Number(dashQ.width)>0){stream.width=Number(dashQ.width);stream.measuredWidth=Number(dashQ.width);stream.resolution=Number(dashQ.width)+"x"+Number(dashQ.height)}
          var dq=qualityFromHeight(Number(dashQ.height),Number(dashQ.width));if(dq)stream.quality=dq;
        }
        markDirect(stream,finalUrl);
        return true;
      }
'''
    patched = _replace_once(patched, old_dash, new_dash, "DASH representation quality")

    old_text_reject = r'''      if(/(?:text\/html|application\/json|text\/plain)/.test(contentType)||/^\s*(?:<!doctype|<html|<body|\{|\[)/i.test(text))return false;
'''
    new_text_reject = r'''      if(looksHtml(text,contentType)||looksJson(text,contentType)){
        var candidates=mediaCandidatesFromPayload(text,finalUrl);
        if(depth<2&&candidates.length){
          ensurePlaybackHeaders(stream,finalUrl);
          for(var candidateIndex=0;candidateIndex<candidates.length;candidateIndex++){
            if(await probeResolved(stream,candidates[candidateIndex],depth+1,finalUrl))return true;
          }
        }
        return false;
      }
'''
    patched = _replace_once(patched, old_text_reject, new_text_reject, "indirect player resolution")
    patched = patched.replace(
        "      return bytes.length>0;\n",
        '      if(/^text\\//i.test(contentType))return false;\n      return bytes.length>0;\n',
        1,
    )

    install_anchor = "  function install(container,key){\n"
    probe_wrapper = '  async function probe(stream,url){return await probeResolved(stream,url,0,"")}\n'

    # Scope alias detection to the sanitizer wrapper itself. Provider code may
    # legitimately define the same helper text; that must never change how the
    # sanitizer builder materializes its own lexical function.
    sanitizer_start = patched.rfind("/* NUVIO_STREAM_OUTPUT_SANITIZER_V4:")
    install_pos = patched.find(install_anchor, sanitizer_start if sanitizer_start >= 0 else 0)
    if sanitizer_start < 0 or install_pos < 0:
        raise ValueError("stream sanitizer local install anchor not found")
    local_region = patched[sanitizer_start:install_pos]
    if probe_wrapper not in local_region:
        patched = patched[:install_pos] + probe_wrapper + patched[install_pos:]

    # Mirror legacy headers before ranking/probing so both the sanitizer and the
    # actual Nuvio reader use the same request contract.
    legacy_loop = "        var stream=result[i],url=urlOf(stream);\n"
    fail_closed_loop = "        var stream=rows[i],url=urlOf(stream);\n"
    playback_identity_loop = "        var stream=rows[i],url=urlOf(stream),identity=playbackKey(stream,url);\n"
    if playback_identity_loop in patched:
        patched = patched.replace(
            playback_identity_loop,
            "        var stream=rows[i];syncPlaybackHeaders(stream);var url=urlOf(stream),identity=playbackKey(stream,url);\n",
            1,
        )
    elif legacy_loop in patched:
        patched = patched.replace(
            legacy_loop,
            "        var stream=result[i];syncPlaybackHeaders(stream);var url=urlOf(stream);\n",
            1,
        )
    elif fail_closed_loop in patched:
        patched = patched.replace(
            fail_closed_loop,
            "        var stream=rows[i];syncPlaybackHeaders(stream);var url=urlOf(stream);\n",
            1,
        )
    elif "syncPlaybackHeaders(stream);var url=urlOf(stream);" not in patched:
        raise ValueError("stream sanitizer candidate loop anchor not found")

    return patched.rstrip() + f"\n{MARKER_COMMENT}\n{REPAIR_MARKER_COMMENT}\n"
