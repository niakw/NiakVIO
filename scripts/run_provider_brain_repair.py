#!/usr/bin/env python3
"""One-command intelligent repair over the unresolved NiakVIO provider portfolio.

This is the operator entrypoint for large catalogues. It never contains
provider-specific rules. It selects unresolved providers, keeps pure WAF/
environment cases out of code mutation by default, stages providers in bounded
batches, runs the ARCHI2 Brain deep sandbox, learns from strictly validated
improvements, materializes accepted reusable profiles, and lets later waves
reuse newly trusted skills.

Provider-local knowledge is evidence. Durable behavior remains Core/capability
profiles and validated learned skills.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from repair_identity_gate import automatic_repair_identity_gate
from repair_promotion_state import durable_accepted_event
from compile_brain_accepted_program_v3 import apply_compiled, compile_program
from brain_positive_program_memory import MEMORY_PATH as DEFAULT_POSITIVE_MEMORY, merge_records as merge_positive_program_records, positive_record
from recover_brain_positive_program_memory import recover as recover_positive_program_memory
from import_external_brain_llm_guidance import is_executed_negative_experiment
from brain_causal_followup import player_response_followup, sanitize_followup_metadata
from brain_network_memory import _strict_integer_telemetry
from brain_source_discovery_repair import run_batch_source_discovery, synthetic_accepted_row
from cloudflare_runtime_clearance import acquire_clearances as acquire_runtime_clearances, write_clearance_file as write_runtime_clearance_file
from provider_blocker_taxonomy import is_actionable_blocker
STATUS = ROOT / "automation" / "provider-census-status.json"
DEFAULT_OUTPUT = ROOT / "automation" / "provider-brain-repair-latest.json"
DEFAULT_WORK = ROOT / "automation" / ".provider-brain-repair-work"
EXPERIENCE = ROOT / "automation" / "brain-repair-experience.json"
BATCH_PLAN = ROOT / "automation" / "provider-repair-batch-plan-latest.json"
REPAIR_MEMORY = ROOT / "automation" / "brain-repair-memory.json"
RETEST_DIAGNOSTIC_MEMORY = ROOT / "automation" / "provider-retest-brain-evidence-history.json"
BRAIN_POLICY = ROOT / "engine_v2" / "config" / "brain-policy.json"
OVERRIDES = ROOT / "provider-overrides.json"
POSITIVE_MEMORY = DEFAULT_POSITIVE_MEMORY

GREEN = {"FULL OK", "PARTIAL OK"}
ENVIRONMENT = {"HARNESS MISMATCH", "CLIENT TRANSPORT GAP", "HARNESS/ENV BLOCKED", "PROVIDER WAF/ANTIBOT"}


def load(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def write(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def cid(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def _env_int(name: str, default: int, low: int, high: int) -> int:
    try:
        value = int(str(os.environ.get(name) or default).strip())
    except (TypeError, ValueError):
        value = int(default)
    return max(low, min(high, value))


# Exact-child replay: permit one new source-executed causal player child,
# but never repeat identical bytes or exceed the bounded per-provider quota.
MAX_EXACT_PLAYER_REPLAYS_PER_PROVIDER = 2


def sandbox_exploration_replay_key(provider: str, candidate: dict[str, Any]) -> str:
    name = cid(provider)
    digest = str(candidate.get("sha256") or "").strip().casefold()
    return f"{name}:{digest}" if name and re.fullmatch(r"[a-f0-9]{64}", digest) else ""


def exact_cross_wave_replay_eligible(
    provider: str, candidate: dict[str, Any], replayed: set[str],
) -> bool:
    key = sandbox_exploration_replay_key(provider, candidate)
    if not key:
        return False
    previous = {
        row for row in replayed
        if isinstance(row, str) and row.startswith(cid(provider) + ":")
        and re.fullmatch(r"[a-f0-9]{64}", row.split(":", 1)[1])
    }
    if key in previous or len(previous) >= MAX_EXACT_PLAYER_REPLAYS_PER_PROVIDER:
        return False
    if not previous:
        return True
    marker = candidate.get("brain_cross_wave_exploration_parent")
    successor = marker.get("causalSuccessor") if isinstance(marker, dict) else None
    return bool(
        isinstance(successor, dict)
        and successor.get("profile") == "external_player_script_request_bootstrap_v1"
        and successor.get("sourceChildSha256") == key.split(":", 1)[1]
        and successor.get("identitySafe") is True
        and successor.get("proofAuthority") is False
        and successor.get("publicationAuthority") is False
    )


def capture_cross_wave_exploration_parents(
    stage: Path,
    registry_path: Path,
    eligible_providers: set[str] | None = None,
    *,
    source_wave: int = 0,
) -> dict[str, dict[str, Any]]:
    """Capture exact safe-progress bytes for sandbox-only reuse in a later wave.

    This does not create publication authority. Only Deep candidates explicitly
    marked as non-publishable exploration parents are eligible, and the exact
    bytes must still match the candidate SHA. The next wave will retest these
    bytes as its baseline before any further mutation.
    """
    registry = load(registry_path, {})
    # None means explicitly unscoped (legacy callers); an empty set is a
    # caller-owned empty cohort, never permission to capture every provider.
    selected = None if eligible_providers is None else {
        cid(value) for value in eligible_providers if cid(value)
    }
    out: dict[str, dict[str, Any]] = {}
    if selected is not None and not selected:
        return out
    providers_root = (stage / "providers").resolve()
    for candidate in registry.get("candidates") or []:
        if not isinstance(candidate, dict):
            continue
        marker = candidate.get("brain_exploration_parent")
        if not isinstance(marker, dict) or marker.get("productionAccepted") is not False:
            continue
        if candidate.get("provider_base_change_authorized"):
            continue
        provider = cid(candidate.get("canonical_id") or candidate.get("upstream_id"))
        if not provider or (selected is not None and provider not in selected):
            continue
        local_path = str(candidate.get("local_path") or "").strip()
        if not local_path:
            continue
        source = (stage / local_path).resolve()
        try:
            source.relative_to(providers_root)
        except ValueError:
            continue
        if not source.is_file():
            continue
        payload = source.read_bytes()
        digest = hashlib.sha256(payload).hexdigest()
        expected = str(candidate.get("sha256") or "").strip().casefold()
        # A missing/truncated hash cannot be silently replaced by the file
        # hash: only previously identified generated child bytes may cross
        # into the next Brain wave. Never manufacture source provenance.
        if not re.fullmatch(r"[a-f0-9]{64}", expected) or expected != digest:
            continue
        carried = copy.deepcopy(candidate)
        carried["sha256"] = digest
        carried["brain_cross_wave_exploration_parent"] = {
            "sourceWave": max(0, int(source_wave)),
            "sandboxOnly": True,
            "publicationAuthority": False,
            "requiresBaselineRetest": True,
        }
        out[provider] = {
            "candidate": carried,
            "bytes": payload,
        }
    return out



def executed_nonprogress_script_followups(summary: dict[str, Any]) -> set[str]:
    """Only executed exact-byte script probes that failed without causal gain.

    A suggested-but-unexecuted profile or a progressed child cannot suppress
    a new strategy. Publication/acceptance is handled by independent gates.
    """
    attempts = [row for row in summary.get("attemptDiagnostics") or [] if isinstance(row, dict)]
    profile = "external_player_script_request_bootstrap_v1"
    def identity(row: dict[str, Any]) -> tuple[str, str, int] | None:
        if str(row.get("profile") or "") != profile:
            return None
        provider = cid(row.get("provider"))
        digest = str(row.get("repairSha256") or "").lower()
        round_number = row.get("round")
        if (not provider or not re.fullmatch(r"[a-f0-9]{64}", digest)
                or type(round_number) is not int or not 1 <= round_number <= 5):
            return None
        return (provider, digest, round_number)
    generated = {
        record for row in attempts
        if row.get("phase") == "attempts" and row.get("status") == "generated"
        if (record := identity(row)) is not None
    }
    progressed = {
        record for row in attempts
        if row.get("phase") == "exploration_progress"
        if (record := identity(row)) is not None
    }
    rejected = {
        record for row in attempts
        if row.get("phase") == "rejected"
        and row.get("status") in {"no_streams", "runtime_error", "unavailable"}
        if (record := identity(row)) is not None
        and record in generated and record not in progressed
    }
    return {provider for provider, _digest, _round in rejected}


def attach_cross_wave_player_script_followups(
    captured: dict[str, dict[str, Any]],
    diagnostics: list[dict[str, Any]],
    preferred_handoffs: dict[str, Any],
    source_plans: dict[str, Any] | None = None,
    *,
    previously_failed_script_followups: set[str] | None = None,
) -> list[str]:
    """Bind the Brain's *executed* HTML-player successor to exact child bytes.

    This is one-hop hypothesis ordering, not a FORCE override or media proof.
    A preferred label, historic parent, or staged JS alone is insufficient.
    """
    if not isinstance(preferred_handoffs, dict) or not isinstance(diagnostics, list):
        return []
    bound: list[str] = []
    for provider, record in captured.items():
        if not isinstance(record, dict):
            continue
        def skip(reason: str) -> None:
            # Enum only. Never log observed URLs, JS, headers or requests.
            print(f"FIELD_PROVIDER_BRAIN_EXACT_CAUSAL_SKIP provider={provider} reason={reason} publication=false", flush=True)
        candidate = record.get("candidate")
        payload = record.get("bytes")
        raw_hint = preferred_handoffs.get(provider)
        if provider in (previously_failed_script_followups or set()):
            skip("script_successor_already_executed_without_frontier_gain")
            continue
        # A caller-supplied publication/proof claim must be refused, not
        # silently laundered into false by the sanitizing projection.
        if (
            not isinstance(raw_hint, dict)
            or raw_hint.get("proofAuthority") is not False
            or raw_hint.get("publicationAuthority") is not False
        ):
            skip("untrusted_source_handoff")
            continue
        hint = sanitize_followup_metadata(raw_hint)
        if not isinstance(candidate, dict) or not isinstance(payload, (bytes, bytearray)) or not hint:
            skip("missing_executed_child_or_sanitized_handoff")
            continue
        if (
            hint.get("profile") != "external_player_script_request_bootstrap_v1"
            or hint.get("failureClass") != "media_extraction_gap"
            or hint.get("reason") != "player_html_has_unfetched_same_origin_script_resources"
            or hint.get("deepestStage") != "player"
            or "html" not in (hint.get("playerResponseKinds") or [])
            or "same_origin" not in (hint.get("playerScriptResourceOrigins") or [])
            or hint.get("proofAuthority") is True
            or hint.get("publicationAuthority") is True
        ):
            skip("player_script_signature_unqualified")
            continue
        source_profile = str(hint.get("sourceProfile") or "").strip().casefold()
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", source_profile):
            skip("invalid_source_profile")
            continue
        counts = (
            "successfulPlayerResponseCount",
            "successfulPlayerResponseDelta",
            "playerScriptResourceCount",
            "playerScriptResourceDelta",
        )
        if any(type(hint.get(key)) is not int or not 0 < hint[key] <= 100000 for key in counts):
            skip("nonpositive_player_or_script_delta")
            continue
        if (
            type(hint.get("externalScriptBootstrapRequestCount")) is not int
            or hint["externalScriptBootstrapRequestCount"] != 0
            or hint["playerScriptResourceDelta"] > hint["playerScriptResourceCount"]
        ):
            skip("script_bootstrap_already_executed_or_invalid")
            continue
        digest = hashlib.sha256(bytes(payload)).hexdigest()
        if str(candidate.get("sha256") or "").casefold() != digest:
            skip("executed_child_sha_drift")
            continue
        marker = candidate.get("brain_cross_wave_exploration_parent")
        if not isinstance(marker, dict) or marker.get("sandboxOnly") is not True:
            skip("missing_sandbox_source_marker")
            continue
        history = candidate.get("brain_exploration_history")
        matches = []
        for event in history if isinstance(history, list) else []:
            if not isinstance(event, dict):
                continue
            network = event.get("network_execution")
            delta = event.get("network_execution_delta")
            if (
                event.get("profile") != source_profile
                or event.get("accepted") is not False
                or event.get("explorationOnly") is not True
                or not isinstance(network, dict) or not isinstance(delta, dict)
                or network.get("deepestStage") != "player"
                or not {"src_attribute", "inline_import"} & set(network.get("playerScriptResourceLocations") or [])
                or "same_origin" not in (network.get("playerScriptResourceOrigins") or [])
                or type(network.get("externalScriptBootstrapRequestCount")) is not int
                or network["externalScriptBootstrapRequestCount"] != 0
                or any(network.get(key) != hint.get(key) for key in (
                    "successfulPlayerResponseCount", "playerScriptResourceCount",
                ))
                or any(delta.get(key) != hint.get(key) for key in (
                    "successfulPlayerResponseDelta", "playerScriptResourceDelta",
                ))
            ):
                continue
            before = event.get("identity_contradictions_before")
            after = event.get("identity_contradictions_after")
            if type(before) is not int or type(after) is not int or before < 0 or after != 0:
                continue
            matches.append(event)
        if len(matches) != 1:
            source_events = [event for event in (history or []) if isinstance(event, dict)
                             and event.get("profile") == source_profile]
            # Identity, script-location and counter mismatches are separated
            # by the next source-evidence run without exposing private fields.
            residual_identity = any(type(event.get("identity_contradictions_after")) is int
                                    and event["identity_contradictions_after"] != 0
                                    for event in source_events)
            skip("unresolved_identity_contradictions" if residual_identity
                 else "no_unique_source_exploration_network_match")
            continue
        generated = [
            row for row in diagnostics
            if isinstance(row, dict)
            and cid(row.get("provider")) == provider
            and row.get("phase") == "attempts"
            and row.get("status") == "generated"
            and row.get("profile") == source_profile
            and row.get("repairSha256") == digest
        ]
        explored = [
            row for row in diagnostics
            if isinstance(row, dict)
            and cid(row.get("provider")) == provider
            and row.get("phase") == "exploration_progress"
            and row.get("profile") == source_profile
            and row.get("repairSha256") == digest
        ]
        if len(generated) != 1 or len(explored) != 1:
            skip("no_unique_generated_and_explored_child")
            continue
        round_number = generated[0].get("round")
        if type(round_number) is not int or not 1 <= round_number <= 5 or explored[0].get("round") != round_number:
            skip("source_round_drift")
            continue
        generated_parent = str(generated[0].get("parentSha256") or "").strip().casefold()
        # Deep consumes runtime_repair when the executed child is selected:
        # its immutable parent/round provenance is preserved in the *executed*
        # exploration_history event, not on the final candidate. Requiring a
        # stale runtime_repair object made every real successor unbindable.
        source_event = matches[0]
        executed_parent = str(source_event.get("parent_sha256") or "").strip().casefold()
        source_marker = candidate.get("brain_exploration_parent")
        if (
            not re.fullmatch(r"[a-f0-9]{64}", generated_parent)
            or executed_parent != generated_parent
            or source_event.get("round") != round_number
            or not isinstance(source_marker, dict)
            or source_marker.get("round") != round_number
            or source_marker.get("productionAccepted") is not False
        ):
            skip("source_parent_sha_drift")
            continue
        raw_hint["sourceParentSha256"] = generated_parent
        raw_hint["sourceChildSha256"] = digest
        raw_hint["sourceChildRound"] = round_number
        # The adaptive generator consumes selected Brain failure/variant.
        # Without the original executable recipe, a published-only replay
        # cannot reproduce the actual child. Transfer bounded plan ENUMS
        # only for this uniquely source-matched, non-LLM, single-hop case.
        # The final provider-level Brain summary may contain a newer plan
        # than the one which generated this exact child (especially after
        # two Deep rounds). Prefer the immutable source-executed snapshot
        # copied onto these generated child bytes, then the summary fallback.
        # Both must still match the generated parent SHA/profile and the
        # non-LLM, one-hop allowlist below.
        # The source-executed event is immutable after Deep round N.
        # The live candidate brain_repair_plan can be overwritten by N+1,
        # even if N+1 is rejected and no new bytes are selected.
        source_context_plan = source_event.get("source_generation_plan")
        if "source_generation_plan" in source_event:
            plan_candidates = [source_context_plan] if isinstance(source_context_plan, dict) else []
        else:
            executed_plan = candidate.get("brain_repair_plan")
            plan_candidates = ([executed_plan] if isinstance(executed_plan, dict) else [])
            plan_candidates.extend(
                value for value in (source_plans if isinstance(source_plans, dict) else {}).values()
                if isinstance(value, dict)
            )
        for value in plan_candidates:
            evolved = str(value.get("postExhaustionStrategyProfile") or "").strip().casefold()
            if evolved:
                from adaptive_runtime import runtime_repair as adaptive
                if evolved != source_profile or not adaptive._is_causal_strategy_profile(evolved):
                    continue
            if (cid(value.get("providerId")) != provider
                    or str(value.get("parentArtifactSha256") or "").casefold() != generated_parent
                    or value.get("action") != "probe-targeted-repair"
                    or source_profile not in (value.get("allowedProfiles") or [])
                    or value.get("llmAdvisorApplied") is True
                    or value.get("historicalStrategyProfile")):
                continue
            variant = value.get("experimentVariant")
            generation = value.get("experimentGeneration")
            failure = str(value.get("failureClass") or "").strip().casefold()
            categories = value.get("targetCategories")
            negative_memory_matches = value.get("negativeMemoryMatches")
            if (
                failure in {"search_gap", "route_proven_gap", "chain_terminal_gap",
                            "media_extraction_gap", "variant_coverage_gap",
                            "transport_blocked", "unknown_failure"}
                and type(variant) is int and 0 <= variant <= 4
                and type(generation) is int and 1 <= generation <= 8
                and isinstance(categories, list) and len(categories) <= 3
                and all(item in {"movie", "tv", "anime"} for item in categories)
                and len(set(categories)) == len(categories)
                and type(negative_memory_matches) is int
                and 0 <= negative_memory_matches <= 10000
            ):
                raw_hint["sourceFailureClass"] = failure
                raw_hint["sourceExperimentVariant"] = variant
                raw_hint["sourceExperimentGeneration"] = generation
                raw_hint["sourceTargetCategories"] = list(categories)
                raw_hint["sourceNegativeMemoryMatches"] = negative_memory_matches
                if evolved:
                    raw_hint["sourcePostExhaustionStrategyProfile"] = evolved
            break
        # Preserve only exact, sanitized templates that generated this
        # already-source-executed child. Do not retain raw URLs or headers.
        from fast_child_observation_context import safe_observation_recipes
        # Only the source-executed generation event may transfer observation
        # templates. Live candidate recipes might belong to a rejected round,
        # and a historical event without recipes must fail closed instead.
        from adaptive_runtime import runtime_repair as adaptive
        observed_templates = safe_observation_recipes(
            source_event.get("source_observed_request_recipes"),
            owned_hosts=adaptive.provider_owned_observation_origins(candidate),
        )
        if observed_templates:
            raw_hint["sourceObservedRequestRecipes"] = observed_templates
        marker["causalSuccessor"] = {
            "profile": "external_player_script_request_bootstrap_v1",
            "failureClass": "media_extraction_gap",
            "sourceProfile": source_profile,
            "sourceChildSha256": digest,
            "sourceRound": round_number,
            "deepestStage": "player",
            "successfulPlayerResponseCount": hint["successfulPlayerResponseCount"],
            "playerScriptResourceCount": hint["playerScriptResourceCount"],
            "playerScriptResourceDelta": hint["playerScriptResourceDelta"],
            "externalScriptBootstrapRequestCount": 0,
            "identitySafe": True,
            "proofAuthority": False,
            "publicationAuthority": False,
        }
        bound.append(provider)
    return sorted(bound)

def replayable_next_wave_parents(
    deferred: set[str],
    captured: dict[str, dict[str, Any]],
    replayed: set[str],
    *,
    wave: int,
    max_waves: int,
    budget_remaining_seconds: float,
    min_start_batch_seconds: int,
) -> set[str]:
    """Retest one exact nonpublishable player-frontier child before LEARN.

    An executed, source-pinned exploration parent can arrive as exhausted
    Learning debt in the same wave that discovered it. Without this one-hop
    exception, the Brain removes the provider from remaining before its next
    wave can consume the already-captured exact bytes. Never bypass the
    caller-owned wave/budget cap or repeat a child that already got its retest.
    """
    if wave >= max_waves or budget_remaining_seconds < min_start_batch_seconds:
        return set()
    wanted = deferred
    chosen: set[str] = set()
    for provider in sorted(wanted):
        record = captured.get(provider)
        if not isinstance(record, dict):
            continue
        candidate = record.get("candidate")
        payload = record.get("bytes")
        if not isinstance(candidate, dict) or not isinstance(payload, (bytes, bytearray)):
            continue
        marker = candidate.get("brain_exploration_parent")
        cross = candidate.get("brain_cross_wave_exploration_parent")
        if (
            not isinstance(marker, dict)
            or marker.get("productionAccepted") is not False
            or not isinstance(cross, dict)
            or cross.get("sandboxOnly") is not True
            or cross.get("publicationAuthority") is not False
            or cross.get("requiresBaselineRetest") is not True
            or candidate.get("provider_base_change_authorized")
            or cid(candidate.get("canonical_id") or candidate.get("upstream_id")) != provider
            or str(candidate.get("sha256") or "").casefold()
               != hashlib.sha256(bytes(payload)).hexdigest()
        ):
            continue
        if not exact_cross_wave_replay_eligible(provider, candidate, replayed):
            continue
        chosen.add(provider)
    return chosen


def apply_cross_wave_exploration_parents(
    stage: Path,
    registry_path: Path,
    carryover: dict[str, dict[str, Any]],
    providers: list[str] | set[str],
    *,
    target_wave: int = 0,
    already_replayed: set[str] | None = None,
) -> list[str]:
    """Overlay exact sandbox parents only once per provider across all waves.

    A later strategy rotation may still select the same provider. It must not
    silently overwrite that wave's freshly published baseline with a child
    whose one authorized retest was already executed.
    """
    used = set(already_replayed or set())
    wanted = {cid(value) for value in providers if cid(value)}
    if not wanted or not carryover:
        return []
    registry = load(registry_path, {})
    candidates = [
        copy.deepcopy(row)
        for row in registry.get("candidates") or []
        if isinstance(row, dict)
    ]
    providers_root = (stage / "providers").resolve()
    applied: list[str] = []
    for index, fresh in enumerate(candidates):
        provider = cid(fresh.get("canonical_id") or fresh.get("upstream_id"))
        record = carryover.get(provider)
        if provider not in wanted or not isinstance(record, dict):
            continue
        carried = copy.deepcopy(record.get("candidate"))
        payload = record.get("bytes")
        if not isinstance(carried, dict) or not isinstance(payload, (bytes, bytearray)):
            continue
        marker = carried.get("brain_exploration_parent")
        cross = carried.get("brain_cross_wave_exploration_parent")
        if (
            not isinstance(marker, dict)
            or marker.get("productionAccepted") is not False
            or not isinstance(cross, dict)
            or cross.get("sandboxOnly") is not True
            or cross.get("publicationAuthority") is not False
            or carried.get("provider_base_change_authorized")
        ):
            continue
        local_path = str(carried.get("local_path") or "").strip()
        target = (stage / local_path).resolve()
        try:
            target.relative_to(providers_root)
        except ValueError:
            continue
        digest = hashlib.sha256(bytes(payload)).hexdigest()
        if (str(carried.get("sha256") or "").casefold() != digest
                or not exact_cross_wave_replay_eligible(provider, carried, used)):
            continue
        carried["key"] = str(fresh.get("key") or carried.get("key") or "")
        carried["brain_cross_wave_exploration_parent"] = {
            **cross,
            "targetWave": max(0, int(target_wave)),
            "sandboxOnly": True,
            "publicationAuthority": False,
            "requiresBaselineRetest": True,
        }
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(bytes(payload))
        candidates[index] = carried
        applied.append(provider)
    if applied:
        registry["candidates"] = candidates
        registry["candidate_count"] = len(candidates)
        registry["canonical_provider_count"] = len({
            cid(row.get("canonical_id") or row.get("upstream_id"))
            for row in candidates
            if cid(row.get("canonical_id") or row.get("upstream_id"))
        })
        write(registry_path, registry)
        print(
            "FIELD_PROVIDER_BRAIN_CROSS_WAVE_EXPLORATION_APPLIED "
            f"wave={max(0, int(target_wave))} providers={','.join(sorted(applied))}",
            flush=True,
        )
    return sorted(applied)


def advisor_wave_budget(
    provider_ids: list[str] | set[str],
    guidance_path: Path | None = None,
) -> int:
    """Return same-run advisor hypothesis budget, bounded to 3.

    External guidance is already sanitized and negative-memory filtered before
    reaching Repair. Distinct experiment fingerprints therefore represent
    genuinely untried advisor hypotheses. Generic providers without advisor
    hypotheses remain at the caller's normal wave budget.
    """
    path = guidance_path
    if path is None:
        raw = str(os.environ.get("NIAKVIO_BRAIN_LLM_GUIDANCE") or "").strip()
        path = Path(raw).resolve() if raw else None
    if path is None or not path.is_file():
        return 1
    payload = load(path, {})
    selected = {cid(value) for value in provider_ids if cid(value)}
    by_provider: dict[str, set[str]] = {}
    for row in payload.get("rows") or []:
        if not isinstance(row, dict):
            continue
        provider = cid(row.get("providerId"))
        fingerprint = str(row.get("experimentFingerprint") or "").strip().casefold()
        if (
            provider not in selected
            or str(row.get("targetLayer") or "").strip().casefold() != "provider"
            or row.get("priorOnly") is not True
            or len(fingerprint) != 64
            or any(ch not in "0123456789abcdef" for ch in fingerprint)
        ):
            continue
        by_provider.setdefault(provider, set()).add(fingerprint)
    return max(
        1,
        min(
            3,
            max((len(values) for values in by_provider.values()), default=0),
        ),
    )



META_GAP_FAILURE_FAMILIES = {
    "route_proven_gap": "route-terminal",
    "provider_transport_gap": "route-terminal",
    "transport_blocked": "route-terminal",
    "search_gap": "route-terminal",
    "content_identity_gap": "content-identity",
    "chain_terminal_gap": "terminal-media",
    "media_extraction_gap": "terminal-media",
    "variant_coverage_gap": "terminal-media",
    "playback_context_gap": "terminal-media",
    "candidate_replay_gap": "candidate-replay",
}
META_GAP_PROFILE_BY_FAILURE = {
    "route_proven_gap": "proven_route_terminal_traversal_v1",
    "provider_transport_gap": "provider_origin_failover_v1",
    "transport_blocked": "provider_origin_failover_v1",
    "search_gap": "search_contract_inference_v1",
    "content_identity_gap": "identity_alias_search_traversal_v1",
    "chain_terminal_gap": "chain_terminal_extractor_v1",
    "media_extraction_gap": "player_media_extractor_v1",
    "variant_coverage_gap": "player_media_extractor_v1",
    "playback_context_gap": "player_media_extractor_v1",
    "candidate_replay_gap": "retained_candidate_replay_v1",
    "unknown_failure": "adaptive_runtime_recovery",
    "runtime_contract_drift": "adaptive_runtime_recovery",
}


def _canon_failure(value: object) -> str:
    return str(value or "").strip().casefold().replace("-", "_")


def _meta_gap_scheduler_profile(row: dict[str, Any], current_failure: str) -> str:
    source = _canon_failure(row.get("failureClass"))
    current = _canon_failure(current_failure)
    declared = str(row.get("profile") or "").strip().casefold()
    source_family = META_GAP_FAILURE_FAMILIES.get(source, "")
    current_family = META_GAP_FAILURE_FAMILIES.get(current, "")
    if declared and (source == current or (source_family and source_family == current_family)):
        return declared
    return META_GAP_PROFILE_BY_FAILURE.get(current, "")


def _rebind_meta_gap_experiment(experiment: dict[str, Any], failure_class: str) -> dict[str, Any]:
    current = _canon_failure(failure_class)
    next_value = copy.deepcopy(experiment)
    if current in {"provider_transport_gap", "transport_blocked"}:
        next_value["routePolicy"] = "owned_plus_peer"
        next_value["recipePolicy"] = "current_plus_provider"
        next_value["roleOrder"] = ["api", "detail", "search", "player", "source", "episode", "other"]
        next_value["terminalOnly"] = False
        next_value["sessionBootstrap"] = True
        next_value["responseSalvage"] = True
        next_value["documentRequestMining"] = True
    elif current == "content_identity_gap":
        next_value["routePolicy"] = "owned_plus_peer_generic"
        next_value["recipePolicy"] = "current_plus_provider_peer"
        next_value["roleOrder"] = ["search", "detail", "api", "episode", "player", "source", "other"]
        next_value["terminalOnly"] = False
        next_value["aliasSearch"] = True
        next_value["responseSalvage"] = True
        next_value["documentRequestMining"] = True
        next_value["sessionBootstrap"] = False
    elif current in {"route_proven_gap", "search_gap"}:
        next_value["routePolicy"] = "owned_plus_peer_generic"
        next_value["recipePolicy"] = "current_plus_provider_peer"
        next_value["roleOrder"] = (
            ["search", "api", "detail", "player", "source", "episode", "other"]
            if current == "search_gap"
            else ["search", "detail", "api", "episode", "player", "source", "other"]
        )
        next_value["terminalOnly"] = False
        next_value["aliasSearch"] = True
        next_value["responseSalvage"] = True
        next_value["documentRequestMining"] = True
    elif current in {
        "chain_terminal_gap",
        "media_extraction_gap",
        "variant_coverage_gap",
        "playback_context_gap",
    }:
        next_value["routePolicy"] = "owned_only" if current == "playback_context_gap" else "owned_plus_peer"
        next_value["recipePolicy"] = "current_plus_provider_peer"
        next_value["roleOrder"] = ["player", "source", "api", "episode", "detail", "search", "other"]
        next_value["terminalOnly"] = True
        next_value["responseSalvage"] = True
        next_value["documentRequestMining"] = True
        next_value["maxDepth"] = max(5, int(next_value.get("maxDepth") or 5))
        next_value["maxEmbeds"] = max(28, int(next_value.get("maxEmbeds") or 28))
    elif current == "candidate_replay_gap":
        next_value["routePolicy"] = "owned_only"
        next_value["recipePolicy"] = "current_plus_provider"
        next_value["roleOrder"] = ["player", "api", "source", "detail", "episode", "search", "other"]
        next_value["terminalOnly"] = False
        next_value["aliasSearch"] = True
        next_value["responseSalvage"] = True
        next_value["documentRequestMining"] = True
        next_value["sessionBootstrap"] = True
    else:
        next_value["responseSalvage"] = True
        next_value["documentRequestMining"] = True
        next_value["sessionBootstrap"] = True
    return next_value


def _rotate_meta_gap_experiment(
    experiment: dict[str, Any],
    failure_class: str,
    generation: int,
) -> dict[str, Any]:
    next_value = _rebind_meta_gap_experiment(experiment, failure_class)
    step = max(0, int(generation))
    if step:
        roles = [str(value) for value in next_value.get("roleOrder") or []]
        if len(roles) > 1:
            rotate = step % len(roles)
            next_value["roleOrder"] = [*roles[rotate:], *roles[:rotate]]
        current = _canon_failure(failure_class)
        if current in {"provider_transport_gap", "transport_blocked"}:
            routes = ["owned_plus_peer", "owned_only", "owned_plus_peer_generic"]
            recipes = ["current_plus_provider", "current_plus_provider_peer", "current_only"]
            next_value["routePolicy"] = routes[step % len(routes)]
            next_value["recipePolicy"] = recipes[(step + 1) % len(recipes)]
            next_value["sessionBootstrap"] = True if step % 2 == 0 else bool(next_value.get("sessionBootstrap"))
        elif current == "content_identity_gap":
            routes = ["owned_plus_peer_generic", "owned_only", "owned_plus_peer"]
            recipes = ["current_plus_provider_peer", "current_plus_provider", "current_only"]
            next_value["routePolicy"] = routes[step % len(routes)]
            next_value["recipePolicy"] = recipes[step % len(recipes)]
            next_value["aliasSearch"] = True
            next_value["terminalOnly"] = False
        elif current in {"route_proven_gap", "search_gap"}:
            routes = ["owned_plus_peer_generic", "owned_plus_peer", "owned_only"]
            recipes = ["current_plus_provider_peer", "current_plus_provider", "current_only"]
            next_value["routePolicy"] = routes[step % len(routes)]
            next_value["recipePolicy"] = recipes[step % len(recipes)]
            next_value["aliasSearch"] = True
        elif current in {
            "chain_terminal_gap",
            "media_extraction_gap",
            "variant_coverage_gap",
            "playback_context_gap",
        }:
            next_value["routePolicy"] = "owned_only" if step % 2 == 0 else "owned_plus_peer"
            next_value["recipePolicy"] = "current_plus_provider_peer" if step % 3 == 0 else "current_plus_provider"
            next_value["terminalOnly"] = True
        elif current == "candidate_replay_gap":
            next_value["routePolicy"] = "owned_only" if step % 2 == 0 else "owned_plus_peer"
            next_value["recipePolicy"] = "current_plus_provider" if step % 3 == 0 else "current_plus_provider_peer"
            next_value["aliasSearch"] = True
            next_value["sessionBootstrap"] = True
        else:
            routes = ["owned_plus_peer", "owned_plus_peer_generic", "owned_only"]
            recipes = ["current_plus_provider", "current_plus_provider_peer", "current_only"]
            next_value["routePolicy"] = routes[step % len(routes)]
            next_value["recipePolicy"] = recipes[step % len(recipes)]
            next_value["aliasSearch"] = step % 2 == 1 or bool(next_value.get("aliasSearch"))
            next_value["sessionBootstrap"] = step % 2 == 0 or bool(next_value.get("sessionBootstrap"))
    next_value["maxDepth"] = min(6, max(2, int(next_value.get("maxDepth") or 4) + step // 4))
    next_value["maxPages"] = min(36, max(6, int(next_value.get("maxPages") or 18) + (step % 4) * 2))
    next_value["maxEmbeds"] = min(40, max(6, int(next_value.get("maxEmbeds") or 16) + (step % 5)))
    next_value["maxRecipePasses"] = min(6, max(1, int(next_value.get("maxRecipePasses") or 4) + step // 5))
    return next_value


def _meta_gap_scheduler_fingerprints(
    row: dict[str, Any],
    current_failure: str,
) -> set[tuple[str, str]]:
    profile = _meta_gap_scheduler_profile(row, current_failure)
    experiment = row.get("experiment") if isinstance(row.get("experiment"), dict) else {}
    source_failure = _canon_failure(row.get("failureClass"))
    current = _canon_failure(current_failure)
    source_fingerprint = str(row.get("experimentFingerprint") or "").strip().casefold()
    if not profile or not experiment:
        return set()
    # Node executes an exactly compatible meta-gap experiment as synthesized:
    # no planner-side rebind and no generation rotation. Mirror that identity
    # here so scheduler wave accounting cannot invent three phantom attempts.
    if (
        source_failure == current
        and len(source_fingerprint) == 64
        and all(ch in "0123456789abcdef" for ch in source_fingerprint)
    ):
        return {(profile, source_fingerprint)}
    output: set[tuple[str, str]] = set()
    for generation in range(3):
        rotated = _rotate_meta_gap_experiment(experiment, current_failure, generation)
        fingerprint = hashlib.sha256(
            json.dumps(rotated, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        output.add((profile, fingerprint))
    return output


def untried_advisor_fingerprints(
    provider_ids: list[str] | set[str],
    guidance_path: Path | None = None,
    failure_classes: dict[str, str] | None = None,
) -> dict[str, set[tuple[str, str]]]:
    """Return planner-executable untried (profile, fingerprint) pairs.

    Meta-gap source fingerprints are not executable identities. Mirror the Node
    planner's bounded three derived experiments so scheduler wave accounting and
    planner eligibility cannot disagree.
    """
    path = guidance_path
    if path is None:
        raw = str(os.environ.get("NIAKVIO_BRAIN_LLM_GUIDANCE") or "").strip()
        path = Path(raw).resolve() if raw else None
    if path is None or not path.is_file():
        return {}
    payload = load(path, {})
    selected = {cid(value) for value in provider_ids if cid(value)}
    candidates: dict[str, set[tuple[str, str]]] = {}
    for row in payload.get("rows") or []:
        if not isinstance(row, dict):
            continue
        provider = cid(row.get("providerId"))
        profile = str(row.get("profile") or "").strip().casefold()
        fingerprint = str(row.get("experimentFingerprint") or "").strip().casefold()
        if (
            provider not in selected
            or str(row.get("targetLayer") or "").strip().casefold() != "provider"
            or row.get("priorOnly") is not True
            or not profile
            or len(fingerprint) != 64
            or any(ch not in "0123456789abcdef" for ch in fingerprint)
        ):
            continue
        guidance_kind = str(row.get("guidanceKind") or "").strip().casefold()
        strategy = str(row.get("strategy") or "").strip().casefold().replace("-", "_")
        source_failure = _canon_failure(row.get("failureClass"))
        current_failure = _canon_failure((failure_classes or {}).get(provider) or source_failure)
        source_family = META_GAP_FAILURE_FAMILIES.get(source_failure, source_failure)
        current_family = META_GAP_FAILURE_FAMILIES.get(current_failure, current_failure)
        is_meta_gap = guidance_kind == "meta-gap-synthesis" or strategy.startswith("meta_gap_")
        if is_meta_gap:
            derived = _meta_gap_scheduler_fingerprints(row, current_failure)
            if derived:
                candidates.setdefault(provider, set()).update(derived)
                continue
        else:
            # Mirror llmFailureCompatibility(): ordinary advisor rows are only
            # executable for exact/same-family drift. Cross-family rebinding is
            # reserved for explicit meta-gap synthesis.
            compatible = (
                not source_failure
                or source_failure == current_failure
                or (source_family and source_family == current_family)
            )
            if not compatible:
                continue
        candidates.setdefault(provider, set()).add((profile, fingerprint))

    failed: dict[str, set[tuple[str, str]]] = {}
    executed_profile_family: dict[tuple[str, str, str], set[str]] = {}
    memory = load(REPAIR_MEMORY, {})
    entries: list[dict[str, Any]] = []
    if isinstance(memory.get("entries"), list):
        entries.extend(row for row in memory.get("entries") or [] if isinstance(row, dict))
    experiment_memory = memory.get("experimentMemory")
    if isinstance(experiment_memory, dict) and isinstance(experiment_memory.get("entries"), list):
        entries.extend(row for row in experiment_memory.get("entries") or [] if isinstance(row, dict))
    for row in entries:
        provider = cid(row.get("providerId"))
        profile = str(row.get("profile") or "").strip().casefold()
        fingerprint = str(row.get("llmAdvisorExperimentFingerprint") or "").strip().casefold()
        failure = _canon_failure(row.get("failureClass"))
        family = META_GAP_FAILURE_FAMILIES.get(failure, failure)
        valid_fingerprint = (
            len(fingerprint) == 64
            and all(ch in "0123456789abcdef" for ch in fingerprint)
        )
        if provider in selected and profile and valid_fingerprint:
            if is_executed_negative_experiment(row):
                failed.setdefault(provider, set()).add((profile, fingerprint))
            if (
                row.get("executionObserved") is True
                and is_executed_negative_experiment(row)
                and (
                    int(row.get("consecutiveFailures") or 0) >= 1
                    or int(row.get("failures") or 0) >= 1
                    or int(row.get("progresses") or 0) >= 1
                )
            ):
                executed_profile_family.setdefault(
                    (provider, family, profile), set()
                ).add(fingerprint)

    guidance_family: dict[tuple[str, str, str], str] = {}
    for row in payload.get("rows") or []:
        if not isinstance(row, dict):
            continue
        provider = cid(row.get("providerId"))
        if provider not in selected:
            continue
        current_failure = _canon_failure(
            (failure_classes or {}).get(provider) or row.get("failureClass")
        )
        family = META_GAP_FAILURE_FAMILIES.get(current_failure, current_failure)
        profile = _meta_gap_scheduler_profile(row, current_failure)
        source_fingerprint = str(row.get("experimentFingerprint") or "").strip().casefold()
        if profile and source_fingerprint:
            guidance_family[(provider, profile, source_fingerprint)] = family

    output: dict[str, set[tuple[str, str]]] = {}
    for provider, values in candidates.items():
        remaining: set[tuple[str, str]] = set()
        provider_rows = [
            row for row in payload.get("rows") or []
            if isinstance(row, dict) and cid(row.get("providerId")) == provider
        ]
        pair_family: dict[tuple[str, str], str] = {}
        for row in provider_rows:
            source_failure = _canon_failure(row.get("failureClass"))
            current_failure = _canon_failure(
                (failure_classes or {}).get(provider) or source_failure
            )
            source_family = META_GAP_FAILURE_FAMILIES.get(source_failure, source_failure)
            current_family = META_GAP_FAILURE_FAMILIES.get(current_failure, current_failure)
            guidance_kind = str(row.get("guidanceKind") or "").strip().casefold()
            strategy = str(row.get("strategy") or "").strip().casefold().replace("-", "_")
            is_meta_gap = guidance_kind == "meta-gap-synthesis" or strategy.startswith("meta_gap_")
            if is_meta_gap:
                for pair in _meta_gap_scheduler_fingerprints(row, current_failure):
                    pair_family[pair] = current_family
            else:
                compatible = (
                    not source_failure
                    or source_failure == current_failure
                    or (source_family and source_family == current_family)
                )
                if not compatible:
                    continue
                profile = str(row.get("profile") or "").strip().casefold()
                fingerprint = str(row.get("experimentFingerprint") or "").strip().casefold()
                if profile and fingerprint:
                    pair_family[(profile, fingerprint)] = current_family if not source_family else source_family

        for pair in values - failed.get(provider, set()):
            profile, _fingerprint = pair
            family = pair_family.get(pair, "")
            if len(executed_profile_family.get((provider, family, profile), set())) >= 3:
                continue
            remaining.add(pair)
        if remaining:
            output[provider] = remaining
    return output


def executed_advisor_rotation_pending(
    brain_summary: dict[str, Any],
    *,
    memory_payload: dict[str, Any] | None = None,
) -> set[str]:
    """Return providers whose current advisor hypothesis actually ran and failed.

    Persistent Learning, exact external Brain-LLM and dynamic meta-gap rows are
    all sandbox priors. Once one of those hypotheses really executes and fails
    (or makes non-publishable progress), the same bounded Fast run must be able
    to replan from the new memory instead of immediately handing the provider
    back to Learning. profile_unavailable rows stay excluded because no child
    ran and therefore no causal evidence was produced.
    """
    memory = memory_payload if isinstance(memory_payload, dict) else load(REPAIR_MEMORY, {})
    entries: list[dict[str, Any]] = []
    if isinstance(memory.get("entries"), list):
        entries.extend(row for row in memory.get("entries") or [] if isinstance(row, dict))
    experiment_memory = memory.get("experimentMemory")
    if isinstance(experiment_memory, dict) and isinstance(experiment_memory.get("entries"), list):
        entries.extend(row for row in experiment_memory.get("entries") or [] if isinstance(row, dict))

    executed_failed: set[tuple[str, str, str]] = set()
    for row in entries:
        provider = cid(row.get("providerId"))
        profile = str(row.get("profile") or "").strip().casefold()
        fingerprint = str(row.get("llmAdvisorExperimentFingerprint") or "").strip().casefold()
        if (
            provider
            and profile
            and len(fingerprint) == 64
            and row.get("executionObserved") is True
            and is_executed_negative_experiment(row)
            and int(row.get("consecutiveFailures") or 0) >= 1
        ):
            executed_failed.add((provider, profile, fingerprint))

    out: set[str] = set()
    for plan in (brain_summary.get("plans") or {}).values():
        if not isinstance(plan, dict):
            continue
        if plan.get("llmAdvisorApplied") is not True:
            continue
        guidance_kind = str(plan.get("llmAdvisorGuidanceKind") or "").strip().casefold()
        if guidance_kind not in {
            "meta-gap-synthesis",
            "persistent-learning",
            "external-brain-llm",
        }:
            continue
        if str(plan.get("action") or "") != "probe-targeted-repair":
            continue
        provider = cid(plan.get("providerId"))
        profile = str(plan.get("llmAdvisorProfile") or "").strip().casefold()
        fingerprint = str(plan.get("llmAdvisorExperimentFingerprint") or "").strip().casefold()
        if (provider, profile, fingerprint) in executed_failed:
            out.add(provider)
    return out


def run(*args: str, env: dict[str, str] | None = None, timeout: int | None = None) -> None:
    print("FIELD_PROVIDER_BRAIN_REPAIR_CMD " + " ".join(args), flush=True)
    subprocess.run(
        list(args),
        cwd=ROOT,
        env=env or os.environ.copy(),
        check=True,
        timeout=timeout,
    )


def shard_for(provider: str, count: int) -> int:
    digest = hashlib.sha256(provider.encode("utf-8")).digest()
    return int.from_bytes(digest[:8], "big") % count


def status_payload() -> dict[str, Any]:
    value = load(STATUS, {})
    return value if isinstance(value, dict) else {}


def status_rows(payload: dict[str, Any] | None = None) -> dict[str, dict[str, Any]]:
    payload = payload or status_payload()
    return {
        cid(row.get("provider")): row
        for row in payload.get("providers") or []
        if isinstance(row, dict) and cid(row.get("provider"))
    }


def census_queue(payload: dict[str, Any], *, include_environment: bool) -> set[str]:
    key = "symptomaticProviders" if include_environment else "repairQueue"
    values = payload.get(key)
    if not isinstance(values, list):
        values = payload.get("brainQueue") or []
        if not include_environment:
            rows = status_rows(payload)
            values = [
                value for value in values
                if str((rows.get(cid(value)) or {}).get("status") or "") not in ENVIRONMENT
            ]
    selected = {cid(value) for value in values if cid(value)}
    if not include_environment:
        # Active unresolved Brain rows are actionable even when authority
        # rediscovery kept them out of repairQueue. Pure environment/harness
        # rows stay on their Core transport lane.
        rows = status_rows(payload)
        for value in payload.get("brainQueue") or []:
            provider = cid(value)
            if provider and str((rows.get(provider) or {}).get("status") or "") not in ENVIRONMENT:
                selected.add(provider)
        # Classified blockers are actionable Brain work, not dead ends. They
        # enter the default cohort even when authority rediscovery or a harness
        # label previously kept them out of repairQueue.
        queues = payload.get("blockerQueues")
        if isinstance(queues, dict):
            for values in queues.values():
                if isinstance(values, list):
                    selected.update(cid(value) for value in values if cid(value))
        selected.update(
            provider for provider, row in rows.items()
            if is_actionable_blocker(row) and row.get("brainCheckRequired") is True
        )
    return selected


def current_dynamic_completeness_queue(
    payload: dict[str, Any],
    plan: dict[str, Any] | None = None,
) -> set[str]:
    """Selection-only debt: current non-disabled providers with sharded variant gaps."""
    rows = status_rows(payload)
    if plan is None:
        plan = load(BATCH_PLAN, {})
    status_run = str(payload.get("runId") or "").strip()
    plan_run = str(plan.get("sourceRunId") or "").strip()
    if status_run and plan_run != status_run:
        return set()
    dynamic = {cid(value) for value in plan.get("dynamicVariantProviders") or [] if cid(value)}
    return {
        provider
        for provider in dynamic
        if provider in rows
        and "DISABLED" not in str((rows.get(provider) or {}).get("status") or "").upper()
    }


def live_source_proof_providers(
    path: Path, *, run_id: str,
) -> set[str]:
    """Admit only same-execution provider HTTP route evidence to sandbox Brain.

    Historical route counts, a GitHub-green job, and source title suggestions do
    not authorize any repair. Each row must carry real provider-origin HTTP
    observations, not synthetic TMDB-only fetches. Mutation stays source-only.
    """
    if not path.is_file() or not re.fullmatch(r"[0-9]+", run_id):
        raise ValueError("Brain requires a current-run source report")
    report = load(path, {})
    if not isinstance(report, dict):
        raise ValueError("Brain source proof report must be an object")
    if str(report.get("executionRunId") or "") != run_id:
        raise ValueError("Brain source proof report belongs to another run")
    rows = report.get("providers")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10 or int(report.get("providerCount") or 0) != len(rows):
        raise ValueError("Brain source proof report scope mismatch")
    ids = [cid(row.get("providerId")) for row in rows if isinstance(row, dict)]
    if not all(ids) or len(ids) != len(rows) or len(ids) != len(set(ids)):
        raise ValueError("Brain source proof report provider identity mismatch")
    out: set[str] = set()
    for row in rows:
        status = str(row.get("status") or "").strip().casefold()
        route_proven = status == "proven" and bool(row.get("routes"))
        # The source-discovery family often has a real, non-WAF provider
        # response but ZERO reusable routes. Requiring a route to admit Brain
        # prevented its discovery engine from ever running on NO PROOF cases.
        # This is diagnostic sandbox admission only, not a stream repair.
        source_observed = status == "no-proven-route" and not row.get("routes")
        if not (route_proven or source_observed):
            continue
        if not any(
            isinstance(task, dict)
            and task.get("serverSuccess") is True
            and int(task.get("providerRequestCount") or 0) > 0
            and str(task.get("workerStatus") or "ok").casefold() in
                {"ok", "success", "no_streams", "no-streams"}
            and not any(token in str(task.get("error") or "").casefold()
                for token in ("waf", "captcha", "challenge", "cloudflare", "antibot"))
            and (not route_proven or int(task.get("provenRouteCount") or 0) > 0)
            for task in row.get("tasks") or []
        ):
            continue
        out.add(cid(row["providerId"]))
    return out


def select_targets(
    explicit: list[str],
    *,
    include_environment: bool,
    shard_count: int,
    shard_index: int,
    architecture_force: bool = False,
    source_qualified: set[str] | None = None,
    current_audit_ids: set[str] | None = None,
) -> tuple[list[str], list[str], dict[str, dict[str, Any]]]:
    payload = status_payload()
    rows = status_rows(payload)
    allowed = census_queue(payload, include_environment=include_environment)
    requested = {cid(value) for value in explicit if cid(value)}
    if requested and architecture_force:
        allowed |= current_dynamic_completeness_queue(payload)
    if requested and source_qualified:
        # Real positive provider HTTP routes supply causal hypotheses, not
        # media acceptance. They are never required to choose the current JS.
        allowed |= {
            provider for provider in source_qualified & requested
            if str((rows.get(provider) or {}).get("status") or "").upper()
            in {"NO PROOF", "CHAIN REACHED", "ROUTE PROVEN", "REGRESSION PROVIDER"}
        }
    if requested and current_audit_ids:
        # A first-pass audit MUST run the latest current JS even when Fast
        # found no reusable route. Otherwise NO PROOF providers are skipped
        # precisely when the Brain's source discovery is most needed.
        # This is scoped to the explicit, fresh batch's membership only.
        allowed |= {
            provider for provider in current_audit_ids & requested
            if str((rows.get(provider) or {}).get("status") or "").upper()
            in {"NO PROOF", "CHAIN REACHED", "ROUTE PROVEN", "REGRESSION PROVIDER"}
        }
    if requested:
        candidates = sorted(requested & allowed)
    else:
        candidates = sorted(allowed)
    skipped_environment: list[str] = []
    selected: list[str] = []
    for provider in candidates:
        row = rows.get(provider) or {}
        state = str(row.get("status") or "")
        if not include_environment and state in ENVIRONMENT and not is_actionable_blocker(row):
            skipped_environment.append(provider)
            continue
        if shard_for(provider, shard_count) != shard_index:
            continue
        selected.append(provider)
    return selected, sorted(skipped_environment), rows


def chunks(values: list[str], size: int) -> list[list[str]]:
    return [values[index:index + size] for index in range(0, len(values), size)]


def current_readonly_ffmpeg_witnesses() -> dict[str, dict[str, Any]]:
    """Reverify current JS bytes + live decoded frames before any Repair skip.

    This is only transport/source-episode evidence: never an automatic
    content-ID certification, native NuvioTV proof, or publication authority.
    """
    from build_provider_repair_batch_plan import read_current_byte_decoder_witnesses
    return read_current_byte_decoder_witnesses()


def repair_batches(values: list[str], size: int, *, architecture_force: bool = False) -> list[dict[str, Any]]:
    """Schedule by family/signature, but pack families into bounded executions.

    Family groups remain scheduling/diagnostic priors; the adaptive Brain plans
    each provider independently from current evidence. Running every tiny family
    as a separate Python/health process adds large fixed network/startup cost and
    prevents NUVIO_HEALTH_CONCURRENCY from working across the portfolio. Pack
    adjacent family groups up to the requested size while preserving membership
    in familyGroups. Negative memory remains sequential between packed batches,
    so no shared-memory write race is introduced.
    """
    # PROVIDER_BRAIN_PACKED_FAMILY_BATCHES_V1
    selected = {cid(value) for value in values if cid(value)}
    if not selected:
        return []
    pressure = provider_attempt_pressure_map()
    rank = lambda provider: (pressure.get(cid(provider), 0), cid(provider))
    status = status_payload()
    plan = load(BATCH_PLAN, {})
    if not isinstance(plan, dict) or str(plan.get("sourceRunId") or "") != str(status.get("runId") or ""):
        return [
            {
                "groupId": "fallback",
                "repairScope": "unknown",
                "capabilityStrategy": "unknown",
                "providers": batch,
                "familyGroups": [],
            }
            for batch in chunks(sorted(selected, key=rank), size)
        ]

    # Do not silently run another provider-JS mutation against a provider that
    # the independent TestBench decoded on the exact CURRENT published JS,
    # while the source census failed due to transport/egress. Only a fresh,
    # all-negative-checked receipt with matching bytes can defer it to native
    # client/network diagnosis. Explicit architecture FORCE stays available.
    if not architecture_force:
        readonly_groups=[group for group in plan.get("groups") or []
                         if isinstance(group,dict)
                         and group.get("repairScope")=="harness-compatibility"
                         and group.get("executionPolicy")=="diagnostic-only-no-provider-mutation"
                         and group.get("transportSignature")=="source-pinned-ffmpeg-vs-census"]
        if readonly_groups:
            attested=current_readonly_ffmpeg_witnesses()
            protected=set()
            for group in readonly_groups:
                rows=group.get("sourcePinnedDecoderWitnesses") or {}
                if not isinstance(rows,dict):continue
                for provider in group.get("providers") or []:
                    pid=cid(provider)
                    if pid in selected and pid in attested and isinstance(rows.get(pid),dict):
                        protected.add(pid)
            if protected:
                print("FIELD_BRAIN_SOURCE_PINNED_REAL_DECODER_DEFER "
                      f"providers={','.join(sorted(protected))} "
                      "next=read-only-client-network-and-catalogue-identity "
                      "publication=false native_tv=false",flush=True)
                selected.difference_update(protected)
                if not selected:return []

    atomic: list[dict[str, Any]] = []
    assigned: set[str] = set()
    for group in plan.get("groups") or []:
        if not isinstance(group, dict):
            continue
        members = sorted(
            [
                cid(value) for value in group.get("providers") or []
                if cid(value) in selected and cid(value) not in assigned
            ],
            key=rank,
        )
        if not members:
            continue
        group_id = str(group.get("groupId") or "unknown")
        repair_scope = str(group.get("repairScope") or "unknown")
        capability_strategy = str(group.get("capabilityStrategy") or "unknown")
        for batch in chunks(members, size):
            family = {
                "groupId": group_id,
                "repairScope": repair_scope,
                "capabilityStrategy": capability_strategy,
                "providers": list(batch),
            }
            atomic.append({
                **family,
                "familyGroups": [family],
            })
            assigned.update(batch)

    leftovers = sorted(selected - assigned, key=rank)
    for batch in chunks(leftovers, size):
        family = {
            "groupId": "unplanned",
            "repairScope": "unknown",
            "capabilityStrategy": "unknown",
            "providers": list(batch),
        }
        atomic.append({**family, "familyGroups": [family]})

    atomic.sort(
        key=lambda row: (
            min((pressure.get(cid(provider), 0) for provider in row.get("providers") or []), default=0),
            str(row.get("groupId") or ""),
        )
    )

    packed: list[dict[str, Any]] = []
    pending: list[dict[str, Any]] = []
    pending_count = 0

    def flush() -> None:
        nonlocal pending, pending_count
        if not pending:
            return
        providers = [
            provider
            for row in pending
            for provider in row.get("providers") or []
        ]
        families = [
            family
            for row in pending
            for family in row.get("familyGroups") or []
            if isinstance(family, dict)
        ]
        if len(families) == 1:
            group_id = str(families[0].get("groupId") or "unknown")
            repair_scope = str(families[0].get("repairScope") or "unknown")
            capability_strategy = str(families[0].get("capabilityStrategy") or "unknown")
        else:
            group_id = "packed"
            repair_scope = "mixed"
            capability_strategy = "mixed"
        packed.append({
            "groupId": group_id,
            "repairScope": repair_scope,
            "capabilityStrategy": capability_strategy,
            "providers": providers,
            "familyGroups": families,
        })
        pending = []
        pending_count = 0

    for row in atomic:
        row_count = len(row.get("providers") or [])
        if pending and pending_count + row_count > size:
            flush()
        pending.append(row)
        pending_count += row_count
        if pending_count >= size:
            flush()
    flush()
    return packed


def repair_memory_fingerprint() -> str:
    try:
        return hashlib.sha256(REPAIR_MEMORY.read_bytes()).hexdigest()
    except OSError:
        return ""



def current_provider_artifact_sha256(provider_ids: set[str] | list[str]) -> dict[str, str]:
    """Return an exact published digest only when all active catalogue views agree."""
    wanted = {cid(value) for value in provider_ids if cid(value)}
    if not wanted:
        return {}
    digests: dict[str, set[str]] = {provider: set() for provider in wanted}
    providers_root = (ROOT / "providers").resolve()
    for manifest_path in (
        ROOT / "manifest.json",
        ROOT / "vf" / "manifest.json",
        ROOT / "no-anime" / "manifest.json",
        ROOT / "vf-no-anime" / "manifest.json",
    ):
        manifest = load(manifest_path, {})
        for row in manifest.get("scrapers") or []:
            if not isinstance(row, dict):
                continue
            provider = cid(row.get("id"))
            if provider not in wanted:
                continue
            relative = str(row.get("filename") or "").strip()
            if not relative:
                continue
            # Catalogue manifests use paths relative to their own directory:
            # root -> providers/..., VF/no-anime -> ../providers/....
            path = (manifest_path.parent / relative).resolve()
            try:
                path.relative_to(providers_root)
            except ValueError:
                continue
            if not path.is_file():
                continue
            digests[provider].add(hashlib.sha256(path.read_bytes()).hexdigest())
    return {
        provider: next(iter(values))
        for provider, values in digests.items()
        if len(values) == 1
    }


_CAUSAL_FRONTIER_STAGE_RANK = {
    "terminal": 0,
    "media": 0,
    "player": 1,
    "episode": 2,
    "detail": 3,
    "content_lookup": 4,
    "search": 4,
    "provider": 5,
    "none": 6,
}


def provider_causal_frontier_rank_map(
    provider_ids: set[str] | list[str],
    *,
    memory: dict[str, Any] | None = None,
    artifact_sha256: dict[str, str] | None = None,
    retest_history: dict[str, Any] | None = None,
) -> dict[str, int]:
    """Rank exact-current Learning and read-only Retest frontiers for oracle selection.

    A source-pinned playable-unverified Retest can advance scheduling toward
    an identity diagnostic. It cannot grant playback, mutation, fanout, proof
    freshness, or publication authority.
    """
    wanted = {cid(value) for value in provider_ids if cid(value)}
    if not wanted:
        return {}
    if memory is None:
        try:
            from brain_repair_runtime import repair_memory as merged_repair_memory
            memory = merged_repair_memory()
        except Exception:
            memory = load(REPAIR_MEMORY, {})
    current = (
        {cid(key): str(value or "").strip().casefold() for key, value in artifact_sha256.items()}
        if isinstance(artifact_sha256, dict)
        else current_provider_artifact_sha256(wanted)
    )
    entries: list[dict[str, Any]] = []
    if isinstance(memory, dict) and isinstance(memory.get("entries"), list):
        entries.extend(row for row in memory.get("entries") or [] if isinstance(row, dict))
    experiment = memory.get("experimentMemory") if isinstance(memory, dict) else None
    if isinstance(experiment, dict) and isinstance(experiment.get("entries"), list):
        entries.extend(row for row in experiment.get("entries") or [] if isinstance(row, dict))

    ranks: dict[str, int] = {}
    for row in entries:
        provider = cid(row.get("providerId"))
        if provider not in wanted or row.get("executionObserved") is not True:
            continue
        if row.get("harnessParentContradiction") is True or row.get("causalExerciseObserved") is False:
            continue
        outcome = str(row.get("lastOutcome") or "").strip().casefold().replace("-", "_")
        if outcome in {"not_generated", "profile_unavailable", "executed_inconclusive"}:
            continue
        parent = str(row.get("parentArtifactSha256") or "").strip().casefold()
        published = current.get(provider, "")
        if (
            not re.fullmatch(r"[0-9a-f]{64}", parent)
            or not re.fullmatch(r"[0-9a-f]{64}", published)
            or parent != published
        ):
            continue
        summary = row.get("networkExecutionSummary") if isinstance(row.get("networkExecutionSummary"), dict) else {}
        stage = str(summary.get("deepestStage") or row.get("observedPipelineStage") or "none").strip().casefold()
        rank = _CAUSAL_FRONTIER_STAGE_RANK.get(stage, 7)
        previous = ranks.get(provider)
        if previous is None or rank < previous:
            ranks[provider] = rank

    # Read-only Retest is independently executed on *published bytes*; its
    # positive transport and negative source-identity findings are missed by
    # the Learning experiment table. Reuse this narrowly for oracle priority,
    # never to publish or authorize a provider-local mutation.
    if retest_history is None:
        retest_history = load(RETEST_DIAGNOSTIC_MEMORY, {})
    if (
        isinstance(retest_history, dict)
        and retest_history.get("schemaVersion") == 1
        and retest_history.get("authority") == "historical-exact-bundle-diagnostics-only"
        and retest_history.get("proofAuthority") is False
        and retest_history.get("publicationAuthority") is False
    ):
        for row in (retest_history.get("rows") or [])[:1400]:
            if not isinstance(row, dict):
                continue
            provider = cid(row.get("provider"))
            if provider not in wanted:
                continue
            if (row.get("proofAuthority") is not False
                    or row.get("publicationAuthority") is not False
                    or row.get("nativePlaybackAuthority") is not False):
                continue
            if (
                str(row.get("providerArtifactSha256") or "").strip().casefold()
                != current.get(provider)
                or not re.fullmatch(r"[a-f0-9]{64}", current.get(provider, ""))
                or not re.fullmatch(r"[a-f0-9]{40}", str(row.get("sourceNiakvioSha") or ""))
                or not re.fullmatch(r"[0-9]+-retest", str(row.get("sourceCensusRunId") or ""))
            ):
                continue
            if str(row.get("lane") or "") not in {"movie", "tv", "anime"}:
                continue
            if (
                row.get("status") != "playable_unverified"
                or type(row.get("playable")) is not int
                or not 0 < row["playable"] <= 10000
                or row.get("verified") != 0
                or "insufficient_identity_metadata" not in (
                    row.get("identityReasons") if isinstance(row.get("identityReasons"), list)
                    else []
                )
            ):
                continue
            # This is a terminal candidate with *unverified* source identity.
            # Rank alongside player extraction frontier, never as terminal
            # or decoded-media proof; a stronger exact-parent Learning rank wins.
            ranks[provider] = min(ranks.get(provider, 9), 1)
    return ranks


def provider_attempt_pressure_map() -> dict[str, int]:
    """Return one O(memory) scheduling snapshot for the whole portfolio."""
    memory = load(REPAIR_MEMORY, {})
    output: dict[str, int] = {}
    for row in memory.get("entries") or []:
        if not isinstance(row, dict):
            continue
        provider = cid(row.get("providerId"))
        if not provider:
            continue
        output[provider] = output.get(provider, 0) + max(0, int(row.get("failures") or 0))
        output[provider] += max(0, int(row.get("successes") or 0))
    return output


def _frontier_evidence_rank(row: dict[str, Any]) -> int:
    depths = row.get("evidenceDepth")
    if not isinstance(depths, list):
        depths = row.get("evidenceDepths")
    values = [str(value or "").strip().casefold() for value in (depths or [])]
    if any("chain_reached" in value for value in values):
        return 0
    if any("lookup_only" in value for value in values):
        return 1
    if any(value.endswith("=none") or value == "none" for value in values):
        return 2
    return 3


def _frontier_status_rank(row: dict[str, Any]) -> int:
    status = str(row.get("status") or "").strip().upper()
    order = {
        "CANDIDATE OK": 0,
        "CHAIN REACHED": 1,
        "REGRESSION PROVIDER": 2,
        "NO PROOF": 3,
        "PROVIDER NETWORK BLOCKED": 4,
    }
    return order.get(status, 5)


FRONTIER_SCOPE_FAILURE_FAMILIES = {
    "transport": "route-terminal",
    "route-to-terminal": "route-terminal",
    "terminal-extraction": "terminal-media",
    "variant-coverage": "terminal-media",
    "candidate-replay": "candidate-replay",
}


def trusted_transfer_family_keys(
    overrides_payload: dict[str, Any] | None = None,
    policy_payload: dict[str, Any] | None = None,
) -> set[tuple[str, str]]:
    """Return (capability strategy, causal failure family) trust keys.

    Capability alone is deliberately insufficient: the same runtime strategy
    can own transport, terminal extraction and candidate replay. Fan-out is
    allowed only when a validated trusted skill matches both axes.
    """
    overrides = overrides_payload if isinstance(overrides_payload, dict) else load(OVERRIDES, {})
    policy = policy_payload if isinstance(policy_payload, dict) else load(BRAIN_POLICY, {})
    production = policy.get("production") if isinstance(policy.get("production"), dict) else {}
    transfer = production.get("learnedSkillTransferPolicy") if isinstance(production.get("learnedSkillTransferPolicy"), dict) else {}
    maturity = policy.get("skillMaturity") if isinstance(policy.get("skillMaturity"), dict) else {}
    required_maturity = str(transfer.get("maturity") or "trusted")
    min_confidence = float(transfer.get("minimumConfidence") or maturity.get("minimumConfidence") or 0.8)
    min_providers = max(1, int(transfer.get("minimumDistinctProviders") or maturity.get("trustedProviders") or 2))
    min_successes = max(1, int(maturity.get("trustedSuccesses") or 3))
    runtime = overrides.get("runtime_repair") if isinstance(overrides.get("runtime_repair"), dict) else {}
    skills = runtime.get("learned_skills") if isinstance(runtime.get("learned_skills"), dict) else {}
    output: set[tuple[str, str]] = set()
    for raw in skills.values():
        if not isinstance(raw, dict) or raw.get("validated") is not True:
            continue
        if str(raw.get("maturity") or "experimental") != required_maturity:
            continue
        try:
            confidence = float(raw.get("confidence") or 0.0)
        except (TypeError, ValueError):
            confidence = 0.0
        providers = {cid(value) for value in raw.get("providers") or [] if cid(value)}
        if confidence < min_confidence or len(providers) < min_providers:
            continue
        if int(raw.get("successCount") or 0) < min_successes:
            continue
        failure = _canon_failure(raw.get("failureClass"))
        failure_family = META_GAP_FAILURE_FAMILIES.get(failure, failure)
        if not failure_family or failure_family in {"healthy", "unknown_failure"}:
            continue
        for value in raw.get("capabilityStrategies") or []:
            strategy = cid(value)
            if strategy and strategy not in {"unknown", "not-applicable"}:
                output.add((strategy, failure_family))
    return output


def trusted_transfer_capability_strategies(
    overrides_payload: dict[str, Any] | None = None,
    policy_payload: dict[str, Any] | None = None,
) -> set[str]:
    """Compatibility view for diagnostics; scheduling uses family keys."""
    return {
        strategy
        for strategy, _failure_family in trusted_transfer_family_keys(
            overrides_payload, policy_payload
        )
    }


def repair_wave_frontier(
    values: list[str],
    *,
    pinned: set[str] | None = None,
    visited_in_run: set[str] | None = None,
    plan: dict[str, Any] | None = None,
    rows: dict[str, dict[str, Any]] | None = None,
    pressure: dict[str, int] | None = None,
    trusted_family_keys: set[tuple[str, str]] | None = None,
    causal_depth: dict[str, int] | None = None,
) -> dict[str, Any]:
    """Run one oracle per causal family until matching transferable trust exists."""
    selected_values = [cid(value) for value in values if cid(value)]
    wanted = set(selected_values)
    if not wanted:
        return {
            "providers": [],
            "deferred": [],
            "frontierFamilies": [],
            "fanoutFamilies": [],
            "pinnedFamilies": [],
        }

    status = status_payload()
    active_plan = plan if isinstance(plan, dict) else load(BATCH_PLAN, {})
    if str(active_plan.get("sourceRunId") or "") != str(status.get("runId") or ""):
        return {
            "providers": sorted(wanted),
            "deferred": [],
            "frontierFamilies": [f"provider-local:{provider}" for provider in sorted(wanted)],
            "fanoutFamilies": [],
            "pinnedFamilies": [],
        }

    status_rows_map = rows if isinstance(rows, dict) else status_rows(status)
    attempts = pressure if isinstance(pressure, dict) else provider_attempt_pressure_map()
    trusted = (
        {
            (cid(strategy), str(family or "").strip().casefold())
            for strategy, family in trusted_family_keys
            if cid(strategy) and str(family or "").strip()
        }
        if trusted_family_keys is not None
        else trusted_transfer_family_keys()
    )
    pinned_set = {cid(value) for value in (pinned or set()) if cid(value)} & wanted
    # Rotation is bounded to this run: a failed representative does not
    # indefinitely starve an unvisited sibling of the same causal family.
    # This changes oracle selection only, never fanout or proof authority.
    visited_set = {cid(value) for value in (visited_in_run or set()) if cid(value)} & wanted
    causal = (
        {cid(key): max(0, int(value)) for key, value in causal_depth.items() if cid(key)}
        if isinstance(causal_depth, dict)
        else provider_causal_frontier_rank_map(wanted)
    )

    families: list[dict[str, Any]] = []
    assigned: set[str] = set()
    for raw in active_plan.get("groups") or []:
        if not isinstance(raw, dict):
            continue
        members = [
            cid(value)
            for value in raw.get("providers") or []
            if cid(value) in wanted and cid(value) not in assigned
        ]
        if not members:
            continue
        repair_scope = cid(raw.get("repairScope")) or "unknown"
        families.append({
            "groupId": str(raw.get("groupId") or "unknown"),
            "repairScope": repair_scope,
            "failureFamily": FRONTIER_SCOPE_FAILURE_FAMILIES.get(repair_scope, ""),
            "capabilityStrategy": cid(raw.get("capabilityStrategy")) or "unknown",
            "members": members,
        })
        assigned.update(members)

    for provider in sorted(wanted - assigned):
        families.append({
            "groupId": f"provider-local:{provider}",
            "repairScope": "provider-local",
            "failureFamily": "",
            "capabilityStrategy": "provider-local",
            "members": [provider],
        })

    def provider_rank(provider: str) -> tuple[int, int, int, int, int, str]:
        row = status_rows_map.get(provider) if isinstance(status_rows_map.get(provider), dict) else {}
        # A current candidate is already closest to product proof. Otherwise an
        # exact-current executed Brain frontier (player > episode > detail >
        # lookup) is a stronger repair-oracle prior than census display status.
        candidate_priority = 0 if str(row.get("status") or "").strip().upper() == "CANDIDATE OK" else 1
        return (
            candidate_priority,
            max(0, int(causal.get(provider, 9))),
            _frontier_status_rank(row),
            _frontier_evidence_rank(row),
            max(0, int(attempts.get(provider) or 0)),
            provider,
        )

    families.sort(
        key=lambda family: (
            min((provider_rank(provider) for provider in family["members"]), default=(9, 9, 9, 9, 999999, "")),
            family["groupId"],
        )
    )

    chosen: list[str] = []
    deferred: list[str] = []
    frontier_families: list[str] = []
    fanout_families: list[str] = []
    pinned_families: list[str] = []

    for family in families:
        members = sorted(
            family["members"],
            key=lambda provider: (provider in visited_set, provider_rank(provider)),
        )
        pinned_members = [provider for provider in members if provider in pinned_set]
        unvisited_members = [provider for provider in members if provider not in visited_set]
        unvisited_pinned = [provider for provider in pinned_members if provider not in visited_set]
        capability = family["capabilityStrategy"]
        failure_family = family["failureFamily"]
        transfer_key = (capability, failure_family)
        # A retained advisor/evolved continuation is meaningful only for its
        # exact provider. It must not consume the last bounded waves while a
        # sibling from this causal family remains completely unobserved.
        # Fresh pinned providers go first; visited pinned providers rotate
        # behind a single fresh oracle. Trust-based fanout remains unchanged.
        if unvisited_pinned:
            active = unvisited_pinned[:1]
            pinned_families.append(family["groupId"])
        elif unvisited_members and pinned_members:
            active = unvisited_members[:1]
            frontier_families.append(family["groupId"])
        elif pinned_members:
            active = pinned_members
            pinned_families.append(family["groupId"])
        elif (
            failure_family
            and capability != "provider-local"
            and transfer_key in trusted
        ):
            active = members
            fanout_families.append(family["groupId"])
        else:
            active = members[:1]
            frontier_families.append(family["groupId"])
        active_set = set(active)
        chosen.extend(active)
        deferred.extend(provider for provider in members if provider not in active_set)

    return {
        "providers": chosen,
        "deferred": deferred,
        "frontierFamilies": frontier_families,
        "fanoutFamilies": fanout_families,
        "pinnedFamilies": pinned_families,
    }


def pack_explicit_small_causal_cohort(
    frontier: dict[str, Any],
    remaining: list[str],
    requested: list[str],
    *,
    wave: int,
    max_waves: int,
    strict_wave_cap: bool,
    batch_size: int,
    focused_audit: bool = False,
) -> dict[str, Any]:
    """Pack a tiny *explicit* diagnostic cohort before its causal replay wave.

    Default family scouting remains one untrusted oracle at a time for large
    portfolio runs. In a user-selected two-wave cohort, spending wave 2 on
    another fresh sibling would strand the wave-1 generated/executed child.
    Run up to 4 explicitly selected providers independently in wave 1,
    or up to 5 in explicitly requested audit-fast mode; reserve the second
    wave only for a provider with a new causal continuation.
    Never infer transferable family trust or grant publication authority.
    """
    members = list(dict.fromkeys(cid(v) for v in remaining if cid(v)))
    explicit = {cid(v) for v in requested if cid(v)}
    if (
        not strict_wave_cap
        or wave != 1
        or max_waves < 2
        or not 1 < len(members) <= min(5 if focused_audit else 4, batch_size)
        or set(members) != explicit
    ):
        return frontier
    original = [cid(v) for v in frontier.get("providers") or [] if cid(v) in explicit]
    chosen = list(dict.fromkeys([*original, *members]))
    if set(chosen) != set(members):
        return frontier
    print(
        "FIELD_PROVIDER_BRAIN_EXPLICIT_COHORT_FIRST_WAVE "
        f"selected={len(chosen)} max_waves={max_waves} "
        "causal_replay_reserved=true transfer_trust=false publication=false",
        flush=True,
    )
    return {
        **frontier,
        "providers": chosen,
        "deferred": [],
        "explicitCohortPacked": True,
    }

def focused_audit_followup(
    remaining: list[str],
    processed: set[str],
    replay: set[str],
    advisor: set[str],
    evolved: set[str],
    *,
    enabled: bool,
) -> tuple[list[str], set[str]]:
    """Retest only new causal children in a bounded first-pass audit.

    A source-observed but unproductive current JS still enters Learning, not
    the same Deep generation again. Providers not yet executed MUST remain
    pending; a proven player/terminal successor retains its bounded retest.
    This changes scheduler cost, never promotion or playback proof.
    """
    if not enabled:
        return list(remaining), set()
    seen = {cid(p) for p in processed if cid(p)}
    selected = {cid(p) for p in replay | advisor | evolved if cid(p)}
    deferred = {
        cid(p) for p in remaining
        if cid(p) in seen and cid(p) not in selected
    }
    return [p for p in remaining if cid(p) not in deferred], deferred


def pack_explicit_single_wave_cohort(
    frontier: dict[str, Any],
    remaining: list[str],
    requested: list[str],
    *,
    wave: int,
    max_waves: int,
    strict_wave_cap: bool,
    batch_size: int,
) -> dict[str, Any]:
    """Independently scout an explicitly requested <=10-provider single-wave lot.

    A one-wave operator cohort must not silently leave siblings unexecuted
    merely because its family frontier picked only one representative. This
    packs independent source-pinned probes, NOT learned-skill fanout. Large
    portfolios and automatic family scheduling keep their representative gate.
    Exhausted wall time still stops the batch; unvisited debt remains durable.
    """
    members = list(dict.fromkeys(cid(v) for v in remaining if cid(v)))
    explicit = list(dict.fromkeys(cid(v) for v in requested if cid(v)))
    if (
        not strict_wave_cap
        or wave != 1
        or max_waves != 1
        or not 1 < len(members) <= min(10, batch_size)
        or set(members) != set(explicit)
    ):
        return frontier
    chosen = list(dict.fromkeys(
        [*(cid(v) for v in frontier.get("providers") or [] if cid(v) in explicit),
         *explicit]
    ))
    if set(chosen) != set(members):
        return frontier
    print(
        "FIELD_PROVIDER_BRAIN_EXPLICIT_SINGLE_WAVE_COVERAGE "
        f"selected={len(chosen)} requested={len(explicit)} "
        "independent_probes=true transfer_trust=false publication=false",
        flush=True,
    )
    return {
        **frontier,
        "providers": chosen,
        "deferred": [],
        "explicitCohortPacked": True,
        "singleWaveIndependentCoverage": True,
    }


def health_concurrency_for_batch(requested: int, batch_count: int) -> int:
    """Bound network concurrency to the actual packed Deep batch size."""
    # PROVIDER_BRAIN_BATCH_CONCURRENCY_V1
    if int(requested) > 0:
        return max(1, min(int(requested), 8))
    count = max(1, int(batch_count))
    if count >= 8:
        return 8
    if count >= 4:
        return min(6, count)
    return count


def stalled_experiment_learning_handoff(
    remaining: list[str], harness_differential: set[str]
) -> set[str]:
    """Route genuine unrepairable-in-this-run cases to LEARN without mutation.

    The exact failure/exhaustion reason is kept by the caller. Current-byte
    evidence must still be independently validated before any publication.
    """
    return {
        provider
        for provider in remaining
        if provider and provider not in harness_differential
    }




def budget_exhausted_learning_disposition(
    remaining: list[str],
    processed_providers: set[str],
    harness_differential: set[str],
    *,
    time_budget_exhausted: bool,
) -> tuple[list[str], set[str]]:
    """Stop requeueing already-executed, unresolved work after a timed-out run.

    A time cap is not negative evidence against an unvisited provider, and
    neither a harness differential nor an environment-only witness authorizes
    a provider mutation. Already-executed unresolved parents belong to
    independent Learning, with their original experiment history preserved.
    """
    if not time_budget_exhausted:
        return list(remaining), set()
    eligible = [
        provider for provider in remaining
        if provider in processed_providers and provider not in harness_differential
    ]
    transferred = stalled_experiment_learning_handoff(
        eligible, harness_differential,
    )
    # Unvisited providers are genuine Fast resume debt, not failed experiments.
    return [provider for provider in remaining if provider not in transferred], transferred


def experiment_rotation_decision(
    *,
    accepted_count: int,
    remaining_count: int,
    wave: int,
    max_waves: int,
    memory_advanced: bool,
    unvisited_provider_count: int = 0,
) -> str:
    """Rotate to unvisited family siblings even when the first oracle is silent.

    A completed negative experiment may leave memory unchanged. That cannot
    justify skipping a different provider which has never been exercised.
    Visited, non-progressing oracles retain the existing bounded stop rule.
    """
    if accepted_count > 0:
        return "materialize"
    if remaining_count > 0 and wave < max_waves and (
        memory_advanced or unvisited_provider_count > 0
    ):
        return "rotate"
    return "exhausted" if memory_advanced else "stalled"


def repeated_wave_no_frontier(
    *,
    wave: int,
    remaining_count: int,
    accepted_count: int,
    exploration_progress_count: int,
    advisor_rotation_pending: bool,
    observation_complete: bool,
    unvisited_provider_count: int = 0,
) -> bool:
    """Stop repeated empty oracles, not an untested causal-family sibling.

    A completed zero-progress representative is negative evidence for that
    representative only. An absent/incomplete audit also cannot authorize
    the stop. Never promote an unvisited sibling to validated or Learning.
    """
    return (
        observation_complete
        and wave >= 2
        and remaining_count > 0
        and accepted_count == 0
        and exploration_progress_count == 0
        and not advisor_rotation_pending
        and unvisited_provider_count == 0
    )


def generic_unadvised_learning_handoff(
    brain_summary: dict[str, Any],
    accepted: list[dict[str, Any]],
    fixed: set[str],
) -> set[str]:
    """Escalate one failed generic attempt instead of burning variants 1..4.

    The LLM/learning lane exists specifically to invent a better strategy. Once
    canonical Repair has executed the generic adaptive profile once without a
    strict accepted/fixed result, repeating the same family with variant-only
    changes is poor portfolio economics. Advisor-backed or non-generic named
    strategies remain eligible for their bounded Repair attempt.
    """
    # PROVIDER_BRAIN_GENERIC_MISS_TO_LEARNING_V1
    accepted_providers = {
        cid(row.get("provider"))
        for row in accepted
        if isinstance(row, dict) and cid(row.get("provider"))
    }
    out: set[str] = set()
    for plan in (brain_summary.get("plans") or {}).values():
        if not isinstance(plan, dict):
            continue
        provider = cid(plan.get("providerId"))
        if not provider or provider in accepted_providers or provider in fixed:
            continue
        if str(plan.get("action") or "") != "probe-targeted-repair":
            continue
        if plan.get("llmAdvisorApplied") is True or plan.get("llmAdvisorRescue") is True:
            continue
        allowed = [
            str(value)
            for value in plan.get("allowedProfiles") or []
            if str(value).strip()
        ]
        if allowed == ["adaptive_runtime_recovery"]:
            out.add(provider)
    return out



def non_executable_plan_disposition(
    brain_summary: dict[str, Any],
    accepted: list[dict[str, Any]],
    fixed: set[str],
    harness_differential: set[str] | None = None,
) -> tuple[set[str], set[str]]:
    """Partition observation-only plans from executable Brain Repair.

    Current-byte healthy/no-action means *player proof still needs validation*,
    never a newly repaired provider. An absent executable profile/action is
    independent Learning debt, never an excuse to rerun the same no-op in the
    next wave. Exclude harness/network differential cases: client transport
    diagnosis owns those and must not mutate provider code.
    """
    # PROVIDER_BRAIN_NO_EXECUTABLE_WAVE_ROTATION_V1
    accepted_providers = {
        cid(row.get("provider"))
        for row in accepted
        if isinstance(row, dict) and cid(row.get("provider"))
    }
    blocked = {cid(value) for value in (harness_differential or set()) if cid(value)}
    validation_only: set[str] = set()
    learning_debt: set[str] = set()
    for plan in (brain_summary.get("plans") or {}).values():
        if not isinstance(plan, dict):
            continue
        provider = cid(plan.get("providerId"))
        if (
            not provider or provider in accepted_providers
            or provider in fixed or provider in blocked
        ):
            continue
        action = str(plan.get("action") or "").strip().casefold()
        failure = str(plan.get("failureClass") or "").strip().casefold()
        profiles = [
            str(value or "").strip()
            for value in plan.get("allowedProfiles") or []
            if str(value or "").strip()
        ]
        if action == "none" and failure == "healthy" and not profiles:
            validation_only.add(provider)
        elif action != "probe-targeted-repair" or not profiles:
            learning_debt.add(provider)
    return validation_only, learning_debt


def unexecutable_llm_advisor_handoff(
    brain_summary: dict[str, Any],
    *,
    memory_payload: dict[str, Any] | None = None,
) -> set[str]:
    """Defer an exact advisor experiment that current bytes cannot execute.

    profile_unavailable is deliberately not normal negative execution debt:
    no candidate actually ran, so it must not poison the strategy globally.
    Replaying the same provider/profile/fingerprint in the next wave is still
    pointless. Keep those semantics separate: exact unexecutable advisor goes
    to Learning, while a future different fingerprint remains eligible.
    """
    # PROVIDER_BRAIN_UNEXECUTABLE_LLM_TO_LEARNING_V1
    memory = memory_payload if isinstance(memory_payload, dict) else load(REPAIR_MEMORY, {})
    entries = [row for row in memory.get("entries") or [] if isinstance(row, dict)]
    out: set[str] = set()
    for plan in (brain_summary.get("plans") or {}).values():
        if not isinstance(plan, dict) or plan.get("llmAdvisorApplied") is not True:
            continue
        provider = cid(plan.get("providerId"))
        profile = str(plan.get("llmAdvisorProfile") or "").strip().casefold()
        fingerprint = str(plan.get("llmAdvisorExperimentFingerprint") or "").strip().casefold()
        if not provider or not profile or not fingerprint:
            continue
        for row in entries:
            if cid(row.get("providerId")) != provider:
                continue
            if str(row.get("profile") or "").strip().casefold() != profile:
                continue
            if str(row.get("llmAdvisorExperimentFingerprint") or "").strip().casefold() != fingerprint:
                continue
            # A legacy flag cannot turn an unavailable, never-generated
            # profile into executed negative evidence or hide Learning debt.
            if str(row.get("lastOutcome") or "") != "profile_unavailable":
                continue
            if str(row.get("lastReason") or "") != "planned_profile_not_applicable_to_current_bytes":
                continue
            out.add(provider)
            break
    return out

def executed_evolved_strategy_rotation_pending(
    brain_summary: dict[str, Any],
) -> set[str]:
    """Return providers whose coded post-exhaustion Bloc really ran and failed.

    This is scheduler evidence only. The next wave must replan from the freshly
    persisted negative memory; it does not inherit the current profile and it
    grants no acceptance/publication authority. A generated child SHA plus a
    rejected/progress observation is required so proposals/not_generated rows
    cannot keep Repair alive.
    """
    attempts = [
        row for row in brain_summary.get("attemptDiagnostics") or []
        if isinstance(row, dict)
    ]
    out: set[str] = set()
    for plan in (brain_summary.get("plans") or {}).values():
        if not isinstance(plan, dict):
            continue
        provider = cid(plan.get("providerId"))
        profile = str(plan.get("postExhaustionStrategyProfile") or "").strip().casefold()
        inventory = {
            str(value).strip().casefold()
            for value in plan.get("postExhaustionCandidateProfiles") or []
            if str(value).strip()
        }
        if not (
            provider
            and profile
            and plan.get("strategyEscalated") is True
            and str(plan.get("repairType") or "") == "evolved_strategy"
            and str(plan.get("learningDisposition") or "") == "execute_bounded_evolved_strategy"
            and any(candidate != profile for candidate in inventory)
        ):
            continue
        generated = any(
            cid(row.get("provider")) == provider
            and str(row.get("profile") or "").strip().casefold() == profile
            and str(row.get("phase") or "") == "attempts"
            and str(row.get("status") or "") == "generated"
            and bool(re.fullmatch(r"[a-f0-9]{64}", str(row.get("repairSha256") or "").strip().casefold()))
            for row in attempts
        )
        observed_negative = any(
            cid(row.get("provider")) == provider
            and str(row.get("profile") or "").strip().casefold() == profile
            and str(row.get("phase") or "") in {"rejected", "exploration_progress"}
            and bool(str(row.get("status") or "").strip())
            for row in attempts
        )
        if generated and observed_negative:
            out.add(provider)
    return out


def exhausted_from_negative_memory(brain_summary: dict[str, Any]) -> set[str]:
    """Reclassify signatures that became exhausted during the just-finished wave."""
    policy = load(BRAIN_POLICY, {})
    production = policy.get("production") if isinstance(policy.get("production"), dict) else {}
    negative = production.get("negativeExperimentMemory") if isinstance(production.get("negativeExperimentMemory"), dict) else {}
    default_variants = max(1, int(negative.get("maxVariantsPerSignature") or 5))
    rotate_every = max(1, int(negative.get("rotateExperimentAfterFailures") or 1))
    memory = load(REPAIR_MEMORY, {})
    entries = [row for row in memory.get("entries") or [] if isinstance(row, dict)]
    out: set[str] = set()
    for plan in (brain_summary.get("plans") or {}).values():
        if not isinstance(plan, dict):
            continue
        provider = cid(plan.get("providerId"))
        signature = str(plan.get("signature") or "")
        failure_class = str(plan.get("failureClass") or "")
        if not provider or not signature:
            continue
        # A truncated/fabricated counter must not exhaust the final variant.
        variant_count = _strict_integer_telemetry(
            plan.get("experimentVariantCount", default_variants)
        )
        if variant_count is None or not 1 <= variant_count <= 1024:
            continue
        allowed_profiles = {
            str(value) for value in plan.get("allowedProfiles") or []
            if str(value)
        }
        # The outer scheduler reads raw persisted memory, unlike the planner's
        # execution-only view. Apply the same proof and parent-byte boundaries:
        # otherwise old/no-child failures can exhaust the current repair wave.
        parent_sha = str(plan.get("parentArtifactSha256") or "").strip().casefold()
        declared_exact_parent = (
            str(plan.get("parentAuthority") or "").strip().casefold()
            == "published-exact-current-bytes"
        )
        parent_exact = declared_exact_parent and re.fullmatch(r"[a-f0-9]{64}", parent_sha) is not None
        if declared_exact_parent and not parent_exact:
            continue
        variants: set[int] = set()
        for row in entries:
            if cid(row.get("providerId")) != provider:
                continue
            if str(row.get("signature") or "") != signature:
                continue
            if failure_class and str(row.get("failureClass") or "") != failure_class:
                continue
            if row.get("executionObserved") is not True:
                continue
            if row.get("causalExerciseObserved") is False:
                continue
            if str(row.get("lastOutcome") or "").strip().casefold() not in {
                "rejected", "exploration_progress_nonpublishable"
            }:
                continue
            remembered_sha = str(row.get("parentArtifactSha256") or "").strip().casefold()
            if parent_exact and remembered_sha != parent_sha:
                continue
            if (
                re.fullmatch(r"[a-f0-9]{64}", parent_sha)
                and re.fullmatch(r"[a-f0-9]{64}", remembered_sha)
                and remembered_sha != parent_sha
            ):
                continue
            if row.get("experimentVariant") is None:
                continue
            failures = _strict_integer_telemetry(row.get("consecutiveFailures"))
            variant = _strict_integer_telemetry(row.get("experimentVariant"))
            generation = _strict_integer_telemetry(row.get("experimentGeneration", 1))
            if (failures is None or variant is None or generation is None
                    or not 0 <= variant < variant_count or generation < 1):
                continue
            # A historical success is not permanent immunity: a later,
            # executed consecutive failure on these bytes still rotates.
            if failures < rotate_every:
                continue
            if variant == variant_count - 1:
                # The final causal executor must match the installed strategy
                # and the current generation, not an older generic attempt.
                if allowed_profiles and str(row.get("profile") or "") not in allowed_profiles:
                    continue
                required_generation = _strict_integer_telemetry(
                    plan.get("experimentGeneration", negative.get("finalVariantGeneration", 1))
                )
                if required_generation is None or required_generation < 1:
                    continue
                if generation != required_generation:
                    continue
            variants.add(variant)
        if len(variants) >= variant_count:
            out.add(provider)
    return out


def playable_count(result: dict[str, Any]) -> int:
    evidence = result.get("evidence") if isinstance(result.get("evidence"), dict) else {}
    values = [int(evidence.get("streams_playable") or 0)]
    for test in result.get("tests") or []:
        if isinstance(test, dict):
            values.append(int(test.get("streams_playable") or 0))
    return max(values or [0])


def contradiction_count(result: dict[str, Any]) -> int:
    evidence = result.get("evidence") if isinstance(result.get("evidence"), dict) else {}
    return int(evidence.get("identity_contradiction_count") or 0) + int(
        evidence.get("duration_identity_mismatch_count") or 0
    )


def fixed_providers(health: dict[str, Any]) -> set[str]:
    """Return only providers with strict positive playable identity proof.

    Brain sandbox progression may legitimately reach playable bytes before
    content identity is fully established. That is useful exploration evidence,
    but it must never remove a provider from the repair queue or count as fixed.
    """
    out: set[str] = set()
    for result in health.get("results") or []:
        if not isinstance(result, dict):
            continue
        key = str(result.get("key") or "")
        provider = cid(key.split(":", 1)[-1].split("::", 1)[0])
        if not provider:
            continue
        identity_ok, _identity_reason = automatic_repair_identity_gate(result)
        if playable_count(result) > 0 and identity_ok:
            out.add(provider)
    return out


def accepted_rows(report: dict[str, Any]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for round_row in report.get("rounds") or []:
        if not isinstance(round_row, dict):
            continue
        for accepted in round_row.get("accepted") or []:
            if not durable_accepted_event(accepted):
                continue
            parent = str(accepted.get("parent_key") or "")
            provider = cid(parent.split(":", 1)[-1].split("::", 1)[0])
            out.append({
                "provider": provider,
                "profile": str(accepted.get("profile") or ""),
                "reason": str(accepted.get("reason") or ""),
                "statusBefore": accepted.get("status_before"),
                "statusAfter": accepted.get("status_after"),
                "playableBefore": int(accepted.get("streams_playable_before") or 0),
                "playableAfter": int(accepted.get("streams_playable_after") or 0),
                "brainPlan": copy.deepcopy(
                    accepted.get("brain_plan")
                    if isinstance(accepted.get("brain_plan"), dict)
                    else {}
                ),
                "acceptedProgram": copy.deepcopy(
                    accepted.get("accepted_program")
                    if isinstance(accepted.get("accepted_program"), dict)
                    else {}
                ),
            })
    return out


def sanitized_brain_attempts(report: dict[str, Any]) -> list[dict[str, Any]]:
    """Bounded, code-only evidence of WHY Brain did or did not materialize.

    The raw Deep report can contain detailed error messages, source paths,
    proposals and per-request observations. Never publish those here. Carry
    only finite counts and allowlisted stage/profile/reason tokens, for later
    causal diagnosis without exposing source, provider endpoints or secrets.
    """
    rows: list[dict[str, Any]] = []
    phases = ("attempts", "rejected", "exploration_progress")
    for raw_round in (report.get("rounds") or [])[:5]:
        if not isinstance(raw_round, dict):
            continue
        try:
            round_number = max(1, min(5, int(raw_round.get("round") or 1)))
        except (TypeError, ValueError):
            round_number = 1
        for phase in phases:
            for raw in (raw_round.get(phase) or [])[:80]:
                if not isinstance(raw, dict):
                    continue
                parent = str(raw.get("parent_key") or "")
                provider = cid(parent.rsplit(":", 1)[-1])
                if not provider:
                    continue
                profile = str(raw.get("profile") or "").strip().casefold()
                if not re.fullmatch(r"[a-z][a-z0-9_]{0,79}", profile):
                    profile = ""
                status = str(raw.get("status") or "").strip().casefold()
                if status not in {
                    "generated", "not_generated", "skipped", "healthy",
                    "reachable", "no_streams", "blocked", "degraded",
                    "unavailable", "runtime_error", "provider_unreachable",
                }:
                    status = ""
                # Strip all details after the first colon and permit only an
                # inert vocabulary token (e.g. no_op, profile_unavailable,
                # required_category_playable_proof, exploration_no_causal...).
                reason = str(raw.get("reason") or "").split(":", 1)[0].strip().casefold()
                reason = reason if re.fullmatch(r"[a-z][a-z0-9_\-]{0,79}", reason) else ""
                # Full SHA-256 values identify the exact bytes generated
                # and run in the Deep sandbox; truncated/invalid tokens never
                # become evidence. Only cryptographic digests, no source bytes,
                # network URLs, response values or unreviewed candidate edits.
                def bounded_sha(value: object) -> str:
                    token = str(value or "").strip().casefold()
                    return token if re.fullmatch(r"[a-f0-9]{64}", token) else ""
                diagnostic = {
                    "provider": provider,
                    "round": round_number,
                    "phase": phase,
                    "profile": profile,
                    "status": status,
                    "reasonCode": reason,
                    "parentSha256": bounded_sha(raw.get("parent_sha256")),
                    "repairSha256": bounded_sha(raw.get("repair_sha256") or raw.get("sha256")),
                }
                if phase in {"rejected", "exploration_progress"}:
                    causal = raw.get("causal_exercise_observed")
                    diagnostic["causalExerciseObserved"] = causal if type(causal) is bool else None
                if phase == "rejected":
                    counts = raw.get("fixture_status_counts")
                    if isinstance(counts, dict):
                        diagnostic["fixtureStatusCounts"] = {
                            str(key)[:40]: int(value) for key, value in counts.items()
                            if isinstance(value, int) and 0 <= value <= 100000
                        }
                    errors = raw.get("error_summary")
                    if isinstance(errors, list):
                        safe_errors = []
                        for item in errors[:8]:
                            if not isinstance(item, dict):
                                continue
                            message = str(item.get("message") or "")
                            message = re.sub(r"(?:https?|magnet|acestream|torrent):[^\s\"']+", "[endpoint]", message, flags=re.I)
                            message = " ".join(message.split())[:300]
                            safe_errors.append({
                                "fixture": str(item.get("fixture") or "")[:120],
                                "failureClass": str(item.get("failure_class") or "")[:80],
                                "name": str(item.get("name") or "")[:120],
                                "code": str(item.get("code") or "")[:120],
                                "phase": str(item.get("phase") or "")[:120],
                                "message": message,
                            })
                        if safe_errors:
                            diagnostic["errorSummary"] = safe_errors
                # Preserve the original diagnostic contract for ordinary
                # attempts. Add source-first provenance ONLY when the exact
                # generated child was explicitly selected by Brain.
                attempt_plan = raw.get("brain_plan") if isinstance(raw.get("brain_plan"), dict) else {}
                if attempt_plan.get("sameRunSourceProfileSelected") is True:
                    origin = str(attempt_plan.get("sameRunSourceOrigin") or "")
                    source_profile = str(attempt_plan.get("sameRunSourceProfile") or "")
                    diagnostic.update({
                        "sourceSelectedOnAttempt": True,
                        "sourceOriginOnAttempt": (
                            origin if origin in {"fast-current-run", "deep-current-staged-bytes"} else ""
                        ),
                        "sourceProfileOnAttempt": (
                            source_profile if re.fullmatch(r"[a-z][a-z0-9_]{0,79}", source_profile) else ""
                        ),
                    })
                rows.append(diagnostic)
                if len(rows) >= 120:
                    return rows
    return rows


def sanitized_learning_preferred_handoffs(report: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Derive safe Fast -> Learning follow-ups from actually executed Deep events.

    The handoff is suppressed when the proposed next profile already executed
    in this same Deep report. Only inert decision metadata is returned.
    """
    rows: list[dict[str, Any]] = []
    executed: dict[str, set[str]] = {}
    providers: set[str] = set()
    sequence = 0
    for raw_round in (report.get("rounds") or [])[:5]:
        if not isinstance(raw_round, dict):
            continue
        for phase in ("exploration_progress", "rejected"):
            for raw in (raw_round.get(phase) or [])[:80]:
                if not isinstance(raw, dict):
                    continue
                parent = str(raw.get("parent_key") or "")
                provider = cid(parent.rsplit(":", 1)[-1])
                profile = str(raw.get("profile") or "").strip().casefold()
                if not provider or not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", profile):
                    continue
                providers.add(provider)
                executed.setdefault(provider, set()).add(profile)
                plan = raw.get("brain_plan") if isinstance(raw.get("brain_plan"), dict) else {}
                failure = str(plan.get("failureClass") or "").strip().casefold()
                sequence += 1
                rows.append({
                    "providerId": provider,
                    "failureClass": failure,
                    "profile": profile,
                    "executionObserved": True,
                    "causalExerciseObserved": True,
                    "lastOutcome": (
                        "exploration_progress_nonpublishable"
                        if phase == "exploration_progress" else "rejected"
                    ),
                    "lastReason": str(raw.get("exploration_reason") or raw.get("reason") or ""),
                    "lastExecutionEvidence": {
                        "explorationReason": str(raw.get("exploration_reason") or ""),
                    },
                    "networkExecutionSummary": copy.deepcopy(
                        raw.get("network_execution") if isinstance(raw.get("network_execution"), dict) else {}
                    ),
                    "networkExecutionDelta": copy.deepcopy(
                        raw.get("network_execution_delta") if isinstance(raw.get("network_execution_delta"), dict) else {}
                    ),
                    "observationSequence": sequence,
                })
    out: dict[str, dict[str, Any]] = {}
    for provider in sorted(providers):
        followup = player_response_followup(rows, provider)
        if not followup:
            continue
        profile = str(followup.get("profile") or "")
        if profile in executed.get(provider, set()):
            continue
        safe = sanitize_followup_metadata(followup)
        if safe:
            out[provider] = safe
    return out


