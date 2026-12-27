#!/usr/bin/env python3
"""Project provider stream facts into one Core-wide structured contract.

This layer is provider-agnostic and is applied to every reconstructed provider before
presentation. It extracts only facts already present in a stream row/legacy text and
never changes playback URL, headers or provider identity.

Presentation may intentionally mirror/replace a few legacy UI fields for Nuvio clients.
STREAM_FACTS therefore preserves provider-owned originals first so presentation is
lossless at the structured-data boundary. Normalized facts remain available under their
canonical fields while precise provider values survive under stable source* fields.
"""
from __future__ import annotations

import hashlib
from typing import Any

from provider_patch_blocks import has_managed_fix, replace_managed_fix, strip_legacy_iife

MARKER = "NUVIO_GLOBAL_STREAM_FACTS_V1"
MANAGED_FIX_ID = "CORE.STREAM_FACTS.V1"


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    marker = f"{MARKER}:{hashlib.sha256(b'global-facts-v1').hexdigest()[:12]}"
    if not has_managed_fix(text, MANAGED_FIX_ID):
        text = strip_legacy_iife(text, f"/* {marker} */")
    wrapper = r'''
/* MARKER_PLACEHOLDER */
;(function(g){"use strict";
function s(v){return String(v==null?"":v).trim()}
function meaningful(v){var x=s(v);return x&&!/^(?:unknown|inconnue?|n\/?a|null|undefined|none|-+)$/i.test(x)}
function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
/* NUVIO_STREAM_QUALITY_RECOVERY_V2 */
/* NUVIO_STREAM_SOURCE_METADATA_PRESERVATION_V2 */
function urlFacts(row){var u=s(row&&row.url);if(!u)return"";try{u=decodeURIComponent(u)}catch(_e){}return u.replace(/[?#&=/_\.\-]+/g," ")}
function blob(row){return [row&&row.name,row&&row.title,row&&row.size,row&&row.description,row&&row.quality,row&&row.resolution,row&&row.height,row&&row.width,row&&row.label,row&&row.language,row&&row.codec,row&&row.audio,row&&row.sourceType,row&&row.releaseType,row&&row.format,row&&row.hdr,row&&row.videoTech,row&&row.bitDepth,row&&row.subtitles,row&&row.sourceLabel,row&&row.filename,urlFacts(row)].map(s).join(" ")}
function qualityFromHeight(height){var h=Number(height||0);if(h>=4000)return"4320p";if(h>=2000)return"2160p";if(h>=1350)return"1440p";if(h>=900)return"1080p";if(h>=650)return"720p";if(h>=550)return"576p";if(h>=450)return"480p";if(h>=330)return"360p";if(h>=220)return"240p";return""}
function measuredQuality(row){
  if(row&&row.adaptive===true)return"Adaptive";
  var raw=row&&(row.measuredHeight||row.actualHeight||row.probeHeight||row.videoHeight||row.height);
  if(Number(raw)>0){var q=qualityFromHeight(raw);if(q)return q}
  var res=s(row&&(row.measuredResolution||row.actualResolution||row.resolution)),rm=res.match(/(\d{2,5})\s*[xX×]\s*(\d{2,5})/);
  if(rm){var rq=qualityFromHeight(rm[2]);if(rq)return rq}
  return"";
}
function quality(row,b){
  var measured=measuredQuality(row);if(measured)return measured;
  if(meaningful(row&&row.quality)){
    var v=s(row.quality);
    if(/^adaptive$/i.test(v))return"Adaptive";
    if(/^540p$/i.test(v))return"480p";
    if(/^(?:4k|2160p)$/i.test(v))return"2160p";
    if(/^4320p$/i.test(v))return"4320p";
    if(/^(?:1440|1080|1080i|720|576|480|360|240)p?$/i.test(v))return v.toLowerCase();
    return"";
  }
  return"";
}
function language(row,b){if(meaningful(row.language))return s(row.language);var u=b.toUpperCase();if(/\bMULTI(?:[- ]?AUDIO|LANG(?:UE)?S?)?\b/.test(u))return"Multi";if(/\bDUAL(?:[- ]?AUDIO)?\b/.test(u))return"Dual Audio";if(/\bVOSTFR\b/.test(u))return"VOSTFR";if(/\bVFQ\b/.test(u))return"VFQ";if(/\bVFF\b/.test(u))return"VFF";if(/\bVF\b/.test(u))return"VF";if(/\bVO\b/.test(u))return"VO";return""}
function codec(row,b){if(meaningful(row.codec))return s(row.codec);var u=b.toUpperCase();if(/\b(?:HEVC|H[ ._-]?265|X265)\b/.test(u))return"HEVC";if(/\bAV1\b/.test(u))return"AV1";if(/\bVP9\b/.test(u))return"VP9";if(/\b(?:AVC|H[ ._-]?264|X264)\b/.test(u))return"AVC";return""}
function audio(row,b){if(meaningful(row.audio))return s(row.audio);var u=b.toUpperCase(),ch="",m=u.match(/\b(7\.1|5\.1|2\.1|2\.0)\b/);if(m)ch=" "+m[1];if(/\b(?:ATMOS|DOLBY ATMOS)\b/.test(u))return"Dolby Atmos"+ch;if(/\bTRUE[ ._-]?HD\b/.test(u))return"TrueHD"+ch;if(/\b(?:E-?AC-?3|DDP|DD\+)\b/.test(u))return"E-AC3"+ch;if(/\bAC-?3\b/.test(u))return"AC3"+ch;if(/\bDTS[: ._-]?X\b/.test(u))return"DTS:X"+ch;if(/\bDTS[- ]?HD\b/.test(u))return"DTS-HD"+ch;if(/\bDTS\b/.test(u))return"DTS"+ch;if(/\bAAC\b/.test(u))return"AAC"+ch;return""}
function duration(row,b){if(typeof row.duration==="number"&&Number.isFinite(row.duration)&&row.duration>0)return row.duration>600?Math.round(row.duration/60):Math.round(row.duration);var direct=s(row.duration),m=direct.match(/(\d{1,4})\s*(?:min|minutes?)\b/i);if(m)return Number(m[1]);var x=b.match(/\b(\d{1,3})\s*(?:min|minutes?)\b/i);return x?Number(x[1]):0}
function sourceType(row,b){if(meaningful(row.sourceType))return s(row.sourceType);var u=b.toUpperCase();if(/\b(?:BLU[- ]?RAY|BDRIP|BRRIP|BDREMUX)\b/.test(u))return"BLU-RAY";if(/\bWEB[- .]?DL\b/.test(u))return"WEB-DL";if(/\bWEB[- .]?RIP\b/.test(u))return"WEBRIP";if(/\bHDTV\b/.test(u))return"HDTV";if(/\bDVD[- .]?RIP\b/.test(u))return"DVD RIP";return""}
function releaseType(row,b){if(meaningful(row.releaseType))return s(row.releaseType);return /\bREMUX\b/i.test(b)?"REMUX":""}
function formatType(row){if(meaningful(row.format))return s(row.format);var u=s(row.url).split(/[?#]/)[0].toLowerCase();if(/\.m3u8$/.test(u))return"HLS";if(/\.mpd$/.test(u))return"DASH";if(/\.mp4$/.test(u))return"MP4";if(/\.mkv$/.test(u))return"MKV";return""}
function keep(out,key,value,limit){if(meaningful(value)&&!meaningful(out[key]))out[key]=s(value).slice(0,limit);return out}
function preserveSource(row,out){keep(out,"sourceName",row.name,512);keep(out,"sourceTitle",row.title,512);keep(out,"sourceDescription",row.description,4096);keep(out,"sourceSize",row.size,256);keep(out,"sourceQuality",row.quality,128);keep(out,"sourceResolution",row.resolution,128);keep(out,"sourceLanguage",row.language,128);keep(out,"sourceCodec",row.codec,128);keep(out,"sourceAudio",row.audio,256);keep(out,"sourceTypeRaw",row.sourceType,128);keep(out,"releaseTypeRaw",row.releaseType,128);keep(out,"sourceFormat",row.format,128);return out}
function facts(row){if(!row||typeof row!=="object")return row;var out=preserveSource(row,Object.assign({},row)),b=blob(row),q=quality(row,b),l=language(row,b),c=codec(row,b),a=audio(row,b),d=duration(row,b),st=sourceType(row,b),rt=releaseType(row,b),f=formatType(row);if(q)out.quality=q;else if("quality" in out)try{delete out.quality}catch(_e){out.quality=""};if(measuredQuality(row)){var mh=Number(row.measuredHeight||row.actualHeight||row.probeHeight||row.videoHeight||row.height||0);if(mh>0){out.measuredHeight=mh;out.height=mh}if(row.resolution)out.resolution=s(row.resolution)}if(l)out.language=l;if(c)out.codec=c;if(a)out.audio=a;if(d)out.duration=d;if(st)out.sourceType=st;if(rt)out.releaseType=rt;if(f)out.format=f;return out}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalStreamFactsV1)return false;var native=o[k];var wrap=async function(){var v=await native.apply(this,arguments),x=slot(v);return x?rebuild(v,x,x.list.map(facts)):v};wrap.__nuvioGlobalStreamFactsV1=true;o[k]=wrap;return true}
var ok=false;try{if(typeof module!=="undefined"&&module.exports){ok=install(module.exports,"getStreams")||install(module.exports,"streams")}}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this);
'''.replace("MARKER_PLACEHOLDER", marker)
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={"revision": "global-facts-v2-measured-height"},
    )
