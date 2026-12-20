#!/usr/bin/env python3
from __future__ import annotations

import copy
import hashlib
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from brain_source_frontier import frontier_for as _live_source_frontier_for
from brain_negative_memory_retention import select_bounded_negative_memory
from brain_observation_memory import merge_observation_fields, observation_timestamp
from brain_llm_experiment import validated_public_or_empty
from brain_network_memory import (
    _strict_integer_telemetry,
    sanitize_network_execution_delta,
    sanitize_network_execution_summary,
)
from repair_promotion_state import durable_accepted_event, provisional_accepted_event
from brain_positive_program_memory import learned_skills as positive_program_learned_skills
from brain_layers.declarative_gap_strategy import synthesize_rows as synthesize_meta_gap_rows
from import_external_brain_llm_guidance import source_drift as _guidance_source_drift
PLAN_SCRIPT = ROOT / "engine_v2" / "scripts" / "plan-repairs.mjs"
POLICY_PATH = ROOT / "engine_v2" / "config" / "brain-policy.json"
OVERRIDES_PATH = ROOT / "provider-overrides.json"
CENSUS_STATUS_PATH = ROOT / "automation" / "provider-census-status.json"
CENSUS_SHARDED_PATH = ROOT / "automation" / "provider-census-sharded-latest.json"
CURRENT_STRUCTURE_PATH = ROOT / "automation" / "provider-current-structure-evidence.json"
REPAIR_MEMORY_PATH = ROOT / "automation" / "brain-repair-memory.json"
EXPERIENCE_PATH = ROOT / "automation" / "brain-repair-experience.json"
LOCAL_FORCE_RESULTS_DIR = ROOT / "automation" / "local-force-results"
LEARNING_MEMORY_PATH = Path(os.environ.get("NIAKVIO_BRAIN_LEARNING_MEMORY", "")).resolve() if os.environ.get("NIAKVIO_BRAIN_LEARNING_MEMORY") else None
LLM_GUIDANCE_PATH = Path(os.environ.get("NIAKVIO_BRAIN_LLM_GUIDANCE", "")).resolve() if os.environ.get("NIAKVIO_BRAIN_LLM_GUIDANCE") else None

LLM_ADVISOR_PROFILES = {
    "provider_origin_failover_v1",
    "proven_route_terminal_traversal_v1",
    "chain_terminal_extractor_v1",
    "retained_candidate_replay_v1",
    "player_media_extractor_v1",
    "search_contract_inference_v1",
    "identity_alias_search_traversal_v1",
    "adaptive_runtime_recovery",
}

PLANS: dict[str, dict[str, Any]] = {}
RUNTIME_STATE: dict[str, dict[str, Any]] = {}

# Explicit Deep FORCE intent is bound from the already validated process CLI.
# An ambient environment variable alone proved insufficient in the retained
# 42495157046 replay: Deep received v50, the persisted plan omitted it.
_EXPLICIT_DEEP_FORCE_PROFILE = ""


def bind_explicit_deep_force_profile(profile: str) -> None:
    """Bind one caller-validated strategy within this Deep process only."""
    global _EXPLICIT_DEEP_FORCE_PROFILE
    candidate = str(profile or "").strip().casefold()
    if candidate and not re.fullmatch(r"[a-z][a-z0-9_]*_v[0-9]+", candidate):
        raise ValueError("Invalid explicit Deep FORCE profile")
    if candidate and not _exploration_chain_enabled():
        raise ValueError("Explicit Deep FORCE requires production exploration")
    inherited = str(os.environ.get("NUVIO_BRAIN_FORCE_PREFERRED_PROFILE") or "").strip().casefold()
    if candidate and inherited and inherited != candidate:
        raise ValueError("Conflicting ambient and explicit Deep FORCE profiles")
    _EXPLICIT_DEEP_FORCE_PROFILE = candidate


def _force_preferred_strategy(mode: str) -> str:
    """Never silently lose a bound FORCE intent through an ambient env change."""
    explicit = _EXPLICIT_DEEP_FORCE_PROFILE
    if explicit and (str(mode).casefold() == "learning" or not _exploration_chain_enabled()):
        raise RuntimeError("Explicit Deep FORCE scope changed before planner execution")
    ambient = str(os.environ.get("NUVIO_BRAIN_FORCE_PREFERRED_PROFILE") or "").strip().casefold()
    if explicit and ambient and ambient != explicit:
        raise RuntimeError("Deep FORCE preferred profile changed after CLI binding")
    return (explicit or ambient) if _exploration_chain_enabled() else ""


POST_EXHAUSTION_STRATEGY_PROFILES = {
    "provider_positive_program_replay_v1",
    "transport_request_differential_v1",
    "transport_request_differential_v2",
    "route_transition_graph_v1",
    "route_transition_graph_v2",
    "route_transition_graph_v3",
    "route_transition_graph_v4",
    "route_transition_graph_v5",
    "route_transition_graph_v6",
    "route_transition_graph_v7",
    "route_transition_graph_v8",
    "route_transition_graph_v9",
    "route_transition_graph_v10",
    "route_transition_graph_v11",
    "route_transition_graph_v12",
    "route_transition_graph_v13",
    "route_transition_graph_v14",
    "route_transition_graph_v15",
    "route_transition_graph_v16",
    "route_transition_graph_v17",
    "route_transition_graph_v18",
    "route_transition_graph_v19",
    "route_transition_graph_v20",
    "route_transition_graph_v21",
    "route_transition_graph_v22",
    "route_transition_graph_v23",
    "route_transition_graph_v24",
    "route_transition_graph_v25",
    "route_transition_graph_v26",
    "route_transition_graph_v27",
    "route_transition_graph_v28",
    "route_transition_graph_v29",
    "route_transition_graph_v30",
    "route_transition_graph_v31",
    "route_transition_graph_v32",
    "route_transition_graph_v33",
    "route_transition_graph_v34",
    "route_transition_graph_v35",
    "route_transition_graph_v36",
    "route_transition_graph_v37",
    "route_transition_graph_v38",
    "route_transition_graph_v39",
    "route_transition_graph_v40",
    "route_transition_graph_v41",
    "route_transition_graph_v42",
    "route_transition_graph_v43",
    "route_transition_graph_v44",
    "route_transition_graph_v45",
    "route_transition_graph_v46",
    "route_transition_graph_v47",
    "route_transition_graph_v48",
    "route_transition_graph_v49",
    "route_transition_graph_v50",
    "route_transition_graph_v51",
    "route_transition_graph_v52",
    "route_peer_transition_replay_v1",
    "terminal_transition_graph_v1",
    "terminal_transition_graph_v2",
    "terminal_transition_graph_v3",
    "terminal_transition_graph_v4",
    "terminal_transition_graph_v5",
    "terminal_transition_graph_v6",
    "terminal_transition_graph_v7",
    "terminal_transition_graph_v8",
    "terminal_transition_graph_v9",
    "terminal_transition_graph_v10",
    "terminal_transition_graph_v11",
    "terminal_transition_graph_v12",
    "terminal_transition_graph_v13",
    "terminal_transition_graph_v14",
    "terminal_request_program_inference_v1",
    "candidate_divergence_trace_v1",
    "candidate_request_program_replay_v1",
    "player_protocol_family_replay_v1",
    "media_response_shape_inference_v1",
    "search_contract_inference_v1",
    "search_response_route_binding_v1",
    "identity_alias_search_traversal_v1",
    "runtime_response_salvage_v1",
    "catalogue_inline_token_resolver_v2",
    "document_request_contract_mining_v1",
    "document_request_contract_mining_v2",
    "external_player_script_request_bootstrap_v1",
    "player_response_continuation_v1",
    "player_script_request_bootstrap_v1",
    "document_request_contract_mining_v6",
    "document_request_contract_mining_v5",
    "document_request_contract_mining_v4",
    "document_request_contract_mining_v3",
    "provider_session_bootstrap_replay_v1",
}

# A generated child can execute without actually exercising the causal
# capability it was meant to test. Keep that distinction in the single Brain
# strategy registry instead of teaching every consumer its own exceptions.
STRATEGY_EXECUTION_PROOF = {
    "catalogue_inline_token_resolver_v2": "provider_request",
    "document_request_contract_mining_v1": "provider_request_delta",
    "document_request_contract_mining_v2": "player_document_request_delta",
    "provider_session_bootstrap_replay_v1": "provider_request_delta",
    "external_player_script_request_bootstrap_v1": "external_script_bootstrap_request",
    "player_response_continuation_v1": "player_continuation_activity",
}
if not set(STRATEGY_EXECUTION_PROOF).issubset(POST_EXHAUSTION_STRATEGY_PROFILES):
    raise RuntimeError("strategy execution-proof registry escaped installed Brain profiles")


def _causal_signal_count(value: object) -> bool | None:
    """Activity must be a validated exact integer, never bool/float fraction."""
    if value is None:
        return None
    number = _strict_integer_telemetry(value)
    return number > 0 if number is not None else None


def strategy_causal_exercise_observed(
    profile: object,
    network_summary: object,
    network_delta: object = None,
    *,
    failure_class: object = "",
) -> bool | None:
    """Return whether the selected Bloc's causal capability was exercised.

    True means the strategy reached the evidence boundary required by its
    registry contract. False means executable bytes ran but the intended
    mechanism never reached that boundary. None is legacy/unknown evidence and
    remains fail-closed when consumed as historical memory.
    """
    name = str(profile or "").strip().casefold()
    proof = STRATEGY_EXECUTION_PROOF.get(name)
    # V1 is also a broad discovery strategy for search/chain gaps. Only its
    # media-extraction hypothesis claims to inspect a reached player document.
    # A search/episode request cannot exhaust that player-only capability.
    if (name == "document_request_contract_mining_v1"
            and str(failure_class or "").strip().casefold() == "media_extraction_gap"):
        proof = "player_document_request_delta"
    if not proof:
        return True
    if proof == "provider_request":
        if not isinstance(network_summary, dict) or "providerRequestCount" not in network_summary:
            return None
        return _causal_signal_count(network_summary["providerRequestCount"])
    if proof == "provider_request_delta":
        if not isinstance(network_delta, dict) or "providerRequestDelta" not in network_delta:
            return None
        return _causal_signal_count(network_delta["providerRequestDelta"])
    if proof == "player_document_request_delta":
        # A document miner intended to extract player-owned requests has not
        # exercised that capability merely by fetching more search/episode
        # pages. This was the real Primewire Learning false-negative debit:
        # requests rose while the earlier Fast player frontier was absent.
        if not isinstance(network_delta, dict) or "providerRequestDelta" not in network_delta:
            return None
        activity = _causal_signal_count(network_delta["providerRequestDelta"])
        if activity is not True:
            return activity
        if not isinstance(network_summary, dict):
            return None
        stage = network_summary.get("deepestStage")
        if not isinstance(stage, str):
            return None
        if stage not in {"player", "media"}:
            return False if stage in {"none", "search", "content_lookup", "detail", "episode"} else None
        if "successfulPlayerResponseCount" not in network_summary:
            return None
        return _causal_signal_count(network_summary["successfulPlayerResponseCount"])
    if proof == "external_script_bootstrap_request":
        if not isinstance(network_summary, dict) or "externalScriptBootstrapRequestCount" not in network_summary:
            return None
        return _causal_signal_count(network_summary["externalScriptBootstrapRequestCount"])
    if proof == "player_continuation_activity":
        if not isinstance(network_summary, dict):
            return None
        if (
            "playerContinuationRequestCount" not in network_summary
            and "playerContinuationExternalRowExecutedCount" not in network_summary
        ):
            return None
        values = [
            _causal_signal_count(network_summary[key])
            for key in (
                "playerContinuationRequestCount",
                "playerContinuationExternalRowExecutedCount",
            )
            if key in network_summary
        ]
        if True in values:
            return True
        return None if None in values else False
    raise RuntimeError(f"unsupported strategy execution proof: {proof}")


def repair_negative_memory_causal_qualified(mem: dict[str, Any]) -> bool:
    """Never debit a generated-and-executed child whose mechanism was not used.

    The exact child may have performed hundreds of requests while never
    emitting the selected strategy's role-specific request. That is a genuine
    execution with an inconclusive causal test, not a failed extraction method.
    Preserve any earlier failure count, but never increment it or penalize a
    learned skill for this unexercised observation. An unknown legacy verdict
    does not acquire invented execution proof.
    """
    if mem.get("causalExerciseObserved") is not False:
        return True
    mem["lastOutcome"] = "executed_inconclusive"
    mem["lastReason"] = "causal_capability_not_exercised"
    mem["consecutiveFailures"] = 0
    return False


def strategy_successor_handoff_authorized(
    profile: object,
    network_summary: object,
    network_delta: object = None,
    *,
    failure_class: object = "",
) -> bool | None:
    """Return whether an exercised Bloc may authorize its next causal handoff.

    Bloc exercise and successor authority are intentionally different.  The
    continuation strategy is exercised once its bounded external rows execute,
    but its document/request successor remains locked until the continuation
    itself emits a role-attributed request.
    """
    exercised = strategy_causal_exercise_observed(
        profile, network_summary, network_delta, failure_class=failure_class,
    )
    if exercised is not True:
        return exercised
    name = str(profile or "").strip().casefold()
    if name == "player_response_continuation_v1":
        if not isinstance(network_summary, dict) or "playerContinuationRequestCount" not in network_summary:
            return None
        try:
            return int(network_summary.get("playerContinuationRequestCount") or 0) > 0
        except (TypeError, ValueError):
            return None
    return True


