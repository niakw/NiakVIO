#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

runtime_spec = importlib.util.spec_from_file_location(
    "runtime_repair_third_order",
    ROOT / "scripts/adaptive_runtime/runtime_repair.py",
)
assert runtime_spec and runtime_spec.loader
runtime = importlib.util.module_from_spec(runtime_spec)
runtime_spec.loader.exec_module(runtime)

generator_spec = importlib.util.spec_from_file_location(
    "runtime_recovery_generator_third_order",
    ROOT / "scripts/adaptive_runtime/runtime_recovery_generator.py",
)
assert generator_spec and generator_spec.loader
generator = importlib.util.module_from_spec(generator_spec)
generator_spec.loader.exec_module(generator)

expected = {
    "identity_alias_search_traversal_v1",
    "runtime_response_salvage_v1",
    "document_request_contract_mining_v1",
    "document_request_contract_mining_v2",
    "provider_session_bootstrap_replay_v1",
}
for profile in expected:
    assert runtime._is_causal_strategy_profile(profile), profile

config = {
    "provider_patches": {
        "synthetic-third-order": {
            "official_site": "https://provider.example",
            "documented_routes": [
                "/?s={query}",
                "/detail/{slug}",
                "/player/{id}",
                "/api/source/{id}",
            ],
        }
    },
    "provider_capabilities": {
        "synthetic-third-order": {
            "strategy": "html_scraper",
            "catalogue_types": ["movie"],
        }
    },
}

def candidate(profile: str, failure: str, status: str = "ROUTE PROVEN"):
    return {
        "canonical_id": "synthetic-third-order",
        "metadata": {
            "name": "Synthetic",
            "supportedTypes": ["movie"],
            "baseUrl": "https://provider.example",
        },
        "censusPrior": {"status": status},
        "brain_repair_plan": {
            "failureClass": failure,
            "experimentVariant": 4,
            "experimentGeneration": 5,
            "postExhaustionStrategyProfile": profile,
            "postExhaustionStrategyMethod": "third-order-test",
            "negativeMemoryMatches": 20,
        },
    }

alias_options = runtime._adaptive_runtime_options(
    candidate("identity_alias_search_traversal_v1", "route_proven_gap"),
    config,
)
assert alias_options and alias_options["alias_search"] is True, alias_options
assert alias_options["runtime_response_salvage"] is False, alias_options
assert "/?s={query}" in alias_options["search_paths"], alias_options

salvage_options = runtime._adaptive_runtime_options(
    candidate("runtime_response_salvage_v1", "chain_terminal_gap", "CHAIN REACHED"),
    config,
)
assert salvage_options and salvage_options["runtime_response_salvage"] is True, salvage_options

# Response-shape inference is specifically selected after successful player
# responses still yield no terminal media. It must therefore capture the
# provider's already-issued successful response bodies and run the bounded
# recursive media inference over those bytes; otherwise this Bloc only changes
# route ordering while never observing the response shape it claims to infer.
shape_options = runtime._adaptive_runtime_options(
    candidate("media_response_shape_inference_v1", "media_extraction_gap", "CHAIN REACHED"),
    config,
)
assert shape_options and shape_options["runtime_response_salvage"] is True, shape_options
assert shape_options["new_strategy_id"] == "media_response_shape_inference_v1", shape_options

terminal_options = runtime._adaptive_runtime_options(
    candidate("terminal_transition_graph_v1", "chain_terminal_gap", "CHAIN REACHED"),
    {
        "provider_patches": {
            "synthetic-third-order": {
                "official_site": "https://provider.example",
                "documented_routes": [
                    "/search?q={query}",
                    "/movie/{id}/{slug}.xhtml",
                    "/confirm/{id}/{fileId}/{slug}.xhtml",
                    "/internal/{id}/{fileId}/{slug}.xhtml",
                    "/api/file/",
                ],
            }
        },
        "provider_capabilities": config["provider_capabilities"],
    },
)
assert terminal_options and terminal_options["runtime_response_salvage"] is True, terminal_options
assert terminal_options["transition_prefixes"][:2] == ["/confirm/", "/internal/"], terminal_options
assert "/movie/" not in terminal_options["transition_prefixes"], terminal_options

