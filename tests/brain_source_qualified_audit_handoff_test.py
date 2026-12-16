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
        return brain.live_source_proof_providers(path,source_sha=SHA,run_id=RUN)
    assert select(receipt(base))=={"good"}
    assert select(receipt({**base,"tasks":[{"serverSuccess":False,"providerRequestCount":2,"provenRouteCount":1}]}))==set()
    assert select(receipt({**base,"tasks":[{"serverSuccess":True,"providerRequestCount":0,"provenRouteCount":1}]}))==set()
    assert select(receipt({**base,"status":"transport-blocked"}))==set()
    path.write_text(json.dumps(receipt(base)),encoding="utf-8")
    for changed in ({"executionSourceSha":"b"*40},{"executionRunId":"other"}):
        data=receipt(base);data.update(changed);path.write_text(json.dumps(data),encoding="utf-8")
        try: brain.live_source_proof_providers(path,source_sha=SHA,run_id=RUN)
        except ValueError: pass
        else: raise AssertionError("foreign source proof admitted")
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
print("BRAIN_SOURCE_QUALIFIED_AUDIT_HANDOFF_OK no 200-only/synthetic/WAF/foreign SHA shortcut, no media certified")
