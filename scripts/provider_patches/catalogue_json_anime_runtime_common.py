#!/usr/bin/env python3
"""Reusable, first-party source-owned JSON anime catalogue + season reader Lego.

The upstream provider is an observation/oracle only; never execute its code,
retain signed URLs or infer correct content from a caller's requested title.
"""
from __future__ import annotations

CATALOGUE_JSON_SEASONS_JS = r'''
/* NIAKVIO_CATALOGUE_JSON_SEASONS_SOURCE_FAMILY_V1 */
function catalogueJsonSafeHost(url) {
  try {
    var parsed=new URL(url),host=parsed.hostname.toLowerCase();
    if(parsed.protocol!=="https:"||parsed.username||parsed.password||!host)return false;
    if(host==="localhost"||host.endsWith(".localhost")||host.endsWith(".local")
        ||host.endsWith(".internal")||host==="0.0.0.0"||host==="[::1]"
        ||/^(?:127|10|192\.168|169\.254)\./.test(host)
        ||/^172\.(?:1[6-9]|2\d|3[01])\./.test(host))return false;
    return true;
  }catch(_e){return false}
}
/* NIAKVIO_CATALOGUE_JSON_SOURCE_REDIRECT_V2
   Source-pinned root JSON may return a same-slug detail from a moved HTTPS
   provider domain. Accept the actual response redirect, never guess a host.
   No relocation of the catalogue authority or a different content path. */
function catalogueJsonSamePathRedirect(requestUrl, finalUrl, originalOrigin, kind,allowed) {
  if(kind!=="html"||allowed!==true||!catalogueJsonSafeHost(finalUrl.toString()))return false;
  try {
    var requested=new URL(requestUrl);
    if(requested.origin!==originalOrigin||requested.search||requested.hash)return false;
    if(finalUrl.search||finalUrl.hash)return false;
    var path=requested.pathname.replace(/\/+$/,"");
    if(!/^\/anime\/[a-z0-9][a-z0-9-]{0,180}$/i.test(path))return false;
    return finalUrl.pathname.replace(/\/+$/,"")===path;
  }catch(_e){return false}
}
async function catalogueJsonRequest(url,kind,referer,expectedOrigin,allowRelocated) {
  if(!catalogueJsonSafeHost(url))return null;
  try {
    var response=await g.fetch(url,{headers:{
      "User-Agent":c.userAgent,"Accept":kind==="json"?"application/json,text/plain,*/*":"text/html,application/xhtml+xml,*/*",
      "Accept-Language":"fr-FR,fr;q=0.9","Referer":referer
    }});
    if(!response||!response.ok)return null;
    var finalUrl=new URL(response.url||url);
    if(finalUrl.origin!==expectedOrigin
      && !catalogueJsonSamePathRedirect(url,finalUrl,expectedOrigin,kind,allowRelocated))return null;
    return response;
  }catch(_e){return null}
}
function catalogueJsonSeasonNumber(name) {
  var match=s(name).match(/(?:saison|season)\s*0*(\d{1,3})(?:\D|$)/i);
  return match?Number(match[1]):null;
}
function catalogueJsonSourceTitle(entry,aliases) {
  var source=s(entry&&entry.name),candidate=norm(source);
  if(!source||source.length>200||candidate.length<6)return "";
  for(var i=0;i<arr(aliases).length;i++)if(norm(aliases[i])===candidate)return source;
  return "";
}
async function catalogueJsonSeasons(meta) {
  // Runs only in the candidate with a source-pinned, cross-route JSON plan.
  var base=s(c.base).replace(/\/+$/,""),root;
  try {root=new URL(base);if((root.pathname!==""&&root.pathname!=="/")||root.search||root.hash)return []}
  catch(_e){return []}
  if(!catalogueJsonSafeHost(base))return [];
  if(!Number.isInteger(meta.season)||meta.season<1||meta.season>1000
      ||!Number.isInteger(meta.episode)||meta.episode<1||meta.episode>10000)return [];
  var catalogResponse=await catalogueJsonRequest(root.origin+"/fr/data/search.json","json",root.origin+"/",root.origin);
  if(!catalogResponse)return [];
  var catalog;
  try{catalog=await catalogResponse.json()}catch(_e){return []}
  if(!Array.isArray(catalog)||catalog.length===0||catalog.length>10000)return [];
  var picked=null,sourceName="",ambiguous=false;
  for(var i=0;i<catalog.length;i++){
    var entry=catalog[i];if(!entry||typeof entry!=="object")continue;
    var owned=catalogueJsonSourceTitle(entry,meta.aliases);
    var sl=s(entry.slug);
    if(!owned||!/^[a-z0-9][a-z0-9-]{0,180}$/i.test(sl))continue;
    if(picked&&picked.slug!==sl){ambiguous=true;break}
    picked={slug:sl,name:owned};sourceName=owned;
  }
  if(!picked||ambiguous)return [];
  var detail=root.origin+"/anime/"+encodeURIComponent(picked.slug);
  var pageResponse=await catalogueJsonRequest(detail,"html",root.origin+"/",root.origin,true);
  if(!pageResponse)return [];
  var resolvedDetail=s(pageResponse.url||detail);
  if(!catalogueJsonSafeHost(resolvedDetail))return [];
  var page="";
  try{page=await pageResponse.text()}catch(_e){return []}
  if(typeof page!=="string"||page.length>1048576||page.length<40)return [];
  var scripts=/<script\b([^>]{0,500})>([\s\S]{1,700000}?)<\/script\b[^>]*>/gi,hit,seasonRaw="",scanned=0;
  while((hit=scripts.exec(page))!==null&&scanned++<48){
    if(/\bid\s*=\s*(["'])js-seasons-data\1/i.test(hit[1])){
      seasonRaw=hit[2];break;
    }
  }
  if(!seasonRaw)return [];
  var seasons;
  try{seasons=JSON.parse(seasonRaw)}catch(_e){return []}
  if(!Array.isArray(seasons)||seasons.length===0||seasons.length>50)return [];
  var parts=[];
  for(var si=0;si<seasons.length;si++){
    var section=seasons[si];if(!section||typeof section!=="object")continue;
    var seasonName=s(section.name);
    if(/(?:film|movie|oav|ova)(?:\b|$)/i.test(seasonName))continue;
    if(catalogueJsonSeasonNumber(seasonName)!==meta.season)continue;
    var ep=section.episods;
    if(!ep||typeof ep!=="object")continue;
    var partMatch=seasonName.match(/(?:partie|part|cour)\s*0*(\d{1,2})/i);
    parts.push({episodeMap:ep,part:partMatch?Number(partMatch[1]):1});
  }
  if(!parts.length)return [];
  parts.sort(function(x,y){return x.part-y.part});
  var candidates=[],keys=["vf","vostfr","en"];
  for(var li=0;li<keys.length;li++){
    var lang=keys[li],seen=Object.create(null),matching=[];
    for(var pi=0;pi<parts.length;pi++){
      var episodes=parts[pi].episodeMap[lang];
      if(!Array.isArray(episodes)||episodes.length>1500)continue;
      for(var ei=0;ei<episodes.length;ei++){
        var row=episodes[ei];if(!row||typeof row!=="object")continue;
        if(Number(row.num)!==meta.episode||!Array.isArray(row.players))continue;
        matching.push(row);
      }
    }
    // Multiple parts with identical ordinal are ambiguous unless only one
    // part has that episode. Never select by first array index.
    if(matching.length!==1)continue;
    var players=matching[0].players.slice(0,40);
    for(var ri=0;ri<players.length&&ri<40;ri++){
      var player=players[ri],src=s(player&&player.src);
      if(!catalogueJsonSafeHost(src)||seen[src])continue;
      seen[src]=true;
      candidates.push({url:src,language:lang});
    }
  }
  if(!candidates.length)return [];
  var output=[],langCounts=Object.create(null),seenStream=Object.create(null);
  for(var ci=0;ci<candidates.length&&ci<40&&output.length<40;ci++){
    var player=candidates[ci],label=player.language.toUpperCase();
    if((langCounts[label]||0)>=2)continue;
    var rows=[];
    try{if(typeof _crawlDirectMedia==="function")
      rows=await _crawlDirectMedia([player.url],resolvedDetail,3)}catch(_e){rows=[]}
    if(!Array.isArray(rows))continue;
    for(var ri=0;ri<rows.length&&output.length<40;ri++){
      var row=rows[ri];if(!row||!catalogueJsonSafeHost(row.url))continue;
      if(typeof _directMedia==="function"&&!_directMedia(row.url))continue;
      var key=label+"|"+row.url;if(seenStream[key])continue;
      seenStream[key]=true;
      var copy=Object.assign({},row);
      copy.name=c.name+" ["+label+"] S"+meta.season+"E"+meta.episode;
      copy.title=c.name+" "+sourceName+" S"+meta.season+"E"+meta.episode+" ["+label+"]";
      copy.language=label==="VF"?"VF":label==="VOSTFR"?"VOSTFR":"VO";
      copy.provider=c.provider;
      // These source coordinates come from the provider's JSON catalogue,
      // explicit season section, episode.num and player list, not request UI.
      copy.niakvioIdentityAuthority="provider-source-coordinate-v1";
      copy.niakvioIdentitySourceTitle=sourceName;
      copy.niakvioIdentityMediaType="anime";
      copy.niakvioIdentitySeason=meta.season;
      copy.niakvioIdentityEpisode=meta.episode;
      copy.niakvioPresentationOnly=true;
      if(!copy.headers)copy.headers={Referer:resolvedDetail};
      output.push(copy);langCounts[label]=(langCounts[label]||0)+1;
      if(langCounts[label]>=2)break;
    }
  }
  return output;
}
'''