def aggregate_learning_preferred_handoffs(
    waves: list[dict[str, Any]],
) -> dict[str, dict[str, Any]]:
    """Keep only still-unexecuted causal handoffs across ordered Repair waves."""
    out: dict[str, dict[str, Any]] = {}
    executed: dict[str, set[str]] = {}
    for wave in waves:
        if not isinstance(wave, dict):
            continue
        for batch in wave.get("batches") or []:
            if not isinstance(batch, dict):
                continue
            brain = batch.get("brain") if isinstance(batch.get("brain"), dict) else {}
            for row in brain.get("attemptDiagnostics") or []:
                if not isinstance(row, dict) or str(row.get("phase") or "") not in {
                    "rejected", "exploration_progress",
                }:
                    continue
                provider = cid(row.get("provider"))
                profile = str(row.get("profile") or "").strip().casefold()
                if provider and re.fullmatch(r"[a-z][a-z0-9_]{0,95}", profile):
                    executed.setdefault(provider, set()).add(profile)
                    if str((out.get(provider) or {}).get("profile") or "") == profile:
                        out.pop(provider, None)
            handoffs = brain.get("learningPreferredHandoffs")
            if not isinstance(handoffs, dict):
                continue
            for raw_provider, raw in handoffs.items():
                provider = cid(raw_provider)
                safe = sanitize_followup_metadata(raw)
                if (
                    provider and safe
                    and str(safe.get("profile") or "") not in executed.get(provider, set())
                ):
                    out[provider] = safe
    return dict(sorted(out.items()))


