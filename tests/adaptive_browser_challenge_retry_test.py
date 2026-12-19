#!/usr/bin/env python3
"""Brain adaptive runtime must survive an HTTP challenge like a browser session."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "adaptive_runtime"))
sys.path.insert(1, str(ROOT / "scripts"))

import runtime_repair  # noqa: E402
import runtime_recovery_generator  # noqa: E402


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(module)
    return module


# Declared official origins replace stale provider-local recipes from old hosts.
config = json.loads((ROOT / "provider-overrides.json").read_text(encoding="utf-8"))
hubs = json.loads((ROOT / "provider-hubs.json").read_text(encoding="utf-8"))
papa_patch = config["provider_patches"]["papadustream"]
papa_hub = hubs["providers"]["papadustream"]
assert papa_hub["hub"] == "https://papadustream.info/"
assert papa_hub["sources"][0]["url"] == "https://papadustream.info/"
assert papa_hub["direct"] == "https://papadustream-v2.watch/"
assert papa_patch["official_hub"] == "https://papadustream.info/"
assert papa_patch["repair_disposition"]["declaredHub"] == "https://papadustream.info/"
assert papa_patch["official_site"] == "https://papadustream-v2.watch"
assert papa_patch["provider_lego_scripts"] == []
assert "api_recipe" not in papa_patch and "candidate_api_recipe" not in papa_patch
assert papa_patch["proof_detail_bases"] == ["https://papadustream-v2.watch"]
assert all("papadustream.club" not in json.dumps(row) for row in papa_patch["external_identity_plan"])
assert "/watch/movie/{tmdbId}" in papa_patch["learned_routes"]
assert "/search?q={query}" in papa_patch["learned_routes"]
assert all("arm.haglund.dev" not in str(value) for value in papa_patch["learned_routes"])
assert "papadustream.club" not in json.dumps(config["provider_capabilities"]["papadustream"]["observed_origins"])

stale = {
    "canonical_id": "papadustream",
    "metadata": {"name": "Papadustream", "baseUrl": "https://papadustream-v2.watch"},
}
options = runtime_repair._adaptive_runtime_options(stale, config)
assert options is not None
assert options["base_url"] == "https://papadustream-v2.watch"
assert all(
    "papadustream.club" not in str(recipe.get("origin") or "")
    for recipe in options["request_recipes"]
), options["request_recipes"]
assert "/watch/movie/{tmdbId}" in options["direct_paths"]
assert "/search?q={query}" in options["search_paths"]

# A challenge page must never be parsed/cached. Warm the origin with document
# navigation headers/cookies, then retry the original route once.
generated = runtime_recovery_generator.apply(
    "module.exports={getStreams:async function(){return []}};\n",
    {
        "provider_name": "ChallengeDemo",
        "base_url": "https://papa.example",
        "types": ["movie"],
        "search_paths": ["/?s={query}"],
        "direct_paths": ["/watch/movie/{tmdbId}"],
        "session_bootstrap": True,
        "timeout_ms": 4000,
    },
)
assert "challengeKind" in generated and "warmOrigin" in generated
assert "sec-ch-ua" in generated and 'Sec-Fetch-Dest' in generated

runner = r'''
const vm=require('vm');
const source=require('fs').readFileSync(process.argv[2],'utf8');
const calls=[];
const state={search:0};
function res(ok,status,url,type,body,cookies,extra){const h=Object.assign({'content-type':type||'text/html'},extra||{});return {ok,status,url,headers:{get:k=>{k=String(k).toLowerCase();if(k==='content-type')return h['content-type'];if(k==='content-disposition')return null;if(k==='cf-mitigated')return h['cf-mitigated']||null;if(k==='set-cookie')return (cookies||[])[0]||null;return null},getSetCookie:()=>cookies||[]},text:async()=>body||'',json:async()=>JSON.parse(body||'{"title":"Fixture Movie","release_date":"2020-01-01"}')}}
const sandbox={module:{exports:{}},exports:{},URL,AbortController,setTimeout,clearTimeout,Uint8Array,
 fetch:async(url,options={})=>{
  const key=String(url),headers=options.headers||{};calls.push({url:key,headers:headers});
  if(key==='https://api.themoviedb.org/3/movie/1?api_key=&language=fr-FR&append_to_response=alternative_titles,external_ids')return res(true,200,key,'application/json','{"title":"Fixture Movie","release_date":"2020-01-01"}');
  if(key==='https://papa.example/')return res(true,200,key,'text/html','<html><body>home</body></html>',['cf_clearance=ok; Path=/']);
  if(key==='https://papa.example/?s=Fixture%20Movie'){
   state.search++;
   if(state.search===1)return res(true,200,key,'text/html','<html><head><title>Just a moment...</title></head><body>Verify you are human</body></html>');
   if(!String(headers.Cookie||'').includes('cf_clearance=ok'))return res(false,403,key,'text/html','blocked');
   return res(true,200,key,'text/html','<a href="/watch/movie/1">Fixture Movie 2020</a>');
  }
  if(key==='https://papa.example/watch/movie/1')return res(true,200,key,'text/html','<iframe src="https://cdn.example/master.m3u8"></iframe>');
  if(key==='https://cdn.example/master.m3u8')return res(true,200,key,'application/vnd.apple.mpegurl','#EXTM3U');
  return res(true,200,key,'text/html','');
 }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(source,sandbox,{timeout:5000});
sandbox.module.exports.getStreams({tmdbId:'1',mediaType:'movie',title:'Fixture Movie',year:2020}).then(rows=>console.log(JSON.stringify({rows,calls}))).catch(e=>{console.error(e);process.exit(1)});
'''
with tempfile.TemporaryDirectory() as directory:
    stage = Path(directory)
    (stage / "provider.cjs").write_text(generated, encoding="utf-8")
    (stage / "runner.cjs").write_text(runner, encoding="utf-8")
    proc = subprocess.run(
        ["node", str(stage / "runner.cjs"), str(stage / "provider.cjs")],
        capture_output=True, text=True, timeout=20,
    )
    assert proc.returncode == 0, proc.stderr
    payload = json.loads(proc.stdout.strip())
    rows = payload["rows"]
    calls = payload["calls"]
    assert len(rows) == 1, rows
    assert rows[0]["url"] == "https://cdn.example/master.m3u8", rows
    search_calls = [row for row in calls if row["url"] == "https://papa.example/?s=Fixture%20Movie"]
    assert len(search_calls) == 2, search_calls
    assert "cf_clearance=ok" in str(search_calls[1]["headers"].get("Cookie") or ""), search_calls
    assert search_calls[1]["headers"].get("sec-ch-ua"), search_calls
    assert search_calls[1]["headers"].get("Sec-Fetch-Dest") == "document", search_calls
    assert any(row["url"] == "https://papa.example/" for row in calls), calls

# Lesson-memory file must not keep the old .club host as papadustream authority.
experience = json.loads((ROOT / "automation/brain-repair-experience.json").read_text(encoding="utf-8"))
papa_exp = experience["providers"]["papadustream"]
assert papa_exp["officialHost"] == "papadustream-v2.watch"
assert all("papadustream.club" not in json.dumps(row) for row in papa_exp["requestRecipes"])
assert "/watch/movie/{tmdbId}" in papa_exp["routeTemplates"]

print("Adaptive browser challenge retry and official papadustream transport passed")
