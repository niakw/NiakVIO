#!/usr/bin/env python3
"""A real provider HTTP source route admits a same-run sandbox Brain repair,
not a native-certified result; stale, synthetic-only and foreign receipts fail closed.
"""
from __future__ import annotations
import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
import run_provider_brain_repair as brain  # noqa: E402

SHA="a"*40
RUN="123456"
def receipt(row):
    return {"schemaVersion":5,"executionSourceSha":SHA,"executionRunId":RUN,
        "providerCount":1,"providers":[row]}
base={"providerId":"good","status":"proven","routes":["/search/{query}"],
      "tasks":[{"serverSuccess":True,"providerRequestCount":2,"provenRouteCount":1}]}
with tempfile.TemporaryDirectory() as td:
    path=Path(td)/"fresh.json"
    def select(data):
        path.write_text(json.dumps(data),encoding="utf-8")
        return brain.live_source_proof_providers(path,run_id=RUN)
    assert select(receipt(base))=={"good"}
    # A true provider-origin 2xx can expose an unrecognized page/JSON source
    # shape even with no generalized routes. Brain must be able to discover it.
    raw_observed={**base,"status":"no-proven-route","routes":[],
                  "tasks":[{"workerStatus":"ok","serverSuccess":True,
                            "providerRequestCount":2,"provenRouteCount":0}]}
    assert select(receipt(raw_observed))=={"good"}
    assert select(receipt({**raw_observed,"tasks":[
        {"workerStatus":"ok","serverSuccess":True,"providerRequestCount":2,
         "provenRouteCount":0,"error":"provider_waf_challenge"}
    ]}))==set()
    assert select(receipt({**raw_observed,"tasks":[
        {"workerStatus":"ok","serverSuccess":True,"providerRequestCount":0,
         "provenRouteCount":0}
    ]}))==set()
    assert select(receipt({**base,"tasks":[{"serverSuccess":False,"providerRequestCount":2,"provenRouteCount":1}]}))==set()
    assert select(receipt({**base,"tasks":[{"serverSuccess":True,"providerRequestCount":0,"provenRouteCount":1}]}))==set()
    assert select(receipt({**base,"status":"transport-blocked"}))==set()
    path.write_text(json.dumps(receipt(base)),encoding="utf-8")
    # A provider JS or repository revision digest may change: it does not
    # select an old JS or block the current provider from the Brain.
    changed=receipt(base)
    changed["executionSourceSha"]="b"*40
    path.write_text(json.dumps(changed),encoding="utf-8")
    assert brain.live_source_proof_providers(path,run_id=RUN)=={"good"}
    changed["executionRunId"]="other"
    path.write_text(json.dumps(changed),encoding="utf-8")
    try: brain.live_source_proof_providers(path,run_id=RUN)
    except ValueError: pass
    else: raise AssertionError("foreign RUN source proof admitted")
    state={"repairQueue":[],"providers":[
        {"provider":"good","status":"CHAIN REACHED"},
        {"provider":"other","status":"NO PROOF"},
        {"provider":"waf","status":"HARNESS MISMATCH"},
    ]}
    with patch.object(brain,"status_payload",return_value=state):
        targets,blocked,_=brain.select_targets(
            ["good","other","waf"],include_environment=False,
            shard_count=1,shard_index=0,source_qualified={"good","waf"}
        )
        assert targets==["good"] and not blocked,(targets,blocked)
        targets,blocked,_=brain.select_targets(
            ["good"],include_environment=False,shard_count=1,shard_index=0
        )
        assert targets==[] and not blocked,(targets,blocked)
        # One fresh Fast audit can contain real zero-route NO PROOF rows.
        # Execute each CURRENT JS independently; do not make route proof a
        # condition for source discovery, and never pull in HARNESS cases.
        targets,blocked,_=brain.select_targets(
            ["good","other","waf"],include_environment=False,
            shard_count=1,shard_index=0,source_qualified={"good"},
            current_audit_ids={"good","other","waf"},
        )
        assert targets==["good","other"] and not blocked,(targets,blocked)
# The final plan can differ from the generated child's snapshot after retest.
# Diagnostics must keep source-first causal attribution per exact attempt.
receipt_rows = brain.sanitized_brain_attempts({"rounds": [{
    "round": 1,
    "attempts": [{
        "parent_key": "published:good", "profile": "search_contract_inference_v1",
        "status": "generated", "parent_sha256": "b" * 64,
        "repair_sha256": "c" * 64,
        "brain_plan": {
            "sameRunSourceProfileSelected": True,
            "sameRunSourceProfile": "search_contract_inference_v1",
            "sameRunSourceOrigin": "fast-current-run",
        },
    }],
}]})
assert len(receipt_rows) == 1, receipt_rows
assert receipt_rows[0]["sourceSelectedOnAttempt"] is True, receipt_rows
assert receipt_rows[0]["sourceOriginOnAttempt"] == "fast-current-run", receipt_rows
assert receipt_rows[0]["sourceProfileOnAttempt"] == "search_contract_inference_v1", receipt_rows
assert receipt_rows[0]["parentSha256"] == "b" * 64, receipt_rows
assert receipt_rows[0]["repairSha256"] == "c" * 64, receipt_rows

for verdict in (True, False, None, 1, "true"):
    receipts = brain.sanitized_brain_attempts({"rounds": [{
        "round": 1,
        "rejected": [{"parent_key": "published:good", "profile": "search_contract_inference_v1",
                      "status": "no_streams", "causal_exercise_observed": verdict}],
    }]})
    assert receipts[0]["causalExerciseObserved"] is (verdict if type(verdict) is bool else None)

print("BRAIN_SOURCE_QUALIFIED_AUDIT_HANDOFF_OK current_run_only=true current_js_only=true sha_selection=false WAF_and_synthetic_excluded=true causal_attribution_retained=true media_certified=false")