def sanitized_brain(report: dict[str, Any]) -> dict[str, Any]:
    brain = report.get("brain") if isinstance(report.get("brain"), dict) else {}
    plans = brain.get("plans") if isinstance(brain.get("plans"), dict) else {}
    return {
        "attemptDiagnostics": sanitized_brain_attempts(report),
        "learningPreferredHandoffs": sanitized_learning_preferred_handoffs(report),
        "learnedEvents": int(brain.get("learnedEvents") or 0),
        "validatedRepairLearningExecuted": bool(brain.get("validatedRepairLearningExecuted")),
        "harnessDifferentialProviders": sorted({
            cid(x) for x in brain.get("harnessDifferentialProviders") or [] if cid(x)
        }),
        "queuedForLearning": sorted({cid(x) for x in brain.get("queuedForLearning") or [] if cid(x)}),
        "plans": {
            str(key): {
                "providerId": row.get("providerId"),
                "parentArtifactSha256": str(row.get("parentArtifactSha256") or "").casefold(),
                "parentAuthority": str(row.get("parentAuthority") or "").casefold(),
                "failureClass": row.get("failureClass"),
                "derivedFailureClass": row.get("derivedFailureClass"),
                "signature": row.get("signature"),
                "action": row.get("action"),
                "exitReason": row.get("exitReason"),
                "repairScope": row.get("repairScope"),
                "repairType": row.get("repairType"),
                "learningDisposition": row.get("learningDisposition"),
                "allowedProfiles": row.get("allowedProfiles") or [],
                "sameRunSourceProfileSelected": row.get("sameRunSourceProfileSelected") is True,
                "sameRunSourceProfile": str(row.get("sameRunSourceProfile") or ""),
                "sameRunSourceOrigin": str(row.get("sameRunSourceOrigin") or ""),
                "sameRunSourceRoles": [
                    str(value) for value in (row.get("sameRunSourceRoles") or [])
                    if str(value) in {"search", "detail", "episode", "player", "source", "api"}
                ][:6],
                "experimentVariant": row.get("experimentVariant"),
                "experimentGeneration": row.get("experimentGeneration"),
                "experimentVariantCount": row.get("experimentVariantCount"),
                "baseExperimentExhausted": row.get("baseExperimentExhausted") is True,
                "experimentExhausted": row.get("experimentExhausted") is True,
                "targetCategories": row.get("targetCategories") or [],
                "negativeMemoryMatches": row.get("negativeMemoryMatches"),
                "llmAdvisorApplied": row.get("llmAdvisorApplied") is True,
                "llmAdvisorRescue": row.get("llmAdvisorRescue") is True,
                "llmAdvisorExplorationRescue": row.get("llmAdvisorExplorationRescue") is True,
                "providerPositiveProgramReplay": row.get("providerPositiveProgramReplay") is True,
                "providerPositiveProgramProductionRescue": row.get("providerPositiveProgramProductionRescue") is True,
                "positiveProgramFingerprint": row.get("positiveProgramFingerprint"),
                "forcePreferredRequested": row.get("forcePreferredRequested"),
                "forcePreferredSelected": row.get("forcePreferredSelected") is True,
                "crossWaveCausalReady": row.get("crossWaveCausalReady") is True,
                "crossWaveCausalSelected": row.get("crossWaveCausalSelected") is True,
                "crossWaveCausalProfile": str(row.get("crossWaveCausalProfile") or ""),
                "forcePreferredCausalBridge": row.get("forcePreferredCausalBridge") is True,
                "forcePlayerResponseContinuationBridge": row.get("forcePlayerResponseContinuationBridge") is True,
                "forcePlayerResponseContinuationBridgeScope": str(
                    row.get("forcePlayerResponseContinuationBridgeScope") or ""
                ),
                "forcePreferredCausalFailureClass": str(
                    row.get("forcePreferredCausalFailureClass") or ""
                ),
                "postExhaustionStrategyProfile": row.get("postExhaustionStrategyProfile"),
                "postExhaustionStrategyMethod": row.get("postExhaustionStrategyMethod"),
                "postExhaustionSourceFailureClass": row.get("postExhaustionSourceFailureClass"),
                "postExhaustionCandidateProfiles": [
                    str(value)
                    for value in row.get("postExhaustionCandidateProfiles") or []
                    if str(value)
                ],
                "explorationChainEnabled": row.get("explorationChainEnabled") is True,
                "explorationModeEnabled": row.get("explorationModeEnabled") is True,
                "strategyEscalated": row.get("strategyEscalated") is True,
                "llmAdvisorStrategy": row.get("llmAdvisorStrategy"),
                "llmAdvisorProfile": row.get("llmAdvisorProfile"),
                "llmAdvisorConfidence": row.get("llmAdvisorConfidence"),
                "llmAdvisorSourceFailureClass": row.get("llmAdvisorSourceFailureClass"),
                "llmAdvisorFailureCompatibility": row.get("llmAdvisorFailureCompatibility"),
                "llmAdvisorExperimentFingerprint": row.get("llmAdvisorExperimentFingerprint"),
                "llmAdvisorGuidanceKind": row.get("llmAdvisorGuidanceKind"),
                "metaGapEscalated": row.get("metaGapEscalated") is True,
                "llmAdvisorExperiment": copy.deepcopy(
                    row.get("llmAdvisorExperiment")
                    if isinstance(row.get("llmAdvisorExperiment"), dict)
                    else {}
                ),
                "hypotheses": row.get("hypotheses") or [],
            }
            for key, row in plans.items()
            if isinstance(row, dict)
        },
    }


