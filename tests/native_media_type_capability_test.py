#!/usr/bin/env python3
from __future__ import annotations

import base64
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def b64(value: str) -> str:
    return base64.urlsafe_b64encode(value.encode()).decode().rstrip("=")


def player(provider: str, route: str, mode: str, state: str, *, status: int = 0, stage: str = "none") -> str:
    return (
        f"FIELD_NATIVE_PLAYER client=tv fixture=jujutsu-kaisen-s01e01 provider64={b64(provider)} "
        f"request_type={route} route_mode={mode} index=0 state={state} engine=media3 video_width=1920 video_height=1080 "
        f"http_status={status} failure_stage={stage} duration_seconds={1440 if state == 'ready' else 0} "
        f"host64={b64('media.example')} error_class64={b64('PlaybackException' if state == 'error' else '')} "
        f"error_code64={b64('ERROR_CODE_IO_BAD_HTTP_STATUS' if state == 'error' else '')} "
        f"exception_chain64={b64('InvalidResponseCodeException' if state == 'error' else '')} "
        f"response_header_names64={b64('content-type')} load_bytes=0 load_duration_ms=0 media_data_type=-1 track_type=-1"
    )


def evidence_lines(*, probe_state: str) -> list[str]:
    provider = "anime-sama"  # semantic anime; transport aliases may already be materialized by an earlier fixed-point test
    phases = [
        "ui-launched",
        "repository-load",
        "repository-http-request",
        "repository-http-response",
        "repository-loaded",
        "provider-load-state",
        "corpus-begin",
        "provider-loading",
        "provider-result",
        "player-start",
        "player-result",
        "corpus-end",
    ]
    lines = ["FIELD_NATIVE_EVIDENCE_INSTRUMENTED client=tv"]
    lines.extend(
        f"FIELD_NATIVE_FRONTEND_CAPTURE client=tv phase={phase} screenshot=x.png bytes=100"
        for phase in phases
    )
    lines.extend([
        "FIELD_NATIVE_REPOSITORY_LOAD_BEGIN client=tv fixture=jujutsu-kaisen-s01e01 manifest_host=raw.githubusercontent.com expected=1",
        "FIELD_NATIVE_REPOSITORY_HTTP_REQUEST client=tv kind=manifest method=GET endpoint=https://raw.githubusercontent.com/niakw/NiakVIO/sha/manifest.json request_header_names=accept",
        "FIELD_NATIVE_REPOSITORY_HTTP_RESPONSE client=tv kind=manifest method=GET endpoint=https://raw.githubusercontent.com/niakw/NiakVIO/sha/manifest.json status=200 duration_ms=20 response_header_names=content-type source=network",
        "FIELD_NATIVE_REPOSITORY_LOAD_RESULT client=tv fixture=jujutsu-kaisen-s01e01 expected=1 loaded=1",
        f"FIELD_NATIVE_PROVIDER_LOAD_RESULT client=tv fixture=jujutsu-kaisen-s01e01 provider64={b64(provider)} manifest_enabled=true runtime_enabled=true supported_types64={b64('anime,movie')} metadata_match=true",
        "FIELD_NATIVE_CORPUS_BEGIN client=tv fixture=jujutsu-kaisen-s01e01 providers=1",
        f"FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=jujutsu-kaisen-s01e01 provider64={b64(provider)} enabled=true request_type=anime route_mode=declared",
        f"FIELD_NATIVE_RESULT client=tv fixture=jujutsu-kaisen-s01e01 provider64={b64(provider)} request_type=anime route_mode=declared enabled=true duration_ms=10 count=1",
        f"FIELD_NATIVE_ROW client=tv fixture=jujutsu-kaisen-s01e01 provider64={b64(provider)} request_type=anime route_mode=declared index=0 title64={b64('Jujutsu Kaisen')} name64={b64('Episode 1')} quality64={b64('1080p')} language64={b64('ja')} type64={b64('hls')} host64={b64('media.example')} media_hint64={b64('Jujutsu Kaisen Episode 1')}",
        f"FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=jujutsu-kaisen-s01e01 provider64={b64(provider)} request_type=anime route_mode=declared index=0",
        player(provider, "anime", "declared", "ready"),
        f"FIELD_NATIVE_PROVIDER_BEGIN client=tv fixture=jujutsu-kaisen-s01e01 provider64={b64(provider)} enabled=true request_type=tv route_mode=capability_probe",
        f"FIELD_NATIVE_RESULT client=tv fixture=jujutsu-kaisen-s01e01 provider64={b64(provider)} request_type=tv route_mode=capability_probe enabled=true duration_ms=10 count=1",
        f"FIELD_NATIVE_ROW client=tv fixture=jujutsu-kaisen-s01e01 provider64={b64(provider)} request_type=tv route_mode=capability_probe index=0 title64={b64('Jujutsu Kaisen')} name64={b64('Episode 1')} quality64={b64('1080p')} language64={b64('ja')} type64={b64('hls')} host64={b64('media.example')} media_hint64={b64('Jujutsu Kaisen Episode 1')}",
        f"FIELD_NATIVE_PLAYER_BEGIN client=tv fixture=jujutsu-kaisen-s01e01 provider64={b64(provider)} request_type=tv route_mode=capability_probe index=0",
        player(provider, "tv", "capability_probe", probe_state, status=403 if probe_state == "error" else 0, stage="http_access" if probe_state == "error" else "none"),
        "FIELD_NATIVE_CORPUS_END client=tv fixture=jujutsu-kaisen-s01e01 errors=0",
    ])
    return lines


def run(*args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=ROOT, text=True, capture_output=True)


