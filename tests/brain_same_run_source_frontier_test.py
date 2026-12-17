#!/usr/bin/env python3
"""A real same-run HTTP frontier changes Brain strategy, not proof authority."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from brain_source_frontier import frontier_for, load_frontiers  # noqa: E402

SHA = "a" * 40
RUN = "49931396802"
PROVIDER = "family-probe"
TASK = {
    "fixture": "interstellar", "semanticType": "movie",
    "workerStatus": "ok", "serverSuccess": True,
    "providerRequestCount": 4, "provenRouteCount": 2, "streamCount": 0,
    "error": None,
}
ROUTE = {
    "role": "detail", "semanticType": "movie", "status": 200,
    "origin": "https://private.example/?token=NOT_FOR_PLANNER",
    "route": "/detail/private-guest-title",
    "requestSpec": {"headers": {"Cookie": "PRIVATE_COOKIE"}},
}
BASE = {
    "executionSourceSha": SHA, "executionRunId": RUN,
    "providerCount": 1, "providers": [{
        "providerId": PROVIDER, "status": "proven", "routes": ["/detail/private"],
        "routeData": [ROUTE], "tasks": [TASK],
    }],
}

def plan(frontier: dict, *, status: str = "no_streams", observations=None) -> dict:
    item = {
        "key": "movie:family-probe",
        "candidate": {
            "canonical_id": PROVIDER,
            "parentArtifactSha256": "b" * 64,
            "parentAuthority": "published-exact-current-bytes",
            "metadata": {"supportedTypes": ["movie"]},
        },
        "result": {
            "status": status, "sourceProofFrontier": frontier,
            "evidence": {"streams_playable": 0, "streams_returned": 0},
            "tests": [{
                "fixture": {"category": "movie"}, "status": status,
                "failure_class": "provider_network_zero_result",
                "streams_playable": 0, "stream_count": 0,
                "network_observations": observations or [],
            }],
        },
        "state": {},
    }
    result = subprocess.run(
        ["node", "engine_v2/scripts/plan-repairs.mjs"],
        cwd=ROOT, input=json.dumps({"explorationChain": True, "items": [item]}),
        text=True, capture_output=True, timeout=30,
    )
    assert result.returncode == 0, (result.stderr, result.stdout)
    return json.loads(result.stdout)["plans"][item["key"]]


with tempfile.TemporaryDirectory() as td:
    path = Path(td) / "actual.json"
    path.write_text(json.dumps(BASE), encoding="utf-8")
    good = load_frontiers(str(path), SHA, RUN)
    assert list(good) == [PROVIDER], good
    front = good[PROVIDER]
    assert front["roleCounts"] == {"detail": 1}, front
    assert front["roleMediaTypes"] == {"detail": ["movie"]}, front
    assert front["identityVerified"] is False
    assert front["mediaVerified"] is False
    assert front["publicationAuthority"] is False
    assert "private" not in repr(front).lower(), front
    assert "cookie" not in repr(front).lower(), front

    with patch.dict(os.environ, {
        "NUVIO_BRAIN_SOURCE_PROOF_REPORT": str(path),
        "GITHUB_SHA": SHA, "GITHUB_RUN_ID": RUN,
    }):
        assert frontier_for(PROVIDER) == front
        assert frontier_for("another") == {}
    assert load_frontiers(str(path), "c" * 40, RUN) == {}
    assert load_frontiers(str(path), SHA, "49931396803") == {}

    detail_plan = plan(front)
    assert detail_plan["failureClass"] == "player_gap", detail_plan
    assert detail_plan["observedPipelineStage"] == "detail", detail_plan
    assert detail_plan["action"] == "probe-targeted-repair", detail_plan
    assert detail_plan["sameRunSourceProfileSelected"] is True, detail_plan
    assert detail_plan["allowedProfiles"][0] == "proven_route_terminal_traversal_v1", detail_plan

    source = json.loads(json.dumps(BASE))
    source["providers"][0]["routeData"][0]["role"] = "player"
    path.write_text(json.dumps(source), encoding="utf-8")
    load_frontiers.cache_clear()
    player_front = load_frontiers(str(path), SHA, RUN)[PROVIDER]
    player_plan = plan(player_front)
    assert player_plan["failureClass"] == "media_extraction_gap", player_plan
    assert player_plan["observedPipelineStage"] == "player", player_plan
    assert player_plan["action"] == "probe-targeted-repair", player_plan
    assert player_plan["sameRunSourceProfileSelected"] is True, player_plan
    assert player_plan["allowedProfiles"][0] == "player_media_extractor_v1", player_plan

    source["providers"][0]["routeData"][0]["role"] = "search"
    path.write_text(json.dumps(source), encoding="utf-8")
    load_frontiers.cache_clear()
    search_front = load_frontiers(str(path), SHA, RUN)[PROVIDER]
    search_plan = plan(search_front)
    assert search_plan["failureClass"] not in {"player_gap", "media_extraction_gap"}, search_plan

    blocked = plan(player_front, observations=[{
        "stage": "search", "status": 403, "ok": False,
        "infrastructure": False, "source_challenge": True,
    }])
    assert blocked["failureClass"] == "transport_blocked", blocked

    source["providers"][0]["routeData"][0]["role"] = "player"
    source["providers"][0]["tasks"][0]["error"] = "Cloudflare challenge"
    path.write_text(json.dumps(source), encoding="utf-8")
    load_frontiers.cache_clear()
    assert load_frontiers(str(path), SHA, RUN) == {}

    source["providers"][0]["tasks"][0]["error"] = None
    source["providers"][0]["providerId"] = "different"
    path.write_text(json.dumps(source), encoding="utf-8")
    load_frontiers.cache_clear()
    assert set(load_frontiers(str(path), SHA, RUN)) == {"different"}

print("BRAIN_SAME_RUN_SOURCE_FRONTIER_OK role=detail/player/search source_sha_scoped=true no_url_leak=true WAF_excluded=true no_content_identity_proof=true")