def _load_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def _strict_json_value(value: Any) -> Any:
    """Normalize Python-only JSON values before crossing the Node planner boundary.

    Python deliberately accepts/emits NaN and infinities by default while
    JavaScript JSON.parse rejects them. Runtime/network evidence can also carry
    malformed Unicode from remote pages. The planner transport is therefore
    ASCII-escaped JSON, so one upstream value can never corrupt the batch.
    """
    if isinstance(value, float):
        return value if math.isfinite(value) else None
    if isinstance(value, dict):
        return {str(key): _strict_json_value(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_strict_json_value(item) for item in value]
    if isinstance(value, tuple):
        return [_strict_json_value(item) for item in value]
    return value


def _strict_json_dumps(value: Any, *, indent: int | None = None) -> str:
    return json.dumps(
        _strict_json_value(value),
        ensure_ascii=True,
        allow_nan=False,
        indent=indent,
    )


def _write_json(path: Path, value: Any) -> None:
    path.write_text(_strict_json_dumps(value, indent=2) + "\n", encoding="utf-8")


def _clip_text(value: Any, limit: int = 600) -> str:
    text = str(value or "")
    return text[:limit]


def _current_structure_evidence(
    provider_id: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Return bounded observation-only current structure for canonical Repair."""
    if payload is None:
        payload = _load_json(CURRENT_STRUCTURE_PATH, {})
    if not isinstance(payload, dict):
        return {}
    if (
        payload.get("role") != "provider-current-structure-evidence"
        or payload.get("proofAuthority") is not False
        or payload.get("executionAuthority") is not False
    ):
        return {}

    providers = payload.get("providers") if isinstance(payload.get("providers"), dict) else {}
    wanted = str(provider_id or "").strip().casefold().replace("_", "-")
    raw = next(
        (
            value
            for key, value in providers.items()
            if str(key or "").strip().casefold().replace("_", "-") == wanted
            and isinstance(value, dict)
        ),
        {},
    )
    if not raw:
        return {}

    host = str(raw.get("originHost") or "").strip().casefold()[:160]
    if host and not re.fullmatch(r"[a-z0-9.-]+", host):
        host = ""

    routes: list[dict[str, str]] = []
    for row in (raw.get("routes") or [])[:12]:
        if not isinstance(row, dict):
            continue
        path = str(row.get("path") or "").strip()
        if not path.startswith("/") or len(path) > 260:
            continue
        method = str(row.get("method") or "").strip().upper()
        if method not in {"GET", "POST", "UNKNOWN", ""}:
            method = "UNKNOWN"
        role = _clip_text(row.get("role"), 80)
        item: dict[str, str] = {"path": path, "method": method or "UNKNOWN"}
        if role:
            item["role"] = role
        routes.append(item)

    request_keys = [
        str(value)[:48]
        for value in (raw.get("requestKeys") or [])[:24]
        if re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,47}", str(value or ""))
    ]

    fanout_raw = raw.get("fanout") if isinstance(raw.get("fanout"), dict) else {}
    try:
        group_count = max(0, min(int(fanout_raw.get("groupCount") or 0), 32))
        indexed_count = max(0, min(int(fanout_raw.get("indexedVariantCount") or 0), 512))
    except (TypeError, ValueError):
        group_count = indexed_count = 0
    group_counts: list[int] = []
    for value in (fanout_raw.get("groupVariantCounts") or [])[:16]:
        try:
            count = max(0, min(int(value or 0), 128))
        except (TypeError, ValueError):
            continue
        if count:
            group_counts.append(count)
    labels = [
        str(value)[:24].upper()
        for value in (fanout_raw.get("languageLabels") or [])[:16]
        if re.fullmatch(r"[A-Za-z0-9_-]{1,24}", str(value or ""))
    ]

    return {
        "role": "current-provider-structure-observation",
        "proofAuthority": False,
        "executionAuthority": False,
        "sourceKind": _clip_text(raw.get("sourceKind"), 80),
        "observedAt": _clip_text(raw.get("observedAt"), 32),
        **({"originHost": host} if host else {}),
        "routes": routes,
        "requestKeys": request_keys,
        "fanout": {
            "groupCount": group_count,
            "groupVariantCounts": group_counts,
            "indexedVariantCount": indexed_count,
            "languageLabels": labels,
        },
    }


def _dynamic_variant_coverage_prior(provider_id: str) -> dict[str, Any]:
    payload = _load_json(CENSUS_SHARDED_PATH, {})
    wanted = str(provider_id or "").strip().casefold().replace("_", "-")
    if not wanted or not isinstance(payload, dict):
        return {}
    gap_states = {
        "announced-not-explored",
        "explored-not-resolved",
        "returned-subset",
        "quality-gap",
    }
    lanes: list[dict[str, Any]] = []
    for raw in payload.get("rows") or []:
        if not isinstance(raw, dict):
            continue
        provider = str(raw.get("provider_id") or "").strip().casefold().replace("_", "-")
        if provider != wanted:
            continue
        announced = max(0, int(raw.get("announced_variant_candidates") or 0))
        returned = max(0, int(raw.get("streams_returned") or raw.get("raw") or 0))
        explored = max(0, int(raw.get("explored_player_requests") or 0))
        state = str(raw.get("variant_fanout_state") or "").strip().casefold()
        if announced < 2 or not (state in gap_states or returned < announced):
            continue
        lanes.append({
            "lane": _clip_text(raw.get("semantic_type"), 40).casefold(),
            "state": _clip_text(state or "observed-gap", 80),
            "announcedVariantCandidates": announced,
            "announcedPlayerCandidates": max(0, int(raw.get("announced_player_candidates") or 0)),
            "exploredPlayerRequests": explored,
            "streamsReturned": returned,
            "announcedQualityHeights": [
                int(value)
                for value in (raw.get("announced_quality_heights") or [])[:12]
                if str(value or "").isdigit() and int(value) > 0
            ],
        })
        if len(lanes) >= 8:
            break
    if not lanes:
        return {}
    return {
        "failureClass": "variant_coverage_gap",
        "repairTargetAuthority": True,
        "proofAuthority": False,
        "source": "provider-census-sharded-latest",
        "sourceRunId": _clip_text(payload.get("run_id") or payload.get("runId"), 80),
        "maxAnnouncedVariantCandidates": max(
            int(row.get("announcedVariantCandidates") or 0) for row in lanes
        ),
        "maxReturnedStreams": max(int(row.get("streamsReturned") or 0) for row in lanes),
        "lanes": lanes,
    }


def _census_prior(provider_id: str) -> dict[str, Any]:
    status = _load_json(CENSUS_STATUS_PATH, {})
    wanted = str(provider_id or "").strip().casefold()
    if not wanted or not isinstance(status, dict):
        return {}
    for row in status.get("providers") or []:
        if not isinstance(row, dict):
            continue
        if str(row.get("provider") or "").strip().casefold() != wanted:
            continue
        dynamic_variant = _dynamic_variant_coverage_prior(provider_id)
        current_structure = _current_structure_evidence(provider_id)
        network_differential_class = _clip_text(row.get("networkDifferentialClass"), 80)
        transport_causality_disproved = network_differential_class in {
            "github-native-route-reachable",
            "residential-native-route-reachable",
        }
        return {
            "status": _clip_text(row.get("status"), 80),
            "dominantIssue": _clip_text(row.get("dominantIssue"), 240),
            "evidenceDepth": [_clip_text(value, 120) for value in (row.get("evidenceDepth") or [])[:8]],
            "latestLaneVerdicts": [_clip_text(value, 180) for value in (row.get("latestLaneVerdicts") or [])[:8]],
            "routeProof": [_clip_text(value, 180) for value in (row.get("routeProof") or [])[:8]],
            "candidateProof": [_clip_text(value, 180) for value in (row.get("candidateProof") or [])[:8]],
            "currentVerifiedLanes": [_clip_text(value, 48) for value in (row.get("currentVerifiedLanes") or [])[:8]],
            "networkDifferentialClass": network_differential_class,
            # This is causal routing evidence only. It means a current, exact-byte
            # direct/OkHttp profile reached provider content after the transport
            # merge stamped the census row. It does NOT prove playback, identity,
            # native Android TLS, provider correctness, or publication safety.
            "transportCausalityDisproved": transport_causality_disproved,
            "repairEligible": row.get("repairEligible") is True,
            "knowledgeRole": "monotonic-diagnostic-prior-only",
            **({"dynamicVariantCoverage": dynamic_variant} if dynamic_variant else {}),
            **({"currentStructureEvidence": current_structure} if current_structure else {}),
        }
    return {}


def _candidate_parent_identity(candidate: dict[str, Any]) -> tuple[str, str]:
    # An exact, nonpublishable Deep child can be rematerialized as the
    # sandbox's NEXT baseline. Its SHA is not the published provider SHA.
    # Previous code preferred learning_parent_published_sha256 and inherited
    # published-exact-current-bytes, falsely attributing the next strategy to
    # production even when it ran on the staged experimental child.
    if "brain_cross_wave_exploration_parent" in candidate:
        marker = candidate.get("brain_cross_wave_exploration_parent")
        prior = candidate.get("brain_exploration_parent")
        child = str(candidate.get("sha256") or "").strip().casefold()
        if (
            isinstance(marker, dict)
            and marker.get("sandboxOnly") is True
            and marker.get("publicationAuthority") is False
            and marker.get("requiresBaselineRetest") is True
            and type(marker.get("sourceWave")) is int
            and type(marker.get("targetWave")) is int
            and 1 <= marker["sourceWave"] < marker["targetWave"] <= 1000
            and isinstance(prior, dict)
            and prior.get("productionAccepted") is False
            and candidate.get("provider_base_change_authorized") is not True
            and re.fullmatch(r"[0-9a-f]{64}", child)
        ):
            return child, "sandbox-cross-wave-nonpublishable"
        # Malformed cross-wave evidence must not fall through to a stale
        # published-parent identity. No experiment/publication permission.
        return "", "sandbox-cross-wave-invalid"
    sha = str(
        candidate.get("learning_parent_published_sha256")
        or candidate.get("sha256")
        or ""
    ).strip().casefold()
    if not re.fullmatch(r"[0-9a-f]{64}", sha):
        sha = ""
    authority = str(candidate.get("learning_parent_authority") or "").strip().casefold()
    if not authority and candidate.get("published_exact_bytes") is True:
        authority = "published-exact-current-bytes"
    return sha, authority[:80]



def _provider_experience_prior(
    provider_id: str,
    payload: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Expose sanitized provider-experience shape to the planner.

    This is diagnostic prior only: no origin, route, headers, body, token or
    other raw request material crosses the planner boundary. The adaptive
    runtime still owns executable recipes and strict current-byte validation.
    """
    if payload is None:
        payload = _load_json(EXPERIENCE_PATH, {})
    if not isinstance(payload, dict):
        return {}
    providers = payload.get("providers") if isinstance(payload.get("providers"), dict) else {}
    wanted = str(provider_id or "").strip().casefold().replace("_", "-")
    raw = next(
        (
            value
            for key, value in providers.items()
            if str(key or "").strip().casefold().replace("_", "-") == wanted
            and isinstance(value, dict)
        ),
        {},
    )
    if not raw:
        return {}

    safe_roles = {"search", "detail", "episode", "player", "source", "api", "media", "other"}
    safe_responses = {"json", "html", "javascript", "text", "media", "binary"}
    roles: set[str] = set()
    responses: set[str] = set()
    structured_search = False
    terminal_recipe = False
    for recipe in (raw.get("requestRecipes") or [])[:32]:
        if not isinstance(recipe, dict) or recipe.get("executable") is not True:
            continue
        role = str(recipe.get("role") or "").strip().casefold()
        response = str(recipe.get("response") or "").strip().casefold()
        if role in safe_roles:
            roles.add(role)
        if response in safe_responses:
            responses.add(response)
        if role == "search" and response == "json":
            structured_search = True
        if recipe.get("streamProof") is True or role in {"detail", "episode", "player", "source", "api", "media"}:
            terminal_recipe = True

    return {
        "role": "provider-repair-experience-prior",
        "proofAuthority": False,
        "executionAuthority": False,
        "structuredSearchRecipePresent": structured_search,
        "terminalRecipePresent": terminal_recipe,
        "providerValuePlanPresent": raw.get("hasProviderValuePlan") is True,
        "apiRecipePresent": raw.get("hasApiRecipe") is True,
        "searchRequestPlanPresent": raw.get("hasSearchRequestPlan") is True,
        "requestRecipeRoles": sorted(roles)[:8],
        "requestRecipeResponses": sorted(responses)[:8],
    }


def _planner_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    metadata = candidate.get("metadata") if isinstance(candidate.get("metadata"), dict) else {}
    supported = metadata.get("supportedTypes")
    if isinstance(supported, list):
        supported_types = [_clip_text(item, 64) for item in supported if str(item or "")][:8]
    elif supported:
        supported_types = [_clip_text(supported, 64)]
    else:
        supported_types = []

    raw_model = candidate.get("clean_provider_model") if isinstance(candidate.get("clean_provider_model"), dict) else {}
    model = {
        "strategy": _clip_text(raw_model.get("strategy"), 80),
        "knownSite": _clip_text(raw_model.get("knownSite"), 240),
        "officialSite": _clip_text(raw_model.get("officialSite"), 240),
        "officialHub": _clip_text(raw_model.get("officialHub"), 240),
        "officialApi": _clip_text(raw_model.get("officialApi"), 240),
        "fixedApi": _clip_text(raw_model.get("fixedApi"), 240),
        "origins": [_clip_text(value, 240) for value in (raw_model.get("origins") or [])[:24]],
        "routes": [_clip_text(value, 240) for value in (raw_model.get("routes") or [])[:32]],
        "observedUrls": [_clip_text(value, 320) for value in (raw_model.get("observedUrls") or [])[:32]],
        "knowledgeRole": "structured-observation-only",
        "legacyCodeExecuted": False,
    }
    parent_sha, parent_authority = _candidate_parent_identity(candidate)
    cross = candidate.get("brain_cross_wave_exploration_parent")
    source_followup = (
        cross.get("causalSuccessor")
        if parent_authority == "sandbox-cross-wave-nonpublishable"
        and isinstance(cross, dict) and isinstance(cross.get("causalSuccessor"), dict)
        else {}
    )
    verified_followup = {}
    if (
        source_followup.get("profile") == "external_player_script_request_bootstrap_v1"
        and source_followup.get("failureClass") == "media_extraction_gap"
        and source_followup.get("sourceChildSha256") == parent_sha
        and source_followup.get("deepestStage") == "player"
        and source_followup.get("identitySafe") is True
        and source_followup.get("proofAuthority") is False
        and source_followup.get("publicationAuthority") is False
        and re.fullmatch(r"[a-z][a-z0-9_]{0,95}",
                         str(source_followup.get("sourceProfile") or ""))
        and type(source_followup.get("sourceRound")) is int
        and 0 < source_followup["sourceRound"] <= 100
        and all(type(source_followup.get(field)) is int
                and 0 < source_followup[field] <= 100000
                for field in ("successfulPlayerResponseCount", "playerScriptResourceCount",
                              "playerScriptResourceDelta"))
        and source_followup["playerScriptResourceDelta"] <= source_followup["playerScriptResourceCount"]
        and type(source_followup.get("externalScriptBootstrapRequestCount")) is int
        and source_followup["externalScriptBootstrapRequestCount"] == 0
    ):
        verified_followup = {key: source_followup[key] for key in (
            "profile", "failureClass", "sourceProfile", "sourceChildSha256",
            "sourceRound", "deepestStage", "identitySafe",
            "successfulPlayerResponseCount", "playerScriptResourceCount",
            "playerScriptResourceDelta", "externalScriptBootstrapRequestCount",
            "proofAuthority", "publicationAuthority",
        )}
    provider_id = str(candidate.get("canonical_id") or candidate.get("upstream_id") or "")
    experience_prior = _provider_experience_prior(provider_id)
    return {
        "canonical_id": _clip_text(candidate.get("canonical_id"), 160),
        "upstream_id": _clip_text(candidate.get("upstream_id"), 160),
        "parentArtifactSha256": parent_sha,
        "parentAuthority": parent_authority,
        **({"crossWaveCausalSuccessor": verified_followup} if verified_followup else {}),
        "metadata": {"supportedTypes": supported_types},
        **({"experiencePrior": experience_prior} if experience_prior else {}),
        "provider_base_reconstruction_required": candidate.get("provider_base_reconstruction_required") is True,
        "clean_reconstruction_mode": candidate.get("clean_reconstruction_mode") is True,
        "candidate_code_origin": _clip_text(candidate.get("candidate_code_origin"), 120),
        "clean_provider_model": model,
        "censusPrior": _census_prior(str(candidate.get("canonical_id") or candidate.get("upstream_id") or "")),
        "upstream_code_role": "knowledge-only",
        "upstream_code_executed": False,
    }



def _sanitized_response_shape(raw: object) -> dict[str, Any]:
    """Pass only structure, never upstream response values or playback addresses.

    The provider worker already parses response_structure from consumed bytes.
    Dropping it here made HTML-player, episode JSON and generic search look
    identical to the Brain even when the real source response was observed.
    This is a strategy prior, not proof of correct media or safe publication.
    """
    if not isinstance(raw, dict):
        return {}
    kind = str(raw.get("kind") or "").strip().casefold()
    if kind not in {"html", "json", "text", "binary"}:
        return {}
    if kind != "html" and kind != "json":
        return {"kind": kind}
    if kind == "json":
        roles: set[str] = set()
        for field in (raw.get("fields") or [])[:48]:
            if not isinstance(field, dict):
                continue
            path = str(field.get("path") or "").strip().casefold()
            ftype = str(field.get("type") or "").strip().casefold()
            if ftype not in {"array", "object", "string", "number", "boolean", "null"}:
                continue
            parts = re.sub(r"\[\]", "", path).split(".")
            for part in parts:
                role = {
                    "results": "catalogue", "items": "catalogue", "shows": "catalogue",
                    "episodes": "episode", "seasons": "season",
                    "sources": "source", "servers": "source",
                    "streams": "media", "playlist": "media", "video": "media",
                    "file": "media", "url": "address_field",
                }.get(part)
                if role:
                    roles.add(role)
        return {"kind": "json", "roles": sorted(roles)}
    tags = sorted({
        str(row.get("tag") or "").casefold()
        for row in (raw.get("tags") or [])[:24] if isinstance(row, dict)
        and str(row.get("tag") or "").casefold() in {
            "iframe", "video", "source", "script", "a", "button", "select", "option"
        }
    })
    player_markup = raw.get("player_markup") if isinstance(raw.get("player_markup"), dict) else {}
    player_sources = 0
    encoded_players = 0
    for row in (player_markup.get("rows") or [])[:8]:
        if not isinstance(row, dict):
            continue
        tag = str(row.get("tag") or "").casefold()
        if tag not in {"iframe", "video", "source"}:
            continue
        kinds = row.get("value_kinds") if isinstance(row.get("value_kinds"), dict) else {}
        for attribute in ("src", "data-src", "data-url", "data-player", "data-iframe"):
            kind_name = str(kinds.get(attribute) or "").casefold()
            if kind_name in {"absolute_url", "relative_url", "encoded_url",
                             "inline_markup", "escaped_markup", "encoded_markup"}:
                player_sources += 1
                if kind_name in {"encoded_url", "encoded_markup", "escaped_markup"}:
                    encoded_players += 1
                break
    return {
        "kind": "html",
        "tags": tags,
        "hasPlayerSource": player_sources > 0,
        "hasEncodedPlayer": encoded_players > 0,
        "hasScriptResource": bool(raw.get("script_resources")),
    }


def _planner_result(result: dict[str, Any]) -> dict[str, Any]:
    evidence = result.get("evidence") if isinstance(result.get("evidence"), dict) else {}
    safe_evidence = {
        key: evidence.get(key)
        for key in (
            "streams_playable",
            "streams_returned",
            "identity_verified_streams",
            "identity_unverified_streams",
            "identity_contradiction_count",
            "duration_identity_mismatch_count",
        )
        if key in evidence
    }
    for category_key in ("required_fixture_categories", "healthy_fixture_categories"):
        raw_categories = evidence.get(category_key)
        if not isinstance(raw_categories, list):
            continue
        categories = sorted({
            clipped.casefold()
            for value in raw_categories[:24]
            if (clipped := _clip_text(value, 64))
        })
        safe_evidence[category_key] = categories[:12]
    safe_tests: list[dict[str, Any]] = []
    for raw_test in result.get("tests") or []:
        if not isinstance(raw_test, dict):
            continue
        details = raw_test.get("error_details") if isinstance(raw_test.get("error_details"), dict) else {}
        fixture = raw_test.get("fixture") if isinstance(raw_test.get("fixture"), dict) else {}
        observations = []
        for raw_observation in raw_test.get("network_observations") or []:
            if not isinstance(raw_observation, dict):
                continue
            hint_keys = []
            for hint in raw_observation.get("response_value_hints") or []:
                if not isinstance(hint, dict):
                    continue
                key = _clip_text(hint.get("key"), 64).casefold()
                if key and key not in hint_keys:
                    hint_keys.append(key)
                if len(hint_keys) >= 24:
                    break
            body_fields = [
                _clip_text(value, 64)
                for value in (raw_observation.get("proof_body_fields") or [])[:24]
                if _clip_text(value, 64)
            ]
            observations.append({
                "status": raw_observation.get("status"),
                "ok": raw_observation.get("ok") is True,
                "infrastructure": raw_observation.get("infrastructure") is True,
                "stage": _clip_text(raw_observation.get("stage"), 64).casefold(),
                "method": _clip_text(raw_observation.get("method"), 16).upper(),
                "path_pattern": _clip_text(raw_observation.get("path_pattern"), 360),
                "content_type": _clip_text(raw_observation.get("content_type"), 120).casefold(),
                "source_shape": _sanitized_response_shape(raw_observation.get("response_structure")),
                "source_challenge": (
                    str(raw_observation.get("response_challenge_kind") or "").casefold() in {"cloudflare", "generic"}
                    or str((raw_observation.get("http_observation") or {}).get("page_signal") or "").casefold()
                    in {"challenge_markup", "captcha_markup"}
                ),
                "proof_body_kind": _clip_text(raw_observation.get("proof_body_kind"), 24).casefold(),
                "proof_body_fields": body_fields,
                "response_hint_keys": hint_keys,
                "route_proof_trace": raw_observation.get("route_proof_trace") is True,
                "declared_player_candidate_count": int(raw_observation.get("declared_player_candidate_count") or 0),
                "declared_player_hosts": [
                    _clip_text(value, 160)
                    for value in (raw_observation.get("declared_player_hosts") or [])[:24]
                ],
                "declared_quality_heights": [
                    int(value)
                    for value in (raw_observation.get("declared_quality_heights") or [])[:12]
                    if str(value or "").isdigit()
                ],
            })
            if len(observations) >= 96:
                break
        safe_tests.append({
            "failure_class": _clip_text(raw_test.get("failure_class"), 160),
            "status": _clip_text(raw_test.get("status"), 160),
            "error_details": {
                "code": _clip_text(details.get("code"), 160),
                "message": _clip_text(details.get("message"), 600),
            },
            "network_observations": observations,
            "fixture": {
                "category": _clip_text(fixture.get("category"), 64),
                "mediaType": _clip_text(fixture.get("mediaType"), 64),
            },
            "streams_playable": raw_test.get("streams_playable"),
            "stream_count": raw_test.get("stream_count"),
            "streams_returned": raw_test.get("streams_returned"),
            "identity_verified_streams": raw_test.get("identity_verified_streams"),
            "identity_unverified_streams": raw_test.get("identity_unverified_streams"),
            "identity_match_count": raw_test.get("identity_match_count"),
            "identity_contradiction_count": raw_test.get("identity_contradiction_count"),
            "duration_identity_mismatch_count": raw_test.get("duration_identity_mismatch_count"),
            "announced_player_candidates": raw_test.get("announced_player_candidates"),
            "announced_variant_candidates": raw_test.get("announced_variant_candidates"),
            "announced_player_hosts": [_clip_text(value, 160) for value in (raw_test.get("announced_player_hosts") or [])[:24]],
            "announced_quality_heights": [
                int(value) for value in (raw_test.get("announced_quality_heights") or [])[:12]
                if str(value or "").isdigit()
            ],
            "explored_player_requests": raw_test.get("explored_player_requests"),
            "explored_player_hosts": [_clip_text(value, 160) for value in (raw_test.get("explored_player_hosts") or [])[:24]],
            "returned_stream_hosts": [_clip_text(value, 160) for value in (raw_test.get("returned_stream_hosts") or [])[:24]],
            "variant_fanout_state": _clip_text(raw_test.get("variant_fanout_state"), 80),
        })
        if len(safe_tests) >= 12:
            break
    return {
        "status": _clip_text(result.get("status"), 160),
        "evidence": safe_evidence,
        "tests": safe_tests,
    }


def _planner_result_with_source_frontier(result: dict[str, Any], candidate: dict[str, Any]) -> dict[str, Any]:
    """Append a redacted same-run HTTP prior, never a playback or identity verdict."""
    safe = _planner_result(result)
    provider = candidate.get("canonical_id") or candidate.get("upstream_id")
    frontier = _live_source_frontier_for(provider)
    if frontier:
        # This is a causal prior from the current run, not a byte-identity
        # attestation. The actual repair parent is always the staged current JS.
        safe["sourceProofFrontier"] = frontier
    return safe


def policy() -> dict[str, Any]:
    return _load_json(POLICY_PATH, {})


def _learning_memory_skills() -> dict[str, Any]:
    if LEARNING_MEMORY_PATH is None:
        return {}
    value = _load_json(LEARNING_MEMORY_PATH, {})
    if not isinstance(value, dict):
        return {}
    if value.get("publicationAllowed") is not False or value.get("productionWritesAllowed") is not False:
        return {}
    raw = value.get("learnedSkills")
    if not isinstance(raw, dict):
        return {}
    return {
        str(key): copy.deepcopy(skill)
        for key, skill in list(raw.items())[:400]
        if isinstance(skill, dict) and skill.get("validated") is True
    }


def learned_skills() -> dict[str, Any]:
    config = _load_json(OVERRIDES_PATH, {})
    runtime = config.get("runtime_repair") if isinstance(config.get("runtime_repair"), dict) else {}
    raw = runtime.get("learned_skills")
    merged = copy.deepcopy(raw) if isinstance(raw, dict) else {}
    # Persistent Learning memory is an input prior only. It has already been
    # sanitized by sanitize_brain_learning_memory.py and still passes the same
    # maturity/confidence/provider-diversity policy below before Repair can use it.
    for key, learned in _learning_memory_skills().items():
        current = merged.get(key)
        if not isinstance(current, dict):
            merged[key] = copy.deepcopy(learned)
            continue
        providers = sorted({
            str(value or "").strip().casefold()
            for value in [*(current.get("providers") or []), *(learned.get("providers") or [])]
            if str(value or "").strip()
        })
        current["providers"] = providers
        for field in ("signatures", "capabilityStrategies", "observedPipelineStages"):
            values = sorted({
                str(value or "").strip().casefold() if field != "signatures" else str(value or "").strip()
                for value in [*(current.get(field) or []), *(learned.get(field) or [])]
                if str(value or "").strip()
            })
            current[field] = values[:96 if field == "signatures" else 24]
        current["validated"] = current.get("validated") is True or learned.get("validated") is True
        current["successCount"] = max(int(current.get("successCount") or 0), int(learned.get("successCount") or 0))
        current["failureCount"] = max(int(current.get("failureCount") or 0), int(learned.get("failureCount") or 0))
        total = int(current["successCount"]) + int(current["failureCount"])
        current["confidence"] = round(int(current["successCount"]) / max(1, total), 4)
        maturity_policy = policy().get("skillMaturity") or {}
        trusted = (
            int(current["successCount"]) >= int(maturity_policy.get("trustedSuccesses") or 3)
            and len(providers) >= int(maturity_policy.get("trustedProviders") or 2)
            and float(current["confidence"]) >= float(maturity_policy.get("minimumConfidence") or 0.8)
        )
        current["maturity"] = (
            "trusted" if trusted
            else "candidate" if int(current["successCount"]) >= int(maturity_policy.get("candidateSuccesses") or 2)
            else "experimental"
        )
        current["autoApply"] = False
    # A globally rejected Repair publication must not erase a strictly validated
    # provider-local success. Positive-program memory is sanitized DATA/prior only;
    # it never grants publication authority or bypasses current-byte gates.
    for key, positive in positive_program_learned_skills().items():
        if not isinstance(positive, dict):
            continue
        current = merged.get(key)
        if not isinstance(current, dict):
            merged[key] = copy.deepcopy(positive)
            continue
        providers = sorted({
            str(value or "").strip().casefold()
            for value in [*(current.get("providers") or []), *(positive.get("providers") or [])]
            if str(value or "").strip()
        })
        signatures = sorted({
            str(value or "").strip()
            for value in [*(current.get("signatures") or []), *(positive.get("signatures") or [])]
            if str(value or "").strip()
        })
        current["providers"] = providers
        current["signatures"] = signatures
        current["validated"] = current.get("validated") is True or positive.get("validated") is True
        current["successCount"] = max(
            int(current.get("successCount") or 0),
            int(positive.get("successCount") or 0),
        )
        current["confidence"] = max(
            float(current.get("confidence") or 0.0),
            float(positive.get("confidence") or 0.0),
        )
        current["sameProviderPositiveProgram"] = (
            current.get("sameProviderPositiveProgram") is True
            or positive.get("sameProviderPositiveProgram") is True
        )
        current_fingerprints = (
            current.get("positiveProgramFingerprintsByProvider")
            if isinstance(current.get("positiveProgramFingerprintsByProvider"), dict)
            else {}
        )
        positive_fingerprints = (
            positive.get("positiveProgramFingerprintsByProvider")
            if isinstance(positive.get("positiveProgramFingerprintsByProvider"), dict)
            else {}
        )
        current["positiveProgramFingerprintsByProvider"] = {
            **{
                str(provider).casefold(): str(fingerprint).casefold()
                for provider, fingerprint in current_fingerprints.items()
                if str(provider).strip() and str(fingerprint).strip()
            },
            **{
                str(provider).casefold(): str(fingerprint).casefold()
                for provider, fingerprint in positive_fingerprints.items()
                if str(provider).strip() and str(fingerprint).strip()
            },
        }
        if positive.get("source"):
            current["positiveProgramSource"] = str(positive.get("source"))

    capabilities = config.get("provider_capabilities") if isinstance(config.get("provider_capabilities"), dict) else {}
    for skill in merged.values():
        if not isinstance(skill, dict) or skill.get("capabilityStrategies"):
            continue
        providers = [
            str(value or "").strip().casefold().replace("_", "-")
            for value in skill.get("providers") or []
            if str(value or "").strip()
        ]
        strategies = {
            str((capabilities.get(provider) or {}).get("strategy") or "").strip().casefold()
            for provider in providers
            if isinstance(capabilities.get(provider), dict)
        }
        strategies.discard("")
        if len(strategies) == 1:
            skill["capabilityStrategies"] = sorted(strategies)
    return merged


def planner_learned_skills(mode: str) -> dict[str, Any]:
    """Expose Learning memory safely: trusted transfer plus bounded family priors."""
    skills = learned_skills()
    if str(mode).casefold() == "learning":
        return skills
    cfg = policy()
    production = cfg.get("production") if isinstance(cfg.get("production"), dict) else {}
    maturity = cfg.get("skillMaturity") if isinstance(cfg.get("skillMaturity"), dict) else {}
    transfer = production.get("learnedSkillTransferPolicy") if isinstance(production.get("learnedSkillTransferPolicy"), dict) else {}
    required_maturity = str(transfer.get("maturity") or "trusted")
    min_confidence = float(transfer.get("minimumConfidence") or maturity.get("minimumConfidence") or 0.8)
    min_providers = max(1, int(transfer.get("minimumDistinctProviders") or maturity.get("trustedProviders") or 2))
    provisional_enabled = transfer.get("provisionalFamilyPriorEnabled") is True
    provisional_min_successes = max(1, int(transfer.get("provisionalMinimumSuccesses") or 1))
    provisional_max_failures = max(0, int(transfer.get("provisionalMaximumFailures") or 0))
    out: dict[str, Any] = {}
    for key, raw in skills.items():
        if not isinstance(raw, dict) or raw.get("validated") is not True:
            continue
        providers = {
            str(value or "").strip().casefold()
            for value in raw.get("providers") or []
            if str(value or "").strip()
        }
        strict_same_provider_positive = (
            raw.get("sameProviderPositiveProgram") is True
            and bool(providers)
            and isinstance(raw.get("positiveProgramFingerprintsByProvider"), dict)
        )
        if strict_same_provider_positive:
            out[str(key)] = raw
            continue
        if production.get("learnedSkillInputAllowed") is not True:
            continue
        trusted = (
            str(raw.get("maturity") or "experimental") == required_maturity
            and float(raw.get("confidence") or 0.0) >= min_confidence
            and len(providers) >= min_providers
        )
        if trusted:
            out[str(key)] = raw
            continue
        if not provisional_enabled:
            continue
        strategies = {
            str(value or "").strip().casefold()
            for value in raw.get("capabilityStrategies") or []
            if str(value or "").strip()
        }
        successes = max(0, int(raw.get("successCount") or 0))
        failures = max(0, int(raw.get("failureCount") or 0))
        if (
            providers
            and strategies
            and successes >= provisional_min_successes
            and failures <= provisional_max_failures
            and float(raw.get("confidence") or 0.0) >= min_confidence
        ):
            prior = copy.deepcopy(raw)
            prior["familyPriorOnly"] = True
            prior["autoApply"] = False
            out[str(key)] = prior
    return out


def _memory_entry_key(row: dict[str, Any]) -> tuple[Any, ...]:
    return (
        _clip_text(row.get("providerId"), 160).casefold(),
        _clip_text(row.get("providerVersion") or "*", 64),
        _clip_text(row.get("parentArtifactSha256"), 64).casefold(),
        _clip_text(row.get("parentAuthority"), 80).casefold(),
        _clip_text(row.get("failureClass"), 96),
        _clip_text(row.get("signature"), 160),
        _clip_text(row.get("profile"), 96),
        _clip_text(row.get("positiveProgramFingerprint"), 256).casefold(),
        _clip_text(row.get("strategyImplementationFingerprint"), 256).casefold(),
        _clip_text(row.get("llmAdvisorExperimentFingerprint"), 64).casefold(),
        max(0, int(row.get("experimentVariant") or 0)),
        max(1, int(row.get("experimentGeneration") or 1)),
    )


def _negative_memory_capacity() -> int:
    """Load one shared, bounded memory budget for on-disk and Learning inputs.

    A hard-coded 1000-row read cap silently discarded recent, not-yet-executed
    Learning fingerprints *before* the fair provider-aware selector could run.
    Scale headroom for the intended 800-provider catalogue without lifting the
    bounded privacy/persistence contract or increasing execution retries.
    """
    policy = _load_json(POLICY_PATH, {})
    production = policy.get("production") if isinstance(policy, dict) else {}
    negative = production.get("negativeExperimentMemory") if isinstance(production, dict) else {}
    raw = negative.get("maxEntries") if isinstance(negative, dict) else None
    try:
        return max(1, min(20000, int(raw or 1000)))
    except (TypeError, ValueError, OverflowError):
        return 1000


def _learning_experiment_entries() -> list[dict[str, Any]]:
    if LEARNING_MEMORY_PATH is None:
        return []
    value = _load_json(LEARNING_MEMORY_PATH, {})
    if not isinstance(value, dict):
        return []
    if value.get("publicationAllowed") is not False or value.get("productionWritesAllowed") is not False:
        return []
    memory = value.get("experimentMemory") if isinstance(value.get("experimentMemory"), dict) else {}
    rows = memory.get("entries") if isinstance(memory.get("entries"), list) else []
    out: list[dict[str, Any]] = []
    for raw in rows[:_negative_memory_capacity()]:
        if not isinstance(raw, dict):
            continue
        provider = _clip_text(raw.get("providerId"), 160).casefold()
        signature = _clip_text(raw.get("signature"), 160)
        profile = _clip_text(raw.get("profile"), 96)
        if not provider or not signature or not profile:
            continue
        last_outcome = _clip_text(raw.get("lastOutcome"), 48)
        execution_observed = (raw.get("executionObserved") is True and str(raw.get("lastOutcome") or "") not in {"not_generated", "profile_unavailable"})
        observed_at = observation_timestamp(raw.get("lastObservedAt")) if execution_observed else None
        observed_run = raw.get("lastObservedRunId")
        network_summary = sanitize_network_execution_summary(raw.get("networkExecutionSummary"))
        network_delta = sanitize_network_execution_delta(raw.get("networkExecutionDelta"))
        causal_exercise = raw.get("causalExerciseObserved")
        if not isinstance(causal_exercise, bool):
            causal_exercise = strategy_causal_exercise_observed(
                raw.get("profile"),
                raw.get("networkExecutionSummary"),
                raw.get("networkExecutionDelta"),
                failure_class=raw.get("failureClass"),
            )
        # Memory published before the exact-ledger fix could mark a newly
        # planned post-g5 strategy as profile_unavailable without ever running
        # it. Such rows are applicability noise, not executed negative evidence,
        # and must not exhaust the evolved-strategy family.
        if (
            profile in POST_EXHAUSTION_STRATEGY_PROFILES
            and last_outcome == "profile_unavailable"
            and not execution_observed
        ):
            continue
        out.append({
            "providerId": provider,
            "providerVersion": _clip_text(raw.get("providerVersion") or "*", 64),
            "parentArtifactSha256": _clip_text(raw.get("parentArtifactSha256"), 64).casefold(),
            "parentAuthority": _clip_text(raw.get("parentAuthority"), 80).casefold(),
            "failureClass": _clip_text(raw.get("failureClass"), 96),
            "signature": signature,
            "profile": profile,
            "positiveProgramFingerprint": _clip_text(
                raw.get("positiveProgramFingerprint"), 256
            ).casefold(),
            "strategyImplementationFingerprint": _clip_text(
                raw.get("strategyImplementationFingerprint"), 256
            ).casefold(),
            "llmAdvisorExperimentFingerprint": _clip_text(
                raw.get("llmAdvisorExperimentFingerprint"), 64
            ).casefold(),
            "llmAdvisorExperiment": validated_public_or_empty(
                raw.get("llmAdvisorExperiment"),
                raw.get("llmAdvisorExperimentFingerprint"),
            ),
            "llmAdvisorGuidanceKind": _clip_text(
                raw.get("llmAdvisorGuidanceKind"), 64
            ).casefold(),
            "llmAdvisorMetaGapGeneration": max(
                0, min(1000, int(raw.get("llmAdvisorMetaGapGeneration") or 0))
            ),
            "experimentVariant": max(0, int(raw.get("experimentVariant") or 0)),
            "experimentGeneration": max(1, int(raw.get("experimentGeneration") or 1)),
            "capabilityStrategy": _clip_text(raw.get("capabilityStrategy"), 96).casefold(),
            "observedPipelineStage": _clip_text(raw.get("observedPipelineStage"), 64).casefold(),
            "attempts": max(0, int(raw.get("attempts") or 0)),
            "failures": max(0, int(raw.get("failures") or 0)),
            "consecutiveFailures": max(0, int(raw.get("consecutiveFailures") or 0)),
            "successes": max(0, int(raw.get("successes") or 0)),
            "progresses": max(0, int(raw.get("progresses") or 0)),
            "lastOutcome": last_outcome,
            "lastReason": _clip_text(raw.get("lastReason"), 240),
            "executionObserved": execution_observed,
            "causalExerciseObserved": causal_exercise is True,
            "generationAttemptObserved": raw.get("generationAttemptObserved") is True or last_outcome == "not_generated",
            "lastObservedAt": observed_at.isoformat() if observed_at is not None else "",
            "lastObservedRunId": observed_run if (
                execution_observed and type(observed_run) is int and 0 < observed_run <= 999999999999
            ) else 0,
            "networkExecutionSummary": network_summary,
            "networkExecutionDelta": network_delta,
            "lastExecutionEvidence": {
                "streamsReturnedBefore": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("streamsReturnedBefore") or 0))),
                "streamsReturnedAfter": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("streamsReturnedAfter") or 0))),
                "streamsPlayableBefore": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("streamsPlayableBefore") or 0))),
                "streamsPlayableAfter": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("streamsPlayableAfter") or 0))),
                "identityContradictionsBefore": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("identityContradictionsBefore") or 0))),
                "identityContradictionsAfter": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("identityContradictionsAfter") or 0))),
                "explorationReason": _clip_text((raw.get("lastExecutionEvidence") or {}).get("explorationReason"), 120),
            } if isinstance(raw.get("lastExecutionEvidence"), dict) else {},
        })
    return out


