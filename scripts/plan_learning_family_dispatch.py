#!/usr/bin/env python3
"""Plan bounded parallel Brain Learning cohorts from already-eligible providers.

This is a scheduling-only layer. provider_learning_dispatch_gate.py remains the
causal authority deciding which providers have a genuinely new strategy. This
planner chooses bounded cohorts per current repair family so independent
families can run in separate Learning workflows.

Fan-out is progressive: an unproven family dispatches one oracle only; one
validated family prior opens a small transfer-validation cohort; broad sibling
fan-out is allowed only after durable Learning marks the exact family prior
trusted. This prevents an unproven hypothesis from burning the whole family
budget while preserving fast propagation after a real transferable success.

It never grants mutation, proof, publication, or success authority.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def load(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        raise ValueError("Invalid planner input: readable UTF-8 JSON object required") from None
    if not isinstance(value, dict):
        raise ValueError("Invalid planner input: readable UTF-8 JSON object required")
    return value


def _timestamp_rank(value: object) -> float:
    text = str(value or "").strip()
    if not text:
        return 0.0
    try:
        parsed = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return 0.0
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return max(0.0, parsed.timestamp())


def learning_recency(memory: dict[str, Any]) -> tuple[dict[str, float], dict[str, str]]:
    latest_epoch: dict[str, float] = {}
    latest_text: dict[str, str] = {}
    experiment = memory.get("experimentMemory")
    if isinstance(experiment, dict):
        entries = experiment.get("entries") or []
    else:
        entries = memory.get("entries") or []
    for row in entries:
        if not isinstance(row, dict):
            continue
        provider = canon(row.get("providerId"))
        if not provider:
            continue
        raw = str(row.get("lastSeenAt") or "").strip()
        rank = _timestamp_rank(raw)
        if rank >= latest_epoch.get(provider, 0.0):
            latest_epoch[provider] = rank
            if raw:
                latest_text[provider] = raw

    queue = memory.get("learningQueue")
    if isinstance(queue, dict):
        state = queue.get("providerState")
        if isinstance(state, dict):
            for raw_provider, row in state.items():
                provider = canon(raw_provider)
                if not provider or not isinstance(row, dict):
                    continue
                raw = str(row.get("lastAttemptAt") or "").strip()
                rank = _timestamp_rank(raw)
                if rank >= latest_epoch.get(provider, 0.0):
                    latest_epoch[provider] = rank
                    if raw:
                        latest_text[provider] = raw
    return latest_epoch, latest_text


def validated_skill_numbers(raw: dict[str, Any]) -> tuple[int, int, float] | None:
    """Reject malformed evidence rather than upgrading it to trusted confidence."""
    successes = raw.get("successCount", 0)
    failures = raw.get("failureCount", 0)
    if type(successes) is not int or type(failures) is not int or successes <= 0 or failures < 0:
        return None
    total = successes + failures
    value = raw.get("confidence")
    if value is None:
        confidence = successes / total
    elif type(value) in (int, float):
        try:
            confidence = float(value)
        except OverflowError:
            return None
    else:
        return None
    if not math.isfinite(confidence) or not 0.0 <= confidence <= 1.0:
        return None
    return successes, failures, confidence


def family_transfer_state(
    memory: dict[str, Any],
    family_key: str,
    capability_strategy: str,
) -> dict[str, Any]:
    """Return bounded fan-out authority from exact durable family skill memory."""
    skills = memory.get("learnedSkills") if isinstance(memory, dict) else None
    if not isinstance(skills, dict) or not family_key:
        return {"mode": "oracle-only", "successCount": 0, "failureCount": 0, "confidence": 0.0}

    family_hash = hashlib.sha256(family_key.encode("utf-8")).hexdigest()[:16]
    strategy = canon(capability_strategy)
    matches: list[dict[str, Any]] = []
    for raw in skills.values():
        if not isinstance(raw, dict):
            continue
        if raw.get("validated") is not True or raw.get("familyPriorOnly") is not True:
            continue
        if str(raw.get("familyKeyHash") or "") != family_hash:
            continue
        strategies = {
            canon(value)
            for value in raw.get("capabilityStrategies") or []
            if canon(value)
        }
        if strategy and strategy not in {"unknown", "provider-local"} and strategy not in strategies:
            continue
        numbers = validated_skill_numbers(raw)
        if numbers is None:
            continue
        successes, failures, confidence = numbers
        matches.append({
            "successCount": successes,
            "failureCount": failures,
            "confidence": confidence,
            "maturity": str(raw.get("maturity") or "").strip().casefold(),
        })

    if not matches:
        return {"mode": "oracle-only", "successCount": 0, "failureCount": 0, "confidence": 0.0}

    best = max(
        matches,
        key=lambda row: (
            row["maturity"] == "trusted",
            row["successCount"],
            row["confidence"],
            -row["failureCount"],
        ),
    )
    if best["maturity"] == "trusted" and best["confidence"] >= 0.8:
        mode = "trusted-fanout"
    elif best["confidence"] >= 0.5:
        mode = "validation-fanout"
    else:
        mode = "oracle-only"
    return {"mode": mode, **best}


def evidence_rank(row: dict[str, Any]) -> int:
    values = [
        str(value or "").split("=", 1)[-1].strip().casefold()
        for value in row.get("evidenceDepth") or []
    ]
    if "chain_reached" in values:
        return 0
    if "lookup_only" in values:
        return 1
    if values and all(value == "none" for value in values):
        return 3
    return 2


def status_rank(row: dict[str, Any]) -> int:
    status = str(row.get("status") or "").strip().upper()
    return {
        "CANDIDATE OK": 0,
        "REGRESSION PROVIDER": 1,
        "CHAIN REACHED": 2,
        "NO PROOF": 3,
        "PROVIDER NETWORK BLOCKED": 4,
    }.get(status, 5)


# A causal-family split is scheduling only, and the input originates from the
# exact executed Repair -> Learning selector, not arbitrary catalogue grouping.
# Never split a family on request counters or a non-executable plan label.
_CANDIDATE_PLAYER_SUCCESSORS = frozenset({
    "document_request_contract_mining_v2",
    "external_player_script_request_bootstrap_v1",
    "player_response_continuation_v1",
})
_CAUSAL_SOURCE_PROFILES = frozenset({
    "search_contract_inference_v1",
    "search_response_route_binding_v1",
    "proven_route_terminal_traversal_v1",
    "identity_alias_search_traversal_v1",
    "chain_terminal_extractor_v1",
    "adaptive_runtime_recovery",
    "external_player_script_request_bootstrap_v1",
    "player_response_continuation_v1",
})


def selected_causal_methods(
    selection: dict[str, Any] | None, eligible: list[str],
) -> dict[str, tuple[str, str, str]]:
    """Read allowlisted causal *selection* metadata, never grant proof authority.

    The upstream Learning dispatch gate creates these fields only after its
    matching executed child SHA/round/profile check. Unauthenticated generic
    plans and malformed fields do not partition a family.
    """
    if not isinstance(selection, dict) or type(selection.get("schemaVersion")) is not int:
        return {}
    allowed = set(eligible)
    out: dict[str, tuple[str, str, str]] = {}
    raw = selection.get("eligible")
    if not isinstance(raw, list):
        return out
    for row in raw[:128]:
        if not isinstance(row, dict):
            continue
        provider = canon(row.get("provider"))
        fingerprint = str(row.get("fingerprint") or "").strip().casefold()
        failure = str(row.get("executedCausalFailureClass") or "").strip().casefold()
        source = str(row.get("executedCausalSourceProfile") or "").strip().casefold()
        successor = str(row.get("executedCausalSuccessorProfile") or "").strip().casefold()
        if (provider not in allowed or provider in out
                or len(fingerprint) != 64 or any(ch not in "0123456789abcdef" for ch in fingerprint)
                or failure != "media_extraction_gap"
                or source not in _CAUSAL_SOURCE_PROFILES
                or successor not in _CANDIDATE_PLAYER_SUCCESSORS):
            continue
        out[provider] = (failure, source, successor)
    return out


def plan(
    providers: list[str],
    batch_plan: dict[str, Any],
    status: dict[str, Any],
    *,
    max_cohorts: int = 8,
    max_family_providers: int = 8,
    learning_memory: dict[str, Any] | None = None,
    learning_selection: dict[str, Any] | None = None,
    isolate_unverified: bool = False,
    exclude_providers: list[str] | None = None,
) -> dict[str, Any]:
    excluded = {canon(value) for value in (exclude_providers or []) if canon(value)}
    eligible = []
    seen: set[str] = set()
    for value in providers:
        provider = canon(value)
        if provider and provider not in seen and provider not in excluded:
            eligible.append(provider)
            seen.add(provider)

    by_provider = {
        canon(row.get("provider")): row
        for row in status.get("providers") or []
        if isinstance(row, dict) and canon(row.get("provider"))
    }
    current_run = str(status.get("runId") or "")
    plan_run = str(batch_plan.get("sourceRunId") or "")
    plan_current = bool(current_run and current_run == plan_run)

    group_by_provider: dict[str, dict[str, Any]] = {}
    if plan_current:
        for raw in batch_plan.get("groups") or []:
            if not isinstance(raw, dict):
                continue
            family = {
                "groupId": str(raw.get("groupId") or ""),
                "repairScope": canon(raw.get("repairScope")) or "unknown",
                "capabilityStrategy": canon(raw.get("capabilityStrategy")) or "unknown",
                "runtimeFamilySignature": canon(raw.get("runtimeFamilySignature")) or "unknown",
            }
            for value in raw.get("providers") or []:
                provider = canon(value)
                if provider and provider not in group_by_provider:
                    group_by_provider[provider] = family

    # Only current, exact-census family groupings may be divided by a
    # source-executed causal method. A stale plan already isolates providers.
    causal_methods = (
        selected_causal_methods(learning_selection, eligible)
        if plan_current else {}
    )
    families: dict[str, list[str]] = {}
    family_meta: dict[str, dict[str, Any]] = {}
    for provider in eligible:
        family = group_by_provider.get(provider)
        if not family:
            # A stale/missing family plan has no cross-provider grouping
            # authority. Keep the provider isolated.
            family = {
                "groupId": f"provider-local:{provider}",
                "repairScope": "provider-local",
                "capabilityStrategy": "provider-local",
                "runtimeFamilySignature": "provider-local",
            }
        key = str(family["groupId"] or f"provider-local:{provider}")
        method = causal_methods.get(provider)
        if method:
            # The exact executed source successor is a narrower grouping than
            # generic runtime, but grants no transfer/publication authority.
            method_hash = hashlib.sha256(
                "|".join(method).encode("ascii")
            ).hexdigest()[:16]
            key += "|causal-method:" + method_hash
            family = {
                **family,
                "groupId": key,
                "causalSuccessorProfile": method[2],
                "causalSourceProfile": method[1],
            }
        elif isolate_unverified and not key.startswith("provider-local:"):
            # Distinct websites sharing "0 streams" and mixed_embed_resolver
            # have no proven common source defect. Preserve a certified skill
            # family, otherwise give each independent source its own oracle.
            transfer = family_transfer_state(
                learning_memory or {},
                key,
                str(family.get("capabilityStrategy") or ""),
            )
            if transfer["mode"] == "oracle-only":
                key = f"{key}|independent-source:{provider}"
                family = {
                    **family,
                    "groupId": key,
                    "schedulingFamilyAuthority": "unverified-source-isolated",
                    "sourceFamilyInheritanceAuthority": False,
                }
        families.setdefault(key, []).append(provider)
        family_meta[key] = family

    recent_epoch, recent_text = learning_recency(learning_memory or {})

    def provider_rank(provider: str) -> tuple[float, int, int, str]:
        row = by_provider.get(provider, {})
        return (
            recent_epoch.get(provider, 0.0),
            status_rank(row),
            evidence_rank(row),
            provider,
        )

    candidates: list[dict[str, Any]] = []
    for key, members in families.items():
        ranked = sorted(members, key=provider_rank)
        oracle = ranked[0]
        family_last_epoch = max((recent_epoch.get(member, 0.0) for member in ranked), default=0.0)
        family_last_text = ""
        if family_last_epoch > 0:
            family_last_text = max(
                (
                    recent_text.get(member, "")
                    for member in ranked
                    if recent_epoch.get(member, 0.0) == family_last_epoch
                ),
                default="",
            )
        max_family_limit = max(1, min(int(max_family_providers), 32))
        transfer = family_transfer_state(
            learning_memory or {},
            key,
            str(family_meta[key].get("capabilityStrategy") or ""),
        )
        if transfer["mode"] == "trusted-fanout":
            family_limit = max_family_limit
        elif transfer["mode"] == "validation-fanout":
            family_limit = min(max_family_limit, 3)
        else:
            family_limit = 1
        cohort_members = ranked[:family_limit]
        candidates.append({
            "familyKey": key,
            "provider": oracle,
            "providerFilter": ",".join(cohort_members),
            "familyProviderCount": len(ranked),
            "cohortProviderCount": len(cohort_members),
            "cohortProviders": cohort_members,
            "scheduledFamilyProviders": cohort_members[1:],
            "deferredFamilyProviders": ranked[family_limit:],
            "familyTransferMode": transfer["mode"],
            "familyTransferSuccessCount": int(transfer["successCount"]),
            "familyTransferFailureCount": int(transfer["failureCount"]),
            "familyTransferConfidence": round(float(transfer["confidence"]), 4),
            "providerLastAttemptAt": recent_text.get(oracle, ""),
            "familyLastAttemptAt": family_last_text,
            "familyLastAttemptEpoch": family_last_epoch,
            **family_meta[key],
        })

    candidates.sort(
        key=lambda row: (
            float(row.get("familyLastAttemptEpoch") or 0.0),
            provider_rank(str(row["provider"])),
            str(row["familyKey"]),
        )
    )
    limit = max(1, min(int(max_cohorts), 16))
    cohorts = candidates[:limit]
    selected = {
        str(provider)
        for row in cohorts
        for provider in row.get("cohortProviders") or []
        if str(provider)
    }
    deferred = sorted(set(eligible) - selected)

    return {
        "schemaVersion": 1,
        "sourceCensusRunId": current_run,
        "sourceBatchPlanRunId": plan_run,
        "batchPlanCurrent": plan_current,
        "eligibleProviderCount": len(eligible),
        "familyCount": len(candidates),
        "sourceExecutedCausalProviderCount": len(causal_methods),
        "maxCohorts": limit,
        "maxFamilyProviders": max(1, min(int(max_family_providers), 32)),
        "cohortCount": len(cohorts),
        "cohorts": cohorts,
        "selectionPolicy": (
            "least-recent-family-progressive-fanout-oracle-validation-trusted"
            + ("-isolate-unverified-sources" if isolate_unverified else "")
        ),
        "unverifiedSourceIsolationEnabled": isolate_unverified,
        "unverifiedSourceIsolatedCount": sum(
            len(members) for key, members in families.items()
            if family_meta[key].get("schedulingFamilyAuthority")
                == "unverified-source-isolated"
        ),
        "learningMemoryUsed": bool(learning_memory),
        "oracleOnlyCohortCount": sum(1 for row in cohorts if row.get("familyTransferMode") == "oracle-only"),
        "validationFanoutCohortCount": sum(1 for row in cohorts if row.get("familyTransferMode") == "validation-fanout"),
        "trustedFanoutCohortCount": sum(1 for row in cohorts if row.get("familyTransferMode") == "trusted-fanout"),
        "selectedProviders": sorted(selected),
        "deferredProviders": deferred,
        "safety": {
            "causalEligibilityAuthority": "provider_learning_dispatch_gate.py",
            "familyPlannerAuthority": "scheduling-only",
            "providerMutationAuthority": False,
            "publicationAuthority": False,
            "proofAuthority": False,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--providers", required=True)
    parser.add_argument("--batch-plan", type=Path, required=True)
    parser.add_argument("--status", type=Path, required=True)
    parser.add_argument("--max-cohorts", type=int, default=8)
    parser.add_argument("--max-family-providers", type=int, default=8)
    parser.add_argument(
        "--isolate-unverified", action="store_true",
        help="Separate providers sharing only broad runtime/zero-stream symptoms unless an exact validated family skill exists",
    )
    parser.add_argument("--learning-memory", type=Path, default=None)
    parser.add_argument("--selection", type=Path, default=None)
    parser.add_argument("--exclude", default="", help="Comma-separated providers already dispatched in an earlier rapid wave")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    providers = [value for value in args.providers.split(",") if canon(value)]
    output = plan(
        providers,
        load(args.batch_plan),
        load(args.status),
        max_cohorts=args.max_cohorts,
        max_family_providers=args.max_family_providers,
        isolate_unverified=args.isolate_unverified,
        learning_memory=(
            load(args.learning_memory)
            if args.learning_memory is not None and args.learning_memory.is_file()
            else {}
        ),
        learning_selection=(
            load(args.selection)
            if args.selection is not None and args.selection.is_file()
            else {}
        ),
        exclude_providers=[value for value in args.exclude.split(",") if canon(value)],
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(output, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    # The complete typed statistics remain in the JSON artifact above.
    # Do not log values derived from external selection/memory, even when
    # apparently aggregate counts: CodeQL flags data-flow into public logs.
    print("FIELD_BRAIN_LEARNING_FAMILY_DISPATCH completed=true "
          "metrics=plan-json policy=progressive-family-fanout "
          "authority=scheduling-only")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