with tempfile.TemporaryDirectory() as tmp_raw:
    tmp = Path(tmp_raw)

    healthy_log = tmp / "healthy.log"
    healthy_log.write_text("\n".join(evidence_lines(probe_state="ready")) + "\n", encoding="utf-8")

    gate = run("node", "scripts/gate_native_reader_result.cjs", str(healthy_log))
    assert gate.returncode == 0, gate.stdout + gate.stderr
    assert "capability_probe_healthy=1" in gate.stdout

    cap_out = tmp / "capability.json"
    cap = run(
        "node", "scripts/analyze_native_media_type_capabilities.cjs",
        "jujutsu-kaisen-s01e01", "--output", str(cap_out), str(healthy_log),
    )
    assert cap.returncode == 0, cap.stdout + cap.stderr
    data = json.loads(cap_out.read_text(encoding="utf-8"))
    assert data["evidenceComplete"] is True
    if data["proposals"]:
        assert data["provenCapabilities"] == 1, data
        proposal = data["proposals"][0]
        assert proposal["provider"] == "anime-sama", proposal
        assert proposal["kind"] == "transport_alias", proposal
        assert proposal["semanticType"] == "anime", proposal
        assert proposal["addTransportType"] == "tv", proposal
        assert "addSemanticType" not in proposal, proposal
        assert proposal["requiresCrossDeviceConfirmation"] is True
    else:
        assert data["provenCapabilities"] == 0, data
        assert "probe_contract_already_declared" in data["outcomes"][0]["reasons"], data

    helper = run(
        "node", "-e",
        (
            "const {buildCapabilityProposal:f}=require('./scripts/analyze_native_media_type_capabilities.cjs');"
            "console.log(JSON.stringify(["
            "f({provider:'p',semanticType:'anime',requestType:'tv',semanticAlready:true,transportAlready:false,client:'tv',fixture:'a',streamCount:1}),"
            "f({provider:'p',semanticType:'anime',requestType:'movie',semanticAlready:true,transportAlready:false,client:'tv',fixture:'a',streamCount:1}),"
            "f({provider:'p',semanticType:'anime',requestType:'tv',semanticAlready:false,transportAlready:false,client:'tv',fixture:'a',streamCount:1}),"
            "f({provider:'p',semanticType:'anime',requestType:'tv',semanticAlready:true,transportAlready:true,client:'tv',fixture:'a',streamCount:1})"
            "]));"
        ),
    )
    assert helper.returncode == 0, helper.stdout + helper.stderr
    helper_rows = json.loads(helper.stdout)
    assert helper_rows[0]["kind"] == "transport_alias"
    assert helper_rows[0]["semanticType"] == "anime"
    assert helper_rows[0]["addTransportType"] == "tv"
    assert "addSemanticType" not in helper_rows[0]
    assert helper_rows[1]["kind"] == "transport_alias"
    assert helper_rows[1]["addTransportType"] == "movie"
    assert helper_rows[2]["kind"] == "semantic_capability"
    assert helper_rows[2]["addSemanticType"] == "anime"
    assert helper_rows[3] is None

    brain_cap_out = tmp / "brain-capability.json"
    brain_cap = run(
        "node", "engine_v2/scripts/diagnose-native-media-capabilities.mjs",
        "--output", str(brain_cap_out), str(healthy_log),
    )
    assert brain_cap.returncode == 0, brain_cap.stdout + brain_cap.stderr
    brain_cap_data = json.loads(brain_cap_out.read_text(encoding="utf-8"))
    if brain_cap_data["proposals"]:
        assert len(brain_cap_data["proposals"]) == 1
        assert brain_cap_data["proposals"][0]["kind"] == "transport_alias"
        assert brain_cap_data["proposals"][0]["semanticType"] == "anime"
        assert brain_cap_data["proposals"][0]["addTransportType"] == "tv"
    else:
        assert data["proposals"] == []
    assert brain_cap_data["policy"]["productionManifestMutationAllowed"] is False

    failed_log = tmp / "failed.log"
    failed_log.write_text("\n".join(evidence_lines(probe_state="error")) + "\n", encoding="utf-8")

    # The undeclared tv probe fails, but the provider's declared anime contract is healthy.
    # Strict reader validation must therefore stay green.
    failed_gate = run("node", "scripts/gate_native_reader_result.cjs", str(failed_log))
    assert failed_gate.returncode == 0, failed_gate.stdout + failed_gate.stderr
    assert "failures=0" in failed_gate.stdout
    assert "capability_probe_failures=1" in failed_gate.stdout
    assert "FIELD_NATIVE_CAPABILITY_PROBE_REJECTED" in failed_gate.stdout

    failed_cap_out = tmp / "failed-capability.json"
    failed_cap = run(
        "node", "scripts/analyze_native_media_type_capabilities.cjs",
        "jujutsu-kaisen-s01e01", "--output", str(failed_cap_out), str(failed_log),
    )
    assert failed_cap.returncode == 0, failed_cap.stdout + failed_cap.stderr
    failed_data = json.loads(failed_cap_out.read_text(encoding="utf-8"))
    assert failed_data["provenCapabilities"] == 0
    assert failed_data["proposals"] == []
    assert any("reader_failure" in reason for reason in failed_data["outcomes"][0]["reasons"])

    # Repair Brain sees the probe failure as discovery evidence only: no provider repair.
    repair_out = tmp / "repair-brain.json"
    repair = run(
        "node", "engine_v2/scripts/diagnose-native-reader.mjs",
        "--output", str(repair_out), str(failed_log),
    )
    assert repair.returncode == 0, repair.stdout + repair.stderr
    repair_data = json.loads(repair_out.read_text(encoding="utf-8"))
    assert repair_data["readerFailures"] == 0, repair_data
    assert repair_data["capabilityProbeFailures"] == 1, repair_data
    assert repair_data["plans"] == [], repair_data

print("native media type capability tests passed")