def reproject_legacy_document_player_evidence(row: dict[str, Any]) -> dict[str, Any]:
    """Reinterpret missing player-document prerequisites without rewriting history.

    Older document-v1/v2 Learning in media-extraction mode used extra provider
    requests as the complete causal-exercise test; real Primewire rows show an episode-stage delta of
    three, zero player responses, yet a persisted exercised/rejected verdict.
    Keep those original raw bytes and experiment fingerprints intact. This
    read-only projection prevents the stale verdict from exhausting a player-
    document strategy it never actually exercised.
    """
    profile = str(row.get("profile") or "")
    failure_class = str(row.get("failureClass") or "").strip().casefold()
    if (
        not (
            profile == "document_request_contract_mining_v2"
            or (profile == "document_request_contract_mining_v1"
                and failure_class == "media_extraction_gap")
        )
        or row.get("executionObserved") is not True
        or row.get("lastOutcome") not in {"rejected", "exploration_progress_nonpublishable"}
    ):
        return row
    summary = row.get("networkExecutionSummary")
    delta = row.get("networkExecutionDelta")
    if not isinstance(summary, dict) or not isinstance(delta, dict):
        return row
    if summary.get("deepestStage") not in {
        "none", "search", "content_lookup", "detail", "episode", "player", "media",
    }:
        return row
    if "successfulPlayerResponseCount" not in summary or "providerRequestDelta" not in delta:
        return row
    player = _strict_integer_telemetry(summary["successfulPlayerResponseCount"])
    requests = _strict_integer_telemetry(delta["providerRequestDelta"])
    successes = _strict_integer_telemetry(row.get("successes"))
    if player != 0 or requests is None or requests <= 0 or successes is None or successes != 0:
        return row
    if strategy_causal_exercise_observed(
        row["profile"], summary, delta, failure_class=failure_class,
    ) is not False:
        return row
    projected = dict(row)
    projected.update({
        "causalExerciseObserved": False,
        "lastOutcome": "executed_inconclusive",
        "lastReason": "player_prerequisite_not_reacquired",
        "failures": 0,
        "consecutiveFailures": 0,
        "progresses": 0,
        "historicalCausalReprojection": True,
    })
    return projected


