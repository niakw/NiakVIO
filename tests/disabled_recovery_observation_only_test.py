#!/usr/bin/env python3
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/write_disabled_recovery_observation_only_disposition.py"
WORKFLOW = (ROOT / ".github/workflows/brain-disabled-recovery-lab.yml").read_text(encoding="utf-8")
sys.path.insert(0, str(ROOT / "scripts"))

import write_disabled_recovery_observation_only_disposition as observation_only


def health_for(status: str, failures: list[str] | None = None) -> dict:
    return {
        "schema_version": 70,
        "results": [{
            "key": "disabled-recovery:demo",
            "canonical_id": "demo",
            "upstream_id": "demo",
            "sha256": "a" * 64,
            "status": status,
            "candidate_profile": {"required_fixture_categories": ["movie", "tv"]},
            "evidence": {"failure_classes": failures or []},
            "tests": [],
            "publicationAuthority": False,
        }],
    }


def run_cli(root: Path, payload: dict, *extra: str) -> tuple[subprocess.CompletedProcess, Path]:
    health = root / "health.json"
    output = root / "disposition.json"
    health.write_text(json.dumps(payload), encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable, str(SCRIPT),
            "--provider", "demo",
            "--health", str(health),
            "--output", str(output),
            *extra,
        ],
        cwd=ROOT, text=True, capture_output=True,
    )
    return result, output


def expected_common(disposition: dict) -> None:
    assert disposition["schemaVersion"] == 2
    assert disposition["provider"] == "demo"
    assert disposition["brainGuidanceRows"] == 0
    assert disposition["brainAbstained"] is True
    assert disposition["declaredLanes"] == ["movie", "tv"]
    assert disposition["transportInconclusive"] is False
    assert disposition["baselineCandidateMismatch"] is False
    assert disposition["learningCandidateSha256"] == ""
    assert disposition["guidanceSuppressedByTransport"] is False
    assert disposition["guidanceSuppressedByPayloadConflict"] is False
    assert disposition["guidanceSuppressedByBaselineMismatch"] is False
    assert disposition["repairRequired"] is False
    assert disposition["nextAction"] == "observation_only_historical_asset"
    assert disposition["deterministicTransportLane"] is False
    assert disposition["brainLlmCalled"] is False
    assert disposition["repairSkipped"] is True
    assert disposition["publicationAuthority"] is False
    assert disposition["directMutationAuthority"] is False
    assert disposition["observedHealthSha256"] == "a" * 64


with tempfile.TemporaryDirectory() as tmp:
    result, output = run_cli(Path(tmp), health_for("healthy"), "--residential-active")
    assert result.returncode == 0, result.stderr
    assert "FIELD_DISABLED_RECOVERY_OBSERVATION_ONLY" in result.stdout, result.stdout
    assert "action=observation_only_historical_asset" in result.stdout, result.stdout
    disposition = json.loads(output.read_text(encoding="utf-8"))
    expected_common(disposition)
    assert disposition["aggregateHealthHealthy"] is True
    assert disposition["currentDisabledHealthHealthy"] is False
    assert disposition["identityVerifiedLanes"] == []
    assert disposition["missingIdentityVerifiedLanes"] == ["movie", "tv"]
    assert disposition["observedStatuses"] == ["healthy"]
    assert disposition["residentialTransportActive"] is True
    assert disposition["crossFixtureDuplicateDuration"] is False

with tempfile.TemporaryDirectory() as tmp:
    result, output = run_cli(Path(tmp), health_for("no_streams", ["content_lookup_completed_no_streams"]))
    assert result.returncode == 0, result.stderr
    disposition = json.loads(output.read_text(encoding="utf-8"))
    expected_common(disposition)
    assert disposition["aggregateHealthHealthy"] is False
    assert disposition["currentDisabledHealthHealthy"] is False
    assert disposition["observedStatuses"] == ["no_streams"]
    assert disposition["residentialTransportActive"] is False

# Missing identity lanes: one lane verified, the other remains unverified.
with tempfile.TemporaryDirectory() as tmp:
    payload = health_for("healthy")
    payload["results"][0]["tests"] = [{
        "fixture": {"tmdbId": "27205", "category": "movie", "label": "Inception"},
        "host_results": [{
            "host": "a.example",
            "playback_verified": True,
            "payload_verified": True,
            "content_identity_status": "match",
            "duration_identity_mismatch": False,
        }],
    }]
    result, output = run_cli(Path(tmp), payload)
    assert result.returncode == 0, result.stderr
    disposition = json.loads(output.read_text(encoding="utf-8"))
    expected_common(disposition)
    assert disposition["identityVerifiedLanes"] == ["movie"]
    assert disposition["missingIdentityVerifiedLanes"] == ["tv"]
    assert disposition["currentDisabledHealthHealthy"] is False

# Transport-inconclusive statuses stay on the transport gate and are refused.
for status, failures in (
    ("blocked", ["provider_http_blocked"]),
    ("unavailable", []),
    ("provider_unreachable", []),
):
    with tempfile.TemporaryDirectory() as tmp:
        payload = health_for("healthy", failures) if status == "blocked" else health_for(status)
        result, output = run_cli(Path(tmp), payload)
        assert result.returncode != 0, (status, result.stdout)
        assert "requires the transport gate" in result.stderr, result.stderr
        assert not output.exists(), status

