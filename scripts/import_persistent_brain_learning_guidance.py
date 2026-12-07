#!/usr/bin/env python3
"""Import persistent sanitized Learning guidance into one current-Repair view.

The persistent brain-learning/proposals payload is a cross-run memory surface.
Before Fast Repair may use it, both the Node planner and the outer wave scheduler
must see the exact same current-byte-safe rows. This adapter:
- validates the non-authoritative persistent schema through brain_repair_runtime,
- removes providers whose materialized bytes drifted since sourceSha,
- removes exact failed advisor fingerprints from Repair negative memory,
- re-scopes the resulting payload to the current SHA only after those checks.

It never grants publication, mutation, or proof authority.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))

import brain_repair_runtime as brain  # noqa: E402
from import_external_brain_llm_guidance import (  # noqa: E402
    canon,
    filter_failed_guidance,
    source_drift,
)
from brain_llm_experiment import validate_public  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
SHA40 = re.compile(r"^[0-9a-f]{40}$")


def load(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("persistent Learning guidance must be an object")
    return value



_V1_FIELDS = {
    "providerId", "failureClass", "targetLayer", "strategy", "profile",
    "confidence", "priorOnly",
}
_V2_FIELDS = _V1_FIELDS | {"experiment", "experimentFingerprint"}
_FP64 = re.compile(r"^[0-9a-f]{64}$")


def validate_persistent_rows(value: dict[str, Any]) -> dict[str, Any]:
    """Fail closed before rebinding cross-run priors to a new Repair SHA.

    This is still only guidance: no publication, mutation or playback authority.
    In particular, an absent V2 fingerprint must *never* be silently computed.
    """
    schema = value.get("schemaVersion")
    if type(schema) is not int or schema not in {1, 2}:
        raise ValueError("unsupported persistent Learning guidance schema")
    brain_sha = value.get("brainLlmSha")
    if not isinstance(brain_sha, str) or not SHA40.fullmatch(brain_sha):
        raise ValueError("invalid persistent Learning Brain SHA")
    rows = value.get("rows")
    if not isinstance(rows, list) or len(rows) > 128:
        raise ValueError("invalid persistent Learning guidance rows")
    allowed = _V2_FIELDS if schema == 2 else _V1_FIELDS
    normalized = []
    rejected = 0
    legacy_diagnostic = 0
    for row in rows:
        # A bad historical row has no authority over its healthy siblings.
        # Quarantine it before running any source-drift or negative-memory
        # filters; a malformed top-level schema/authority still fails closed.
        if not isinstance(row, dict) or set(row) != allowed:
            rejected += 1
            continue
        if row.get("priorOnly") is not True or row.get("targetLayer") != "provider":
            rejected += 1
            continue
        confidence = row.get("confidence")
        if isinstance(confidence, bool):
            rejected += 1
            continue
        try:
            numeric_confidence = float(confidence)
        except (TypeError, ValueError, OverflowError):
            rejected += 1
            continue
        if not math.isfinite(numeric_confidence):
            rejected += 1
            continue
        safe_row = dict(row)
        if schema == 2:
            claimed = row.get("experimentFingerprint")
            if not isinstance(claimed, str) or not _FP64.fullmatch(claimed):
                rejected += 1
                continue
            try:
                experiment, fingerprint = validate_public(row.get("experiment"), claimed)
            except (TypeError, ValueError):
                rejected += 1
                continue
            safe_row["experiment"] = experiment
            safe_row["experimentFingerprint"] = fingerprint
        if schema == 1:
            # Profile-only legacy rows lack a uniquely replayable experiment.
            # Keep their count as historical evidence, not execution plans.
            legacy_diagnostic += 1
            continue
        normalized.append(safe_row)
    return {
        **value, "rows": normalized,
        "_rejectedMalformedRows": rejected,
        "_legacyDiagnosticRowCount": legacy_diagnostic,
    }


def normalize(
    value: dict[str, Any],
    *,
    current_sha: str,
    repo_root: Path,
    negative_memory: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    current_sha = str(current_sha or "").strip().casefold()
    if not SHA40.fullmatch(current_sha):
        raise ValueError("invalid current SHA")
    for key in (
        "publicationAuthority",
        "directMutationAuthority",
        "proofAuthority",
        "rawMutationContentRetained",
    ):
        if value.get(key) is not False:
            raise ValueError(f"unsafe persistent Learning guidance flag: {key}")
    # Older saved guidance did not always emit this field. A present true or
    # non-boolean private-retention flag is never a valid import authority.
    if "privateContentRetained" in value and value["privateContentRetained"] is not False:
        raise ValueError("unsafe persistent Learning guidance flag: privateContentRetained")

    value = validate_persistent_rows(value)
    source_sha = str(value.get("sourceSha") or "").strip().casefold()
    if not SHA40.fullmatch(source_sha):
        raise ValueError("invalid persistent Learning sourceSha")

    neutral_paths: list[str] = []
    drifted_providers: set[str] = set()
    if source_sha != current_sha:
        neutral_paths, drifted_providers = source_drift(
            repo_root.resolve(),
            source_sha,
            current_sha,
        )

    rows = brain._validated_guidance_rows(
        value,
        current_sha=current_sha,
        require_exact_sha=False,
        guidance_kind="persistent-learning",
    )
    before_drift = len(rows)
    rows = [
        row for row in rows
        if canon(row.get("providerId")) not in drifted_providers
    ]
    dropped_drift = before_drift - len(rows)

    payload: dict[str, Any] = {
        "schemaVersion": 2,
        "sourceSha": current_sha,
        "sourcePersistentLearningSha": source_sha,
        "brainLlmSha": str(value.get("brainLlmSha") or "").strip().casefold(),
        "publicationAuthority": False,
        "directMutationAuthority": False,
        "proofAuthority": False,
        "rawMutationContentRetained": False,
        "persistentLearningPrior": True,
        "legacyDiagnosticRowCount": int(value.get("_legacyDiagnosticRowCount") or 0),
        "providerCount": len({canon(row.get("providerId")) for row in rows if canon(row.get("providerId"))}),
        "rows": rows,
    }
    failed_dropped = 0
    if isinstance(negative_memory, dict):
        payload, failed_dropped = filter_failed_guidance(payload, negative_memory)

    stats = {
        "sourceSha": source_sha,
        "currentSha": current_sha,
        "neutralDriftPathCount": len(neutral_paths),
        "driftedProviders": sorted(drifted_providers),
        "droppedProviderDriftRows": dropped_drift,
        "droppedFailedFingerprintRows": failed_dropped,
        "rejectedMalformedRows": int(value.get("_rejectedMalformedRows") or 0),
        "legacyDiagnosticRows": int(value.get("_legacyDiagnosticRowCount") or 0),
        "providerCount": int(payload.get("providerCount") or 0),
        "rowCount": len(payload.get("rows") or []),
    }
    return payload, stats


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--current-sha", required=True)
    parser.add_argument("--negative-memory", type=Path, action="append", default=[])
    parser.add_argument("--repo-root", type=Path, default=ROOT)
    args = parser.parse_args()

    value = load(args.input)
    # Both Repair and the fresh Learning ledger contribute independent exact
    # executed-negative fingerprints; never discard either source.
    payload, stats = normalize(
        value,
        current_sha=args.current_sha,
        repo_root=args.repo_root,
    )
    failed_total = 0
    for memory_path in args.negative_memory:
        if memory_path.is_file():
            payload, removed = filter_failed_guidance(payload, load(memory_path))
            failed_total += removed
    stats["droppedFailedFingerprintRows"] = failed_total
    stats["providerCount"] = int(payload.get("providerCount") or 0)
    stats["rowCount"] = len(payload.get("rows") or [])
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(payload, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    print(
        "FIELD_PERSISTENT_BRAIN_LEARNING_GUIDANCE "
        f"providers={stats['providerCount']} rows={stats['rowCount']} "
        f"source={stats['sourceSha'][:12]} current={stats['currentSha'][:12]} "
        f"neutral_drift={stats['neutralDriftPathCount']} "
        f"provider_drift={len(stats['driftedProviders'])} "
        f"dropped_drift={stats['droppedProviderDriftRows']} "
        f"failed_fingerprints={stats['droppedFailedFingerprintRows']} "
        f"malformed_rows={stats['rejectedMalformedRows']} "
        f"legacy_diagnostic_rows={stats['legacyDiagnosticRows']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
