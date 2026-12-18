#!/usr/bin/env python3
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
path=ROOT/"scripts/compile_brain_accepted_program_v3.py"
spec=importlib.util.spec_from_file_location("brain_v3_compiler",path)
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

program={
    "schemaVersion":1,
    "profile":"adaptive_runtime_recovery",
    "revision":5,
    "options":{
        "base_url":"https://provider.example",
        "types":["movie"],
        "user_agent":"NiakVIO-Compiler-Test/1.0",
        "search_paths":["/engine/ajax/search.php"],
        "direct_paths":["/api/file/"],
        "experiment_variant":4,
        "experiment_generation":3,
        "experiment_failure_class":"media_extraction_gap",
        "request_recipes":[
            {
                "route":"/engine/ajax/search.php",
                "origin":"https://provider.example",
                "role":"search",
                "method":"POST",
                "bodyKind":"form",
                "body":{"query":"{query}"},
                "headerNames":["accept","content-type","referer"],
                "response":"html-or-text",
                "semanticType":"movie",
                "requiredBindings":[],
                "executable":True,
            },
            {
                "route":"/search?q={query}",
                "origin":"https://www.google.com",
                "role":"search",
                "method":"GET",
                "bodyKind":"none",
                "body":{},
                "headerNames":["accept","referer"],
                "response":"html-or-text",
                "semanticType":"movie",
                "requiredBindings":[],
                "executable":True,
            },
            {
                "route":"/player/{binding:id}",
                "origin":"https://player.example",
                "role":"player",
                "method":"GET",
                "bodyKind":"none",
                "body":{},
                "headerNames":["referer"],
                "response":"html-or-text",
                "semanticType":"movie",
                "requiredBindings":["id"],
                "streamProof":True,
                "executable":True,
            },
        ],
    },
}
compiled=mod.compile_program(program,"demo")
assert compiled["provider"]=="demo"
assert compiled["acceptedProgramRevision"]==5
assert compiled["searchRequestPlan"]==[{
    "base":"https://provider.example",
    "route":"/engine/ajax/search.php",
    "requestSpec":{
        "method":"POST",
        "headers":{
            "Accept":"text/html,application/xhtml+xml,application/json,*/*",
            "Referer":"https://provider.example/",
            "Content-Type":"application/x-www-form-urlencoded",
        },
        "bodyKind":"form",
        "body":{"query":"{query}"},
    },
    "responseKind":"html-or-text",
    "streamProof":False,
    "proofModelVersion":6,
    "sourceRole":"brain-accepted-runtime",
    "semanticTypes":["movie"],
}]
assert compiled["experimentVariant"]==4
assert compiled["experimentGeneration"]==3
assert compiled["experimentFailureClass"]=="media_extraction_gap"
assert compiled["learnedRoutes"]==["/engine/ajax/search.php","/api/file/"]
assert all("google." not in row["base"] for row in compiled["searchRequestPlan"])
assert compiled["providerValuePlan"][0]["steps"][0]["route"]=="/player/{id}"
assert compiled["providerValuePlan"][0]["steps"][0]["base"]=="https://player.example"
assert compiled["providerValuePlan"][0]["steps"][0]["responseKind"]=="html-or-text"

overrides={"provider_patches":{"demo":{
    "official_site":"https://provider.example",
    "search_request_plan":[{
        "base":"https://legacy.example",
        "route":"/?q={query}",
        "requestSpec":{"method":"GET","headers":{}},
        "proofModelVersion":5,
        "sourceRole":"historical-positive",
        "semanticTypes":["movie"],
    }],
    "provider_value_plan":[{
        "searchBase":"https://legacy.example",
        "searchRoute":"/?q={query}",
        "searchRequestSpec":{"method":"GET","headers":{}},
        "steps":[{"base":"https://legacy.example","route":"/watch/{id}","requestSpec":{"method":"GET","headers":{}},"role":"player"}],
        "semanticTypes":["movie"],
        "proofModelVersion":5,
        "sourceRole":"historical-positive",
    }],
}}}
original=copy.deepcopy(overrides)
proposed=mod.apply_compiled(overrides,compiled)
patch=proposed["provider_patches"]["demo"]
assert patch["official_site"]=="https://provider.example"
assert patch["learned_routes"][0:2]==["/engine/ajax/search.php","/api/file/"]
assert patch["brain_accepted_program"]["experiment_generation"]==3
assert patch["search_request_plan"][0]==compiled["searchRequestPlan"][0]
assert patch["search_request_plan"][1]["sourceRole"]=="historical-positive"
assert patch["provider_value_plan"][0]==compiled["providerValuePlan"][0]
assert patch["provider_value_plan"][1]["sourceRole"]=="historical-positive"
assert patch["brain_accepted_program"]["source"]=="strict-brain-accepted-runtime-program"
assert overrides==original

