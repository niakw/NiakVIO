#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "provider_patches"))

import french_manga_dle_runtime_v1 as fm

wrapper = fm._french_manga_wrapper()
assert fm.SEARCH_ITEM_MARKER in wrapper
assert "location\\.href" in wrapper
assert "search-title|search-item-title" in wrapper
assert "href.match(/\\/(\\d+)-/)" in wrapper
assert "manga_episodes_api.php" in wrapper
assert "NIAKVIO_DLE_ANIME_SOURCE_IDENTITY_V2" in wrapper
assert "provider-source-coordinate-v1" in wrapper
assert wrapper.count("NIAKVIO_PROVIDER_RUNTIME_RESOLVER_V1") == 1

config = {
    "base": "https://w16.french-manga.net",
    "provider": "french-manga",
    "name": "French-Manga",
    "userAgent": "NiakVIO-test",
    "maxStreams": 6,
}
runtime = wrapper.replace("CONFIG_PLACEHOLDER", json.dumps(config, separators=(",", ":")))
harness = r'''
let mode="normal",calls=[];
globalThis._crawlDirectMedia=async function(players){return players.map(url=>({url}));};
globalThis.__nuvioCoreGetTmdbDataV1=async function(){
  return {metadata:{name:"Jujutsu Kaisen",alternative_titles:{results:[]}}};
};
globalThis.fetch=async function(url,opts){
  url=String(url);calls.push(url);
  if(url==="https://w16.french-manga.net/engine/ajax/search.php"){
    const html=mode==="wrong"
      ? `<div class='search-item' onclick="location.href='/1498036-jujutsu-kaisen-saison-2-2023.html'"><div class='search-title'>Jujutsu Kaisen - Saison 2</div></div>`
      : `<div class='search-item' onclick="location.href='/1498036-jujutsu-kaisen-saison-2-2023.html'"><div class='search-title'>Jujutsu Kaisen - Saison 2</div></div><div class='search-item' onclick="location.href='/1497198-jujutsu-kaisen-saison-1-2020.html'"><div class='search-title'>Jujutsu Kaisen - Saison 1</div></div>`;
    return {ok:true,status:200,url,headers:{get:()=> "text/html"},text:async()=>html};
  }
  if(url==="https://w16.french-manga.net/engine/ajax/manga_episodes_api.php?id=1497198"){
    return {ok:true,status:200,url,headers:{get:()=> "application/json"},text:async()=>JSON.stringify({vf:{"1":{vidzy:"https://vidzy.test/embed-a.html"}},vostfr:{"1":{vidzy:"https://vidzy.test/embed-b.html"}}})};
  }
  if(url.includes("id=1498036")) throw new Error("wrong-season news id must never execute for S01");
  return {ok:false,status:404,url,headers:{get:()=> "text/plain"},text:async()=>""};
};
''' + runtime + r'''
;(async()=>{
  const resolver=globalThis.__niakvioProviderRuntimeResolverV1;
  if(!resolver||typeof resolver.resolve!=="function")throw new Error("resolver missing");
  const req={canonicalMediaType:"anime",tmdbId:"95479",season:1,episode:1,tmdbMetadata:{name:"Jujutsu Kaisen"}};
  let rows=await resolver.resolve([req]);
  if(rows.length!==2)throw new Error("expected two exact S01E01 rows, got "+rows.length);
  if(!calls.some(x=>x.endsWith("id=1497198")))throw new Error("season-aware news id selection failed");
  for(const row of rows){
    if(row.niakvioIdentityAuthority!=="provider-source-coordinate-v1")throw new Error("source authority missing");
    if(row.niakvioIdentitySourceTitle!=="Jujutsu Kaisen")throw new Error("provider-derived base title mismatch: "+row.niakvioIdentitySourceTitle);
    if(row.niakvioIdentityMediaType!=="anime"||row.niakvioIdentitySeason!==1||row.niakvioIdentityEpisode!==1)throw new Error("source coordinates mismatch");
    if(row.niakvioPresentationOnly!==true)throw new Error("source identity must remain presentation-only");
  }
  mode="wrong";calls=[];rows=await resolver.resolve([req]);
  if(rows.length!==0)throw new Error("wrong-season-only catalogue must fail closed");
  if(calls.some(x=>x.includes("manga_episodes_api.php")))throw new Error("wrong season must fail before episode API");
  console.log("FRENCH_MANGA_DLE_IDENTITY_V2_OK rows=2 source_title=Jujutsu_Kaisen season=1 episode=1 wrong_season_network=0");
})().catch(e=>{console.error(e);process.exit(1)});
'''
with tempfile.TemporaryDirectory() as td:
    path = Path(td) / "french-manga-dle-identity.cjs"
    path.write_text(harness, encoding="utf-8")
    result = subprocess.run(["node", str(path)], cwd=ROOT, text=True, capture_output=True)
    if result.returncode:
        raise AssertionError(result.stdout + result.stderr)
    assert "FRENCH_MANGA_DLE_IDENTITY_V2_OK" in result.stdout

print("french-manga live search-item adapter + shared DLE identity contract passed")