def repair_memory(*, include_learning_overlay: bool = True) -> dict[str, Any]:
    value = _load_json(REPAIR_MEMORY_PATH, {})
    if not isinstance(value, dict):
        value = {}
    capacity = _negative_memory_capacity()
    entries = [row for row in (value.get("entries") or []) if isinstance(row, dict)]

    # Production Repair remains anchored to automation/brain-repair-memory.json,
    # but Fast/Canonical Repair may also consume the read-only SANITIZED negative
    # experiment ledger imported from brain-learning/proposals. This ledger has no
    # success/publication authority: it only prevents re-running exact hypotheses
    # that Learning already executed and rejected. Learning mode uses the same
    # merge, so both lanes reason from one bounded negative history.
    learning_entries = _learning_experiment_entries() if include_learning_overlay else []
    if learning_entries:
        merged: dict[tuple[Any, ...], dict[str, Any]] = {
            _memory_entry_key(row): copy.deepcopy(row)
            for row in entries
        }
        for incoming in learning_entries:
            key = _memory_entry_key(incoming)
            current = merged.get(key)
            if current is None:
                merged[key] = copy.deepcopy(incoming)
                continue
            next_row = copy.deepcopy(current)
            for field in (
                "attempts", "failures", "consecutiveFailures",
                "successes", "progresses",
            ):
                next_row[field] = max(
                    max(0, int(current.get(field) or 0)),
                    max(0, int(incoming.get(field) or 0)),
                )
            nonexecuted_outcomes = {"not_generated", "profile_unavailable"}
            prior_executed = (
                current.get("executionObserved") is True
                and str(current.get("lastOutcome") or "") not in nonexecuted_outcomes
            )
            incoming_executed = (
                incoming.get("executionObserved") is True
                and str(incoming.get("lastOutcome") or "") not in nonexecuted_outcomes
            )
            observation = dict(incoming)
            if observation_timestamp(observation.get("lastObservedAt")) is None:
                # Preserve historical sparse-overlay semantics without
                # granting an undated row fresh execution authority.
                for field in ("capabilityStrategy", "observedPipelineStage",
                              "lastOutcome", "lastReason", "lastExecutionEvidence",
                              "llmAdvisorExperiment"):
                    if not observation.get(field):
                        observation.pop(field, None)
            merge_observation_fields(
                next_row, observation, prior_executed=prior_executed,
                incoming_executed=incoming_executed,
            )
            next_row["executionObserved"] = prior_executed or incoming_executed
            next_row["generationAttemptObserved"] = (
                current.get("generationAttemptObserved") is True
                or incoming.get("generationAttemptObserved") is True
            )
            next_row["experimentVariant"] = incoming["experimentVariant"]
            next_row["experimentGeneration"] = incoming["experimentGeneration"]
            merged[key] = next_row
        entries = list(merged.values())

    # Reproject only after merging historical production and read-only Learning
    # entries: merge(max(failures)) must never resurrect a contradicted negative.
    entries = [reproject_legacy_document_player_evidence(row) for row in entries]

    return {
        "schemaVersion": max(1, int(value.get("schemaVersion") or 1)),
        "entries": (
            select_bounded_negative_memory(entries, limit=capacity, minimum_per_provider=12)
            if len(entries) > capacity else entries
        ),
    }


def _validated_guidance_rows(
    value: dict[str, Any],
    *,
    current_sha: str,
    require_exact_sha: bool,
    guidance_kind: str,
    local_force_ambiguous: bool = False,
    confidence_cap: float = 1.0,
) -> list[dict[str, Any]]:
    if (
        value.get("publicationAuthority") is not False
        or value.get("directMutationAuthority") is not False
        or value.get("proofAuthority") is not False
        or value.get("rawMutationContentRetained") is not False
    ):
        return []
    source_sha = _clip_text(value.get("sourceSha"), 64).casefold()
    if require_exact_sha and current_sha and source_sha and source_sha != current_sha:
        return []

    out: list[dict[str, Any]] = []
    for raw in value.get("rows") or []:
        if not isinstance(raw, dict):
            continue
        provider = _clip_text(raw.get("providerId"), 160).casefold().replace("_", "-")
        failure = _clip_text(raw.get("failureClass"), 96).casefold().replace("-", "_")
        profile = _clip_text(raw.get("profile"), 96).casefold()
        strategy = _clip_text(raw.get("strategy"), 160).casefold().replace("-", "_")
        target = _clip_text(raw.get("targetLayer"), 32).casefold()
        # Never clamp NaN/Inf or boolean "confidence" into a high-trust
        # model prior. In Python min(1.0, float("nan")) returns 1.0.
        raw_confidence = raw.get("confidence")
        if isinstance(raw_confidence, bool):
            continue
        try:
            score = float(raw_confidence)
            cap = float(confidence_cap)
        except (TypeError, ValueError, OverflowError):
            continue
        if not math.isfinite(score) or not math.isfinite(cap):
            continue
        confidence = max(0.0, min(max(0.0, min(1.0, cap)), score))
        if (
            not provider
            or target != "provider"
            or confidence < 0.80
            or profile not in LLM_ADVISOR_PROFILES
            or raw.get("priorOnly") is not True
        ):
            continue
        experiment = raw.get("experiment") if isinstance(raw.get("experiment"), dict) else {}
        experiment_fingerprint = _clip_text(raw.get("experimentFingerprint"), 64).casefold()
        if experiment_fingerprint and not re.fullmatch(r"[0-9a-f]{64}", experiment_fingerprint):
            continue
        # Defense in depth: no profile-only historical external/learning
        # guidance may bypass its importer to become an executable advisor.
        # Local FORCE and deterministic meta-gap remain separately gated.
        if guidance_kind in {"external-brain-llm", "persistent-learning"} and not re.fullmatch(
            r"[0-9a-f]{64}", experiment_fingerprint
        ):
            continue
        effective_guidance_kind = (
            "meta-gap-synthesis"
            if strategy.startswith("meta_gap_")
            else guidance_kind
        )
        out.append({
            "providerId": provider,
            "failureClass": failure,
            "targetLayer": "provider",
            "strategy": strategy,
            "profile": profile,
            "confidence": confidence,
            "priorOnly": True,
            "experiment": copy.deepcopy(experiment),
            "experimentFingerprint": experiment_fingerprint,
            "guidanceKind": effective_guidance_kind,
            "localForceAmbiguous": local_force_ambiguous,
            "sourceSha": source_sha,
        })
        if len(out) >= 128:
            break
    return out


def _latest_local_force_winning_guidance() -> dict[str, Any]:
    try:
        paths = sorted(LOCAL_FORCE_RESULTS_DIR.glob("*-winning-guidance.json"))
    except OSError:
        return {}
    for path in reversed(paths):
        value = _load_json(path, {})
        if not isinstance(value, dict):
            continue
        if (
            value.get("schemaVersion") == 2
            and value.get("publicationAuthority") is False
            and value.get("directMutationAuthority") is False
            and value.get("proofAuthority") is False
            and value.get("rawMutationContentRetained") is False
            and value.get("privateContentRetained") is False
        ):
            return value
    return {}


def planner_llm_guidance() -> list[dict[str, Any]]:
    """Load sanitized non-authoritative advisor priors.

    Production Quick/Deep accepts only the exact-SHA external advisor surface.
    Isolated Learning may additionally replay the latest persisted local FORCE
    candidate guidance. Local FORCE candidates are deliberately marked
    baseline-coincident/ambiguous and receive a confidence cap; they are
    hypotheses for current-byte revalidation, never repair/proof authority.
    """
    current_sha = _clip_text(os.environ.get("GITHUB_SHA"), 64).casefold()
    out: list[dict[str, Any]] = []

    if LLM_GUIDANCE_PATH is not None:
        value = _load_json(LLM_GUIDANCE_PATH, {})
        if isinstance(value, dict):
            source_sha = _clip_text(value.get("sourceSha"), 64).casefold()
            if source_sha and current_sha and source_sha != current_sha:
                try:
                    _neutral_paths, drifted_providers = _guidance_source_drift(
                        ROOT, source_sha, current_sha
                    )
                except (OSError, ValueError):
                    drifted_providers = None
                if drifted_providers is not None:
                    rows = _validated_guidance_rows(
                        value,
                        current_sha=current_sha,
                        require_exact_sha=False,
                        # Neutral control/evidence drift does not transform a
                        # persisted Learning hypothesis into a newly synthesized
                        # meta-gap experiment. Preserve its exact public
                        # fingerprint so Repair and the outer advisor-rotation
                        # scheduler reason about the same executable hypothesis.
                        guidance_kind="persistent-learning",
                    )
                    out.extend(
                        row for row in rows
                        if str(row.get("providerId") or "").casefold() not in drifted_providers
                    )
            else:
                out.extend(_validated_guidance_rows(
                    value,
                    current_sha=current_sha,
                    require_exact_sha=True,
                    guidance_kind="external-brain-llm",
                ))

    planner_mode = str(os.environ.get("NUVIO_BRAIN_PLANNER_MODE") or "").strip().casefold()
    exploration_chain = str(os.environ.get("NUVIO_BRAIN_EXPLORATION_CHAIN") or "").strip() == "1"
    if planner_mode == "learning":
        value = _latest_local_force_winning_guidance()
        if value:
            out.extend(_validated_guidance_rows(
                value,
                current_sha=current_sha,
                require_exact_sha=False,
                guidance_kind="local-force-baseline-coincident",
                local_force_ambiguous=True,
                confidence_cap=0.84,
            ))
    if planner_mode == "learning" or exploration_chain:
        # Use the same canonical + sanitized Learning overlay that the
        # downstream planner consumes. Otherwise synthesis can repeat a
        # cross-day fingerprint and only discover the duplication after it
        # has already planned the wrong hypothesis.
        out.extend(synthesize_meta_gap_rows(
            memory=repair_memory(),
            current_sha=current_sha,
            max_rows=64,
        ))

    deduped: list[dict[str, Any]] = []
    seen: set[tuple[str, str, str, str]] = set()
    for row in out:
        key = (
            str(row.get("providerId") or ""),
            str(row.get("profile") or ""),
            str(row.get("experimentFingerprint") or ""),
            str(row.get("guidanceKind") or ""),
        )
        if key in seen:
            continue
        seen.add(key)
        deduped.append(row)
    return deduped[:128]

