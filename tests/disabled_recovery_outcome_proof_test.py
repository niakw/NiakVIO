#!/usr/bin/env python3
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/build_disabled_recovery_outcome_proof.py"
WORKFLOW = (ROOT / ".github/workflows/brain-disabled-recovery-lab.yml").read_text(encoding="utf-8")
GATE = (ROOT / ".github/workflows/github-actions-gate.yml").read_text(encoding="utf-8")


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def run(root: Path, files: dict[str, dict], extra: list[str] | None = None) -> subprocess.CompletedProcess:
    paths = {}
    for name, value in files.items():
        path = root / f"{name}.json"
        write_json(path, value)
        paths[name] = path
    out = root / "outcome-proof.json"
    args = [sys.executable, str(SCRIPT), "--provider", "demo", "--output", str(out)]
    flags = {
        "gate": "--transport-gate",
        "disposition": "--disposition",
        "proof": "--candidate-proof",
        "health": "--health",
        "candidateHealth": "--candidate-health",
        "repair": "--repair-report",
    }
    for name, flag in flags.items():
        if name in paths:
            args += [flag, str(paths[name])]
    args += extra or []
    result = subprocess.run(args, cwd=ROOT, text=True, capture_output=True)
    if result.returncode == 0:
        return json.loads(out.read_text(encoding="utf-8"))
    return result


health = {"results": [{"status": "healthy", "evidence": {"streams_playable": 2, "identity_verified_streams": 0}}]}

with tempfile.TemporaryDirectory() as tmp:
    result = run(Path(tmp), {
        "gate": {"transportInconclusive": True, "brainRequired": False, "brainLlmCalled": False, "nextAction": "transport_inconclusive_replay"},
        "disposition": {"nextAction": "transport_inconclusive_replay", "repairRequired": False},
        "health": {"results": [{"status": "blocked", "evidence": {"streams_playable": 0}}]},
    }, ["--brain-llm-called", "false", "--run-id", "123", "--source-sha", "a" * 40])
    assert result["outcome"] == "transport_inconclusive", result
    assert result["candidateProofVerified"] is False, result
    assert result["candidateProofStatus"] == "not_applicable_transport", result
    assert result["brainLlmCalled"] is False, result
    assert result["runId"] == "123" and result["sourceSha"] == "a" * 40, result
    assert all(result[key] is False for key in (
        "proofAuthority", "executionAuthority", "mutationAuthority", "publicationAuthority", "productionExecutionAllowed"
    )), result

with tempfile.TemporaryDirectory() as tmp:
    result = run(Path(tmp), {
        "disposition": {"nextAction": "identity_inconclusive_replay", "repairRequired": False, "brainGuidanceRows": 1},
        "health": health,
        "repair": {"accepted_repairs": 0, "rounds": []},
    }, ["--brain-llm-called", "true"])
    assert result["outcome"] == "brain_observed_no_accepted_repair", result
    assert result["brainLlmCalled"] is True, result
    assert result["acceptedRepairs"] == 0, result
    assert result["candidateProofVerified"] is False, result
    assert result["candidateProofStatus"] == "not_verified", result
    assert "candidate_proof_not_present" in result["reasons"], result

with tempfile.TemporaryDirectory() as tmp:
    result = run(Path(tmp), {
        "disposition": {"nextAction": "bounded_learning_repair", "repairRequired": True, "brainGuidanceRows": 2},
        "proof": {
            "proofVerified": True, "status": "candidate_proof_verified", "reasons": [],
            "candidateSha256": "b" * 64, "disabledBaselineSha256": "c" * 64,
        },
        "health": health,
        "repair": {"accepted_repairs": 1, "rounds": []},
    }, ["--brain-llm-called", "true"])
    assert result["outcome"] == "repaired_candidate_proof_verified", result
    assert result["candidateProofVerified"] is True, result
    assert result["acceptedRepairs"] == 1, result
    assert result["reasons"] == [], result

with tempfile.TemporaryDirectory() as tmp:
    result = run(Path(tmp), {
        "disposition": {"nextAction": "bounded_learning_repair", "repairRequired": True, "brainGuidanceRows": 1},
        "health": {"results": [{"status": "healthy", "sha256": "a" * 64, "evidence": {"streams_playable": 2, "identity_verified_streams": 0}}]},
        "candidateHealth": {"results": [{"status": "degraded", "sha256": "b" * 64, "evidence": {"streams_playable": 0, "identity_verified_streams": 0, "failure_classes": ["content_lookup_completed_no_streams"]}}]},
        "repair": {"accepted_repairs": 0, "rounds": []},
    }, ["--brain-llm-called", "true"])
    assert result["outcome"] == "brain_observed_no_accepted_repair", result
    assert result["healthStatus"] == "healthy" and result["streamsPlayable"] == 2, result
    assert result["candidateHealthObserved"] is True, result
    assert result["candidateHealthStatus"] == "degraded", result
    assert result["candidateStreamsPlayable"] == 0, result
    assert result["candidateIdentityVerifiedStreams"] == 0, result
    assert result["candidateSha256"] == "b" * 64, result
    assert result["candidateProofVerified"] is False, result
    assert result["candidateHealthFailures"] == ["content_lookup_completed_no_streams"], result
    assert "candidate_health_degraded" in result["reasons"], result
    assert "candidate_zero_playable_streams" in result["reasons"], result

