#!/usr/bin/env python3
"""Recreate one source-pinned Fast player-frontier child, never publish it.

Only a deterministic, SHA-identical reconstruction from still-published bytes
can become a Learning sandbox baseline. Network/player proof must be retested.
No provider or manifest production file is written.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable

PROVIDER_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,95}$")
DIGEST = re.compile(r"^[a-f0-9]{64}$")
PROFILE = re.compile(r"^[a-z][a-z0-9_]{0,95}$")


def restore_exact_fast_player_parent(
    stage: Path,
    registry_path: Path,
    provider: str,
    handoff: dict[str, Any],
    *,
    creator: Callable[..., tuple[dict[str, Any] | None, str | None]] | None = None,
) -> dict[str, Any]:
    """Fail closed on stale provenance, bytes drift, or mismatched generated JS."""
    provider = str(provider or "").strip().casefold().replace("_", "-")
    result: dict[str, Any] = {"status": "not_restored", "reason": "unqualified"}
    if not PROVIDER_ID.fullmatch(provider) or not isinstance(handoff, dict):
        return result
    parent_sha = str(handoff.get("sourceProviderArtifactSha256") or "").strip().casefold()
    source_parent = str(handoff.get("preferredSourceParentSha256") or "").strip().casefold()
    child_sha = str(handoff.get("preferredSourceChildSha256") or "").strip().casefold()
    profile = str(handoff.get("preferredSourceProfile") or "").strip().casefold()
    round_number = handoff.get("preferredSourceChildRound")
    source_failure = str(handoff.get("preferredSourceFailureClass") or "").strip().casefold()
    source_variant = handoff.get("preferredSourceExperimentVariant")
    source_generation = handoff.get("preferredSourceExperimentGeneration")
    source_categories = handoff.get("preferredSourceTargetCategories")
    source_negative_matches = handoff.get("preferredSourceNegativeMemoryMatches")
    source_fast_sha = str(handoff.get("sourceFastSha") or "").strip().casefold()
    evolved = str(handoff.get("preferredSourcePostExhaustionStrategyProfile") or "").strip().casefold()
    if not (
        handoff.get("owner") == "LEARN"
        and handoff.get("status") == "pending"
        and handoff.get("sourceLane") == "FAST_REPAIR"
        and handoff.get("reason") in {"brain-strategy-exhausted", "brain-unresolved"}
        and handoff.get("publicationAllowed") is False
        and handoff.get("proofAuthority") is not True
        and handoff.get("nativePlaybackAuthority") is not True
        and handoff.get("preferredProfile") == "external_player_script_request_bootstrap_v1"
        and handoff.get("preferredFailureClass") == "media_extraction_gap"
        and handoff.get("preferredReason") == "player_html_has_unfetched_same_origin_script_resources"
        and DIGEST.fullmatch(parent_sha)
        and source_parent == parent_sha
        and DIGEST.fullmatch(child_sha)
        and child_sha != parent_sha
        and PROFILE.fullmatch(profile)
        and type(round_number) is int and 1 <= round_number <= 5
        and source_failure in {"search_gap", "route_proven_gap", "chain_terminal_gap",
                               "media_extraction_gap", "variant_coverage_gap",
                               "transport_blocked", "unknown_failure"}
        and type(source_variant) is int and 0 <= source_variant <= 4
        and type(source_generation) is int and 1 <= source_generation <= 8
        and isinstance(source_categories, list) and len(source_categories) <= 3
        and all(item in {"movie", "tv", "anime"} for item in source_categories)
        and len(set(source_categories)) == len(source_categories)
        and type(source_negative_matches) is int and 0 <= source_negative_matches <= 10000
        and re.fullmatch(r"[a-f0-9]{40}", str(handoff.get("sourceCensusSha") or ""))
        and str(handoff.get("sourceCensusRunId") or "").strip()
        and re.fullmatch(r"[0-9]+", str(handoff.get("lastRepairRunId") or ""))
        and (not handoff.get("sourceFastSha") or bool(re.fullmatch(r"[a-f0-9]{40}", source_fast_sha)))
    ):
        return result
    if evolved:
        from adaptive_runtime import runtime_repair as adaptive
        if evolved != profile or not adaptive._is_causal_strategy_profile(evolved):
            return {**result, "reason": "unqualified_evolved_source_profile"}
    stage = stage.resolve()
    registry_path = registry_path.resolve()
    if registry_path != stage / "candidates.json" or not registry_path.is_file():
        return {**result, "reason": "invalid_registry"}
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    rows = registry.get("candidates") if isinstance(registry, dict) else None
    if not isinstance(rows, list):
        return {**result, "reason": "invalid_registry"}
    indices = [
        i for i, row in enumerate(rows)
        if isinstance(row, dict)
        and str(row.get("canonical_id") or row.get("upstream_id") or "").strip().casefold().replace("_", "-") == provider
    ]
    if len(indices) != 1:
        return {**result, "reason": "provider_scope_mismatch"}
    index = indices[0]
    published = rows[index]
    local = str(published.get("local_path") or "")
    original = (stage / local).resolve()
    try:
        original.relative_to((stage / "providers").resolve())
    except ValueError:
        return {**result, "reason": "unsafe_parent_path"}
    if not original.is_file():
        return {**result, "reason": "missing_published_bytes"}
    observed = hashlib.sha256(original.read_bytes()).hexdigest()
    if observed != parent_sha or str(published.get("sha256") or "").casefold() != observed:
        return {**result, "reason": "published_byte_drift"}
    if creator is None:
        # The production Fast runner deliberately puts the adaptive runtime
        # BEFORE the base runtime on sys.path. Calling only the base creator
        # returned structural_profile_made_no_change on both real sources.
        from adaptive_runtime.runtime_repair import create_repair_candidate
        creator = create_repair_candidate
    candidate_for_create = copy.deepcopy(published)
    if "preferredSourceObservedRequestRecipes" in handoff:
        from fast_child_observation_context import safe_observation_recipes
        raw_recipes = handoff["preferredSourceObservedRequestRecipes"]
        from adaptive_runtime import runtime_repair as adaptive
        safe_recipes = safe_observation_recipes(
            raw_recipes,
            owned_hosts=adaptive.provider_owned_observation_origins(published),
        )
        if not safe_recipes:
            return {**result, "reason": "unsafe_observation_recipe_context"}
        candidate_for_create["brain_observed_request_recipes"] = safe_recipes
    candidate_for_create["brain_repair_plan"] = {
        "providerId": provider,
        "parentArtifactSha256": parent_sha,
        "action": "probe-targeted-repair",
        "allowedProfiles": [profile],
        "failureClass": source_failure,
        "experimentVariant": source_variant,
        "experimentGeneration": source_generation,
        "targetCategories": list(source_categories),
        "negativeMemoryMatches": source_negative_matches,
        "postExhaustionStrategyProfile": evolved,
    }
    # Fast children can depend on the source run's committed Census/Brain priors.
    # Replay immutable committed JSON only, never private request recipes.
    # An exact child SHA match and fresh sandbox baseline are still mandatory.
    if source_fast_sha:
        root = Path(__file__).resolve().parents[1]
        # Reconstruct the *generator inputs*, not just its history. Targeted
        # Learning's runtime-profile preparation rewrites provider-overrides.json
        # before Fast replay. Its current overrides are NOT the Fast source
        # configuration, and can silently alter generated JS despite matching
        # parent/profile/round provenance.
        paths = ("automation/brain-repair-experience.json",
                 "automation/provider-census-status.json",
                 "provider-overrides.json",
                 "scripts/provider_patches/adaptive_runtime_recovery_v5.py",
                 "scripts/adaptive_runtime/runtime_recovery_generator.py")
        try:
            subprocess.run(
                ["git", "merge-base", "--is-ancestor", source_fast_sha, "HEAD"],
                cwd=root, check=True, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, timeout=15,
            )
            with tempfile.TemporaryDirectory(prefix="brain-fast-source-") as directory:
                inputs = {}
                for relative in paths:
                    contents = subprocess.run(
                        ["git", "show", f"{source_fast_sha}:{relative}"],
                        cwd=root, capture_output=True, check=True, timeout=20,
                    ).stdout
                    # Retain exact relative source hierarchy: the historic
                    # patch compiler resolves its generator from __file__.
                    target = Path(directory) / relative
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(contents)
                    inputs[relative] = target
                old_status = json.loads(
                    inputs["automation/provider-census-status.json"].read_text(encoding="utf-8")
                )
                if (
                    not isinstance(old_status, dict)
                    or str(old_status.get("runId") or "") != str(handoff.get("sourceCensusRunId") or "")
                    or str(old_status.get("triggerSha") or "").casefold()
                       != str(handoff.get("sourceCensusSha") or "").casefold()
                ):
                    return {**result, "reason": "historical_census_source_mismatch"}
                from adaptive_runtime import runtime_repair as adaptive
                old_experience = adaptive.EXPERIENCE_PATH
                old_census = adaptive.CENSUS_STATUS_PATH
                old_load_overrides = adaptive.load_overrides
                old_patch_source = adaptive.SOURCE_PINNED_PATCH_SCRIPT_PATH
                # Only the internally invoked no-argument loader is source-
                # pinned. Explicit-path consumers keep their normal semantics.
                # This transient override is restored even on exceptions.
                def historical_overrides(path=None):
                    return old_load_overrides(
                        inputs["provider-overrides.json"] if path is None else path
                    )
                adaptive.EXPERIENCE_PATH = inputs["automation/brain-repair-experience.json"]
                adaptive.CENSUS_STATUS_PATH = inputs["automation/provider-census-status.json"]
                adaptive.load_overrides = historical_overrides
                adaptive.SOURCE_PINNED_PATCH_SCRIPT_PATH = inputs[
                    "scripts/provider_patches/adaptive_runtime_recovery_v5.py"
                ]
                try:
                    generated, reason = creator(stage, candidate_for_create, profile, round_number)
                finally:
                    adaptive.SOURCE_PINNED_PATCH_SCRIPT_PATH = old_patch_source
                    adaptive.load_overrides = old_load_overrides
                    adaptive.EXPERIENCE_PATH = old_experience
                    adaptive.CENSUS_STATUS_PATH = old_census
        except (OSError, ValueError, json.JSONDecodeError,
                subprocess.CalledProcessError, subprocess.TimeoutExpired):
            return {**result, "reason": "historical_source_unavailable"}
    else:
        generated, reason = creator(stage, candidate_for_create, profile, round_number)
    if not isinstance(generated, dict):
        # Expose only a known execution failure class, never exception content
        # (which could contain private request fields or provider addresses).
        category = str(reason or "").split(":", 1)[0].strip().casefold()
        safe_categories = {"structural_profile_made_no_change",
                           "patch_exception", "missing_parent_artifact",
                           "artifact_validation_failed", "unsafe_parent_path"}
        safe_reason = category if category in safe_categories else "unknown"
        return {**result, "reason": "generation_unavailable:" + safe_reason}
    generated_local = (stage / str(generated.get("local_path") or "")).resolve()
    try:
        generated_local.relative_to((stage / "providers" / "runtime-repairs").resolve())
        safe_to_delete = generated_local != original
    except ValueError:
        safe_to_delete = False
    def reject(why: str) -> dict[str, Any]:
        if safe_to_delete and generated_local.is_file():
            generated_local.unlink()
        return {**result, "reason": why}
    if not safe_to_delete or not generated_local.is_file():
        return reject("unsafe_generated_path")
    actual_child = hashlib.sha256(generated_local.read_bytes()).hexdigest()
    provenance = generated.get("runtime_repair")
    if not isinstance(provenance, dict):
        return reject("missing_generated_provenance")
    generated_sha_match = (
        actual_child == child_sha and
        str(generated.get("sha256") or "").casefold() == child_sha
    )
    parent_match = str(provenance.get("parent_sha256") or "").casefold() == parent_sha
    profile_match = (
        str(provenance.get("profile") or "").casefold() == profile
        or (
            profile == "adaptive_runtime_recovery"
            and str(provenance.get("profile") or "") == ""
            and provenance.get("strategy") == profile
        )
    )
    round_match = provenance.get("round") == round_number
    provider_match = (
        str(generated.get("canonical_id") or generated.get("upstream_id") or "")
        .casefold().replace("_", "-") == provider
    )
    if (not generated_sha_match or not parent_match or not profile_match
            or not round_match or not provider_match
            or generated.get("provider_base_change_authorized") is True):
        # Expose only content SHA and enum-like validity bits; never leak
        # generated JS, request URLs, headers or source-specific metadata.
        return {
            **reject("generated_child_sha_or_provenance_mismatch"),
            "observedChildSha256": actual_child,
            "generatedShaMatchesExpected": generated_sha_match,
            "parentProvenanceMatches": parent_match,
            "profileProvenanceMatches": profile_match,
            "roundProvenanceMatches": round_match,
            "providerProvenanceMatches": provider_match,
        }
    child = copy.deepcopy(generated)
    child["key"] = published.get("key")
    child["learning_exact_fast_parent"] = {
        "sourceRunId": str(handoff.get("lastRepairRunId")),
        "sourceChildSha256": child_sha,
        "sourceParentSha256": parent_sha,
        "sourceProfile": profile,
        "sourceFastSha": source_fast_sha,
        "sourcePostExhaustionStrategyProfile": evolved,
        "historicalContextReplayed": bool(source_fast_sha),
        "sourceFailureClass": source_failure,
        "sourceExperimentVariant": source_variant,
        "sourceExperimentGeneration": source_generation,
        "sandboxOnly": True,
        "requiresBaselineRetest": True,
        "proofAuthority": False,
        "publicationAuthority": False,
        "nativePlaybackAuthority": False,
    }
    registry["candidates"][index] = child
    registry_path.write_text(json.dumps(registry, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return {"status": "restored_sandbox_only", "reason": "exact_recreated_child", "provider": provider,
            "parentSha256": parent_sha, "childSha256": child_sha, "requiresBaselineRetest": True,
            "proofAuthority": False, "publicationAuthority": False}