def planner_historical_solutions() -> list[dict[str, Any]]:
    """Expose only sanitized NiakVIO historical solution classes to the planner.

    Historical cases are priors, never proof or mutation authority. The Node
    planner may only map whitelisted solutionClass values to repair profiles it
    already knows how to execute and every candidate still passes the ordinary
    current-byte/identity/playback gates.
    """
    value = _load_json(EXPERIENCE_PATH, {})
    if not isinstance(value, dict) or value.get("role") != "repair-prior-only":
        return []
    safety = value.get("safety") if isinstance(value.get("safety"), dict) else {}
    if safety.get("directMutationAuthority") is not False:
        return []
    out: list[dict[str, Any]] = []
    for raw in value.get("historicalCases") or []:
        if not isinstance(raw, dict):
            continue
        case_id = _clip_text(raw.get("id"), 160)
        failure = _clip_text(raw.get("failureClass"), 96).casefold()
        solution = _clip_text(raw.get("solutionClass"), 128).casefold()
        providers = [
            _clip_text(provider, 160).casefold()
            for provider in raw.get("providers") or []
            if str(provider or "").strip()
        ][:64]
        if not case_id or not failure or not solution:
            continue
        out.append({
            "id": case_id,
            "failureClass": failure,
            "solutionClass": solution,
            "providers": providers,
            "priorOnly": True,
        })
        if len(out) >= 512:
            break
    return out


def planner_negative_memory(_mode: str) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    learning_mode = str(_mode or "").strip().casefold() == "learning"
    memory_entries = repair_memory().get("entries") or []
    reprojected = sum(
        1 for row in memory_entries
        if isinstance(row, dict) and row.get("historicalCausalReprojection") is True
    )
    if reprojected:
        print(
            "FIELD_BRAIN_DOCUMENT_HISTORICAL_CAUSAL_REPROJECTION "
            f"rows={reprojected} publication_authority=false raw_memory_unchanged=true",
            flush=True,
        )
    for raw in memory_entries:
        execution_observed = (raw.get("executionObserved") is True and str(raw.get("lastOutcome") or "") not in {"not_generated", "profile_unavailable"})
        causal_exercise = raw.get("causalExerciseObserved")
        if not isinstance(causal_exercise, bool):
            # Legacy production rows may predate causal-exercise telemetry.
            # Keep them fail-closed/unknown rather than inventing false evidence.
            causal_exercise = None
        # Production negative-memory authority requires a child that was
        # *actually executed*. Older versions only skipped one flavour of
        # profile_unavailable and leaked not_generated (executionObserved=false)
        # into the production planner, exhausting legitimate strategies.
        # Learning keeps both no-child outcomes as separate generation
        # attempts for bounded strategy rotation, never as playback proof.
        if not learning_mode and not execution_observed:
            continue
        rows.append({
            "providerId": _clip_text(raw.get("providerId"), 160).casefold(),
            "providerVersion": _clip_text(raw.get("providerVersion") or "*", 64),
            "parentArtifactSha256": _clip_text(raw.get("parentArtifactSha256"), 64).casefold(),
            "parentAuthority": _clip_text(raw.get("parentAuthority"), 80).casefold(),
            "failureClass": _clip_text(raw.get("failureClass"), 96),
            "signature": _clip_text(raw.get("signature"), 96),
            "profile": _clip_text(raw.get("profile"), 96),
            "positiveProgramFingerprint": _clip_text(
                raw.get("positiveProgramFingerprint"), 256
            ).casefold(),
            "strategyImplementationFingerprint": _clip_text(
                raw.get("strategyImplementationFingerprint"), 256
            ).casefold(),
            "llmAdvisorExperimentFingerprint": _clip_text(
                raw.get("llmAdvisorExperimentFingerprint"), 64
            ).casefold(),
            "llmAdvisorExperiment": validated_public_or_empty(
                raw.get("llmAdvisorExperiment"),
                raw.get("llmAdvisorExperimentFingerprint"),
            ),
            "llmAdvisorGuidanceKind": _clip_text(
                raw.get("llmAdvisorGuidanceKind"), 64
            ).casefold(),
            "llmAdvisorMetaGapGeneration": max(
                0, min(1000, int(raw.get("llmAdvisorMetaGapGeneration") or 0))
            ),
            "experimentVariant": max(0, int(raw.get("experimentVariant") or 0)),
            "experimentGeneration": max(1, int(raw.get("experimentGeneration") or 1)),
            "capabilityStrategy": _clip_text(raw.get("capabilityStrategy"), 96).casefold(),
            "observedPipelineStage": _clip_text(raw.get("observedPipelineStage"), 64).casefold(),
            "failures": max(0, int(raw.get("failures") or 0)),
            "consecutiveFailures": max(0, int(raw.get("consecutiveFailures") or 0)),
            "successes": max(0, int(raw.get("successes") or 0)),
            "executionObserved": execution_observed,
            "causalExerciseObserved": causal_exercise,
            "lastOutcome": _clip_text(raw.get("lastOutcome"), 48),
            "lastReason": _clip_text(raw.get("lastReason"), 240),
            "lastObservedAt": _clip_text(raw.get("lastObservedAt"), 48) if execution_observed else "",
            # Only schema/counters are carried to the planner. Never persist or
            # pass player URLs, script sources, headers, response bodies or tokens.
            "networkExecutionSummary": {
                key: value for key, value in sanitize_network_execution_summary(
                    raw.get("networkExecutionSummary")
                ).items()
                if key in {
                    "deepestStage", "successfulPlayerResponseCount",
                    # Content-shape enum is needed for exact-parent player
                    # hypothesis selection. No HTML, URL, host or JS retained.
                    "playerResponseKinds",
                    "playerScriptResourceCount", "playerScriptResourceOrigins",
                    "playerScriptResourceLocations",
                }
            } if execution_observed else {},
            "generationAttemptObserved": str(raw.get("lastOutcome") or "") == "not_generated",
            "lastExecutionEvidence": {
                "streamsReturnedBefore": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("streamsReturnedBefore") or 0))),
                "streamsReturnedAfter": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("streamsReturnedAfter") or 0))),
                "streamsPlayableBefore": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("streamsPlayableBefore") or 0))),
                "streamsPlayableAfter": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("streamsPlayableAfter") or 0))),
                "identityContradictionsBefore": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("identityContradictionsBefore") or 0))),
                "identityContradictionsAfter": max(0, min(10000, int((raw.get("lastExecutionEvidence") or {}).get("identityContradictionsAfter") or 0))),
                "explorationReason": _clip_text((raw.get("lastExecutionEvidence") or {}).get("explorationReason"), 120),
            } if isinstance(raw.get("lastExecutionEvidence"), dict) else {},
        })
    return rows


def planner_transient_negative_memory(candidate: dict[str, Any]) -> list[dict[str, Any]]:
    """Expose only bounded in-run rejected child executions to the next replan.

    These rows never persist by themselves and never grant mutation authority.
    They exist solely so a good exploration parent does not immediately replay
    the same child strategy after that exact child regressed under real retest.
    """
    out: list[dict[str, Any]] = []
    for raw in candidate.get("brain_exploration_rejections") or []:
        if not isinstance(raw, dict) or raw.get("executionObserved") is not True:
            continue
        provider_id = _clip_text(raw.get("providerId"), 160).casefold()
        profile = _clip_text(raw.get("profile"), 96)
        if not provider_id or not profile:
            continue
        out.append({
            "providerId": provider_id,
            "providerVersion": "*",
            "parentArtifactSha256": _candidate_parent_identity(candidate)[0],
            "parentAuthority": _candidate_parent_identity(candidate)[1],
            "failureClass": _clip_text(raw.get("failureClass"), 96),
            "signature": _clip_text(raw.get("signature"), 96),
            "profile": profile,
            "positiveProgramFingerprint": _clip_text(raw.get("positiveProgramFingerprint"), 160).casefold(),
            "strategyImplementationFingerprint": _clip_text(raw.get("strategyImplementationFingerprint"), 160).casefold(),
            "llmAdvisorExperimentFingerprint": _clip_text(raw.get("llmAdvisorExperimentFingerprint"), 160).casefold(),
            "experimentVariant": max(0, int(raw.get("experimentVariant") or 0)),
            "experimentGeneration": max(1, int(raw.get("experimentGeneration") or 1)),
            "capabilityStrategy": "",
            "observedPipelineStage": "",
            "failures": 1,
            "consecutiveFailures": 1,
            "successes": 0,
            "executionObserved": True,
        })
        if len(out) >= 12:
            break
    return out


def reset_runtime_state() -> None:
    global _EXPLICIT_DEEP_FORCE_PROFILE
    PLANS.clear()
    RUNTIME_STATE.clear()
    _EXPLICIT_DEEP_FORCE_PROFILE = ""


def _provider_state_key(candidate: dict[str, Any], fallback_key: str) -> str:
    provider_id = str(candidate.get("canonical_id") or candidate.get("upstream_id") or "").casefold().strip()
    return provider_id or fallback_key.casefold()


def _ensure_state(candidate: dict[str, Any], plan_key: str) -> dict[str, Any]:
    provider_key = _provider_state_key(candidate, plan_key)
    state = RUNTIME_STATE.setdefault(provider_key, {
        "providerId": provider_key,
        "mutationCount": 0,
        "generatedBytes": 0,
        "signatureCounts": {},
        "firstSeenMonotonic": time.monotonic(),
    })
    return state


def _public_state(candidate: dict[str, Any], plan_key: str) -> dict[str, Any]:
    state = _ensure_state(candidate, plan_key)
    elapsed_ms = max(0, int((time.monotonic() - float(state["firstSeenMonotonic"])) * 1000))
    signature_counts = {
        str(key): int(value)
        for key, value in (state.get("signatureCounts") or {}).items()
        if str(key) and int(value) >= 0
    }
    return {
        "mutationCount": int(state.get("mutationCount") or 0),
        "generatedBytes": int(state.get("generatedBytes") or 0),
        "elapsedMs": elapsed_ms,
        "signatureCounts": signature_counts,
        "repeatedSignatureCount": max(signature_counts.values(), default=0),
        "coreMutationRequested": bool(state.get("coreMutationRequested")),
    }


def runtime_state_snapshot() -> dict[str, dict[str, Any]]:
    snapshot: dict[str, dict[str, Any]] = {}
    for key, state in sorted(RUNTIME_STATE.items()):
        elapsed_ms = max(0, int((time.monotonic() - float(state["firstSeenMonotonic"])) * 1000))
        snapshot[key] = {
            "mutationCount": int(state.get("mutationCount") or 0),
            "generatedBytes": int(state.get("generatedBytes") or 0),
            "elapsedMs": elapsed_ms,
            "signatureCounts": {
                str(signature): int(count)
                for signature, count in sorted((state.get("signatureCounts") or {}).items())
            },
        }
    return snapshot


def _safe_planner_stderr(value: Any) -> str:
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    text = re.sub(r"https?://\S+", "<url>", str(value or ""))
    text = re.sub(r"(?i)(token|authorization|cookie|secret)\s*[:=]\s*\S+", r"\1=<redacted>", text)
    return " ".join(text.split())[:600]


def _learning_causal_failure_class(mode: str) -> str:
    value = str(os.environ.get("NUVIO_BRAIN_LEARNING_CAUSAL_FAILURE_CLASS") or "").strip().casefold()
    if not value:
        return ""
    if str(mode or "").strip().casefold() != "learning":
        raise RuntimeError("Learning causal failure class escaped Learning mode")
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", value):
        raise RuntimeError("Learning causal failure class invalid")
    return value


def _learning_preferred_context(mode: str) -> tuple[str, str]:
    profile = str(os.environ.get("NUVIO_BRAIN_LEARNING_PREFERRED_PROFILE") or "").strip().casefold()
    failure = str(os.environ.get("NUVIO_BRAIN_LEARNING_PREFERRED_FAILURE_CLASS") or "").strip().casefold()
    if bool(profile) != bool(failure):
        raise RuntimeError("Learning preferred strategy requires profile and causal failure class together")
    if not profile:
        return "", ""
    if str(mode or "").strip().casefold() != "learning":
        raise RuntimeError("Learning preferred strategy escaped Learning mode")
    if not re.fullmatch(r"[a-z][a-z0-9_]*_v[0-9]+", profile):
        raise RuntimeError("Learning preferred strategy id invalid")
    if not re.fullmatch(r"[a-z][a-z0-9_]{0,95}", failure):
        raise RuntimeError("Learning preferred failure class invalid")
    if profile not in POST_EXHAUSTION_STRATEGY_PROFILES:
        raise RuntimeError("Learning preferred strategy is not an installed Brain executor")
    return profile, failure


