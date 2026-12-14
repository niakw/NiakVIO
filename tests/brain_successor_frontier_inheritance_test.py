#!/usr/bin/env python3
"""Generic Brain successor must preserve verified source-pinned navigation.

A predecessor's valid runtime compilation is not native playback proof, but
replacing its wrapper cannot silently erase its source routes and requests.
"""
from __future__ import annotations
import copy
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from adaptive_runtime import runtime_repair as brain

spec=importlib.util.spec_from_file_location("runtime_generator",ROOT/"scripts"/"adaptive_runtime"/"runtime_recovery_generator.py")
assert spec and spec.loader
mod=importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

native='module.exports={getStreams:async function(){return []}};\n'
recipe={
    "route":"/api/resolve/{id}","origin":"https://demo.example",
    "role":"player","method":"POST","bodyKind":"json",
    "body":{"tmdb":"{tmdbId}","type":"{mediaType}"},"headerNames":["accept"],
    "response":"json","semanticType":"movie","streamProof":False,
    "requiredBindings":[],"executable":True,
}
previous={
    "provider_name":"Demo","base_url":"https://demo.example",
    "types":["movie"],"search_paths":["/search/{query}"],
    "direct_paths":["/watch/{slug}","/episode/{id}"],
    "endpoint_origins":["https://demo.example"],
    "request_recipes":[recipe],"transition_prefixes":["/player/"],
    "max_pages":14,"max_embeds":12,"max_depth":4,
    "document_request_mining":True,"scripted_request_mining":True,
    "runtime_response_salvage":True,"new_strategy_id":"route_transition_graph_v2",
}
source=mod.apply(native,options=previous)
assert "NUVIO_ADAPTIVE_RUNTIME_CORE_V7:" in source
v5_spec=importlib.util.spec_from_file_location(
    "verified_v5",ROOT/"scripts"/"provider_patches"/"adaptive_runtime_recovery_v5.py"
)
assert v5_spec and v5_spec.loader
v5=importlib.util.module_from_spec(v5_spec)
v5_spec.loader.exec_module(v5)
verified_source=v5.apply(native,options=previous)
assert "NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:" in verified_source
fresh={
    "provider_name":"Demo","base_url":"https://demo.example",
    "types":["movie"],"search_paths":[],"direct_paths":[],
    "endpoint_origins":["https://demo.example"],
    "request_recipes":[],"transition_prefixes":[],
    "max_pages":6,"max_embeds":5,"max_depth":2,
    "document_request_mining":False,"scripted_request_mining":True,
    "runtime_response_salvage":False,
    "new_strategy_id":"external_player_script_request_bootstrap_v1",
}
candidate={"canonical_id":"demo","metadata":{"baseUrl":"https://demo.example","supportedTypes":["movie"]}}
merged=brain.inherited_compiled_player_frontier(source,fresh,candidate)
assert merged["search_paths"]==["/search/{query}"],merged
verified=brain.inherited_compiled_player_frontier(verified_source,fresh,candidate)
assert verified["search_paths"]==["/search/{query}"],verified
assert verified["direct_paths"]==["/watch/{slug}","/episode/{id}"],verified
assert len(verified.get("request_recipes") or [])==1,verified
assert verified["new_strategy_id"]=="external_player_script_request_bootstrap_v1"
assert verified["inherited_compiled_frontier"]["sourceMarkerVerified"] is True
assert verified["inherited_compiled_frontier"]["parentLayerCount"]==1
layer_options={**verified,"retain_verified_predecessor_runtime":True}
new_v5=v5.apply(native,options=layer_options)
layered=brain.compose_verified_player_runtime(verified_source,native,new_v5)
assert layered.count("/* NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:")==2
layered_frontier=brain.inherited_compiled_player_frontier(layered,fresh,candidate)
assert layered_frontier["inherited_compiled_frontier"]["parentLayerCount"]==2
# Third-layer generation is *not* a safe workaround. Its repeated
# ValueError in live Corsflix Learning #49181586847 consumed two mutation
# attempts despite the trusted parent already containing two runtime wrappers.
# The shared matcher must exclude all additive adaptive profiles at the
# attested cap and preserve non-adaptive alternatives, before generation.
from unittest.mock import patch

assert brain.adaptive_successor_layer_limit(layered,fresh,candidate)
assert not brain.adaptive_successor_layer_limit(verified_source,fresh,candidate)
assert not brain.adaptive_successor_layer_limit(native,fresh,candidate)
assert not brain.adaptive_successor_layer_limit(layered,{"base_url":"https://else.example"},candidate)
layer_result={"status":"no_streams","evidence":{"streams_playable":0,"streams_returned":0}}
with patch.object(brain, "_adaptive_runtime_options", return_value=fresh), patch.object(
    brain._base, "matching_profiles",
    return_value=["media_response_shape_inference_v1","adaptive_runtime_recovery",brain.SAFE_STRUCTURED_PARSE_PROFILE],
):
    blocked=brain.matching_profiles(candidate,layer_result,layered,{})
    assert blocked == [brain.SAFE_STRUCTURED_PARSE_PROFILE], blocked
    assert candidate["brain_runtime_layer_exhaustion"]["reason"] == "adaptive_successor_layer_budget_exhausted"
    assert candidate["brain_runtime_layer_exhaustion"]["proofAuthority"] is False
    assert candidate["brain_runtime_layer_exhaustion"]["requiresNewArchitecture"] is True
    allowed=brain.matching_profiles(candidate,layer_result,verified_source,{})
    assert "media_response_shape_inference_v1" in allowed, allowed
    assert "adaptive_runtime_recovery" in allowed, allowed

