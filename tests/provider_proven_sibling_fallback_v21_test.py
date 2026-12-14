#!/usr/bin/env python3
"""Actual generated ProviderBase JS: strict API failure must not mask proved sibling plans."""
from __future__ import annotations
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
spec = importlib.util.spec_from_file_location("provider_base_store", ROOT / "scripts/provider_base_store.py")
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
generated = mod.build_clean_provider_seed(
    "synthetic",
    {"name": "Synthetic", "supportedTypes": ["movie", "tv", "anime"]},
    known_site="https://catalogue.test",
    provider_model={"strategy": "html_scraper", "officialSite": "https://catalogue.test"},
).decode("utf-8")
marker = "/* NIAKVIO_PROVIDER_PROOF_SIBLING_FALLBACK_V21"
assert generated.count(marker) == 1
old_block = """    if (NIAKVIO_PROVIDER_MODEL.apiRecipe.allowGenericFallback !== true) {
      /* NIAKVIO_PROVIDER_PROOF_SIBLING_FALLBACK_V21
         Recipe strictness blocks generic guesses, not independent evidence-backed
         SearchRequestPlan/ExternalIdentityPlan authorities. Never browse arbitrary routes. */
      if (hasProofSearch && proofMeta && proofMeta.title) {
        const siblingSearch = await _resolveSearchRequestPlan(proofMeta, type, season, episode);
        if (Array.isArray(siblingSearch) && siblingSearch.length) return siblingSearch;
      }
      if (hasProofExternal && proofMeta && proofMeta.imdbId) {
        const siblingExternal = await _resolveExternalIdentityPlan(proofMeta, type, season, episode);
        if (Array.isArray(siblingExternal) && siblingExternal.length) return siblingExternal;
      }
      return [];
    }"""
assert generated.count(old_block) == 1
baseline = generated.replace(old_block, "    if (NIAKVIO_PROVIDER_MODEL.apiRecipe.allowGenericFallback !== true) return [];", 1)
assert "const nested = _uniq(urls.filter(value => !_directMedia(value) && _crawlEligible(value)))" in generated

runner = r"""
const fs=require("node:fs"),vm=require("node:vm"),assert=require("node:assert/strict");
const code=fs.readFileSync(process.argv[2],"utf8");
const mode=process.argv[3],calls=[];
const model={
 providerId:"synthetic",displayName:"Synthetic",strategy:"html_scraper",
 sourceRuntimeFamily:"unknown",supportedTypes:["movie","tv","anime"],
 officialSite:"https://catalogue.test",origins:["https://catalogue.test"],routes:[],
 apiRecipe:{base:"https://resolver.test",directRoute:"/api/v2/themoviedb?id={tmdbId}",allowGenericFallback:false},
 externalIdentityPlan:[{
  base:"https://catalogue.test",route:"/series/{imdbId}",
  proofModelVersion:5,requestSpec:{method:"GET",headers:{Referer:"https://catalogue.test/"}}
 }]
};
if(mode==="no-external")model.externalIdentityPlan=[];
const tmdb={title:"Synthetic Show",external_ids:mode==="no-imdb"?{}:{imdb_id:"tt1234567"}};
const sandbox={
 module:{exports:{}},exports:{},URL,URLSearchParams,AbortController,setTimeout,clearTimeout,Date,
 __nuvioMediaContext:{tmdbId:"123",tmdbNamespace:"tv",tmdbMetadata:tmdb},
 fetch:async(input,init={})=>{
  const url=String(input);calls.push(url);
  let body="",type="application/json";
  if(url.startsWith("https://resolver.test/")){
   body=JSON.stringify(mode==="recipe-win"?{streams:[{file:"https://cdn.test/s01e01/recipe.m3u8"}]}:{streams:[]});
  }else if(url==="https://catalogue.test/series/tt1234567"){
   const media=mode==="wrong-episode"?"s02e05":"s01e01";
   body=JSON.stringify({streams:[{file:"https://cdn.test/"+media+"/master.m3u8"}]});
  }else{
   throw Error("unexpected network request "+url);
  }
  return {ok:true,status:200,url,headers:{get(k){return k.toLowerCase()==="content-type"?type:null;}},
   text:async()=>body,json:async()=>JSON.parse(body)};
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(code+"\nconst NIAKVIO_PROVIDER_MODEL = "+JSON.stringify(model)+";",sandbox,{timeout:5000});
sandbox.module.exports.getStreams("123","tv",1,1).then(rows=>{
 process.stdout.write(JSON.stringify({rows,calls}));
}).catch(e=>{console.error(e.stack||e);process.exit(1)});
"""
with tempfile.TemporaryDirectory(prefix="provider-proved-sibling-") as directory:
    path = Path(directory)
    source = path / "new.cjs"
    old = path / "old.cjs"
    script = path / "run.cjs"
    source.write_text(generated, encoding="utf-8")
    old.write_text(baseline, encoding="utf-8")
    script.write_text(runner, encoding="utf-8")
    subprocess.run(["node", "--check", str(source)], check=True, cwd=ROOT, timeout=15)
    def run(file: Path, mode: str) -> dict:
        proc = subprocess.run(
            ["node", str(script), str(file), mode],
            cwd=ROOT, capture_output=True, text=True, timeout=25,
        )
        assert proc.returncode == 0, (mode, proc.stdout, proc.stderr)
        return json.loads(proc.stdout)
    before = run(old, "positive")
    after = run(source, "positive")
    assert before["rows"] == [] and not any("catalogue.test/series/" in u for u in before["calls"]), before
    matched = [r for r in after["rows"] if "/s01e01/master.m3u8" in r.get("url", "")]
    assert len(matched) == 1, after
    assert (matched[0].get("headers") or {}).get("Referer") == "https://catalogue.test/series/tt1234567", after
    assert any("resolver.test" in u for u in after["calls"]), after
    assert any("catalogue.test/series/tt1234567" in u for u in after["calls"]), after
    preferred = run(source, "recipe-win")
    assert len(preferred["rows"]) == 1 and "/recipe.m3u8" in preferred["rows"][0]["url"], preferred
    assert not any("catalogue.test/series/" in u for u in preferred["calls"]), preferred
    for mode in ("wrong-episode", "no-imdb", "no-external"):
        denied = run(source, mode)
        assert denied["rows"] == [], (mode, denied)
        assert not any("cdn.test/" in u for u in denied["calls"]), (mode, denied)
    assert not any("catalogue.test/series/" in u for u in run(source, "no-imdb")["calls"])
    print("ProviderBase strict recipe: old=0 new=1 exact-episode candidate; priority and 3 fail-closed controls passed; no native playback asserted")
