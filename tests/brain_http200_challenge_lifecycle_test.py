#!/usr/bin/env python3
"""Source-trace 200 challenge must survive the worker->Brain planner boundary."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import brain_repair_runtime as brain

def row(kind, page_signal="unknown"):
    return {
        "stage": "content_lookup", "method": "GET", "status": 200, "ok": True,
        "response_challenge_kind": kind,
        "http_observation": {"page_signal": page_signal},
        "response_structure": {
            "kind": "html", "tags": [{"tag": "iframe"}],
            "player_markup": {"rows": [{
                "tag": "iframe", "count": 1,
                "value_kinds": {"src": "absolute_url"},
                "value_shapes": {"src": {"kind": "embed_route", "origin": "cross_origin"}},
            }]},
        },
        "declared_player_candidate_count": 1,
    }

def projected(value):
    safe = brain._planner_result({
        "status": "unhealthy",
        "tests": [{"fixture": {"category": "movie"},
                   "status": "no_streams", "stream_count": 0,
                   "network_observations": [value]}],
    })
    return safe["tests"][0]["network_observations"][0]

assert projected(row("cloudflare"))["source_challenge"] is True
assert projected(row("generic"))["source_challenge"] is True
assert projected(row(""))["source_challenge"] is False
assert projected(row("", "challenge_markup"))["source_challenge"] is True
assert projected(row("cloudflare"))["source_shape"]["hasPlayerSource"] is True

worker = (ROOT / "scripts/provider_worker.cjs").read_text()
planner = (ROOT / "engine_v2/scripts/plan-repairs.mjs").read_text()
assert "observation.response_challenge_kind = responseChallenge;" in worker
assert "row.source_challenge !== true" in planner
assert "const challengeOnly = returned === 0" in planner
assert "status: blocked || (challengeOnly ? 200 : 403)" in planner

js = """
import {classifyFailure} from './engine_v2/src/repair-brain.mjs';
import assert from 'node:assert/strict';
const blocked = {invoked:true,dns:{ok:true},request:{mediaType:'movie'},
  stages:{homepage:{status:200,challenge:true}}};
assert.equal(classifyFailure(blocked),'transport_blocked');
const ordinary = {invoked:true,dns:{ok:true},request:{mediaType:'movie'},
  stages:{homepage:{status:200,challenge:false}}};
assert.notEqual(classifyFailure(ordinary),'transport_blocked');
console.log(JSON.stringify({httpStatus:200,challengeClass:'transport_blocked',
  ordinaryClass:classifyFailure(ordinary),nonFakedHttpStatus:true}));
"""
proc = subprocess.run(["node", "--input-type=module", "-e", js], cwd=ROOT, text=True, capture_output=True)
assert proc.returncode == 0, proc.stderr
print("BRAIN_HTTP200_CHALLENGE_BRIDGE " + proc.stdout.strip() +
      " fixtureProjection=4 sourceDriven=true playbackProof=false")
