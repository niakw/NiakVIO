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
from brain_source_frontier import frontier_for, load_frontiers, consume_explicit_source_report  # noqa: E402
from brain_repair_runtime import _plan_snapshot, _planner_result_with_source_frontier  # noqa: E402
from adaptive_runtime.runtime_repair import _same_run_source_first_profile  # noqa: E402
from adaptive_runtime import brain_repair_runtime as adaptive_brain  # noqa: E402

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
        "source": {"kind": "niakvio-native-current"},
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
    good = load_frontiers(str(path), RUN)
    assert list(good) == [PROVIDER], good
    front = good[PROVIDER]
    assert front["roleCounts"] == {"detail": 1}, front
    assert front["sourceScope"] == "current-provider-js", front
    assert front["roleMediaTypes"] == {"detail": ["movie"]}, front
    assert front["identityVerified"] is False
    assert front["mediaVerified"] is False
    assert front["publicationAuthority"] is False
    assert "private" not in repr(front).lower(), front
    assert "cookie" not in repr(front).lower(), front

    deep_argv = [
        "run_adaptive_deep_repair.py", "--stage", "/sandbox",
        "--source-proof-report", str(path), "--max-rounds", "1",
    ]
    clean_env = {"GITHUB_SHA": SHA, "GITHUB_RUN_ID": RUN}
    clean, attached = consume_explicit_source_report(deep_argv, clean_env)
    assert attached == 1 and "--source-proof-report" not in clean, (clean, attached)
    assert clean_env["NUVIO_BRAIN_SOURCE_PROOF_REPORT"] == str(path.resolve())
    assert clean == [
        "run_adaptive_deep_repair.py", "--stage", "/sandbox", "--max-rounds", "1",
    ], clean
    assert consume_explicit_source_report(["deep.py"], {}) == (["deep.py"], 0)
    for bad_argv, bad_env in (
        (deep_argv, {"GITHUB_SHA": SHA, "GITHUB_RUN_ID": "99999999"}),
        (deep_argv, {"GITHUB_SHA": SHA, "GITHUB_RUN_ID": RUN,
                     "NUVIO_BRAIN_SOURCE_PROOF_REPORT": str(path) + ".other"}),
        (deep_argv + ["--source-proof-report", str(path)],
         {"GITHUB_SHA": SHA, "GITHUB_RUN_ID": RUN}),
        (["deep.py", "--source-proof-report"],
         {"GITHUB_SHA": SHA, "GITHUB_RUN_ID": RUN}),
    ):
        try:
            consume_explicit_source_report(bad_argv, bad_env)
        except ValueError:
            pass
        else:
            raise AssertionError("Deep accepted stale/conflicting/ambiguous source intent")

    with patch.dict(os.environ, {
        "NUVIO_BRAIN_SOURCE_PROOF_REPORT": str(path),
        "GITHUB_SHA": SHA, "GITHUB_RUN_ID": RUN,
    }):
        assert frontier_for(PROVIDER) == front
        assert frontier_for("another") == {}
        correct = _planner_result_with_source_frontier(
            {"status": "no_streams"}, {"canonical_id": PROVIDER, "sha256": "b" * 64}
        )
        altered = _planner_result_with_source_frontier(
            {"status": "no_streams"}, {"canonical_id": PROVIDER, "sha256": "c" * 64}
        )
        assert correct["sourceProofFrontier"] == front, correct
        assert altered["sourceProofFrontier"] == front, altered
    # Production Deep executes the ADAPTIVE transport (not the canonical
    # base call tested above). Historically this wrapper silently stripped
    # Fast's live source prior in BOTH initial and successor plans, so all 36
    # providers selected Deep-only profiles and Fast evidence never shaped
    # the actual generation. Exercise the exact wrapper and then real Node.
    with patch.dict(os.environ, {
        "NUVIO_BRAIN_SOURCE_PROOF_REPORT": str(path),
        "GITHUB_RUN_ID": RUN,
    }), tempfile.TemporaryDirectory() as stage_dir:
        registry = Path(stage_dir) / "candidates.json"
        current = {
            "key": "published:family-probe",
            "canonical_id": PROVIDER, "upstream_id": PROVIDER,
            "sha256": "c" * 64, "published_exact_bytes": True,
            "metadata": {"supportedTypes": ["movie"]},
        }
        registry.write_text(json.dumps({"candidates": [current]}), encoding="utf-8")
        evidence = {
            "key": current["key"], "status": "no_streams",
            "evidence": {"streams_playable": 0, "streams_returned": 0},
            "tests": [{
                "fixture": {"category": "movie"},
                "status": "no_streams",
                "failure_class": "content_lookup_completed_no_streams",
                "network_observations": [],
            }],
        }
        captured = []
        def capture_adaptive(_payload, items):
            captured.append(items)
            return {
                current["key"]: {
                    "providerId": PROVIDER, "action": "probe-targeted-repair",
                    "allowedProfiles": ["adaptive_runtime_recovery"],
                }
            }
        adaptive_brain._BASE.PLANS.clear()
        with patch.object(adaptive_brain, "_run_planner_batch", side_effect=capture_adaptive):
            adapter_plans = adaptive_brain.update_plans(
                registry, {"results": [evidence]}, "deep"
            )
            assert adapter_plans[current["key"]]["providerId"] == PROVIDER
            successor = adaptive_brain.replan_observation(
                current, evidence, plan_key=current["key"], mode="deep"
            )
            assert successor["providerId"] == PROVIDER
        assert len(captured) == 2, captured
        for items in captured:
            scoped = items[0]["result"]["sourceProofFrontier"]
            assert scoped == front and scoped["sameRun"] is True, items
            assert "private" not in repr(items).lower(), items
            assert "cookie" not in repr(items).lower(), items
        # The real plan must choose a Fast-origin strategy, even if Deep
        # itself observed no 2xx, and with a different current JS digest.
        actual = subprocess.run(
            ["node", "engine_v2/scripts/plan-repairs.mjs"],
            cwd=ROOT, input=json.dumps({
                "explorationChain": True, "items": captured[0],
            }), text=True, capture_output=True, timeout=30,
        )
        assert actual.returncode == 0, actual.stderr
        real = json.loads(actual.stdout)["plans"][current["key"]]
        assert real["sameRunSourceOrigin"] == "fast-current-run", real
        assert real["sameRunSourceProfileSelected"] is True, real
        assert real["allowedProfiles"][0] == "proven_route_terminal_traversal_v1", real

    # Current JS is the only repair parent. No source SHA is used by this
    # pipeline; only the execution run and provider own the HTTP prior.
    assert load_frontiers(str(path), RUN) == {PROVIDER: front}
    assert load_frontiers(str(path), "49931396803") == {}

    # Fresh HTTP observations may guide a repair of the latest current JS
    # without requiring its historical source digest to agree.
    unpinned = dict(front, sourceScope="alternate-source-prior")
    prior_plan = plan(unpinned)
    assert prior_plan["sameRunSourceProfileSelected"] is True, prior_plan
    assert prior_plan["allowedProfiles"][0] == "proven_route_terminal_traversal_v1", prior_plan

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
    player_front = load_frontiers(str(path), RUN)[PROVIDER]
    player_plan = plan(player_front)
    assert player_plan["failureClass"] == "media_extraction_gap", player_plan
    assert player_plan["observedPipelineStage"] == "player", player_plan
    assert player_plan["action"] == "probe-targeted-repair", player_plan
    assert player_plan["sameRunSourceProfileSelected"] is True, player_plan
    assert player_plan["allowedProfiles"][0] == "player_media_extractor_v1", player_plan

    source["providers"][0]["routeData"][0]["role"] = "search"
    path.write_text(json.dumps(source), encoding="utf-8")
    load_frontiers.cache_clear()
    search_front = load_frontiers(str(path), RUN)[PROVIDER]
    search_plan = plan(search_front)
    assert search_plan["failureClass"] == "search_gap", search_plan
    assert search_plan["sameRunSourceProfileSelected"] is True, search_plan
    assert search_plan["allowedProfiles"][0] == "search_contract_inference_v1", search_plan
    source_snap = _plan_snapshot(search_plan)
    assert source_snap["sameRunSourceProfileSelected"] is True
    assert _same_run_source_first_profile({"sha256": "b" * 64}, source_snap) == "search_contract_inference_v1"
    bad = dict(source_snap, parentArtifactSha256="c" * 64)
    assert _same_run_source_first_profile({"sha256": "b" * 64}, bad) == "search_contract_inference_v1"
    bad = dict(source_snap, sameRunSourceProfileSelected=False)
    assert _same_run_source_first_profile({"sha256": "b" * 64}, bad) == ""
    bad = dict(source_snap, allowedProfiles=["adaptive_runtime_recovery"])
    assert _same_run_source_first_profile({"sha256": "b" * 64}, bad) == ""
    bad = dict(source_snap, parentAuthority="sandbox-cross-wave-nonpublishable")
    assert _same_run_source_first_profile({"sha256": "b" * 64}, bad) == ""
    bad = dict(source_snap, failureClass="transport_blocked")
    assert _same_run_source_first_profile({"sha256": "b" * 64}, bad) == ""
    bad = dict(source_snap, strategyEscalated=True)
    assert _same_run_source_first_profile({"sha256": "b" * 64}, bad) == ""
    chain = dict(source_snap, failureClass="chain_terminal_gap",
                 sameRunSourceProfile="chain_terminal_extractor_v1",
                 allowedProfiles=["chain_terminal_extractor_v1"])
    assert _same_run_source_first_profile({"sha256": "b" * 64}, chain) == "chain_terminal_extractor_v1"

    # Deep observes provider HTTP 2xx on exactly the bytes being retested;
    # selection is a hypothesis, never a playable media verdict.
    live_search = plan({}, observations=[{
        "stage": "search", "status": 200, "ok": True,
        "infrastructure": False, "source_challenge": False,
    }])
    assert live_search["failureClass"] == "search_gap", live_search
    assert live_search["sameRunSourceOrigin"] == "deep-current-staged-bytes"
    assert live_search["allowedProfiles"][0] == "search_contract_inference_v1"

    live_player = plan({}, observations=[{
        "stage": "player", "status": 200, "ok": True,
        "infrastructure": False, "source_challenge": False,
    }])
    assert live_player["failureClass"] == "media_extraction_gap", live_player
    assert live_player["allowedProfiles"][0] == "player_media_extractor_v1"

    for failure, profile in (
        ("variant_coverage_gap", "player_protocol_family_replay_v1"),
        ("playback_context_gap", "player_response_continuation_v1"),
    ):
        scoped = dict(source_snap, failureClass=failure,
                      sameRunSourceProfile=profile, allowedProfiles=[profile])
        assert _same_run_source_first_profile({"sha256": "b" * 64}, scoped) == profile

    # Bad transport, WAF and infrastructure 2xx cannot authorize a
    # specialized provider-source hypothesis in the Deep-only lane.
    for untrusted in (
        {"stage": "player", "status": 403, "ok": False, "infrastructure": False},
        {"stage": "player", "status": 200, "ok": True, "infrastructure": True},
        {"stage": "player", "status": 200, "ok": True,
         "infrastructure": False, "source_challenge": True},
    ):
        rejected = plan({}, observations=[untrusted])
        assert rejected["sameRunSourceProfileSelected"] is False, rejected
        assert rejected["allowedProfiles"][0] == "adaptive_runtime_recovery", rejected

    blocked = plan(player_front, observations=[{
        "stage": "search", "status": 403, "ok": False,
        "infrastructure": False, "source_challenge": True,
    }])
    assert blocked["failureClass"] == "transport_blocked", blocked

    source["providers"][0]["routeData"][0]["role"] = "player"
    source["providers"][0]["tasks"][0]["error"] = "Cloudflare challenge"
    path.write_text(json.dumps(source), encoding="utf-8")
    load_frontiers.cache_clear()
    assert load_frontiers(str(path), RUN) == {}

    source["providers"][0]["tasks"][0]["error"] = None
    source["providers"][0]["providerId"] = "different"
    path.write_text(json.dumps(source), encoding="utf-8")
    load_frontiers.cache_clear()
    assert set(load_frontiers(str(path), RUN)) == {"different"}

print("BRAIN_SAME_RUN_SOURCE_FRONTIER_OK role=detail/player/search adaptive_transport_e2e=true fast_route_kept=true source_sha_selection=false current_js_only=true current_run_scoped=true no_url_leak=true WAF_excluded=true no_content_identity_proof=true")
