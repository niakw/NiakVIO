#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
ADAPTIVE = SCRIPTS / "adaptive_runtime"
sys.path.insert(0, str(ADAPTIVE))
sys.path.insert(1, str(SCRIPTS))

spec = importlib.util.spec_from_file_location(
    "adaptive_runtime_repair_observed",
    ROOT / "scripts" / "adaptive_runtime" / "runtime_repair.py",
)
assert spec and spec.loader
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)

candidate = {
    "canonical_id": "demo",
    "metadata": {
        "name": "Demo",
        "baseUrl": "https://demo.example",
        "supportedTypes": ["movie"],
    },
}
result = {
    "status": "no_streams",
    "evidence": {"streams_returned": 0, "streams_playable": 0},
    "tests": [{
        "fixture": {
            "label": "Fixture Movie",
            "title": "Fixture Movie",
            "tmdbId": "101",
            "mediaType": "movie",
            "year": 2020,
        },
        "failure_class": "content_lookup_completed_no_streams",
        "network_observations": [
            {
                "stage": "search",
                "host": "api.themoviedb.org",
                "method": "GET",
                "path_pattern": "/3/movie/{id}",
                "proof_url": "https://api.themoviedb.org/3/movie/101",
                "status": 200,
                "ok": True,
                "infrastructure": True,
            },
            {
                "stage": "search",
                "host": "demo.example",
                "method": "POST",
                "path_pattern": "/engine/ajax/search.php",
                "proof_url": "https://demo.example/engine/ajax/search.php",
                "proof_body_kind": "form",
                "proof_body_fields": ["query", "page"],
                "proof_body_values": {"query": "Fixture Movie", "page": "1"},
                "proof_headers": {
                    "content-type": "application/x-www-form-urlencoded",
                    "accept": "text/html",
                    "cookie": "must-not-be-used",
                },
                "content_type": "application/json",
                "response_value_hints": [
                    {"key": "id", "value": "555"},
                    {"key": "id", "value": "987"},
                ],
                "status": 200,
                "ok": True,
                "infrastructure": False,
            },
            {
                "stage": "search",
                "host": "demo.example",
                "method": "GET",
                "path_pattern": "/api/search?q={value}",
                "proof_url": "https://demo.example/api/search?q=Fixture%20Movie",
                "content_type": "application/json",
                "status": 200,
                "ok": True,
                "infrastructure": False,
            },
            {
                # 987 is a provider-local ID, not the fixture TMDB id. Until
                # response->request binding exists this route must not execute.
                "stage": "player",
                "host": "demo.example",
                "method": "GET",
                "path_pattern": "/player/{id}",
                "proof_url": "https://demo.example/player/987",
                "content_type": "text/html",
                "status": 200,
                "ok": True,
                "infrastructure": False,
            },
            {
                "stage": "player",
                "host": "demo.example",
                "method": "GET",
                "path_pattern": "/player?token={value}",
                "proof_url": "https://demo.example/player?token=%3Credacted%3E",
                "status": 200,
                "ok": True,
                "infrastructure": False,
            },
            {
                "stage": "search",
                "host": "demo.example",
                "method": "GET",
                "path_pattern": "/failed?q={value}",
                "proof_url": "https://demo.example/failed?q=Fixture%20Movie",
                "status": 500,
                "ok": False,
                "infrastructure": False,
            },
        ],
    }],
}

recipes = runtime.observed_request_recipes(candidate, result)
assert len(recipes) == 3, recipes
assert [row["route"] for row in recipes] == [
    "/engine/ajax/search.php",
    "/api/search?q={query}",
    "/player/{binding:id}",
], recipes
post = recipes[0]
assert post["source"] == "current-observation", post
assert post["executable"] is True, post
assert post["method"] == "POST", post
assert post["body"] == {"query": "{query}", "page": "1"}, post
assert post["headerNames"] == ["accept", "content-type"], post
assert post["origin"] == "https://demo.example", post
assert recipes[1]["response"] == "json", recipes[1]
bound = recipes[2]
assert bound["requiredBindings"] == ["id"], bound
assert bound["route"] == "/player/{binding:id}", bound
assert "987" not in bound["route"], bound
assert all("token" not in row["route"].casefold() for row in recipes)

