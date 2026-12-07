#!/usr/bin/env python3
from __future__ import annotations

import importlib.util
import hashlib
import json
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts" / "evaluate_brain_llm_force_candidates.py"
spec = importlib.util.spec_from_file_location("force_eval", SCRIPT)
mod = importlib.util.module_from_spec(spec)
assert spec and spec.loader
spec.loader.exec_module(mod)


def result(
    *,
    status="no_streams",
    playable=0,
    returned=0,
    score=0,
    contradictions=0,
    quality_heights=None,
    effective_height=0,
    audio_languages=None,
    reachable_hosts=None,
    announced_player_candidates=0,
    announced_variant_candidates=0,
    explored_player_requests=0,
    announced_quality_heights=None,
    fanout_state="",
):
    verified = playable if contradictions <= 0 else 0
    tests = []
    if playable > 0:
        tests.append({
            "fixture": {"label": "Synthetic fixture", "tmdbId": "1"},
            "streams_playable": playable,
            "identity_verified_streams": verified,
            "identity_unverified_streams": playable - verified,
            "identity_contradiction_count": contradictions,
            "duration_identity_mismatch_count": 0,
            "returned_quality_heights": list(quality_heights or []),
            "effective_max_height": int(effective_height or 0) or None,
            "verified_max_height": int(effective_height or 0) or None,
            "audio_languages": list(audio_languages or []),
            "reachable_hosts": list(reachable_hosts or []),
            "announced_player_candidates": int(announced_player_candidates or 0),
            "announced_variant_candidates": int(announced_variant_candidates or 0),
            "explored_player_requests": int(explored_player_requests or 0),
            "announced_quality_heights": list(announced_quality_heights or []),
            "variant_fanout_state": fanout_state,
        })
    return {
        "status": status,
        "score": score,
        "evidence": {
            "streams_playable": playable,
            "streams_returned": returned,
            "identity_verified_streams": verified,
            "identity_unverified_streams": playable - verified,
            "identity_contradiction_count": contradictions,
            "duration_identity_mismatch_count": 0,
            "required_fixture_categories": [],
            "healthy_fixture_categories": [],
        },
        "tests": tests,
    }


baseline = result(status="no_streams", playable=0, returned=0, score=20)
candidate = result(status="healthy", playable=1, returned=1, score=90)
accepted, reason = mod.evaluate_pair(baseline, candidate)
assert accepted is True, reason
assert reason == "strict_playable_stream_improvement", reason

no_gain = result(status="reachable", playable=0, returned=1, score=80)
accepted, reason = mod.evaluate_pair(baseline, no_gain)
assert accepted is False
assert reason == "insufficient_playable_stream_proof", reason

contradictory = result(
    status="healthy",
    playable=1,
    returned=1,
    score=95,
    contradictions=1,
)
accepted, reason = mod.evaluate_pair(baseline, contradictory)
assert accepted is False
assert "identity" in reason.casefold() or "contradiction" in reason.casefold(), reason

coverage_baseline = result(
    status="healthy",
    playable=1,
    returned=4,
    score=90,
    quality_heights=[480],
    effective_height=480,
    reachable_hosts=["stream.example"],
)
coverage_candidate = result(
    status="healthy",
    playable=1,
    returned=8,
    score=90,
    quality_heights=[480, 720, 1080, 2160],
    effective_height=2160,
    reachable_hosts=["stream.example"],
)
accepted, reason = mod.evaluate_pair(
    coverage_baseline,
    coverage_candidate,
    "bounded-variant-enumeration-before-cap",
)
assert accepted is True, reason
assert reason.startswith("variant_coverage_improvement:"), reason
assert "playable-height" in reason, reason

accepted, reason = mod.evaluate_pair(
    coverage_baseline,
    coverage_candidate,
    "quality-stratified-variant-enumeration",
)
assert accepted is True, reason
assert "playable-height" in reason, reason

accepted, reason = mod.evaluate_pair(
    coverage_baseline,
    coverage_candidate,
    "quality-aware-global-stop",
)
assert accepted is True, reason
assert "playable-height" in reason, reason

accepted, reason = mod.evaluate_pair(
    coverage_baseline,
    coverage_candidate,
    "cross-source-round-robin-before-global-cap",
)
assert accepted is True, reason
assert "playable-height" in reason, reason

accepted, reason = mod.evaluate_pair(
    coverage_baseline,
    coverage_candidate,
    "bidirectional-source-frontier-before-global-cap",
)
assert accepted is True, reason
assert "playable-height" in reason, reason

count_only_candidate = result(
    status="healthy",
    playable=2,
    returned=8,
    score=95,
    quality_heights=[480],
    effective_height=480,
    reachable_hosts=["stream.example"],
)
accepted, reason = mod.evaluate_pair(
    coverage_baseline,
    count_only_candidate,
    "bounded-variant-enumeration-before-cap",
)
assert accepted is False
assert reason == "variant_coverage_no_verified_dimension_gain", reason