def persist_accepted_programs(
    accepted: list[dict[str, Any]],
) -> tuple[set[str], dict[str, str]]:
    """Compile strict accepted adaptive programs into existing Provider v3 DATA.

    This writes only structured override DATA inside the current Repair workspace.
    It never persists generated JS. Final current-byte yield remains publication
    authority; a compile rejection therefore leaves the provider unresolved.
    """
    current = load(OVERRIDES, {})
    if not isinstance(current, dict):
        current = {}
    compiled: set[str] = set()
    rejected: dict[str, str] = {}
    positive_records: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for row in accepted:
        if not isinstance(row, dict):
            continue
        provider = cid(row.get("provider"))
        program = row.get("acceptedProgram") if isinstance(row.get("acceptedProgram"), dict) else {}
        if not provider or not program:
            continue
        try:
            compiled_data = compile_program(program, provider)
            # Legacy programs may omit the options failure label while their
            # accepted Brain plan records a media failure. Validate admission
            # before changing override DATA, and report rejection per provider.
            positive_record(row, compiled_data)
            current = apply_compiled(current, compiled_data)
        except (TypeError, ValueError) as exc:
            reason = str(exc)[:240] or type(exc).__name__
            rejected[provider] = reason
            row["v3ProgramPersistence"] = {
                "status": "rejected",
                "reason": reason,
            }
            continue
        compiled.add(provider)
        positive_records.append((row, compiled_data))
        row["v3ProgramPersistence"] = {
            "status": "compiled",
            "learnedRouteCount": len(compiled_data.get("learnedRoutes") or []),
            "searchPlanCount": len(compiled_data.get("searchRequestPlan") or []),
            "providerValuePlanCount": len(compiled_data.get("providerValuePlan") or []),
            "source": str(compiled_data.get("source") or ""),
        }
    if compiled:
        write(OVERRIDES, current)
        positive = merge_positive_program_records(positive_records, path=POSITIVE_MEMORY)
        durable = {cid(row.get("providerId")) for row in positive.get("entries") or [] if isinstance(row, dict)}
        for row, _compiled_data in positive_records:
            provider = cid(row.get("provider"))
            row["positiveProgramMemory"] = {
                "status": "persisted" if provider in durable else "missing",
                "path": POSITIVE_MEMORY.relative_to(ROOT).as_posix() if POSITIVE_MEMORY.is_relative_to(ROOT) else str(POSITIVE_MEMORY),
            }
    return compiled, rejected


