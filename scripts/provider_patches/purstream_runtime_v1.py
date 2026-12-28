#!/usr/bin/env python3
"""Purstream runtime Lego (official API catalogue -> direct source probe).

The upstream Purstream API (api.purstream.ad / api.purstream.bot, same
backend) exposes a catalogue search and a typed stream endpoint.  Source names
can differ from the TMDB main title by an official prefix (for example
"Star Wars : The Mandalorian and Grogu" for TMDB 1228710 "The Mandalorian and
Grogu"), which makes the strict slug comparison drop real provider sources.
This Lego keeps the existing runtime result first, and only when it is empty
re-queries the official API with a bounded token-containment title/year match
and probes every returned source URL itself (HTTP 200/206 + MP4/HLS prefix)
before emitting it.

No upstream JavaScript is embedded or executed.  Identity fields use the
existing provider-source-catalogue-movie-v1 authority already present in the
bundle (provider catalogue title + release year bound to the same provider id
used by the typed stream endpoint).
"""
from __future__ import annotations

from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.PURSTREAM.RUNTIME.V1"
MARKER = "NIAKVIO_PURSTREAM_RUNTIME_V1"

WRAPPER = r'''/* NIAKVIO_PURSTREAM_RUNTIME_V1 */
;(function(g){
  "use strict";
  try{
    if(typeof module==="undefined"||!module.exports||typeof module.exports.getStreams!=="function")return;
    var original=module.exports.getStreams;
    if(original.__niakvioPurstreamRuntimeV1)return;
    var UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/145.0.0.0 Safari/537.36";
    var API=["https://api.purstream.ad/api/v1","https://api.purstream.bot/api/v1"];
    function s(v){return String(v==null?"":v).trim()}
    function norm(v){var x=s(v).toLowerCase();try{x=x.normalize("NFD").replace(/[\u0300-\u036f]/g,"")}catch(_e){}return x.replace(/[^a-z0-9]+/g," ").trim()}
    function cleanTitle(v){return s(v).replace(/\s*\(\d{4}\)\s*$/,"").replace(/\s+s\d{1,3}\s*e\d{1,4}\s*$/i,"").trim()}
    function tokens(v){var n=norm(v);return n?n.split(" "):[]}
    function containsAll(big,small){if(!small.length)return false;var map={};for(var i=0;i<big.length;i++)map[big[i]]=1;for(var j=0;j<small.length;j++){if(!map[small[j]])return false}return true}
    function titleScore(source,candidates){
      var ns=norm(source);if(!ns)return 0;
      var ts=tokens(source),best=0;
      for(var i=0;i<candidates.length;i++){
        var nc=norm(candidates[i]);if(!nc)continue;
        if(ns===nc)return 100;
        var tc=tokens(candidates[i]);
        if(tc.length&&containsAll(ts,tc)){var a=88-Math.max(0,ts.length-tc.length);if(a>best)best=a}
        else if(ts.length&&containsAll(tc,ts)){var b=82-Math.max(0,tc.length-ts.length);if(b>best)best=b}
        else if(ns.replace(/ /g,"").indexOf(nc.replace(/ /g,""))>=0||nc.replace(/ /g,"").indexOf(ns.replace(/ /g,""))>=0){if(70>best)best=70}
      }
      return best;
    }
    function qualityOf(v){var m=s(v).match(/\b(2160p|1440p|1080p|720p|480p|360p|4K)\b/i);if(!m)return"HD";var q=m[1];return /^4k$/i.test(q)?"2160p":q.toLowerCase()}
    function langOf(v){var u=s(v).toUpperCase();if(u.indexOf("VOSTFR")>=0)return"VOSTFR";if(u.indexOf("MULTI")>=0)return"MULTI";if(u.indexOf("VF")>=0)return"VF";return"MULTI"}
    function parseArgs(args){
      var first=args&&args[0],obj=first&&typeof first==="object"&&!Array.isArray(first)?first:null,ctx={};
      try{ctx=g.__nuvioMediaContext||{}}catch(_e){}
      var id=s((obj&&(obj.tmdbId||obj.tmdb_id||obj.id))||(typeof first==="string"||typeof first==="number"?first:"")||ctx.tmdbId).replace(/^tmdb:/i,"").split(":")[0];
      var mt=s((obj&&(obj.nuvioInputMediaType||obj.semanticType||obj.canonicalMediaType||obj.mediaType||obj.media_type||obj.type))||(typeof args[1]==="string"?args[1]:"")||ctx.nuvioInputMediaType||ctx.mediaType||ctx.type||"movie").toLowerCase();
      if(mt==="series"||mt==="show")mt="tv";
      var seasonRaw=obj&&obj.season!=null?obj.season:(args[2]!=null?args[2]:ctx.season);
      var episodeRaw=obj&&obj.episode!=null?obj.episode:(args[3]!=null?args[3]:ctx.episode);
      return{id:id,media:mt,season:Number(seasonRaw),episode:Number(episodeRaw),obj:obj,ctx:ctx};
    }
    async function metadata(q){
      var obj=q.obj||{},ctx=q.ctx||{};
      var direct=obj.tmdbMetadata||obj.tmdb_metadata||obj.metadata||ctx.tmdbMetadata||ctx.metadata;
      if(direct&&direct.state==="ok"&&direct.metadata)direct=direct.metadata;
      if(direct&&typeof direct==="object"&&(direct.title||direct.name||direct.original_title))return direct;
      try{
        var fn=g.__nuvioCoreGetTmdbDataV1;
        if(typeof fn==="function"){
          var ns=q.media==="movie"?"movie":"tv";
          var r=await fn({tmdbId:q.id,mediaType:ns,tmdbNamespace:ns,season:q.season,episode:q.episode});
          if(r&&r.state==="ok"&&r.metadata)return r.metadata;
          if(r&&r.metadata&&typeof r.metadata==="object")return r.metadata;
          if(r&&typeof r==="object"&&(r.title||r.name))return r;
        }
      }catch(_e){}
      try{
        var cache=g.__nuvioTmdbMetadataCacheV1;
        var key=(q.media==="movie"?"movie":"tv")+":"+q.id;
        var row=cache&&cache[key];
        if(row&&row.metadata&&(row.metadata.title||row.metadata.name))return row.metadata;
      }catch(_e){}
      return direct&&typeof direct==="object"?direct:{};
    }
    function titlesOf(md){
      var out=[],seen={};
      function add(v){var x=cleanTitle(v);if(!x)return;var k=norm(x);if(!k||seen[k])return;seen[k]=1;out.push(x)}
      md=md||{};
      add(md.title);add(md.name);add(md.original_title);add(md.original_name);
      if(Array.isArray(md.aliases))for(var i=0;i<md.aliases.length;i++)add(md.aliases[i]);
      var alt=md.alternative_titles||md.alternativeTitles;
      if(alt&&Array.isArray(alt.titles))for(var k=0;k<alt.titles.length;k++)add(alt.titles[k]&&alt.titles[k].title);
      if(alt&&Array.isArray(alt.results))for(var r=0;r<alt.results.length;r++)add(alt.results[r]&&(alt.results[r].title||alt.results[r].name));
      return out;
    }
    function yearOf(md){var y=s(md&&md.year);if(/^(19|20)\d{2}$/.test(y))return y;var d=s((md&&(md.release_date||md.first_air_date))||"").slice(0,4);return /^(19|20)\d{2}$/.test(d)?d:""}
    async function jget(url){
      try{
        var f=(g&&typeof g.fetch==="function")?g.fetch:fetch;
        var r=await f(url,{method:"GET",redirect:"follow",headers:{"Accept":"application/json,text/plain,*/*","Origin":"https://purstream.bot","Referer":"https://purstream.bot/","User-Agent":UA}});
        if(!r||!r.ok)return null;
        var t=await r.text();try{return JSON.parse(t)}catch(_e){return null}
      }catch(_e){return null}
    }
    async function searchItems(queries){
      for(var i=0;i<queries.length;i++){
        var query=s(queries[i]);if(!query)continue;
        for(var b=0;b<API.length;b++){
          var d=await jget(API[b]+"/search-bar/search/"+encodeURIComponent(query));
          var items=d&&d.data&&d.data.items;
          if(!items)continue;
          var movies=items.movies&&Array.isArray(items.movies.items)?items.movies.items:[];
          if(movies.length)return movies;
        }
      }
      return [];
    }
    async function probeDirect(url){
      if(!/^https?:\/\//i.test(url))return false;
      var controller=null;try{if(typeof AbortController!=="undefined")controller=new AbortController()}catch(_e){}
      var timer=setTimeout(function(){try{controller&&controller.abort()}catch(_e){}},8000);
      try{
        var f=(g&&typeof g.fetch==="function")?g.fetch:fetch;
        var r=await f(url,{method:"GET",redirect:"follow",headers:{"Accept":"application/vnd.apple.mpegurl,application/x-mpegURL,video/*,*/*;q=0.8","Range":"bytes=0-32767","User-Agent":UA,"Referer":"https://purstream.bot/"},signal:controller?controller.signal:undefined});
        if(!r||!r.ok)return false;
        var finalUrl=s(r.url)||url;
        var ct=s(r.headers&&typeof r.headers.get==="function"?r.headers.get("content-type"):"").toLowerCase();
        var bytes=new Uint8Array(0);
        if(r.body&&typeof r.body.getReader==="function"){
          var reader=r.body.getReader(),chunks=[],total=0;
          try{
            while(total<4096){
              var chunk=await reader.read();
              if(!chunk||chunk.done)break;
              var value=chunk.value||new Uint8Array(0);
              if(!value.length)continue;
              if(total+value.length>4096)value=value.slice(0,4096-total);
              chunks.push(value);total+=value.length;
            }
          }finally{try{await reader.cancel()}catch(_e){};try{controller&&controller.abort()}catch(_e){}}
          bytes=new Uint8Array(total);var off=0;
          for(var ci=0;ci<chunks.length;ci++){bytes.set(chunks[ci],off);off+=chunks[ci].length}
        }else if(typeof r.arrayBuffer==="function"){
          var ab=await r.arrayBuffer();bytes=new Uint8Array(ab).slice(0,4096);
          try{controller&&controller.abort()}catch(_e){}
        }else if(typeof r.text==="function"){
          var tx=s(await r.text()).slice(0,4096);bytes=new Uint8Array(tx.length);
          for(var ti=0;ti<tx.length;ti++)bytes[ti]=tx.charCodeAt(ti)&255;
        }
        var head="";for(var i=0;i<Math.min(bytes.length,4096);i++)head+=String.fromCharCode(bytes[i]);
        if(/^\s*#EXTM3U/i.test(head))return true;
        if(ct.indexOf("video/")===0||ct.indexOf("audio/")===0)return true;
        if(/<(!doctype|html|head|body)\b/i.test(head.slice(0,300)))return false;
        if(bytes.length>=12){
          var box=String.fromCharCode(bytes[4],bytes[5],bytes[6],bytes[7]);
          if(box==="ftyp"||box==="moov"||box==="mdat"||box==="styp")return true;
          if(bytes[0]===26&&bytes[1]===69&&bytes[2]===223&&bytes[3]===163)return true;
          if(bytes[0]===31&&bytes[1]===139)return true;
        }
        if(/\.(?:mp4|m4v|webm|mkv|mov|m3u8?)(?:[?#]|$)/i.test(finalUrl)&&(r.status===200||r.status===206)&&bytes.length>0)return true;
        return false;
      }catch(_e){return false}finally{clearTimeout(timer)}
    }
    async function resolveMovie(q){
      var md=await metadata(q),titles=titlesOf(md),year=yearOf(md);
      if(!titles.length)return[];
      var queries=[];
      for(var i=0;i<titles.length;i++){var t=titles[i];if(t&&queries.indexOf(t)<0)queries.push(t);var noThe=t.replace(/^the\s+/i,"");if(noThe&&queries.indexOf(noThe)<0)queries.push(noThe);var beforeColon=t.split(/\s*[:：]\s*/)[0];if(beforeColon&&beforeColon.length>=3&&queries.indexOf(beforeColon)<0)queries.push(beforeColon)}
      var items=await searchItems(queries.slice(0,6));
      if(!items.length)return[];
      var ranked=[];
      for(var j=0;j<items.length;j++){
        var it=items[j]||{};if(it.type&&s(it.type).toLowerCase()!=="movie")continue;
        var score=titleScore(it.title,titles);
        if(score<70)continue;
        var itemYear=s(it.release_date||it.year||"").slice(0,4);
        if(year&&itemYear){if(itemYear!==year)continue;score+=20}
        ranked.push({item:it,score:score,itemYear:itemYear});
      }
      ranked.sort(function(a,b){return b.score-a.score});
      var rows=[],seen={};
      for(var k=0;k<ranked.length&&k<3;k++){
        var row=ranked[k],id=s(row.item.id);if(!/^\d{1,15}$/.test(id))continue;
        var out=null;
        for(var b=0;b<API.length&&!out;b++)out=await jget(API[b]+"/stream/"+id);
        var srcs=out&&out.data&&out.data.items&&Array.isArray(out.data.items.sources)?out.data.items.sources:[];
        for(var m=0;m<srcs.length&&rows.length<8;m++){
          var src=srcs[m]||{},url=s(src.stream_url||src.url);if(!url||seen[url])continue;seen[url]=1;
          var ok=await probeDirect(url);if(!ok)continue;
          var sourceName=s(src.source_name)||"Purstream";
          var rowObj={
            name:"Purstream "+(qualityOf(sourceName)!=="HD"?qualityOf(sourceName)+" ":"")+sourceName,
            title:"Purstream "+sourceName,
            provider:"purstream",
            url:url,
            quality:qualityOf(sourceName),
            language:langOf(sourceName),
            isDirect:true,
            headers:{"User-Agent":UA,"Referer":"https://purstream.bot/","Origin":"https://purstream.bot"},
            niakvioIdentityAuthority:"provider-source-catalogue-movie-v1",
            niakvioIdentitySourceTitle:s(row.item.title)||titles[0],
            niakvioIdentitySourceYear:row.itemYear||year,
            niakvioIdentitySourceCatalogueBound:true,
            niakvioIdentityMediaType:"movie",
            niakvioPresentationOnly:true
          };
          rows.push(rowObj);
        }
      }
      return rows;
    }
    async function wrapped(){
      var rows=await original.apply(this,arguments);
      try{
        if(Array.isArray(rows)&&rows.length)return rows;
        var q=parseArgs(arguments);
        if(!/^[1-9]\d{0,15}$/.test(q.id))return rows;
        if(q.media!=="movie")return rows;
        var extra=await resolveMovie(q);
        if(extra.length)return extra;
      }catch(_e){}
      return rows;
    }
    wrapped.__niakvioPurstreamRuntimeV1=true;
    module.exports.getStreams=wrapped;
  }catch(_e){}
})(typeof globalThis!=="undefined"?globalThis:this);
'''


def apply(text: str, options: dict[str, Any] | None = None, **_kwargs: Any) -> str:
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        WRAPPER.strip(),
        data={
            "marker": MARKER,
            "runtimeFamily": "purstream-official-api-catalogue-title-token-match-probed-source-v1",
            "identityAuthority": "provider-source-catalogue-movie-v1",
            "upstreamJsExecuted": False,
            "legacyExecutableSeed": False,
            "playbackProofClaimed": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