form_options = runtime._adaptive_runtime_options(
    candidate("document_request_contract_mining_v1", "media_extraction_gap", "CHAIN REACHED"),
    config,
)
assert form_options and form_options["document_request_mining"] is True, form_options
assert form_options["scripted_request_mining"] is False, form_options

scripted_options = runtime._adaptive_runtime_options(
    candidate("document_request_contract_mining_v2", "media_extraction_gap", "CHAIN REACHED"),
    config,
)
assert scripted_options and scripted_options["document_request_mining"] is True, scripted_options
assert scripted_options["scripted_request_mining"] is True, scripted_options
assert scripted_options["new_strategy_id"] == "document_request_contract_mining_v2", scripted_options

# Architecture-generated children of document-request v2 must preserve the
# family's proven mining/resolver primitives while adding their own branch.
generated_scripted_options = runtime._adaptive_runtime_options(
    candidate("document_request_contract_mining_v3", "media_extraction_gap", "CHAIN REACHED"),
    config,
)
assert generated_scripted_options, generated_scripted_options
assert generated_scripted_options["new_strategy_id"] == "document_request_contract_mining_v3", generated_scripted_options
assert generated_scripted_options["document_request_mining"] is True, generated_scripted_options
assert generated_scripted_options["scripted_request_mining"] is True, generated_scripted_options
assert generated_scripted_options["inline_token_resolver_contract"] == "same-origin-api-lien-j-l-v1", generated_scripted_options
assert runtime._generated_document_request_profile_preserves_v2_capabilities("document_request_contract_mining_v3")
assert runtime._generated_document_request_profile_preserves_v2_capabilities("document_request_contract_mining_v27")
assert not runtime._generated_document_request_profile_preserves_v2_capabilities("document_request_contract_mining_v2")
assert not runtime._generated_document_request_profile_preserves_v2_capabilities("other_v3")

# Reproduce the real FORCE plan: the current census remains search_gap, but
# an exact-parent, identity-safe player/script observation has authorized the
# media-extraction executor. Its generated bytes must COMPOSE the player
# resolver, not replace it with search-only discovery.
external_force_candidate = candidate(
    "external_player_script_request_bootstrap_v1", "search_gap", "NO PROOF"
)
external_force_candidate["brain_repair_plan"].update({
    "forcePreferredRequested": "external_player_script_request_bootstrap_v1",
    "forcePreferredSelected": True,
    "postExhaustionSourceFailureClass": "media_extraction_gap",
})
external_force_options = runtime._adaptive_runtime_options(external_force_candidate, config)
assert external_force_options, external_force_options
assert external_force_options["new_strategy_id"] == "external_player_script_request_bootstrap_v1"
assert external_force_options["experiment_failure_class"] == "search_gap"
assert external_force_options["document_request_mining"] is True
assert external_force_options["scripted_request_mining"] is True
assert external_force_options["inline_token_resolver_contract"] == "same-origin-api-lien-j-l-v1"
assert external_force_options["search_paths"][:1] == scripted_options["search_paths"][:1]
assert external_force_options["direct_paths"][:2] == scripted_options["direct_paths"][:2]
assert external_force_options["request_recipes"] == scripted_options["request_recipes"]

# The same exact player-origin handoff must be composed in independent Learning.
# A correct selected successor with search-gap census otherwise loses the
# resolver that produced the successful HTML player + script evidence.
external_learning_candidate = candidate(
    "external_player_script_request_bootstrap_v1", "search_gap", "NO PROOF"
)
external_learning_candidate["brain_repair_plan"].update({
    "learningPreferredRequested": "external_player_script_request_bootstrap_v1",
    "learningPreferredSelected": True,
    "learningPreferredFailureClass": "media_extraction_gap",
    "postExhaustionSourceFailureClass": "media_extraction_gap",
})
external_learning_options = runtime._adaptive_runtime_options(external_learning_candidate, config)
assert external_learning_options, external_learning_options
assert external_learning_options["new_strategy_id"] == "external_player_script_request_bootstrap_v1"
assert external_learning_options["inline_token_resolver_contract"] == "same-origin-api-lien-j-l-v1"
assert external_learning_options["search_paths"] == external_force_options["search_paths"]
assert external_learning_options["direct_paths"] == external_force_options["direct_paths"]
assert external_learning_options["request_recipes"] == external_force_options["request_recipes"]
assert external_learning_options["document_request_mining"] is True
assert external_learning_options["scripted_request_mining"] is True

