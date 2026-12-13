#!/usr/bin/env python3
"""Gate automatic Repair -> Learning dispatches on materially new causal methods.

The gate is deliberately cheaper and earlier than Learning execution. It reads only
sanitized durable experiment identity so it can advance a provider after a genuinely
new executed method, while refusing retry-counter churn and exhausted method families.

Only sanitized provider ids and deterministic hashes are persisted. No routes,
URLs, headers, bodies, source code, credentials, titles or private notes enter the
ledger.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PROVIDER_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,95}$")
FINGERPRINT = re.compile(r"^[0-9a-f]{64}$")


def cid(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def safe_provider(value: object) -> str:
    provider = cid(value)
    return provider if PROVIDER_ID.fullmatch(provider) else ""


def load(path: Path, default: dict[str, Any] | None = None) -> dict[str, Any]:
    if not path.is_file():
        return dict(default or {})
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: JSON object required")
    return value


def write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _stable_text(value: object, limit: int = 160) -> str:
    return str(value or "").strip().casefold()[:limit]


def _plan_payload(provider: str, plan: dict[str, Any]) -> dict[str, Any]:
    return {
        "provider": provider,
        "failureClass": _stable_text(plan.get("failureClass"), 96),
        "signature": _stable_text(plan.get("signature"), 160),
        "repairScope": _stable_text(plan.get("repairScope"), 64),
        "repairType": _stable_text(plan.get("repairType"), 96),
        "learningDisposition": _stable_text(plan.get("learningDisposition"), 120),
        "allowedProfiles": sorted({
            _stable_text(value, 96)
            for value in plan.get("allowedProfiles") or []
            if _stable_text(value, 96)
        }),
        # Ordinal retry counters do not identify a new causal method.
        # Keep them out of the durable dispatch fingerprint.
        "llmAdvisorStrategy": _stable_text(plan.get("llmAdvisorStrategy"), 160),
        "llmAdvisorProfile": _stable_text(plan.get("llmAdvisorProfile"), 96),
        "llmAdvisorExperimentFingerprint": _stable_text(
            plan.get("llmAdvisorExperimentFingerprint"), 128
        ),
    }


def plan_fingerprint(provider: str, plan: dict[str, Any]) -> str:
    payload = _plan_payload(provider, plan)
    # A provider with no causal identity/method is not safe for automatic Learning:
    # dispatching it would recreate the historical "deferred => run Learning" loop.
    has_cause = bool(payload["signature"] or payload["failureClass"])
    has_method = bool(
        payload["allowedProfiles"]
        or payload["llmAdvisorStrategy"]
        or payload["llmAdvisorProfile"]
        or payload["llmAdvisorExperimentFingerprint"]
    )
    if not (has_cause and has_method):
        return ""
    raw = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def dispatched_fingerprints(prior: dict[str, Any]) -> list[str]:
    """Return bounded unique dispatch history, including legacy last-only ledgers."""
    values: list[str] = []
    for raw in [
        *(prior.get("dispatchedFingerprints") or []),
        prior.get("lastDispatchedFingerprint"),
    ]:
        value = str(raw or "").strip().casefold()
        if FINGERPRINT.fullmatch(value) and value not in values:
            values.append(value)
    return values


def learning_experiment_epoch(memory: dict[str, Any], provider: str) -> str:
    """Hash distinct executable Learning methods, never retry counters."""
    provider = safe_provider(provider)
    experiment = memory.get("experimentMemory") if isinstance(memory, dict) else {}
    entries = (
        experiment.get("entries") or []
        if isinstance(experiment, dict)
        else (memory.get("entries") or [] if isinstance(memory, dict) else [])
    )
    identities: dict[str, dict[str, Any]] = {}
    for row in entries:
        if not isinstance(row, dict) or safe_provider(row.get("providerId")) != provider:
            continue
        if row.get("executionObserved") is not True:
            continue
        outcome = _stable_text(row.get("lastOutcome"), 64).replace("-", "_")
        if outcome in {"profile_unavailable", "not_generated"}:
            continue
        profile = _stable_text(row.get("profile"), 96)
        implementation = _stable_text(row.get("strategyImplementationFingerprint"), 128)
        positive = _stable_text(row.get("positiveProgramFingerprint"), 128)
        if not (profile or implementation or positive):
            continue
        identity = {
            "failureClass": _stable_text(row.get("failureClass"), 96),
            "signature": _stable_text(row.get("signature"), 160),
            "profile": profile,
            "experimentVariant": max(0, int(row.get("experimentVariant") or 0)),
            "experimentGeneration": max(1, int(row.get("experimentGeneration") or 1)),
            "capabilityStrategy": _stable_text(row.get("capabilityStrategy"), 120),
            "strategyImplementationFingerprint": implementation,
            "positiveProgramFingerprint": positive,
        }
        encoded = json.dumps(
            identity, ensure_ascii=True, sort_keys=True, separators=(",", ":")
        )
        identities[encoded] = identity
    if not identities:
        return ""
    raw = json.dumps(
        [identities[key] for key in sorted(identities)],
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def learning_family_epoch(memory: dict[str, Any], execution: dict[str, Any]) -> str:
    """Hash stable validated skill identities learned inside this causal family.

    Provider lists, success counters, timestamps and retry ordinals are excluded,
    so one new family mechanism opens one bounded replay rather than O(n²) churn.
    """
    skills = memory.get("learnedSkills") if isinstance(memory, dict) else {}
    if not isinstance(skills, dict):
        return ""
    family_providers = {
        safe_provider(value)
        for value in execution.get("providers") or []
        if safe_provider(value)
    }
    if not family_providers:
        return ""
    execution_strategy = _stable_text(execution.get("capabilityStrategy"), 120)
    identities: dict[str, dict[str, Any]] = {}
    for key, raw in skills.items():
        if not isinstance(raw, dict) or raw.get("validated") is not True:
            continue
        if _safe_int(raw.get("successCount"), 0) <= 0:
            continue
        providers = {
            safe_provider(value)
            for value in raw.get("providers") or []
            if safe_provider(value)
        }
        if not providers.intersection(family_providers):
            continue
        strategies = sorted({
            _stable_text(value, 120)
            for value in raw.get("capabilityStrategies") or []
            if _stable_text(value, 120)
        })
        if execution_strategy and strategies and execution_strategy not in strategies:
            continue
        identity = {
            "id": _stable_text(raw.get("id") or key, 192),
            "failureClass": _stable_text(
                raw.get("failureClass") or raw.get("failure_class"), 96
            ),
            "profile": _stable_text(raw.get("profile"), 96),
            "capabilityStrategies": strategies,
        }
        if not identity["id"] or not identity["profile"]:
            continue
        encoded = json.dumps(
            identity, ensure_ascii=True, sort_keys=True, separators=(",", ":")
        )
        identities[encoded] = identity
    if not identities:
        return ""
    raw = json.dumps(
        [identities[key] for key in sorted(identities)],
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _safe_int(value: object, default: int = 0) -> int:
    try:
        return int(value or default)
    except (TypeError, ValueError):
        return default


def exhausted_learning_providers(
    memory: dict[str, Any],
    policy: dict[str, Any],
) -> set[str]:
    """Return providers whose newest executed causal group exhausted bounded variants."""
    production = policy.get("production") if isinstance(policy.get("production"), dict) else {}
    negative = (
        production.get("negativeExperimentMemory")
        if isinstance(production.get("negativeExperimentMemory"), dict)
        else {}
    )
    max_variants = max(1, _safe_int(negative.get("maxVariantsPerSignature"), 5))
    rotate_every = max(1, _safe_int(negative.get("rotateExperimentAfterFailures"), 1))
    final_variant = max_variants - 1
    first_final_generation = max(
        1, _safe_int(negative.get("finalVariantGeneration"), 1)
    )
    max_learning_generation = max(
        first_final_generation,
        _safe_int(
            negative.get("maxLearningGenerationsPerSignature"),
            first_final_generation,
        ),
    )
    experiment = memory.get("experimentMemory") if isinstance(memory, dict) else {}
    entries = (
        experiment.get("entries") or []
        if isinstance(experiment, dict)
        else (memory.get("entries") or [] if isinstance(memory, dict) else [])
    )
    groups: dict[tuple[str, str, str], dict[str, Any]] = {}
    for index, row in enumerate(entries):
        if not isinstance(row, dict):
            continue
        provider = safe_provider(row.get("providerId"))
        if not provider or _safe_int(row.get("successes"), 0) > 0:
            continue
        if _safe_int(row.get("consecutiveFailures"), 0) < rotate_every:
            continue
        outcome = _stable_text(row.get("lastOutcome"), 64).replace("-", "_")
        if outcome in {"profile_unavailable", "not_generated", "executed_inconclusive"}:
            continue
        if row.get("executionObserved") is not True:
            continue
        if row.get("causalExerciseObserved") is False:
            continue
        key = (
            provider,
            _stable_text(row.get("failureClass"), 96),
            _stable_text(row.get("signature"), 160),
        )
        state = groups.setdefault(
            key,
            {
                "baseVariants": set(),
                "finalGenerations": set(),
                "latestSeen": "",
                "latestIndex": -1,
            },
        )
        variant = max(0, min(final_variant, _safe_int(row.get("experimentVariant"), 0)))
        if variant < final_variant:
            state["baseVariants"].add(variant)
        else:
            generation = max(1, _safe_int(row.get("experimentGeneration"), 1))
            if first_final_generation <= generation <= max_learning_generation:
                state["finalGenerations"].add(generation)
        seen = str(row.get("lastSeenAt") or "").strip()
        if seen > str(state["latestSeen"]) or (
            seen == str(state["latestSeen"]) and index > int(state["latestIndex"])
        ):
            state["latestSeen"] = seen
            state["latestIndex"] = index

    expected_base = set(range(final_variant))
    expected_generations = set(
        range(first_final_generation, max_learning_generation + 1)
    )
    newest_by_provider: dict[str, tuple[tuple[str, str, str], dict[str, Any]]] = {}
    for key, state in groups.items():
        provider = key[0]
        prior = newest_by_provider.get(provider)
        rank = (str(state["latestSeen"]), int(state["latestIndex"]))
        if prior is None:
            newest_by_provider[provider] = (key, state)
            continue
        prior_state = prior[1]
        prior_rank = (str(prior_state["latestSeen"]), int(prior_state["latestIndex"]))
        if rank >= prior_rank:
            newest_by_provider[provider] = (key, state)

    return {
        provider
        for provider, (_key, state) in newest_by_provider.items()
        if expected_base.issubset(state["baseVariants"])
        and expected_generations.issubset(state["finalGenerations"])
    }


def _execution_plan_payload(
    provider: str,
    row: dict[str, Any],
    learning_epoch: str = "",
    family_epoch: str = "",
) -> dict[str, Any]:
    lane = _stable_text(row.get("lane"), 64)
    strategy = _stable_text(row.get("strategyBlueprint"), 160)
    if not strategy and lane == "brain_learning":
        strategy = "brain_learning_strategy_discovery_v1"
    payload = {
        "source": "execution-plan",
        "provider": provider,
        "lane": lane,
        "owner": _stable_text(row.get("owner"), 96),
        "repairScope": _stable_text(row.get("repairScope"), 96),
        "capabilityStrategy": _stable_text(row.get("capabilityStrategy"), 120),
        "transportSignature": _stable_text(row.get("transportSignature"), 160),
        "strategyBlueprint": strategy,
        "fallbackLane": _stable_text(row.get("fallbackLane"), 64),
    }
    if lane == "brain_learning":
        # Version the orchestration mechanism itself once. This permits one
        # controlled replay after the family-propagation architecture lands,
        # then durable fingerprint history closes it again.
        payload["learningFamilyProtocol"] = "family-hypothesis-propagation-v1"
        if FINGERPRINT.fullmatch(str(learning_epoch or "").strip().casefold()):
            payload["learningExperimentEpoch"] = str(learning_epoch).strip().casefold()
        if FINGERPRINT.fullmatch(str(family_epoch or "").strip().casefold()):
            payload["learningFamilyEpoch"] = str(family_epoch).strip().casefold()
    return payload


def execution_plan_fingerprint(
    provider: str,
    row: dict[str, Any],
    learning_memory: dict[str, Any] | None = None,
) -> str:
    learning_epoch = (
        learning_experiment_epoch(learning_memory or {}, provider)
        if _stable_text(row.get("lane"), 64) == "brain_learning"
        else ""
    )
    family_epoch = (
        learning_family_epoch(learning_memory or {}, row)
        if _stable_text(row.get("lane"), 64) == "brain_learning"
        else ""
    )
    payload = _execution_plan_payload(provider, row, learning_epoch, family_epoch)
    if payload["lane"] not in {"brain_learning", "core_client_learning"}:
        return ""
    has_cause = bool(
        payload["repairScope"]
        or payload["capabilityStrategy"]
        or (
            payload["transportSignature"]
            and payload["transportSignature"] != "not-applicable"
        )
    )
    if not (has_cause and payload["strategyBlueprint"]):
        return ""
    raw = json.dumps(payload, ensure_ascii=True, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def select_execution_plan(
    plan: dict[str, Any],
    ledger: dict[str, Any],
    *,
    lane: str,
    requested: list[str] | None = None,
    learning_memory: dict[str, Any] | None = None,
    learning_policy: dict[str, Any] | None = None,
) -> dict[str, Any]:
    wanted = {
        safe_provider(value)
        for value in (requested or [])
        if safe_provider(value)
    }
    # None means no filter; an explicitly supplied empty/invalid filter must
    # never broaden a targeted dispatch into the entire Learning lane.
    restrict_to_requested = requested is not None
    rows = ledger.get("providers") if isinstance(ledger.get("providers"), dict) else {}
    eligible: list[dict[str, str]] = []
    repeats: list[str] = []
    missing: list[str] = []
    exhausted = (
        exhausted_learning_providers(learning_memory or {}, learning_policy or {})
        if lane == "BRAIN_LEARNING"
        else set()
    )
    exhausted_rows: list[str] = []

    for execution in plan.get("executions") or []:
        if not isinstance(execution, dict):
            continue
        if str(execution.get("lane") or "") != lane:
            continue
        if execution.get("dispatchAllowed") is not True:
            continue
        for raw_provider in execution.get("providers") or []:
            provider = safe_provider(raw_provider)
            if not provider or (restrict_to_requested and provider not in wanted):
                continue
            family_epoch = (
                learning_family_epoch(learning_memory or {}, execution)
                if lane == "BRAIN_LEARNING"
                else ""
            )
            # Exhaustion closes the provider's own bounded strategy family, not
            # a genuinely new skill identity learned later by a causal sibling.
            if provider in exhausted and not family_epoch:
                exhausted_rows.append(provider)
                continue
            learning_epoch = (
                learning_experiment_epoch(learning_memory or {}, provider)
                if lane == "BRAIN_LEARNING"
                else ""
            )
            fingerprint = execution_plan_fingerprint(
                provider, execution, learning_memory=learning_memory
            )
            if not fingerprint:
                missing.append(provider)
                continue
            prior = rows.get(provider) if isinstance(rows.get(provider), dict) else {}
            if fingerprint in dispatched_fingerprints(prior):
                repeats.append(provider)
                continue
            payload = _execution_plan_payload(
                provider, execution, learning_epoch, family_epoch
            )
            eligible.append({
                "provider": provider,
                "fingerprint": fingerprint,
                "signatureHash": hashlib.sha256(
                    json.dumps(
                        payload,
                        ensure_ascii=True,
                        sort_keys=True,
                        separators=(",", ":"),
                    ).encode("utf-8")
                ).hexdigest()[:20],
                "learningExperimentEpochHash": learning_epoch[:20],
                "learningFamilyEpochHash": family_epoch[:20],
            })

    # A provider can belong to only one causal lane by execution-plan contract,
    # but de-duplicate defensively without losing stable order.
    seen: set[str] = set()
    deduped: list[dict[str, str]] = []
    for row in eligible:
        provider = row["provider"]
        if provider in seen:
            continue
        seen.add(provider)
        deduped.append(row)
    providers = [row["provider"] for row in deduped]
    return {
        "schemaVersion": 1,
        "source": "execution-plan",
        "lane": lane,
        "eligibleProviderCount": len(providers),
        "eligibleProviders": providers,
        "providerFilter": ",".join(providers),
        "eligible": deduped,
        "suppressedRepeatProviders": sorted(set(repeats)),
        "suppressedMissingFingerprintProviders": sorted(set(missing)),
        "suppressedExhaustedProviders": sorted(set(exhausted_rows)),
        "harnessDifferentialExcludedProviders": [],
        "policy": (
            "autopilot Learning requires a new stable execution-plan cause/method fingerprint; "
            "BRAIN_LEARNING may advance only when durable executed experiment identity or a stable validated family-skill identity changes; "
            "retry counters/provider-count churn are excluded; the newest fully exhausted causal group is suppressed; historically dispatched fingerprints are suppressed"
        ),
    }


def latest_plans(brain: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Return the last sanitized plan observed for each provider."""
    out: dict[str, dict[str, Any]] = {}
    for wave in brain.get("waves") or []:
        if not isinstance(wave, dict):
            continue
        for batch in wave.get("batches") or []:
            if not isinstance(batch, dict):
                continue
            summary = batch.get("brain") if isinstance(batch.get("brain"), dict) else {}
            plans = summary.get("plans") if isinstance(summary.get("plans"), dict) else {}
            for plan in plans.values():
                if not isinstance(plan, dict):
                    continue
                provider = safe_provider(plan.get("providerId"))
                if provider:
                    out[provider] = plan
    return out


