#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
PATCH = ROOT / "scripts" / "provider_patches" / "kurage_runtime_v1.py"
spec = importlib.util.spec_from_file_location("kurage_runtime_v1", PATCH)
assert spec is not None and spec.loader is not None
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

BASE = '"use strict";\nmodule.exports={getStreams:async()=>[]};\n'
PATCHED = mod.apply(BASE)
# Managed-fix metadata is encoded in FIXDATA; assert executable season-aware
# bytes instead of searching plaintext metadata labels inside the generated JS.
assert "NIAKVIO_KURAGE_RUNTIME_V1" in PATCHED
assert "function advanceSeason" in PATCHED
assert "anilistId:Number(ani.id)" in PATCHED
assert "NIAKVIO_KURAGE_SOURCE_COORDINATE_V2" in PATCHED
assert "sourceTitleMatch" in PATCHED
assert "sourceCatalogueBound" in PATCHED
assert "sourceEpisodeCoordinates" in PATCHED
assert "function mp4Dimensions(" in PATCHED
assert "function mp4DimensionsFor(" in PATCHED

NODE = r'''
const scenario=process.argv[3];
global.__nuvioCoreGetTmdbDataV1=async(req)=>({
  state:'ok',
  metadata:{id:280049,name:'Hell Mode',original_name:'Hell Mode',first_air_date:'2025-01-01'},
  episodeMetadata:{air_date:'2026-03-10'}
});
let trpcAnimeId=0,trpcEpisode=0,searchCalls=0,idCalls=0;
function seasonOne(withRelation){
  return {
    id:101,type:'ANIME',format:'TV',title:{english:'Hell Mode',romaji:'Hell Mode',native:null},
    startDate:{year:2025,month:1,day:1},episodes:12,
    relations:{edges:withRelation?[{relationType:'SEQUEL',node:{
      id:202,type:'ANIME',format:'TV',title:{english:'Hell Mode Season 2',romaji:'Hell Mode 2nd Season',native:null},
      startDate:{year:2026,month:1,day:1},episodes:12
    }}]:[]}
  };
}
function seasonTwo(){
  return {id:202,type:'ANIME',format:'TV',title:{english:'Hell Mode Season 2',romaji:'Hell Mode 2nd Season',native:null},startDate:{year:2026,month:1,day:1},episodes:12,relations:{edges:[]}};
}
global.fetch=async(url,opt={})=>{
  const text=String(url);
  if(text.includes('graphql.anilist.co')){
    const body=JSON.parse(String(opt.body||'{}'));
    if(body.variables&&body.variables.search){
      searchCalls++;
      const rows=scenario==='direct'?[seasonOne(false),seasonTwo()]
        : scenario==='wrongshow'?[{...seasonTwo(),id:999,title:{english:'Unrelated Season 2',romaji:'Totally Other Show Season 2',native:null}}]
        : scenario==='wrong-year'?[{...seasonOne(false),startDate:{year:2024,month:1,day:1}}]
        : [seasonOne(true)];
      return {ok:true,status:200,json:async()=>({data:{Page:{media:rows}}})};
    }
    if(body.variables&&body.variables.id){
      idCalls++;
      return {ok:true,status:200,json:async()=>({data:{Media:seasonOne(true)}})};
    }
    throw new Error('unexpected AniList query');
  }
  if(text.includes('/api/trpc/')){
    const parsed=new URL(text);
    const input=JSON.parse(parsed.searchParams.get('input'));
    const payload=input.json||{};
    if(parsed.pathname.endsWith('/catalog.anilistInfo')){
      const id=Number(payload.id);
      return {ok:true,status:200,json:async()=>({result:{data:{json:{id:scenario==='bad-catalogue'?999:id,anilistId:scenario==='bad-catalogue'?999:id}}}})};
    }
    if(parsed.pathname.endsWith('/episodes.source')){
      trpcAnimeId=Number(payload.animeId);
      trpcEpisode=Number(payload.episode);
      if(String(payload.language).toLowerCase()==='dub'){
        return {ok:true,status:200,json:async()=>({result:{data:{json:{available:false}}}})};
      }
      const url=scenario==='first'||scenario==='opaque'||scenario==='bad-catalogue'
        ?(scenario==='opaque'?'/api/proxy/master.m3u8':'/api/proxy/hell-mode-s1e1.m3u8')
        :scenario==='wrong-episode'?'/api/proxy/hell-mode-s2e11.m3u8':'/api/proxy/hell-mode-s2e10.m3u8';
      return {ok:true,status:200,json:async()=>({result:{data:{json:{available:true,sourceType:'mp4',url,label:'Server 2',language:'sub',servers:[{url,quality:'1080p',language:'sub',label:'Server 2',sourceType:'mp4'}]}}}})};
    }
    throw new Error('unexpected trpc path '+parsed.pathname);
  }
  throw new Error('unexpected fetch '+text);
};
require(process.argv[2]);
(async()=>{
  const runtime=global.__niakvioProviderRuntimeResolverV1;
  if(!runtime||runtime.provider!=='kurage')throw new Error('Kurage runtime not registered');
  const sourceFirst=['first','opaque','bad-catalogue','wrong-year'].includes(scenario);
  const targetSeason=sourceFirst?1:2,targetEpisode=sourceFirst?1:10;
  const out=await runtime.resolve([{tmdbId:'280049',canonicalMediaType:'anime',mediaType:'tv',season:targetSeason,episode:targetEpisode}],{});
  if(scenario==='wrongshow'||scenario==='wrong-year'){
    if(!Array.isArray(out)||out.length!==0||trpcAnimeId!==0)throw new Error('unrelated title or wrong initial year accepted');
    console.log('KURAGE_SEASON_IDENTITY_OK scenario='+scenario+' unrelated_source_identity_rejected=true');
    return;
  }
  if(scenario==='wrong-episode'){
    if(!Array.isArray(out)||out.length!==0||trpcEpisode!==10)throw new Error('source media wrong episode forwarded');
    console.log('KURAGE_SEASON_IDENTITY_OK scenario=wrong-episode source_coord_contradiction_rejected=true');
    return;
  }
  if(!Array.isArray(out)||out.length<1)throw new Error('no Kurage rows');
  const expectedAniId=sourceFirst?101:202;
  if(trpcAnimeId!==expectedAniId)throw new Error('wrong AniList season identity '+trpcAnimeId);
  if(trpcEpisode!==targetEpisode)throw new Error('wrong episode '+trpcEpisode);
  if(Number(out[0].anilistId)!==expectedAniId||Number(out[0].season)!==targetSeason||Number(out[0].episode)!==targetEpisode)throw new Error('output identity mismatch '+JSON.stringify(out[0]));
  if(scenario==='first'){
    if(out[0].language!=='ja'||out[0].sourceProvider!=='Server 2')
      throw new Error('audio language or server label missing '+JSON.stringify(out[0]));
    if(out[0].niakvioIdentityAuthority!=='provider-source-coordinate-v1'
      ||out[0].niakvioIdentitySourceTitle!=='Hell Mode'
      ||out[0].niakvioIdentitySeason!==1||out[0].niakvioIdentityEpisode!==1
      ||out[0].niakvioPresentationOnly!==true)throw new Error('independent source coordinate missing');
    const {streamIdentity}=require(process.cwd()+'/scripts/nuvio_client_lab.cjs');
    const result=streamIdentity(out[0],{tmdbId:'280049',mediaType:'anime',title:'Hell Mode',season:1,episode:1});
    if(result.status!=='match'||result.reason!=='provider_source_coordinate')throw new Error('source-owned identity did not join '+JSON.stringify(result));
    if(streamIdentity(out[0],{tmdbId:'280049',mediaType:'anime',title:'Hell Mode',season:1,episode:2}).status!=='contradiction')
      throw new Error('wrong requested episode passed identity');
  }else if(out[0].niakvioIdentityAuthority!==undefined){
    throw new Error('request-only or unbound source coordinates cannot be treated as independent '+scenario);
  }
  if(searchCalls!==1)throw new Error('unexpected search count '+searchCalls);
  if(scenario==='direct'&&idCalls!==0)throw new Error('direct season match should not hydrate base');
  // An unsupported S00 or invalid E00 must never silently fetch S01/E01.
  // No AniList/TRPC network or season+episode metadata mutation is allowed.
  const before=[searchCalls,idCalls,trpcAnimeId,trpcEpisode];
  for(const query of [
    [{tmdbId:'280049',canonicalMediaType:'anime',season:0,episode:10}],
    ['280049','anime',0,10],
    [{tmdbId:'280049',canonicalMediaType:'anime',season:1,episode:0}],
    [{tmdbId:'280049',canonicalMediaType:'anime',season:-1,episode:10}],
  ]){
    const rejected=await runtime.resolve(query,{});
    if(!Array.isArray(rejected)||rejected.length!==0)throw new Error('invalid/special season incorrectly matched: '+JSON.stringify(query));
    if(JSON.stringify(before)!==JSON.stringify([searchCalls,idCalls,trpcAnimeId,trpcEpisode]))
      throw new Error('invalid/S00 input triggered AniList/TRPC network fetch');
  }
  console.log('KURAGE_SEASON_IDENTITY_OK scenario='+scenario+' anilist='+trpcAnimeId+' episode='+trpcEpisode+' s00_fail_closed=true');
})().catch(e=>{console.error(e);process.exit(1)});
'''

with tempfile.TemporaryDirectory() as tmp:
    tmp_path = Path(tmp)
    provider = tmp_path / "provider.cjs"
    runner = tmp_path / "runner.cjs"
    provider.write_text(PATCHED, encoding="utf-8")
    runner.write_text(NODE, encoding="utf-8")
    for scenario in ("direct", "sequel", "wrongshow", "wrong-year", "wrong-episode", "first", "opaque", "bad-catalogue"):
        result = subprocess.run(
            ["node", str(runner), str(provider), scenario],
            cwd=ROOT,
            capture_output=True,
            text=True,
            timeout=8,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert f"KURAGE_SEASON_IDENTITY_OK scenario={scenario}" in result.stdout

print("kurage season-aware identity tests passed")