candidate["brain_observed_request_recipes"] = recipes
candidate["brain_repair_plan"] = {
    "failureClass": "media_extraction_gap",
    "experimentVariant": 4,
    "experimentGeneration": 2,
}
config = {
    "provider_patches": {
        "demo": {"official_site": "https://demo.example", "capability": "html_scraper"},
    },
    "provider_capabilities": {
        "demo": {"strategy": "html_scraper", "catalogue_types": ["movie"]},
    },
}
options = runtime._adaptive_runtime_options(candidate, config)
assert options is not None
assert options["request_recipes"][:3] == recipes, options["request_recipes"]
assert options["route_prior_counts"]["currentObservationRequestRecipes"] == 3
assert options["new_strategy_id"] == "player_media_extractor_v1", options
assert options["repair_focus"] == "media-extraction", options
assert all(route not in {"/player/{id}", "/embed/{id}", "/api/sources/{id}", "/api/stream/{id}"} for route in options["direct_paths"]), options["direct_paths"]
assert options["peer_route_min_variant"] == 3, options
assert options["peer_recipe_min_variant"] == 3, options

candidate["brain_repair_plan"]["experimentVariant"] = 0
early_options = runtime._adaptive_runtime_options(candidate, config)
assert early_options is not None
assert early_options["repair_focus"] == "media-extraction", early_options
assert early_options["request_recipes"][:3] == recipes, early_options["request_recipes"]
assert all(route not in {"/player/{id}", "/embed/{id}", "/api/sources/{id}", "/api/stream/{id}"} for route in early_options["direct_paths"]), early_options["direct_paths"]
assert all(runtime._route_role(route) in runtime.TERMINAL_MEDIA_ROLES for route in early_options["direct_paths"]), early_options["direct_paths"]
candidate["brain_repair_plan"]["experimentVariant"] = 4

# The old Brain accepted 200 responses from a third-party assistance site
# as authoritative search/detail routes for an unrelated movie provider.
# This is bad provider-origin attribution, not an infrastructure success.
unowned = {
    "stage":"search", "host":"support.unrelated.example",
    "method":"GET", "proof_url":"https://support.unrelated.example/help",
    "path_pattern":"/help", "content_type":"text/html",
    "status":200, "ok":True, "infrastructure":False,
}
result["tests"][0]["network_observations"].insert(2, unowned)
assert runtime.observed_request_recipes(candidate, result) == recipes, (
    "200 from an unrelated origin must not be a provider recipe"
)
# Even a crafted source recipe carried from a stale Fast handoff must be
# rejected before it becomes an executable runtime endpoint origin.
polluted = {**recipes[1], "origin":"https://support.unrelated.example"}
candidate["brain_observed_request_recipes"] = [polluted, *recipes]
scoped = runtime._adaptive_runtime_options(candidate, config)
assert scoped is not None
assert scoped["request_recipes"][:3] == recipes, scoped["request_recipes"]
assert all(
    "support.unrelated.example" not in str(value)
    for value in scoped.get("endpoint_origins", []) + [
        str(r.get("origin") or "") for r in scoped["request_recipes"]
    ]
), "Foreign public HTTP responses cannot become provider-owned endpoints"
candidate["brain_observed_request_recipes"] = recipes

# Planner transport must keep causal shape but not raw URL/body/header values.
spec2 = importlib.util.spec_from_file_location(
    "brain_runtime_observed",
    ROOT / "scripts" / "brain_repair_runtime.py",
)
assert spec2 and spec2.loader
brain = importlib.util.module_from_spec(spec2)
spec2.loader.exec_module(brain)
transport = brain._planner_result(result)
obs = transport["tests"][0]["network_observations"]
provider_obs = [row for row in obs if not row["infrastructure"]]
assert provider_obs[0]["stage"] == "search", provider_obs[0]
assert provider_obs[0]["method"] == "POST", provider_obs[0]
assert provider_obs[0]["path_pattern"] == "/engine/ajax/search.php", provider_obs[0]
assert provider_obs[0]["proof_body_kind"] == "form", provider_obs[0]
serialized = repr(transport)
assert "Fixture Movie" not in serialized, serialized
assert "proof_url" not in serialized, serialized
assert "proof_body_values" not in serialized, serialized
assert "cookie" not in serialized, serialized

