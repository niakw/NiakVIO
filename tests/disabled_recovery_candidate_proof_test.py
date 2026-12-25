#!/usr/bin/env python3
from __future__ import annotations

import copy
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/verify_disabled_recovery_candidate_proof.py"
WORKFLOW = (ROOT / ".github/workflows/brain-disabled-recovery-lab.yml").read_text(encoding="utf-8")


def write_json(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def health_row(candidate_sha: str) -> dict:
    return {
        "key": "disabled-recovery:demo",
        "canonical_id": "demo",
        "upstream_id": "demo",
        "sha256": candidate_sha,
        "status": "healthy",
        "ci_classification": "conclusive_success",
        "candidate_profile": {"required_fixture_categories": ["movie", "tv"]},
        "evidence": {
            "streams_playable": 2,
            "payload_verified_streams": 2,
            "identity_verified_streams": 2,
            "healthy_fixture_categories": ["movie", "tv"],
            "identity_contradiction_count": 0,
            "duration_identity_mismatch_count": 0,
            "playable_identity_contradiction_count": 0,
            "playable_duration_identity_mismatch_count": 0,
            "streams_rejected_identity": 0,
            "streams_rejected_duration": 0,
            "provider_server_accessible": True,
            "provider_server_successful_response": True,
        },
        "tests": [
            {
                "fixture": {"category": "movie", "tmdbId": "27205", "label": "Inception"},
                "host_results": [{
                    "host": "a.example",
                    "playback_verified": True,
                    "payload_verified": True,
                    "content_identity_status": "match",
                    "media_duration_seconds": 1800.0,
                    "duration_identity_mismatch": False,
                    "short_vod_preview": False,
                }],
            },
            {
                "fixture": {"category": "tv", "tmdbId": "1396", "label": "Breaking Bad S01E01"},
                "host_results": [{
                    "host": "b.example",
                    "playback_verified": True,
                    "payload_verified": True,
                    "content_identity_status": "match",
                    "media_duration_seconds": 2400.0,
                    "duration_identity_mismatch": False,
                    "short_vod_preview": False,
                }],
            },
        ],
    }


def run_case(root: Path, *, health: dict, repair: dict, candidate_bytes: bytes, disabled_bytes: bytes) -> dict:
    stage = root / "reconstruction"
    disabled_stage = root / "disabled"
    output = root / "output"
    candidate_sha = digest(candidate_bytes)
    disabled_sha = digest(disabled_bytes)
    cand_path = stage / "providers/gowaru/demo.js"
    cand_path.parent.mkdir(parents=True, exist_ok=True)
    cand_path.write_bytes(candidate_bytes)
    disabled_path = disabled_stage / "providers/demo.js"
    disabled_path.parent.mkdir(parents=True, exist_ok=True)
    disabled_path.write_bytes(disabled_bytes)
    write_json(stage / "candidates.json", {
        "candidates": [{
            "key": "gowaru:demo",
            "canonical_id": "demo",
            "source": "gowaru",
            "baseline_origin": "disabled_recovery_stage_static_learning",
            "candidate_code_origin": "new-niakvio-clean-seed",
            "publication_allowed": False,
            "local_path": "providers/gowaru/demo.js",
            "sha256": candidate_sha,
            "disabled_recovery_source_sha256": disabled_sha,
            "upstream_code_executed": False,
            "metadata": {
                "supportedTypes": ["movie", "tv"],
                "canonicalSupportedTypes": ["movie", "tv"],
            },
        }]
    })
    write_json(disabled_stage / "candidates.json", {
        "candidates": [{
            "key": "disabled-recovery:demo",
            "canonical_id": "demo",
            "local_path": "providers/demo.js",
            "sha256": disabled_sha,
        }]
    })
    write_json(output / "providers/demo/attempt-1/health-results.json", {"results": [health]})
    write_json(output / "repair-report.json", repair)
    proof_path = root / "candidate-proof.json"
    result = subprocess.run(
        [
            sys.executable, str(SCRIPT),
            "--provider", "demo",
            "--stage", str(stage),
            "--disabled-stage", str(disabled_stage),
            "--output-dir", str(output),
            "--output", str(proof_path),
        ],
        cwd=ROOT, text=True, capture_output=True, check=True,
    )
    assert "FIELD_DISABLED_RECOVERY_CANDIDATE_PROOF" in result.stdout, result.stdout
    return json.loads(proof_path.read_text(encoding="utf-8"))


candidate_bytes = b"// NiakVIO repaired candidate bytes\n"
disabled_bytes = b"// disabled knowledge-only bytes\n"
candidate_sha = digest(candidate_bytes)
disabled_sha = digest(disabled_bytes)
repair = {
    "accepted_repairs": 1,
    "rounds": [{
        "providerId": "demo",
        "accepted": [{"sha256": candidate_sha, "profile": "demo_repair_v1"}],
    }],
}

with tempfile.TemporaryDirectory() as tmp:
    proof = run_case(
        Path(tmp),
        health=health_row(candidate_sha),
        repair=repair,
        candidate_bytes=candidate_bytes,
        disabled_bytes=disabled_bytes,
    )
    assert proof["proofVerified"] is True, proof
    assert proof["status"] == "candidate_proof_verified", proof
    assert proof["reasons"] == [], proof
    assert proof["candidateSha256"] == candidate_sha, proof
    assert proof["healthSha256"] == candidate_sha, proof
    assert proof["disabledBaselineSha256"] == disabled_sha, proof
    assert proof["declaredLanes"] == ["movie", "tv"], proof
    assert proof["identityVerifiedLanes"] == ["movie", "tv"], proof
    assert proof["acceptedRepairMatches"] == 1, proof
    assert proof["proofAuthority"] is False, proof
    assert proof["mutationAuthority"] is False, proof
    assert proof["publicationAuthority"] is False, proof
    assert proof["productionExecutionAllowed"] is False, proof

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    stage = root / "reconstruction"
    disabled_stage = root / "disabled"
    output = root / "output"
    cand_path = stage / "providers/gowaru/demo.js"
    cand_path.parent.mkdir(parents=True, exist_ok=True)
    cand_path.write_bytes(candidate_bytes)
    disabled_path = disabled_stage / "providers/demo.js"
    disabled_path.parent.mkdir(parents=True, exist_ok=True)
    disabled_path.write_bytes(disabled_bytes)
    write_json(stage / "candidates.json", {"candidates": [{
        "key": "gowaru:demo", "canonical_id": "demo", "source": "gowaru",
        "candidate_code_origin": "new-niakvio-clean-seed", "upstream_code_role": "knowledge-only",
        "upstream_code_executed": False, "publication_allowed": False,
        "local_path": "providers/gowaru/demo.js", "sha256": candidate_sha,
        "metadata": {"supportedTypes": ["movie", "tv"], "canonicalSupportedTypes": ["movie", "tv"]},
    }]})
    write_json(disabled_stage / "candidates.json", {"candidates": [{
        "key": "disabled-recovery:demo", "canonical_id": "demo",
        "local_path": "providers/demo.js", "sha256": disabled_sha,
    }]})
    write_json(output / "providers/demo/attempt-1/health-results.json", {"results": [health_row(candidate_sha)]})
    write_json(output / "repair-report.json", repair)
    proof_path = root / "candidate-proof.json"
    result = subprocess.run([
        sys.executable, str(SCRIPT), "--provider", "demo", "--stage", str(stage),
        "--disabled-stage", str(disabled_stage), "--output-dir", str(output),
        "--output", str(proof_path),
    ], cwd=ROOT, text=True, capture_output=True, check=True)
    proof = json.loads(proof_path.read_text(encoding="utf-8"))
    assert proof["proofVerified"] is True, proof
    assert proof["upstreamStaticKnowledge"] is True, proof
    assert proof["disabledSourceSha256"] == "", proof
    assert "disabled_source_sha_mismatch" not in proof["reasons"], proof

with tempfile.TemporaryDirectory() as tmp:
    duplicate_health = health_row(candidate_sha)
    duplicate_health["tests"][1]["host_results"][0]["media_duration_seconds"] = 1800.0
    proof = run_case(
        Path(tmp),
        health=duplicate_health,
        repair=repair,
        candidate_bytes=candidate_bytes,
        disabled_bytes=disabled_bytes,
    )
    assert proof["proofVerified"] is False, proof
    assert proof["crossFixtureDuplicateDuration"] is True, proof
    assert "cross_fixture_duplicate_duration" in proof["reasons"], proof

with tempfile.TemporaryDirectory() as tmp:
    wrong_health = health_row("f" * 64)
    proof = run_case(
        Path(tmp),
        health=wrong_health,
        repair=repair,
        candidate_bytes=candidate_bytes,
        disabled_bytes=disabled_bytes,
    )
    assert proof["proofVerified"] is False, proof
    assert "health_sha_does_not_match_candidate" in proof["reasons"], proof

with tempfile.TemporaryDirectory() as tmp:
    proof = run_case(
        Path(tmp),
        health=health_row(disabled_sha),
        repair={
            "accepted_repairs": 1,
            "rounds": [{
                "providerId": "demo",
                "accepted": [{"sha256": disabled_sha, "profile": "demo_repair_v1"}],
            }],
        },
        candidate_bytes=disabled_bytes,
        disabled_bytes=disabled_bytes,
    )
    assert proof["proofVerified"] is False, proof
    assert "candidate_reuses_disabled_bytes" in proof["reasons"], proof

with tempfile.TemporaryDirectory() as tmp:
    no_repair = {"accepted_repairs": 0, "rounds": [{"providerId": "demo", "accepted": []}]}
    proof = run_case(
        Path(tmp),
        health=health_row(candidate_sha),
        repair=no_repair,
        candidate_bytes=candidate_bytes,
        disabled_bytes=disabled_bytes,
    )
    assert proof["proofVerified"] is False, proof
    assert "accepted_repair_missing" in proof["reasons"], proof

with tempfile.TemporaryDirectory() as tmp:
    missing_identity = copy.deepcopy(health_row(candidate_sha))
    missing_identity["tests"][1]["host_results"][0]["content_identity_status"] = "unknown"
    proof = run_case(
        Path(tmp),
        health=missing_identity,
        repair=repair,
        candidate_bytes=candidate_bytes,
        disabled_bytes=disabled_bytes,
    )
    assert proof["proofVerified"] is False, proof
    assert proof["missingIdentityVerifiedLanes"] == ["tv"], proof
    assert "missing_identity_verified_lanes" in proof["reasons"], proof

learning_marker = "      - name: Run bounded Brain Learning recovery"
proof_marker = "      - name: Verify repaired candidate proof on exact candidate bytes"
assert learning_marker in WORKFLOW
assert proof_marker in WORKFLOW
assert WORKFLOW.index(learning_marker) < WORKFLOW.index(proof_marker)
proof_block = WORKFLOW.split(proof_marker, 1)[1].split("      - name:", 1)[0]
assert "steps.brain_learning.outcome == 'success'" in proof_block
assert "scripts/verify_disabled_recovery_candidate_proof.py" in proof_block
assert "--disabled-stage staging-disabled-recovery" in proof_block
assert "--output brain-disabled-recovery/candidate-proof.json" in proof_block
assert "brain-disabled-recovery/candidate-proof.json" in WORKFLOW
assert "staging-disabled-recovery-reconstruction/providers/" in WORKFLOW
assert "staging-disabled-recovery/providers/" in WORKFLOW
assert 'summary["candidateProof"]' in WORKFLOW

print("Disabled recovery candidate proof gate passed")
