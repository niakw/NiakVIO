#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/ingest_disabled_recovery_artifact.py"
FIXTURES = ROOT / "tests/fixtures/disabled-recovery/real-artifacts"
BASE_OBSERVATIONS = {
    "schemaVersion": 7,
    "authority": "custom-test-observations",
    "proofAuthority": False,
    "mutationAuthority": False,
    "publicationAuthority": False,
    "sourceDocument": "docs/test-source.md",
    "observations": [
        {"provider": "other", "runId": "1", "healthStatus": "healthy"},
        {"provider": "wookafr", "runId": "51815216819", "legacy": True},
    ],
}


def load_fixture(name: str) -> dict:
    return json.loads((FIXTURES / f"{name}.json").read_text(encoding="utf-8"))


def write_artifact_dir(
    root: Path,
    fixture: dict,
    *,
    include_guidance: bool = True,
    include_gate: bool = True,
    extra_output: dict[str, dict] | None = None,
) -> None:
    health_dir = root / "brain-disabled-recovery/health"
    disposition_dir = root / "brain-disabled-recovery/brain-llm"
    health_dir.mkdir(parents=True, exist_ok=True)
    disposition_dir.mkdir(parents=True, exist_ok=True)
    (health_dir / "health-results.json").write_text(
        json.dumps(fixture["health"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (disposition_dir / "recovery-disposition.json").write_text(
        json.dumps(fixture["disposition"], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    (health_dir / "observation-complete.txt").write_text(
        f"provider={fixture['provenance']['provider']} run={fixture['provenance']['runId']}\n",
        encoding="utf-8",
    )
    if include_guidance and fixture.get("guidance") is not None:
        (disposition_dir / "guidance.json").write_text(
            json.dumps(fixture["guidance"], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    if include_gate and fixture.get("transportGate") is not None:
        (root / "brain-disabled-recovery/transport-gate.json").write_text(
            json.dumps(fixture["transportGate"], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    if fixture.get("candidateHealth") is not None:
        candidate_health_dir = root / "brain-disabled-recovery/reconstruction-health"
        candidate_health_dir.mkdir(parents=True, exist_ok=True)
        (candidate_health_dir / "health-results.json").write_text(
            json.dumps(fixture["candidateHealth"], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        (candidate_health_dir / "observation-complete.txt").write_text(
            f"provider={fixture['provenance']['provider']} run={fixture['provenance']['runId']} lane=reconstructed-candidate\n",
            encoding="utf-8",
        )
    if fixture.get("candidateProof") is not None:
        (root / "brain-disabled-recovery/candidate-proof.json").write_text(
            json.dumps(fixture["candidateProof"], ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
    for relative, payload in (extra_output or {}).items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


def write_artifact_zip(path: Path, fixture: dict, *, extra_files: dict[str, bytes] | None = None) -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        write_artifact_dir(root, fixture)
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for file_path in sorted(root.rglob("*")):
                if file_path.is_file():
                    archive.write(file_path, file_path.relative_to(root).as_posix())
            for name, data in (extra_files or {}).items():
                archive.writestr(name, data)


def run_ingest(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        cwd=ROOT,
        text=True,
        capture_output=True,
    )


def snapshot(root: Path) -> dict[str, bytes]:
    return {
        path.relative_to(root).as_posix(): path.read_bytes()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }


wookafr_fixture = load_fixture("wookafr-51815216819")
wookafr_candidate_fixture = load_fixture("wookafr-51826159881")
moviesmod_fixture = load_fixture("moviesmod-51818921062")

with tempfile.TemporaryDirectory() as tmp_name:
    tmp = Path(tmp_name)
    artifact_dir = tmp / "wookafr-artifact"
    write_artifact_dir(artifact_dir, wookafr_fixture)
    observations = tmp / "observations.json"
    observations.write_text(
        json.dumps(BASE_OBSERVATIONS, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    artifact_before = snapshot(artifact_dir)
    observations_before = observations.read_bytes()

    dry = run_ingest(
        [
            "--artifact-dir",
            str(artifact_dir),
            "--run-id",
            wookafr_fixture["provenance"]["runId"],
            "--source-commit",
            wookafr_fixture["provenance"]["sourceCommit"],
            "--provider",
            "wookafr",
            "--observations",
            str(observations),
        ]
    )
    assert dry.returncode == 0, dry.stderr
    assert "FIELD_DISABLED_RECOVERY_ARTIFACT_INGEST" in dry.stdout, dry.stdout
    assert "applied=false" in dry.stdout and "action=would_replace" in dry.stdout, dry.stdout
    assert "http://" not in (dry.stdout + dry.stderr) and "https://" not in (dry.stdout + dry.stderr)
    assert observations.read_bytes() == observations_before, "dry-run modified observations"
    assert snapshot(artifact_dir) == artifact_before, "dry-run modified artifact directory"

    applied = run_ingest(
        [
            "--artifact-dir",
            str(artifact_dir),
            "--run-id",
            wookafr_fixture["provenance"]["runId"],
            "--source-commit",
            wookafr_fixture["provenance"]["sourceCommit"],
            "--provider",
            "wookafr",
            "--artifact-id",
            str(wookafr_fixture["provenance"]["artifactId"]),
            "--artifact-digest",
            wookafr_fixture["provenance"]["artifactDigest"],
            "--observations",
            str(observations),
            "--apply",
        ]
    )
    assert applied.returncode == 0, applied.stderr
    assert "applied=true" in applied.stdout and "action=replace" in applied.stdout, applied.stdout
    assert "http://" not in (applied.stdout + applied.stderr) and "https://" not in (applied.stdout + applied.stderr)
    stored = json.loads(observations.read_text(encoding="utf-8"))
    assert stored["schemaVersion"] == 7
    assert stored["authority"] == "custom-test-observations"
    assert stored["sourceDocument"] == "docs/test-source.md"
    for key in ("proofAuthority", "mutationAuthority", "publicationAuthority"):
        assert stored[key] is False, key
    assert len(stored["observations"]) == 2, stored["observations"]
    assert stored["observations"][0]["provider"] == "other"
    entry = stored["observations"][1]
    assert entry == {
        "provider": "wookafr",
        "runId": "51815216819",
        "sourceCommit": wookafr_fixture["provenance"]["sourceCommit"],
        "artifactId": wookafr_fixture["provenance"]["artifactId"],
        "artifactDigest": wookafr_fixture["provenance"]["artifactDigest"],
        "healthStatus": "healthy",
        "disposition": "cross_fixture_payload_conflict",
        "brainLlmCalled": True,
        "brainGuidanceRows": 1,
        "brainAbstained": False,
        "repairSkipped": True,
        "deterministicTransportLane": False,
        "learningLaunched": False,
        "candidateHealthObserved": False,
        "candidateHealthStatus": "",
        "candidateStreamsPlayable": None,
        "candidateIdentityVerifiedStreams": None,
        "candidateSha256": "",
        "candidateProofVerified": False,
        "candidateProofStatus": "not_verified",
        "evidence": {
            "streamsPlayable": 2,
            "transportInconclusive": False,
            "learningSkipped": True,
            "learningOutputs": [],
        },
    }, entry

    applied_again = run_ingest(
        [
            "--artifact-dir",
            str(artifact_dir),
            "--run-id",
            wookafr_fixture["provenance"]["runId"],
            "--source-commit",
            wookafr_fixture["provenance"]["sourceCommit"],
            "--observations",
            str(observations),
            "--apply",
        ]
    )
    assert applied_again.returncode == 0, applied_again.stderr
    assert "action=replace" in applied_again.stdout, applied_again.stdout
    stored = json.loads(observations.read_text(encoding="utf-8"))
    assert len(stored["observations"]) == 2, stored["observations"]
    entry = stored["observations"][1]
    assert "artifactId" not in entry and "artifactDigest" not in entry, entry
    assert entry["provider"] == "wookafr"

    moviesmod_zip = tmp / "moviesmod.zip"
    write_artifact_zip(moviesmod_zip, moviesmod_fixture)
    zip_applied = run_ingest(
        [
            "--artifact-zip",
            str(moviesmod_zip),
            "--run-id",
            moviesmod_fixture["provenance"]["runId"],
            "--source-commit",
            moviesmod_fixture["provenance"]["sourceCommit"],
            "--provider",
            "moviesmod",
            "--artifact-id",
            str(moviesmod_fixture["provenance"]["artifactId"]),
            "--artifact-digest",
            moviesmod_fixture["provenance"]["artifactDigest"],
            "--observations",
            str(observations),
            "--apply",
        ]
    )
    assert zip_applied.returncode == 0, zip_applied.stderr
    assert "action=append" in zip_applied.stdout, zip_applied.stdout
    assert "http://" not in (zip_applied.stdout + zip_applied.stderr) and "https://" not in (zip_applied.stdout + zip_applied.stderr)
    stored = json.loads(observations.read_text(encoding="utf-8"))
    assert len(stored["observations"]) == 3, stored["observations"]
    moviesmod_entry = stored["observations"][2]

    zip_digest = "sha256:" + hashlib.sha256(moviesmod_zip.read_bytes()).hexdigest()
    digest_observations = tmp / "digest-observations.json"
    digest_ok = run_ingest(
        [
            "--artifact-zip",
            str(moviesmod_zip),
            "--run-id",
            moviesmod_fixture["provenance"]["runId"],
            "--source-commit",
            moviesmod_fixture["provenance"]["sourceCommit"],
            "--provider",
            "moviesmod",
            "--artifact-id",
            str(moviesmod_fixture["provenance"]["artifactId"]),
            "--artifact-digest",
            zip_digest,
            "--expected-artifact-digest",
            zip_digest,
            "--observations",
            str(digest_observations),
        ]
    )
    assert digest_ok.returncode == 0, digest_ok.stderr
    assert not digest_observations.exists(), "digest dry-run wrote observations"

    digest_bad = run_ingest(
        [
            "--artifact-zip",
            str(moviesmod_zip),
            "--run-id",
            moviesmod_fixture["provenance"]["runId"],
            "--source-commit",
            moviesmod_fixture["provenance"]["sourceCommit"],
            "--observations",
            str(digest_observations),
            "--expected-artifact-digest",
            "sha256:" + "0" * 64,
            "--apply",
        ]
    )
    assert digest_bad.returncode != 0, digest_bad.stdout
    assert "digest does not match" in digest_bad.stderr, digest_bad.stderr
    assert not digest_observations.exists()

    digest_metadata_bad = run_ingest(
        [
            "--artifact-zip",
            str(moviesmod_zip),
            "--run-id",
            moviesmod_fixture["provenance"]["runId"],
            "--source-commit",
            moviesmod_fixture["provenance"]["sourceCommit"],
            "--observations",
            str(digest_observations),
            "--artifact-digest",
            "sha256:" + "1" * 64,
            "--expected-artifact-digest",
            zip_digest,
        ]
    )
    assert digest_metadata_bad.returncode != 0, digest_metadata_bad.stdout
    assert "metadata does not match" in digest_metadata_bad.stderr, digest_metadata_bad.stderr

    digest_dir_bad = run_ingest(
        [
            "--artifact-dir",
            str(artifact_dir),
            "--run-id",
            wookafr_fixture["provenance"]["runId"],
            "--source-commit",
            wookafr_fixture["provenance"]["sourceCommit"],
            "--observations",
            str(digest_observations),
            "--expected-artifact-digest",
            zip_digest,
        ]
    )
    assert digest_dir_bad.returncode != 0, digest_dir_bad.stdout
    assert "requires --artifact-zip" in digest_dir_bad.stderr, digest_dir_bad.stderr
    assert moviesmod_entry == {
        "provider": "moviesmod",
        "runId": "51818921062",
        "sourceCommit": moviesmod_fixture["provenance"]["sourceCommit"],
        "artifactId": moviesmod_fixture["provenance"]["artifactId"],
        "artifactDigest": moviesmod_fixture["provenance"]["artifactDigest"],
        "healthStatus": "blocked",
        "disposition": "transport_inconclusive_replay",
        "brainLlmCalled": False,
        "brainGuidanceRows": 0,
        "brainAbstained": True,
        "repairSkipped": True,
        "deterministicTransportLane": True,
        "learningLaunched": False,
        "candidateHealthObserved": False,
        "candidateHealthStatus": "",
        "candidateStreamsPlayable": None,
        "candidateIdentityVerifiedStreams": None,
        "candidateSha256": "",
        "candidateProofVerified": False,
        "candidateProofStatus": "not_applicable_transport",
        "evidence": {
            "streamsPlayable": 0,
            "transportInconclusive": True,
            "learningSkipped": True,
            "learningOutputs": [],
        },
    }, moviesmod_entry
    assert "http://" not in observations.read_text(encoding="utf-8").lower()

    output_dir = tmp / "wookafr-with-output"
    write_artifact_dir(
        output_dir,
        wookafr_fixture,
        extra_output={
            "brain-disabled-recovery/output/learning-queue-summary.json": {
                "processedProviders": ["wookafr"],
                "processedProviderCount": 1,
            },
            "brain-disabled-recovery/output/repair-report.json": {"rounds": []},
        },
    )
    output_observations = tmp / "output-observations.json"
    output_applied = run_ingest(
        [
            "--artifact-dir",
            str(output_dir),
            "--run-id",
            "51815216820",
            "--source-commit",
            wookafr_fixture["provenance"]["sourceCommit"],
            "--observations",
            str(output_observations),
            "--apply",
        ]
    )
    assert output_applied.returncode == 0, output_applied.stderr
    candidate_dir = tmp / "wookafr-candidate-artifact"
    write_artifact_dir(
        candidate_dir,
        wookafr_candidate_fixture,
        extra_output={
            "brain-disabled-recovery/output/learning-queue-summary.json": {
                "processedProviders": ["wookafr"],
                "processedProviderCount": 1,
            },
        },
    )
    candidate_observations = tmp / "candidate-observations.json"
    candidate_applied = run_ingest(
        [
            "--artifact-dir",
            str(candidate_dir),
            "--run-id",
            wookafr_candidate_fixture["provenance"]["runId"],
            "--source-commit",
            wookafr_candidate_fixture["provenance"]["sourceCommit"],
            "--provider",
            "wookafr",
            "--artifact-id",
            str(wookafr_candidate_fixture["provenance"]["artifactId"]),
            "--artifact-digest",
            wookafr_candidate_fixture["provenance"]["artifactDigest"],
            "--observations",
            str(candidate_observations),
            "--apply",
        ]
    )
    assert candidate_applied.returncode == 0, candidate_applied.stderr
    candidate_entry = json.loads(candidate_observations.read_text(encoding="utf-8"))["observations"][0]
    assert candidate_entry["provider"] == "wookafr"
    assert candidate_entry["healthStatus"] == "healthy", candidate_entry
    assert candidate_entry["evidence"]["streamsPlayable"] == 2, candidate_entry
    assert candidate_entry["candidateHealthObserved"] is True, candidate_entry
    assert candidate_entry["candidateHealthStatus"] == "degraded", candidate_entry
    assert candidate_entry["candidateStreamsPlayable"] == 0, candidate_entry
    assert candidate_entry["candidateIdentityVerifiedStreams"] == 0, candidate_entry
    assert candidate_entry["candidateSha256"] == "209124638d928ad290202679b42451a7fcc79cbfdba7c3eebc762be8cde9123a", candidate_entry
    assert candidate_entry["candidateProofVerified"] is False, candidate_entry
    assert candidate_entry["candidateProofStatus"] == "candidate_proof_rejected", candidate_entry
    assert candidate_entry["disposition"] == "bounded_learning_repair", candidate_entry
    assert candidate_entry["learningLaunched"] is True, candidate_entry

    observation_only_fixture = json.loads(json.dumps(wookafr_fixture))
    observation_only_fixture["disposition"] = {
        "schemaVersion": 2,
        "provider": "wookafr",
        "brainGuidanceRows": 0,
        "brainAbstained": True,
        "transportInconclusive": False,
        "crossFixtureDuplicateDuration": False,
        "baselineCandidateMismatch": False,
        "repairRequired": False,
        "publicationAuthority": False,
        "directMutationAuthority": False,
        "nextAction": "observation_only_historical_asset",
        "deterministicTransportLane": False,
        "brainLlmCalled": False,
        "repairSkipped": True,
    }
    observation_only_fixture["transportGate"] = {
        "schemaVersion": 1,
        "provider": "wookafr",
        "transportInconclusive": False,
        "brainLlmCalled": False,
        "repairSkipped": False,
        "proofAuthority": False,
        "directMutationAuthority": False,
        "publicationAuthority": False,
    }
    observation_only_dir = tmp / "obs-only-artifact"
    write_artifact_dir(observation_only_dir, observation_only_fixture)
    observation_only_observations = tmp / "obs-only-observations.json"
    obs_only_applied = run_ingest(
        [
            "--artifact-dir",
            str(observation_only_dir),
            "--run-id",
            "51815216821",
            "--source-commit",
            wookafr_fixture["provenance"]["sourceCommit"],
            "--observations",
            str(observation_only_observations),
            "--apply",
        ]
    )
    assert obs_only_applied.returncode == 0, obs_only_applied.stderr
    obs_only_entry = json.loads(observation_only_observations.read_text(encoding="utf-8"))["observations"][0]
    assert obs_only_entry["disposition"] == "observation_only_historical_asset", obs_only_entry
    assert obs_only_entry["brainLlmCalled"] is False, obs_only_entry
    assert obs_only_entry["repairSkipped"] is True, obs_only_entry
    assert obs_only_entry["learningLaunched"] is False, obs_only_entry

    output_entry = json.loads(output_observations.read_text(encoding="utf-8"))["observations"][0]
    assert output_entry["learningLaunched"] is True, output_entry
    assert output_entry["evidence"]["learningSkipped"] is False, output_entry
    assert output_entry["evidence"]["learningOutputs"] == [
        "brain-disabled-recovery/output/learning-queue-summary.json",
        "brain-disabled-recovery/output/repair-report.json",
    ], output_entry

    unsafe_zip = tmp / "unsafe.zip"
    write_artifact_zip(
        unsafe_zip,
        wookafr_fixture,
        extra_files={"../evil.txt": b"should not escape"},
    )
    guarded_observations = tmp / "guarded-observations.json"
    guarded_before = json.dumps(BASE_OBSERVATIONS, ensure_ascii=False, indent=2) + "\n"
    guarded_observations.write_text(guarded_before, encoding="utf-8")
    unsafe = run_ingest(
        [
            "--artifact-zip",
            str(unsafe_zip),
            "--run-id",
            wookafr_fixture["provenance"]["runId"],
            "--source-commit",
            wookafr_fixture["provenance"]["sourceCommit"],
            "--observations",
            str(guarded_observations),
            "--apply",
        ]
    )
    assert unsafe.returncode != 0, unsafe.stdout
    assert "FIELD_DISABLED_RECOVERY_ARTIFACT_INGEST_ERROR" in unsafe.stderr, unsafe.stderr
    assert "traversal" in unsafe.stderr.lower(), unsafe.stderr
    assert guarded_observations.read_text(encoding="utf-8") == guarded_before
    assert not (tmp / "evil.txt").exists()

    authority_dir = tmp / "authority-artifact"
    write_artifact_dir(authority_dir, wookafr_fixture)
    authority_disposition = Path(
        authority_dir / "brain-disabled-recovery/brain-llm/recovery-disposition.json"
    )
    payload = json.loads(authority_disposition.read_text(encoding="utf-8"))
    payload["publicationAuthority"] = True
    authority_disposition.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    refused = run_ingest(
        [
            "--artifact-dir",
            str(authority_dir),
            "--run-id",
            wookafr_fixture["provenance"]["runId"],
            "--source-commit",
            wookafr_fixture["provenance"]["sourceCommit"],
            "--observations",
            str(guarded_observations),
            "--apply",
        ]
    )
    assert refused.returncode != 0, refused.stdout
    assert "authority flag" in refused.stderr, refused.stderr
    assert guarded_observations.read_text(encoding="utf-8") == guarded_before

    mismatch = run_ingest(
        [
            "--artifact-dir",
            str(artifact_dir),
            "--run-id",
            wookafr_fixture["provenance"]["runId"],
            "--source-commit",
            wookafr_fixture["provenance"]["sourceCommit"],
            "--provider",
            "moviesmod",
            "--observations",
            str(guarded_observations),
        ]
    )
    assert mismatch.returncode != 0, mismatch.stdout
    assert "provider does not match" in mismatch.stderr, mismatch.stderr

print("Disabled recovery artifact ingestion tests passed")