for family in (
    "quality-stratified-variant-enumeration",
    "quality-aware-global-stop",
    "cross-source-round-robin-before-global-cap",
    "bidirectional-source-frontier-before-global-cap",
):
    accepted, reason = mod.evaluate_pair(
        coverage_baseline,
        count_only_candidate,
        family,
    )
    assert accepted is False, (family, reason)
    assert reason == "variant_coverage_no_verified_dimension_gain", (family, reason)

dense_fanout_candidate = result(
    status="healthy",
    playable=1,
    returned=19,
    score=95,
    quality_heights=[480],
    effective_height=480,
    reachable_hosts=["stream.example"],
    announced_player_candidates=2,
    announced_variant_candidates=19,
    explored_player_requests=2,
    fanout_state="fanout-observed",
)
accepted, reason = mod.evaluate_pair(
    coverage_baseline,
    dense_fanout_candidate,
    "bounded-variant-enumeration-before-cap",
)
assert accepted is True, reason
assert "returned-stream-count" in reason, reason

fanout_baseline = result(
    status="healthy",
    playable=1,
    returned=1,
    quality_heights=[480],
    effective_height=480,
    reachable_hosts=["stream.example"],
    announced_player_candidates=2,
    announced_variant_candidates=19,
    explored_player_requests=2,
    announced_quality_heights=[480,720,1080],
    fanout_state="announced-not-explored",
)
fanout_summary = mod.variant_coverage_summary(fanout_baseline)
assert fanout_summary["announcedPlayerCandidates"] == 2, fanout_summary
assert fanout_summary["announcedVariantCandidates"] == 19, fanout_summary
assert fanout_summary["exploredPlayerRequests"] == 2, fanout_summary
assert fanout_summary["announcedQualityHeights"] == [480,720,1080], fanout_summary
assert fanout_summary["fanoutStates"] == ["announced-not-explored"], fanout_summary

health_source = (ROOT / "scripts" / "health_check.mjs").read_text(encoding="utf-8")
assert "returned_quality_heights: returnedQualityHeights" in health_source

failure = mod.candidate_execution_error(
    __import__("subprocess").CalledProcessError(
        1,
        ["python", "scripts/apply_brain_llm_force_mutations.py"],
    )
)
assert failure == "command_failed:apply_brain_llm_force_mutations.py:rc=1", failure
source = SCRIPT.read_text(encoding="utf-8")
assert "force_candidate_execution_error" in source
assert "One malformed/stale Force hypothesis must never cancel" in source
assert "except (subprocess.SubprocessError, ValueError, OSError) as exc:" in source
assert 'local_output_root = ROOT / "local-output"' in source
assert "local_output_root.mkdir(parents=True, exist_ok=True)" in source
assert "tempfile.mkdtemp(prefix=\"force-candidates-\", dir=local_output_root)" in source
assert "multiple concrete Force candidates require isolated hypothesis scheduling" not in source
assert "skipped_after_provider_winner" in source
assert "FIELD_BRAIN_LLM_FORCE_PORTFOLIO_WINNER" in source
assert "candidateOrdinal" in source
# Reject noncausal hypotheses before any baseline HTTP probe; errors in one
# candidate must not suppress the other independently sandboxed candidates.
assert source.index('failure_phase = "sandbox_apply"') < source.index(
    'failure_phase = "candidate_materialization"'
) < source.index('failure_phase = "baseline_health"')
assert source.index("proof = materialization_proof(") < source.index(
    "baseline_health = health_provider("
)
assert '"reason": "force_candidate_preflight_error"' in source
assert '"failurePhase": failure_phase' in source
assert 'result_summary(baseline) if baseline is not None else {}' in source
assert "eligible.sort(" in source
assert "skipped_after_provider_winner" in source

network = mod.network_summary({
    "tests": [{
        "fixture": {"label": "Fixture"},
        "network_observations": [
            {"stage": "provider_fetch", "host": "example.test", "method": "GET", "path_pattern": "/search", "status": 200, "ok": True},
            {"stage": "provider_fetch", "host": "example.test", "method": "GET", "path_pattern": "/search", "status": 200, "ok": True},
            {"stage": "detail_fetch", "host": "example.test", "method": "GET", "path_pattern": "/movie/1", "status": 200, "ok": True},
        ],
    }],
})
media = {'signature': 'mp4', 'durationSeconds': 35, 'bytesSampled': 65536,
         'readState': 'data', 'cancelState': 'complete'}
terminal = mod.network_summary({'tests': [{'fixture': {'label': 'Missing title'},
    'network_observations': [{'stage': 'media', 'host': 'cdn.test', 'status': 206,
                              'media_observation': media}]}]})
