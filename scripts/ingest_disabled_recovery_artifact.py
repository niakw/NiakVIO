#!/usr/bin/env python3
"""Ingest one real disabled-recovery artifact into the observations feed.

The script is read-only by default. It validates artifact paths, required
evidence files and the absence of any proof/mutation/publication authority
before it builds one observation entry. Only --apply writes the observations
file, preserving existing entries and replacing an entry with the same
provider and run id.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OBSERVATIONS = ROOT / "automation/disabled-recovery-observations.json"
HEALTH_FILE = "brain-disabled-recovery/health/health-results.json"
CANDIDATE_HEALTH_FILE = "brain-disabled-recovery/reconstruction-health/health-results.json"
CANDIDATE_PROOF_FILE = "brain-disabled-recovery/candidate-proof.json"
DISPOSITION_FILE = "brain-disabled-recovery/brain-llm/recovery-disposition.json"
COMPLETE_FILE = "brain-disabled-recovery/health/observation-complete.txt"
GATE_FILE = "brain-disabled-recovery/transport-gate.json"
OUTPUT_PREFIX = "brain-disabled-recovery/output/"
LEARNING_SUMMARY = "brain-disabled-recovery/output/learning-queue-summary.json"
AUTHORITY_KEYS = {
    "proofauthority",
    "directmutationauthority",
    "mutationauthority",
    "publicationauthority",
    "executionauthority",
    "providermutationattempted",
    "productionexecutionallowed",
    "productionwritesallowed",
    "publicationallowed",
}


class IngestError(RuntimeError):
    """Safe, user-facing ingestion failure."""


def canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def parse_json_object(data: bytes, label: str) -> dict[str, Any]:
    try:
        value = json.loads(data.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise IngestError(f"{label}: invalid JSON") from exc
    if not isinstance(value, dict):
        raise IngestError(f"{label}: expected JSON object")
    return value


def validate_archive_name(name: str) -> None:
    if not name or "\x00" in name or "\\" in name:
        raise IngestError("artifact zip contains an unsafe path")
    if name.startswith("/") or re.match(r"^[A-Za-z]:", name):
        raise IngestError("artifact zip contains an absolute path")
    stripped = name.rstrip("/")
    if not stripped:
        raise IngestError("artifact zip contains an empty path")
    path = PurePosixPath(stripped)
    if any(part in {"", ".", ".."} for part in path.parts):
        raise IngestError("artifact zip contains a path traversal")
    if name.endswith("/") and not path.parts:
        raise IngestError("artifact zip contains an unsafe directory path")


def check_authority(value: Any, label: str) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            normalized = re.sub(r"[^a-z0-9]", "", str(key).casefold())
            if normalized in AUTHORITY_KEYS and item is True:
                raise IngestError(f"{label}: authority flag {key}=true is refused")
            check_authority(item, label)
    elif isinstance(value, list):
        for item in value:
            check_authority(item, label)


def _safe_dir_path(root: Path, relative: str) -> Path:
    candidate = (root / relative).resolve()
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise IngestError("artifact directory contains an unsafe path") from exc
    return candidate


def _dir_output_files(root: Path) -> dict[str, bytes]:
    output_root = root / OUTPUT_PREFIX.rstrip("/")
    if not output_root.is_dir():
        return {}
    result: dict[str, bytes] = {}
    for path in sorted(output_root.rglob("*")):
        if path.is_symlink() or not path.is_file():
            continue
        resolved = path.resolve()
        try:
            resolved.relative_to(root)
        except ValueError as exc:
            raise IngestError("artifact output contains an unsafe path") from exc
        relative = str(resolved.relative_to(root)).replace("\\", "/")
        if not relative.startswith(OUTPUT_PREFIX):
            raise IngestError("artifact output escaped its directory")
        result[relative] = resolved.read_bytes()
    return result


def read_artifact(
    *,
    artifact_zip: Path | None,
    artifact_dir: Path | None,
) -> tuple[
    dict[str, Any],
    dict[str, Any],
    dict[str, Any] | None,
    dict[str, bytes],
    dict[str, Any] | None,
    dict[str, Any] | None,
]:
    raw_health: bytes
    raw_disposition: bytes
    raw_complete: bytes
    raw_gate: bytes | None = None
    raw_candidate_health: bytes | None = None
    raw_candidate_proof: bytes | None = None
    output_files: dict[str, bytes] = {}

    if artifact_zip is not None:
        if not artifact_zip.is_file():
            raise IngestError("artifact zip does not exist")
        try:
            zf = zipfile.ZipFile(artifact_zip)
        except (OSError, zipfile.BadZipFile) as exc:
            raise IngestError("artifact zip is invalid") from exc
        with zf:
            names: dict[str, zipfile.ZipInfo] = {}
            for info in zf.infolist():
                validate_archive_name(info.filename)
                if info.filename in names:
                    raise IngestError("artifact zip contains a duplicate path")
                names[info.filename] = info
            required = {HEALTH_FILE, DISPOSITION_FILE, COMPLETE_FILE}
            missing = sorted(required - set(names))
            if missing:
                raise IngestError(f"artifact zip missing required file: {missing[0]}")

            def zip_reader(name: str) -> bytes:
                if name not in names:
                    raise IngestError(f"artifact zip missing required file: {name}")
                try:
                    return zf.read(names[name])
                except (KeyError, OSError, RuntimeError, ValueError, zipfile.BadZipFile) as exc:
                    raise IngestError(f"artifact zip cannot read {name}") from exc

            raw_health = zip_reader(HEALTH_FILE)
            raw_disposition = zip_reader(DISPOSITION_FILE)
            raw_complete = zip_reader(COMPLETE_FILE)
            if GATE_FILE in names:
                raw_gate = zip_reader(GATE_FILE)
            if CANDIDATE_HEALTH_FILE in names:
                raw_candidate_health = zip_reader(CANDIDATE_HEALTH_FILE)
            if CANDIDATE_PROOF_FILE in names:
                raw_candidate_proof = zip_reader(CANDIDATE_PROOF_FILE)
            output_files = {
                name: zip_reader(name)
                for name in sorted(names)
                if name.startswith(OUTPUT_PREFIX) and not name.endswith("/")
            }
    elif artifact_dir is not None:
        root = artifact_dir.resolve()
        if not root.is_dir():
            raise IngestError("artifact directory does not exist")
        for relative in (HEALTH_FILE, DISPOSITION_FILE, COMPLETE_FILE):
            if not _safe_dir_path(root, relative).is_file():
                raise IngestError(f"artifact directory missing required file: {relative}")

        def dir_reader(name: str) -> bytes:
            path = _safe_dir_path(root, name)
            if not path.is_file():
                raise IngestError(f"artifact directory missing required file: {name}")
            try:
                return path.read_bytes()
            except OSError as exc:
                raise IngestError(f"artifact directory cannot read {name}") from exc

        raw_health = dir_reader(HEALTH_FILE)
        raw_disposition = dir_reader(DISPOSITION_FILE)
        raw_complete = dir_reader(COMPLETE_FILE)
        if _safe_dir_path(root, GATE_FILE).is_file():
            raw_gate = dir_reader(GATE_FILE)
        if _safe_dir_path(root, CANDIDATE_HEALTH_FILE).is_file():
            raw_candidate_health = dir_reader(CANDIDATE_HEALTH_FILE)
        if _safe_dir_path(root, CANDIDATE_PROOF_FILE).is_file():
            raw_candidate_proof = dir_reader(CANDIDATE_PROOF_FILE)
        output_files = _dir_output_files(root)
    else:
        raise IngestError("one artifact source is required")

    health = parse_json_object(raw_health, "health-results.json")
    disposition = parse_json_object(raw_disposition, "recovery-disposition.json")
    try:
        complete_text = raw_complete.decode("utf-8").strip()
    except UnicodeDecodeError as exc:
        raise IngestError("observation-complete.txt is not UTF-8") from exc
    if not complete_text:
        raise IngestError("observation-complete.txt is empty")

    gate = parse_json_object(raw_gate, "transport-gate.json") if raw_gate is not None else None
    candidate_health = (
        parse_json_object(raw_candidate_health, "reconstruction-health/health-results.json")
        if raw_candidate_health is not None
        else None
    )
    candidate_proof = (
        parse_json_object(raw_candidate_proof, "candidate-proof.json")
        if raw_candidate_proof is not None
        else None
    )
    check_authority(disposition, "recovery-disposition.json")
    check_authority(health, "health-results.json")
    if gate is not None:
        check_authority(gate, "transport-gate.json")
    if candidate_health is not None:
        check_authority(candidate_health, "reconstruction-health/health-results.json")
    if candidate_proof is not None:
        check_authority(candidate_proof, "candidate-proof.json")
    return health, disposition, gate, output_files, candidate_health, candidate_proof


def find_health_row(health: dict[str, Any], provider: str) -> dict[str, Any]:
    rows = health.get("results") or health.get("providers") or []
    if not isinstance(rows, list):
        raise IngestError("health-results.json results must be a list")
    matches = [
        row
        for row in rows
        if isinstance(row, dict)
        and canon(
            row.get("canonical_id")
            or row.get("upstream_id")
            or row.get("provider")
            or row.get("provider_id")
            or row.get("id")
        )
        == provider
    ]
    if not matches:
        raise IngestError("health-results.json has no row for the provider")
    return matches[0]


def build_entry(
    *,
    health: dict[str, Any],
    disposition: dict[str, Any],
    gate: dict[str, Any] | None,
    output_files: dict[str, bytes],
    candidate_health: dict[str, Any] | None,
    candidate_proof: dict[str, Any] | None,
    run_id: str,
    source_commit: str,
    requested_provider: str | None,
    artifact_id: str | None,
    artifact_digest: str | None,
) -> dict[str, Any]:
    disposition_provider = canon(disposition.get("provider") or disposition.get("providerId"))
    if not disposition_provider:
        raise IngestError("recovery-disposition.json has no provider")
    provider = canon(requested_provider) if requested_provider else disposition_provider
    if provider != disposition_provider:
        raise IngestError("provider does not match recovery-disposition.json")
    if gate is not None:
        gate_provider = canon(gate.get("provider") or gate.get("providerId"))
        if gate_provider and gate_provider != provider:
            raise IngestError("provider does not match transport-gate.json")

    row = find_health_row(health, provider)
    health_status = str(row.get("status") or "").strip()
    if not health_status:
        raise IngestError("health-results.json row has no status")
    next_action = str(disposition.get("nextAction") or "").strip()
    if not next_action:
        raise IngestError("recovery-disposition.json has no nextAction")

    if gate is not None and bool(gate.get("transportInconclusive")):
        brain_llm_called = bool(gate.get("brainLlmCalled"))
    elif "brainLlmCalled" in disposition:
        brain_llm_called = bool(disposition.get("brainLlmCalled"))
    else:
        # The transport gate runs before the Brain on non-transport runs; its
        # brainLlmCalled=false is a pre-Brain value. A non-transport disposition
        # is written by the Brain guidance step, so the Brain was called.
        brain_llm_called = True
    deterministic_transport_lane = bool(gate.get("deterministicTransportLane")) if gate else False
    if "repairSkipped" in disposition:
        repair_skipped = bool(disposition.get("repairSkipped"))
    elif gate is not None and "repairSkipped" in gate:
        repair_skipped = bool(gate.get("repairSkipped"))
    else:
        repair_skipped = not bool(disposition.get("repairRequired"))

    learning_launched = False
    summary = output_files.get(LEARNING_SUMMARY)
    if summary is not None:
        parsed = parse_json_object(summary, "learning-queue-summary.json")
        processed = parsed.get("processedProviders")
        if isinstance(processed, list):
            learning_launched = any(str(item).strip() for item in processed)
        elif isinstance(processed, dict):
            learning_launched = bool(processed)
        elif isinstance(processed, (int, float)) and not isinstance(processed, bool):
            learning_launched = processed > 0
        elif isinstance(processed, str):
            try:
                learning_launched = int(processed.strip()) > 0
            except ValueError:
                learning_launched = bool(processed.strip())
        count = parsed.get("processedProviderCount")
        if not learning_launched and isinstance(count, (int, float)) and not isinstance(count, bool):
            learning_launched = count > 0
    if not learning_launched:
        learning_launched = any(
            name.startswith(OUTPUT_PREFIX + "providers/") for name in output_files
        )

    evidence = row.get("evidence") if isinstance(row.get("evidence"), dict) else {}
    raw_streams = evidence.get("streams_playable")
    if isinstance(raw_streams, (int, float)) and not isinstance(raw_streams, bool):
        streams_playable = max(0, int(raw_streams))
    else:
        streams_playable = 0
    transport_inconclusive = bool(disposition.get("transportInconclusive")) or bool(
        gate.get("transportInconclusive") if gate else False
    )
    candidate_observed = False
    candidate_evidence: dict[str, Any] = {}
    if candidate_health is not None:
        candidate_row = find_health_row(candidate_health, provider)
        candidate_status = str(candidate_row.get("status") or "").strip()
        if not candidate_status:
            raise IngestError("reconstruction health row has no status")
        candidate_observed = True
        candidate_evidence = (
            candidate_row.get("evidence") if isinstance(candidate_row.get("evidence"), dict) else {}
        )
    else:
        candidate_status = ""

    def nonnegative_int(value: Any) -> int | None:
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            return max(0, int(value))
        return None

    candidate_streams = (
        nonnegative_int(candidate_evidence.get("streams_playable"))
        if candidate_observed
        else None
    )
    candidate_identity = (
        nonnegative_int(candidate_evidence.get("identity_verified_streams"))
        if candidate_observed
        else None
    )
    proof_verified = bool(candidate_proof.get("proofVerified")) if candidate_proof else False
    if candidate_proof:
        candidate_proof_status = str(
            candidate_proof.get("status") or ("verified" if proof_verified else "not_verified")
        )
        candidate_sha = str(candidate_proof.get("candidateSha256") or "").strip().casefold()
    else:
        candidate_proof_status = (
            "not_applicable_transport" if transport_inconclusive else "not_verified"
        )
        candidate_sha = ""
    if candidate_observed:
        candidate_row_sha = (
            str(candidate_row.get("sha256") or "").strip().casefold()
        )
        if not candidate_sha:
            candidate_sha = candidate_row_sha

    entry: dict[str, Any] = {
        "provider": provider,
        "runId": run_id,
        "sourceCommit": source_commit,
    }
    if artifact_id is not None:
        entry["artifactId"] = int(artifact_id) if artifact_id.isdigit() else artifact_id
    if artifact_digest is not None:
        entry["artifactDigest"] = artifact_digest
    entry.update(
        {
            "healthStatus": health_status,
            "disposition": next_action,
            "brainLlmCalled": brain_llm_called,
            "brainGuidanceRows": int(disposition.get("brainGuidanceRows") or 0),
            "brainAbstained": bool(disposition.get("brainAbstained")),
            "repairSkipped": repair_skipped,
            "deterministicTransportLane": deterministic_transport_lane,
            "learningLaunched": learning_launched,
            "candidateHealthObserved": candidate_observed,
            "candidateHealthStatus": candidate_status,
            "candidateStreamsPlayable": candidate_streams,
            "candidateIdentityVerifiedStreams": candidate_identity,
            "candidateSha256": candidate_sha,
            "candidateProofVerified": proof_verified,
            "candidateProofStatus": candidate_proof_status,
            "evidence": {
                "streamsPlayable": streams_playable,
                "transportInconclusive": transport_inconclusive,
                "learningSkipped": not learning_launched,
                "learningOutputs": sorted(output_files),
            },
        }
    )
    return entry


def load_observations(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {
            "schemaVersion": 1,
            "authority": "disabled-recovery-live-observations-v1",
            "proofAuthority": False,
            "mutationAuthority": False,
            "publicationAuthority": False,
            "observations": [],
        }
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise IngestError("observations file is invalid") from exc
    if not isinstance(payload, dict):
        raise IngestError("observations file expected JSON object")
    observations = payload.get("observations")
    if not isinstance(observations, list):
        raise IngestError("observations file observations must be a list")
    result = dict(payload)
    result.setdefault("schemaVersion", 1)
    result.setdefault("authority", "disabled-recovery-live-observations-v1")
    result["proofAuthority"] = False
    result["mutationAuthority"] = False
    result["publicationAuthority"] = False
    result["observations"] = list(observations)
    return result


def merge_entry(payload: dict[str, Any], entry: dict[str, Any]) -> tuple[list[Any], bool]:
    observations = list(payload.get("observations") or [])
    replaced = False
    merged: list[Any] = []
    for row in observations:
        if (
            not replaced
            and isinstance(row, dict)
            and canon(row.get("provider")) == entry["provider"]
            and str(row.get("runId") or "") == entry["runId"]
        ):
            merged.append(entry)
            replaced = True
        else:
            merged.append(row)
    if not replaced:
        merged.append(entry)
    return merged, replaced


def main() -> int:
    parser = argparse.ArgumentParser()
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--artifact-zip", type=Path)
    source.add_argument("--artifact-dir", type=Path)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--provider")
    parser.add_argument("--observations", type=Path, default=DEFAULT_OBSERVATIONS)
    parser.add_argument("--artifact-id")
    parser.add_argument("--artifact-digest")
    parser.add_argument("--expected-artifact-digest")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    try:
        run_id = str(args.run_id).strip()
        if not re.fullmatch(r"[A-Za-z0-9._-]+", run_id):
            raise IngestError("run id must be a simple identifier")
        source_commit = str(args.source_commit).strip().lower()
        if not re.fullmatch(r"[0-9a-f]{40}", source_commit):
            raise IngestError("source commit must be 40 hexadecimal characters")
        artifact_id = str(args.artifact_id).strip() if args.artifact_id is not None else None
        if artifact_id == "":
            raise IngestError("artifact id must not be empty")
        artifact_digest = (
            str(args.artifact_digest).strip() if args.artifact_digest is not None else None
        )
        if artifact_digest is not None and not re.fullmatch(
            r"(?:sha256:)?[0-9a-fA-F]{64}", artifact_digest
        ):
            raise IngestError("artifact digest must be a SHA-256 value")
        expected_digest = (
            str(args.expected_artifact_digest).strip()
            if args.expected_artifact_digest is not None
            else None
        )
        if expected_digest is not None and not re.fullmatch(
            r"(?:sha256:)?[0-9a-fA-F]{64}", expected_digest
        ):
            raise IngestError("expected artifact digest must be a SHA-256 value")
        provider_arg = str(args.provider).strip() if args.provider is not None else None
        if provider_arg == "":
            raise IngestError("provider must not be empty")
        if expected_digest is not None:
            if args.artifact_zip is None:
                raise IngestError("expected artifact digest requires --artifact-zip")
            actual_digest = hashlib.sha256(args.artifact_zip.read_bytes()).hexdigest()
            normalized_expected = expected_digest.casefold().removeprefix("sha256:")
            if actual_digest != normalized_expected:
                raise IngestError("artifact zip digest does not match expected digest")
            if artifact_digest is not None:
                normalized_metadata = artifact_digest.casefold().removeprefix("sha256:")
                if normalized_metadata != normalized_expected:
                    raise IngestError("artifact digest metadata does not match expected digest")

        health, disposition, gate, output_files, candidate_health, candidate_proof = read_artifact(
            artifact_zip=args.artifact_zip,
            artifact_dir=args.artifact_dir,
        )
        entry = build_entry(
            health=health,
            disposition=disposition,
            gate=gate,
            output_files=output_files,
            candidate_health=candidate_health,
            candidate_proof=candidate_proof,
            run_id=run_id,
            source_commit=source_commit,
            requested_provider=provider_arg,
            artifact_id=artifact_id,
            artifact_digest=artifact_digest,
        )
        payload = load_observations(args.observations)
        merged, replaced = merge_entry(payload, entry)
        payload["observations"] = merged
        action = "replace" if replaced else "append"
        if args.apply:
            args.observations.parent.mkdir(parents=True, exist_ok=True)
            args.observations.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
        print(
            "FIELD_DISABLED_RECOVERY_ARTIFACT_INGEST",
            f"provider={entry['provider']}",
            f"run={run_id}",
            f"disposition={entry['disposition']}",
            f"applied={str(bool(args.apply)).lower()}",
            f"action={action if args.apply else 'would_' + action}",
            f"observations={len(merged)}",
            f"learning_launched={str(entry['learningLaunched']).lower()}",
        )
        return 0
    except (IngestError, OSError) as exc:
        message = str(exc).replace("\n", " ").strip()[:300]
        print("FIELD_DISABLED_RECOVERY_ARTIFACT_INGEST_ERROR", message, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
