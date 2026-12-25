#!/usr/bin/env python3
from __future__ import annotations

import copy
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/classify_disabled_recovery_transport.py"
WORKFLOW = (ROOT / ".github/workflows/brain-disabled-recovery-lab.yml").read_text(encoding="utf-8")
SHA = "a" * 64


def health_for(status: str, failures: list[str] | None = None) -> dict:
    return {
        "results": [{
            "canonical_id": "demo",
            "upstream_id": "demo",
            "key": "disabled-recovery:demo",
            "sha256": SHA,
            "status": status,
            "ci_classification": "conclusive_success" if status == "healthy" else "inconclusive",
            "candidate_profile": {"required_fixture_categories": ["movie", "tv"]},
            "evidence": {
                "provider_server_accessible": True,
                "failure_classes": failures or [],
            },
            "tests": [],
        }]
    }


def run_gate(root: Path, payload: dict) -> tuple[dict, dict | None, str]:
    health = root / "health.json"
    output = root / "gate.json"
    disposition = root / "disposition.json"
    github_output = root / "github-output.txt"
    health.write_text(json.dumps(payload), encoding="utf-8")
    result = subprocess.run(
        [
            sys.executable, str(SCRIPT),
            "--health", str(health),
            "--provider", "demo",
            "--output", str(output),
            "--disposition-output", str(disposition),
            "--github-output", str(github_output),
        ],
        cwd=ROOT, text=True, capture_output=True, check=True,
    )
    assert "FIELD_DISABLED_RECOVERY_TRANSPORT_GATE" in result.stdout, result.stdout
    return (
        json.loads(output.read_text(encoding="utf-8")),
        json.loads(disposition.read_text(encoding="utf-8")) if disposition.exists() else None,
        github_output.read_text(encoding="utf-8"),
    )


for status in ("blocked", "unavailable", "provider_unreachable", "provider-unreachable"):
    with tempfile.TemporaryDirectory() as tmp:
        gate, disposition, gh_out = run_gate(Path(tmp), health_for(status))
        assert gate["transportInconclusive"] is True, gate
        assert gate["brainRequired"] is False, gate
        assert gate["brainLlmCalled"] is False, gate
        assert gate["repairAllowed"] is False, gate
        assert gate["repairSkipped"] is True, gate
        assert gate["nextAction"] == "transport_inconclusive_replay", gate
        assert gate["deterministicTransportLane"] is True, gate
        assert gate["providerMutationAttempted"] is False, gate
        assert gate["publicationAuthority"] is False, gate
        assert disposition is not None, gate
        assert disposition["nextAction"] == "transport_inconclusive_replay", disposition
        assert disposition["brainGuidanceRows"] == 0, disposition
        assert disposition["brainAbstained"] is True, disposition
        assert disposition["repairRequired"] is False, disposition
        assert disposition["currentDisabledHealthHealthy"] is False, disposition
        assert disposition["deterministicTransportLane"] is True, disposition
        assert disposition["brainLlmCalled"] is False, disposition
        assert disposition["repairSkipped"] is True, disposition
        assert disposition["publicationAuthority"] is False, disposition
        assert disposition["directMutationAuthority"] is False, disposition
        assert "transport_inconclusive=true" in gh_out, gh_out
        assert "brain_required=false" in gh_out, gh_out

for failure in ("provider_http_blocked", "provider_http_unavailable", "no_provider_request_observed"):
    with tempfile.TemporaryDirectory() as tmp:
        gate, disposition, _ = run_gate(Path(tmp), health_for("healthy", [failure]))
        assert gate["transportInconclusive"] is True, (failure, gate)
        assert disposition is not None and disposition["nextAction"] == "transport_inconclusive_replay"

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    gate, disposition, gh_out = run_gate(root, health_for("healthy"))
    assert gate["transportInconclusive"] is False, gate
    assert gate["brainRequired"] is True, gate
    assert gate["repairSkipped"] is False, gate
    assert gate["nextAction"] == "brain_recovery_required", gate
    assert disposition is None, disposition
    assert "transport_inconclusive=false" in gh_out, gh_out
    assert "brain_required=true" in gh_out, gh_out

gate_marker = "      - name: Classify deterministic transport lane before Brain"
assert gate_marker in WORKFLOW
assert WORKFLOW.index("Observe disabled bytes without production authority") < WORKFLOW.index(gate_marker)
assert WORKFLOW.index(gate_marker) < WORKFLOW.index("Build clean Brain reconstruction stage")
assert "scripts/classify_disabled_recovery_transport.py" in WORKFLOW
assert "--disposition-output brain-disabled-recovery/brain-llm/recovery-disposition.json" in WORKFLOW
assert "brain-disabled-recovery/transport-gate.json" in WORKFLOW
assert 'summary["transportGate"]' in WORKFLOW


def step_block(name: str) -> str:
    marker = f"      - name: {name}"
    if marker not in WORKFLOW:
        alternate = f"        name: {name}"
        assert alternate in WORKFLOW, name
        marker = alternate
    after = WORKFLOW.split(marker, 1)[1]
    return after.split("      - ", 1)[0]


for step_name in (
    "Build clean Brain reconstruction stage",
    "Resolve validated source-pinned Brain LLM revision",
    "Checkout pinned Brain LLM synthesis authority",
    "Install pinned Brain LLM package",
    "Build bounded Brain LLM public memory",
    "Download and verify official llama.cpp runtime",
    "Start bounded Brain LLM advisor",
    "Restore residential exit for provider recovery replay",
    "Build disabled recovery live evidence",
    "Prepare disabled recovery Brain census view",
    "Synthesize disabled-provider guidance through Brain LLM",
):
    block = step_block(step_name)
    assert "steps.transport_gate.outputs.transport_inconclusive != 'true'" in block, step_name

learning_block = step_block("Run bounded Brain Learning recovery")
assert "steps.transport_gate.outputs.transport_inconclusive != 'true'" in learning_block
proof_block = step_block("Verify repaired candidate proof on exact candidate bytes")
assert "steps.transport_gate.outputs.transport_inconclusive != 'true'" in proof_block

print("Disabled recovery deterministic transport lane passed")