def classify_lab_playback_durability(
    playable_lab_providers: set[str],
    compiled_accepted_providers: set[str],
) -> tuple[set[str], set[str]]:
    """Separate proven lab playback from a durable model-generated repair.

    Playback with zero accepted/compiled program (real 38009526194:
    animevostfr fixedInLab=1, rawLabAccepted=0) is diagnostic evidence,
    not a new provider repair. Never rematerialize unchanged baseline bytes
    and then call the resulting candidate a repair.
    """
    playable = {cid(p) for p in playable_lab_providers if cid(p)}
    compiled = {cid(p) for p in compiled_accepted_providers if cid(p)}
    return playable & compiled, playable - compiled


def durable_accepted_rows(
    accepted: list[dict[str, Any]],
    compiled_providers: set[str],
) -> list[dict[str, Any]]:
    """Return one persistable accepted repair per provider.

    Sandbox/Lab acceptance is exploratory evidence only. A repair becomes a
    production candidate only after its accepted program compiled into durable
    Provider v3 DATA. Compile-rejected rows remain useful Learning evidence but
    must not inflate acceptedRepairCount, influence rotation, or keep a provider
    in Repair instead of handing it to Learning.
    """
    # PROVIDER_BRAIN_DURABLE_ACCEPTANCE_V1
    by_provider: dict[str, dict[str, Any]] = {}
    for row in accepted:
        if not isinstance(row, dict):
            continue
        provider = cid(row.get("provider"))
        persistence = (
            row.get("v3ProgramPersistence")
            if isinstance(row.get("v3ProgramPersistence"), dict)
            else {}
        )
        if (
            provider
            and provider in compiled_providers
            and persistence.get("status") == "compiled"
        ):
            by_provider[provider] = row
    return [by_provider[provider] for provider in sorted(by_provider)]