def executed_player_handoff_fingerprint(
    provider: str,
    brain: dict[str, Any],
) -> tuple[str, str] | None:
    """Fingerprint a *new* executed Repair -> Learning method, not retry chatter.

    The outer Repair report already selected an unexecuted successor from a
    tested source profile. Dispatching the old generic plan instead discarded
    this distinct, evidence-backed method. This gate only schedules Learning:
    the target must still pass exact-published-parent and playback gates there.
    """
    if provider not in {
        safe_provider(v) for v in brain.get("processedProviders") or []
    } or provider not in {
        safe_provider(v) for v in brain.get("learningHandoffProviders") or []
    }:
        return None
    handoffs = brain.get("learningPreferredHandoffs")
    raw = handoffs.get(provider) if isinstance(handoffs, dict) else None
    if not isinstance(raw, dict):
        return None
    if raw.get("proofAuthority") is not False or raw.get("publicationAuthority") is not False:
        return None
    profile = _stable_text(raw.get("profile"), 96)
    failure = _stable_text(raw.get("failureClass"), 96)
    reason = _stable_text(raw.get("reason"), 160)
    source = _stable_text(raw.get("sourceProfile"), 96)
    # Strict source-to-successor pairs: no arbitrary caller-supplied profile
    # gains automatic dispatch by posing as a player-frontier follow-up.
    transitions = {
        ("external_player_script_request_bootstrap_v1",
         "player_html_has_unfetched_same_origin_script_resources"),
        ("player_response_continuation_v1",
         "external_player_script_http_2xx_without_executed_continuation"),
        # An actually reached HTML player can need a document-derived
        # terminal request, even when its scripts are cross-origin. The
        # previous gate silently discarded this new method as a repeat of
        # search/chain. This is only Learning scheduling authority.
        ("document_request_contract_mining_v2",
         "search_candidate_reached_successful_player_response_without_terminal_media"),
        ("document_request_contract_mining_v2",
         "chain_candidate_reached_successful_player_response_without_terminal_media"),
    }
    if ((profile, reason) not in transitions or failure != "media_extraction_gap"
            or not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", source)):
        return None
    # Only a child attested by BOTH Brain generation and Deep exploration
    # can open a fresh Learning experiment. Legacy handoffs without these
    # fields preserve their historical coarse fingerprint. A partial/malformed
    # exact-child claim must never fall back to the coarse identity.
    exact_child = None
    if profile in {
        "document_request_contract_mining_v2",
        "external_player_script_request_bootstrap_v1",
    }:
        exact_fields = ("sourceParentSha256", "sourceChildSha256", "sourceChildRound")
        present = [field in raw for field in exact_fields]
        if any(present):
            if not all(present):
                return None
            parent_digest = str(raw["sourceParentSha256"] or "").strip().casefold()
            child_digest = str(raw["sourceChildSha256"] or "").strip().casefold()
            child_round = raw["sourceChildRound"]
            if (not FINGERPRINT.fullmatch(parent_digest)
                    or not FINGERPRINT.fullmatch(child_digest)
                    or parent_digest == child_digest
                    or type(child_round) is not int
                    or not 1 <= child_round <= 5):
                return None
            exact_child = (parent_digest, child_digest, child_round)
        # A player-script successor is just as dependent on a real generated
        # and retested player-reaching child as document mining. A success
        # counter or the handoff claim alone cannot authorize either method.
        # Unlike a transport counter, a player-page follow-up needs a
        # corroborated positive source. Match the exact executed generated
        # child to the same-run Deep exploration event, then check bounded
        # player evidence. Reject caller-provided unsupported profiles and
        # fabricated status/round/digests before admitting the next method.
        valid_sources = {
            "search_contract_inference_v1",
            "search_response_route_binding_v1",
            "proven_route_terminal_traversal_v1",
            "identity_alias_search_traversal_v1",
            "chain_terminal_extractor_v1",
            "adaptive_runtime_recovery",
            "terminal_transition_graph_v1",
            "route_transition_graph_v1",
        }
        counters = (
            "providerRequestDelta",
            "successfulProviderRequestDelta",
            "successfulPlayerResponseCount",
            "successfulPlayerResponseDelta",
        )
        if profile == "external_player_script_request_bootstrap_v1":
            if (type(raw.get("playerScriptResourceCount")) is not int
                    or raw["playerScriptResourceCount"] <= 0
                    or "same_origin" not in set(
                        raw.get("playerScriptResourceOrigins")
                        if isinstance(raw.get("playerScriptResourceOrigins"), list)
                        else []
                    )
                    or type(raw.get("externalScriptBootstrapRequestCount")) is not int
                    or raw["externalScriptBootstrapRequestCount"] != 0):
                return None
        # The installed terminal-graph family has v1..v14 executors. A later
        # supported sibling is not untrusted merely because only v1 was named
        # in the old allowlist; exact generated/explored bytes remain mandatory.
        installed_terminal_source = bool(
            re.fullmatch(r"terminal_transition_graph_v(?:[1-9]|1[0-4])", source)
        )
        # The installed route-transition family currently has v1..v52.
        # Fast actually executed route_transition_graph_v2 on 67movies;
        # rejecting every sibling beyond v1 discarded a valid SHA-matched
        # successor before it could enter Learning. Range-bound this family
        # to installed executors, never to arbitrary or future versions.
        installed_route_source = bool(
            re.fullmatch(r"route_transition_graph_v(?:[1-9]|[1-4][0-9]|5[0-2])", source)
        )
        if ((source not in valid_sources and not installed_terminal_source and not installed_route_source)
                or raw.get("deepestStage") != "player"
                or not isinstance(raw.get("playerResponseKinds"), list)
                or "html" not in raw["playerResponseKinds"]
                or any(type(raw.get(field)) is not int or raw[field] <= 0
                       or raw[field] > 100000 for field in counters)):
            return None
        source_executed = False
        for wave in brain.get("waves") or []:
            if not isinstance(wave, dict):
                continue
            for batch in wave.get("batches") or []:
                if not isinstance(batch, dict):
                    continue
                inner = batch.get("brain") if isinstance(batch.get("brain"), dict) else {}
                attempts = [row for row in inner.get("attemptDiagnostics") or []
                            if isinstance(row, dict)]
                generated = {
                    (row.get("round"), str(row.get("repairSha256") or "").casefold())
                    for row in attempts
                    if safe_provider(row.get("provider")) == provider
                    and row.get("phase") == "attempts"
                    and row.get("status") == "generated"
                    and row.get("profile") == source
                    and type(row.get("round")) is int
                    and 1 <= row["round"] <= 5
                    and FINGERPRINT.fullmatch(str(row.get("parentSha256") or "").casefold())
                    and FINGERPRINT.fullmatch(str(row.get("repairSha256") or "").casefold())
                    and (exact_child is None or (
                        str(row.get("parentSha256") or "").strip().casefold() == exact_child[0]
                        and str(row.get("repairSha256") or "").strip().casefold() == exact_child[1]
                        and row["round"] == exact_child[2]
                    ))
                }
                if any(
                    safe_provider(row.get("provider")) == provider
                    and row.get("phase") == "exploration_progress"
                    and row.get("profile") == source
                    and (row.get("round"), str(row.get("repairSha256") or "").casefold())
                    in generated
                    for row in attempts
                ):
                    source_executed = True
                    break
            if source_executed:
                break
        if not source_executed:
            return None
    # A later wave that already exercised this successor must not re-dispatch
    # it from an older handoff. No new method was discovered in that case.
    for wave in brain.get("waves") or []:
        if not isinstance(wave, dict):
            continue
        for batch in wave.get("batches") or []:
            if not isinstance(batch, dict):
                continue
            summary = batch.get("brain") if isinstance(batch.get("brain"), dict) else {}
            for attempt in summary.get("attemptDiagnostics") or []:
                if (isinstance(attempt, dict)
                        and safe_provider(attempt.get("provider")) == provider
                        and _stable_text(attempt.get("profile"), 96) == profile
                        and str(attempt.get("phase") or "") in {"rejected", "exploration_progress"}):
                    return None
    identity = {
        "provider": provider,
        "failureClass": failure,
        "newCausalProfile": profile,
        "sourceExecutedProfile": source,
        "evidenceReason": reason,
        "lane": "repair-to-learning-executed-player-successor-v1",
    }
    if exact_child is not None:
        identity.update({
            "sourceParentSha256": exact_child[0],
            "sourceChildSha256": exact_child[1],
            "sourceChildRound": exact_child[2],
        })
    digest = hashlib.sha256(json.dumps(
        identity, sort_keys=True, separators=(",", ":"), ensure_ascii=True,
    ).encode("utf-8")).hexdigest()
    signature = hashlib.sha256(
        f"{failure}|{reason}|{source}".encode("utf-8")
    ).hexdigest()[:20]
    return digest, signature


def select(
    brain: dict[str, Any],
    ledger: dict[str, Any],
    requested: list[str],
) -> dict[str, Any]:
    plans = latest_plans(brain)
    rows = ledger.get("providers") if isinstance(ledger.get("providers"), dict) else {}
    eligible: list[dict[str, str]] = []
    repeats: list[str] = []
    missing: list[str] = []
    harness = {
        safe_provider(value)
        for value in brain.get("harnessDifferentialProviders") or []
        if safe_provider(value)
    }

    for provider in sorted({safe_provider(value) for value in requested if safe_provider(value)}):
        if provider in harness:
            continue
        plan = plans.get(provider)
        successor = executed_player_handoff_fingerprint(provider, brain)
        if successor:
            fingerprint, signature_hash = successor
        else:
            if not isinstance(plan, dict):
                missing.append(provider)
                continue
            fingerprint = plan_fingerprint(provider, plan)
            if not fingerprint:
                missing.append(provider)
                continue
            signature_hash = hashlib.sha256(
                _stable_text(plan.get("signature"), 160).encode("utf-8")
            ).hexdigest()[:20]
        prior = rows.get(provider) if isinstance(rows.get(provider), dict) else {}
        if fingerprint in dispatched_fingerprints(prior):
            repeats.append(provider)
            continue
        eligible.append({
            "provider": provider,
            "fingerprint": fingerprint,
            "signatureHash": signature_hash,
            # Only the source-executed, digest-matched player successor may
            # define a distinct causal dispatch family downstream. A generic
            # plan fingerprint or raw network counters never acquire it.
            **({
                "executedCausalFailureClass": _stable_text(
                    brain["learningPreferredHandoffs"][provider].get("failureClass"), 96
                ),
                "executedCausalSourceProfile": _stable_text(
                    brain["learningPreferredHandoffs"][provider].get("sourceProfile"), 96
                ),
                "executedCausalSuccessorProfile": _stable_text(
                    brain["learningPreferredHandoffs"][provider].get("profile"), 96
                ),
            } if successor else {}),
        })

    providers = [row["provider"] for row in eligible]
    return {
        "schemaVersion": 1,
        "eligibleProviderCount": len(providers),
        "eligibleProviders": providers,
        "providerFilter": ",".join(providers),
        "eligible": eligible,
        "suppressedRepeatProviders": repeats,
        "suppressedMissingFingerprintProviders": missing,
        "harnessDifferentialExcludedProviders": sorted(harness & set(requested)),
        "policy": (
            "automatic Learning requires a materially new sanitized provider cause/method "
            "fingerprint; repeats and missing causal fingerprints fail closed"
        ),
    }


def mark_dispatched(
    ledger: dict[str, Any],
    selection: dict[str, Any],
    *,
    repair_run_id: str = "",
    learning_run_id: str = "",
) -> dict[str, Any]:
    providers = ledger.get("providers") if isinstance(ledger.get("providers"), dict) else {}
    providers = {
        safe_provider(key): dict(value)
        for key, value in providers.items()
        if safe_provider(key) and isinstance(value, dict)
    }
    for row in selection.get("eligible") or []:
        if not isinstance(row, dict):
            continue
        provider = safe_provider(row.get("provider"))
        fingerprint = str(row.get("fingerprint") or "").strip().casefold()
        if not provider or not re.fullmatch(r"[0-9a-f]{64}", fingerprint):
            continue
        prior = providers.get(provider, {})
        history = dispatched_fingerprints(prior)
        # A retried mark for an already recorded causal fingerprint is not a
        # second dispatch. Preserve its original run provenance and count.
        if fingerprint in history:
            continue
        history.append(fingerprint)
        dispatches = max(0, min(int(prior.get("dispatchCount") or 0) + 1, 9999))
        providers[provider] = {
            "lastDispatchedFingerprint": fingerprint,
            "dispatchedFingerprints": history,
            "lastSignatureHash": str(row.get("signatureHash") or "")[:20],
            "lastRepairRunId": str(repair_run_id or "")[:32],
            "lastLearningRunId": str(learning_run_id or "")[:32],
            "dispatchCount": dispatches,
        }
    return {
        "schemaVersion": 2,
        "policy": (
            "sanitized automatic Learning dispatch ledger; complete deduplicated per-provider "
            "fingerprint history prevents any previously dispatched causal method from automatic replay"
        ),
        "providerCount": len(providers),
        "providers": dict(sorted(providers.items())),
        "privateContentRetained": False,
    }


def _requested(raw: str, brain: dict[str, Any]) -> list[str]:
    values = [safe_provider(value) for value in str(raw or "").split(",")]
    values = [value for value in values if value]
    # A supplied but invalid target is not permission to select the whole
    # deferred cohort. Only an omitted filter invokes the default cohort.
    if str(raw or "").strip():
        return values
    return [
        safe_provider(value)
        for value in brain.get("deferredLearningProviders") or []
        if safe_provider(value)
    ]


def main() -> int:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)

    choose = sub.add_parser("select")
    choose.add_argument("--brain", type=Path, required=True)
    choose.add_argument("--ledger", type=Path, required=True)
    choose.add_argument("--providers", default="")
    choose.add_argument("--output", type=Path, required=True)

    choose_plan = sub.add_parser("select-plan")
    choose_plan.add_argument("--plan", type=Path, required=True)
    choose_plan.add_argument("--ledger", type=Path, required=True)
    choose_plan.add_argument(
        "--lane",
        choices=["BRAIN_LEARNING", "CORE_CLIENT_LEARNING"],
        required=True,
    )
    choose_plan.add_argument("--providers", default="")
    choose_plan.add_argument("--learning-memory", type=Path, default=None)
    choose_plan.add_argument(
        "--brain-policy",
        type=Path,
        default=ROOT / "engine_v2" / "config" / "brain-policy.json",
    )
    choose_plan.add_argument("--output", type=Path, required=True)

    mark = sub.add_parser("mark")
    mark.add_argument("--ledger", type=Path, required=True)
    mark.add_argument("--selection", type=Path, required=True)
    mark.add_argument("--repair-run-id", default="")
    mark.add_argument("--learning-run-id", default="")

    args = parser.parse_args()
    if args.command == "select":
        brain = load(args.brain)
        payload = select(
            brain,
            load(args.ledger, {"schemaVersion": 1, "providers": {}}),
            _requested(args.providers, brain),
        )
        write(args.output, payload)
        print(
            "FIELD_PROVIDER_LEARNING_DISPATCH_GATE "
            f"eligible={payload['eligibleProviderCount']} "
            f"repeat={len(payload['suppressedRepeatProviders'])} "
            f"missing={len(payload['suppressedMissingFingerprintProviders'])} "
            f"harness={len(payload['harnessDifferentialExcludedProviders'])} "
            f"providers={payload['providerFilter'] or 'none'}"
        )
        return 0

    if args.command == "select-plan":
        raw_requested = str(args.providers or "")
        requested = [safe_provider(value) for value in raw_requested.split(",")]
        payload = select_execution_plan(
            load(args.plan),
            load(args.ledger, {"schemaVersion": 2, "providers": {}}),
            lane=args.lane,
            requested=[value for value in requested if value] if raw_requested.strip() else None,
            learning_memory=(
                load(args.learning_memory)
                if args.learning_memory is not None and args.learning_memory.is_file()
                else {}
            ),
            learning_policy=load(args.brain_policy, {}),
        )
        write(args.output, payload)
        print(
            "FIELD_PROVIDER_AUTOPILOT_LEARNING_GATE "
            f"lane={args.lane} eligible={payload['eligibleProviderCount']} "
            f"repeat={len(payload['suppressedRepeatProviders'])} "
            f"missing={len(payload['suppressedMissingFingerprintProviders'])} "
            f"exhausted={len(payload['suppressedExhaustedProviders'])} "
            f"providers={payload['providerFilter'] or 'none'}"
        )
        return 0

    selection = load(args.selection)
    updated = mark_dispatched(
        load(args.ledger, {"schemaVersion": 1, "providers": {}}),
        selection,
        repair_run_id=args.repair_run_id,
        learning_run_id=args.learning_run_id,
    )
    write(args.ledger, updated)
    print(
        "FIELD_PROVIDER_LEARNING_DISPATCH_MARK "
        f"providers={updated['providerCount']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