# Exercise the *real* Brain plan serialization boundary, not a manually
# constructed candidate dict. Previously _plan_snapshot silently erased the
# causal source failure class, disabling the player-reaching resolver even
# though the planner had selected the correct Learning successor.
brain_spec = importlib.util.spec_from_file_location(
    "brain_runtime_source_lineage_test",
    ROOT / "scripts/brain_repair_runtime.py",
)
assert brain_spec and brain_spec.loader
brain_runtime = importlib.util.module_from_spec(brain_spec)
brain_spec.loader.exec_module(brain_runtime)
source_plan = {
    **external_learning_candidate["brain_repair_plan"],
    "failureClass": "search_gap",
}
snapshot = brain_runtime._plan_snapshot(source_plan)
assert snapshot["postExhaustionSourceFailureClass"] == "media_extraction_gap", snapshot
replayed = candidate("external_player_script_request_bootstrap_v1", "search_gap", "NO PROOF")
replayed["brain_repair_plan"] = snapshot
replayed_options = runtime._adaptive_runtime_options(replayed, config)
assert replayed_options and replayed_options["inline_token_resolver_contract"] == (
    "same-origin-api-lien-j-l-v1"
), replayed_options
assert replayed_options["request_recipes"] == external_learning_options["request_recipes"]
assert replayed_options["search_paths"] == external_learning_options["search_paths"]
for malformed in ("search-gap!", "https://private.example", True, "", "x" * 200):
    rejected_snapshot = brain_runtime._plan_snapshot({
        **source_plan, "postExhaustionSourceFailureClass": malformed,
    })
    assert rejected_snapshot["postExhaustionSourceFailureClass"] == "", malformed


# No arbitrary mode/claim/unsupported failure can smuggle this resolver bridge.
for invalid_plan in (
    {"learningPreferredSelected": False},
    {"learningPreferredFailureClass": "route_proven_gap"},
    {"postExhaustionSourceFailureClass": "search_gap"},
):
    without = candidate("external_player_script_request_bootstrap_v1", "search_gap", "NO PROOF")
    without["brain_repair_plan"].update(external_learning_candidate["brain_repair_plan"])
    without["brain_repair_plan"].update(invalid_plan)
    options = runtime._adaptive_runtime_options(without, config)
    assert options and options["inline_token_resolver_contract"] != "same-origin-api-lien-j-l-v1", options

# The response-continuation successor must inherit the SAME exact-parent player
# bridge. Real FORCE evidence can refine the causal frontier to media extraction
# while the census row still says search_gap. Without this composition the
# continuation executor is generated but runs on search/content_lookup HTML.
continuation_force_candidate = candidate(
    "player_response_continuation_v1", "search_gap", "NO PROOF"
)
continuation_force_candidate["brain_repair_plan"].update({
    "forcePreferredRequested": "player_response_continuation_v1",
    "forcePreferredSelected": True,
    "postExhaustionSourceFailureClass": "media_extraction_gap",
})
continuation_force_options = runtime._adaptive_runtime_options(
    continuation_force_candidate, config
)
assert continuation_force_options, continuation_force_options
assert continuation_force_options["new_strategy_id"] == "player_response_continuation_v1"
assert continuation_force_options["experiment_failure_class"] == "search_gap"
assert continuation_force_options["document_request_mining"] is True
assert continuation_force_options["scripted_request_mining"] is True
assert continuation_force_options["inline_token_resolver_contract"] == "same-origin-api-lien-j-l-v1"
assert continuation_force_options["search_paths"] == external_force_options["search_paths"]
assert continuation_force_options["direct_paths"] == external_force_options["direct_paths"]
assert continuation_force_options["request_recipes"] == external_force_options["request_recipes"]

