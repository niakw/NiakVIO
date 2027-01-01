#!/usr/bin/env python3
"""Shared NiakVIO stream presentation for every reconstructed provider.

Provider rows contribute technical facts only. Core enriches safe media context from
TMDB, keeps quality in the stream title, and owns the final four-line description:
media identity, duration/age, language, then remaining technical facts. Playback URL,
headers and opaque provider attributes are copied through untouched.
"""
from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

from provider_patch_blocks import has_managed_fix, replace_managed_fix

MARKER = "NUVIO_GLOBAL_STREAM_PRESENTATION_V1"
MANAGED_FIX_ID = "CORE.STREAM_PRESENTATION.V1"
FACTS_PATH = Path(__file__).with_name("global_stream_facts_v1.py")
IDENTITY_PATH = Path(__file__).with_name("global_stream_identity_v1.py")
PROVIDER_CATALOG_PATH = Path(__file__).resolve().parents[2] / "provider_catalog.json"
BADGE_CATALOG_PATH = Path(__file__).resolve().parents[2] / "assets" / "badge_catalog_v12_complete.json"
REVISION = "all-providers-client-projection-quality-height-v39"


def _apply_module(path: Path, module_name: str, text: str, context: dict[str, Any]) -> str:
    spec = importlib.util.spec_from_file_location(module_name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.apply(text, context=context)


def _apply_facts(text: str, context: dict[str, Any]) -> str:
    return _apply_module(FACTS_PATH, "nuvio_global_stream_facts_v1", text, context)


def _apply_identity(text: str, context: dict[str, Any]) -> str:
    return _apply_module(IDENTITY_PATH, "nuvio_global_stream_identity_v1", text, context)


def _provider_language_profile(provider_id: str) -> dict[str, str]:
    normalized = str(provider_id or "").strip().casefold()
    if not normalized:
        return {"mode": "vo", "fallback": "VO", "fallback_code": ""}
    try:
        payload = json.loads(PROVIDER_CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {"mode": "vo", "fallback": "VO"}
    for entry in payload.get("providers") or []:
        if not isinstance(entry, dict):
            continue
        scraper = entry.get("scraper") if isinstance(entry.get("scraper"), dict) else {}
        ids = {
            str(entry.get("canonicalId") or "").strip().casefold(),
            str(scraper.get("id") or "").strip().casefold(),
        }
        if normalized not in ids:
            continue
        languages = {
            str(value or "").strip().casefold()
            for value in (scraper.get("contentLanguage") or [])
            if str(value or "").strip()
        }
        projections = entry.get("projections") if isinstance(entry.get("projections"), dict) else {}
        vf = projections.get("vf") is True or "fr" in languages
        exact_languages = sorted(
            value for value in languages
            if __import__("re").fullmatch(r"[a-z]{2,3}(?:-[a-z0-9]{2,3})?", value)
        )
        return {
            "mode": "vf" if vf else "vo",
            "fallback": "VF" if vf else "VO",
            "fallback_code": exact_languages[0] if len(exact_languages) == 1 else "",
        }
    return {"mode": "vo", "fallback": "VO", "fallback_code": ""}


def _age_key(value: object) -> str:
    return "".join(ch for ch in str(value or "").strip().upper() if ch.isalnum())


def _age_badge_catalog() -> dict[str, Any]:
    """Compile the canonical v8 age badge catalogue into a tiny runtime lookup.

    The asset catalogue is the authority. Runtime keeps only sanitized ids and
    country/rating aliases; image paths remain UI-owned.
    """
    try:
        payload = json.loads(BADGE_CATALOG_PATH.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {"generic": {}, "byCountry": {}, "unique": {}, "count": 0}

    generic: dict[str, str] = {}
    by_country: dict[str, dict[str, str]] = {}
    rating_ids: dict[str, set[str]] = {}
    count = 0

    for row in payload.get("badges") or []:
        if not isinstance(row, dict):
            continue
        badge_id = str(row.get("id") or "").strip().casefold()
        if str(row.get("group") or "").strip().casefold() != "age-rating":
            continue
        if not badge_id.startswith("age-"):
            continue
        count += 1
        fallback = str(row.get("fallbackText") or row.get("text") or "").strip()
        name = str(row.get("name") or "").strip()

        # Generic age-N / age-all badges.
        suffix = badge_id[4:]
        if suffix == "all" or suffix.isdigit():
            for raw in (fallback, row.get("text"), suffix):
                key = _age_key(raw)
                if key:
                    generic[key] = badge_id
            continue

        region_label = name.split("·", 1)[0].strip().upper() if "·" in name else ""
        region_tokens = {
            token for token in (
                region_label,
                region_label.split()[0] if region_label else "",
                region_label.split("-", 1)[0] if region_label else "",
            )
            if token
        }
        # Catalogue-specific region aliases that TMDB expresses as ISO country.
        if region_label == "CA-QC":
            region_tokens.update({"CA", "QC"})
        if region_label == "US TV":
            region_tokens.add("US")

        raw_values = {
            str(row.get("fallbackText") or "").strip(),
            str(row.get("text") or "").strip(),
        }
        stripped_values: set[str] = set()
        for raw in list(raw_values):
            upper = raw.upper()
            stripped_values.add(raw)
            for prefix in sorted(region_tokens, key=len, reverse=True):
                if upper.startswith(prefix + " "):
                    stripped_values.add(raw[len(prefix):].strip())
        raw_values.update(stripped_values)

        # Some systems include the country prefix in the classification string
        # while TMDB provides it separately. Index both forms.
        for region in region_tokens:
            bucket = by_country.setdefault(region, {})
            for raw in raw_values:
                key = _age_key(raw)
                if not key:
                    continue
                bucket[key] = badge_id
                rating_ids.setdefault(key, set()).add(badge_id)

    unique = {
        key: next(iter(ids))
        for key, ids in rating_ids.items()
        if len(ids) == 1
    }
    labels = {
        str(row.get("id") or "").strip().casefold(): str(row.get("fallbackText") or row.get("text") or "").strip()
        for row in (payload.get("badges") or [])
        if isinstance(row, dict)
        and str(row.get("group") or "").strip().casefold() == "age-rating"
        and str(row.get("id") or "").strip().casefold().startswith("age-")
    }
    return {
        "generic": dict(sorted(generic.items())),
        "byCountry": {key: dict(sorted(value.items())) for key, value in sorted(by_country.items())},
        "unique": dict(sorted(unique.items())),
        "labels": dict(sorted(labels.items())),
        "count": count,
    }


def _strip_existing(text: str) -> str:
    start = text.find(f"/* {MARKER}:")
    if start < 0:
        return text
    call = text.find('})(typeof globalThis!=="undefined"?globalThis:this,', start)
    end = text.find(");", call) if call >= 0 else -1
    if call < 0 or end < 0:
        raise ValueError("unterminated global stream presentation wrapper")
    return (text[:start] + text[end + 2 :]).rstrip()


def apply(text: str, options: dict[str, Any] | None = None, **kwargs: Any) -> str:
    context = kwargs.get("context") if isinstance(kwargs.get("context"), dict) else {}
    # In clean Provider v3, STREAM_FACTS and STREAM_IDENTITY are separate owned
    # Core Lego composed explicitly by apply_provider_overrides. Keep legacy
    # standalone application behavior for non-v3 callers/tests only.
    clean_v3 = (
        text.count("/* BEGIN NIAKVIO_PROVIDER */") == 1
        and text.count("/* END NIAKVIO_PROVIDER */") == 1
    )
    if not clean_v3:
        text = _apply_facts(text, context)
        text = _apply_identity(text, context)
    cfg = dict(options or {})
    provider_id = str(context.get("provider_id") or "").strip().casefold()
    language_profile = _provider_language_profile(provider_id)
    payload = {
        "providerId": provider_id,
        "providerLanguageMode": language_profile["mode"],
        "languageFallback": language_profile["fallback"],
        "languageFallbackCode": language_profile.get("fallback_code", ""),
        "tmdbCoreCapabilityRequired": True,
        "tmdbTimeoutMs": max(350, min(int(cfg.get("tmdb_timeout_ms", 1200)), 2500)),
        "ageBadgeCatalog": _age_badge_catalog(),
        "implementationRevision": REVISION,
    }
    serialized = json.dumps(payload, separators=(",", ":"))
    marker = f"{MARKER}:{hashlib.sha256(serialized.encode()).hexdigest()[:12]}"
    if not has_managed_fix(text, MANAGED_FIX_ID):
        text = _strip_existing(text)

    wrapper = r'''
/* MARKER_PLACEHOLDER */
;(function(g,c){"use strict";
function s(v){return String(v==null?"":v).trim()}
function meaningful(v){var x=s(v);return x&&!/^(?:unknown|inconnue?|n\/?a|null|undefined|none|-+)$/i.test(x)}
function uniq(a){var o=[];(a||[]).forEach(function(v){if(v&&o.indexOf(v)<0)o.push(v)});return o}
function slot(v){if(Array.isArray(v))return{key:null,list:v};if(v&&typeof v==="object"){for(var i=0;i<3;i++){var k=["streams","results","data"][i];if(Array.isArray(v[k]))return{key:k,list:v[k]}}}return null}
function rebuild(v,x,list){if(x.key===null)return list;var o=Object.assign({},v);o[x.key]=list;return o}
function streamPayload(v){var x=slot(v);if(x&&x.list&&x.list.length){var r=x.list[0];return !!(r&&typeof r==="object"&&(typeof r.url==="string"||r.url&&typeof r.url==="object"))}return false}
function asciiJson(v){var out="",n;for(var i=0;i<v.length;i++){n=v.charCodeAt(i);out+=n>127?"\\u"+("0000"+n.toString(16)).slice(-4):v.charAt(i)}return out}
function installJvmSafeStreamStringify(){try{var j=g&&g.JSON?g.JSON:(typeof JSON!=="undefined"?JSON:null);if(!j||typeof j.stringify!=="function"||j.stringify.__nuvioJvmSafeStreamStringify)return;var native=j.stringify;var wrapped=function(value,replacer,space){var raw=native.call(j,value,replacer,space);return typeof raw==="string"&&streamPayload(value)?asciiJson(raw):raw};wrapped.__nuvioJvmSafeStreamStringify=true;wrapped.__nuvioOriginal=native;j.stringify=wrapped}catch(_e){}}
function req(a){var f=a[0],q=f&&typeof f==="object"&&!Array.isArray(f)?Object.assign({},f):{tmdbId:f,mediaType:a[1],season:a[2],episode:a[3]};q.tmdbId=s(q.tmdbId||q.id||f).replace(/^tmdb:/i,"").split(":")[0];q.mediaType=s(q.mediaType||q.type||a[1]||"movie").toLowerCase();q.title=s(q.title||q.name||q.label);q.year=Number(q.year||0)||0;q.season=Number(q.season||a[2]||0)||0;q.episode=Number(q.episode||a[3]||0)||0;return q}
function urlFacts(r){var u=s(r&&r.url);if(!u)return"";try{u=decodeURIComponent(u)}catch(_e){}return u.replace(/[?#&=/_\\.\-]+/g," ")}
function obj(v){return v&&typeof v==="object"&&!Array.isArray(v)?v:null}
function firstObj(xs){for(var i=0;i<xs.length;i++){var x=obj(xs[i]);if(x)return x}return{}}
function firstArr(xs){for(var i=0;i<xs.length;i++)if(Array.isArray(xs[i])&&xs[i].length)return xs[i];return[]}
function firstVal(rows,keys){for(var i=0;i<rows.length;i++){var row=rows[i];if(!row)continue;for(var j=0;j<keys.length;j++){var v=row[keys[j]];if(v!==undefined&&v!==null&&s(v)!=="")return v}}return null}
function enrichPlayerFacts(r){if(!r||typeof r!=="object")return r;var out=Object.assign({},r),containers=[r.mediaInfo,r.media_info,r.playerInfo,r.player_info,r.playbackInfo,r.playback_info,r.probeInfo,r.probe_info,r.technicalInfo,r.technical_info,r.mediaMetadata,r.media_metadata].map(obj).filter(Boolean),video=firstObj([r.videoInfo,r.video_info,r.video].concat(containers.map(function(x){return x.videoInfo||x.video_info||x.video}))),audioRows=firstArr([r.audioTracks,r.audio_tracks,r.availableAudioTracks,r.available_audio_tracks].concat(containers.map(function(x){return x.audioTracks||x.audio_tracks}))),audio=firstObj([r.audioInfo,r.audio_info,r.audio].concat(containers.map(function(x){return x.audioInfo||x.audio_info||x.audio})).concat([audioRows[0]])),subs=firstArr([r.subtitleTracks,r.subtitle_tracks,r.subtitles,r.extCaptions,r.captions].concat(containers.map(function(x){return x.subtitleTracks||x.subtitle_tracks||x.subtitles})));function set(k,v){if(!meaningful(out[k])&&v!==undefined&&v!==null&&s(v)!=="")out[k]=v}set("codec",firstVal([video],["codec","codecName","videoCodec","video_codec"]));set("width",firstVal([video],["width","videoWidth","video_width","displayWidth"]));set("height",firstVal([video],["height","videoHeight","video_height","displayHeight"]));if(!meaningful(out.resolution)&&Number(out.width)>0&&Number(out.height)>0)out.resolution=Math.round(Number(out.width))+"x"+Math.round(Number(out.height));set("videoBitrate",firstVal([video],["videoBitrate","video_bitrate","bitrate","bitRate","bit_rate","bandwidth"]));set("audioCodec",firstVal([audio],["audioCodec","audio_codec","codec","codecName"]));set("audioChannels",firstVal([audio],["audioChannels","audio_channels","channels","channelCount","channel_count","channelLayout"]));set("audioSampleRate",firstVal([audio],["audioSampleRate","audio_sample_rate","sampleRate","sample_rate","samplingRate","sampling_rate"]));var playerAudioLanguage=firstVal([audio],["language","lang","languageCode","language_code","name","label"]);set("audioLanguage",playerAudioLanguage);if(!Array.isArray(out.audioTracks)&&audioRows.length)out.audioTracks=audioRows;else if(!Array.isArray(out.audioTracks)&&meaningful(playerAudioLanguage))out.audioTracks=[{language:playerAudioLanguage,codec:firstVal([audio],["audioCodec","audio_codec","codec","codecName"]),channels:firstVal([audio],["audioChannels","audio_channels","channels","channelCount","channel_count","channelLayout"]),sampleRate:firstVal([audio],["audioSampleRate","audio_sample_rate","sampleRate","sample_rate","samplingRate","sampling_rate"])}];if(!Array.isArray(out.subtitleTracks)&&subs.length)out.subtitleTracks=subs;return out}
function blob(r){return [r&&r.name,r&&r.title,r&&r.size,r&&r.description,r&&r.quality,r&&r.resolution,r&&r.height,r&&r.width,r&&r.label,r&&r.language,r&&r.codec,r&&r.videoCodec,r&&r.audio,r&&r.audioCodec,r&&r.audioChannels,r&&r.channels,r&&r.audioSampleRate,r&&r.sampleRate,r&&r.frameRate,r&&r.fps,r&&r.sourceType,r&&r.releaseType,r&&r.format,r&&r.type,r&&r.mimeType,r&&r.hdr,r&&r.videoTech,r&&r.bitDepth,r&&r.subtitles,r&&r.sourceLabel,r&&r.filename,r&&r.edition,r&&r.releaseGroup,r&&r.release_group,r&&r.videoBitrate,r&&r.bitrate,r&&r.container,r&&r.encode,r&&r.indexer,r&&r.network,urlFacts(r)].map(s).join(" ")}
/* historical token FULL[ ._-]?HD|FHD is intentionally not used to infer quality anymore */
function qualityFromDimensionsP(w,h){w=Number(w||0);h=Number(h||0);if(h>=4000||w>=7600)return"4320p";if(h>=2000||w>=3600)return"2160p";if(h>=1350)return"1440p";if(h>=900||w>=1800)return"1080p";if(h>=650||w>=1150)return"720p";if(h>=550)return"576p";if(h>=450||w>=800)return"480p";if(h>=330||w>=600)return"360p";if(h>=220||w>=400)return"240p";return""}
function qualityFromHeightP(h,w){return qualityFromDimensionsP(w,h)}
function qualityValueP(v){v=s(v);if(/^adaptive$/i.test(v))return"";if(/^540p$/i.test(v))return"480p";if(/^(?:4k|2160p)$/i.test(v))return"2160p";if(/^(?:4320|1440|1080|1080i|720|576|480|360|240)p?$/i.test(v))return v.toLowerCase();return""}
function quality(r){
  var bestQ="",bestRank=0,sawMaster=false;
  function consider(w,h){w=Number(w||0);h=Number(h||0);if(w<=0&&h<=0)return;var q=qualityFromDimensionsP(w,h),n=parseInt(q,10)||0;if(n>bestRank){bestRank=n;bestQ=q}}
  function considerText(v){v=s(v);if(!v)return;var m=/\d{2,5}\s*[xX×]\s*(\d{2,5})/.exec(v);if(m){consider(Number(m[1])||0,Number(m[2])||0);return}var q=/\b(4320|2160|1440|1080|720|576|540|480|360|240)P?\b/i.exec(v);if(q)consider(0,Number(q[1])||0)}
  var hm=Array.isArray(r&&r.hlsMasterResolutions)?r.hlsMasterResolutions:[],masterCount=0;
  for(var qi=0;qi<hm.length;qi++)if(s(hm[qi])){sawMaster=true;masterCount++}
  for(var qr=0;qr<hm.length;qr++)considerText(hm[qr]);
  var hq=Array.isArray(r&&r.hlsMasterQualities)?r.hlsMasterQualities:[];
  for(var qj=0;qj<hq.length;qj++){if(s(hq[qj]))sawMaster=true;considerText(hq[qj])}
  if(s(r&&r.hlsMasterMaxResolution)||s(r&&r.hlsMasterMaxQuality))sawMaster=true;
  considerText(r&&r.hlsMasterMaxResolution);considerText(r&&r.hlsMasterMaxQuality);
  if(bestQ)return bestQ;
  var measuredQ="",measuredRank=0;
  function considerMeasured(w,h){var q=qualityFromDimensionsP(w,h),n=parseInt(q,10)||0;if(n>measuredRank){measuredRank=n;measuredQ=q}}
  considerMeasured(Number(r&&r.width)||0,Number(r&&r.height)||0);
  var mres=s(r&&(r.measuredResolution||r.actualResolution||r.resolution)),rm=/(\d{2,5})\s*[xX×]\s*(\d{2,5})/.exec(mres);
  if(rm)considerMeasured(Number(rm[1])||0,Number(rm[2])||0);
  var mh=Number(r&&(r.measuredHeight||r.actualHeight||r.probeHeight||r.videoHeight||0))||0;
  if(mh>0){var mq=qualityFromHeightP(mh),mn=parseInt(mq,10)||0;if(mn>measuredRank){measuredRank=mn;measuredQ=mq}}
  if(measuredQ)return measuredQ;
  if(r&&r.adaptive===true||masterCount>1||sawMaster){
    var sq=qualityValueP(r&&(r.hlsMasterMaxQuality||r.sourceQuality||""));
    if(sq)return sq;
    return"";
  }
  if(meaningful(r&&r.quality)){var qv=qualityValueP(r.quality);if(qv)return qv}
  return"";
}
function language(r,meta,tracks){var original=languageCode(meta&&meta.originalLanguage),explicit=meaningful(r&&r.language)?s(r.language):"",u=explicit.toUpperCase();function isMulti(x){return /(?:^|[^A-Z0-9])MULTI(?:[- ]?AUDIO|LANG(?:UE)?S?)?(?:[^A-Z0-9]|$)|(?:^|[^A-Z0-9])DUAL(?:[- ]?AUDIO)?(?:[^A-Z0-9]|$)/.test(x)}function isVost(x){return /(?:^|[^A-Z0-9])VOSTFR(?:[^A-Z0-9]|$)|(?:^|[^A-Z0-9])VOST[ ._-]?FR(?:[^A-Z0-9]|$)|(?:^|[^A-Z0-9])VO[ ._-]?ST[ ._-]?FR(?:[^A-Z0-9]|$)/.test(x)}function isVo(x){return /(?:^|[^A-Z0-9])VO(?:[^A-Z0-9]|$)|(?:^|[^A-Z0-9])ORIGINAL(?:[ ._-]?(?:AUDIO|LANG(?:UAGE)?))?(?:[^A-Z0-9]|$)/.test(x)}if(isVost(u))return original||"";if(isMulti(u))return"";if(isVo(u))return original||"";var rows=Array.isArray(tracks)?tracks:[],audio=[];for(var i=0;i<rows.length;i++){if(String(rows[i]&&rows[i].role||"").toLowerCase()==="sub")continue;var tc=languageCode(rows[i]&&(rows[i].code||rows[i].tag||rows[i].label));if(tc&&audio.indexOf(tc)<0)audio.push(tc)}if(audio.length===1)return audio[0];if(audio.length>1)return"";var code=languageCode(explicit);if(code)return code;var groups=[r&&r.sourceLanguage,r&&r.source_language,r&&r.sourceLanguages,r&&r.source_languages];for(var j=0;j<groups.length;j++){var list=Array.isArray(groups[j])?groups[j]:[groups[j]];for(var z=0;z<list.length;z++){var sc=languageCode(list[z]);if(sc)return sc}}return""}
function detailedLanguage(r,fallback){
  var raw=s(r&&r.language),all=[raw,r&&r.languages,r&&r.languageTracks,r&&r.audioLanguage,r&&r.audioLanguages,r&&r.audioTracks,r&&r.sourceLanguage,r&&r.sourceLanguages,r&&r.sourceName,r&&r.sourceTitle,r&&r.sourceLabel].map(s).join(" ").toLowerCase().replace(/[_-]+/g," ").replace(/\s+/g," ").trim();
  var aliases=[["malayalam","ml"],["kannada","kn"],["bengali","bn"],["punjabi","pa"],["gujarati","gu"],["japanese","ja"],["english","en"],["telugu","te"],["marathi","mr"],["korean","ko"],["hindi","hi"],["tamil","ta"],["urdu","ur"],["portuguese","pt"],["spanish","es"],["german","de"],["italian","it"],["arabic","ar"],["russian","ru"],["turkish","tr"],["ml","ml"],["kn","kn"],["bn","bn"],["pa","pa"],["gu","gu"],["ja","ja"],["jpn","ja"],["en","en"],["eng","en"],["te","te"],["mr","mr"],["ko","ko"],["kor","ko"],["hi","hi"],["ta","ta"],["ur","ur"]];
  for(var i=0;i<aliases.length;i++){var token=aliases[i][0],rx=new RegExp("(?:^|[^a-z])"+token+"(?:[^a-z]|$)","i");if(rx.test(all))return aliases[i][1]}
  var direct=languageCode(raw);if(direct)return direct;
  return fallback||"";
}
function languageCode(v){var raw=s(v);if(/\bVFQ\b/i.test(raw)||/\bFR[-_ ]?CA\b/i.test(raw))return"fr-ca";var embedded=raw.match(/(?:^|[^a-z0-9])(fr[-_ ]?ch|pt[-_ ]?br|pt[-_ ]?pt|es[-_ ]?419|es[-_ ]?mx|zh[-_ ]?hk|zh[-_ ]?tw)(?:[^a-z0-9]|$)/i);if(embedded)return embedded[1].toLowerCase().replace(/[_ ]/g,"-");var k=raw.toLowerCase().replace(/_/g,"-").replace(/\s+/g," ").trim(),loc={"fr-ca":"fr-ca",vfq:"fr-ca","canadian french":"fr-ca","french canada":"fr-ca","fr-ch":"fr-ch","swiss french":"fr-ch","pt-br":"pt-br","brazilian portuguese":"pt-br","pt-pt":"pt-pt","european portuguese":"pt-pt","es-419":"es-419","latam spanish":"es-419","es-mx":"es-mx","mexican spanish":"es-mx","zh-hk":"zh-hk","hong kong chinese":"zh-hk","zh-tw":"zh-tw","traditional chinese":"zh-tw"},x=raw.toLowerCase().replace(/[_-]+/g," ").replace(/\([^)]*\)/g," ").replace(/\s+/g," ").trim(),a={en:"en",eng:"en",english:"en",fr:"fr",fra:"fr",fre:"fr",french:"fr",francais:"fr",français:"fr",vf:"fr",vff:"fr",de:"de",deu:"de",ger:"de",german:"de",es:"es",spa:"es",spanish:"es",bn:"bn",ben:"bn",bengali:"bn",pt:"pt",por:"pt",portuguese:"pt",bg:"bg",bul:"bg",bulgarian:"bg",zh:"zh",zho:"zh",chi:"zh",chinese:"zh",mandarin:"zh",ko:"ko",kor:"ko",korean:"ko",ar:"ar",ara:"ar",arabic:"ar",fi:"fi",fin:"fi",finnish:"fi",el:"el",ell:"el",gre:"el",greek:"el",hu:"hu",hun:"hu",hungarian:"hu",hi:"hi",hin:"hi",hindi:"hi",id:"id",ind:"id",indonesian:"id",fa:"fa",fas:"fa",per:"fa",persian:"fa",farsi:"fa",he:"he",heb:"he",hebrew:"he",it:"it",ita:"it",italian:"it",ja:"ja",jpn:"ja",japanese:"ja",ku:"ku",kur:"ku",kurdish:"ku",uz:"uz",uzb:"uz",uzbek:"uz",fil:"fil",filipino:"fil",tagalog:"fil",tgl:"fil",pl:"pl",pol:"pl",polish:"pl",ro:"ro",ron:"ro",rum:"ro",romanian:"ro",ru:"ru",rus:"ru",russian:"ru",sk:"sk",slk:"sk",slo:"sk",slovak:"sk",sv:"sv",swe:"sv",swedish:"sv",cs:"cs",ces:"cs",cze:"cs",czech:"cs",vi:"vi",vie:"vi",vietnamese:"vi",tr:"tr",tur:"tr",turkish:"tr",ta:"ta",tam:"ta",tamil:"ta",te:"te",tel:"te",telugu:"te",ml:"ml",mal:"ml",malayalam:"ml",kn:"kn",kan:"kn",kannada:"kn",pa:"pa",pan:"pa",punjabi:"pa",gu:"gu",guj:"gu",gujarati:"gu",mr:"mr",mar:"mr",marathi:"mr",ur:"ur",urd:"ur",urdu:"ur",yue:"yue",cantonese:"yue"};if(loc[k])return loc[k];if(a[x])return a[x];var first=x.split(" ")[0];return a[first]||""}
function languageName(code){return({en:"English",fr:"French",de:"German",es:"Spanish",bn:"Bengali",pt:"Portuguese",bg:"Bulgarian",zh:"Chinese",ko:"Korean",ar:"Arabic",fi:"Finnish",el:"Greek",hu:"Hungarian",hi:"Hindi",id:"Indonesian",fa:"Persian",he:"Hebrew",it:"Italian",ja:"Japanese",ku:"Kurdish",uz:"Uzbek",fil:"Filipino",pl:"Polish",ro:"Romanian",ru:"Russian",sk:"Slovak",sv:"Swedish",cs:"Czech",vi:"Vietnamese",tr:"Turkish",ta:"Tamil",te:"Telugu",ml:"Malayalam",kn:"Kannada",pa:"Punjabi",gu:"Gujarati",mr:"Marathi",ur:"Urdu",yue:"Cantonese","fr-ca":"French (Canada)","fr-ch":"French (Switzerland)","pt-br":"Portuguese (Brazil)","pt-pt":"Portuguese (Portugal)","es-419":"Spanish (Latin America)","es-mx":"Spanish (Mexico)","zh-hk":"Chinese (Hong Kong)","zh-tw":"Chinese (Taiwan)"})[code]||String(code||"").toUpperCase()}
function languageRole(v){var x=s(v).toLowerCase();if(/\b(?:original|original audio|native|vo)\b/.test(x))return"Original";if(/\b(?:dub|dubbed|doublage|vf|vff|vfq)\b/.test(x))return"Dub";if(/\b(?:sub|subtitle|subbed|vostfr|sous[- ]?titre)\b/.test(x))return"Sub";return""}
function subtitleSource(row){if(!row||typeof row!=="object")return"";var raw=s(row.source||row.origin||row.sourceType||row.source_type||row.kind);if(row.integrated===true||row.embedded===true||/\b(?:integrated|int[eé]gr[eé]|embedded|internal)\b/i.test(raw))return"Integrated";if(/\bexternal\b/i.test(raw))return"External";return raw}
function languageTracks(r,meta){var original=languageCode(meta&&meta.originalLanguage),out=[];function add(code,role,source){if(!code)return;var row={code:code,tag:code.toUpperCase(),label:languageName(code),role:role||null};if(source)row.source=source;for(var z=0;z<out.length;z++)if(out[z].code===row.code&&out[z].role===row.role&&s(out[z].source)===s(row.source))return;out.push(row)}var candidates=[r&&r.audioTracks,r&&r.audio_tracks,r&&r.audioLanguages,r&&r.audio_languages,r&&r.availableAudioTracks,r&&r.available_audio_tracks,r&&r.languages],rows=[];for(var ci=0;ci<candidates.length;ci++)if(Array.isArray(candidates[ci])&&candidates[ci].length){rows=candidates[ci];break}for(var i=0;i<rows.length;i++){var row=rows[i],value=typeof row==="string"?row:(row&&(row.language||row.lang||row.code||row.name||row.label||row.title)),code=languageCode(value),role=languageRole(typeof row==="string"?row:(row&&(row.role||row.kind||row.type||row.name||row.label)));if(code)add(code,role||(original?(code===original?"Original":"Dub"):""))}var explicit=meaningful(r&&r.language)?s(r.language):"",u=explicit.toUpperCase();if(!rows.length&&explicit){if(/\bVOSTFR\b/.test(u)){if(original)add(original,"Original");add("fr","Sub")}else if(/^(?:VO|ORIGINAL(?:[ ._-]?(?:AUDIO|LANG(?:UAGE)?))?)$/i.test(explicit)){if(original)add(original,"Original")}else if(/^(?:VFQ|FR[ ._-]?CA)$/i.test(explicit)){add("fr-ca",original==="fr-ca"?"Original":"Dub")}else if(/^(?:VF|VFF|FR|FRA|FRE|FRENCH|FRANCAIS|FRANÇAIS)$/i.test(explicit)){add("fr",original==="fr"?"Original":"Dub")}else if(/\bMULTI\b|\bDUAL(?:[- ]?AUDIO)?\b/i.test(explicit)){if(original)add(original,"Original")}else{explicit.split(/\s*(?:\/|,|\+|\||;)\s*/).forEach(function(part){var code=languageCode(part);if(code)add(code,languageRole(part)||(original?(code===original?"Original":"Dub"):""))})}}var subs=[];[r&&r.subtitles,r&&r.extCaptions,r&&r.captions,r&&r.hlsMasterSubtitleTracks,r&&r.subtitleTracks].forEach(function(rows){if(Array.isArray(rows))rows.forEach(function(row){subs.push(row)})});for(var j=0;j<subs.length;j++){var sr=subs[j],sv=typeof sr==="string"?sr:(sr&&(sr.language||sr.lanName||sr.langName||sr.lan||sr.lang||sr.code||sr.name||sr.label)),sc=languageCode(sv);if(sc)add(sc,"Sub",subtitleSource(sr))}if(/\bVOSTFR\b/i.test([r&&r.language,r&&r.description,r&&r.title].map(s).join(" ")))add("fr","Sub");return out}
function compactTrack(t){return t&&t.tag?t.tag+(t.role?" "+t.role:""):""}
function fullTrack(t){return t&&t.label?t.label+(t.role?" · "+t.role:"")+(t.source?" · "+t.source:""):""}
function codec(r){var v=meaningful(r&&(r.codec||r.videoCodec))?s(r.codec||r.videoCodec):blob(r),u=v.toUpperCase();if(/\b(?:HEVC|H[ ._-]?265|X265|HVC1|HEV1)\b/.test(u))return"HEVC";if(/\b(?:AV1|AV01)\b/.test(u))return"AV1";if(/\b(?:VP9|VP09)\b/.test(u))return"VP9";if(/\b(?:AVC|H[ ._-]?264|X264|AVC1)\b/.test(u))return"AVC";if(/\b(?:MPEG[ ._-]?2|MPEG2)\b/.test(u))return"MPEG-2";if(/\b(?:VC[ ._-]?1|WVC1)\b/.test(u))return"VC-1";if(/\b(?:MPEG[ ._-]?4[ ._-]?(?:PART[ ._-]?2|ASP)|XVID|DIVX)\b/.test(u))return"MPEG-4 Part 2";return meaningful(r&&(r.codec||r.videoCodec))?s(r.codec||r.videoCodec):""}
function audioFacts(r){var u=(s(r&&r.audio)+" "+blob(r)).toUpperCase(),tech=[],codec="",ch="",sr="",cm=u.match(/\b(7\.1|5\.1|2\.1|2\.0|1\.0)\b/);if(cm)ch=cm[1];else if(/\b(?:STEREO|2[ ._-]?CH)\b/.test(u))ch="2.0";else if(/\b(?:MONO|1[ ._-]?CH)\b/.test(u))ch="1.0";if(/\b(?:ATMOS|DOLBY ATMOS|E-?AC-?3[ ._-]?JOC)\b/.test(u))tech.push("Dolby Atmos");if(/\bDTS[: ._-]?X\b/.test(u))tech.push("DTS:X");if(/\bTRUE[ ._-]?HD\b/.test(u))codec="TrueHD";else if(/\b(?:E-?AC-?3|DDP|DD\+)\b/.test(u))codec="E-AC3";else if(/\bAC-?3\b/.test(u))codec="AC3";else if(/\bDTS[- ._]?HD[ ._-]?(?:MA|MASTER)\b/.test(u))codec="DTS-HD MA";else if(/\bDTS[- ._]?HD[ ._-]?(?:HRA|HIGH[ ._-]?RES)\b/.test(u))codec="DTS-HD HRA";else if(/\bDTS[- ]?HD\b/.test(u))codec="DTS-HD";else if(/\bDTS\b/.test(u))codec="DTS";else if(/\bAAC\b/.test(u))codec="AAC";else if(/\bFLAC\b/.test(u))codec="FLAC";else if(/\bLPCM\b/.test(u))codec="LPCM";else if(/\bPCM\b/.test(u))codec="PCM";else if(/\bOPUS\b/.test(u))codec="Opus";else if(/\bMP3\b/.test(u))codec="MP3";else if(/\bALAC\b/.test(u))codec="ALAC";var directSr=Number(r&&(r.audioSampleRate||r.audio_sample_rate||r.sampleRate||r.sample_rate)||0);if(directSr>=1000)directSr=directSr/1000;if([44.1,48,88.2,96,192].indexOf(directSr)>=0)sr=directSr+" kHz";else{var sm=u.match(/\b(44\.1|48|88\.2|96|192)\s*K?HZ\b/);if(sm)sr=sm[1]+" kHz";else{var hz=u.match(/\b(44100|48000|88200|96000|192000)\s*HZ\b/);if(hz)sr=(Number(hz[1])/1000)+" kHz"}}return{tech:uniq(tech),codec:codec,channels:ch,sampleRate:sr}}
function duration(r){var raw=r&&r.duration;if(typeof raw==="number"&&Number.isFinite(raw)&&raw>0)return raw>600?Math.round(raw/60):Math.round(raw);var d=s(raw),h=d.match(/(\d{1,2})\s*h(?:eures?)?\s*(\d{1,2})?/i);if(h)return Number(h[1])*60+Number(h[2]||0);var m=d.match(/(\d{1,4})\s*(?:min|minutes?)\b/i);if(m)return Number(m[1]);var x=blob(r).match(/\b(\d{1,3})\s*(?:min|minutes?)\b/i);return x?Number(x[1]):0}
function source(r){var raw=(s(r&&r.sourceType)+" "+s(r&&r.releaseType)+" "+blob(r)),u=raw.toUpperCase(),sourceType="",releaseType="";if(/\b(?:ULTRA[ ._-]?HD[ ._-]?BLU[ ._-]?RAY|UHD[ ._-]?BLU[ ._-]?RAY|UHD[ ._-]?BD)\b/.test(u))sourceType="ULTRA HD BLU-RAY";else if(/\bBDMV\b/.test(u))sourceType="BDMV";else if(/\b(?:BLU[- ]?RAY|BDRIP|BRRIP|BDREMUX)\b/.test(u))sourceType="BLU-RAY";else if(/\bWEB[- .]?DL\b/.test(u))sourceType="WEB-DL";else if(/\bWEB[- .]?RIP\b/.test(u))sourceType="WEBRIP";else if(/\bHDTV\b/.test(u))sourceType="HDTV";else if(/\bDVD[- .]?RIP\b/.test(u))sourceType="DVD RIP";else if(/\bDVD\b/.test(u))sourceType="DVD";else if(/\b(?:HD[ ._-]?CAM|CAMRIP|CAM)\b/.test(u))sourceType="CAM";else if(/\b(?:TELE[ ._-]?SYNC|TSRIP)\b/.test(u))sourceType="TELESYNC";else if(/\b(?:TELECINE|TCRIP)\b/.test(u))sourceType="TELECINE";if(/\bREMUX\b/.test(u))releaseType="REMUX";return{sourceType:sourceType||(meaningful(r&&r.sourceType)?s(r.sourceType):""),releaseType:releaseType||(meaningful(r&&r.releaseType)?s(r.releaseType):"")}}
function formatType(r){var v=meaningful(r&&(r.format||r.container||r.type||r.mimeType||r.contentType))?s(r.format||r.container||r.type||r.mimeType||r.contentType):"",u=v.toUpperCase();if(/(?:M3U8|HLS|MPEGURL)/.test(u))return"HLS";if(/(?:MPD|DASH)/.test(u))return"DASH";if(/\b(?:MATROSKA|MKV)\b/.test(u))return"MKV";if(/\b(?:MP4|M4V)\b/.test(u))return"MP4";if(/\bWEBM\b/.test(u))return"WEBM";if(/\bM2TS\b/.test(u))return"M2TS";if(/(?:MPEG[ ._-]?TS|MPEGTS|MP2T)/.test(u))return"MPEG-TS";var url=s(r&&r.url).split(/[?#]/)[0].toLowerCase();if(/\.m3u8$/.test(url))return"HLS";if(/\.mpd$/.test(url))return"DASH";if(/\.mp4$|\.m4v$/.test(url))return"MP4";if(/\.mkv$/.test(url))return"MKV";if(/\.webm$/.test(url))return"WEBM";if(/\.m2ts$/.test(url))return"M2TS";if(/\.ts$/.test(url))return"MPEG-TS";return v}
function videoFacts(r){var u=blob(r).toUpperCase(),tech=[],bit="";if(/\b(?:DOLBY VISION|DOVI)\b/.test(u))tech.push("Dolby Vision");if(/\bHDR10\+\b|\bHDR10 PLUS\b/.test(u))tech.push("HDR10+");else if(/\bHDR10\b/.test(u))tech.push("HDR10");else if(/\bHDR\b/.test(u))tech.push("HDR");if(/\bHLG\b/.test(u))tech.push("HLG");if(/\bSDR\b/.test(u))tech.push("SDR");if(/\bIMAX[ ._-]?ENHANCED\b/.test(u))tech.push("IMAX Enhanced");else if(/\bIMAX\b/.test(u))tech.push("IMAX");if(/\b3D\b|SBS|TAB/.test(u))tech.push("3D");if(/\b12[ ._-]?BIT\b/.test(u))bit="12bit";else if(/\b10[ ._-]?BIT\b|\bHI10P\b/.test(u))bit="10bit";else if(/\b8[ ._-]?BIT\b/.test(u))bit="8bit";return{tech:uniq(tech),bitDepth:bit}}
function frameRate(r){var u=blob(r).replace(/,/g,"."),m=u.match(/\b(23\.976|24(?:\.0+)?|25(?:\.0+)?|29\.97|30(?:\.0+)?|50(?:\.0+)?|59\.94|60(?:\.0+)?)\s*(?:FPS|HZ)?\b/i);if(!m)return"";var n=Number(m[1]);if(Math.abs(n-23.976)<.01)return"23.976 fps";if(Math.abs(n-29.97)<.01)return"29.97 fps";if(Math.abs(n-59.94)<.01)return"59.94 fps";return[24,25,30,50,60].indexOf(Math.round(n))>=0?Math.round(n)+" fps":""}
function bitrateValue(r){var v=r&&(r.videoBitrate||r.video_bitrate||r.bitrate||r.bitRate||r.bit_rate);if(!meaningful(v))return"";var raw=s(v).replace(",", "."),m=raw.match(/\d+(?:\.\d+)?/),n=m?Number(m[0]):NaN;if(!Number.isFinite(n)||n<=0)return s(v);if(typeof v==="number"||/\b(?:bps|bit\/s)\b/i.test(raw)||n>=100000)n=n/1000000;else if(/\b(?:kbps|kb\/s|kbit)\b/i.test(raw))n=n/1000;return (Math.round(n*10)/10).toFixed(1)+" Mbps"}
function subtitleFacts(r){var u=blob(r),out=[];function add(x){var c=languageCode(x);if(c)out.push("SUB "+c.toUpperCase())}if(/\bVOSTFR\b/i.test(u))out.push("SUB FR");var re=/\bSUB(?:TITLE)?S?[ ._-]?([A-Z]{2,3}(?:-[A-Z0-9]{2,3})?)\b/gi,m;while((m=re.exec(u))!==null)add(m[1]);[r&&r.subtitles,r&&r.extCaptions,r&&r.captions,r&&r.hlsMasterSubtitleTracks,r&&r.subtitleTracks].forEach(function(rows){if(!Array.isArray(rows))return;rows.forEach(function(row){add(typeof row==="string"?row:(row&&(row.language||row.lanName||row.langName||row.lan||row.lang||row.code||row.name||row.label)))})});if(/\bFORCED\b/i.test(u))out.push("FORCED");if(/\bSDH\b|\bCLOSED[ ]?CAPTION\b|\bCC\b/i.test(u))out.push("SDH");return uniq(out)}
function normalizeAgeValue(v){var u=s(v).toUpperCase().replace(/\s+/g," ").trim(),m=u.match(/^(?:AGE[ ._-]*)?(0|6|7|10|12|13|14|15|16|17|18|19|21)\+?$/);if(!u)return"";var fr=u.match(/^(?:-|INTERDIT\s+(?:AUX\s+)?MOINS\s+DE\s+)(10|12|16|18)\b/);if(fr)return fr[1]+"+";if(m)return m[1]+"+";return s(v)}
function age(r){var v=r&&(r.ageRating||r.certification||r.contentRating);return meaningful(v)?normalizeAgeValue(v):""}
function cleanProviderLabel(v){var x=s(v).replace(/\s*(?:[-|•:])\s*(?:unknown|inconnue?|n\/?a|null|undefined|none|-+)\s*$/i,"").trim();return meaningful(x)?x:""}
function providerName(r){var raw=cleanProviderLabel(r&&r.name),n=raw.split(/[|\n]/)[0].trim(),u=n.toUpperCase(),techRe=/(?:\b(?:8K|4K)\b|\b(?:4320|2160|1440|1080|720|576|480|360|240)(?:P|I)?\b|\b(?:VF|VFF|VFQ|VOSTFR|VO|MULTI|DUAL[ -]?AUDIO)\b|\b(?:HEVC|AVC|H[ ._-]?26[45]|X26[45]|AV1|VP9)\b|\b(?:WEB[ ._-]?DL|WEB[ ._-]?RIP|BLU[ ._-]?RAY|REMUX|HDR|DOLBY|DTS)\b)/,looksTechnical=techRe.test(u);var idName="",id=s(c.providerId).replace(/[-_]+/g," ");if(id)idName=id.replace(/\b\w/g,function(x){return x.toUpperCase()});var base=(n&&n.length<=40&&!looksTechnical)?n:(idName||"Source");var source=cleanProviderLabel(r&&(r.sourceLabel||r.server||r.sourceName));if(source&&source!==raw&&!techRe.test(source.toUpperCase())){source=source.replace(/\s*(?:[-|•:]\s*)?(?:Adaptive|4320p|2160p|1440p|1080p|720p|576p|540p|480p|360p|240p)\s*$/i,"").trim()||source;var lowerBase=base.toLowerCase(),lowerSource=source.toLowerCase();if(lowerSource!==lowerBase){if(lowerSource.indexOf(lowerBase)===0){}else base=base+" | "+source}}return base.slice(0,80)}
function fileSize(r){var v=s(r&&r.size);if(!meaningful(v))return"";var m=v.match(/\b\d+(?:[.,]\d+)?\s*(?:KB|MB|GB|TB)\b/i);return m?m[0]:""}
function qualityLabel(v){return v==="4320p"?"8K":v==="2160p"?"4K":s(v)}
function nuvioTvRuntimeCompat(){try{return typeof TextEncoder==="undefined"&&typeof TextDecoder==="undefined"&&typeof WebAssembly==="undefined"}catch(_e){return false}}
function nuvioTvCompatibleQuality(v){var q=s(v);if(!q)return"";if(nuvioTvRuntimeCompat()){if(q==="2160p")return"4K";if(q==="4320p")return"8K"}return q}
function nuvioTvFallbackLabel(f,r){var v=s(f&&f.format).toUpperCase();if(v)return v;var u=s(r&&r.url).split(/[?#]/)[0].toLowerCase();if(/\.m3u8?$/.test(u))return"HLS";if(/\.mpd$/.test(u))return"DASH";if(/\.mp4$|\.m4v$/.test(u))return"MP4";if(/\.mkv$/.test(u))return"MKV";if(/\.webm$/.test(u))return"WEBM";if(/\.ts$/.test(u))return"MPEG-TS";var t=s(r&&(r.type||r.mimeType||r.contentType)).toLowerCase();if(/m3u8|mpegurl|hls/.test(t))return"HLS";if(/dash|mpd/.test(t))return"DASH";if(/video\/mp4/.test(t))return"MP4";if(/matroska|mkv/.test(t))return"MKV";if(/webm/.test(t))return"WEBM";if(/mp2t|mpegts/.test(t))return"MPEG-TS";return"Video"}
function ageKey(v){return s(v).toUpperCase().replace(/[^A-Z0-9]+/g,"")}
function ageBadge(v,country){var cat=c.ageBadgeCatalog&&typeof c.ageBadgeCatalog==="object"?c.ageBadgeCatalog:{},key=ageKey(normalizeAgeValue(v)),ct=ageKey(country),by=cat.byCountry&&typeof cat.byCountry==="object"?cat.byCountry:{},generic=cat.generic&&typeof cat.generic==="object"?cat.generic:{},unique=cat.unique&&typeof cat.unique==="object"?cat.unique:{};if(ct&&by[ct]&&by[ct][key])return by[ct][key];if(unique[key])return unique[key];if(generic[key])return generic[key];return""}
function badgeIds(f){var ids=[],q={"4320p":"8k-ultra-hd","2160p":"4k-ultra-hd","1440p":"1440p","1080i":"1080i","1080p":"1080p-full-hd","720p":"720p-hd","576p":"576p","480p":"480p-sd","360p":"360p","240p":"240p"}[f.quality];if(q)ids.push(q);if(f.sourceType==="ULTRA HD BLU-RAY"&&f.releaseType==="REMUX")ids.push("uhd-remux");else if(f.sourceType==="BLU-RAY"&&f.releaseType==="REMUX")ids.push("blu-ray-remux");else{var src={"ULTRA HD BLU-RAY":"uhd-blu-ray","BLU-RAY":"blu-ray-disc","BDMV":"bdmv","WEB-DL":"webdl","WEBRIP":"webrip","HDTV":"hdtv","DVD RIP":"dvd-rip","DVD":"dvd","CAM":"cam","TELESYNC":"telesync","TELECINE":"telecine"}[f.sourceType];if(src)ids.push(src);if(f.releaseType==="REMUX")ids.push("remux")}var fm={"HLS":"hls","DASH":"dash","MKV":"mkv","MP4":"mp4","WEBM":"webm","MPEG-TS":"mpeg-ts","M2TS":"m2ts"}[f.format];if(fm)ids.push(fm);f.videoTech.forEach(function(v){var id={"Dolby Vision":"dolby-vision","HDR10+":"hdr10-plus","HDR10":"hdr10","HDR":"hdr","HLG":"hlg","SDR":"sdr","IMAX Enhanced":"imax-enhanced","IMAX":"imax","3D":"3d"}[v];if(id)ids.push(id)});var co={"HEVC":"hevc","AVC":"avc","AV1":"av1","VP9":"vp9","MPEG-2":"mpeg2","VC-1":"vc1","MPEG-4 Part 2":"mpeg4-part2"}[f.codec];if(co)ids.push(co);if(/^(?:8|10|12)bit$/.test(f.bitDepth||""))ids.push(f.bitDepth);var fr={"23.976 fps":"23.976fps","24 fps":"24fps","25 fps":"25fps","29.97 fps":"29.97fps","30 fps":"30fps","50 fps":"50fps","59.94 fps":"59.94fps","60 fps":"60fps"}[f.frameRate];if(fr)ids.push(fr);if(f.bitrate)ids.push("video-bitrate");(f.audioTech||[]).forEach(function(v){var id={"Dolby Atmos":"dolby-atmos","DTS:X":"dts-x"}[v];if(id)ids.push(id)});var ac={"TrueHD":"truehd","E-AC3":"dolby-digital-plus","AC3":"dolby-digital","DTS-HD MA":"dts-hd-master-audio","DTS-HD HRA":"dts-hd-hra","DTS-HD":"dts-hd","DTS":"dts","AAC":"aac","FLAC":"flac","LPCM":"lpcm","PCM":"pcm","Opus":"opus","MP3":"mp3","ALAC":"alac"}[f.audioCodec];if(ac)ids.push(ac);var ch={"7.1":"7.1","5.1":"5.1","2.1":"2.1","2.0":"2.0","1.0":"1.0"}[f.audioChannels];if(ch)ids.push(ch);var sr={"44.1 kHz":"44.1khz","48 kHz":"48khz","88.2 kHz":"88.2khz","96 kHz":"96khz","192 kHz":"192khz"}[f.audioSampleRate];if(sr)ids.push(sr);var tracks=Array.isArray(f.languageTracks)?f.languageTracks:[];for(var i=0;i<tracks.length;i++){var code=languageCode(tracks[i]&&(tracks[i].code||tracks[i].tag||tracks[i].label));if(code&&String(tracks[i].role||"").toLowerCase()!=="sub")ids.push("lang-"+code)}if(!tracks.length){var fallback=languageCode(f.language);if(fallback)ids.push("lang-"+fallback)}var ag=ageBadge(f.ageRating,f.ageRatingCountry);if(ag)ids.push(ag);return uniq(ids)}
function badgeLabels(f){var out=[];if(f.quality)out.push(qualityLabel(f.quality));if(f.sourceType==="ULTRA HD BLU-RAY"&&f.releaseType==="REMUX")out.push("UHD REMUX");else if(f.sourceType==="BLU-RAY"&&f.releaseType==="REMUX")out.push("BD REMUX");else{if(f.sourceType)out.push(f.sourceType);if(f.releaseType)out.push(f.releaseType)};if(f.format)out.push(f.format);out=out.concat(f.videoTech);if(f.codec)out.push(f.codec);if(f.bitDepth)out.push(f.bitDepth);if(f.frameRate)out.push(f.frameRate);if(f.bitrate)out.push(f.bitrate);out=out.concat(f.audioTech||[]);if(f.audioCodec)out.push(f.audioCodec);if(f.audioChannels)out.push(f.audioChannels);if(f.audioSampleRate)out.push(f.audioSampleRate);var tb=(f.languageTracks||[]).filter(function(t){return String(t&&t.role||"").toLowerCase()!=="sub"}).map(compactTrack).filter(Boolean);if(tb.length)out=out.concat(tb);else{var c=languageCode(f.language);if(c)out.push(c.toUpperCase())}if(f.duration)out.push(humanDuration(f.duration));if(f.ageRating)out.push(ageBadgeText(f));return uniq(out)}
function humanDuration(v){v=Number(v)||0;if(v<=0)return"";var h=Math.floor(v/60),m=v%60;return h?h+"h"+String(m).padStart(2,"0"):v+"min"}
function technicalLine(f,fs){var groups=[],video=[],audio=[],misc=[],src=f.sourceType==="ULTRA HD BLU-RAY"&&f.releaseType==="REMUX"?"UHD REMUX":f.sourceType==="BLU-RAY"&&f.releaseType==="REMUX"?"BD REMUX":f.sourceType+(f.releaseType?" "+f.releaseType:"");if(src)video.push(src);if(f.edition)video.push(f.edition);if(f.codec)video.push(f.codec+(f.bitDepth?" "+f.bitDepth:""));else if(f.bitDepth)video.push(f.bitDepth);if(f.resolution)video.push(f.resolution+(f.quality?" ("+f.quality+")":""));video=video.concat(f.videoTech||[]);if(f.frameRate)video.push(f.frameRate);if(f.format)video.push(f.format);if(video.length)groups.push("🎞️ "+uniq(video).join(" • "));audio=audio.concat(f.audioTech||[]);if(f.audioCodec)audio.push(f.audioCodec);if(f.audioChannels)audio.push(f.audioChannels);if(f.audioSampleRate)audio.push(f.audioSampleRate);if(audio.length)groups.push("🔊 "+uniq(audio).join(" • "));if(fs)misc.push("💾 "+fs);if(f.bitrate)misc.push("📶 "+f.bitrate);if(f.releaseGroup)misc.push("🏷️ "+f.releaseGroup);if(misc.length)groups.push(misc.join(" • "));return groups.join("  |  ")}
function ageBadgeText(f){var id=ageBadge(f&&f.ageRating,f&&f.ageRatingCountry),labels=c.ageBadgeCatalog&&c.ageBadgeCatalog.labels||{};return id&&labels[id]?s(labels[id]):s(f&&f.ageRating)}
function durationAgeLine(f){var out=[];if(f.duration)out.push("⏱ "+humanDuration(f.duration));if(f.ageRating)out.push("🔞 "+ageBadgeText(f));return out.join(" • ")}
function languageLine(f){var rows=f.languageTracks||[],audio=[],subs=[],subCodes={};for(var i=0;i<rows.length;i++){var row=rows[i]||{},role=String(row.role||"").toLowerCase();if(role==="sub"){var code=languageCode(row.code||row.tag||row.label);if(code)subCodes[code]=1;subs.push(row)}else if(row.label){audio.push(row.label+(row.role?" · "+row.role:""))}}var groups={};function addGroup(kind,label){if(!label)return;if(!groups[kind])groups[kind]=[];if(groups[kind].indexOf(label)<0)groups[kind].push(label)}for(var j=0;j<subs.length;j++){var sr=subs[j],src=s(sr.source).toLowerCase(),kind=/integrated|embedded|internal/.test(src)?"Int. Sub":/external/.test(src)?"Ext. Sub":"Sub";addGroup(kind,sr.label||languageName(languageCode(sr.code||sr.tag)))}(f.subtitles||[]).forEach(function(v){var m=s(v).match(/^SUB\s+([A-Z]{2,3}(?:-[A-Z0-9]{2,3})?)$/i),c=m?languageCode(m[1]):"";if(!c||!subCodes[c])addGroup("Sub",c?languageName(c):s(v))});var blocks=[];Object.keys(groups).forEach(function(k){if(groups[k].length)blocks.push("💬 "+k+" · "+groups[k].join(" · "))});if(audio.length||blocks.length)return"🌐 "+audio.concat(blocks).join(" • ");var code=languageCode(f.language),lang=code?languageName(code):"";return lang?"🌐 "+lang:""}
async function cacheValue(key){try{var cache=g&&g.__nuvioTmdbMetadataCacheV1;if(cache&&Object.prototype.hasOwnProperty.call(cache,key))return await cache[key]}catch(_e){}return null}
function certification(d,kind){var rows=kind==="movie"?(d&&d.release_dates&&d.release_dates.results):(d&&d.content_ratings&&d.content_ratings.results);if(!Array.isArray(rows))return{value:"",country:""};var row=rows.find(function(x){return s(x&&x.iso_3166_1).toUpperCase()==="FR"})||rows.find(function(x){return s(x&&x.iso_3166_1).toUpperCase()==="US"})||rows[0];if(!row)return{value:"",country:""};var country=s(row.iso_3166_1).toUpperCase();if(kind==="movie"){var releases=Array.isArray(row.release_dates)?row.release_dates:[];for(var i=0;i<releases.length;i++){var v=s(releases[i]&&releases[i].certification);if(v)return{value:v,country:country}}return{value:"",country:country}}return{value:s(row.rating),country:country}}
/* NUVIO_PRESENTATION_REUSE_MEDIA_CONTEXT_TMDB_V1 */
function contextTmdb(q,kind){try{var ctx=g&&g.__nuvioMediaContext;if(!ctx||typeof ctx!=="object"||!ctx.tmdbMetadata)return null;if(s(ctx.tmdbId)!==s(q.tmdbId))return null;var ns=s(ctx.tmdbNamespace).toLowerCase();if(ns&&ns!==kind)return null;return ctx.tmdbMetadata}catch(_e){return null}}
async function coreTmdb(q){if(!/^\d+$/.test(q.tmdbId||""))return null;var kind=(q.mediaType==="tv"||q.mediaType==="series"||q.mediaType==="anime")?"tv":"movie",result=null,d=contextTmdb(q,kind),ep=null,needsEpisode=kind==="tv"&&q.season>0&&q.episode>0;if(!d){var cached=await cacheValue(kind+":"+s(q.tmdbId));d=cached&&cached.metadata?cached.metadata:cached&&cached.value?cached.value:cached||null}if(needsEpisode){var cachedEpisode=await cacheValue("episode:tv:"+s(q.tmdbId)+":"+q.season+":"+q.episode+":fr-FR");ep=cachedEpisode&&cachedEpisode.metadata?cachedEpisode.metadata:cachedEpisode&&cachedEpisode.value?cachedEpisode.value:cachedEpisode||null}if(!d||(needsEpisode&&!ep)){try{var getter=g&&g.__nuvioCoreGetTmdbDataV1;if(typeof getter==="function")result=await getter({tmdbId:q.tmdbId,mediaType:kind,tmdbNamespace:kind,season:q.season,episode:q.episode})}catch(_e){}if(result&&result.state==="ok"){if(!d)d=result.metadata||null;if(!ep)ep=result.episodeMetadata||null}}if(!d)return null;var date=s(d.release_date||d.first_air_date),runtime=Number(d.runtime||0);if(ep&&Number(ep.runtime||0)>0)runtime=Number(ep.runtime||0);else if(!runtime&&Array.isArray(d.episode_run_time)&&d.episode_run_time.length)runtime=Number(d.episode_run_time[0]||0);var cert=certification(d,kind);return{title:s(d.title||d.name||q.title),year:Number((date.match(/(?:19|20)\d{2}/)||[])[0]||q.year||0)||0,runtime:runtime>0?Math.round(runtime):0,age:s(cert&&cert.value),ageCountry:s(cert&&cert.country).toUpperCase(),originalLanguage:s(d.original_language||d.originalLanguage)}}
function mediaLine(meta,q){var mt=meta&&meaningful(meta.title)?s(meta.title):"",qt=meaningful(q&&q.title)?s(q.title):"",title=mt||qt,year=Number((meta&&meta.year)||q.year||0)||0,parts=[];if(title)parts.push(title);if(year)parts.push(String(year));if((q.mediaType==="tv"||q.mediaType==="series"||q.mediaType==="anime")&&(q.season>0||q.episode>0))parts.push("S"+String(q.season||0).padStart(2,"0")+"E"+String(q.episode||0).padStart(2,"0"));return parts.join(" • ")}
function expandHlsVariantRows(r){
  if(!r||typeof r!=="object")return [r];
  if(r.hlsMasterExternalAudio===true)return [r];
  var matrix=Array.isArray(r.hlsMasterVariantMatrix)?r.hlsMasterVariantMatrix:[];
  if(matrix.length<2)return [r];
  var out=[],seen={};
  for(var i=0;i<matrix.length;i++){
    var entry=matrix[i];if(!entry||typeof entry!=="object")continue;
    var url=s(entry.url);
    if(!url||seen[url+"|"+s(entry.quality)+"|"+s(entry.resolution)])continue;
    var q=s(qualityValueP(entry.quality)||qualityFromDimensionsP(entry.width,entry.height)||qualityFromHeightP(entry.height,entry.width))||"HD";
    if(q==="Adaptive")continue;
    seen[url+"|"+s(entry.quality)+"|"+s(entry.resolution)]=1;
    var row=Object.assign({},r);
    delete row.adaptive;delete row.hlsMasterQualities;delete row.hlsMasterResolutions;delete row.hlsMasterVariantMatrix;delete row.hlsMasterVariantCount;
    delete row.hlsMasterMaxQuality;delete row.hlsMasterMaxResolution;delete row.hlsMasterMaxBandwidth;
    delete row.measuredHeight;delete row.actualHeight;delete row.probeHeight;delete row.videoHeight;delete row.measuredResolution;delete row.actualResolution;delete row.qualityMeasured;
    row.url=url;row.quality=q;row.sourceQuality=q;
    if(entry.resolution)row.resolution=s(entry.resolution);else if(Number(entry.width)>0&&Number(entry.height)>0)row.resolution=Number(entry.width)+"x"+Number(entry.height);else delete row.resolution;
    if(Number(entry.width)>0)row.width=Number(entry.width);else delete row.width;
    if(Number(entry.height)>0)row.height=Number(entry.height);else delete row.height;
    if(Number(entry.bandwidth)>0)row.bitrateMbps=Math.round((Number(entry.bandwidth)/1000000)*1000)/1000;
    row.type="hls";row.format="m3u8";row.mimeType="application/vnd.apple.mpegurl";row.isDirect=true;
    row.hlsFixedVariant=true;
    if(/^data:/i.test(url))row.__nuvioFixedVariantHlsV1=true;else delete row.__nuvioFixedVariantHlsV1;
    out.push(row);
  }
  return out.length?out:[r];
}
function present(r,meta,q){if(!r||typeof r!=="object")return r;r=enrichPlayerFacts(r);var out=Object.assign({},r),au=audioFacts(r),so=source(r),vf=videoFacts(r),tracks=languageTracks(r,meta),f={quality:quality(r),language:language(r,meta,tracks),originalLanguage:languageCode(meta&&meta.originalLanguage),languageTracks:tracks,codec:codec(r),audioTech:au.tech,audioCodec:au.codec,audioChannels:au.channels,audioSampleRate:au.sampleRate,frameRate:frameRate(r),duration:duration(r)||(meta&&meta.runtime)||0,sourceType:so.sourceType,releaseType:so.releaseType,format:formatType(r),videoTech:vf.tech,bitDepth:vf.bitDepth,subtitles:subtitleFacts(r),ageRating:normalizeAgeValue(age(r)||(meta&&meta.age)||""),ageRatingCountry:s(r&&(r.ageRatingCountry||r.certificationCountry||r.contentRatingCountry)||(meta&&meta.ageCountry)||"").toUpperCase(),edition:meaningful(r&&r.edition)?s(r.edition):"",releaseGroup:meaningful(r&&(r.releaseGroup||r.release_group))?s(r.releaseGroup||r.release_group):"",bitrate:bitrateValue(r),resolution:meaningful(r&&r.resolution)?s(r.resolution):""};var tvQuality=nuvioTvCompatibleQuality(f.quality),tvFallback="";if(!tvQuality&&nuvioTvRuntimeCompat()){tvFallback=nuvioTvFallbackLabel(f,r);if(tvFallback)tvQuality=tvFallback}if(tvQuality)out.quality=tvQuality;else if("quality" in out)delete out.quality;if(!f.quality&&("resolution" in out)&&!meaningful(out.resolution))delete out.resolution;var audioLanguageCodes=uniq((f.languageTracks||[]).filter(function(track){return track&&s(track.role).toLowerCase()!=="sub"}).map(function(track){return languageCode(track.code||track.language||track.label)}).filter(Boolean)),languageDetailValue=audioLanguageCodes.length>1?"":detailedLanguage(r,f.language);if(audioLanguageCodes.length>1)f.language="";else if(languageDetailValue)f.language=languageDetailValue;out.language=f.language||null;out.originalLanguage=f.originalLanguage||null;out.languageTracks=f.languageTracks||[];if(f.codec)out.codec=f.codec;if(f.resolution)out.resolution=f.resolution;var audioCombined=uniq((f.audioTech||[]).concat([f.audioCodec,f.audioChannels,f.audioSampleRate].filter(Boolean))).join(" ");if(audioCombined)out.audio=audioCombined;if(f.duration)out.duration=f.duration;if(f.sourceType)out.sourceType=f.sourceType;if(f.releaseType)out.releaseType=f.releaseType;if(f.format)out.format=f.format;if(f.ageRating)out.ageRating=f.ageRating;if(f.ageRatingCountry)out.ageRatingCountry=f.ageRatingCountry;out.badgeIds=badgeIds(f);out.displayBadges=badgeLabels(f);out.presentationFacts=f;var provider=providerName(r),media=mediaLine(meta,q),fs=fileSize(r),technical=technicalLine(f,fs),timing=durationAgeLine(f),lang=languageLine(f),lines=[];if(media)lines.push(((q.mediaType==="tv"||q.mediaType==="series"||q.mediaType==="anime")?"📺 ":"🎬 ")+media);if(timing)lines.push(timing);if(lang)lines.push(lang);if(technical)lines.push(technical);out.title=provider+(f.quality?" - "+qualityLabel(f.quality):"");out.name=out.title;if(!f.quality&&tvFallback){out.title=provider+" - "+tvFallback;out.name=out.title}out.description=lines.join("\n");if(out.description)out.size=out.description;else if(fs)out.size=fs;else if("size" in out)delete out.size;return out}
function install(o,k){if(!o||typeof o[k]!=="function"||o[k].__nuvioGlobalStreamPresentationV1)return false;var native=o[k];var wrap=async function(){var q=req(arguments),v=await native.apply(this,arguments),x=slot(v);if(!x||!x.list.length)return v;var meta=null;try{meta=await coreTmdb(q)}catch(_e){}var expanded=[];x.list.forEach(function(r){expandHlsVariantRows(r).forEach(function(variant){expanded.push(present(variant,meta,q))})});return rebuild(v,x,expanded)};wrap.__nuvioGlobalStreamPresentationV1=true;o[k]=wrap;return true}
installJvmSafeStreamStringify();
var ok=false;try{if(typeof module!=="undefined"&&module.exports){ok=install(module.exports,"getStreams")||install(module.exports,"streams")}}catch(_e){}try{if(g&&typeof g.getStreams==="function"){if(ok&&typeof module!=="undefined"&&module.exports)g.getStreams=module.exports.getStreams;else install(g,"getStreams")}}catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this,CONFIG_PLACEHOLDER);
'''.replace("MARKER_PLACEHOLDER", marker).replace("CONFIG_PLACEHOLDER", serialized)
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data=payload,
    )