runner = (ROOT / "scripts" / "run_adaptive_deep_repair.py").read_text(encoding="utf-8")
health = (ROOT / "scripts" / "health_check.mjs").read_text(encoding="utf-8")
assert 'candidate["brain_observed_request_recipes"] = runtime_repair.observed_request_recipes(candidate, result)' in runner
assert 'deep_config["route_proof_trace"] = True' in runner
assert "routeProofTrace: modeConfig.route_proof_trace === true" in health
for required in ("proof_url:", "proof_body_values:", "response_value_hints:", "route_proof_trace:"):
    assert required in health, required



# Execute the synthesized chain: search response -> unique id binding -> player -> media.
gen_spec = importlib.util.spec_from_file_location(
    "observed_recipe_generator",
    ROOT / "scripts" / "adaptive_runtime" / "runtime_recovery_generator.py",
)
assert gen_spec and gen_spec.loader
generator = importlib.util.module_from_spec(gen_spec)
gen_spec.loader.exec_module(generator)
source = generator.apply(
    'module.exports={getStreams:async function(){return []}};\n',
    options=options,
)
runner = r"""
const vm=require('vm');
const src=require('fs').readFileSync(process.argv[2],'utf8'),calls=[];
function H(type){return {get:(key)=>{key=String(key).toLowerCase();if(key==='content-type')return type;if(key==='content-disposition')return null;if(key==='set-cookie')return null;return null},getSetCookie:()=>[]}}
function R(url,type,body,status=200){return {ok:status>=200&&status<300,status,url,headers:H(type),text:async()=>String(body||''),json:async()=>JSON.parse(String(body||'{}'))}}
const sandbox={
  module:{exports:{}},exports:{},URL,AbortController,setTimeout,clearTimeout,Uint8Array,
  fetch:async(input,init={})=>{
    const url=String(input),method=String(init.method||'GET').toUpperCase(),body=String(init.body||'');
    calls.push({url,method,body});
    if(url==='https://demo.example/engine/ajax/search.php'){
      if(method!=='POST'||body!=='query=Fixture%20Movie&page=1') throw new Error('bad observed search replay');
      return R(url,'application/json',JSON.stringify({results:[
        {id:'555',title:'Wrong Movie',year:2020},
        {id:'987',title:'Fixture Movie',year:2020}
      ]}));
    }
    if(url==='https://demo.example/api/search?q=Fixture%20Movie'){
      return R(url,'application/json',JSON.stringify({message:'secondary search'}));
    }
    if(url==='https://demo.example/player/987'){
      return R(url,'text/html','<script>const host="https://cdn.example";const path="/master.m3u8";var p={file:host+path};</script>');
    }
    if(url==='https://cdn.example/master.m3u8'){
      return R(url,'application/vnd.apple.mpegurl','#EXTM3U\n#EXT-X-TARGETDURATION:6\n#EXTINF:6,\nseg.ts\n#EXT-X-ENDLIST\n');
    }
    throw new Error('unexpected '+method+' '+url);
  }
};
sandbox.globalThis=sandbox;
vm.runInNewContext(src,sandbox,{timeout:5000});
sandbox.module.exports.getStreams({tmdbId:'101',mediaType:'movie',title:'Fixture Movie',year:2020})
  .then(rows=>console.log(JSON.stringify({rows,calls})))
  .catch(err=>{console.error(err);process.exit(1)});
"""
import json
import subprocess
import tempfile
with tempfile.TemporaryDirectory() as directory:
    path = Path(directory) / "bound-chain.cjs"
    path.write_text(runner, encoding="utf-8")
    source_path = Path(directory) / "generated-provider.cjs"
    source_path.write_text(source, encoding="utf-8")
    completed = subprocess.run(
        ["node", str(path), str(source_path)],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=25,
    )
    assert completed.returncode == 0, completed.stderr
    execution = json.loads(completed.stdout.strip())

