#!/usr/bin/env python3
"""Import only source-qualified, actually retested negatives from parallel Repair.

Each wave artifact is source-pinned to one completed GitHub Actions run by the
caller. These facts are negative strategy memory, never playable or publication
proof. Missing/unexecuted/mismatched attempts do not enter Brain memory.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any

from merge_completed_fast_repair_experiments import SAFE_ID, PRIVATE_MARKERS, read
from merge_stale_fast_repair_memory import merge_memory

HEX = re.compile(r"[0-9a-f]{64}\Z")
GIT_SHA = re.compile(r"[0-9a-f]{40}\Z")
SIGNATURE = re.compile(r"[0-9a-f]{24}\Z")
PROFILE = re.compile(r"[a-z][a-z0-9_]{0,95}\Z")
REASON = re.compile(r"[a-z][a-z0-9_]{0,127}\Z")
ALLOWED_PHASES = {"rejected", "exploration_progress"}
ALLOWED_REJECTED = {"blocked", "no_streams", "degraded", "failed", "regressed", "error"}


def canonical(value: Any) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def audit_negatives(
    audit: dict[str, Any],
    proof: dict[str, Any],
    *,
    run_id: str,
    source_sha: str,
) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Require exact run, exact batch scope, published parent and executed child."""
    if str(proof.get("executionRunId") or "") != run_id or str(proof.get("executionSourceSha") or "").lower() != source_sha:
        raise ValueError("parallel Fast source receipt mismatch")
    declared = [canonical(row.get("providerId")) for row in proof.get("providers") or [] if isinstance(row, dict)]
    selected = [canonical(value) for value in audit.get("selectedProviders") or []]
    processed = {canonical(value) for value in audit.get("processedProviders") or []}
    if (
        audit.get("schemaVersion") != 1
        or audit.get("executionModel") != "family-batched-multi-wave-brain-repair"
        or not 1 <= len(declared) <= 5
        or len(declared) != len(set(declared))
        or any(not SAFE_ID.fullmatch(p) for p in declared)
        or set(selected) != set(declared)
        or len(selected) != len(set(selected))
        or not processed <= set(declared)
    ):
        raise ValueError("parallel audit scope or schema mismatch")
    entries: list[dict[str, Any]] = []
    stats = {"processed": len(processed), "attempts": 0, "executed": 0, "retained": 0, "unsafe": 0,
             "causal_unexercised": 0, "causal_unknown": 0}
    for wave in audit.get("waves") or []:
        if not isinstance(wave, dict):
            continue
        for batch in wave.get("batches") or []:
            if not isinstance(batch, dict):
                continue
            brain = batch.get("brain")
            if not isinstance(brain, dict):
                continue
            attempts = brain.get("attemptDiagnostics")
            plans = brain.get("plans")
            if not isinstance(attempts, list) or not isinstance(plans, dict):
                continue
            generated: dict[tuple[str, str, int], dict[str, Any]] = {}
            for row in attempts:
                if not isinstance(row, dict) or row.get("phase") != "attempts" or row.get("status") != "generated":
                    continue
                provider = canonical(row.get("provider"))
                digest = str(row.get("repairSha256") or "").lower()
                parent = str(row.get("parentSha256") or "").lower()
                turn = row.get("round")
                if provider in processed and HEX.fullmatch(digest) and HEX.fullmatch(parent) and type(turn) is int and 1 <= turn <= 5:
                    generated[(provider, digest, turn)] = row
                    stats["attempts"] += 1
            for row in attempts:
                if not isinstance(row, dict) or row.get("phase") not in ALLOWED_PHASES:
                    continue
                provider = canonical(row.get("provider"))
                digest = str(row.get("repairSha256") or "").lower()
                turn = row.get("round")
                if type(turn) is not int:
                    continue
                generated_row = generated.get((provider, digest, turn))
                if generated_row is None:
                    continue
                if row.get("phase") == "rejected" and row.get("status") not in ALLOWED_REJECTED:
                    continue
                if row.get("phase") == "exploration_progress" and row.get("reasonCode") != "sandbox_diagnostic_progress":
                    continue
                if str(row.get("profile") or "") != str(generated_row.get("profile") or ""):
                    continue
                stats["executed"] += 1
                # Execution alone is not evidence that the hypothesis was tested.
                # Historical or malformed receipts without explicit attribution
                # remain diagnostic observations, never imported negative proof.
                causal = row.get("causalExerciseObserved")
                if causal is not True:
                    stats["causal_unexercised" if causal is False else "causal_unknown"] += 1
                    continue
                plan = plans.get("published:" + provider)
                if not isinstance(plan, dict):
                    continue
                parent = str(generated_row.get("parentSha256") or "").lower()
                signature = str(plan.get("signature") or "").lower()
                profile = str(row.get("profile") or "")
                reason = str(row.get("reasonCode") or "")
                if (
                    plan.get("parentAuthority") != "published-exact-current-bytes"
                    or canonical(plan.get("providerId")) != provider
                    or str(plan.get("parentArtifactSha256") or "").lower() != parent
                    or not SIGNATURE.fullmatch(signature)
                    or not PROFILE.fullmatch(profile)
                    or not REASON.fullmatch(reason)
                    or profile not in (plan.get("allowedProfiles") or [])
                ):
                    continue
                variant = plan.get("experimentVariant")
                generation = plan.get("experimentGeneration")
                if type(variant) is not int or not 0 <= variant <= 8 or type(generation) is not int or not 1 <= generation <= 8:
                    continue
                failure_class = str(plan.get("failureClass") or "")
                if not REASON.fullmatch(failure_class):
                    continue
                outcome = "rejected" if row["phase"] == "rejected" else "exploration_progress_nonpublishable"
                item = {
                    "providerId": provider,
                    "providerVersion": "*",
                    "failureClass": failure_class,
                    "signature": signature,
                    "profile": profile,
                    "positiveProgramFingerprint": "",
                    "strategyImplementationFingerprint": "",
                    "llmAdvisorExperimentFingerprint": "",
                    "experimentVariant": variant,
                    "experimentGeneration": generation,
                    "parentArtifactSha256": parent,
                    "failures": 1,
                    "consecutiveFailures": 1,
                    "successes": 0,
                    "lastOutcome": outcome,
                    "lastReason": reason,
                    "generationAttemptObserved": True,
                    "executionObserved": True,
                    "causalExerciseObserved": True,
                }
                serialized = json.dumps(item, ensure_ascii=True).lower()
                if any(marker in serialized for marker in PRIVATE_MARKERS):
                    stats["unsafe"] += 1
                    continue
                entries.append(item)
                stats["retained"] += 1
    return entries, stats