with tempfile.TemporaryDirectory(prefix="brain-frontier-layers-") as directory:
    path=Path(directory)/"layered.cjs"
    path.write_text(layered,encoding="utf-8")
    subprocess.run(["node","--check",str(path)],check=True,capture_output=True,timeout=20)
    probe="""
const fs=require('fs'),vm=require('vm');
const src=fs.readFileSync(process.argv[1],'utf8');
const sandbox={module:{exports:{}},exports:{},URL,URLSearchParams,AbortController,
  setTimeout,clearTimeout,Uint8Array,fetch:async()=>{throw Error('network forbidden')}};
sandbox.globalThis=sandbox;
vm.runInNewContext(src,sandbox,{timeout:5000});
if(typeof sandbox.module.exports.getStreams!=='function'
  ||sandbox.module.exports.getStreams.__nuvioAdaptiveDepth!==2)
  process.exit(2);
console.log('layers=2');
"""
    compiled=subprocess.run(["node","-e",probe,str(path)],capture_output=True,
                            text=True,timeout=20)
    assert compiled.returncode==0,(compiled.stdout,compiled.stderr)
    assert "layers=2" in compiled.stdout,compiled.stdout
# An incorrect predecessor boundary must fail closed instead of duplicating JS.
try:
    brain.compose_verified_player_runtime(verified_source,native,"bad code")
except ValueError:
    pass
else:
    raise AssertionError("unverified successor code must be rejected")
assert merged["direct_paths"]==["/watch/{slug}","/episode/{id}"],merged
assert merged["transition_prefixes"]==["/player/"],merged
assert merged["request_recipes"] and merged["request_recipes"][0]["route"]==recipe["route"],merged
assert merged["max_pages"]==14 and merged["max_depth"]==4,merged
assert merged["document_request_mining"] and merged["runtime_response_salvage"],merged
assert merged["new_strategy_id"]=="external_player_script_request_bootstrap_v1",merged
assert merged["inherited_compiled_frontier"]["sourceMarkerVerified"] is True
assert merged["inherited_compiled_frontier"]["proofAuthority"] is False
assert merged["inherited_compiled_frontier"]["publicationAuthority"] is False
assert not fresh["direct_paths"],"do not mutate new strategy plan in place"
compiled=mod.apply(native,options=merged)
assert "NUVIO_ADAPTIVE_RUNTIME_CORE_V7:" in compiled
with tempfile.TemporaryDirectory(prefix="brain-frontier-") as directory:
    path=Path(directory)/"successor.cjs"
    path.write_text(compiled,encoding="utf-8")
    subprocess.run(["node","--check",str(path)],check=True,capture_output=True,timeout=20)
# A mismatched base or a tampered embedded config cannot supply authority.
mismatch={**fresh,"base_url":"https://different.example"}
assert "inherited_compiled_frontier" not in brain.inherited_compiled_player_frontier(source,mismatch,candidate)
tampered=source.replace('"directPaths":["/watch/{slug}","/episode/{id}"]','"directPaths":["/different/{slug}"]',1)
assert tampered!=source
assert "inherited_compiled_frontier" not in brain.inherited_compiled_player_frontier(tampered,fresh,candidate)
verified_tampered=verified_source.replace(
    '"directPaths":["/watch/{slug}","/episode/{id}"]',
    '"directPaths":["/different/{slug}"]',1
)
assert verified_tampered!=verified_source
assert "inherited_compiled_frontier" not in brain.inherited_compiled_player_frontier(
    verified_tampered,fresh,candidate
)
# Opaque origin and credential body must not survive the transfer.
unsafe_recipe={**recipe,"body":{"Authorization":"SECRET","type":"{mediaType}"}}
malicious=mod.apply(native,options={**previous,"request_recipes":[unsafe_recipe]})
safe=brain.inherited_compiled_player_frontier(malicious,fresh,candidate)
assert safe.get("request_recipes")==[],safe
# A previous child with foreign origin cannot inherit executable requests.
foreign={**recipe,"origin":"https://unrelated.example"}
cross=mod.apply(native,options={**previous,"request_recipes":[foreign]})
fenced=brain.inherited_compiled_player_frontier(cross,fresh,candidate)
assert fenced.get("request_recipes")==[],fenced
print("FIELD_BRAIN_SUCCESSOR_FRONTIER prior_routes=3 inherited_routes=3 "
      "previous_recipe=1 safe_recipe=1 foreign_recipe=0 credentials_rejected=true "
      "strategy_new=true core_v7_and_verified_v5_digest_attested=true compiled=true two_layers_installed=true publication=false native_playback=false")