def _planner_base_payload(
    mode: str,
    transient_negative_memory: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Single authority for canonical AND adaptive Deep planner context.

    The adaptive batch transport must not reimplement the set of fields: real
    FORCE 42500072566 lost forcePreferredStrategy in a duplicated dict and
    silently logged forcePreferredRequested="" despite executing the profile.
    """
    learning_profile, learning_failure = _learning_preferred_context(mode)
    learning_causal_failure = _learning_causal_failure_class(mode)
    return {
        "mode": mode,
        "explorationChain": _exploration_chain_enabled(),
        "forcePreferredStrategy": _force_preferred_strategy(mode),
        "learningPreferredStrategy": learning_profile,
        "learningPreferredFailureClass": learning_failure,
        "learningCausalFailureClass": learning_causal_failure,
        "policy": policy(),
        "learnedSkills": planner_learned_skills(mode),
        "historicalSolutions": planner_historical_solutions(),
        "llmGuidance": planner_llm_guidance(),
        "negativeMemory": [
            *planner_negative_memory(mode),
            *(transient_negative_memory or []),
        ],
    }


def _execute_planner(
    items: list[dict[str, Any]],
    mode: str,
    transient_negative_memory: list[dict[str, Any]] | None = None,
) -> dict[str, dict[str, Any]]:
    if not items:
        return PLANS
    payload = _planner_base_payload(mode, transient_negative_memory)
    payload["items"] = items
    if payload["learningPreferredStrategy"]:
        print(
            "FIELD_BRAIN_LEARNING_PLANNER_INPUT requested="
            + payload["learningPreferredStrategy"]
            + " failure=" + payload["learningPreferredFailureClass"]
            + " proof_authority=false",
            flush=True,
        )
    if payload["forcePreferredStrategy"]:
        print(
            "FIELD_BRAIN_FORCE_PLANNER_INPUT requested="
            + payload["forcePreferredStrategy"] + " exploration="
            + str(payload["explorationChain"]).lower()
            + " origin=" + ("explicit-deep-cli" if _EXPLICIT_DEEP_FORCE_PROFILE else "ambient"),
            flush=True,
        )
    planner_input = _strict_json_dumps(payload).encode("ascii")
    try:
        # Node's synchronous stdin reader can encounter EAGAIN or truncated
        # JSON on a pipe once durable experiment memory exceeds pipe capacity.
        # Pass the complete payload through the planner's existing file input
        # contract, retaining every observation and negative fingerprint.
        with tempfile.TemporaryDirectory(prefix="niakvio-brain-planner-") as directory:
            input_path = Path(directory) / "input.json"
            input_path.write_bytes(planner_input)
            completed = subprocess.run(
                ["node", str(PLAN_SCRIPT)], cwd=ROOT,
                input=b"",
                env={**os.environ, "NUVIO_BRAIN_PLANNER_INPUT_FILE": str(input_path)},
                capture_output=True, check=True, timeout=30,
            )
    except subprocess.CalledProcessError as exc:
        detail = _safe_planner_stderr(exc.stderr)
        raise RuntimeError(f"ARCHI2 Brain planner failed (exit={exc.returncode}; stderr={detail or 'empty'}; bytes={len(planner_input)})") from exc
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError("ARCHI2 Brain planner exceeded its 30s control-plane timeout") from exc
    try:
        parsed = json.loads((completed.stdout or b"{}").decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("ARCHI2 Brain planner returned invalid JSON") from exc
    for key, row in (parsed.get("plans") or {}).items():
        if isinstance(row, dict):
            if payload["forcePreferredStrategy"]:
                requested = payload["forcePreferredStrategy"]
                reported = str(row.get("forcePreferredRequested") or "").strip().casefold()
                if reported != requested:
                    print(
                        "FIELD_BRAIN_FORCE_PLANNER_INTENT_MISMATCH "
                        f"requested={requested} returned={reported or 'none'}",
                        flush=True,
                    )
                    raise RuntimeError("Brain planner dropped explicitly requested FORCE strategy")
                print(
                    "FIELD_BRAIN_FORCE_PLANNER_SELECTION "
                    f"requested={requested} selected={str(row.get('forcePreferredSelected') is True).lower()} "
                    f"profile={row.get('postExhaustionStrategyProfile') or 'none'} "
                    f"parent={str(row.get('parentArtifactSha256') or '')[:16] or 'none'} "
                    f"authority={str(row.get('parentAuthority') or '')[:80] or 'none'} "
                    f"bridge={str(row.get('forcePlayerResponseContinuationBridge') is True).lower()} "
                    f"scope={str(row.get('forcePlayerResponseContinuationBridgeScope') or '')[:80] or 'none'} "
                    f"neg={max(0, int(row.get('negativeMemoryMatches') or 0))} "
                    f"causal={str(row.get('forcePreferredCausalFailureClass') or '')[:96] or 'none'}",
                    flush=True,
                )
            if payload["learningPreferredStrategy"]:
                requested = payload["learningPreferredStrategy"]
                requested_failure = payload["learningPreferredFailureClass"]
                reported = str(row.get("learningPreferredRequested") or "").strip().casefold()
                reported_failure = str(row.get("learningPreferredFailureClass") or "").strip().casefold()
                if reported != requested or reported_failure != requested_failure:
                    print(
                        "FIELD_BRAIN_LEARNING_PLANNER_INTENT_MISMATCH "
                        f"requested={requested} returned={reported or 'none'} "
                        f"failure={requested_failure} returned_failure={reported_failure or 'none'}",
                        flush=True,
                    )
                    raise RuntimeError("Brain planner dropped explicitly requested Learning strategy")
                selected = row.get("learningPreferredSelected") is True
                fallback_selected = row.get("learningPreferredFallbackSelected") is True
                final_profile = str(row.get("postExhaustionStrategyProfile") or "").strip().casefold()
                if selected and final_profile != requested:
                    raise RuntimeError("Brain planner reported preferred Learning selection with mismatched profile")
                if fallback_selected and (not final_profile or final_profile == requested):
                    raise RuntimeError("Brain planner reported invalid Learning preferred fallback")
                print(
                    "FIELD_BRAIN_LEARNING_PLANNER_SELECTION "
                    f"requested={requested} selected={str(selected).lower()} "
                    f"fallback={str(fallback_selected).lower()} "
                    f"profile={final_profile or 'none'}",
                    flush=True,
                )
            if os.environ.get("NUVIO_BRAIN_SOURCE_PROOF_REPORT"):
                source_item = next(
                    (item for item in items if str(item.get("key")) == str(key)),
                    None,
                )
                safe_result = source_item.get("result") if isinstance(source_item, dict) else {}
                prior = safe_result.get("sourceProofFrontier") if isinstance(safe_result, dict) else {}
                counts = prior.get("roleCounts") if isinstance(prior, dict) else {}
                roles = sorted(
                    role for role in counts
                    if role in {"search", "detail", "episode", "player", "source", "api"}
                ) if isinstance(counts, dict) else []
                print(
                    "FIELD_BRAIN_SOURCE_STRATEGY_BINDING "
                    f"provider={str(row.get('providerId') or '')[:80]} "
                    f"fast_input={str(bool(roles)).lower()} "
                    f"source_scope={str(prior.get('sourceScope') or 'none')[:32] if isinstance(prior, dict) else 'none'} "
                    f"origin={str(row.get('sameRunSourceOrigin') or 'none')[:32]} "
                    f"profile={str(row.get('sameRunSourceProfile') or 'none')[:80]} "
                    f"selected={str(row.get('sameRunSourceProfileSelected') is True).lower()} "
                    f"failure={str(row.get('failureClass') or '')[:80]} "
                    f"roles={','.join(roles) or 'none'}",
                    flush=True,
                )
            PLANS[str(key)] = row
    return PLANS


def replan_observation(
    candidate: dict[str, Any],
    result: dict[str, Any],
    *,
    plan_key: str | None = None,
    mode: str = "deep",
) -> dict[str, Any]:
    """Replan one exploration-only parent from its newly observed runtime state."""
    key = str(plan_key or candidate.get("key") or "")
    if not key:
        return {}
    _execute_planner(
        [{
            "key": key,
            "candidate": _planner_candidate(candidate),
            "result": _planner_result_with_source_frontier(result, candidate),
            "state": _public_state(candidate, key),
        }],
        mode,
        planner_transient_negative_memory(candidate),
    )
    return PLANS.get(key) or {}


def _current_source_structural_repair_evidence(
    stage: Path, candidate: dict[str, Any], result: dict[str, Any],
) -> dict[str, Any]:
    """Read current sandbox bytes to support a bounded parser repair hypothesis.

    A source-match signal is diagnostic only. The JS planner must authorize
    the specific profile and Deep must validate the actual result.
    """
    if str(result.get("status") or "").casefold() not in {"no_streams", "reachable", "degraded"}:
        return {}
    rel = str(candidate.get("local_path") or "").strip()
    if not rel.startswith("providers/") or "\\" in rel or "\x00" in rel:
        return {}
    if any(part in {"", ".", ".."} for part in Path(rel).parts):
        return {}
    root = Path(stage).resolve()
    provider_dir = (root / "providers").resolve()
    path = (root / rel).resolve()
    if not path.is_relative_to(provider_dir) or not path.is_file():
        return {}
    try:
        source_bytes = path.read_bytes()
        if len(source_bytes) > 2_000_000:
            return {}
        source_text = source_bytes.decode("utf-8")
        from adaptive_runtime.html_class_token_exact_v1 import apply as apply_html_fix
        if apply_html_fix(source_text) == source_text:
            return {}
    except (ImportError, OSError, UnicodeError, ValueError):
        return {}
    return {
        "profile": "html_class_token_exact_v1",
        "source": "current_candidate_bytes",
        "sourceSha256": hashlib.sha256(source_bytes).hexdigest(),
        "diagnosticOnly": True,
        "proofAuthority": False,
    }


def update_plans(registry_path: Path, report: dict[str, Any], mode: str, *, stage: Path | None = None) -> dict[str, dict[str, Any]]:
    registry = _load_json(registry_path, {})
    candidates = {
        str(row.get("key")): row
        for row in registry.get("candidates") or []
        if isinstance(row, dict) and row.get("key")
    }
    items = []
    for result in report.get("results") or []:
        if not isinstance(result, dict) or not result.get("key"):
            continue
        raw_key = str(result["key"])
        candidate = candidates.get(raw_key)
        if not candidate:
            continue
        parent_key = str((candidate.get("runtime_repair") or {}).get("parent_key") or "")
        plan_key = parent_key or raw_key
        # Child retests remain outcome evidence for their original causal plan.
        # Exploration-only parents are replanned explicitly by _brain_matching
        # after Deep has proven that the child made safe diagnostic progress.
        if parent_key and plan_key in PLANS:
            continue
        current_candidate = _planner_candidate(candidate)
        if stage is not None:
            structural = _current_source_structural_repair_evidence(stage, candidate, result)
            if structural:
                current_candidate["structuralRepairEvidence"] = structural
        items.append({
            "key": plan_key,
            "candidate": current_candidate,
            "result": _planner_result_with_source_frontier(result, candidate),
            "state": _public_state(candidate, plan_key),
        })
    return _execute_planner(items, mode)


def wrap_run_health(base_run_health: Callable[..., dict[str, Any]], mode: str) -> Callable[..., dict[str, Any]]:
    def _run_health(*, stage: Path, registry_path: Path, output_dir: Path, mode: str = mode, health_check: Path):
        report = base_run_health(stage=stage, registry_path=registry_path, output_dir=output_dir, mode=mode, health_check=health_check)
        update_plans(registry_path, report, mode, stage=stage)
        return report
    return _run_health


def wrap_matching_profiles(base_matching: Callable[..., list[str]]) -> Callable[..., list[str]]:
    def _matching(candidate: dict[str, Any], result: dict[str, Any], source_text: str, config: dict[str, Any] | None = None) -> list[str]:
        key = str(candidate.get("key") or "")
        plan = PLANS.get(key) or {}
        action = str(plan.get("action") or "")
        if action in {"none", "deferred_retry", "collect-more-evidence", "hold-or-quarantine-pending-proof"}:
            return []
        # Matching must see the same causal experiment snapshot as candidate
        # creation. Otherwise final named strategy profiles are invisible during
        # applicability filtering and become profile_unavailable before they can
        # execute.
        candidate["brain_repair_plan"] = copy.deepcopy(_plan_snapshot(plan))
        provider_id = str(candidate.get("canonical_id") or candidate.get("upstream_id") or "")
        current_structure = _current_structure_evidence(provider_id)
        if current_structure:
            candidate["brain_current_structure_evidence"] = current_structure
        profiles = list(base_matching(candidate, result, source_text, config))
        allowed_order = [str(value) for value in plan.get("allowedProfiles") or [] if str(value)]
        allowed = set(allowed_order)
        order = {profile: index for index, profile in enumerate(allowed_order)}
        selected = [profile for profile in profiles if profile in allowed]
        return sorted(selected, key=lambda profile: (order.get(profile, len(order)), profiles.index(profile)))
    return _matching


def _exploration_chain_enabled() -> bool:
    return (
        str(__import__("os").environ.get("NUVIO_BRAIN_EXPLORATION_CHAIN") or "").strip() == "1"
        and str(__import__("os").environ.get("NUVIO_BRAIN_PLANNER_MODE") or "").strip().casefold() != "learning"
    )


def _production_budget() -> dict[str, int]:
    current_policy = policy()
    production = current_policy.get("production") if isinstance(current_policy.get("production"), dict) else {}
    selected = production
    if _exploration_chain_enabled():
        raw = production.get("explorationChainBudget")
        if isinstance(raw, dict):
            selected = {**production, **raw}
    return {
        "maxMutationsPerProvider": int(selected.get("maxMutationsPerProvider") or 2),
        "maxRepeatedSignature": int(selected.get("maxRepeatedSignature") or 2),
        "maxGeneratedBytesPerProvider": int(selected.get("maxGeneratedBytesPerProvider") or 180000),
        "maxElapsedMsPerProvider": int(selected.get("maxElapsedMsPerProvider") or 45000),
    }


def _budget_error(candidate: dict[str, Any], plan_key: str, plan: dict[str, Any]) -> str | None:
    state = _public_state(candidate, plan_key)
    current_policy = policy()
    learning_mode = str(__import__("os").environ.get("NUVIO_BRAIN_PLANNER_MODE") or "").strip().casefold() == "learning"
    if learning_mode:
        deadline_raw = str(__import__("os").environ.get("NUVIO_BRAIN_DEADLINE_EPOCH_MS") or "").strip()
        if deadline_raw:
            try:
                if int(time.time() * 1000) >= int(deadline_raw):
                    return "brain_learning_time_budget_exhausted"
            except ValueError:
                pass
        return None

    budget = _production_budget()
    if state["mutationCount"] >= budget["maxMutationsPerProvider"]:
        return "brain_mutation_budget_exhausted"
    signature = str(plan.get("signature") or "")
    repeats = int((state.get("signatureCounts") or {}).get(signature) or 0) if signature else 0
    if repeats >= budget["maxRepeatedSignature"]:
        return "brain_repair_loop_detected"
    if state["generatedBytes"] >= budget["maxGeneratedBytesPerProvider"]:
        return "brain_generated_code_budget_exhausted"
    if state["elapsedMs"] >= budget["maxElapsedMsPerProvider"]:
        return "brain_time_budget_exhausted"
    return None


def _discard_generated_candidate(stage: Path, repaired: dict[str, Any] | None) -> None:
    if not isinstance(repaired, dict) or not repaired.get("local_path"):
        return
    path = (stage / str(repaired["local_path"])).resolve()
    root = (stage / "providers" / "runtime-repairs").resolve()
    try:
        path.relative_to(root)
    except ValueError:
        return
    path.unlink(missing_ok=True)


def _plan_snapshot(plan: dict[str, Any]) -> dict[str, Any]:
    """Freeze the causal planner decision attached to one concrete experiment."""
    return {
        "providerId": str(plan.get("providerId") or ""),
        "parentArtifactSha256": str(plan.get("parentArtifactSha256") or "").casefold(),
        "parentAuthority": str(plan.get("parentAuthority") or "").casefold(),
        "failureClass": str(plan.get("failureClass") or ""),
        "signature": str(plan.get("signature") or ""),
        "experimentVariant": max(0, int(plan.get("experimentVariant") or 0)),
        "experimentGeneration": max(1, int(plan.get("experimentGeneration") or 1)),
        "negativeMemoryMatches": max(0, int(plan.get("negativeMemoryMatches") or 0)),
        "positiveProgramFingerprint": str(plan.get("positiveProgramFingerprint") or "").casefold(),
        "strategyImplementationFingerprint": str(plan.get("strategyImplementationFingerprint") or "").casefold(),
        "llmAdvisorApplied": plan.get("llmAdvisorApplied") is True,
        "llmAdvisorStrategy": str(plan.get("llmAdvisorStrategy") or ""),
        "llmAdvisorProfile": str(plan.get("llmAdvisorProfile") or ""),
        "llmAdvisorSourceFailureClass": str(plan.get("llmAdvisorSourceFailureClass") or ""),
        "llmAdvisorFailureCompatibility": str(plan.get("llmAdvisorFailureCompatibility") or ""),
        "llmAdvisorExperimentFingerprint": str(plan.get("llmAdvisorExperimentFingerprint") or "").casefold(),
        "llmAdvisorGuidanceKind": str(plan.get("llmAdvisorGuidanceKind") or ""),
        "llmAdvisorExperiment": copy.deepcopy(plan.get("llmAdvisorExperiment") if isinstance(plan.get("llmAdvisorExperiment"), dict) else {}),
        "observedPipelineStage": str(plan.get("observedPipelineStage") or ""),
        "targetCategories": [
            str(value).strip().casefold()
            for value in (plan.get("targetCategories") or [])
            if str(value).strip().casefold() in {"movie", "tv", "anime"}
        ][:3],
        "censusStatus": str(plan.get("censusStatus") or ""),
        "capabilityStrategy": str(plan.get("capabilityStrategy") or ""),
        "action": str(plan.get("action") or ""),
        "allowedProfiles": [str(value) for value in plan.get("allowedProfiles") or [] if str(value)],
        # Bridge the source-first HTTP hypothesis selected by Node into the
        # exact-byte generator; this alone grants no proof or publication.
        "sameRunSourceProfileSelected": plan.get("sameRunSourceProfileSelected") is True,
        "sameRunSourceOrigin": (
            str(plan.get("sameRunSourceOrigin") or "")
            if plan.get("sameRunSourceProfileSelected") is True else ""
        ),
        "sameRunSourceProfile": (
            str(plan.get("sameRunSourceProfile") or "").strip().casefold()
            if plan.get("sameRunSourceProfileSelected") is True else ""
        ),
        "historicalStrategyProfile": str(plan.get("historicalStrategyProfile") or ""),
        "historicalStrategyCase": str(plan.get("historicalStrategyCase") or ""),
        # These fields are executable planner intent, not presentation metadata.
        # Dropping them makes the runtime recompute the final g5 family and
        # silently prevents post-exhaustion strategies from materializing.
        "forcePreferredRequested": str(plan.get("forcePreferredRequested") or ""),
        "forcePreferredSelected": plan.get("forcePreferredSelected") is True,
        "learningPreferredRequested": str(plan.get("learningPreferredRequested") or ""),
        "learningPreferredFailureClass": str(plan.get("learningPreferredFailureClass") or ""),
        "learningPreferredSelected": plan.get("learningPreferredSelected") is True,
        "learningPreferredFallbackProfile": str(plan.get("learningPreferredFallbackProfile") or ""),
        "learningPreferredFallbackSelected": plan.get("learningPreferredFallbackSelected") is True,
        "structuredExperiencePriorPresent": plan.get("structuredExperiencePriorPresent") is True,
        "structuredSearchTransitionGapEligible": plan.get("structuredSearchTransitionGapEligible") is True,
        "structuredExperiencePreferredProfile": str(plan.get("structuredExperiencePreferredProfile") or ""),
        "structuredExperiencePreferredSelected": plan.get("structuredExperiencePreferredSelected") is True,
        "derivedFailureClass": str(plan.get("derivedFailureClass") or ""),
        "learningCausalFailureRequested": str(plan.get("learningCausalFailureRequested") or ""),
        "learningCausalFailureApplied": plan.get("learningCausalFailureApplied") is True,
        "postExhaustionStrategyProfile": str(plan.get("postExhaustionStrategyProfile") or ""),
        # These remain inert until Node selected the exact source-child
        # successor; the generator uses them only to retain its player resolver.
        "crossWaveCausalReady": plan.get("crossWaveCausalReady") is True,
        "crossWaveCausalSelected": plan.get("crossWaveCausalSelected") is True,
        "crossWaveCausalProfile": str(plan.get("crossWaveCausalProfile") or ""),
        # Executable provenance: player successors must preserve the causal
        # source failure used by the planner. Without this, the generated
        # program silently loses its player-reaching resolver even though
        # Learning selected the right successor profile.
        "postExhaustionSourceFailureClass": (
            str(plan.get("postExhaustionSourceFailureClass") or "").strip().casefold()
            if isinstance(plan.get("postExhaustionSourceFailureClass"), str)
            and re.fullmatch(r"[a-z][a-z0-9_]{0,95}",
                            plan["postExhaustionSourceFailureClass"].strip().casefold())
            else ""
        ),
        "postExhaustionStrategyMethod": str(plan.get("postExhaustionStrategyMethod") or ""),
        "repairType": str(plan.get("repairType") or ""),
        "learningDisposition": str(plan.get("learningDisposition") or ""),
        "experimentGenerationLimit": max(0, int(plan.get("experimentGenerationLimit") or 0)),
        "strategyEscalated": plan.get("strategyEscalated") is True,
        "metaGapEscalated": plan.get("metaGapEscalated") is True,
        "baseExperimentExhausted": plan.get("baseExperimentExhausted") is True,
        "hypotheses": copy.deepcopy([row for row in plan.get("hypotheses") or [] if isinstance(row, dict)]),
    }


def wrap_create_repair_candidate(base_create: Callable[..., tuple[dict[str, Any] | None, str | None]]) -> Callable[..., tuple[dict[str, Any] | None, str | None]]:
    """Enforce strict production budgets while keeping Learning time-budgeted.

    Production remains bounded by mutation/size/time limits. Learning ignores
    those per-provider production limits and instead follows the global sandbox
    deadline, while duplicate/repeated experiments are still suppressed by
    cross-day negative memory.
    """
    def _create(stage: Path, candidate: dict[str, Any], profile_name: str, round_number: int):
        parent_key = str((candidate.get("runtime_repair") or {}).get("parent_key") or "")
        plan_key = parent_key or str(candidate.get("key") or "")
        plan = PLANS.get(plan_key) or {}
        if str(plan.get("action") or "") != "probe-targeted-repair":
            return None, "brain_not_repairing"
        allowed_profiles = {
            str(value).strip()
            for value in plan.get("allowedProfiles") or []
            if str(value).strip()
        }
        if profile_name not in allowed_profiles:
            return None, "brain_profile_contract_mismatch"
        learning_preferred = str(plan.get("learningPreferredRequested") or "").strip().casefold()
        # The installed-executor handoff is a one-shot replay authority. When the
        # planner says that preferred executor is selected, the mutation must be
        # exact. After an observed negative execution the planner may rotate to a
        # sibling; allowedProfiles remains the authority for that later attempt.
        if (
            learning_preferred
            and plan.get("learningPreferredSelected") is True
            and str(profile_name).strip().casefold() != learning_preferred
        ):
            return None, "brain_learning_preferred_strategy_contract_mismatch"
        error = _budget_error(candidate, plan_key, plan)
        if error:
            return None, error

        state = _ensure_state(candidate, plan_key)
        signature = str(plan.get("signature") or plan.get("failureClass") or "unknown_failure")
        state["mutationCount"] = int(state.get("mutationCount") or 0) + 1
        signature_counts = state.setdefault("signatureCounts", {})
        signature_counts[signature] = int(signature_counts.get(signature) or 0) + 1

        plan_snapshot = _plan_snapshot(plan)
        # Mutate only metadata on the in-memory sandbox parent so a failed
        # candidate generation still carries the exact causal plan that caused
        # the attempt. A later exploration replan must not rewrite this round's
        # historical attribution.
        candidate["brain_repair_plan"] = copy.deepcopy(plan_snapshot)
        candidate_for_create = copy.deepcopy(candidate)
        candidate_for_create["brain_repair_plan"] = copy.deepcopy(plan_snapshot)
        repaired, create_error = base_create(stage, candidate_for_create, profile_name, round_number)
        if not isinstance(repaired, dict):
            return repaired, create_error
        repaired["brain_repair_plan"] = copy.deepcopy(plan_snapshot)

        parent_bytes = max(0, int(candidate.get("bytes") or 0))
        repaired_bytes = max(0, int(repaired.get("bytes") or 0))
        generated_delta = max(0, repaired_bytes - parent_bytes)
        state["generatedBytes"] = int(state.get("generatedBytes") or 0) + generated_delta

        learning_mode = str(__import__("os").environ.get("NUVIO_BRAIN_PLANNER_MODE") or "").strip().casefold() == "learning"
        if not learning_mode:
            budget = _production_budget()
            if int(state["generatedBytes"]) > budget["maxGeneratedBytesPerProvider"]:
                _discard_generated_candidate(stage, repaired)
                return None, "brain_generated_code_budget_exhausted"
            if _public_state(candidate, plan_key)["elapsedMs"] > budget["maxElapsedMsPerProvider"]:
                _discard_generated_candidate(stage, repaired)
                return None, "brain_time_budget_exhausted"
        return repaired, create_error
    return _create


def learned_skill_id(plan: dict[str, Any], profile: str) -> str:
    """Scope newly learned skills to the causal capability family when known."""
    failure_class = _clip_text(plan.get("failureClass") or "unknown_failure", 96)
    profile_name = _clip_text(profile, 96)
    strategy = _clip_text(plan.get("capabilityStrategy"), 96).casefold()
    if strategy and strategy not in {"unknown", "none", "not-applicable"}:
        return f"{failure_class}:{profile_name}:family:{strategy}"
    return f"{failure_class}:{profile_name}"


def annotate_and_learn(output_dir: Path, mode: str) -> dict[str, Any]:
    report_path = output_dir / "repair-report.json"
    report = _load_json(report_path, {})
    harness_differential_providers = {
        str(value or "").strip().casefold().replace("_", "-")
        for value in report.get("harnessDifferentialProviders") or []
        if str(value or "").strip()
    }

    def harness_differential_plan(plan: dict[str, Any]) -> bool:
        provider = str(plan.get("providerId") or "").strip().casefold().replace("_", "-")
        return bool(provider and provider in harness_differential_providers)

    learning_mode = str(mode).casefold() == "learning"
    current_policy = policy()
    production = current_policy.get("production") if isinstance(current_policy.get("production"), dict) else {}
    learn_from_validated_repair = production.get("learningOnValidatedRepair") is True
    validated_repair_mode = str(mode).casefold() == "deep"
    record_skill_memory = learning_mode or (learn_from_validated_repair and validated_repair_mode)
    config = _load_json(OVERRIDES_PATH, {}) if record_skill_memory else {}
    runtime = config.setdefault("runtime_repair", {}) if record_skill_memory else {}
    skills = runtime.setdefault("learned_skills", {}) if record_skill_memory else {}
    if record_skill_memory and not isinstance(skills, dict):
        skills = {}
        runtime["learned_skills"] = skills
    maturity = current_policy.get("skillMaturity") or {}
    memory_policy = production.get("negativeExperimentMemory") if isinstance(production.get("negativeExperimentMemory"), dict) else {}
    # Learning negative memory is a read-only cross-lane overlay. Canonical
    # Repair writes must start from canonical Repair memory only; otherwise one
    # Fast run copies the entire Learning ledger into automation/brain-repair-memory.json.
    memory = repair_memory(include_learning_overlay=False)
    memory_entries = memory.setdefault("entries", [])
    max_memory_entries = max(1, int(memory_policy.get("maxEntries") or 1000))

    def persist_execution_frontier(mem: dict[str, Any], event: dict[str, Any]) -> None:
        """Persist bounded causal telemetry from the exact executed child.

        Deep already sanitized network observations before attaching them to an
        event. Re-sanitize at this durable-memory boundary so URLs, headers,
        bodies, cookies and tokens can never cross phases even if a malformed
        caller supplies extra fields.
        """
        def metric(name: str) -> int:
            try:
                return max(0, min(10000, int(event.get(name) or 0)))
            except (TypeError, ValueError, OverflowError):
                return 0

        summary = sanitize_network_execution_summary(event.get("network_execution"))
        delta = sanitize_network_execution_delta(event.get("network_execution_delta"))
        if "providerRequestCount" in summary:
            mem["networkExecutionSummary"] = summary
        if "providerRequestDelta" in delta:
            mem["networkExecutionDelta"] = delta
        causal_exercise = strategy_causal_exercise_observed(
            event.get("profile") or mem.get("profile"),
            summary,
            delta,
            failure_class=mem.get("failureClass"),
        )
        if isinstance(causal_exercise, bool):
            mem["causalExerciseObserved"] = causal_exercise

        evidence = {
            "streamsReturnedBefore": metric("streams_returned_before"),
            "streamsReturnedAfter": metric("streams_returned_after"),
            "streamsPlayableBefore": metric("streams_playable_before"),
            "streamsPlayableAfter": metric("streams_playable_after"),
            "identityContradictionsBefore": metric("identity_contradictions_before"),
            "identityContradictionsAfter": metric("identity_contradictions_after"),
            "explorationReason": _clip_text(event.get("exploration_reason"), 120),
        }
        if any(
            evidence[key] > 0
            for key in (
                "streamsReturnedBefore", "streamsReturnedAfter",
                "streamsPlayableBefore", "streamsPlayableAfter",
                "identityContradictionsBefore", "identityContradictionsAfter",
            )
        ) or evidence["explorationReason"]:
            mem["lastExecutionEvidence"] = evidence
        run_id = str(__import__("os").environ.get("GITHUB_RUN_ID") or "").strip()
        if run_id.isdigit():
            mem["lastObservedRunId"] = int(run_id)
        mem["lastObservedAt"] = __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc
        ).isoformat()

    def memory_entry(plan: dict[str, Any], profile: str) -> dict[str, Any]:
        provider_id = str(plan.get("providerId") or "").strip().casefold()
        signature = str(plan.get("signature") or "").strip()
        failure_class = str(plan.get("failureClass") or "").strip()
        positive_program_fingerprint = str(
            plan.get("positiveProgramFingerprint") or ""
        ).strip().casefold()
        strategy_implementation_fingerprint = str(
            plan.get("strategyImplementationFingerprint") or ""
        ).strip().casefold()
        llm_experiment_fingerprint = str(
            plan.get("llmAdvisorExperimentFingerprint") or ""
        ).strip().casefold()
        llm_experiment = validated_public_or_empty(
            plan.get("llmAdvisorExperiment"), llm_experiment_fingerprint
        )
        for row in memory_entries:
            if not isinstance(row, dict):
                continue
            if (
                str(row.get("providerId") or "").casefold() == provider_id
                and str(row.get("parentArtifactSha256") or "").casefold() == str(plan.get("parentArtifactSha256") or "").casefold()
                and str(row.get("parentAuthority") or "").casefold() == str(plan.get("parentAuthority") or "").casefold()
                and str(row.get("signature") or "") == signature
                and str(row.get("profile") or "") == profile
                and str(row.get("positiveProgramFingerprint") or "").casefold() == positive_program_fingerprint
                and str(row.get("strategyImplementationFingerprint") or "").casefold() == strategy_implementation_fingerprint
                and str(row.get("llmAdvisorExperimentFingerprint") or "").casefold() == llm_experiment_fingerprint
                and int(row.get("experimentVariant") or 0) == max(0, int(plan.get("experimentVariant") or 0))
                and max(1, int(row.get("experimentGeneration") or 1)) == max(1, int(plan.get("experimentGeneration") or 1))
            ):
                if llm_experiment:
                    row["llmAdvisorExperiment"] = copy.deepcopy(llm_experiment)
                return row
        row = {
            "providerId": provider_id,
            "providerVersion": "*",
            "parentArtifactSha256": str(plan.get("parentArtifactSha256") or "").casefold(),
            "parentAuthority": str(plan.get("parentAuthority") or "").casefold(),
            "failureClass": failure_class,
            "signature": signature,
            "profile": profile,
            "positiveProgramFingerprint": positive_program_fingerprint,
            "strategyImplementationFingerprint": strategy_implementation_fingerprint,
            "llmAdvisorExperimentFingerprint": llm_experiment_fingerprint,
            "llmAdvisorExperiment": copy.deepcopy(llm_experiment),
            "llmAdvisorGuidanceKind": str(
                plan.get("llmAdvisorGuidanceKind") or ""
            ).strip().casefold(),
            "llmAdvisorMetaGapGeneration": max(
                0, int(plan.get("llmAdvisorMetaGapGeneration") or 0)
            ),
            "experimentVariant": max(0, int(plan.get("experimentVariant") or 0)),
            "experimentGeneration": max(1, int(plan.get("experimentGeneration") or 1)),
            "capabilityStrategy": str(plan.get("capabilityStrategy") or "").casefold(),
            "observedPipelineStage": str(plan.get("observedPipelineStage") or "").casefold(),
            "failures": 0,
            "consecutiveFailures": 0,
            "successes": 0,
        }
        memory_entries.append(row)
        return row

    def event_plan(event: dict[str, Any], parent_key: str) -> dict[str, Any]:
        """Prefer immutable per-attempt causal metadata over mutable PLANS."""
        snapshot = event.get("brain_plan") if isinstance(event.get("brain_plan"), dict) else {}
        plan = copy.deepcopy(snapshot) if snapshot else copy.deepcopy(PLANS.get(parent_key) or {})
        if not plan.get("providerId"):
            fallback = PLANS.get(parent_key) or {}
            plan["providerId"] = str(fallback.get("providerId") or parent_key.split(":")[-1]).casefold()
        return plan

    accepted_count = 0
    negative_experiment_events = 0
    if record_skill_memory:
        for round_row in report.get("rounds") or []:
            attempts_by_parent: dict[str, list[dict[str, Any]]] = {}
            for attempt in round_row.get("attempts") or []:
                if isinstance(attempt, dict):
                    attempts_by_parent.setdefault(str(attempt.get("parent_key") or ""), []).append(attempt)
            for accepted in round_row.get("accepted") or []:
                if not isinstance(accepted, dict):
                    continue
                parent_key = str(accepted.get("parent_key") or "")
                plan = event_plan(accepted, parent_key)
                if provisional_accepted_event(accepted):
                    # Keep this observed hypothesis for future Brain replay,
                    # but never create a validated learned skill or success.
                    profile = str(accepted.get("profile") or "")
                    if memory_policy.get("enabled") is True and profile:
                        mem = memory_entry(plan, profile)
                        mem["progresses"] = int(mem.get("progresses") or 0) + 1
                        mem["lastOutcome"] = "provisional_quick_candidate_unverified"
                        mem["lastReason"] = _clip_text(accepted.get("reason"), 160)
                        mem["executionObserved"] = True
                        persist_execution_frontier(mem, accepted)
                    continue
                provider_id = str(plan.get("providerId") or parent_key.split(":")[-1]).casefold()
                profile = str(accepted.get("profile") or "")
                if not profile:
                    generated = [row for row in attempts_by_parent.get(parent_key, []) if row.get("status") == "generated" and row.get("profile")]
                    if generated:
                        profile = str(generated[0]["profile"])
                failure_class = str(plan.get("failureClass") or "unknown_failure")
                if not profile or failure_class in {"healthy", "identity_mismatch"}:
                    continue
                skill_id = learned_skill_id(plan, profile)
                skill = skills.setdefault(skill_id, {
                    "id": skill_id,
                    "failureClass": failure_class,
                    "profile": profile,
                    "actions": [f"reproduce and evaluate validated {profile} strategy for {failure_class}"],
                    "capabilities": sorted({cap for hyp in plan.get("hypotheses") or [] for cap in hyp.get("capabilities") or []}),
                    "providers": [],
                    "signatures": [],
                    "capabilityStrategies": [],
                    "observedPipelineStages": [],
                    "successBySignature": {},
                    "failureBySignature": {},
                    "successCount": 0,
                    "failureCount": 0,
                    "validated": True,
                })
                providers = {str(value).casefold() for value in skill.get("providers") or [] if str(value)}
                if provider_id:
                    providers.add(provider_id)
                signature = str(plan.get("signature") or "").strip()
                strategy = str(plan.get("capabilityStrategy") or "").strip().casefold()
                observed_stage = str(plan.get("observedPipelineStage") or "").strip().casefold()
                signatures = {str(value) for value in skill.get("signatures") or [] if str(value)}
                strategies = {str(value).casefold() for value in skill.get("capabilityStrategies") or [] if str(value)}
                stages = {str(value).casefold() for value in skill.get("observedPipelineStages") or [] if str(value)}
                if signature:
                    signatures.add(signature)
                if strategy:
                    strategies.add(strategy)
                if observed_stage:
                    stages.add(observed_stage)
                skill["providers"] = sorted(providers)
                skill["signatures"] = sorted(signatures)
                skill["capabilityStrategies"] = sorted(strategies)
                skill["observedPipelineStages"] = sorted(stages)
                if signature:
                    per_signature = skill.setdefault("successBySignature", {})
                    if not isinstance(per_signature, dict):
                        per_signature = {}
                        skill["successBySignature"] = per_signature
                    per_signature[signature] = int(per_signature.get(signature) or 0) + 1
                skill["successCount"] = int(skill.get("successCount") or 0) + 1
                skill["lastValidatedMode"] = mode
                skill["lastValidatedProvider"] = provider_id or None
                successes = int(skill["successCount"])
                failures = int(skill.get("failureCount") or 0)
                confidence = successes / max(1, successes + failures)
                trusted = (
                    successes >= int(maturity.get("trustedSuccesses") or 3)
                    and len(providers) >= int(maturity.get("trustedProviders") or 2)
                    and confidence >= float(maturity.get("minimumConfidence") or 0.8)
                )
                skill["confidence"] = round(confidence, 4)
                skill["maturity"] = "trusted" if trusted else ("candidate" if successes >= int(maturity.get("candidateSuccesses") or 2) else "experimental")
                skill["autoApply"] = False
                skill["proposalEligible"] = trusted
                if memory_policy.get("enabled") is True and profile:
                    mem = memory_entry(plan, profile)
                    mem["successes"] = int(mem.get("successes") or 0) + 1
                    mem["consecutiveFailures"] = 0
                    mem["lastOutcome"] = "accepted"
                    mem["executionObserved"] = True
                    persist_execution_frontier(mem, accepted)
                accepted_count += 1

        # A planner-selected profile can also be structurally unavailable on
        # the current bytes: matching_profiles() then yields no attempt at all.
        # That is still a bounded failed experiment, not "no evidence". Record
        # the missing planned profile so the next wave rotates instead of
        # pinning Showbox/Yflix-style cases to variant 0 forever.
        if memory_policy.get("enabled") is True:
            attempted_profiles_by_parent: dict[str, set[str]] = {}
            for round_row in report.get("rounds") or []:
                for attempt in round_row.get("attempts") or []:
                    if not isinstance(attempt, dict):
                        continue
                    parent_key = str(attempt.get("parent_key") or "")
                    profile = str(attempt.get("profile") or "")
                    if parent_key and profile:
                        attempted_profiles_by_parent.setdefault(parent_key, set()).add(profile)
            for parent_key, plan in PLANS.items():
                if not isinstance(plan, dict):
                    continue
                if harness_differential_plan(plan):
                    continue
                if str(plan.get("action") or "") != "probe-targeted-repair":
                    continue
                attempted = attempted_profiles_by_parent.get(str(parent_key), set())
                for profile in {
                    str(value) for value in plan.get("allowedProfiles") or []
                    if str(value).strip()
                }:
                    if profile in attempted:
                        continue
                    mem = memory_entry(plan, profile)
                    mem["failures"] = int(mem.get("failures") or 0) + 1
                    mem["consecutiveFailures"] = int(mem.get("consecutiveFailures") or 0) + 1
                    mem["lastOutcome"] = "profile_unavailable"
                    mem["lastReason"] = "planned_profile_not_applicable_to_current_bytes"
                    mem["executionObserved"] = False
                    negative_experiment_events += 1

        # Candidate-generation failures are real negative experiments too.
        # If matching selected a repair profile but create_repair_candidate()
        # could not produce executable bytes, record that bounded hypothesis as
        # failed so the next wave rotates instead of retrying variant 0 forever.
        for round_row in report.get("rounds") or []:
            for attempt in round_row.get("attempts") or []:
                if not isinstance(attempt, dict) or str(attempt.get("status") or "") != "not_generated":
                    continue
                parent_key = str(attempt.get("parent_key") or "")
                plan = event_plan(attempt, parent_key)
                if harness_differential_plan(plan):
                    continue
                profile = str(attempt.get("profile") or "")
                if memory_policy.get("enabled") is not True or not profile:
                    continue
                mem = memory_entry(plan, profile)
                mem["failures"] = int(mem.get("failures") or 0) + 1
                mem["consecutiveFailures"] = int(mem.get("consecutiveFailures") or 0) + 1
                mem["lastOutcome"] = "not_generated"
                mem["lastReason"] = _clip_text(attempt.get("reason"), 160)
                # No candidate bytes were materialized, so this is a generation
                # attempt, not an executed negative. The planner can still
                # suppress re-generation for the same exact implementation.
                mem["generationAttemptObserved"] = True
                mem["executionObserved"] = False
                negative_experiment_events += 1

        # Sandbox progress is deliberately non-publishable. If a bounded Deep
        # invocation ends without any accepted repair for that provider, every
        # exploration strategy consumed on the path must still become durable
        # experiment memory. Otherwise the next outer wave restages published
        # bytes, forgets that the strategy already plateaued below the strict
        # playable gate, and regenerates the exact same candidate forever.
        #
        # Do not penalize exploration steps that led to an accepted repair in
        # this same invocation: those were useful causal stepping stones.
        accepted_parent_keys = {
            str(accepted.get("parent_key") or "")
            for round_row in report.get("rounds") or []
            for accepted in round_row.get("accepted") or []
            if isinstance(accepted, dict)
            and durable_accepted_event(accepted)
            and str(accepted.get("parent_key") or "")
        }
        if memory_policy.get("enabled") is True:
            for round_row in report.get("rounds") or []:
                for progress in round_row.get("exploration_progress") or []:
                    if not isinstance(progress, dict):
                        continue
                    parent_key = str(progress.get("parent_key") or "")
                    if not parent_key or parent_key in accepted_parent_keys:
                        continue
                    plan = event_plan(progress, parent_key)
                    if harness_differential_plan(plan):
                        continue
                    profile = str(progress.get("profile") or "")
                    if not profile:
                        continue
                    mem = memory_entry(plan, profile)
                    mem["lastOutcome"] = "exploration_progress_nonpublishable"
                    mem["lastReason"] = _clip_text(progress.get("reason"), 160)
                    mem["executionObserved"] = True
                    persist_execution_frontier(mem, progress)
                    if not repair_negative_memory_causal_qualified(mem):
                        # Genuine JS execution, but its intended request was
                        # never emitted: record the observation, not a failure.
                        continue
                    mem["failures"] = int(mem.get("failures") or 0) + 1
                    mem["consecutiveFailures"] = int(mem.get("consecutiveFailures") or 0) + 1
                    mem["progresses"] = int(mem.get("progresses") or 0) + 1
                    negative_experiment_events += 1

        for round_row in report.get("rounds") or []:
            for rejected in round_row.get("rejected") or []:
                if not isinstance(rejected, dict):
                    continue
                parent_key = str(rejected.get("parent_key") or "")
                plan = event_plan(rejected, parent_key)
                if harness_differential_plan(plan):
                    continue
                profile = str(rejected.get("profile") or "")
                if not profile:
                    repair_key = str(rejected.get("repair_key") or "")
                    candidates = [
                        row for row in round_row.get("attempts") or []
                        if isinstance(row, dict)
                        and str(row.get("parent_key") or "") == parent_key
                        and str(row.get("profile") or "")
                        and (not repair_key or str(row.get("repair_key") or "") == repair_key)
                    ]
                    if candidates:
                        profile = str(candidates[0].get("profile") or "")
                failure_class = str(plan.get("failureClass") or "")
                if memory_policy.get("enabled") is True and profile:
                    mem = memory_entry(plan, profile)
                    mem["lastOutcome"] = "rejected"
                    mem["lastReason"] = _clip_text(rejected.get("reason"), 160)
                    mem["executionObserved"] = True
                    persist_execution_frontier(mem, rejected)
                    if not repair_negative_memory_causal_qualified(mem):
                        # Do not poison negative memory or learned-skill scores:
                        # no role-specific execution, even if requests grew.
                        continue
                    mem["failures"] = int(mem.get("failures") or 0) + 1
                    mem["consecutiveFailures"] = int(mem.get("consecutiveFailures") or 0) + 1
                    negative_experiment_events += 1
                skill_id = learned_skill_id(plan, profile)
                skill = skills.get(skill_id)
                if not isinstance(skill, dict) or not profile:
                    continue
                skill["failureCount"] = int(skill.get("failureCount") or 0) + 1
                signature = str(plan.get("signature") or "").strip()
                if signature:
                    per_signature = skill.setdefault("failureBySignature", {})
                    if not isinstance(per_signature, dict):
                        per_signature = {}
                        skill["failureBySignature"] = per_signature
                    per_signature[signature] = int(per_signature.get(signature) or 0) + 1
                successes = int(skill.get("successCount") or 0)
                failures = int(skill["failureCount"])
                skill["confidence"] = round(successes / max(1, successes + failures), 4)
                if skill["confidence"] < float(maturity.get("minimumConfidence") or 0.8):
                    skill["autoApply"] = False
                    if skill.get("maturity") == "trusted":
                        skill["maturity"] = "candidate"

    brain_versions = [int(row.get("brainVersion") or 0) for row in PLANS.values() if isinstance(row, dict)]
    if record_skill_memory:
        runtime["brain"] = {
            "name": str((policy().get("identity") or {}).get("name") or "NiakVIO Brain"),
            "controlPlaneVersion": max(brain_versions, default=0),
            "learningOnValidatedRepair": learn_from_validated_repair,
            "lastMode": mode,
            "fallbackPolicy": "lkg_only_after_repair_budget",
            "coreMutationPolicy": "proposal_only",
        }
        _write_json(OVERRIDES_PATH, config)
        if memory_policy.get("enabled") is True:
            memory["schemaVersion"] = 1
            memory["entries"] = select_bounded_negative_memory(
                memory_entries,
                limit=max_memory_entries,
                minimum_per_provider=12,
            )
            REPAIR_MEMORY_PATH.parent.mkdir(parents=True, exist_ok=True)
            _write_json(REPAIR_MEMORY_PATH, memory)

    sanitized_plans = {
        key: {
            "providerId": row.get("providerId"),
            "parentArtifactSha256": row.get("parentArtifactSha256"),
            "parentAuthority": row.get("parentAuthority"),
            "failureClass": row.get("failureClass"),
            "brainVersion": row.get("brainVersion"),
            "signature": row.get("signature"), "action": row.get("action"),
            "exitReason": row.get("exitReason"),
            "repairScope": row.get("repairScope"),
            "repairType": row.get("repairType"),
            "learningDisposition": row.get("learningDisposition"),
            "experimentVariant": row.get("experimentVariant"),
            "experimentGeneration": row.get("experimentGeneration"),
            "experimentVariantCount": row.get("experimentVariantCount"),
            "baseExperimentExhausted": row.get("baseExperimentExhausted") is True,
            "experimentExhausted": row.get("experimentExhausted") is True,
            "strategyEscalated": row.get("strategyEscalated") is True,
            "explorationChainEnabled": row.get("explorationChainEnabled") is True,
            "explorationModeEnabled": row.get("explorationModeEnabled") is True,
            "postExhaustionCandidateProfiles": [
                str(value) for value in row.get("postExhaustionCandidateProfiles") or [] if str(value)
            ][:24],
            "negativeMemoryMatches": row.get("negativeMemoryMatches"),
            "llmAdvisorApplied": row.get("llmAdvisorApplied") is True,
            "llmAdvisorRescue": row.get("llmAdvisorRescue") is True,
            "providerPositiveProgramReplay": row.get("providerPositiveProgramReplay") is True,
            "providerPositiveProgramProductionRescue": row.get("providerPositiveProgramProductionRescue") is True,
            "forcePreferredRequested": row.get("forcePreferredRequested"),
            "forcePreferredSelected": row.get("forcePreferredSelected") is True,
            "learningPreferredRequested": row.get("learningPreferredRequested"),
            "learningPreferredFailureClass": row.get("learningPreferredFailureClass"),
            "learningPreferredSelected": row.get("learningPreferredSelected") is True,
            "derivedFailureClass": row.get("derivedFailureClass"),
            "learningCausalFailureRequested": row.get("learningCausalFailureRequested"),
            "learningCausalFailureApplied": row.get("learningCausalFailureApplied") is True,
            "postExhaustionStrategyProfile": row.get("postExhaustionStrategyProfile"),
            "postExhaustionStrategyMethod": row.get("postExhaustionStrategyMethod"),
            "postExhaustionSourceFailureClass": row.get("postExhaustionSourceFailureClass"),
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
            "positiveProgramFingerprint": row.get("positiveProgramFingerprint"),
            "strategyImplementationFingerprint": row.get("strategyImplementationFingerprint"),
            "censusStatus": row.get("censusStatus"),
            "censusPriorApplied": row.get("censusPriorApplied"),
            "hypotheses": [
                {
                    "id": hyp.get("id"),
                    "profile": hyp.get("profile"),
                    "learned": hyp.get("learned") is True,
                    "maturity": hyp.get("maturity"),
                    "transferScore": hyp.get("transferScore"),
                    "confidence": hyp.get("confidence"),
                }
                for hyp in row.get("hypotheses") or []
                if isinstance(hyp, dict)
            ],
            "allowedProfiles": row.get("allowedProfiles") or [],
            "plannerErrorClass": row.get("plannerErrorClass"),
        }
        for key, row in sorted(PLANS.items())
    }
    report["brain"] = {
        "name": str((policy().get("identity") or {}).get("name") or "NiakVIO Brain"),
        "mode": mode,
        "plans": sanitized_plans,
        "budgetState": runtime_state_snapshot(),
        "learnedEvents": accepted_count if record_skill_memory else 0,
        "negativeExperimentEvents": negative_experiment_events if record_skill_memory else 0,
        "learningExecuted": learning_mode,
        "validatedRepairLearningExecuted": bool(record_skill_memory and not learning_mode),
        "learningLane": "independent_daily_lab" if learning_mode else ("validated_repair_skill_memory" if record_skill_memory else "none"),
        "harnessDifferentialProviders": sorted(harness_differential_providers),
        "queuedForLearning": sorted({
            str(row.get("providerId") or key)
            for key, row in PLANS.items()
            if (
                isinstance(row, dict)
                and str(row.get("repairScope") or "") in {"learning", "deferred"}
                and str(row.get("providerId") or key).strip().casefold().replace("_", "-")
                not in harness_differential_providers
            )
        }),
        "privacy": "sanitized-no-raw-endpoints-tokens-header-values-private-notes",
    }
    _write_json(report_path, report)
    return report["brain"]
