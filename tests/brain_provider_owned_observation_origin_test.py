#!/usr/bin/env python3
"""Real sanitized Fast witness: reject unrelated accepted HTML origins.

Evidence source is Fast 48347097188, whose 67movies/Frenchstream HTML
observations included public assistance/documentation hosts. This is not a
network replay or proof of media playback.
"""
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from adaptive_runtime import runtime_repair as runtime
from fast_child_observation_context import safe_observation_recipes
base={
    "canonical_id":"controlled-family",
    "metadata":{"baseUrl":"https://provider.test"},
}
config={"provider_patches":{"controlled-family":{
    "official_site":"https://provider.test",
    "official_hub":"https://provider-backup.test",
}}}
owned=runtime.provider_owned_observation_origins(base,config)
assert "provider.test" in owned and "provider-backup.test" in owned,owned
def observed(host,route="/?s={query}"):
    return {"route":route,"role":"search","method":"GET","bodyKind":"none",
        "body":{},"headerNames":[],"response":"html-or-text",
        "semanticType":"movie","streamProof":False,"requiredBindings":[],
        "executable":True,"source":"current-observation","origin":host}
assert safe_observation_recipes([observed("https://provider.test")],owned_hosts=owned)
assert safe_observation_recipes([observed("https://provider-backup.test")],owned_hosts=owned)
assert safe_observation_recipes([observed("https://cdn.provider.test")],owned_hosts=owned)
for foreign in ("https://support.apple.com", "https://www.dublincore.org",
                "https://support.unrelated.test","https://provider.test.evil.example"):
    assert safe_observation_recipes([observed(foreign)],owned_hosts=owned)==[],foreign
    assert safe_observation_recipes([
        observed("https://provider.test"),observed(foreign),
    ],owned_hosts=owned)==[],foreign

raw={"fixture":{"title":"Synthetic Movie","mediaType":"movie"},"network_observations":[
    {"stage":"search","method":"GET","status":200,"infrastructure":False,
     "proof_url":"https://provider.test/?s=Synthetic%20Movie",
     "path_pattern":"/?s={value}","content_type":"text/html"},
    {"stage":"player","method":"GET","status":200,"infrastructure":False,
     "proof_url":"https://support.apple.com/ht204416","content_type":"text/html"},
    {"stage":"player","method":"GET","status":200,"infrastructure":False,
     "proof_url":"https://www.dublincore.org/specifications/dublin-core/dcmi-terms/terms/source/",
     "content_type":"text/html"},
]}
candidate={**base}
result={"tests":[raw]}
# Without config injection, the metadata alone must give a safe source-owned
# recipe even when there are unrelated 200s wrongly tagged infrastructure=false.
recipes=runtime.observed_request_recipes(candidate,result)
assert len(recipes)==1,recipes
assert recipes[0]["origin"]=="https://provider.test",recipes
assert "apple" not in str(recipes) and "dublincore" not in str(recipes)
assert not runtime.observed_request_recipes(
    {"canonical_id":"unidentified","metadata":{}},result
), "unknown provider authority cannot be inferred from network HTTP 200"
print("FIELD_BRAIN_OWNED_ORIGIN_CENSUS_WITNESS "
      "real_fast_origin_contamination_reproduced=true "
      "foreign_http_200_not_provider_authority=true own_hub_preserved=true "
      "runtime_unsafe_recipes_rejected=true native_playback=false production_repairs=0")
