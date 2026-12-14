#!/usr/bin/env python3
from __future__ import annotations
import json, subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MODULE=ROOT/"scripts"/"response_variant_hints.cjs"
runner=r"""
const {extractResponseVariantHints,quarantineChallengeVariantHints}=require(process.argv[1]);
const {challengeKind}=require(process.argv[2]);
const coflixRoot={status:true,message:[
 {server_link:"https://srv-a.example/e/root",version:"VF"},
 {server_link:"https://srv-b.example/e/root",version:"VF"}
]};
const coflixA=Array.from({length:10},(_,i)=>'"file":"https://cdn-a.example/'+(i+1)+'/master.m3u8" "quality":"'+(i<2?'480p':i<5?'720p':i<8?'1080p':'2160p')+'"').join(' ');
const coflixB=Array.from({length:9},(_,i)=>'"file":"https://cdn-b.example/'+(i+1)+'/master.m3u8" "quality":"'+(i<2?'480p':i<5?'720p':i<8?'1080p':'2160p')+'"').join(' ');
let coflixIndexed='<div class="cfp-menu" data-src="1"><span class="cfp-menu-count">10</span>';
for(let i=0;i<10;i++) coflixIndexed+='<button class="cfp-item" data-i="'+i+'" role="menuitem"><span class="cfp-item-name">Vidzy</span><span class="cfp-item-kind">'+(i<5?'Direct':'Lecteur')+'</span><span title="'+(i%2?'VF':'VOSTFR')+'"></span></button>';
coflixIndexed+='</div><div class="cfp-menu" data-src="2"><span class="cfp-menu-count">9</span>';
for(let i=10;i<19;i++) coflixIndexed+='<button class="cfp-item" data-i="'+i+'" role="menuitem"><span class="cfp-item-name">Server '+i+'</span><span class="cfp-item-kind">Lecteur</span></button>';
coflixIndexed+='</div>';
const papa='<h3>480p Download Links</h3> "link":"https://filemoon.test/e/1" '+
 '<h3>720p Download Links</h3> "link":"https://vidzy.test/e/2" '+
 '<h3>720p Download Links</h3> "link":"https://uqload.test/e/3" '+
 '<h3>1080p Download Links</h3> "link":"https://doply.test/e/4" '+
 '<h3>1080p Download Links</h3> "link":"https://sandratableother.test/e/5" '+
 '<h3>2160p 4K Download Links</h3> "link":"https://multiup.test/e/6"';
const nav='<a href="https://example.test/about">About</a><img src="https://cdn.example/poster.jpg">';
const indexedNav='<nav><a role="menuitem" data-i="0">Accueil</a><a role="menuitem" data-i="1">Films</a></nav>';
// Representative *shape* of the 14 Dec full census: 38 challenged requests
// across 13 providers incorrectly announced player links from WAF HTML.
// Do not persist the challenge page, full routes or cookies.
const challengeBody='<html><head><title>Just a moment...</title></head><body>'+
 '<div id="cf-chl-abc">Checking your browser</div>'+
 '<a href="/watch/false">Play</a>'+
 '<script src="https://challenges.cloudflare.com/turnstile/v0/api.js"></script>'+
 '</body></html>';
const rawWaf=extractResponseVariantHints(challengeBody,{baseUrl:"https://site.test/search"});
const wafKind=challengeKind({body:challengeBody,contentType:"text/html",server:"cloudflare"});
const wafNeutral=quarantineChallengeVariantHints(rawWaf,wafKind);
const ordinaryBody='<main><a href="/watch/real">Lecteur 1080p</a></main>';
const ordinaryKind=challengeKind({body:ordinaryBody,contentType:"text/html",server:""});
const ordinaryRaw=extractResponseVariantHints(ordinaryBody,{baseUrl:"https://site.test/film"});
const ordinaryKept=quarantineChallengeVariantHints(ordinaryRaw,ordinaryKind);
const fakeProse='<main><p>Our Cloudflare security check is described here.</p><a href="/player/real">Lecteur</a></main>';
const proseKind=challengeKind({body:fakeProse,contentType:"text/html"});
const proseHints=quarantineChallengeVariantHints(
 extractResponseVariantHints(fakeProse,{baseUrl:"https://site.test/film"}),proseKind);

console.log(JSON.stringify({
 coflixRoot:extractResponseVariantHints(coflixRoot,{baseUrl:"https://coflix.test/ajax/player"}),
 coflixA:extractResponseVariantHints(coflixA,{baseUrl:"https://srv-a.example/e/root"}),
 coflixB:extractResponseVariantHints(coflixB,{baseUrl:"https://srv-b.example/e/root"}),
 coflixIndexed:extractResponseVariantHints(coflixIndexed,{baseUrl:"https://coflix.ac/film/interstellar/"}),
 papa:extractResponseVariantHints(papa,{baseUrl:"https://papa.test/movie/x"}),
 nav:extractResponseVariantHints(nav,{baseUrl:"https://example.test/"}),
 indexedNav:extractResponseVariantHints(indexedNav,{baseUrl:"https://example.test/"}),
 wafRaw:rawWaf,wafNeutral,wafKind,ordinaryRaw,ordinaryKept,ordinaryKind,
 proseKind,proseHints
}));
"""
proc=subprocess.run(["node","-e",runner,str(MODULE),str(ROOT/"scripts"/"provider_response_challenge.cjs")],cwd=ROOT,text=True,capture_output=True,check=False)
assert proc.returncode == 0, proc.stdout + proc.stderr
data=json.loads(proc.stdout)
assert data["coflixRoot"]["declared_player_candidate_count"]==2,data
assert len(data["coflixRoot"]["declared_player_hosts"])==2,data
assert data["coflixA"]["declared_player_candidate_count"]==10,data
assert data["coflixB"]["declared_player_candidate_count"]==9,data
assert data["coflixIndexed"]["declared_player_candidate_count"]==19,data
assert data["coflixIndexed"]["declared_player_hosts"]==[],data
assert data["coflixA"]["declared_quality_heights"]==[480,720,1080,2160],data
assert data["coflixB"]["declared_quality_heights"]==[480,720,1080,2160],data
assert data["papa"]["declared_player_candidate_count"]==6,data
assert data["papa"]["declared_player_hosts"]==["doply.test","filemoon.test","multiup.test","sandratableother.test","uqload.test","vidzy.test"],data
assert data["papa"]["declared_quality_heights"]==[480,720,1080,2160],data
assert data["nav"]["declared_player_candidate_count"]==0,data
assert data["indexedNav"]["declared_player_candidate_count"]==0,data
assert data["wafKind"]=="cloudflare",data
assert data["wafRaw"]["declared_player_candidate_count"]>=1,data
assert data["wafNeutral"]=={
    "declared_player_candidate_count":0,
    "declared_url_player_candidate_count":0,
    "declared_indexed_player_candidate_count":0,
    "declared_player_hosts":[],
    "declared_quality_heights":[],
},data
assert data["ordinaryKind"]=="" and data["ordinaryKept"]==data["ordinaryRaw"],data
assert data["ordinaryKept"]["declared_player_candidate_count"]>=1,data
assert data["proseKind"]=="" and data["proseHints"]["declared_player_candidate_count"]>=1,data
bridge=(ROOT/"scripts"/"nuvio_tv_probe_tmdb_ci.cjs").read_text(encoding="utf-8")
assert "responseVariantHints = quarantineChallengeVariantHints(responseVariantHints, challenge)" in bridge
worker_guard=(ROOT/"scripts"/"provider_worker.cjs").read_text(encoding="utf-8")
assert "const responseChallenge = challengeKind({" in worker_guard
assert "quarantineChallengeVariantHints(" in worker_guard
assert "observation.http_observation?.page_signal === 'challenge_markup'" in worker_guard
serialized=json.dumps(data)
assert "/e/1" not in serialized and "https://filemoon.test/e/1" not in serialized,data
worker=(ROOT/"scripts"/"provider_worker.cjs").read_text(encoding="utf-8")
assert "extractResponseVariantHints" in worker
assert "declared_player_candidate_count" in worker
health=(ROOT/"scripts"/"health_check.mjs").read_text(encoding="utf-8")
assert "nestedVariantByRequest" in health
assert "announced_variant_candidates: announcedVariantCandidates" in health
print("provider response variant fan-out diagnostics passed")