def source_discovery_report_summary(report: dict[str, Any]) -> dict[str, Any]:
    proposals = []
    for row in report.get("proposals") or []:
        if not isinstance(row, dict):
            continue
        discovery = row.get("discovery") if isinstance(row.get("discovery"), dict) else {}
        bypass = discovery.get("bypass") if isinstance(discovery.get("bypass"), dict) else {}
        proposals.append({
            "provider": cid(row.get("provider")),
            "status": str(row.get("status") or ""),
            "error": str(row.get("error") or ""),
            "discoveredSourceCount": int(discovery.get("discoveredSourceCount") or 0),
            "testedSourceCount": int(discovery.get("testedSourceCount") or 0),
            "workingSourceCount": int(discovery.get("workingSourceCount") or 0),
            "bypass": {
                "cloudflareDetected": int(bypass.get("cloudflareDetected") or 0),
                "browserAttempts": int(bypass.get("browserAttempts") or 0),
                "browserSuccesses": int(bypass.get("browserSuccesses") or 0),
                "browserFailures": int(bypass.get("browserFailures") or 0),
            },
        })
    return {
        "attemptedProviders": report.get("attemptedProviders") or [],
        "preparedProviders": report.get("preparedProviders") or [],
        "acceptedProviders": report.get("acceptedProviders") or [],
        "rolledBackProviders": report.get("rolledBackProviders") or [],
        "healthOk": report.get("healthOk"),
        "error": report.get("error"),
        "proposals": proposals,
    }