# Unsafe authority flags nested in health are refused before writing.
with tempfile.TemporaryDirectory() as tmp:
    payload = health_for("healthy")
    payload["results"][0]["nested"] = {"publicationAuthority": True}
    result, output = run_cli(Path(tmp), payload)
    assert result.returncode != 0, result.stdout
    assert "unsafe authority flag publicationAuthority=true" in result.stderr, result.stderr
    assert not output.exists()

with tempfile.TemporaryDirectory() as tmp:
    payload = health_for("healthy")
    payload["proofAuthority"] = True
    result, output = run_cli(Path(tmp), payload)
    assert result.returncode != 0, result.stdout
    assert "unsafe authority flag proofAuthority=true" in result.stderr, result.stderr
    assert not output.exists()

# Missing provider row is refused.
with tempfile.TemporaryDirectory() as tmp:
    payload = copy.deepcopy(health_for("healthy"))
    payload["results"][0]["canonical_id"] = "other"
    payload["results"][0]["upstream_id"] = "other"
    payload["results"][0]["key"] = "disabled-recovery:other"
    result, output = run_cli(Path(tmp), payload)
    assert result.returncode != 0, result.stdout
    assert "health row missing" in result.stderr, result.stderr
    assert not output.exists()

# Workflow contract: input, target output, observation-only step, gating.
assert "      observation_only:" in WORKFLOW
input_block = WORKFLOW.split("      observation_only:", 1)[1].split("\n  push:", 1)[0]
assert "default: false" in input_block, input_block
assert "type: boolean" in input_block, input_block
assert "INPUT_OBSERVATION_ONLY: ${{ inputs.observation_only }}" in WORKFLOW
assert 'print("observation_only="' in WORKFLOW
assert "observationOnly" in WORKFLOW
assert "observation_only=" in WORKFLOW

gate_marker = "      - name: Classify deterministic transport lane before Brain"
obs_marker = "      - name: Write historical observation-only disposition"
recon_marker = "      - name: Build clean Brain reconstruction stage"
assert gate_marker in WORKFLOW and obs_marker in WORKFLOW and recon_marker in WORKFLOW
assert WORKFLOW.index(gate_marker) < WORKFLOW.index(obs_marker) < WORKFLOW.index(recon_marker)
gate_block = WORKFLOW.split(gate_marker, 1)[1].split("      - name:", 1)[0]
assert "observation_only" not in gate_block
obs_block = WORKFLOW.split(obs_marker, 1)[1].split("      - name:", 1)[0]
assert "steps.transport_gate.outputs.transport_inconclusive != 'true'" in obs_block
assert "steps.target.outputs.observation_only == 'true'" in obs_block
assert "steps.target.outputs.observation_only != 'true'" not in obs_block
assert "scripts/write_disabled_recovery_observation_only_disposition.py" in obs_block
assert "--health brain-disabled-recovery/health/health-results.json" in obs_block
assert "--output brain-disabled-recovery/brain-llm/recovery-disposition.json" in obs_block
assert "--residential-active" in obs_block
outcome_marker = "      - name: Write uniform disabled recovery outcome proof"
assert outcome_marker in WORKFLOW
assert WORKFLOW.index(obs_marker) < WORKFLOW.index(outcome_marker)
outcome_block = WORKFLOW.split(outcome_marker, 1)[1].split("      - name:", 1)[0]
assert "recovery-disposition.json" in outcome_block
assert "steps.observe_disabled_bytes.outcome == 'success'" in outcome_block
assert "--brain-llm-called false" in outcome_block

brain_steps = (
    "Build clean Brain reconstruction stage",
    "Resolve validated source-pinned Brain LLM revision",
    "Checkout pinned Brain LLM synthesis authority",
    "Install pinned Brain LLM package",
    "Build bounded Brain LLM public memory",
    "Download and verify official llama.cpp runtime",
    "Start bounded Brain LLM advisor",
    "Restore residential exit for provider recovery replay",
    "Observe clean reconstructed candidate bytes before classification",
    "Build disabled recovery live evidence",
    "Prepare disabled recovery Brain census view",
    "Synthesize disabled-provider guidance through Brain LLM",
    "Run bounded Brain Learning recovery",
    "Verify repaired candidate proof on exact candidate bytes",
)
for name in brain_steps:
    marker = f"      - name: {name}"
    if marker not in WORKFLOW:
        alternate = f"        name: {name}"
        assert alternate in WORKFLOW, name
        marker = alternate
    block = WORKFLOW.split(marker, 1)[1].split("      - name:", 1)[0]
    assert "steps.target.outputs.observation_only != 'true'" in block, name
    assert "steps.transport_gate.outputs.transport_inconclusive != 'true'" in block, name

upload_block = WORKFLOW.split("uses: actions/upload-artifact", 1)[1].split("      - name:", 1)[0]
assert "brain-disabled-recovery/brain-llm/" in upload_block
assert "brain-disabled-recovery/outcome-proof.json" in upload_block

print("Disabled recovery observation-only lane tests passed")