# Explicit FORCE is exact, not advisory. If the planner reports the requested
# profile as unselected, the runtime must generate no substitute child.
for profile, selected_plan in (
    ("player_response_continuation_v1", continuation_force_candidate["brain_repair_plan"]),
    ("external_player_script_request_bootstrap_v1", external_force_candidate["brain_repair_plan"]),
):
    refused = candidate(profile, "search_gap", "NO PROOF")
    refused["brain_repair_plan"].update(selected_plan)
    refused["brain_repair_plan"]["forcePreferredSelected"] = False
    assert runtime._adaptive_runtime_options(refused, config) is None, refused

substituted = candidate("runtime_response_salvage_v1", "search_gap", "NO PROOF")
substituted["brain_repair_plan"].update({
    "forcePreferredRequested": "player_response_continuation_v1",
    "forcePreferredSelected": True,
    "postExhaustionSourceFailureClass": "media_extraction_gap",
})
assert runtime._adaptive_runtime_options(substituted, config) is None, substituted

# A selected continuation/external FORCE with an unrelated causal source family
# may execute the requested profile, but cannot gain the player-frontier bridge.
for profile, selected_plan in (
    ("player_response_continuation_v1", continuation_force_candidate["brain_repair_plan"]),
    ("external_player_script_request_bootstrap_v1", external_force_candidate["brain_repair_plan"]),
):
    for source_failure in ("search_gap", ""):
        unproven = candidate(profile, "search_gap", "NO PROOF")
        unproven["brain_repair_plan"].update(selected_plan)
        unproven["brain_repair_plan"]["postExhaustionSourceFailureClass"] = source_failure
        options = runtime._adaptive_runtime_options(unproven, config)
        assert options and not options["inline_token_resolver_contract"], (
            profile, source_failure, options
        )

session_options = runtime._adaptive_runtime_options(
    candidate("provider_session_bootstrap_replay_v1", "provider_transport_gap", "PROVIDER NETWORK BLOCKED"),
    config,
)
assert session_options and session_options["session_bootstrap"] is True, session_options
assert session_options["scripted_request_mining"] is False, session_options
assert session_options["document_request_mining"] is False, session_options

# In a media-extraction follow-up the session Lego composes the already-proven
# scripted request-contract miner instead of replacing it. This preserves the
# causal capability that reached provider requests while adding session state.
media_session_options = runtime._adaptive_runtime_options(
    candidate("provider_session_bootstrap_replay_v1", "media_extraction_gap", "CHAIN REACHED"),
    config,
)
assert media_session_options and media_session_options["session_bootstrap"] is True, media_session_options
assert media_session_options["document_request_mining"] is True, media_session_options
assert media_session_options["scripted_request_mining"] is True, media_session_options
assert media_session_options["new_strategy_id"] == "provider_session_bootstrap_replay_v1", media_session_options

planner = (ROOT / "engine_v2/scripts/plan-repairs.mjs").read_text(encoding="utf-8")
for profile in expected:
    assert profile in planner, profile

# The generated runtime must contain materially different executable algorithms,
# not merely a different planner label.
generated = generator.apply(
    "module.exports={getStreams:async function(){return []}};",
    {
        "provider_name": "Synthetic",
        "base_url": "https://provider.example",
        "types": ["movie"],
        "search_paths": ["/?s={query}"],
        "direct_paths": [],
        "request_recipes": [],
        "new_strategy_id": "identity_alias_search_traversal_v1",
        "alias_search": True,
        "runtime_response_salvage": True,
        "document_request_mining": True,
        "session_bootstrap": True,
        "max_pages": 8,
        "max_embeds": 4,
        "max_depth": 3,
        "max_recipe_passes": 2,
        "timeout_ms": 3000,
    },
)
for marker in (
    '"aliasSearch":true',
    '"runtimeResponseSalvage":true',
    '"transitionPrefixes":',
    "function transitionUrls(",
    "function transitionMatch(",
    '"documentRequestMining":true',
    '"sessionBootstrap":true',
    "function documentForms(",
    "async function salvageRuntimeResponses(",
    "searchTitles=c.aliasSearch",
    "if(c.sessionBootstrap)",
):
    assert marker in generated, marker