def merge_parallel_run(
    current: dict[str, Any],
    artifact_pairs: list[tuple[dict[str, Any], dict[str, Any]]],
    *,
    run_id: str,
    source_sha: str,
) -> tuple[dict[str, Any], dict[str, int]]:
    if not artifact_pairs or len(artifact_pairs) > 8 or not re.fullmatch(r"[0-9]{5,20}", run_id) or not GIT_SHA.fullmatch(source_sha):
        raise ValueError("invalid bounded completed parallel run")
    all_entries: list[dict[str, Any]] = []
    eligible: set[str] = set()
    all_selected: set[str] = set()
    totals = {"artifacts": 0, "attempts": 0, "executed": 0, "retained": 0, "unsafe": 0, "processed": 0,
              "causal_unexercised": 0, "causal_unknown": 0}
    for audit, proof in artifact_pairs:
        selected = {canonical(v) for v in audit.get("selectedProviders") or []}
        if selected & all_selected:
            raise ValueError("duplicate or overlapping parallel batch")
        all_selected.update(selected)
        rows, stats = audit_negatives(audit, proof, run_id=run_id, source_sha=source_sha)
        all_entries.extend(rows)
        eligible.update(selected)
        totals["artifacts"] += 1
        for name in stats:
            totals[name] += stats[name]
    merged, applied = merge_memory(current, {"schemaVersion": 1, "entries": all_entries}, eligible)
    return merged, {**totals, **applied, "eligible": len(eligible)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--current", type=Path, required=True)
    parser.add_argument("--artifact-directory", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    pairs = []
    # Artifacts may contain flat ZIP roots or a historic automation/ prefix.
    for path in sorted(args.artifact_directory.glob("**/provider-brain-audit-44-wave.json")):
        candidates = [path.with_name("provider-repair-fast-targeted.json")]
        if path.parent.name == "automation":
            candidates.append(path.parent.parent / "provider-repair-fast-targeted.json")
        proof = next((p for p in candidates if p.is_file()), None)
        if proof is not None:
            pairs.append((read(path), read(proof)))
    if not pairs:
        print("FIELD_BRAIN_PARALLEL_NEGATIVE_IMPORT skipped=no-source-paired-audit")
        return 0
    current = read(args.current)
    merged, stats = merge_parallel_run(current, pairs, run_id=args.run_id, source_sha=args.source_sha.lower())
    if merged != current:
        args.current.write_text(json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("FIELD_BRAIN_PARALLEL_NEGATIVE_IMPORT " + " ".join(f"{key}={value}" for key, value in stats.items()) + " publication_authority=false replay_authority=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
