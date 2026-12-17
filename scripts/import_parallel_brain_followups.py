#!/usr/bin/env python3
"""Carry exact-source executed player causal successors into the Learning owner.

Fast+Deep wave JSON already retains a sanitized learningPreferredHandoffs map.
Previously LEARN imported only generic Fast summaries and negative outcomes,
discarding the source-observed *next executable hypothesis* on every parallel
run. These preferences are hypotheses, never success or publication authority.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any, Callable

from brain_causal_followup import sanitize_followup_metadata
from import_parallel_brain_negatives import audit_negatives, canonical, HEX, GIT_SHA, read
from provider_repair_learn_handoff_v1 import current_sha256, merge_summary

ROOT = Path(__file__).resolve().parents[1]
SAFE_RUN = re.compile(r"[A-Za-z0-9._-]{1,96}\Z")


def source_followup_summary(
    audit: dict[str, Any],
    proof: dict[str, Any],
    fast: dict[str, Any],
    *,
    run_id: str,
    source_sha: str,
    current_digest_of: Callable[[str], str],
) -> dict[str, Any]:
    executed, _ = audit_negatives(audit, proof, run_id=run_id, source_sha=source_sha)
    processed = {canonical(x) for x in audit.get("processedProviders") or []}
    handoff_owned = {canonical(x) for x in audit.get("learningHandoffProviders") or []}
    raw_hints = audit.get("learningPreferredHandoffs")
    hints = raw_hints if isinstance(raw_hints, dict) else {}
    selected = {canonical(x) for x in audit.get("selectedProviders") or []}
    fast_selected = {canonical(x) for x in fast.get("targetedProviders") or []}
    census_id = str(fast.get("sourceCensusRunId") or "")
    census_sha = str(fast.get("sourceCensusSha") or "").lower()
    if (
        fast_selected != selected
        or fast.get("targetedProviderCount") != len(selected)
        or not SAFE_RUN.fullmatch(census_id)
        or not GIT_SHA.fullmatch(census_sha)
    ):
        raise ValueError("Fast/source census provenance mismatch")
    attempted_profiles: dict[str, set[str]] = {}
    executed_parents: dict[str, set[str]] = {}
    for entry in executed:
        provider = canonical(entry.get("providerId"))
        attempted_profiles.setdefault(provider, set()).add(str(entry.get("profile") or ""))
        executed_parents.setdefault(provider, set()).add(str(entry.get("parentArtifactSha256") or ""))
    already_accepted = {
        canonical(x.get("provider"))
        for x in audit.get("acceptedRepairs") or []
        if isinstance(x, dict)
    }
    selected_hints: dict[str, dict[str, Any]] = {}
    parent_map: dict[str, str] = {}
    for provider, raw in sorted(hints.items()):
        provider = canonical(provider)
        if (
            provider not in processed or provider not in handoff_owned
            or provider in already_accepted
            or provider not in executed_parents
            or len(executed_parents[provider]) != 1
        ):
            continue
        parent = next(iter(executed_parents[provider]))
        if not HEX.fullmatch(parent) or current_digest_of(provider) != parent:
            # The *last published JS* is authoritative. Never transplant a
            # historical child into a different current provider program.
            continue
        safe = sanitize_followup_metadata(raw)
        successor = str(safe.get("profile") or "")
        if not successor or successor in attempted_profiles.get(provider, set()):
            continue
        source_parent = str(safe.get("sourceParentSha256") or "")
        source_child = str(safe.get("sourceChildSha256") or "")
        source_round = safe.get("sourceChildRound")
        if source_parent or source_child:
            # Only preserve an exact generated child when the source report
            # proves that generation actually occurred from published bytes.
            generated = any(
                isinstance(event, dict)
                and event.get("phase") == "attempts"
                and event.get("status") == "generated"
                and canonical(event.get("provider")) == provider
                and str(event.get("parentSha256") or "") == parent
                and str(event.get("repairSha256") or "") == source_child
                and event.get("round") == source_round
                for wave in audit.get("waves") or []
                if isinstance(wave, dict)
                for batch in wave.get("batches") or []
                if isinstance(batch, dict)
                for event in (batch.get("brain") or {}).get("attemptDiagnostics") or []
            )
            if source_parent != parent or not HEX.fullmatch(source_child) or not generated:
                # The recommendation may still be a non-executable prior,
                # but it must never impersonate a source-pinned child.
                for field in ("sourceParentSha256", "sourceChildSha256", "sourceChildRound",
                              "sourceObservedRequestRecipes", "sourceFailureClass",
                              "sourceExperimentVariant", "sourceExperimentGeneration",
                              "sourceTargetCategories", "sourceNegativeMemoryMatches"):
                    safe.pop(field, None)
        selected_hints[provider] = safe
        parent_map[provider] = parent
    return {
        "selectedProviders": sorted(selected_hints),
        "validatedProviders": [],
        "learnHandoffProviders": sorted(selected_hints),
        "brainDeferredLearningProviders": sorted(selected_hints),
        "brainRemainingProviders": [],
        "brainLearningPreferredHandoffs": selected_hints,
        "brainObservedInitialParentSha256ByProvider": parent_map,
        "sourceCensusRunId": census_id,
        "sourceCensusSha": census_sha,
        "maxAttemptsPerTask": fast.get("maxAttemptsPerTask"),
        "publicationAllowed": False,
    }


def merge_parallel_followups(
    registry: dict[str, Any],
    triples: list[tuple[dict[str, Any], dict[str, Any], dict[str, Any]]],
    *,
    run_id: str,
    source_sha: str,
    root: Path = ROOT,
    current_digest_of: Callable[[str], str] | None = None,
) -> tuple[dict[str, Any], dict[str, int]]:
    if not 1 <= len(triples) <= 8 or not re.fullmatch(r"[0-9]{5,20}", run_id) or not GIT_SHA.fullmatch(source_sha):
        raise ValueError("invalid bounded source run")
    digest = current_digest_of or (lambda provider: current_sha256(root, provider))
    seen: set[str] = set()
    merged = registry
    counts = {"artifacts": 0, "sourceQualifiedPreferred": 0, "sourceCurrentPreferred": 0}
    for audit, proof, fast in triples:
        cohort = {canonical(x) for x in audit.get("selectedProviders") or []}
        if seen & cohort:
            raise ValueError("overlapping source cohorts")
        seen.update(cohort)
        summary = source_followup_summary(
            audit, proof, fast, run_id=run_id, source_sha=source_sha,
            current_digest_of=digest,
        )
        counts["artifacts"] += 1
        counts["sourceQualifiedPreferred"] += len(audit.get("learningPreferredHandoffs") or {})
        counts["sourceCurrentPreferred"] += len(summary["selectedProviders"])
        if summary["selectedProviders"]:
            merged = merge_summary(merged, summary, run_id=run_id, root=root)
    return merged, counts


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--artifact-directory", type=Path, required=True)
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--source-sha", required=True)
    args = parser.parse_args()
    triples = []
    for path in sorted(args.artifact_directory.glob("**/provider-brain-audit-44-wave.json")):
        bases = [path.parent, path.parent.parent]
        proof = next((base / "provider-repair-fast-targeted.json" for base in bases
                      if (base / "provider-repair-fast-targeted.json").is_file()), None)
        fast = next((base / "provider-repair-fast-summary.json" for base in bases
                     if (base / "provider-repair-fast-summary.json").is_file()), None)
        if proof and fast:
            triples.append((read(path), read(proof), read(fast)))
    if not triples:
        print("FIELD_BRAIN_PARALLEL_CAUSAL_HANDOFF skipped=no-exact-artifacts")
        return 0
    original = read(args.registry)
    updated, stats = merge_parallel_followups(
        original, triples, run_id=args.run_id, source_sha=args.source_sha.lower()
    )
    if updated != original:
        args.registry.write_text(
            json.dumps(updated, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
    print("FIELD_BRAIN_PARALLEL_CAUSAL_HANDOFF " +
          " ".join(f"{key}={value}" for key,value in stats.items()) +
          " publication_authority=false replay_authority=false")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