assert any(row["url"] == "https://demo.example/player/987" for row in execution["calls"]), execution
assert execution["rows"], execution
assert execution["rows"][0]["url"] == "https://cdn.example/master.m3u8", execution
assert execution["rows"][0]["isDirect"] is True, execution

# Real Fast 48363153894 extracted a source recipe with season={season}
# AND episode={season} from an observed S01E01 fixture. This accidentally
# requested the season number as episode on nonidentical S/E coordinates.
# The correction belongs to common Brain observation inference, never the
# individual provider, and it cannot fabricate an unobserved request.
for season, episode in ((1, 1), (2, 5)):
    context = runtime._fixture_context({"fixture": {
        "title": "Synthetic Series", "mediaType": "tv", "tmdbId": "12345",
        "season": season, "episode": episode,
    }})
    url = f"https://demo.example/?tmdbId=12345&season={season}&episode={episode}&page=1"
    route, origin = runtime._observed_route({
        "proof_url": url, "host": "demo.example",
    }, context)
    assert route == (
        "/?tmdbId={tmdbId}&season={season}&episode={episode}&page=1"
    ), (season, episode, route)
    assert origin == "https://demo.example", origin
    # A POST body is subject to the same semantic provenance, not season-first
    # numeric substitution, and no secret/raw observation must survive.
    assert runtime._abstract_observed_value(
        "episode", str(episode), context, allow_constant=True
    ) == "{episode}"
    assert runtime._abstract_observed_value(
        "season", str(season), context, allow_constant=True
    ) == "{season}"
    path, _ = runtime._observed_route({
        "proof_url": f"https://demo.example/season/{season}/episode/{episode}",
        "host": "demo.example",
    }, context)
    assert path == "/season/{season}/episode/{episode}", path
    # Without segment labels S01E01 cannot establish which "1" is season
    # and which is episode; do not generate plausible but wrong JS bytes.
    unlabelled, _ = runtime._observed_route({
        "proof_url": f"https://demo.example/watch/{season}/{episode}",
        "host": "demo.example",
    }, context)
    if season == episode:
        assert unlabelled is None, unlabelled

context = runtime._fixture_context({"fixture": {
    "title": "Synthetic Series", "mediaType": "tv",
    "season": 2, "episode": 5,
}})
assert runtime._abstract_observed_value(
    "episode", "2", context, allow_constant=True
) is None, "A query named episode must not bind to a different season"
assert runtime._abstract_observed_value(
    "season", "5", context, allow_constant=True
) is None, "A query named season must not bind to a different episode"
# Special season zero is a legitimate series/anime coordinate; the
# fixture normalizer must retain integer 0 instead of treating it as absent.
for season, episode in ((0, 1), (0, 0)):
    context = runtime._fixture_context({"fixture": {
        "title": "Synthetic Specials", "mediaType": "tv", "tmdbId": "12345",
        "season": season, "episode": episode,
    }})
    assert context["season"] == "0", context
    assert context["episode"] == str(episode), context
    route, _ = runtime._observed_route({
        "proof_url": f"https://demo.example/?season={season}&episode={episode}",
        "host": "demo.example",
    }, context)
    assert route == "/?season={season}&episode={episode}", (season, episode, route)
    labelled_path, _ = runtime._observed_route({
        "proof_url": f"https://demo.example/season/{season}/episode/{episode}",
        "host": "demo.example",
    }, context)
    assert labelled_path == "/season/{season}/episode/{episode}", labelled_path

print("FIELD_BRAIN_EPISODE_RECIPE_OWNERSHIP S01E01=true S02E05=true S00E01=true S00E00=true path_ambiguity_refused=true")

print("Brain current-observation request recipe contract passed")
