#!/usr/bin/env python3
"""P0.3: source response structure reaches Brain without values and changes its hypothesis."""
from __future__ import annotations
import json
import subprocess
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import brain_repair_runtime as runtime  # noqa: E402

raw_shape = {
    "kind": "html",
    "tags": [{"tag": "iframe", "attributes": ["src"]}],
    "player_markup": {"rows": [
        {"tag": "iframe", "value_kinds": {"src": "absolute_url"},
         "address_refs": {"src": ["r1"]}},
    ]},
    "script_resources": [{"role": "chunk", "url": "https://private.invalid/?token=SENSITIVE"}],
}
structure = runtime._sanitized_response_shape(raw_shape)
assert structure == {
    "kind": "html", "tags": ["iframe"],
    "hasPlayerSource": True, "hasEncodedPlayer": False,
    "hasScriptResource": True,
}, structure
assert "private.invalid" not in repr(structure) and "r1" not in repr(structure)
json_shape = runtime._sanitized_response_shape({"kind": "json", "fields": [
    {"path": "data.episodes[].sources[].url", "type": "string"},
    {"path": "data.sessionKey", "type": "string"},
]})
assert json_shape["roles"] == ["address_field", "episode", "source"], json_shape
assert "sessionkey" not in repr(json_shape)

def plan(observation):
    result = {
        "status": "no_streams",
        "evidence": {"streams_playable": 0, "streams_returned": 0},
        "tests": [{
            "status": "no_streams", "failure_class": "provider_network_zero_result",
            "fixture": {"category": "movie"},
            "streams_playable": 0, "stream_count": 0,
            "network_observations": [observation],
        }],
    }
    safe = runtime._planner_result(result)
    sample = safe["tests"][0]["network_observations"][0]
    assert sample["source_shape"] == observation["expected_shape"]
    payload = {
        "items": [{
            "key": "movie:source-test", "candidate": {
                "canonical_id": "source-test",
                "parentArtifactSha256": "a" * 64,
                "parentAuthority": "published-exact-current-bytes",
                "metadata": {"supportedTypes": ["movie"]},
            }, "result": safe, "state": {},
        }],
    }
    proc = subprocess.run(
        ["node", "engine_v2/scripts/plan-repairs.mjs"],
        cwd=ROOT, input=json.dumps(payload), text=True, capture_output=True,
        timeout=30, check=True,
    )
    return json.loads(proc.stdout)["plans"]["movie:source-test"]

def obs(stage, shape, challenge=False, ok=True, source=None):
    return {
        "stage": stage, "status": 200 if ok else 403,
        "ok": ok, "infrastructure": False, "response_structure": source if source is not None else raw_shape,
        "expected_shape": shape,
        "http_observation": {"page_signal": "challenge_markup" if challenge else ""},
    }

# Remove the test-only expected_shape before invoking the sanitizer.
def routed(stage, challenge=False, ok=True, shape=structure, source=None, media="movie"):
    observation = obs(stage, shape, challenge, ok, source)
    observation.pop("expected_shape")
    safe = runtime._planner_result({
        "status": "no_streams", "evidence": {"streams_playable": 0, "streams_returned": 0},
        "tests": [{
            "status": "no_streams", "failure_class": "provider_network_zero_result",
            "fixture": {"category": media},
            "streams_playable": 0, "stream_count": 0, "network_observations": [observation],
        }],
    })
    row = safe["tests"][0]["network_observations"][0]
    assert row["source_shape"] == shape
    payload = {"items": [{"key": "movie:source-test", "candidate": {
        "canonical_id": "source-test", "parentArtifactSha256": "a" * 64,
        "parentAuthority": "published-exact-current-bytes",
        "metadata": {"supportedTypes": [media]},
    }, "result": safe, "state": {}}]}
    result = subprocess.run(["node", "engine_v2/scripts/plan-repairs.mjs"],
        cwd=ROOT, input=json.dumps(payload), text=True, capture_output=True, timeout=30)
    assert result.returncode == 0, (result.stderr, result.stdout)
    return json.loads(result.stdout)["plans"]["movie:source-test"]

positive = routed("episode")
assert positive["failureClass"] == "media_extraction_gap", positive
assert positive["observedPipelineStage"] == "player", positive
# A search page or challenge cannot be accepted as source-owned player evidence.
for stage, challenge, ok in [
    ("search", False, True), ("episode", True, True), ("player", False, False)
]:
    negative = routed(stage, challenge, ok)
    assert negative["failureClass"] != "media_extraction_gap", (stage, challenge, ok, negative)
# JSON source responses require a real data path + address field; the generic
# search catalogue cannot be confused with source player/media presence.
raw_json = {"kind": "json", "fields": [
    {"path": "data.episodes[].sources[].url", "type": "string"},
    {"path": "data.sessionKey", "type": "string"},
]}
terminal_json = routed("episode", shape=json_shape, source=raw_json, media="anime")
assert terminal_json["failureClass"] == "media_extraction_gap", terminal_json
raw_episode = {"kind": "json", "fields": [
    {"path": "data.episodes[].number", "type": "number"},
]}
episode_shape = runtime._sanitized_response_shape(raw_episode)
episode_json = routed("detail", shape=episode_shape, source=raw_episode, media="tv")
assert episode_json["failureClass"] == "episode_gap", episode_json
search_json = routed("search", shape=json_shape, source=raw_json, media="anime")
assert search_json["failureClass"] != "media_extraction_gap", search_json
challenge_json = routed("episode", challenge=True, shape=json_shape, source=raw_json, media="anime")
assert challenge_json["failureClass"] != "media_extraction_gap", challenge_json
print("BRAIN_SOURCE_SHAPE_ROUTING_OK HTML player, JSON source and episode frontiers; search/challenge excluded; no media certified")