def materialize(provider_ids: set[str] | list[str]) -> None:
    """Materialize only accepted Brain targets, then validate the published view."""
    # PROVIDER_BRAIN_INCREMENTAL_MATERIALIZATION_V1
    # Brain repairs mutate provider-owned DATA, not the common ProviderBase/Core.
    # Rebuilding every active provider here makes one accepted repair O(catalogue)
    # and dominates runtime as the catalogue grows. Keep common/global rebuilds in
    # their release/Core lanes; a Brain wave rebuilds only providers it changed.
    targets = sorted({cid(value) for value in provider_ids if cid(value)})
    if not targets:
        return
    for provider_id in targets:
        run(
            sys.executable,
            "scripts/reconcile_provider_domain_metadata.py",
            "--rebuild",
            "--provider",
            provider_id,
        )
        run(
            sys.executable,
            "scripts/materialize_provider_v3_one.py",
            provider_id,
            "--preserve-structured-data",
        )
    reconcile = [
        sys.executable,
        "scripts/reconcile_targeted_provider_publication.py",
    ]
    for provider_id in targets:
        reconcile.extend(["--provider", provider_id])
    run(*reconcile)
    run(sys.executable, "scripts/validate_published_provider_config.py")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", action="append", default=[], help="Optional provider id; repeatable. Empty = current census repairQueue only.")
    parser.add_argument("--source-proof-report", type=Path, help="Current-run source-proven audit cohort, sandbox-only outside repairQueue.")
    parser.add_argument(
        "--architecture-force",
        action="store_true",
        help="Allow explicit current dynamic completeness targets outside repairQueue; implicit portfolio selection remains repairQueue-only.",
    )
    parser.add_argument("--force-preferred-profile", default="", help="Approved bounded Brain architecture FORCE profile")
    parser.add_argument("--waves", type=int, default=5)
    parser.add_argument(
        "--strict-wave-cap",
        action="store_true",
        help="Treat --waves as a hard caller-owned cap; Fast/Repair use this and hand remaining hypotheses to Learning.",
    )
    parser.add_argument("--batch-size", type=int, default=48)
    parser.add_argument("--health-concurrency", type=int, default=0, help="0 = auto per packed batch (1..8)")
    parser.add_argument("--max-rounds-per-batch", type=int, default=3, help="Deep repair rounds per packed batch. Fast Repair sets 1; Learning/deep lanes keep the multi-round default.")
    parser.add_argument("--focused-audit-followup", action="store_true",
                        help="Audit Fast: execute all <=5 requested JS in wave 1; wave 2 only on new causal successor, otherwise Learning.")
    parser.add_argument("--current-audit-cohort", action="store_true",
                        help="Audit all explicitly requested current NO PROOF / CHAIN REACHED JS, including Fast zero-route cases. Requires exact current-run Fast report.")
    parser.add_argument("--include-environment", action="store_true", help="Include harness/environment-blocked cases in diagnostic staging; provider-code mutation still requires implementation evidence.")
    parser.add_argument("--shard-count", type=int, default=1)
    parser.add_argument("--shard-index", type=int, default=0)
    parser.add_argument("--work-dir", type=Path, default=DEFAULT_WORK)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--keep-work", action="store_true")
    parser.add_argument("--time-budget-seconds", type=int, default=2100, help="Graceful portfolio work budget; writes a resumable report before outer workflow timeout.")
    parser.add_argument("--min-start-batch-seconds", type=int, default=360, help="Do not start another expensive batch below this remaining budget.")
    args = parser.parse_args()
    preferred = str(args.force_preferred_profile or "").strip().casefold()
    if preferred and (
        not args.architecture_force or not args.provider or len(args.provider) > 12
        or not re.fullmatch(r"[a-z][a-z0-9_]*_v[0-9]+", preferred)
    ):
        raise SystemExit("Brain preferred profile requires --architecture-force and 1-12 providers")
    if preferred:
        os.environ["NUVIO_BRAIN_FORCE_PREFERRED_PROFILE"] = preferred
        if len(args.provider) > 1:
            os.environ["NUVIO_BRAIN_FORCE_PREFERRED_BATCH"] = "1"

    shard_count = max(1, min(int(args.shard_count), 64))
    shard_index = int(args.shard_index)
    if not 0 <= shard_index < shard_count:
        raise SystemExit("invalid shard index")
    requested_waves = max(1, min(int(args.waves), 6))
    waves = requested_waves
    batch_size = max(4, min(int(args.batch_size), 96))
    time_budget_seconds = max(300, min(int(args.time_budget_seconds), 14400))
    min_start_batch_seconds = max(60, min(int(args.min_start_batch_seconds), time_budget_seconds))
    max_rounds_per_batch = max(1, min(int(args.max_rounds_per_batch), 5))

    # Recover any strict positive program prior lost by an evidence-only commit or
    # state-reset accident. Historical rows are recompiled under the current
    # compiler and remain priors only; they never bypass current-byte gates.
    historical_reports = sorted(
        path for path in (ROOT / "automation").glob("provider-brain-repair-*.json")
        if path.is_file() and path.name != "provider-brain-repair-latest.json"
    )
    positive_recovery = recover_positive_program_memory(
        historical_reports,
        memory_path=POSITIVE_MEMORY,
    )
    print(
        "FIELD_PROVIDER_BRAIN_POSITIVE_RECOVERY "
        f"reports={positive_recovery['reportCount']} "
        f"recovered={positive_recovery['recoveredRecordCount']} "
        f"durable={positive_recovery['durableRecordCount']} "
        f"providers={','.join(positive_recovery['durableProviders']) or 'none'}",
        flush=True,
    )

    # Rebuild structural prior memory from the exact current repo/census before
    # selecting experiments. This memory never grants acceptance authority; it
    # only supplies route/strategy priors to the adaptive sandbox.
    run(
        sys.executable,
        "scripts/build_brain_repair_experience.py",
        "--output", str(EXPERIENCE),
    )
    experience = load(EXPERIENCE, {})

    source_qualified = set()
    current_audit_ids: set[str] = set()
    if args.current_audit_cohort and not args.source_proof_report:
        raise SystemExit("--current-audit-cohort requires a current-run Fast source report")
    if args.source_proof_report:
        report_path = (
            args.source_proof_report
            if args.source_proof_report.is_absolute()
            else ROOT / args.source_proof_report
        )
        source_qualified = live_source_proof_providers(
            report_path,
            run_id=str(os.environ.get("GITHUB_RUN_ID") or "").strip(),
        )
        if args.current_audit_cohort:
            receipt = load(report_path, {})
            current_audit_ids = {
                cid(row.get("providerId"))
                for row in receipt.get("providers") or []
                if isinstance(row, dict) and cid(row.get("providerId"))
            }
            requested_ids = {cid(value) for value in args.provider if cid(value)}
            if not current_audit_ids or current_audit_ids != requested_ids:
                raise SystemExit("current audit scope differs from the executed Fast batch")
            print(
                "FIELD_BRAIN_CURRENT_AUDIT_FULL_SCOPE "
                f"requested={len(requested_ids)} route_positive={len(source_qualified)} "
                f"route_unknown={len(current_audit_ids - source_qualified)} "
                "latest_js=true repair_not_certification=true",
                flush=True,
            )
        print(
            "FIELD_BRAIN_LIVE_SOURCE_ADMISSION "
            f"qualified={len(source_qualified)} ids={','.join(sorted(source_qualified)) or 'none'} "
            "current_provider_js=true same_run=true publication=false",
            flush=True,
        )
    selected, skipped_environment, rows = select_targets(
        args.provider,
        include_environment=args.include_environment,
        shard_count=shard_count,
        shard_index=shard_index,
        architecture_force=args.architecture_force,
        source_qualified=source_qualified,
        current_audit_ids=current_audit_ids,
    )
    advisor_hypotheses = advisor_wave_budget(selected)
    if args.strict_wave_cap:
        waves = requested_waves
        advisor_dynamic_wave_ceiling = requested_waves
        print(
            "FIELD_PROVIDER_BRAIN_STRICT_WAVE_CAP "
            f"requested_waves={requested_waves} advisor_hypotheses={advisor_hypotheses} "
            f"providers={','.join(selected)}",
            flush=True,
        )
    else:
        waves = max(requested_waves, advisor_hypotheses)
        advisor_dynamic_wave_ceiling = max(requested_waves, 9)
    # Advisor guidance can synthesize a new, distinct executable fingerprint
    # only after a prior hypothesis has been observed under current bytes.
    # Three bounded fingerprints may be consumed by one advisor executor and
    # three more by its meta-gap fallback. Reserve ONE additional convergence
    # wave after that six-wave advisor budget so the freshly exhausted memory can
    # actually select and execute the first coded post-exhaustion Bloc. Without
    # this wave, real runs stop exactly when postExhaustionCandidateProfiles first
    # become eligible (Moiflix 46176069840), converting evidence into handoff
    # instead of a new executable hypothesis. The portfolio time budget remains
    # the hard runtime cutoff.
    # Keep room for at most three actually executed coded post-exhaustion
    # Blocs after the six bounded advisor fingerprints. Per-provider counters
    # below stop rotation after three coded attempts even when the run begins
    # with already-persisted advisor debt.
    if advisor_hypotheses > requested_waves and not args.strict_wave_cap:
        print(
            "FIELD_PROVIDER_BRAIN_ADVISOR_ROTATION "
            f"requested_waves={requested_waves} effective_waves={waves} "
            f"advisor_hypotheses={advisor_hypotheses} "
            f"providers={','.join(selected)}",
            flush=True,
        )

    if not selected:
        payload = {
            "schemaVersion": 1,
            "selectedProviderCount": 0,
            "selectedProviders": [],
            "skippedEnvironmentProviders": skipped_environment,
            "waves": [],
            "remainingProviders": [],
            "message": "no repairable providers selected from current census queue",
            "selectionSource": (
                "automation/provider-repair-batch-plan-latest.json:dynamicVariantProviders"
                if args.architecture_force and args.provider
                else "automation/provider-census-status.json:repairQueue"
            ),
            "positiveProgramRecovery": {
                "reportCount": int(positive_recovery.get("reportCount") or 0),
                "recoveredRecordCount": int(positive_recovery.get("recoveredRecordCount") or 0),
                "durableRecordCount": int(positive_recovery.get("durableRecordCount") or 0),
                "durableProviders": list(positive_recovery.get("durableProviders") or []),
            },
            "experienceMemory": {
                "providerCount": int(experience.get("providerCount") or 0),
                "operationalProviderCount": int(experience.get("operationalProviderCount") or 0),
                "strategyCount": len(experience.get("strategyPatterns") or {}),
            },
        }
        write(args.output if args.output.is_absolute() else ROOT / args.output, payload)
        print("FIELD_PROVIDER_BRAIN_REPAIR_EMPTY")
        return 0

    work = args.work_dir if args.work_dir.is_absolute() else ROOT / args.work_dir
    if work.exists():
        shutil.rmtree(work)
    work.mkdir(parents=True)
    remaining = list(selected)
    wave_reports: list[dict[str, Any]] = []
    all_accepted: list[dict[str, Any]] = []
    all_raw_lab_accepted: list[dict[str, Any]] = []
    all_fixed: set[str] = set()
    all_lab_only: set[str] = set()
    all_deferred: set[str] = set()
    all_proof_validation_only: set[str] = set()
    all_non_executable: set[str] = set()
    all_harness_differential: set[str] = set()
    all_compiled_programs: set[str] = set()
    all_program_compile_failures: dict[str, str] = {}
    no_progress_reason: str | None = None
    time_budget_exhausted = False
    processed_providers: set[str] = set()
    sandbox_exploration_carryover: dict[str, dict[str, Any]] = {}
    sandbox_exploration_replayed: set[str] = set()
    sandbox_exploration_priority: set[str] = set()
    failed_script_followups: set[str] = set()
    advisor_rotation_priority: set[str] = set()
    evolved_rotation_priority: set[str] = set()
    evolved_rotation_counts: dict[str, int] = {}
    family_frontier_deferred_seen: set[str] = set()
    started_monotonic = time.monotonic()
    deadline_monotonic = started_monotonic + time_budget_seconds

    requested_health_concurrency = int(args.health_concurrency)
    health_concurrency_setting = (
        max(1, min(requested_health_concurrency, 8))
        if requested_health_concurrency > 0
        else 0
    )
    clearance_file: Path | None = None
    previous_clearance_file = os.environ.get("NUVIO_CLOUDFLARE_CLEARANCE_FILE")
    if not (previous_clearance_file and Path(previous_clearance_file).is_file()):
        try:
            acquired_clearances = acquire_runtime_clearances(
                selected,
                max_providers=min(8, max(1, len(selected))),
            )
        except Exception as error:  # noqa: BLE001 - clearance must not abort repair
            acquired_clearances = {}
            print(
                "FIELD_PROVIDER_BRAIN_CLOUDFLARE_BYPASS_ERROR "
                f"error={type(error).__name__}:{str(error)[:120]}",
                flush=True,
            )
        if acquired_clearances:
            clearance_file = write_runtime_clearance_file(acquired_clearances)
            os.environ["NUVIO_CLOUDFLARE_CLEARANCE_FILE"] = str(clearance_file)
            for provider, clearance in sorted(acquired_clearances.items()):
                print(
                    "FIELD_PROVIDER_BRAIN_CLOUDFLARE_BYPASS "
                    f"provider={provider} status={clearance.get('status')} "
                    f"cookies={len(clearance.get('cookies') or [])} "
                    f"via={clearance.get('via') or 'none'} "
                    "proof_authority=false publication=false",
                    flush=True,
                )

    try:
        for wave in range(1, advisor_dynamic_wave_ceiling + 1):
            if wave > waves or not remaining:
                break
            accepted_this_wave: list[dict[str, Any]] = []
            fixed_this_wave: set[str] = set()
            deferred_this_wave: set[str] = set()
            proof_validation_this_wave: set[str] = set()
            non_executable_this_wave: set[str] = set()
            advisor_rotation_this_wave: set[str] = set()
            batch_reports: list[dict[str, Any]] = []
            memory_before = repair_memory_fingerprint()
            frontier = repair_wave_frontier(
                remaining,
                pinned=advisor_rotation_priority | evolved_rotation_priority | sandbox_exploration_priority,
                visited_in_run=processed_providers,
                rows=rows,
            )
            frontier = pack_explicit_small_causal_cohort(
                frontier, remaining, args.provider,
                wave=wave,
                max_waves=waves,
                strict_wave_cap=bool(args.strict_wave_cap),
                batch_size=batch_size,
                focused_audit=bool(args.focused_audit_followup),
            )
            frontier = pack_explicit_single_wave_cohort(
                frontier, remaining, args.provider,
                wave=wave,
                max_waves=waves,
                strict_wave_cap=bool(args.strict_wave_cap),
                batch_size=batch_size,
            )
            wave_input = list(frontier.get("providers") or [])
            family_deferred_this_wave = {
                cid(value) for value in frontier.get("deferred") or [] if cid(value)
            }
            family_frontier_deferred_seen.update(family_deferred_this_wave)
            if not wave_input:
                no_progress_reason = "empty_family_frontier"
                break
            print(
                "FIELD_PROVIDER_BRAIN_FAMILY_FRONTIER "
                f"wave={wave} selected={len(wave_input)} deferred={len(family_deferred_this_wave)} "
                f"frontier_families={len(frontier.get('frontierFamilies') or [])} "
                f"fanout_families={len(frontier.get('fanoutFamilies') or [])} "
                f"pinned_families={len(frontier.get('pinnedFamilies') or [])}",
                flush=True,
            )

            for batch_index, batch_plan in enumerate(repair_batches(
                wave_input, batch_size, architecture_force=args.architecture_force
            ), start=1):
                budget_remaining = deadline_monotonic - time.monotonic()
                if budget_remaining < min_start_batch_seconds:
                    time_budget_exhausted = True
                    no_progress_reason = "time_budget_exhausted"
                    break
                batch = list(batch_plan["providers"])
                batch_root = work / f"wave-{wave}" / f"batch-{batch_index}"
                stage = batch_root / "stage"
                output = batch_root / "output"
                targets_file = batch_root / "targets.json"
                batch_root.mkdir(parents=True, exist_ok=True)
                original_batch = list(batch)
                source_discovery_report: dict[str, Any] = {
                    "acceptedProviders": [], "rolledBackProviders": [], "proposals": [],
                }
                discovery_accepted: set[str] = set()
                discovery_rows: list[dict[str, Any]] = []
                if str(os.environ.get("NIAKVIO_BRAIN_SOURCE_DISCOVERY", "1")).strip().casefold() not in {"0", "false", "off", "no"}:
                    try:
                        source_discovery_report = run_batch_source_discovery(
                            original_batch,
                            batch_root / "discovery",
                            max_providers=_env_int("NIAKVIO_BRAIN_SOURCE_DISCOVERY_PROVIDERS", 8, 1, 96),
                            budget_seconds=_env_int("NIAKVIO_BRAIN_SOURCE_DISCOVERY_BUDGET", 100, 10, 1200),
                            max_sources=_env_int("NIAKVIO_BRAIN_SOURCE_DISCOVERY_SOURCES", 6, 1, 24),
                            max_probes=_env_int("NIAKVIO_BRAIN_SOURCE_DISCOVERY_PROBES", 8, 1, 32),
                            timeout=_env_int("NIAKVIO_BRAIN_SOURCE_DISCOVERY_TIMEOUT", 5, 2, 30),
                            wait_ms=_env_int("NIAKVIO_BRAIN_SOURCE_DISCOVERY_WAIT_MS", 25000, 3000, 25000),
                            max_browser_fetches=_env_int("NIAKVIO_BRAIN_SOURCE_DISCOVERY_BROWSER_FETCHES", 4, 0, 24),
                            health_timeout=_env_int("NIAKVIO_BRAIN_SOURCE_DISCOVERY_HEALTH_TIMEOUT", 180, 30, 600),
                            materialize_fn=materialize,
                        )
                    except Exception as error:
                        source_discovery_report = {
                            "acceptedProviders": [], "rolledBackProviders": [], "proposals": [],
                            "error": f"{type(error).__name__}:{str(error)[:160]}",
                        }
                    discovery_accepted = {
                        cid(provider)
                        for provider in source_discovery_report.get("acceptedProviders") or []
                        if cid(provider)
                    }
                    discovery_rolled_back = [
                        cid(provider)
                        for provider in source_discovery_report.get("rolledBackProviders") or []
                        if cid(provider)
                    ]
                    print(
                        "FIELD_PROVIDER_BRAIN_SOURCE_DISCOVERY_BATCH "
                        f"wave={wave} batch={batch_index} "
                        f"accepted={','.join(sorted(discovery_accepted)) or 'none'} "
                        f"rolled_back={','.join(sorted(discovery_rolled_back)) or 'none'} "
                        f"error={str(source_discovery_report.get('error') or 'none')} "
                        "authority=false",
                        flush=True,
                    )
                    proposal_map = {
                        cid(row.get("provider")): row
                        for row in source_discovery_report.get("proposals") or []
                        if isinstance(row, dict) and cid(row.get("provider"))
                    }
                    for provider in sorted(discovery_accepted):
                        discovery_rows.append(synthetic_accepted_row(provider, proposal_map.get(provider) or {}))
                    if discovery_accepted:
                        processed_providers.update(discovery_accepted)
                        fixed_this_wave.update(discovery_accepted)
                        batch = [provider for provider in original_batch if provider not in discovery_accepted]
                        if not batch:
                            accepted_this_wave.extend(discovery_rows)
                            batch_reports.append({
                                "batch": batch_index,
                                "groupId": batch_plan.get("groupId"),
                                "repairScope": batch_plan.get("repairScope"),
                                "capabilityStrategy": batch_plan.get("capabilityStrategy"),
                                "familyGroups": batch_plan.get("familyGroups") or [],
                                "providerCount": len(original_batch),
                                "providers": original_batch,
                                "healthConcurrency": health_concurrency_for_batch(requested_health_concurrency, len(original_batch)),
                                "acceptedCount": len(discovery_rows),
                                "causalProgressObserved": True,
                                "causalProgressCount": len(discovery_rows),
                                "accepted": discovery_rows,
                                "fixedInLab": sorted(discovery_accepted),
                                "sourceDiscoveryAccepted": sorted(discovery_accepted),
                                "sourceDiscoveryReport": source_discovery_report_summary(source_discovery_report),
                                "harnessDifferentialProviders": [],
                                "deferredToLearning": [],
                                "proofValidationOnly": [],
                                "nonExecutableLearningHandoff": [],
                                "genericLearningHandoff": [],
                                "unexecutableLlmHandoff": [],
                                "advisorRotationPending": [],
                                "evolvedStrategyRotationPending": [],
                                "evolvedStrategyExecutedCounts": {},
                                "crossWaveExplorationCarryoverApplied": [],
                                "crossWaveExplorationCarryoverCaptured": [],
                                "crossWaveExplorationCarryoverScheduled": [],
                                "advisorRemainingFingerprintCounts": {},
                                "brain": {},
                            })
                            continue
                write(targets_file, {"targets": [{"id": provider} for provider in batch]})

                run(sys.executable, "scripts/stage_published.py", "--stage", str(stage), "--include-file", str(targets_file))
                carryover_applied = apply_cross_wave_exploration_parents(
                    stage,
                    stage / "candidates.json",
                    sandbox_exploration_carryover,
                    batch,
                    target_wave=wave,
                    already_replayed=sandbox_exploration_replayed,
                )
                for provider in carryover_applied:
                    sandbox_exploration_replayed.add(sandbox_exploration_replay_key(
                        provider, sandbox_exploration_carryover[provider]["candidate"],
                    ))
                sandbox_exploration_priority.difference_update(carryover_applied)
                env = os.environ.copy()
                batch_concurrency = health_concurrency_for_batch(requested_health_concurrency, len(batch))
                env["NUVIO_HEALTH_CONCURRENCY"] = str(batch_concurrency)
                env["NUVIO_BRAIN_REPAIR_WAVE"] = str(wave)
                env["NUVIO_BRAIN_EXPLORATION_CHAIN"] = "1"
                # Fast source discovery and Deep often run different fixture sets.
                # Preserve current-run HTTP route evidence only as a strategy
                # prior. Deep always repairs the current published JS, not the
                # source version that produced a historical digest.
                if args.source_proof_report and source_qualified:
                    source_path = args.source_proof_report
                    if not source_path.is_absolute():
                        source_path = ROOT / source_path
                    env["NUVIO_BRAIN_SOURCE_PROOF_REPORT"] = str(source_path.resolve())
                else:
                    env.pop("NUVIO_BRAIN_SOURCE_PROOF_REPORT", None)
                # Never leak a FORCE-only experiment preference to regular
                # production Fast Repair. Selection is still causal/negative
                # memory gated by the Brain planner.
                if not args.architecture_force:
                    env.pop("NUVIO_BRAIN_FORCE_PREFERRED_PROFILE", None)
                # Fast Repair is production exploration, never Learning mode.
                # An inherited planner-mode value would make
                # brain_repair_runtime._exploration_chain_enabled() false even
                # though the chain flag is explicitly set above.
                env.pop("NUVIO_BRAIN_PLANNER_MODE", None)
                print(
                    "FIELD_PROVIDER_BRAIN_EXPLORATION_ENV "
                    f"wave={wave} chain={env.get('NUVIO_BRAIN_EXPLORATION_CHAIN','')} "
                    f"planner_mode={env.get('NUVIO_BRAIN_PLANNER_MODE','') or 'production'} "
                    f"architecture_force={str(args.architecture_force).lower()} "
                    f"preferred_profile={env.get('NUVIO_BRAIN_FORCE_PREFERRED_PROFILE','') or 'none'}",
                    flush=True,
                )
                batch_timeout = max(
                    120,
                    min(
                        max(1800, len(batch) * 120),
                        int(max(120, deadline_monotonic - time.monotonic() - 45)),
                    ),
                )
                try:
                    deep_cmd = [
                        sys.executable,
                        "scripts/run_adaptive_deep_repair.py",
                        "--stage", str(stage),
                        "--registry", str(stage / "candidates.json"),
                        "--output", str(output),
                        "--max-rounds", str(max_rounds_per_batch),
                    ]
                    # Report provenance is explicit. Deep validates run scope,
                    # not a SHA match against a previous provider version.
                    if args.source_proof_report and source_qualified:
                        deep_cmd.extend([
                            "--source-proof-report",
                            env["NUVIO_BRAIN_SOURCE_PROOF_REPORT"],
                        ])
                    # Inherited shell/process environment alone did not retain
                    # caller intent in real FORCE 42418798197/42419700785.
                    # Pass the scoped selection to the Deep process explicitly.
                    if preferred:
                        deep_cmd.extend(["--force-preferred-profile", preferred])
                    run(*deep_cmd, env=env, timeout=batch_timeout)
                except subprocess.TimeoutExpired:
                    time_budget_exhausted = True
                    no_progress_reason = "time_budget_exhausted_during_batch"
                    break

                processed_providers.update(batch)
                repair_report = load(output / "repair-report.json", {})
                round_audit = repair_report.get("rounds") if isinstance(repair_report, dict) else None
                causal_progress_observed = isinstance(round_audit, list)
                causal_progress_count = sum(
                    len(round_row.get("exploration_progress") or [])
                    for round_row in (round_audit or [])
                    if isinstance(round_row, dict)
                    and isinstance(round_row.get("exploration_progress"), list)
                ) if causal_progress_observed else 0
                health = load(output / "health-results.json", {})
                accepted = accepted_rows(repair_report)
                fixed = fixed_providers(health) | discovery_accepted
                brain_summary = sanitized_brain(repair_report)
                failed_script_followups.update(
                    executed_nonprogress_script_followups(brain_summary)
                )
                harness_differential = {
                    cid(value)
                    for value in brain_summary.get("harnessDifferentialProviders") or []
                    if cid(value)
                }
                all_harness_differential.update(harness_differential)
                deferred = {
                    cid(row.get("providerId"))
                    for row in (brain_summary.get("plans") or {}).values()
                    if isinstance(row, dict)
                    and row.get("experimentExhausted") is True
                    and cid(row.get("providerId"))
                    and cid(row.get("providerId")) not in harness_differential
                }
                deferred.update(
                    exhausted_from_negative_memory(brain_summary) - harness_differential
                )
                generic_learning_handoff = generic_unadvised_learning_handoff(
                    brain_summary,
                    accepted,
                    fixed,
                )
                unexecutable_llm_handoff = unexecutable_llm_advisor_handoff(
                    brain_summary,
                )
                validation_only, non_executable_learning = non_executable_plan_disposition(
                    brain_summary,
                    accepted,
                    fixed,
                    harness_differential,
                )
                proof_validation_this_wave.update(validation_only)
                non_executable_this_wave.update(non_executable_learning)
                if validation_only or non_executable_learning:
                    print(
                        "FIELD_PROVIDER_BRAIN_NO_EXECUTABLE_PLAN "
                        f"wave={wave} validation_only={','.join(sorted(validation_only)) or 'none'} "
                        f"learning_debt={','.join(sorted(non_executable_learning)) or 'none'} "
                        "generated_provider_repair=false",
                        flush=True,
                    )
                deferred.update(non_executable_learning)
                generic_learning_handoff.difference_update(harness_differential)
                unexecutable_llm_handoff.difference_update(harness_differential)
                deferred.update(generic_learning_handoff)
                deferred.update(unexecutable_llm_handoff)
                deferred.difference_update(harness_differential)

                # A provider with another sanitized, not-yet-failed advisor
                # fingerprint is not Learning debt yet. Keep it in the same
                # portfolio run so the next wave tries B after A, then C after B.
                #
                # Dynamic meta-gap guidance is synthesized from current memory
                # and therefore may not exist in the imported guidance file.
                # If that synthesized child actually executed and failed (or made
                # non-publishable progress), the next bounded wave must see the
                # new memory immediately instead of requiring another workflow.
                advisor_failure_classes = {
                    cid(plan.get("providerId")): str(plan.get("failureClass") or "")
                    for plan in (brain_summary.get("plans") or {}).values()
                    if isinstance(plan, dict) and cid(plan.get("providerId"))
                }
                untried_advisor = untried_advisor_fingerprints(
                    batch,
                    failure_classes=advisor_failure_classes,
                )
                dynamic_advisor_rotation = executed_advisor_rotation_pending(brain_summary)
                advisor_rotation_pending = {
                    provider for provider in deferred
                    if (provider in untried_advisor or provider in dynamic_advisor_rotation)
                    and provider not in non_executable_learning
                }

                # A real coded post-exhaustion child must be allowed to replan
                # from its freshly persisted negative result. Otherwise the
                # base v0-v3 debt plus this one final-variant failure makes
                # exhausted_from_negative_memory() hand the provider to Learning
                # exactly before the planner can select the next installed Bloc.
                executed_evolved = (
                    executed_evolved_strategy_rotation_pending(brain_summary)
                    - harness_differential
                )
                evolved_rotation_pending: set[str] = set()
                for provider in sorted(executed_evolved):
                    count = evolved_rotation_counts.get(provider, 0) + 1
                    evolved_rotation_counts[provider] = count
                    if count < 3:
                        evolved_rotation_pending.add(provider)
                deferred.difference_update(advisor_rotation_pending)
                deferred.difference_update(evolved_rotation_pending)

                accepted_providers = {
                    cid(row.get("provider"))
                    for row in accepted
                    if isinstance(row, dict) and cid(row.get("provider"))
                }
                carryover_eligible = (
                    set(batch)
                    - accepted_providers
                    - fixed
                    - harness_differential
                    - validation_only
                    - non_executable_learning
                )
                captured_carryover = capture_cross_wave_exploration_parents(
                    stage,
                    stage / "candidates.json",
                    carryover_eligible,
                    source_wave=wave,
                )
                bound_successors = attach_cross_wave_player_script_followups(
                    captured_carryover,
                    brain_summary.get("attemptDiagnostics") or [],
                    brain_summary.get("learningPreferredHandoffs") or {},
                    brain_summary.get("plans") or {},
                    previously_failed_script_followups=failed_script_followups,
                )
                if bound_successors:
                    print(
                        "FIELD_PROVIDER_BRAIN_EXACT_CAUSAL_SUCCESSOR "
                        f"wave={wave} providers={','.join(bound_successors)} "
                        "profile=external_player_script_request_bootstrap_v1 "
                        "source=generated-explored-exact-child publication=false",
                        flush=True,
                    )
                sandbox_exploration_carryover.update(captured_carryover)
                # Any captured child reached a nonpublishable frontier on exact
                # bytes; it needs one retest even if the wave has NOT YET
                # classified that provider as deferred to Learning. Otherwise
                # a fresh sibling's next wave can cause an early no-progress
                # stop before the captured child ever executes as a baseline.
                # This never adds budget/waves or bypasses byte/authority gates.
                replay_next = replayable_next_wave_parents(
                    set(captured_carryover), captured_carryover, sandbox_exploration_replayed,
                    wave=wave, max_waves=waves,
                    budget_remaining_seconds=deadline_monotonic - time.monotonic(),
                    min_start_batch_seconds=min_start_batch_seconds,
                )
                deferred.difference_update(replay_next)
                sandbox_exploration_priority.update(replay_next)
                if replay_next:
                    print(
                        "FIELD_PROVIDER_BRAIN_EXACT_PARENT_RETEST_SCHEDULED "
                        f"wave={wave} providers={','.join(sorted(replay_next))} "
                        "single_replay=true sandbox_only=true publication=false",
                        flush=True,
                    )

                accepted_this_wave.extend(accepted)
                accepted_this_wave.extend(discovery_rows)
                fixed_this_wave.update(fixed)
                deferred_this_wave.update(deferred)
                advisor_rotation_this_wave.update(advisor_rotation_pending)
                batch_reports.append({
                    "batch": batch_index,
                    "groupId": batch_plan.get("groupId"),
                    "repairScope": batch_plan.get("repairScope"),
                    "capabilityStrategy": batch_plan.get("capabilityStrategy"),
                    "familyGroups": batch_plan.get("familyGroups") or [],
                    "providerCount": len(original_batch),
                    "providers": original_batch,
                    "healthConcurrency": batch_concurrency,
                    "acceptedCount": len(accepted) + len(discovery_rows),
                    "causalProgressObserved": causal_progress_observed,
                    "causalProgressCount": causal_progress_count + len(discovery_rows),
                    "accepted": accepted + discovery_rows,
                    "sourceDiscoveryAccepted": sorted(discovery_accepted),
                    "sourceDiscoveryReport": source_discovery_report_summary(source_discovery_report),
                    "fixedInLab": sorted(fixed),
                    "harnessDifferentialProviders": sorted(harness_differential),
                    "deferredToLearning": sorted(deferred),
                    "proofValidationOnly": sorted(validation_only),
                    "nonExecutableLearningHandoff": sorted(non_executable_learning),
                    "genericLearningHandoff": sorted(generic_learning_handoff),
                    "unexecutableLlmHandoff": sorted(unexecutable_llm_handoff),
                    "advisorRotationPending": sorted(advisor_rotation_pending),
                    "evolvedStrategyRotationPending": sorted(evolved_rotation_pending),
                    "evolvedStrategyExecutedCounts": {
                        provider: evolved_rotation_counts.get(provider, 0)
                        for provider in sorted(executed_evolved)
                    },
                    "crossWaveExplorationCarryoverApplied": sorted(carryover_applied),
                    "crossWaveExplorationCarryoverCaptured": sorted(captured_carryover),
                    "crossWaveExplorationCarryoverScheduled": sorted(replay_next),
                    "advisorRemainingFingerprintCounts": {
                        provider: len(untried_advisor.get(provider) or set())
                        for provider in sorted(advisor_rotation_pending)
                    },
                    "brain": brain_summary,
                })

            compiled_this_wave, compile_failures_this_wave = persist_accepted_programs(accepted_this_wave)
            compiled_this_wave = set(compiled_this_wave) | {
                cid(row.get("provider")) for row in accepted_this_wave
                if isinstance(row, dict)
                and row.get("source") == "brain-source-discovery"
                and cid(row.get("provider"))
            }
            all_compiled_programs.update(compiled_this_wave)
            all_program_compile_failures.update(compile_failures_this_wave)
            accepted_program_providers = {
                cid(row.get("provider"))
                for row in accepted_this_wave
                if cid(row.get("provider"))
                and isinstance(row.get("acceptedProgram"), dict)
                and row.get("acceptedProgram")
            }
            durable_accepted_this_wave = durable_accepted_rows(
                accepted_this_wave,
                compiled_this_wave,
            )
            compile_rejected_to_learning = (
                accepted_program_providers - compiled_this_wave
            )
            deferred_this_wave.update(compile_rejected_to_learning)
            effective_fixed_this_wave, lab_only_this_wave = classify_lab_playback_durability(
                fixed_this_wave, compiled_this_wave,
            )
            # Repair has no durable mutation if no accepted program compiled.
            # Keep identity-correct lab evidence for Brain Learning, but never
            # rematerialize/publish baseline-only "healthy" fixtures.
            deferred_this_wave.update(lab_only_this_wave)
            materialize_targets_this_wave = set(compiled_this_wave)
            if lab_only_this_wave:
                print(
                    "FIELD_PROVIDER_BRAIN_LAB_ONLY "
                    f"providers={','.join(sorted(lab_only_this_wave))} "
                    "accepted_program_compiled=false routed_to_learning=true",
                    flush=True,
                )

            all_raw_lab_accepted.extend(accepted_this_wave)
            accepted_seen = {
                cid(row.get("provider"))
                for row in all_accepted
                if isinstance(row, dict) and cid(row.get("provider"))
            }
            for row in durable_accepted_this_wave:
                provider = cid(row.get("provider"))
                if provider and provider not in accepted_seen:
                    all_accepted.append(row)
                    accepted_seen.add(provider)
            all_fixed.update(effective_fixed_this_wave)
            all_lab_only.update(lab_only_this_wave)
            all_deferred.update(deferred_this_wave)
            all_proof_validation_only.update(proof_validation_this_wave)
            all_non_executable.update(non_executable_this_wave)
            remaining = [
                provider for provider in remaining
                if (
                    provider not in effective_fixed_this_wave
                    and provider not in deferred_this_wave
                    and provider not in proof_validation_this_wave
                    and provider not in all_harness_differential
                )
            ]
            if args.focused_audit_followup and wave == 1 and args.strict_wave_cap:
                remaining, focused_deferred = focused_audit_followup(
                    remaining,
                    processed_providers,
                    sandbox_exploration_priority,
                    advisor_rotation_this_wave,
                    {
                        provider for row in batch_reports
                        for provider in row.get("evolvedStrategyRotationPending") or []
                        if cid(provider)
                    },
                    enabled=True,
                )
                if focused_deferred:
                    deferred_this_wave.update(focused_deferred)
                    all_deferred.update(focused_deferred)
                    print(
                        "FIELD_PROVIDER_BRAIN_FOCUSED_AUDIT_FOLLOWUP "
                        f"first_pass_executed={len(set(wave_input) & processed_providers)} "
                        f"causal_successors={len(set(remaining) & processed_providers)} "
                        f"direct_to_learning={len(focused_deferred)} "
                        "unchanged_current_js_not_replayed=true publication=false",
                        flush=True,
                    )
            advisor_rotation_priority = set(advisor_rotation_this_wave)
            evolved_rotation_priority = {
                provider
                for row in batch_reports
                for provider in row.get("evolvedStrategyRotationPending") or []
                if cid(provider)
            }
            memory_after = repair_memory_fingerprint()
            experiment_memory_advanced = memory_after != memory_before
            wave_reports.append({
                "wave": wave,
                "inputProviderCount": sum(row["providerCount"] for row in batch_reports),
                "familyFrontierSelectedProviders": wave_input,
                "familyFrontierDeferredProviders": sorted(family_deferred_this_wave),
                "familyFrontierGroups": list(frontier.get("frontierFamilies") or []),
                "trustedFamilyFanoutGroups": list(frontier.get("fanoutFamilies") or []),
                "pinnedAdvisorFamilyGroups": list(frontier.get("pinnedFamilies") or []),
                "acceptedCount": len(durable_accepted_this_wave),
                "causalProgressCount": sum(int(row.get("causalProgressCount") or 0) for row in batch_reports),
                "causalProgressObserved": bool(batch_reports) and all(row.get("causalProgressObserved") is True for row in batch_reports),
                "rawLabAcceptedCount": len(accepted_this_wave),
                "timeBudgetExhausted": time_budget_exhausted,
                "fixedInLabCount": len(effective_fixed_this_wave),
                "fixedInLab": sorted(effective_fixed_this_wave),
                "rawFixedInLab": sorted(fixed_this_wave),
                "labOnlyWithoutCompiledRepair": sorted(lab_only_this_wave),
                "acceptedProgramCompiledProviders": sorted(compiled_this_wave),
                "acceptedProgramCompileFailures": dict(sorted(compile_failures_this_wave.items())),
                "compileRejectedToLearning": sorted(compile_rejected_to_learning),
                "durableMaterializeTargets": sorted(materialize_targets_this_wave),
                "deferredToLearningCount": len(deferred_this_wave),
                "deferredToLearning": sorted(deferred_this_wave),
                "proofValidationOnly": sorted(proof_validation_this_wave),
                "nonExecutableLearningHandoff": sorted(non_executable_this_wave),
                "advisorRotationPending": sorted(advisor_rotation_this_wave),
                "evolvedStrategyRotationPending": sorted(evolved_rotation_priority),
                "evolvedStrategyExecutedCounts": dict(sorted(evolved_rotation_counts.items())),
                "remainingProviderCount": len(remaining),
                "unvisitedProviderCount": len(set(remaining) - processed_providers),
                "experimentMemoryAdvanced": experiment_memory_advanced,
                "exactParentRetestPending": sorted(
                    sandbox_exploration_priority & set(remaining)
                ),
                "batches": batch_reports,
            })

            if time_budget_exhausted:
                if materialize_targets_this_wave:
                    materialize(materialize_targets_this_wave)
                break

            rotation_pending = advisor_rotation_this_wave | evolved_rotation_priority
            if (
                rotation_pending
                and wave >= waves
                and waves < advisor_dynamic_wave_ceiling
            ):
                previous_waves = waves
                waves += 1
                if advisor_rotation_this_wave:
                    print(
                        "FIELD_PROVIDER_BRAIN_ADVISOR_DYNAMIC_EXTENSION "
                        f"wave={wave} previous_waves={previous_waves} effective_waves={waves} "
                        f"ceiling={advisor_dynamic_wave_ceiling} "
                        f"providers={','.join(sorted(advisor_rotation_this_wave))}",
                        flush=True,
                    )
                if evolved_rotation_priority:
                    print(
                        "FIELD_PROVIDER_BRAIN_EVOLVED_DYNAMIC_EXTENSION "
                        f"wave={wave} previous_waves={previous_waves} effective_waves={waves} "
                        f"ceiling={advisor_dynamic_wave_ceiling} max_coded_attempts=3 "
                        f"providers={','.join(sorted(evolved_rotation_priority))}",
                        flush=True,
                    )

            unvisited_remaining = set(remaining) - processed_providers
            stalled_frontier = repeated_wave_no_frontier(
                wave=wave,
                remaining_count=len(remaining),
                unvisited_provider_count=len(unvisited_remaining),
                accepted_count=len(durable_accepted_this_wave),
                exploration_progress_count=sum(
                    int(row.get("causalProgressCount") or 0) for row in batch_reports
                ),
                advisor_rotation_pending=bool(
                    advisor_rotation_this_wave or evolved_rotation_priority
                ),
                observation_complete=bool(batch_reports) and all(
                    row.get("causalProgressObserved") is True for row in batch_reports
                ),
            )
            # A *previous* wave may have captured an exact, nonpublishable
            # child while the current wave was spent on an unvisited sibling.
            # The generic no-progress stop must not discard that already
            # source-executed frontier before its one remaining eligible retest.
            # Recheck the digest and the strict caller-owned time/wave budget
            # here, not only when the child was initially captured.
            exact_parent_retest_pending = replayable_next_wave_parents(
                sandbox_exploration_priority & set(remaining),
                sandbox_exploration_carryover,
                sandbox_exploration_replayed,
                wave=wave,
                max_waves=waves,
                budget_remaining_seconds=deadline_monotonic - time.monotonic(),
                min_start_batch_seconds=min_start_batch_seconds,
            )
            if (advisor_rotation_this_wave or evolved_rotation_priority) and wave < waves:
                decision = "rotate"
            elif exact_parent_retest_pending:
                decision = "rotate"
                print(
                    "FIELD_PROVIDER_BRAIN_EXACT_PARENT_RETEST_ROTATION "
                    f"wave={wave} providers={','.join(sorted(exact_parent_retest_pending))} "
                    "reason=previous_player_frontier_not_replayed "
                    "caller_wave_cap=true byte_verified=true publication=false",
                    flush=True,
                )
            elif stalled_frontier:
                # Updating negative-memory counters is not evidence of a new
                # causal frontier. Let independent Learning invent a new Lego.
                decision = "stalled"
                print(
                    "FIELD_PROVIDER_BRAIN_CAUSAL_FRONTIER_STALLED "
                    f"wave={wave} remaining={len(remaining)} "
                    "exploration_progress=0 advisor_rotation=false "
                    "action=independent_learning",
                    flush=True,
                )
            else:
                decision = experiment_rotation_decision(
                    accepted_count=len(durable_accepted_this_wave),
                    remaining_count=len(remaining),
                    wave=wave,
                    max_waves=waves,
                    memory_advanced=experiment_memory_advanced,
                    unvisited_provider_count=len(unvisited_remaining),
                )
            if decision == "rotate":
                if unvisited_remaining and not experiment_memory_advanced:
                    print(
                        "FIELD_PROVIDER_BRAIN_UNVISITED_SIBLING_ROTATION "
                        f"wave={wave} count={len(unvisited_remaining)} "
                        f"providers={','.join(sorted(unvisited_remaining))} "
                        "reason=unvisited_family_frontier_not_representative_failure",
                        flush=True,
                    )
                # A rejected experiment is still useful evidence. Rotate to the
                # next bounded hypothesis immediately instead of aborting Repair.
                no_progress_reason = "rotating_rejected_experiment"
                if materialize_targets_this_wave:
                    materialize(materialize_targets_this_wave)
                continue
            if decision in {"exhausted", "stalled"}:
                # A stalled generation is LEARN debt, not successful convergence.
                # Without this handoff, an LLM-advised provider can return zero
                # accepted candidates and zero deferred providers forever, even
                # though current HTTP/detail evidence remains actionable.
                # Keep transport/harness differentials out of mutation Learning.
                visited_remaining = [
                    provider for provider in remaining
                    if provider in processed_providers
                ]
                learning_handoff = stalled_experiment_learning_handoff(
                    visited_remaining, all_harness_differential
                )
                all_deferred.update(learning_handoff)
                if learning_handoff:
                    print(
                        "FIELD_PROVIDER_BRAIN_STALLED_LEARNING_HANDOFF "
                        f"reason={decision} providers={','.join(sorted(learning_handoff))}",
                        flush=True,
                    )
                no_progress_reason = (
                    "causal_frontier_stalled_after_repeated_waves"
                    if stalled_frontier
                    else "experiment_variants_exhausted"
                    if decision == "exhausted"
                    else "no_new_repair_experiment"
                )
                if materialize_targets_this_wave:
                    materialize(materialize_targets_this_wave)
                break

            # Accepted profile assignments and trusted skill memory are now in
            # provider-overrides.json. Materialize once per wave so the next wave
            # starts from the improved current bytes instead of replaying the same
            # parent candidate.
            materialize(materialize_targets_this_wave)

        # The strict wave cap is a bounded execution budget, not evidence that
        # unvisited siblings have failed. Expose incomplete coverage as
        # resumable debt even when there was enough wall-clock budget.
        unvisited_after_wave_cap = sorted(set(selected) - processed_providers)
        if unvisited_after_wave_cap and not time_budget_exhausted:
            print(
                "FIELD_PROVIDER_BRAIN_UNVISITED_WAVE_CAP "
                f"count={len(unvisited_after_wave_cap)} "
                f"providers={','.join(unvisited_after_wave_cap)} "
                "repair_count=0_unless_independently_validated",
                flush=True,
            )
            if no_progress_reason in {None, "experiment_variants_exhausted", "no_new_repair_experiment"}:
                no_progress_reason = "unvisited_provider_wave_cap"

        # An interrupted fourth wave must not discard the earlier executed
        # frontier nor silently Fast-requeue the same parents forever. The
        # source-run Brain evidence remains sandbox-only: hand off each
        # *processed* unresolved provider to Learning, while preserving
        # genuinely unvisited siblings in the Fast resume queue.
        remaining, budget_learning_handoff = budget_exhausted_learning_disposition(
            remaining, processed_providers, all_harness_differential,
            time_budget_exhausted=time_budget_exhausted,
        )
        if budget_learning_handoff:
            all_deferred.update(budget_learning_handoff)
            print(
                "FIELD_PROVIDER_BRAIN_BUDGET_LEARNING_HANDOFF "
                f"count={len(budget_learning_handoff)} "
                f"providers={','.join(sorted(budget_learning_handoff))} "
                f"unvisited={len(unvisited_after_wave_cap)} "
                "reason=budget_incomplete_executed_parent "
                "publication=false native_playback=false",
                flush=True,
            )

        payload = {
            "schemaVersion": 1,
            "executionModel": "family-batched-multi-wave-brain-repair",
            "providerSpecificRules": False,
            "sourceCensusRunId": status_payload().get("runId"),
            "sourceCensusSha": status_payload().get("triggerSha"),
            "selectionSource": "current-run-same-source-route-proof+repairQueue" if args.source_proof_report else "automation/provider-census-status.json:repairQueue",
            "sourceQualifiedProviders": sorted(source_qualified),
            "positiveProgramRecovery": {
                "reportCount": int(positive_recovery.get("reportCount") or 0),
                "recoveredRecordCount": int(positive_recovery.get("recoveredRecordCount") or 0),
                "durableRecordCount": int(positive_recovery.get("durableRecordCount") or 0),
                "durableProviders": list(positive_recovery.get("durableProviders") or []),
            },
            "experienceMemory": {
                "schemaVersion": experience.get("schemaVersion"),
                "sourceRunId": experience.get("sourceRunId"),
                "sourceSha": experience.get("sourceSha"),
                "providerCount": int(experience.get("providerCount") or 0),
                "operationalProviderCount": int(experience.get("operationalProviderCount") or 0),
                "strategyCount": len(experience.get("strategyPatterns") or {}),
            },
            "shardCount": shard_count,
            "shardIndex": shard_index,
            "healthConcurrency": health_concurrency_setting,
            "healthConcurrencyMode": "fixed" if health_concurrency_setting else "auto-per-batch",
            "batchSize": batch_size,
            "maxRoundsPerBatch": max_rounds_per_batch,
            "maxWaves": waves,
            "timeBudgetSeconds": time_budget_seconds,
            "elapsedSeconds": round(time.monotonic() - started_monotonic, 3),
            "timeBudgetExhausted": time_budget_exhausted,
            "budgetLearningHandoffProviders": sorted(budget_learning_handoff),
            "unvisitedProviders": sorted(set(selected) - processed_providers),
            "familyFrontierPendingProviders": sorted(
                family_frontier_deferred_seen & (set(selected) - processed_providers)
            ),
            "familyFrontierScheduling": {
                "enabled": True,
                "policy": "one-oracle-per-causal-family-until-transferable-trust-then-fanout",
                "trustedSkillAuthority": "validated-repair-learning-only",
                "siblingValidationBypassAllowed": False,
            },
            "resumeRecommended": bool(
                (set(selected) - processed_providers)
                or (
                    time_budget_exhausted
                    and remaining
                    and any(bool(row.get("experimentMemoryAdvanced")) for row in wave_reports)
                )
            ),
            "processedProviders": sorted(processed_providers),
            "processedProviderCount": len(processed_providers),
            "selectedProviderCount": len(selected),
            "selectedProviders": selected,
            "requestedWaves": requested_waves,
            "strictWaveCap": bool(args.strict_wave_cap),
            "advisorHypothesisWaveBudget": advisor_hypotheses,
            "advisorDynamicWaveCeiling": advisor_dynamic_wave_ceiling,
            "postAdvisorConvergenceWaveReserved": advisor_dynamic_wave_ceiling >= 7,
            "maxCodedPostExhaustionAttemptsPerProvider": 3,
            "effectiveWaves": waves,
            "initialStatuses": {
                provider: str((rows.get(provider) or {}).get("status") or "unknown")
                for provider in selected
            },
            "skippedEnvironmentProviders": skipped_environment,
            "acceptedRepairCount": len(all_accepted),
            "acceptedRepairs": all_accepted,
            "rawLabAcceptedCount": len(all_raw_lab_accepted),
            "rawLabAcceptedRepairs": all_raw_lab_accepted,
            "acceptedProgramCompiledProviders": sorted(all_compiled_programs),
            "acceptedProgramCompileFailures": dict(sorted(all_program_compile_failures.items())),
            "fixedInLabProviders": sorted(all_fixed),
            "proofValidationOnlyProviders": sorted(all_proof_validation_only),
            "nonExecutableLearningProviders": sorted(all_non_executable),
        "labOnlyWithoutCompiledRepairProviders": sorted(all_lab_only),
            "harnessDifferentialProviders": sorted(all_harness_differential),
            "harnessDifferentialProviderCount": len(all_harness_differential),
            "deferredLearningProviders": sorted(all_deferred - all_harness_differential),
            "learningHandoffProviders": sorted(all_deferred - all_harness_differential),
            "learningPreferredHandoffs": aggregate_learning_preferred_handoffs(wave_reports),
            "remainingProviders": remaining,
            "noProgressReason": no_progress_reason,
            "waves": wave_reports,
            "safety": {
                "learnedSkillRole": "hypothesis-ordering-only",
                "directSkillApplication": False,
                "acceptedMutationRequiresStrictImprovement": True,
                "identityGateRequired": True,
                "currentByteRetestRequired": True,
                "wafEnvironmentExcludedByDefault": True,
                "sameByteHarnessDifferentialBlocksProviderMutation": True,
                "harnessDifferentialExcludedFromLearningDebt": True,
                "experienceMemoryRole": "prior-only-no-acceptance-authority",
                "crossWaveExplorationCarryoverRole": "same-run-sandbox-only-retested-no-publication-authority",
            },
        }
        output_path = args.output if args.output.is_absolute() else ROOT / args.output
        write(output_path, payload)
        print(
            "FIELD_PROVIDER_BRAIN_REPAIR "
            f"selected={len(selected)} accepted={len(all_accepted)} "
            f"raw_lab_accepted={len(all_raw_lab_accepted)} "
            f"fixed_lab={len(all_fixed)} harness_differential={len(all_harness_differential)} "
            f"deferred_learning={len(all_deferred - all_harness_differential)} "
            f"proof_validation_only={len(all_proof_validation_only)} "
            f"non_executable={len(all_non_executable)} "
            f"remaining={len(remaining)} waves={len(wave_reports)} "
            f"time_budget_exhausted={str(time_budget_exhausted).lower()} "
            f"processed={len(processed_providers)}"
        )
        return 0
    finally:
        if clearance_file is not None:
            if previous_clearance_file is None:
                os.environ.pop("NUVIO_CLOUDFLARE_CLEARANCE_FILE", None)
            else:
                os.environ["NUVIO_CLOUDFLARE_CLEARANCE_FILE"] = previous_clearance_file
            try:
                clearance_file.unlink(missing_ok=True)
            except OSError:
                pass
        if not args.keep_work:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    raise SystemExit(main())