with tempfile.TemporaryDirectory() as tmp:
    result = run(Path(tmp), {
        "disposition": {"nextAction": "observation_only_historical_asset", "repairRequired": False, "brainGuidanceRows": 0, "brainLlmCalled": False, "repairSkipped": True},
        "health": {"results": [{"status": "unavailable", "evidence": {"streams_playable": 0}}]},
    }, ["--brain-llm-called", "false"])
    assert result["outcome"] == "observation_only_historical_asset", result
    assert result["observationOnly"] is True, result
    assert result["candidateProofStatus"] == "not_applicable_observation_only", result
    assert result["reasons"] == [], result
    assert result["brainLlmCalled"] is False, result

with tempfile.TemporaryDirectory() as tmp:
    result = run(Path(tmp), {
        "disposition": {"nextAction": "bounded_learning_repair", "proofAuthority": True},
    })
    assert isinstance(result, subprocess.CompletedProcess) and result.returncode != 0, result
    assert "unsafe authority flag" in result.stderr, result.stderr

health_step = "name: Observe clean reconstructed candidate bytes before classification"
classifier_marker = "name: Synthesize disabled-provider guidance through Brain LLM"
learning_marker = "name: Run bounded Brain Learning recovery"
proof_marker = "name: Verify repaired candidate proof on exact candidate bytes"
outcome_marker = "name: Write uniform disabled recovery outcome proof"
restore_marker = "name: Restore residential exit for provider recovery replay"
for marker in (restore_marker, health_step, classifier_marker, learning_marker, proof_marker, outcome_marker):
    assert marker in WORKFLOW, marker
assert WORKFLOW.index(restore_marker) < WORKFLOW.index(health_step) < WORKFLOW.index(classifier_marker)
assert WORKFLOW.index(proof_marker) < WORKFLOW.index(outcome_marker)
health_block = WORKFLOW.split(health_step, 1)[1].split("      - name:", 1)[0]
assert "id: candidate_health" in health_block
assert "staging-disabled-recovery-reconstruction" in health_block
assert "NUVIO_HEALTH_OUTPUT: brain-disabled-recovery/reconstruction-health" in health_block
assert "brain-disabled-recovery/reconstruction-health/health-results.json" in health_block
assert "steps.transport_gate.outputs.transport_inconclusive != 'true'" in health_block
assert "continue-on-error: true" in health_block
classifier_block = WORKFLOW.split(classifier_marker, 1)[1].split("      - name:", 1)[0]
assert "CANDIDATE_HEALTH_PATH: ${{ steps.candidate_health.outputs.path || 'brain-disabled-recovery/health/health-results.json' }}" in classifier_block
assert '--health "$CANDIDATE_HEALTH_PATH"' in classifier_block
learning_block = WORKFLOW.split(learning_marker, 1)[1].split("      - name:", 1)[0]
assert "CANDIDATE_HEALTH_PATH: ${{ steps.candidate_health.outputs.path || 'brain-disabled-recovery/health/health-results.json' }}" in learning_block
assert '--health "$CANDIDATE_HEALTH_PATH"' in learning_block
outcome_block = WORKFLOW.split(outcome_marker, 1)[1].split("      - name:", 1)[0]
assert "scripts/build_disabled_recovery_outcome_proof.py" in outcome_block
assert "add_optional --candidate-health brain-disabled-recovery/reconstruction-health/health-results.json" in outcome_block
assert "brain-disabled-recovery/outcome-proof.json" in outcome_block
assert "steps.observe_disabled_bytes.outcome == 'success'" in outcome_block
upload_block = WORKFLOW.split("uses: actions/upload-artifact", 1)[1].split("      - name:", 1)[0]
for artifact_path in (
    "brain-disabled-recovery/reconstruction-health/health-results.json",
    "brain-disabled-recovery/reconstruction-health/observation-complete.txt",
    "brain-disabled-recovery/outcome-proof.json",
):
    assert artifact_path in upload_block, artifact_path
for test_name in (
    "disabled_recovery_queue_audit_test.py",
    "disabled_recovery_artifact_ingest_test.py",
    "disabled_recovery_outcome_proof_test.py",
):
    assert f"python3 tests/{test_name}" in GATE, test_name
print("Disabled recovery outcome proof tests passed")
