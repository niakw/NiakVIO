#!/usr/bin/env python3
"""Run the daily Brain learning sandbox.

Routine provider workflows stay conservative and reuse known, validated skills.
The Learning window is intentionally broader: it restores sanitized positive and
negative cross-day memory, observes the whole catalogue, but concentrates
experimental repair hypotheses on one selected provider. The Core diagnosis is
evidence, never authority: Learning may contradict it with independent Lab and
route evidence. This sandbox never publishes directly.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
OVERRIDES = ROOT / "provider-overrides.json"
sys.path.insert(0, str(SCRIPTS))

import run_adaptive_quick_repair as quick  # noqa: E402

FORBIDDEN_EXPLORATION_FAILURES = {
    "healthy",
    "identity_mismatch",
    "runtime_contract_drift",
    "playback_runtime_setup",
    "playback_player_error",
}


def _load_state() -> dict[str, Any]:
    raw = str(os.environ.get("NUVIO_BRAIN_LEARNING_STATE") or "").strip()
    if not raw:
        return {}
    path = Path(raw).resolve()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def _negative_entries(state: dict[str, Any]) -> list[dict[str, Any]]:
    memory = state.get("experimentMemory") if isinstance(state.get("experimentMemory"), dict) else {}
    rows = memory.get("entries") if isinstance(memory.get("entries"), list) else []
    out: list[dict[str, Any]] = []
    post_g5 = set(getattr(quick.brain, "POST_EXHAUSTION_STRATEGY_PROFILES", set()))
    for row in rows:
        if not isinstance(row, dict):
            continue
        profile = str(row.get("profile") or "").strip()
        # Keep Learning's suppression view consistent with the planner and
        # persistent-memory migration. Legacy runs could mark a newly planned
        # evolved strategy profile_unavailable before any candidate bytes were
        # generated. Such rows must not suppress the very strategy that still
        # needs its first real execution.
        # An unavailable profile never produced child bytes, regardless of
        # the legacy executionObserved flag. Keep generation failures as
        # evidence for exact-implementation retry control, not execution.
        if profile in post_g5 and str(row.get("lastOutcome") or "").strip().casefold() == "profile_unavailable":
            continue
        # Apply the same read-only causal projection as the planner to the
        # sandbox's suppression view; never rewrite persisted Learning history.
        out.append(quick.brain.reproject_legacy_document_player_evidence(row))
    return out


def _norm(value: Any) -> str:
    return str(value or "").strip().casefold()


def _version(candidate: dict[str, Any]) -> str:
    metadata = candidate.get("metadata") if isinstance(candidate.get("metadata"), dict) else {}
    return str(metadata.get("version") or candidate.get("version") or "*").strip() or "*"


def _parent_memory_applies(row: dict[str, Any], candidate: dict[str, Any]) -> bool:
    current_sha = str(
        candidate.get("learning_parent_published_sha256")
        or candidate.get("sha256")
        or ""
    ).strip().casefold()
    current_authority = str(candidate.get("learning_parent_authority") or "").strip().casefold()
    if not current_authority and candidate.get("published_exact_bytes") is True:
        current_authority = "published-exact-current-bytes"
    remembered_sha = str(row.get("parentArtifactSha256") or "").strip().casefold()
    current_valid = bool(re.fullmatch(r"[0-9a-f]{64}", current_sha))
    remembered_valid = bool(re.fullmatch(r"[0-9a-f]{64}", remembered_sha))
    if current_authority == "published-exact-current-bytes" and current_valid:
        return remembered_valid and remembered_sha == current_sha
    if current_valid and remembered_valid:
        return remembered_sha == current_sha
    return True


def _matches(row: dict[str, Any], *, provider_id: str, provider_version: str, signature: str, profile: str) -> bool:
    row_provider = _norm(row.get("providerId"))
    if row_provider != provider_id:
        return False
    row_version = str(row.get("providerVersion") or "*").strip() or "*"
    if row_version not in {"*", provider_version}:
        return False
    if str(row.get("signature") or "") != signature:
        return False
    if str(row.get("profile") or "") != profile:
        return False
    return int(row.get("successes") or 0) == 0


def _negative_failure_count(
    rows: list[dict[str, Any]],
    *,
    candidate: dict[str, Any],
    provider_id: str,
    provider_version: str,
    signature: str,
    profile: str,
    current_profile: str,
    current_fingerprint: str,
) -> int:
    """Count only negatives that apply to the current executable implementation."""
    trustworthy_current = bool(re.fullmatch(r"[0-9a-f]{64}", current_fingerprint))
    values: list[int] = []
    for row in rows:
        if not _matches(
            row,
            provider_id=provider_id,
            provider_version=provider_version,
            signature=signature,
            profile=profile,
        ):
            continue
        if not _parent_memory_applies(row, candidate):
            continue
        causal_exercise = row.get("causalExerciseObserved")
        if not isinstance(causal_exercise, bool):
            causal_exercise = quick.brain.strategy_causal_exercise_observed(
                row.get("profile"),
                row.get("networkExecutionSummary"),
                row.get("networkExecutionDelta"),
            )
        if causal_exercise is False:
            continue
        if profile == current_profile and trustworthy_current:
            remembered = str(row.get("strategyImplementationFingerprint") or "").strip().casefold()
            # A valid different scoped fingerprint is historical evidence for
            # older bytes, not a veto on the current implementation. Missing or
            # malformed legacy provenance remains fail-closed.
            if re.fullmatch(r"[0-9a-f]{64}", remembered) and remembered != current_fingerprint:
                continue
        values.append(int(row.get("consecutiveFailures") or row.get("failures") or 0))
    return max(values or [0])


def _executed_noop_same_implementation(
    rows: list[dict[str, Any]],
    *,
    candidate: dict[str, Any],
    provider_id: str,
    provider_version: str,
    signature: str,
    profile: str,
    current_profile: str,
    current_fingerprint: str,
) -> bool:
    """Skip a genuinely executed, exact-parent no-op without forging a negative.

    Failed causal exercise is not a production-negative strategy verdict.
    Nonetheless rerunning *identical executable bytes* against the same
    published parent and diagnosis cannot gain evidence. New strategy bytes,
    a changed parent or signature remain eligible for a real experiment.
    """
    if profile != current_profile or not re.fullmatch(r"[a-f0-9]{64}", current_fingerprint):
        return False
    parent = str(
        candidate.get("learning_parent_published_sha256")
        or candidate.get("sha256")
        or ""
    ).strip().casefold()
    authority = str(candidate.get("learning_parent_authority") or "").strip().casefold()
    if not re.fullmatch(r"[a-f0-9]{64}", parent):
        return False
    if authority != "published-exact-current-bytes" and candidate.get("published_exact_bytes") is not True:
        return False
    for row in rows:
        if not _matches(
            row,
            provider_id=provider_id,
            provider_version=provider_version,
            signature=signature,
            profile=profile,
        ):
            continue
        if not _parent_memory_applies(row, candidate):
            continue
        if str(row.get("parentArtifactSha256") or "").strip().casefold() != parent:
            continue
        if str(row.get("strategyImplementationFingerprint") or "").strip().casefold() != current_fingerprint:
            continue
        if row.get("executionObserved") is not True or row.get("causalExerciseObserved") is not False:
            continue
        if str(row.get("lastOutcome") or "").strip().casefold() != "executed_inconclusive":
            continue
        evidence = row.get("lastExecutionEvidence")
        summary = row.get("networkExecutionSummary")
        if not isinstance(evidence, dict) or not isinstance(summary, dict):
            continue
        reason = str(evidence.get("explorationReason") or "").strip().casefold()
        if reason not in {
            "exploration_request_amplification_without_frontier",
            "exploration_no_causal_evidence_gain",
        }:
            continue
        if int(summary.get("playerContinuationRequestCount") or 0) > 0:
            continue
        if int(summary.get("playerContinuationExternalRowExecutedCount") or 0) > 0:
            continue
        return True
    return False


def _safe_text(value: Any, limit: int) -> str:
    text = re.sub(r"https?://\S+", "<url>", str(value or ""))
    text = re.sub(
        r"(?i)(token|authorization|cookie|secret)\s*[:=]\s*\S+",
        r"\1=<redacted>",
        text,
    )
    return " ".join(text.split())[:limit]


def _sanitize_skill(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    skill_id = _safe_text(raw.get("id"), 160)
    profile = _safe_text(raw.get("profile"), 96)
    failure_class = _safe_text(raw.get("failureClass") or raw.get("failure_class"), 96)
    if not skill_id or not profile or not failure_class or raw.get("validated") is not True:
        return None
    providers = sorted({
        _norm(value)[:128]
        for value in raw.get("providers") or []
        if _norm(value)
    })[:96]
    actions = [_safe_text(value, 240) for value in raw.get("actions") or [] if _safe_text(value, 240)][:12]
    capabilities = sorted({
        _safe_text(value, 64)
        for value in raw.get("capabilities") or []
        if _safe_text(value, 64)
    })[:24]
    success_count = max(0, int(raw.get("successCount") or 0))
    failure_count = max(0, int(raw.get("failureCount") or 0))
    confidence = float(raw.get("confidence") or 0.0)
    maturity = _safe_text(raw.get("maturity") or "experimental", 32)
    return {
        "id": skill_id,
        "failureClass": failure_class,
        "profile": profile,
        "actions": actions,
        "capabilities": capabilities,
        "providers": providers,
        "successCount": success_count,
        "failureCount": failure_count,
        "validated": True,
        "confidence": max(0.0, min(1.0, confidence)),
        "maturity": maturity if maturity in {"experimental", "candidate", "trusted"} else "experimental",
        "autoApply": bool(raw.get("autoApply")) and maturity == "trusted",
        "lastValidatedMode": _safe_text(raw.get("lastValidatedMode"), 32),
    }


def _restore_positive_skills(state: dict[str, Any]) -> int:
    raw_skills = state.get("learnedSkills")
    if not isinstance(raw_skills, dict) or not OVERRIDES.is_file():
        return 0
    config = json.loads(OVERRIDES.read_text(encoding="utf-8"))
    runtime = config.setdefault("runtime_repair", {})
    current = runtime.setdefault("learned_skills", {})
    if not isinstance(current, dict):
        current = {}
        runtime["learned_skills"] = current
    restored = 0
    rank = {"experimental": 0, "candidate": 1, "trusted": 2}
    for key, raw in raw_skills.items():
        incoming = _sanitize_skill(raw)
        if incoming is None:
            continue
        skill_key = str(key or incoming["id"]).strip()[:192]
        existing = _sanitize_skill(current.get(skill_key))
        if existing is None:
            current[skill_key] = incoming
            restored += 1
            continue
        merged = dict(existing)
        merged["providers"] = sorted(set(existing["providers"]) | set(incoming["providers"]))[:96]
        merged["successCount"] = max(existing["successCount"], incoming["successCount"])
        merged["failureCount"] = max(existing["failureCount"], incoming["failureCount"])
        merged["confidence"] = max(existing["confidence"], incoming["confidence"])
        if rank.get(incoming["maturity"], 0) > rank.get(existing["maturity"], 0):
            merged["maturity"] = incoming["maturity"]
        merged["autoApply"] = bool(
            merged["maturity"] == "trusted"
            and (existing.get("autoApply") or incoming.get("autoApply"))
        )
        if incoming.get("actions"):
            merged["actions"] = incoming["actions"]
        if incoming.get("capabilities"):
            merged["capabilities"] = incoming["capabilities"]
        current[skill_key] = merged
        restored += 1
    OVERRIDES.write_text(json.dumps(config, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return restored


def _exploration_gate(day: str, provider_id: str, signature: str, share: float) -> bool:
    if share <= 0:
        return False
    if share >= 1:
        return True
    token = f"{day}|{provider_id}|{signature}".encode("utf-8")
    bucket = int(hashlib.sha256(token).hexdigest()[:8], 16) / 0xFFFFFFFF
    return bucket < share


def _choose_exploratory_profiles(
    profiles: list[str],
    *,
    day: str,
    provider_id: str,
    signature: str,
    limit: int,
) -> list[str]:
    unique = sorted({str(value) for value in profiles if str(value)})
    ranked = sorted(
        unique,
        key=lambda value: hashlib.sha256(
            f"{day}|{provider_id}|{signature}|{value}".encode("utf-8")
        ).hexdigest(),
    )
    return ranked[:max(0, limit)]


def _arg_value(name: str, default: str = "") -> str:
    args = sys.argv[1:]
    try:
        index = args.index(name)
    except ValueError:
        return default
    if index + 1 >= len(args):
        return default
    return str(args[index + 1])


def _consume_learning_handoff_args(argv: list[str]) -> tuple[list[str], dict[str, str]]:
    """Consume explicit queue -> sandbox causal handoff flags and return planner env."""
    mapping = {
        "--learning-preferred-profile": "NUVIO_BRAIN_LEARNING_PREFERRED_PROFILE",
        "--learning-preferred-failure-class": "NUVIO_BRAIN_LEARNING_PREFERRED_FAILURE_CLASS",
        "--learning-causal-failure-class": "NUVIO_BRAIN_LEARNING_CAUSAL_FAILURE_CLASS",
    }
    passthrough = [argv[0]] if argv else []
    values: dict[str, str] = {}
    index = 1
    while index < len(argv):
        flag = str(argv[index])
        key = mapping.get(flag)
        if key is None:
            passthrough.append(argv[index])
            index += 1
            continue
        if key in values or index + 1 >= len(argv):
            raise ValueError(f"invalid or duplicated Learning handoff flag: {flag}")
        value = str(argv[index + 1] or "").strip().casefold()
        values[key] = value
        index += 2
    profile = values.get("NUVIO_BRAIN_LEARNING_PREFERRED_PROFILE", "")
    failure = values.get("NUVIO_BRAIN_LEARNING_PREFERRED_FAILURE_CLASS", "")
    causal = values.get("NUVIO_BRAIN_LEARNING_CAUSAL_FAILURE_CLASS", "")
    if bool(profile) != bool(failure):
        raise ValueError("Learning preferred strategy requires profile and causal failure class together")
    if profile and not re.fullmatch(r"[a-z][a-z0-9_]*_v[0-9]+", profile):
        raise ValueError("invalid Learning preferred profile")
    for name, value in (("preferred failure", failure), ("causal failure", causal)):
        if value and not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", value):
            raise ValueError(f"invalid Learning {name} class")
    return passthrough, values


def _learning_preferred_plan_locked(plan: dict[str, Any]) -> bool:
    """A planner-selected preferred/fallback executor owns this sandbox attempt."""
    return bool(
        str(plan.get("learningPreferredRequested") or "").strip()
        and (
            plan.get("learningPreferredSelected") is True
            or plan.get("learningPreferredFallbackSelected") is True
        )
    )


def planner_authorized_learning_profiles(
    plan: dict[str, Any],
    routine: list[str],
    broad: list[str],
) -> tuple[list[str], list[str], list[str]]:
    """Intersect exploratory matchers with exact Brain planner authority.

    The routine matcher is Brain-wrapped and normally authorized already.
    The broad/base matcher deliberately ignores the planner; without this
    intersection Learning would request non-allowlisted mutations and the
    generator would reject them as brain_profile_contract_mismatch. Never
    promote a broad match to mutation authority; nor turn an absent/hold plan
    into a runnable experiment. Preserve Brain's original allowed profile
    ordering and all independent negative-memory checks downstream.
    """
    allowed_raw = plan.get("allowedProfiles") if isinstance(plan, dict) else None
    authorized = (
        {value for value in allowed_raw if isinstance(value, str) and value.strip()}
        if isinstance(allowed_raw, list)
        and plan.get("action") == "probe-targeted-repair"
        else set()
    )
    ordinary = [value for value in routine if value in authorized]
    exploratory = [value for value in broad if value in authorized]
    refused = sorted({
        value for value in [*routine, *broad]
        if isinstance(value, str) and value and value not in authorized
    })
    return ordinary, exploratory, refused


def _learning_quick_argv(argv: list[str]) -> list[str]:
    """Give Learning a bounded multi-step sandbox without changing production authority."""
    out = list(argv)
    if "--max-rounds" not in out:
        out.extend(["--max-rounds", "3"])
    return out


def main() -> int:
    passthrough_argv, handoff_env = _consume_learning_handoff_args(list(sys.argv))
    sys.argv[:] = passthrough_argv
    for key, value in handoff_env.items():
        os.environ[key] = value
    if handoff_env:
        print(
            "FIELD_BRAIN_LEARNING_HANDOFF_TRANSPORT "
            f"preferred={handoff_env.get('NUVIO_BRAIN_LEARNING_PREFERRED_PROFILE') or 'none'} "
            f"failure={handoff_env.get('NUVIO_BRAIN_LEARNING_PREFERRED_FAILURE_CLASS') or 'none'} "
            f"causal={handoff_env.get('NUVIO_BRAIN_LEARNING_CAUSAL_FAILURE_CLASS') or 'none'} "
            "transport=argv proof_authority=false",
            file=sys.stderr,
        )
    state = _load_state()
    negative = _negative_entries(state)
    restored_skills = _restore_positive_skills(state)
    policy = quick.brain.policy()
    lab = policy.get("learningLab") if isinstance(policy.get("learningLab"), dict) else {}
    threshold = max(1, int(lab.get("maxRepeatedFailedProfile") or 2))
    exploration_share = max(0.0, min(1.0, float(lab.get("explorationShare") or 0.35)))
    configured_limit = lab.get("maxExploratoryProfilesPerProvider")
    exploration_limit = max(1, int(configured_limit)) if configured_limit not in {None, "", 0} else 10000
    day = datetime.now(timezone.utc).date().isoformat()
    target_provider = _norm(os.environ.get("NUVIO_BRAIN_TARGET_PROVIDER"))
    routine_matcher = quick._brain_matching_profiles
    broad_matcher = quick._base_matching_profiles
    counters = {"exploredProviders": 0, "exploratoryProfiles": 0, "suppressedProfiles": 0}

    def learning_matching(candidate: dict[str, Any], result: dict[str, Any], source_text: str, config: dict[str, Any] | None = None) -> list[str]:
        routine = list(routine_matcher(candidate, result, source_text, config))
        broad = list(broad_matcher(candidate, result, source_text, config))
        key = str(candidate.get("key") or "")
        parent_key = str((candidate.get("runtime_repair") or {}).get("parent_key") or "")
        plan_key = parent_key or key
        plan = quick.brain.PLANS.get(plan_key) or {}
        provider_id = _norm(plan.get("providerId") or candidate.get("canonical_id") or candidate.get("upstream_id"))
        if target_provider and provider_id != target_provider:
            plan["learningTargetSkipped"] = True
            return []
        routine, broad, off_contract = planner_authorized_learning_profiles(
            plan, routine, broad,
        )
        if off_contract:
            # Exclude only the unauthorized experiment, not the whole family.
            # This is evidence for Brain planner/selector misalignment and
            # never executable permission for these profiles.
            plan["learningOffContractProfiles"] = off_contract[:16]
            print(
                "FIELD_BRAIN_LEARNING_PROFILE_AUTHORITY "
                f"provider={provider_id or 'unknown'} "
                f"off_contract={len(off_contract)} "
                f"authorized={len(set(routine + broad))} "
                "generated_unauthorized=0 publication=false",
                file=sys.stderr,
            )
        provider_version = _version(candidate)
        signature = str(plan.get("signature") or plan.get("failureClass") or "unknown_failure")
        failure_class = str(plan.get("failureClass") or "unknown_failure")
        suppressed: set[str] = set()
        current_profile = str(plan.get("postExhaustionStrategyProfile") or "").strip()
        current_fingerprint = str(plan.get("strategyImplementationFingerprint") or "").strip().casefold()

        for profile in sorted(set(routine + broad)):
            failures = _negative_failure_count(
                negative,
                candidate=candidate,
                provider_id=provider_id,
                provider_version=provider_version,
                signature=signature,
                profile=profile,
                current_profile=current_profile,
                current_fingerprint=current_fingerprint,
            )
            noop_same_bytes = _executed_noop_same_implementation(
                negative,
                candidate=candidate,
                provider_id=provider_id,
                provider_version=provider_version,
                signature=signature,
                profile=profile,
                current_profile=current_profile,
                current_fingerprint=current_fingerprint,
            )
            if failures >= threshold or noop_same_bytes:
                suppressed.add(profile)
                if noop_same_bytes:
                    plan["learningNoopProfiles"] = sorted(set([
                        *(plan.get("learningNoopProfiles") or []), profile,
                    ]))

        kept = [profile for profile in routine if profile not in suppressed]
        if suppressed:
            counters["suppressedProfiles"] += len(suppressed)
            plan["suppressedProfiles"] = sorted(set([*(plan.get("suppressedProfiles") or []), *suppressed]))
            plan["negativeMemoryApplied"] = True

        if _learning_preferred_plan_locked(plan):
            # The causal successor selected by the planner is a one-shot
            # experiment. Do not dilute it with broad sandbox exploration
            # before its exact implementation has actually executed.
            plan["learningExplorationApplied"] = False
            plan["learningExploratoryProfiles"] = []
            if routine and not kept:
                plan["action"] = "collect-more-evidence"
                plan["exitReason"] = "sandbox_repeated_failed_preferred_profile"
            return list(dict.fromkeys(kept))

        exploratory_pool = [
            profile for profile in broad
            if profile not in set(routine) and profile not in suppressed
        ]
        can_explore = (
            failure_class not in FORBIDDEN_EXPLORATION_FAILURES
            and bool(exploratory_pool)
            and (
                (target_provider and provider_id == target_provider)
                or exploration_share >= 1.0
                or _exploration_gate(day, provider_id, signature, exploration_share)
            )
        )
        if can_explore:
            chosen = _choose_exploratory_profiles(
                exploratory_pool,
                day=day,
                provider_id=provider_id,
                signature=signature,
                limit=exploration_limit,
            )
            if chosen:
                kept.extend(chosen)
                counters["exploredProviders"] += 1
                counters["exploratoryProfiles"] += len(chosen)
                plan["learningExplorationApplied"] = True
                plan["learningExploratoryProfiles"] = chosen
                plan["learningExplorationDay"] = day

        if routine and not kept:
            plan["action"] = "collect-more-evidence"
            plan["exitReason"] = "sandbox_repeated_failed_profile"
        return list(dict.fromkeys(kept))

    quick._brain_matching_profiles = learning_matching
    old_planner_mode = os.environ.get("NUVIO_BRAIN_PLANNER_MODE")
    old_chain = os.environ.get("NUVIO_BRAIN_EXPLORATION_CHAIN")
    old_argv = list(sys.argv)
    os.environ["NUVIO_BRAIN_PLANNER_MODE"] = "learning"
    # This flag is consumed directly by deep_repair_loop to retain sandbox-only
    # progress between rounds. brain_repair_runtime deliberately reports the
    # production exploration bit as false while planner mode is "learning", so
    # this never grants FORCE/publication authority.
    os.environ["NUVIO_BRAIN_EXPLORATION_CHAIN"] = "1"
    sys.argv = _learning_quick_argv(sys.argv)
    print(
        "FIELD_BRAIN_LEARNING_MODE "
        f"negative_entries={len(negative)} restored_skills={restored_skills} "
        f"target_provider={target_provider or 'none'} exploration_share={exploration_share:.2f} "
        f"exploration_limit={exploration_limit} day={day}",
        file=sys.stderr,
    )
    try:
        rc = int(quick.main())
    finally:
        quick._brain_matching_profiles = routine_matcher
        sys.argv = old_argv
        if old_chain is None:
            os.environ.pop("NUVIO_BRAIN_EXPLORATION_CHAIN", None)
        else:
            os.environ["NUVIO_BRAIN_EXPLORATION_CHAIN"] = old_chain
        if old_planner_mode is None:
            os.environ.pop("NUVIO_BRAIN_PLANNER_MODE", None)
        else:
            os.environ["NUVIO_BRAIN_PLANNER_MODE"] = old_planner_mode
    print(
        "FIELD_BRAIN_EXPLORATION "
        f"providers={counters['exploredProviders']} profiles={counters['exploratoryProfiles']} "
        f"suppressed={counters['suppressedProfiles']}",
        file=sys.stderr,
    )
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
