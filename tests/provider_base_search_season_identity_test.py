#!/usr/bin/env python3
"""Source-title vs same-season identity: real Zone-Streaming failure family.

Use the actual generated ProviderBase JS in an isolated JS VM. A generic
catalogue page from Census 49584991098 returned other shows' season-one
links, and Vimeo 105412070 is publicly a different documentary. A correctly
formed HLS video must NEVER confer the requested show's identity.
"""
from __future__ import annotations
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from provider_base_store import build_clean_provider_seed  # noqa: E402

model = {
    "providerId": "catalogue-oracle",
    "officialSite": "https://catalogue.example",
    "knownSite": "https://catalogue.example",
    "domainSubstitutions": {},
    "routes": [],
    "identityInput": {"mode": "catalog_search"},
    "strategy": "mixed_embed_resolver",
    "sourceRuntimeFamily": "catalogue-html-embed",
}
source = "var NIAKVIO_PROVIDER_MODEL = " + json.dumps(model) + ";\n"
source += build_clean_provider_seed("catalogue-oracle").decode("utf-8")
runner = r"""
const fs=require('fs'),vm=require('vm');
const source=fs.readFileSync(process.argv[2],'utf8');
const sandbox={module:{exports:{}},URL,URLSearchParams,console};
sandbox.globalThis=sandbox;
vm.createContext(sandbox);
vm.runInContext(source,sandbox,{timeout:5000});
function details(anchors,meta,kind,season){
 const html='<html><main>'+anchors.map(row=>'<a href="'+row[0]+'">'+row[1]+'</a>').join('')+'</main></html>';
 sandbox.__testHtml=html;sandbox.__testMeta=meta;sandbox.__testKind=kind;sandbox.__testSeason=season;
 return vm.runInContext('_spv4HtmlDetails(__testHtml,"https://catalogue.example/?s=x",__testMeta,__testKind,__testSeason)',sandbox,{timeout:5000});
}
const tv=details([
 ['/or-de-lui-saison-1-complete/','Or de lui Saison 1'],
 ['/genese-saison-1/','Genèse Saison 1'],
 ['/chair-tendre-saison-1/','Chair tendre Saison 1'],
 ['/category/series/the-queens-gambit/','Category: The Queen\'s Gambit'],
 ['/le-jeu-de-la-dame-saison-1/','Saison 1'],
 ['/post/87739','Le Jeu de la dame'],
],{title:"The Queen's Gambit",aliases:['Le Jeu de la dame'],year:2020},'tv',1);
const wrong=tv.filter(url=>/or-de-lui|genese|chair-tendre|category/.test(url));
if(wrong.length)throw Error('wrong-show same-season routes reached detail: '+JSON.stringify(wrong));
if(!tv.some(url=>url.includes('/le-jeu-de-la-dame-saison-1/')))throw Error('source owned title slug missing');
if(!tv.some(url=>url.includes('/post/87739')))throw Error('id-only route with own anchor label missing');
const movie=details([
 ['/post/12345','Interstellar (2014)'],
 ['/other-movie-2014','Other Movie (2014)'],
],{title:'Interstellar',aliases:[],year:2014},'movie',null);
if(movie.length!==1||!movie[0].includes('/post/12345'))throw Error('movie positive/negative '+JSON.stringify(movie));
const otherSeason=details([
 ['/or-de-lui-saison-2/','Or de lui saison 2'],
 ['/le-jeu-de-la-dame-saison-2/','Le Jeu de la dame saison 2'],
],{title:"The Queen's Gambit",aliases:['Le Jeu de la dame'],year:2020},'tv',1);
// Existing season mismatch gate remains a separate score/matching operation;
// the important invariant is that same-season unrelated title is rejected.
if(otherSeason.some(url=>url.includes('or-de-lui')))throw Error('other-series still accepted');
// V15 article bridge used to bypass the V37 filter: a matching article body
// could lend identity to an unrelated same-season anchor.
sandbox.__articleHtml='<article><h2>Le Jeu de la dame</h2>'+
 '<a href="/or-de-lui-saison-1-complete/">Or de lui Saison 1</a>'+
 '<a href="/post/87739">Le Jeu de la dame</a></article>';
const article=vm.runInContext('_spv4HtmlDetails(__articleHtml,"https://catalogue.example/?s=x",{title:"The Queen\'s Gambit",aliases:["Le Jeu de la dame"],year:2020},"tv",1)',sandbox,{timeout:5000});
if(article.some(url=>url.includes('or-de-lui')))throw Error('article bridge relayed unrelated show: '+JSON.stringify(article));
if(!article.some(url=>url.includes('/post/87739')))throw Error('article bridge dropped source-correlated good detail '+JSON.stringify(article));
sandbox.__articleHtml='<article><h2>Le Jeu de la dame</h2><a rel="bookmark" href="/genese-saison-1/">Genèse saison 1</a></article>';
const articleWrongOnly=vm.runInContext('_spv4HtmlDetails(__articleHtml,"https://catalogue.example/?s=x",{title:"The Queen\'s Gambit",aliases:["Le Jeu de la dame"],year:2020},"tv",1)',sandbox,{timeout:5000});
if(articleWrongOnly.length)throw Error('article bookmark borrowed title from article heading: '+JSON.stringify(articleWrongOnly));
console.log('FIELD_PROVIDER_BASE_TITLE_BEFORE_SEASON title_anchored=true id_label_anchored=true same_season_wrong_rejected=3 category_rejected=true movie_parity=true article_wrong_rejected=true native_playback=false publication=false');
// V39: execute actual generated _resolveHtml search -> candidate -> detail.
// V38 covered _spv4HtmlDetails, but generic _candidateScore could still
// select unrelated same-year /series/ links and resolve their video players.
sandbox.__v39Meta={title:"The Queen's Gambit",aliases:["Le Jeu de la dame"],year:2020,tmdbId:"87739"};
sandbox.__v39SearchHtml='<a href="/series/other-show-2020-saison-1/">Other Show season 1</a>'+
  '<a href="/category/series/le-jeu-de-la-dame/">Category</a>'+
  '<a href="/le-jeu-de-la-dame-saison-1/">Saison 1</a>'+
  '<a href="/post/87739">Le Jeu de la dame</a>';
sandbox.__v39Visited=[];
sandbox.__v39Fetch=async function(url){
  const target=String(url);
  sandbox.__v39Visited.push(target);
  let html="";
  if(target.includes("/search?")) html=sandbox.__v39SearchHtml;
  else if(target.includes("/le-jeu-de-la-dame-saison-1/") || target.includes("/post/87739"))
    html='<html><h1>Le Jeu de la dame</h1><video src="https://media.example/right.m3u8"></video></html>';
  else
    html='<html><h1>Other Show (2020)</h1><video src="https://media.example/wrong.m3u8"></video></html>';
  return {ok:true,status:200,url:target,headers:{get:()=> 'text/html'},text:async()=>html};
};
vm.runInContext('_searchUrls=function(){return ["https://catalogue.example/search?query=gambit"];};_crawlDirectMedia=async function(){return [];};_fetch=__v39Fetch;',sandbox,{timeout:5000});
(async function(){
  const wanted=await vm.runInContext('_resolveHtml(__v39Meta,"tv",1,1)',sandbox,{timeout:5000});
  if(!wanted.length || !wanted.some(row=>String(row.url).includes('/right.m3u8')))
    throw Error('localized search/source-label positives lost: '+JSON.stringify(wanted));
  if(wanted.some(row=>String(row.url).includes('/wrong.m3u8')))
    throw Error('unrelated player escaped generic HTML search identity: '+JSON.stringify(wanted));
  const visited=sandbox.__v39Visited;
  if(visited.some(url=>/other-show|\/category\//.test(url)))
    throw Error('unrelated catalogue detail fetched: '+JSON.stringify(visited));
  if(!visited.some(url=>url.includes('/post/87739')) ||
     !visited.some(url=>url.includes('/le-jeu-de-la-dame-saison-1/')))
    throw Error('opaque-ID and localized URL source correlation both required: '+JSON.stringify(visited));
  sandbox.__v39SearchHtml='<a href="/series/other-show-2020-saison-1/">Other Show 2020</a>';
  sandbox.__v39Visited.length=0;
  const negative=await vm.runInContext('_resolveHtml(__v39Meta,"tv",1,1)',sandbox,{timeout:5000});
  if(negative.length || sandbox.__v39Visited.length!==1)
    throw Error('wrong-only search must fail closed without fetching unrelated detail: '+JSON.stringify({negative,visits:sandbox.__v39Visited}));
  console.log('FIELD_PROVIDER_BASE_SOURCE_OWNED_HTML_V39 real_generated_html_pipeline=true wrong_same_year_rejected=true opaque_id_label_preserved=true localized_slug_preserved=true wrong_media_rejected=true native_playback=false publication=false');
})().catch(err=>{console.error(err);process.exitCode=1;});

"""
with tempfile.TemporaryDirectory() as td:
    folder=Path(td)
    js=folder/"base.cjs"
    js.write_text(source,encoding="utf-8")
    runner_path=folder/"test.cjs"
    runner_path.write_text(runner,encoding="utf-8")
    result=subprocess.run(["node",str(runner_path),str(js)],cwd=ROOT,text=True,
                          capture_output=True,timeout=35)
    assert result.returncode==0,(result.stdout,result.stderr)
    assert "FIELD_PROVIDER_BASE_TITLE_BEFORE_SEASON" in result.stdout,result.stdout
    print(result.stdout.strip())