# Real execution proof 1: localized FR metadata misses, original/alternate title
# hits the provider catalogue, and the alias strategy reaches terminal media.
base_alias = "module.exports={getStreams:async function(){return []}};"
alias_js = generator.apply(
    base_alias,
    {
        "provider_name": "AliasProvider",
        "base_url": "https://provider.example",
        "types": ["movie"],
        "search_paths": ["/?s={query}"],
        "direct_paths": [],
        "request_recipes": [],
        "new_strategy_id": "identity_alias_search_traversal_v1",
        "alias_search": True,
        "max_pages": 8,
        "max_embeds": 4,
        "max_depth": 3,
        "max_recipe_passes": 2,
        "timeout_ms": 3000,
    },
)

# Real execution proof 2: the provider itself gets a successful JSON response
# containing terminal media but still returns []; salvage must recover that
# already-observed response without inventing a provider-specific route.
base_salvage = (
    'module.exports={getStreams:async function(){'
    'await fetch("https://provider.example/api/current");return []}};'
)
salvage_js = generator.apply(
    base_salvage,
    {
        "provider_name": "SalvageProvider",
        "base_url": "https://provider.example",
        "types": ["movie"],
        "search_paths": [],
        "direct_paths": [],
        "request_recipes": [],
        "new_strategy_id": "runtime_response_salvage_v1",
        "runtime_response_salvage": True,
        "max_pages": 8,
        "max_embeds": 4,
        "max_depth": 3,
        "max_recipe_passes": 2,
        "timeout_ms": 3000,
    },
)

shape_js = generator.apply(base_salvage, shape_options)
# Force a captured player path as in independent worker replay, so the
# generic resolver cannot silently reopen a rejected structured document.
player_shape_js = generator.apply(
    'module.exports={getStreams:async function(){'
    'await fetch("https://provider.example/player/current");return []}};',
    dict(shape_options, search_paths=[], direct_paths=[], request_recipes=[]),
)
assert '"runtimeResponseSalvage":true' in shape_js, shape_js
assert "function responseIdentityScope(" in shape_js, shape_js
assert "function responseIdentityYear(" in shape_js, shape_js
assert "function responseMediaRows(" in shape_js, shape_js
assert 'c.newStrategyId==="media_response_shape_inference_v1"' in shape_js, shape_js

