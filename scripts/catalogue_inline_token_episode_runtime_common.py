#!/usr/bin/env python3
"""Reusable, ephemeral source-owned inline episode slot → player link Lego.

No untrusted upstream JavaScript runs. Opaque page IDs/session values remain
in-memory per request; only the common terminal media crawler returns media.
"""
from __future__ import annotations

INLINE_EPISODE_SCRIPT = r'''
/* NIAKVIO_CATALOGUE_INLINE_TOKEN_EPISODE_FAMILY_V1 */
/* NIAKVIO_CATALOGUE_SOURCE_OWNED_SEARCH_CARDS_V1
   Current catalogue cards carry source-owned data-nom title and data-url.
   A no-hit/default recommendation cannot authorize another series. */
async function inlineCatalogueSlugs(base, query) {
  if(!txt(query)||slug(query).length<6)return [];
  var configured;
  try { configured=new URL(base); }
  catch(_e){return []}
  if(configured.protocol!=="https:"||configured.username||configured.password)return [];
  var request=configured.origin+"/catalogue/?search="+encodeURIComponent(query)+"&page=1",response;
  try{
    response=typeof _fetch==="function"
      ?await _fetch(request,{headers:{Referer:configured.origin+"/",Accept:"text/html,application/xhtml+xml,*/*"}})
      :await g.fetch(request,{headers:{Referer:configured.origin+"/",Accept:"text/html,application/xhtml+xml,*/*"}});
    if(!response||!response.ok)return [];
    var finalUrl=new URL(response.url||request);
    if(finalUrl.origin!==configured.origin||finalUrl.pathname!=="/catalogue/")return [];
  }catch(_e){return []}
  var html="";
  try{html=await response.text()}catch(_e){return []}
  if(typeof html!=="string"||html.length>262144||html.length<30)return [];
  var out=[],re=/<(?:div|a)\b([^>]{1,1400})>/gi,m,seen=Object.create(null),scanned=0;
  while((m=re.exec(html))!==null&&scanned++<180&&out.length<4){
    var attrs=m[1],name=/\bdata-nom\s*=\s*(["'])([^"']{1,250})\1/i.exec(attrs);
    var link=/\bdata-url\s*=\s*(["'])([^"']{1,900})\1/i.exec(attrs);
    if(!name||!link||slug(name[2])!==slug(query))continue;
    try{
      var parsed=new URL(link[2].replace(/&amp;/gi,"&"),configured.origin);
      var hit=/^\/catalogue\/([a-z0-9][a-z0-9-]{0,180})\/?$/i.exec(parsed.pathname);
      if(parsed.origin!==configured.origin||!hit||parsed.search||parsed.hash)continue;
      if(!seen[hit[1]]){seen[hit[1]]=true;out.push(hit[1])}
    }catch(_e){}
  }
  return out;
}

/* NIAKVIO_CATALOGUE_INLINE_SOURCE_TITLE_SCANNER_V2
   Source-title evidence is visible text, never a tag attribute or UI label.
   A tag with a quoted '>' is not an end tag; malformed markup fails closed. */
function inlineSourceTitleText(value) {
  var src=txt(value),out="",inside=false,quote="";
  if(src.length>1200)return "";
  for(var i=0;i<src.length;i++){
    var ch=src.charAt(i);
    if(inside){
      if(quote){if(ch===quote)quote=""}
      else if(ch==='"'||ch==="'")quote=ch;
      else if(ch===">"){inside=false;out+=" "}
    }else if(ch==="<"){
      var next=src.charAt(i+1);
      if(!/[A-Za-z/!]/.test(next))return "";
      inside=true;out+=" ";
    }else out+=ch;
  }
  if(inside)return "";
  return txt(out).replace(/&(?:amp|nbsp|quot);/gi," ").replace(/\s+/g," ").trim();
}

async function inlineEpisodeSources(base, catalogueSlug, lang, q, requestedTitles) {
  if(q.type==="movie"||!/^[a-z0-9][a-z0-9-]{0,180}$/i.test(txt(catalogueSlug)))return [];
  if(!Number.isInteger(q.season)||q.season<0||!Number.isInteger(q.episode)||q.episode<1)return [];
  if(!/^(?:vf|vostfr|vo|vff|vfq)$/i.test(txt(lang)))return [];
  var configured;
  try { configured=new URL(base); }
  catch(_e){return []}
  if(configured.protocol!=="https:"||configured.username||configured.password)return [];
  var url=configured.origin+"/catalogue/"+encodeURIComponent(catalogueSlug)+"/saison"+q.season+"/"+lang+"/";
  var response;
  try{
    response=typeof _fetch==="function"
      ?await _fetch(url,{headers:{Referer:configured.origin+"/",Accept:"text/html,application/xhtml+xml,*/*"}})
      :await g.fetch(url,{headers:{Referer:configured.origin+"/",Accept:"text/html,application/xhtml+xml,*/*"}});
    if(!response||!response.ok)return [];
  }catch(_e){return []}
  var page;
  try{
    page=new URL(response.url||url);
    if(page.origin!==configured.origin||!/^\/catalogue\//.test(page.pathname))return [];
  }catch(_e){return []}
  var html="";
  try{html=await response.text()}catch(_e){return []}
  if(typeof html!=="string"||html.length>262144||html.length<35)return [];
  var h1=/<h1\b[^>]*>([\s\S]{1,700}?)<\/h1>/i.exec(html);
  if(!h1)return [];
  // The actual title must be source-owned, NOT copied from request metadata.
  var sourceTitle=inlineSourceTitleText(h1[1]);
  var titleSlug=slug(sourceTitle.replace(/\s*[-|—]\s*(?:saison|season)\s*\d{1,3}\s*$/i,""));
  if(!(requestedTitles||[]).some(function(v){return slug(v).length>=6&&slug(v)===titleSlug}))return [];
  var scripts="",scriptRe=/<script\b[^>]*>([\s\S]*?)<\/script\b[^>]*>/gi,scriptMatch,count=0;
  while((scriptMatch=scriptRe.exec(html))!==null&&count++<32){
    if(scripts.length+scriptMatch[1].length>150000)return [];
    scripts+="\n"+scriptMatch[1];
  }
  var jeton=/\b(?:var|let|const)\s+epsJeton\s*=\s*(["'])([A-Za-z0-9._:-]{3,256})\1/.exec(scripts);
  if(!jeton)return [];
  var tokens=[],slotRe=/\b(?:var|let|const)\s+eps(\d{1,2})\s*=\s*(\[[^\]]{0,8192}\])\s*;?/g,slot;
  while((slot=slotRe.exec(scripts))!==null&&tokens.length<20){
    var values;
    try{values=JSON.parse(slot[2])}catch(_e){continue}
    if(!Array.isArray(values)||values.length>1500)continue;
    // epsN identifies a reader SLOT. Array INDEX selects episode.
    // Never compact empty slots or silently default to episode 1.
    var raw=values[q.episode-1],hit=typeof raw==="string"
      ?/^lien:([A-Za-z0-9._:-]{1,200})$/.exec(raw):null;
    if(hit)tokens.push({index:Number(slot[1]),link:hit[1]});
  }
  tokens.sort(function(a,b){return a.index-b.index});
  var out=[],used=Object.create(null);
  for(var i=0;i<tokens.length&&i<6&&out.length<c.targetStreams;i++){
    var token=tokens[i],key=token.index+":"+token.link;
    if(used[key])continue;
    used[key]=true;
    var linkUrl=configured.origin+"/api/lien.php?j="+encodeURIComponent(jeton[2])+"&l="+encodeURIComponent(token.link);
    var linkResponse;
    try{
      linkResponse=typeof _fetch==="function"
        ?await _fetch(linkUrl,{headers:{Referer:page.toString(),Accept:"application/json,text/plain,*/*"}})
        :await g.fetch(linkUrl,{headers:{Referer:page.toString(),Accept:"application/json,text/plain,*/*"}});
      if(!linkResponse||!linkResponse.ok)continue;
    }catch(_e){continue}
    var resolved;
    try{
      var data=await linkResponse.json();
      resolved=new URL(txt(data&&data.u));
      if(resolved.protocol!=="https:"||resolved.username||resolved.password)continue;
      var hostname=resolved.hostname.toLowerCase();
      if(hostname==="localhost"||hostname.endsWith(".localhost")||hostname.endsWith(".local")
        ||hostname==="0.0.0.0"||hostname==="[::1]"
        ||/^(?:127|10|192\.168)\./.test(hostname)
        ||/^172\.(?:1[6-9]|2\d|3[01])\./.test(hostname))continue;
    }catch(_e){continue}
    // An iframe is not terminal media; resolve through existing shared Core.
    var rows=await direct(resolved.toString(),page.toString());
    if(!Array.isArray(rows))continue;
    for(var j=0;j<rows.length&&out.length<c.targetStreams;j++){
      var row=rows[j];if(!row||typeof row!=="object"||!/^https:\/\//i.test(txt(row.url)))continue;
      var copy=Object.assign({},row);
      copy.name=copy.name||"Anime-Sama";
      copy.title=copy.title||("Anime-Sama "+lang.toUpperCase()+" Reader "+token.index);
      copy.language=lang.toLowerCase()==="vf"?"VF":lang.toUpperCase();
      copy.provider=copy.provider||"anime-sama";
      out.push(copy);
    }
  }
  return out;
}
'''