report={
    "acceptedRepairs":[{
        "provider":"demo",
        "profile":"adaptive_runtime_recovery",
        "acceptedProgram":program,
    }],
    "waves":[{
        "batches":[{
            "accepted":[{
                "provider":"demo",
                "acceptedProgram":program,
            }]
        }]
    }],
}
assert mod.find_accepted_program(report,"demo")==program

bad=json.loads(json.dumps(program))
bad["options"]["request_recipes"][2]["requiredBindings"]=["token"]
try:
    mod.compile_program(bad,"demo")
except ValueError:
    pass
else:
    raise AssertionError("unsupported provider-local token binding was persisted")

body_bound=json.loads(json.dumps(program))
body_bound["options"]["request_recipes"][2]["route"]="/player"
body_bound["options"]["request_recipes"][2]["bodyKind"]="form"
body_bound["options"]["request_recipes"][2]["method"]="POST"
body_bound["options"]["request_recipes"][2]["body"]={"id":"{binding:id}"}
try:
    mod.compile_program(body_bound,"demo")
except ValueError:
    pass
else:
    raise AssertionError("binding that ProviderBase cannot represent losslessly was persisted")

# Media-extraction success may not be learned from unrelated marketing/CDN media.
marketing=json.loads(json.dumps(program))
marketing["options"]["request_recipes"][2]["origin"]="https://www.gstatic.com"
marketing["options"]["request_recipes"][2]["route"]="/marketing-cms/demo/videogen.mp4"
try:
    mod.compile_program(marketing,"demo")
except ValueError as exc:
    assert "stream-proof" in str(exc),exc
else:
    raise AssertionError("non-provider marketing media was persisted as positive stream proof")

# Source-owned named reader programs have no terminal stream proof recipe at
# the source page. They may compile only with curated provider-owned reader
# origins and scripted/document request mining, and they persist a generic
# Provider v3 Lego that keeps the audited V5 proof and identity gates.
source_reader=json.loads(json.dumps(program))
source_reader["executedProfile"]="document_request_contract_mining_v1"
source_reader["options"]["experiment_failure_class"]="chain_terminal_gap"
source_reader["options"]["provider_name"]="DemoSource"
source_reader["options"]["new_strategy_id"]="document_request_contract_mining_v1"
source_reader["options"]["document_request_mining"]=True
source_reader["options"]["scripted_request_mining"]=True
source_reader["options"]["source_reader_origins"]=["https://provider.example"]
source_reader["options"]["request_recipes"][2]["streamProof"]=False
source_compiled=mod.compile_program(source_reader,"demo")
assert source_compiled["sourceOwnedNamedReader"]["scriptedRequestMining"] is True
assert source_compiled["sourceOwnedNamedReader"]["sourceReaderOrigins"]==["https://provider.example"]
source_proposed=mod.apply_compiled(overrides,source_compiled)
source_patch=source_proposed["provider_patches"]["demo"]
lego_script="scripts/provider_patches/source_owned_named_reader_runtime_v1.py"
assert lego_script in source_patch["provider_lego_scripts"]
assert source_patch["provider_lego_options"][lego_script]["provider"]=="demo"
assert source_patch["provider_lego_options"][lego_script]["source_reader_origins"]==["https://provider.example"]

bad_source=json.loads(json.dumps(source_reader))
bad_source["options"].pop("source_reader_origins")
try:
    mod.compile_program(bad_source,"demo")
except ValueError as exc:
    assert "stream-proof" in str(exc),exc
else:
    raise AssertionError("source reader strategy without curated provider origins bypassed proof gate")

bad_source=json.loads(json.dumps(source_reader))
bad_source["options"]["source_reader_origins"]=["https://www.google.com"]
try:
    mod.compile_program(bad_source,"demo")
except ValueError as exc:
    assert "stream-proof" in str(exc),exc
else:
    raise AssertionError("non-provider source reader origin bypassed proof gate")

positive_spec=importlib.util.spec_from_file_location("brain_positive_memory",ROOT/"scripts/brain_positive_program_memory.py")
assert positive_spec and positive_spec.loader
positive_mod=importlib.util.module_from_spec(positive_spec)
positive_spec.loader.exec_module(positive_mod)
record=positive_mod.positive_record({
    "provider":"demo",
    "profile":"document_request_contract_mining_v1",
    "reason":"strict_playable_stream_improvement",
    "statusBefore":"no_streams",
    "statusAfter":"healthy",
    "playableBefore":0,
    "playableAfter":1,
    "brainPlan":{"failureClass":"chain_terminal_gap","signature":"source-reader","experimentVariant":0,"experimentGeneration":1},
},source_compiled)
assert record["providerId"]=="demo"
assert positive_mod.validation_rejection_reason(record)==""

print("Brain accepted runtime program -> Provider v3 DATA compiler contract passed")