def run_node(module_source: str, scenario: str) -> dict:
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        module_path = td / "provider.cjs"
        runner_path = td / "runner.cjs"
        module_path.write_text(module_source, encoding="utf-8")
        runner_path.write_text(
            r'''
globalThis.TMDB_API_KEY="test";
const scenario=process.argv[2];
function response(body,type="text/html",status=200){
  const headers={
    get:(name)=>String(name||"").toLowerCase()==="content-type"?type:null,
    getSetCookie:()=>[],
  };
  return {
    ok:status>=200&&status<300,
    status,
    url:"",
    headers,
    text:async()=>String(body),
    json:async()=>JSON.parse(String(body)),
    clone(){return response(body,type,status)},
  };
}
globalThis.fetch=async function(url,init){
  url=String(url);
  if(url.includes("api.themoviedb.org")){
    if(scenario==="alias") return response(JSON.stringify({
      title:"La Colonie",
      original_title:"The Colony",
      release_date:"2021-08-27",
      alternative_titles:{titles:[{title:"The Colony"}]},
      external_ids:{imdb_id:"tt6506264"}
    }),"application/json");
    return response(JSON.stringify({
      title:"Interstellar",
      original_title:"Interstellar",
      release_date:"2014-11-05",
      alternative_titles:{titles:[]},
      external_ids:{imdb_id:"tt0816692"}
    }),"application/json");
  }
  if(scenario==="alias"){
    if(url.includes("%3Fs=")) throw new Error("unexpected encoded path");
    if(url.includes("?s=La%20Colonie")) return response("<html>aucun résultat</html>");
    if(url.includes("?s=The%20Colony")) return response('<a href="/the-colony-2021/">The Colony 2021</a>');
    if(url.includes("/the-colony-2021/")) return response('<a href="https://cdn.example/the-colony.m3u8">Play</a>');
  }
  if(scenario==="salvage"&&url.includes("/api/current")){
    return response(JSON.stringify({title:"Interstellar",year:2014,source:"https://cdn.example/interstellar.m3u8"}),"application/json");
  }
  if(scenario==="salvage-no-label"&&url.includes("/api/current")){
    return response(JSON.stringify({source:"https://cdn.example/interstellar.m3u8"}),"application/json");
  }
  if(scenario==="salvage-unrelated"&&url.includes("/api/current")){
    return response(JSON.stringify({results:[
      {title:"Unrelated Movie",year:2020,source:"https://cdn.example/wrong.m3u8"}
    ]}),"application/json");
  }
  if(scenario==="shape"&&url.includes("/api/current")){
    return response(JSON.stringify({results:[
      {title:"Interstellar",year:2023,source:"https://cdn.example/remake-wrong-year.m3u8"},
      {title:"Unrelated Movie",year:2020,source:"https://cdn.example/wrong.m3u8"},
      {title:"Interstellar",year:2014,source:"https://cdn.example/interstellar.m3u8"}
    ]}),"application/json");
  }
  if((scenario==="shape-id-conflict"||scenario==="shape-id-conflict-only")&&url.includes("/api/current")){
    const wrong=[
      {title:"Interstellar",year:2014,tmdb_id:999,source:"https://cdn.example/wrong-tmdb.m3u8"},
      {title:"Interstellar",year:2014,tmdbId:"157336",imdb_id:"tt9999999",source:"https://cdn.example/wrong-imdb.m3u8"},
      {tmdbId:999,results:[{title:"Interstellar",year:2014,source:"https://cdn.example/wrong-wrapper.m3u8"}]}
    ];
    const good={title:"Interstellar",year:2014,tmdbId:"157336",imdbId:"tt0816692",id:999,source:"https://cdn.example/interstellar.m3u8",servers:[{tmdb_id:999,source:"https://cdn.example/wrong-nested.m3u8"}]};
    return response(JSON.stringify({results:scenario==="shape-id-conflict"?wrong.concat([good]):wrong}),"application/json");
  }
  if(scenario.startsWith("player-coordinate-")&&url.includes("/player/current")){
    const wrong={title:"Interstellar",year:2014,tmdbId:"999",source:"https://cdn.example/wrong.m3u8"};
    const good={title:"Translated fixture title",year:2014,tmdbId:"157336",source:"https://cdn.example/interstellar.m3u8",servers:[{tmdbId:"999",source:"https://cdn.example/wrong-nested.m3u8"}]};
    const idOnly={tmdb_id:157336,source:"https://cdn.example/interstellar.m3u8"};
    return response(JSON.stringify({results:scenario==="player-coordinate-miss"?[wrong]:scenario==="player-coordinate-id-only"?[wrong,idOnly]:[wrong,good]}),"application/json");
  }
  if(scenario==="shape-miss"&&url.includes("/api/current")){
    return response(JSON.stringify({results:[
      {title:"Interstellar",year:2023,source:"https://cdn.example/remake-wrong-year.m3u8"},
      {title:"Unrelated Movie",year:2020,source:"https://cdn.example/wrong.m3u8"}
    ]}),"application/json");
  }
  if(scenario==="shape-auxiliary"&&url.includes("/api/current")){
    return response(JSON.stringify({results:[{
      title:"Interstellar",year:2014,
      poster:"https://cdn.example/interstellar-poster.jpg",
      trailer:"https://cdn.example/wrong-trailer.m3u8",
      url:"https://provider.example/movie/interstellar",
      assets:{thumbnail:"https://cdn.example/thumb.jpg"},
      servers:[{name:"Server A",embed:"https://player.example/embed/interstellar"}],
      source:"https://cdn.example/interstellar.m3u8"
    }]}),"application/json");
  }
  return response("not found","text/plain",404);
};
(async()=>{
  const provider=require(process.argv[3]);
  const identityScenario=scenario.startsWith("player-coordinate-")||["salvage","salvage-no-label","salvage-unrelated","shape","shape-miss","shape-auxiliary","shape-id-conflict","shape-id-conflict-only"].includes(scenario);
  const rows=await provider.getStreams({tmdbId:"157336",mediaType:"movie",imdbId:scenario.startsWith("shape-id-conflict")?"tt0816692":"",title:identityScenario?"Interstellar":"",year:identityScenario?2014:0});
  process.stdout.write(JSON.stringify(rows));
})().catch(e=>{console.error(e&&e.stack||e);process.exit(1)});
''',
            encoding="utf-8",
        )
        proc = subprocess.run(
            ["node", str(runner_path), scenario, str(module_path)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=20,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        rows = json.loads(proc.stdout or "[]")
        assert isinstance(rows, list), rows
        return {"rows": rows, "stderr": proc.stderr}

alias_result = run_node(alias_js, "alias")
assert any(str(row.get("url") or "").endswith("/the-colony.m3u8") for row in alias_result["rows"]), alias_result

salvage_result = run_node(salvage_js, "salvage")
assert any(str(row.get("url") or "").endswith("/interstellar.m3u8") for row in salvage_result["rows"]), salvage_result

# Standard salvage previously flattened every URL in structured provider JSON,
# yielding wrong-title and wrong-year streams on the real nine-provider cohort.
# Reuse the Brain's strict source-owned title/year scoping for explicit JSON,
# keeping unlabelled direct source responses on their original recovery path.
salvage_mixed = run_node(salvage_js, "shape")
assert [row["url"] for row in salvage_mixed["rows"]] == [
    "https://cdn.example/interstellar.m3u8"
], salvage_mixed
salvage_wrong = run_node(salvage_js, "shape-miss")
assert salvage_wrong["rows"] == [], salvage_wrong
salvage_unrelated = run_node(salvage_js, "salvage-unrelated")
assert salvage_unrelated["rows"] == [], salvage_unrelated
salvage_no_label = run_node(salvage_js, "salvage-no-label")
assert [row["url"] for row in salvage_no_label["rows"]] == [
    "https://cdn.example/interstellar.m3u8"
], salvage_no_label
salvage_auxiliary = run_node(salvage_js, "shape-auxiliary")
assert any(row["url"]=="https://cdn.example/interstellar.m3u8"
           for row in salvage_auxiliary["rows"]), salvage_auxiliary
assert not any("wrong-trailer" in row["url"] or "poster" in row["url"]
               for row in salvage_auxiliary["rows"]), salvage_auxiliary


shape_result = run_node(shape_js, "shape")
assert any(str(row.get("url") or "").endswith("/interstellar.m3u8") for row in shape_result["rows"]), shape_result
assert not any(str(row.get("url") or "").endswith("/wrong.m3u8") for row in shape_result["rows"]), shape_result
assert not any(str(row.get("url") or "").endswith("/remake-wrong-year.m3u8") for row in shape_result["rows"]), shape_result
shape_miss = run_node(shape_js, "shape-miss")
assert shape_miss["rows"] == [], shape_miss
shape_auxiliary = run_node(shape_js, "shape-auxiliary")
assert any(str(row.get("url") or "").endswith("/interstellar.m3u8") for row in shape_auxiliary["rows"]), shape_auxiliary
assert not any("wrong-trailer.m3u8" in str(row.get("url") or "") for row in shape_auxiliary["rows"]), shape_auxiliary
assert not any("interstellar-poster" in str(row.get("url") or "") for row in shape_auxiliary["rows"]), shape_auxiliary
assert not any(str(row.get("url") or "").endswith("/movie/interstellar") for row in shape_auxiliary["rows"]), shape_auxiliary

# Same-title explicit catalogue contradictions must never survive either recovery path.
for generated in (shape_js, salvage_js):
    id_result = run_node(generated, "shape-id-conflict")
    assert [row["url"] for row in id_result["rows"]] == ["https://cdn.example/interstellar.m3u8"], id_result
    id_miss = run_node(generated, "shape-id-conflict-only")
    assert id_miss["rows"] == [], id_miss

# The negative must stay rejected even after the captured player fallback.
for scenario, expected in (
    ("player-coordinate-miss", []),
    ("player-coordinate-translated", ["https://cdn.example/interstellar.m3u8"]),
    ("player-coordinate-id-only", ["https://cdn.example/interstellar.m3u8"]),
):
    observed = run_node(player_shape_js, scenario)
    assert [row["url"] for row in observed["rows"]] == expected, observed

# Real execution proof 3: a CHAIN REACHED provider stops after a valid detail
# response. The Brain must use provider-owned route templates as recognition
# hints, mine neutral same-origin transitions from the already-observed document,
# and traverse them without any provider-specific repair code.
v5_spec = importlib.util.spec_from_file_location(
    "adaptive_v5_transition_test",
    ROOT / "scripts/provider_patches/adaptive_runtime_recovery_v5.py",
)
assert v5_spec and v5_spec.loader
v5 = importlib.util.module_from_spec(v5_spec)
v5_spec.loader.exec_module(v5)
base_transition = (
    'module.exports={getStreams:async function(){'
    'await fetch("https://provider.example/search?q=Interstellar");'
    'await fetch("https://provider.example/movie/42/interstellar.xhtml");'
    'return []}};'
)
transition_js = v5.apply(base_transition, options=terminal_options)
assert '"runtimeRevision":"generic-core-v3"' in transition_js, transition_js
assert "generic-core-v4-current-contract-probe" not in transition_js, transition_js
assert 'if(proof==="extension"){if(mediaType(type))proof="mime";else if(mediaDisposition(disposition))proof="disposition";else proof=""}' in transition_js, transition_js
assert 'if(contractProof==="extension")' in transition_js, transition_js

def run_transition(module_source: str) -> list[dict]:
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        module_path = td / "provider.cjs"
        runner_path = td / "runner.cjs"
        module_path.write_text(module_source, encoding="utf-8")
        runner_path.write_text(
            r'''
globalThis.TMDB_API_KEY="test";
function response(body,type="text/html",status=200,url=""){
  const headers={get:(name)=>String(name||"").toLowerCase()==="content-type"?type:null,getSetCookie:()=>[]};
  return {ok:status>=200&&status<300,status,url,headers,text:async()=>String(body),json:async()=>JSON.parse(String(body)),clone(){return response(body,type,status,url)}};
}
globalThis.fetch=async function(url){
  url=String(url);
  if(url.includes("api.themoviedb.org")) return response(JSON.stringify({title:"Interstellar",release_date:"2014-11-05"}),"application/json",200,url);
  if(url==="https://provider.example/search?q=Interstellar") return response('<a href="/movie/42/interstellar.xhtml">Interstellar 2014</a>',"text/html",200,url);
  if(url==="https://provider.example/movie/42/interstellar.xhtml") return response('<script>window.next="\\/confirm\\/42\\/9\\/interstellar.xhtml"</script>',"text/html",200,url);
  if(url==="https://provider.example/confirm/42/9/interstellar.xhtml") return response('<div data-next="internal/42/9/interstellar.xhtml">continue</div>',"text/html",200,url);
  if(url==="https://provider.example/internal/42/9/interstellar.xhtml") return response('<script>var file="https://cdn.example/interstellar/master.m3u8"</script>',"text/html",200,url);
  if(url==="https://cdn.example/interstellar/master.m3u8") return response("#EXTM3U\n#EXT-X-VERSION:3\n","application/vnd.apple.mpegurl",200,url);
  return response("not found","text/plain",404,url);
};
(async()=>{
  const provider=require(process.argv[2]);
  const rows=await provider.getStreams({tmdbId:"157336",mediaType:"movie",title:"Interstellar",year:2014});
  process.stdout.write(JSON.stringify(rows));
})().catch(e=>{console.error(e&&e.stack||e);process.exit(1)});
''',
            encoding="utf-8",
        )
        proc = subprocess.run(
            ["node", str(runner_path), str(module_path)],
            cwd=ROOT,
            text=True,
            capture_output=True,
            timeout=20,
            check=False,
        )
        assert proc.returncode == 0, proc.stderr
        rows = json.loads(proc.stdout or "[]")
        assert isinstance(rows, list), rows
        return rows

transition_rows = run_transition(transition_js)
assert any(str(row.get("url") or "") == "https://cdn.example/interstellar/master.m3u8" for row in transition_rows), transition_rows

print("Brain third-order runtime strategy execution passed")