assert terminal[0]['mediaObservation'] == media
assert mod.fixture_summary({'tests': [{'fixture': {
    'label': 'Hell Mode S01E01', 'category': 'anime', 'tmdbId': '280049',
    'season': 1, 'episode': 1, 'expectedDurationMinutes': 24,
}}]})[0]['expectedDurationSeconds'] == 1440
assert 'expectedDurationSeconds' not in mod.fixture_summary({'tests': [{'fixture': {
    'label': 'Episode', 'expectedDurationMinutes': 24,
}}]})[0]
assert network == [
    {"fixture": "Fixture", "stage": "provider_fetch", "host": "example.test", "method": "GET", "path": "/search", "status": 200, "ok": True, "errorCode": "", "announcedPlayerCandidates": 0, "announcedPlayerHosts": [], "announcedQualityHeights": []},
    {"fixture": "Fixture", "stage": "detail_fetch", "host": "example.test", "method": "GET", "path": "/movie/1", "status": 200, "ok": True, "errorCode": "", "announcedPlayerCandidates": 0, "announcedPlayerHosts": [], "announcedQualityHeights": []},
], network

summary = mod.result_summary({
    "status": "no_streams",
    "score": 100,
    "evidence": {
        "provider_server_hosts": ["example.test"],
        "provider_server_http_statuses": [200],
    },
    "tests": [{
        "fixture": {"label": "Fixture"},
        "network_observations": [
            {"stage": "provider_fetch", "host": "example.test", "method": "GET", "path_pattern": "/search", "status": 200, "ok": True},
        ],
    }],
})
assert summary["providerHosts"] == ["example.test"], summary
assert summary["providerHttpStatuses"] == [200], summary
assert summary["networkTrace"][0]["path"] == "/search", summary
assert summary["providerRequests"] == 1, summary
trace = mod.network_summary({'tests': [{'network_observations': [{
    'host': 'example.test', 'response_structure': {'kind': 'json', 'fields': []},
    'provider_function_names': ['resolve'],
}]}]})
assert trace[0]['responseStructure']['kind'] == 'json', trace
assert trace[0]['providerFunctions'] == ['resolve'], trace

with tempfile.TemporaryDirectory() as directory:
    from sys import path as search_path
    search_path.insert(0, str(ROOT / 'scripts'))
    from provider_patch_blocks import render_managed_fix
    root = Path(directory)
    baseline_stage, candidate_stage = root / 'baseline', root / 'candidate'
    def stage(stage_root, source):
        stage_root.mkdir(exist_ok=True)
        raw = source.encode()
        (stage_root / 'demo.js').write_bytes(raw)
        (stage_root / 'candidates.json').write_text(json.dumps({'candidates': [{
            'canonical_id': 'demo', 'local_path': 'demo.js',
            'sha256': hashlib.sha256(raw).hexdigest(),
        }]}))
    mutation = {'scope': 'provider_bloc', 'family': 'terminal_resolution',
                'find': 'return old();', 'replace': 'return improved();'}
    row = {'mutations': [mutation]}
    stage(baseline_stage, 'function resolve(){return old();}')
    stage(candidate_stage, 'function resolve(){return old();}')
    assert not mod.materialization_proof(baseline_stage, candidate_stage, 'demo', row)['materializedMutationObserved']
    # A different digest alone cannot prove that the actual authored edit ran.
    stage(candidate_stage, 'function resolve(){return old();}\n// unrelated normalization')
    assert not mod.materialization_proof(baseline_stage, candidate_stage, 'demo', row)['materializedMutationObserved']
    spec = {'schemaVersion': 1, **{key: mutation[key] for key in ('family', 'find', 'replace')}}
    fingerprint = hashlib.sha256(json.dumps(spec, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    stage(candidate_stage, render_managed_fix('PROVIDER.DEMO.NATIVE',
          'function resolve(){return improved();}', data={'brain_applied_specs': [fingerprint]}))
    proof = mod.materialization_proof(baseline_stage, candidate_stage, 'demo', row)
    assert proof['materializedMutationObserved'] is True
    assert proof['baselineBundleSha256'] != proof['candidateBundleSha256']

summary = mod.invocation_summary({
    "tests": [{
        "fixture": {"label": "Fixture"},
        "invocation_diagnostics": [{
            "name": "object",
            "inferred_mode": "object",
            "result": "empty",
            "stream_count": 0,
            "provider_observations": 0,
        }],
    }],
})
assert summary == [{
    "fixture": "Fixture",
    "name": "object",
    "inferredMode": "object",
    "result": "empty",
    "streamCount": 0,
    "providerObservations": 0,
    "errorCode": "",
}], summary

print("Brain LLM isolated Force candidate evaluator tests passed")
