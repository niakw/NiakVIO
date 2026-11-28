#!/usr/bin/env python3
"""Deterministic meta-gap strategy synthesis for NiakVIO Brain.

This layer never mutates provider/publication bytes. It converts current
repair debt plus negative experiment memory into one novel bounded advisor
experiment per provider. The ordinary Brain sandbox/current-byte/identity/
playback/non-regression gates remain authoritative.
"""
from __future__ import annotations

import copy
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from brain_llm_experiment import (
    fingerprint as experiment_fingerprint,
    validated_public_or_empty,
)
from brain_observation_memory import observation_timestamp

ROOT = Path(__file__).resolve().parents[2]
CENSUS = ROOT / "automation" / "provider-census-status.json"
MEMORY = ROOT / "automation" / "brain-repair-memory.json"

PUBLIC_KEYS = {
    "routePolicy", "recipePolicy", "roleOrder", "terminalOnly", "aliasSearch",
    "responseSalvage", "documentRequestMining", "sessionBootstrap", "maxDepth",
    "maxPages", "maxEmbeds", "maxRecipePasses",
}

# The executor remains one of the already-sandboxed advisor profiles.
# Novelty comes from a never-tried experiment composition, not arbitrary code.
FAILURE_EXECUTORS: dict[str, tuple[str, str]] = {
    "provider_transport_gap": (
        "provider_origin_failover_v1",
        "meta-gap-provider-transport-composition",
    ),
    "transport_blocked": (
        "provider_origin_failover_v1",
        "meta-gap-provider-transport-composition",
    ),
    "route_proven_gap": (
        "proven_route_terminal_traversal_v1",
        "meta-gap-route-transition-composition",
    ),
    "search_gap": (
        "search_contract_inference_v1",
        "meta-gap-search-contract-composition",
    ),
    "content_identity_gap": (
        "identity_alias_search_traversal_v1",
        "meta-gap-content-identity-composition",
    ),
    "chain_terminal_gap": (
        "chain_terminal_extractor_v1",
        "meta-gap-terminal-media-composition",
    ),
    "media_extraction_gap": (
        "player_media_extractor_v1",
        "meta-gap-terminal-media-composition",
    ),
    "variant_coverage_gap": (
        "player_media_extractor_v1",
        "meta-gap-variant-enumeration-composition",
    ),
    "candidate_replay_gap": (
        "retained_candidate_replay_v1",
        "meta-gap-candidate-replay-composition",
    ),
    "playback_context_gap": (
        "player_media_extractor_v1",
        "meta-gap-playback-context-composition",
    ),
    "unknown_failure": (
        "adaptive_runtime_recovery",
        "meta-gap-unknown-runtime-composition",
    ),
}

# A meta-gap is not solved by trying unbounded parameter permutations of one
# executor. After a bounded number of executed fingerprints fail (or make only
# non-publishable progress), rotate to another already-sandboxed executor in
# the same broad causal family. Publication authority remains unchanged.
MAX_EXECUTED_EXPERIMENTS_PER_EXECUTOR = 3

# Failure labels may legitimately drift between census and current sandbox
# observation while still describing the same causal layer. Executor rotation
# memory follows that causal family so three real failures under transport do
# not look "untried" again when the same provider is labelled route-proven.
# This affects hypothesis ordering only; strict acceptance still uses the exact
# current failure/category/playback evidence.
FAILURE_CAUSAL_FAMILIES: dict[str, str] = {
    "provider_transport_gap": "route-terminal",
    "transport_blocked": "route-terminal",
    "route_proven_gap": "route-terminal",
    "search_gap": "route-terminal",
    "content_identity_gap": "content-identity",
    "chain_terminal_gap": "terminal-media",
    "media_extraction_gap": "terminal-media",
    "variant_coverage_gap": "terminal-media",
    "playback_context_gap": "terminal-media",
    "candidate_replay_gap": "candidate-replay",
    "unknown_failure": "unknown",
}


def _failure_family(value: object) -> str:
    failure = _canon(value)
    return FAILURE_CAUSAL_FAMILIES.get(failure, failure)


FAILURE_EXECUTOR_ROTATIONS: dict[str, tuple[tuple[str, str], ...]] = {
    "provider_transport_gap": (
        FAILURE_EXECUTORS["provider_transport_gap"],
        ("search_contract_inference_v1", "meta-gap-search-contract-fallback"),
        ("proven_route_terminal_traversal_v1", "meta-gap-route-terminal-fallback"),
        ("adaptive_runtime_recovery", "meta-gap-adaptive-runtime-fallback"),
    ),
    "transport_blocked": (
        FAILURE_EXECUTORS["transport_blocked"],
        ("search_contract_inference_v1", "meta-gap-search-contract-fallback"),
        ("proven_route_terminal_traversal_v1", "meta-gap-route-terminal-fallback"),
        ("adaptive_runtime_recovery", "meta-gap-adaptive-runtime-fallback"),
    ),
    "route_proven_gap": (
        FAILURE_EXECUTORS["route_proven_gap"],
        ("search_contract_inference_v1", "meta-gap-search-contract-fallback"),
        ("provider_origin_failover_v1", "meta-gap-origin-fallback"),
        ("adaptive_runtime_recovery", "meta-gap-adaptive-runtime-fallback"),
    ),
    "search_gap": (
        FAILURE_EXECUTORS["search_gap"],
        ("proven_route_terminal_traversal_v1", "meta-gap-route-terminal-fallback"),
        ("provider_origin_failover_v1", "meta-gap-origin-fallback"),
        ("adaptive_runtime_recovery", "meta-gap-adaptive-runtime-fallback"),
    ),
    "content_identity_gap": (
        FAILURE_EXECUTORS["content_identity_gap"],
        ("search_contract_inference_v1", "meta-gap-search-contract-fallback"),
        ("proven_route_terminal_traversal_v1", "meta-gap-route-terminal-fallback"),
        ("adaptive_runtime_recovery", "meta-gap-adaptive-runtime-fallback"),
    ),
    "chain_terminal_gap": (
        FAILURE_EXECUTORS["chain_terminal_gap"],
        ("player_media_extractor_v1", "meta-gap-player-media-fallback"),
        ("proven_route_terminal_traversal_v1", "meta-gap-route-terminal-fallback"),
        ("adaptive_runtime_recovery", "meta-gap-adaptive-runtime-fallback"),
    ),
    "media_extraction_gap": (
        FAILURE_EXECUTORS["media_extraction_gap"],
        ("chain_terminal_extractor_v1", "meta-gap-chain-terminal-fallback"),
        ("proven_route_terminal_traversal_v1", "meta-gap-route-terminal-fallback"),
        ("adaptive_runtime_recovery", "meta-gap-adaptive-runtime-fallback"),
    ),
    "variant_coverage_gap": (
        FAILURE_EXECUTORS["variant_coverage_gap"],
        ("chain_terminal_extractor_v1", "meta-gap-chain-terminal-fallback"),
        ("proven_route_terminal_traversal_v1", "meta-gap-route-terminal-fallback"),
        ("adaptive_runtime_recovery", "meta-gap-adaptive-runtime-fallback"),
    ),
    "playback_context_gap": (
        FAILURE_EXECUTORS["playback_context_gap"],
        ("chain_terminal_extractor_v1", "meta-gap-chain-terminal-fallback"),
        ("proven_route_terminal_traversal_v1", "meta-gap-route-terminal-fallback"),
        ("adaptive_runtime_recovery", "meta-gap-adaptive-runtime-fallback"),
    ),
    "candidate_replay_gap": (
        FAILURE_EXECUTORS["candidate_replay_gap"],
        ("player_media_extractor_v1", "meta-gap-player-media-fallback"),
        ("proven_route_terminal_traversal_v1", "meta-gap-route-terminal-fallback"),
        ("adaptive_runtime_recovery", "meta-gap-adaptive-runtime-fallback"),
    ),
    "unknown_failure": (
        FAILURE_EXECUTORS["unknown_failure"],
        ("search_contract_inference_v1", "meta-gap-search-contract-fallback"),
        ("proven_route_terminal_traversal_v1", "meta-gap-route-terminal-fallback"),
    ),
}

BASE_EXPERIMENTS: dict[str, dict[str, Any]] = {
    "provider_transport_gap": {
        "routePolicy": "owned_plus_peer",
        "recipePolicy": "current_plus_provider",
        "roleOrder": ["api", "detail", "search", "player", "source", "episode", "other"],
        "terminalOnly": False,
        "aliasSearch": False,
        "responseSalvage": True,
        "documentRequestMining": True,
        "sessionBootstrap": True,
        "maxDepth": 4,
        "maxPages": 18,
        "maxEmbeds": 16,
        "maxRecipePasses": 5,
    },
    "route_proven_gap": {
        "routePolicy": "owned_plus_peer_generic",
        "recipePolicy": "current_plus_provider_peer",
        "roleOrder": ["search", "detail", "api", "episode", "player", "source", "other"],
        "terminalOnly": False,
        "aliasSearch": True,
        "responseSalvage": True,
        "documentRequestMining": True,
        "sessionBootstrap": False,
        "maxDepth": 5,
        "maxPages": 30,
        "maxEmbeds": 24,
        "maxRecipePasses": 5,
    },
    "search_gap": {
        "routePolicy": "owned_plus_peer_generic",
        "recipePolicy": "current_plus_provider_peer",
        "roleOrder": ["search", "api", "detail", "player", "source", "episode", "other"],
        "terminalOnly": False,
        "aliasSearch": True,
        "responseSalvage": True,
        "documentRequestMining": True,
        "sessionBootstrap": False,
        "maxDepth": 5,
        "maxPages": 32,
        "maxEmbeds": 20,
        "maxRecipePasses": 5,
    },
    "content_identity_gap": {
        "routePolicy": "owned_plus_peer_generic",
        "recipePolicy": "current_plus_provider_peer",
        "roleOrder": ["search", "detail", "api", "episode", "player", "source", "other"],
        "terminalOnly": False,
        "aliasSearch": True,
        "responseSalvage": True,
        "documentRequestMining": True,
        "sessionBootstrap": False,
        "maxDepth": 5,
        "maxPages": 28,
        "maxEmbeds": 18,
        "maxRecipePasses": 5,
    },
    "chain_terminal_gap": {
        "routePolicy": "owned_plus_peer",
        "recipePolicy": "current_plus_provider_peer",
        "roleOrder": ["player", "source", "api", "episode", "detail", "search", "other"],
        "terminalOnly": True,
        "aliasSearch": False,
        "responseSalvage": True,
        "documentRequestMining": True,
        "sessionBootstrap": True,
        "maxDepth": 6,
        "maxPages": 24,
        "maxEmbeds": 34,
        "maxRecipePasses": 6,
    },
    "variant_coverage_gap": {
        "routePolicy": "owned_only",
        "recipePolicy": "current_plus_provider",
        "roleOrder": ["player", "source", "api", "episode", "detail", "search", "other"],
        "terminalOnly": True,
        "aliasSearch": False,
        "responseSalvage": True,
        "documentRequestMining": True,
        "sessionBootstrap": False,
        "maxDepth": 6,
        "maxPages": 24,
        "maxEmbeds": 36,
        "maxRecipePasses": 6,
    },
    "media_extraction_gap": {
        "routePolicy": "owned_only",
        "recipePolicy": "current_plus_provider",
        "roleOrder": ["player", "source", "api", "episode", "detail", "search", "other"],
        "terminalOnly": True,
        "aliasSearch": False,
        "responseSalvage": True,
        "documentRequestMining": True,
        "sessionBootstrap": False,
        "maxDepth": 6,
        "maxPages": 20,
        "maxEmbeds": 36,
        "maxRecipePasses": 6,
    },
    "candidate_replay_gap": {
        "routePolicy": "owned_only",
        "recipePolicy": "current_plus_provider",
        "roleOrder": ["player", "api", "source", "detail", "episode", "search", "other"],
        "terminalOnly": False,
        "aliasSearch": True,
        "responseSalvage": True,
        "documentRequestMining": True,
        "sessionBootstrap": True,
        "maxDepth": 5,
        "maxPages": 22,
        "maxEmbeds": 30,
        "maxRecipePasses": 6,
    },
    "playback_context_gap": {
        "routePolicy": "owned_only",
        "recipePolicy": "current_plus_provider_peer",
        "roleOrder": ["player", "source", "api", "episode", "detail", "search", "other"],
        "terminalOnly": True,
        "aliasSearch": False,
        "responseSalvage": True,
        "documentRequestMining": True,
        "sessionBootstrap": False,
        "maxDepth": 6,
        "maxPages": 20,
        "maxEmbeds": 36,
        "maxRecipePasses": 6,
    },
    "unknown_failure": {
        "routePolicy": "owned_plus_peer",
        "recipePolicy": "current_plus_provider",
        "roleOrder": ["api", "search", "detail", "player", "source", "episode", "other"],
        "terminalOnly": False,
        "aliasSearch": True,
        "responseSalvage": True,
        "documentRequestMining": True,
        "sessionBootstrap": True,
        "maxDepth": 5,
        "maxPages": 24,
        "maxEmbeds": 24,
        "maxRecipePasses": 5,
    },
}
BASE_EXPERIMENTS["transport_blocked"] = BASE_EXPERIMENTS["provider_transport_gap"]


def _load(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def _canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("-", "_")


def _provider(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def _status_failure(row: dict[str, Any]) -> str:
    status = str(row.get("status") or "").strip().upper()
    issue = str(row.get("dominantIssue") or "").casefold()
    depth = " ".join(str(x or "").casefold() for x in row.get("evidenceDepth") or [])
    if any(token in issue for token in (
        "wrong_content",
        "content_identity_mismatch",
        "identity_mismatch",
        "identity_contradiction",
    )):
        return "content_identity_gap"
    if status == "CANDIDATE OK":
        return "candidate_replay_gap"
    if status == "CHAIN REACHED" or "chain_reached" in depth:
        return "chain_terminal_gap"
    if status == "ROUTE PROVEN":
        return "route_proven_gap"
    if (
        "waf" in issue
        or "challenge" in issue
        or "blocked" in issue
        or (
            status in {"REGRESSION PROVIDER", "PROVIDER NETWORK BLOCKED"}
            and any(token in issue for token in (
                "provider_network_exception",
                "provider_network_http_error",
                "provider_network_timeout",
                "provider_network_dns_error",
                "provider_network_tls_error",
                "timeout",
            ))
        )
    ):
        return "provider_transport_gap"
    if "lookup_only" in depth:
        return "search_gap"
    return ""


def _observed_executable_child(row: dict[str, Any]) -> bool:
    """Reject legacy no-child debt even if a buggy writer marked it executed."""
    return (
        row.get("executionObserved") is True
        and str(row.get("lastOutcome") or "").strip().casefold().replace("-", "_")
        not in {"profile_unavailable", "not_generated"}
    )


def _observation_time(row: dict[str, Any]) -> datetime | None:
    # Repair writes lastObservedAt only at its executed-child boundary.
    # Learning lastSeenAt can also be refreshed by a generation-only attempt.
    raw = row.get("lastObservedAt")
    if not isinstance(raw, str) or not 10 <= len(raw) <= 40:
        return None
    try:
        stamp = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return stamp.astimezone(timezone.utc) if stamp.tzinfo is not None else None
    except (ValueError, OverflowError):
        return None


def _latest_failure_by_provider(memory: dict[str, Any]) -> dict[str, str]:
    dated: dict[str, tuple[datetime, set[str]]] = {}
    legacy: dict[str, tuple[tuple[int, int, int, int], str]] = {}
    rows = []
    if isinstance(memory.get("entries"), list):
        rows.extend(memory.get("entries") or [])
    exp = memory.get("experimentMemory") if isinstance(memory.get("experimentMemory"), dict) else {}
    if isinstance(exp.get("entries"), list):
        rows.extend(exp.get("entries") or [])
    for row in rows:
        if not isinstance(row, dict) or not _observed_executable_child(row):
            continue
        if row.get("causalExerciseObserved") is False or row.get("harnessParentContradiction") is True:
            continue
        provider = _provider(row.get("providerId"))
        failure = _canon(row.get("failureClass"))
        outcome = _canon(row.get("lastOutcome"))
        if not provider or failure not in FAILURE_EXECUTORS or outcome == "executed_inconclusive":
            continue
        stamp = _observation_time(row)
        if outcome in {"accepted", "verified", "success"}:
            # A successful newer observation retires the old failure prior.
            failure = ""
        if stamp is not None:
            previous = dated.get(provider)
            if previous is None or stamp > previous[0]:
                dated[provider] = (stamp, {failure})
            elif stamp == previous[0]:
                previous[1].add(failure)
            continue
        if not failure:
            continue
        # Untimed historical evidence retains its old fallback ordering; it
        # must never override an explicitly timed execution.
        score = (
            int(row.get("experimentGeneration") or 0),
            int(row.get("experimentVariant") or 0),
            int(row.get("failures") or 0),
            int(row.get("progresses") or 0),
        )
        if provider not in legacy or score >= legacy[provider][0]:
            legacy[provider] = (score, failure)
    result = {provider: value[1] for provider, value in legacy.items() if provider not in dated}
    for provider, (_, failures) in dated.items():
        if len(failures) == 1 and (failure := next(iter(failures))):
            result[provider] = failure
    return result


def _failed_fingerprints(memory: dict[str, Any]) -> set[tuple[str, str, str]]:
    failed: set[tuple[str, str, str]] = set()
    rows = []
    if isinstance(memory.get("entries"), list):
        rows.extend(memory.get("entries") or [])
    exp = memory.get("experimentMemory") if isinstance(memory.get("experimentMemory"), dict) else {}
    if isinstance(exp.get("entries"), list):
        rows.extend(exp.get("entries") or [])
    for row in rows:
        if (
            not isinstance(row, dict)
            or not _observed_executable_child(row)
            or str(row.get("lastOutcome") or "").strip().casefold() in {"accepted", "verified", "success"}
            or int(row.get("consecutiveFailures") or 0) < 1
        ):
            continue
        provider = _provider(row.get("providerId"))
        profile = str(row.get("profile") or "").strip().casefold()
        fp = str(row.get("llmAdvisorExperimentFingerprint") or "").strip().casefold()
        if provider and profile and len(fp) == 64:
            failed.add((provider, profile, fp))
    return failed


def _executed_profile_fingerprints(memory: dict[str, Any]) -> dict[tuple[str, str, str], set[str]]:
    """Executed advisor fingerprints keyed by provider + causal family + profile."""
    observed: dict[tuple[str, str, str], set[str]] = {}
    rows: list[dict[str, Any]] = []
    if isinstance(memory.get("entries"), list):
        rows.extend(row for row in memory.get("entries") or [] if isinstance(row, dict))
    exp = memory.get("experimentMemory") if isinstance(memory.get("experimentMemory"), dict) else {}
    if isinstance(exp.get("entries"), list):
        rows.extend(row for row in exp.get("entries") or [] if isinstance(row, dict))
    for row in rows:
        if not _observed_executable_child(row):
            continue
        provider = _provider(row.get("providerId"))
        failure = _canon(row.get("failureClass"))
        profile = str(row.get("profile") or "").strip().casefold()
        fp = str(row.get("llmAdvisorExperimentFingerprint") or "").strip().casefold()
        causal_signal = (
            int(row.get("consecutiveFailures") or 0) > 0
            or int(row.get("failures") or 0) > 0
            or int(row.get("progresses") or 0) > 0
        )
        if provider and failure and profile and len(fp) == 64 and causal_signal:
            observed.setdefault((provider, _failure_family(failure), profile), set()).add(fp)
    return observed

def _memory_rows(memory: dict[str, Any]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    if isinstance(memory.get("entries"), list):
        rows.extend(row for row in memory.get("entries") or [] if isinstance(row, dict))
    exp = memory.get("experimentMemory") if isinstance(memory.get("experimentMemory"), dict) else {}
    if isinstance(exp.get("entries"), list):
        rows.extend(row for row in exp.get("entries") or [] if isinstance(row, dict))
    return rows


def _published_provider_digests(provider_ids: set[str]) -> dict[str, str]:
    """Hash exact active Global/VF provider bytes from this checkout.

    Global and VF may project the same identity. Reuse is allowed only when all
    active projections resolve to one identical providers/*.js digest.
    """
    requested = {_provider(value) for value in provider_ids if _provider(value)}
    observed: dict[str, set[str]] = {}
    invalid: set[str] = set()
    root = ROOT.resolve()
    for manifest_path in (ROOT / "manifest.json", ROOT / "vf" / "manifest.json"):
        payload = _load(manifest_path)
        for row in payload.get("scrapers") or []:
            if not isinstance(row, dict) or row.get("enabled") is False:
                continue
            provider = _provider(row.get("id"))
            if provider not in requested:
                continue
            filename = str(row.get("filename") or "").strip()
            if not filename:
                invalid.add(provider)
                continue
            source = (manifest_path.parent / filename).resolve()
            try:
                relative = source.relative_to(root)
            except ValueError:
                invalid.add(provider)
                continue
            if (
                not relative.parts
                or relative.parts[0] != "providers"
                or source.suffix != ".js"
                or not source.is_file()
            ):
                invalid.add(provider)
                continue
            try:
                digest = hashlib.sha256(source.read_bytes()).hexdigest()
            except OSError:
                invalid.add(provider)
                continue
            observed.setdefault(provider, set()).add(digest)
    return {
        provider: next(iter(digests))
        for provider, digests in observed.items()
        if provider not in invalid and len(digests) == 1
    }


def _frontier_progress(evidence: object) -> bool:
    if not isinstance(evidence, dict):
        return False
    def metric(name: str) -> int:
        try:
            return max(0, int(evidence.get(name) or 0))
        except (TypeError, ValueError, OverflowError):
            return 0
    streams_before = metric("streamsReturnedBefore")
    streams_after = metric("streamsReturnedAfter")
    playable_before = metric("streamsPlayableBefore")
    playable_after = metric("streamsPlayableAfter")
    identity_before = metric("identityContradictionsBefore")
    identity_after = metric("identityContradictionsAfter")
    reason = _canon(evidence.get("explorationReason"))
    if any(token in reason for token in (
        "without_frontier",
        "wrong_content",
        "identity_mismatch",
        "introduced_identity_contradiction",
    )):
        return False
    if identity_after > identity_before:
        return False
    if playable_after > playable_before:
        return True
    if streams_after > streams_before:
        return True
    return (
        identity_before > 0
        and identity_after < identity_before
        and streams_after >= streams_before
        and playable_after >= playable_before
    )


def _progress_seed_experiment(
    memory: dict[str, Any],
    *,
    provider: str,
    failure: str,
    profile: str,
    current_parent_sha256: str,
) -> dict[str, Any]:
    current_parent = str(current_parent_sha256 or "").strip().casefold()
    if len(current_parent) != 64 or any(ch not in "0123456789abcdef" for ch in current_parent):
        return {}
    family = _failure_family(failure)
    best_stamp: datetime | None = None
    best_fp = ""
    best: dict[str, Any] = {}
    ambiguous = False
    for row in _memory_rows(memory):
        if (
            not _observed_executable_child(row)
            or _provider(row.get("providerId")) != provider
            or _failure_family(row.get("failureClass")) != family
            or str(row.get("profile") or "").strip().casefold() != profile
            or row.get("causalExerciseObserved") is not True
            or row.get("harnessParentContradiction") is True
            or _canon(row.get("lastOutcome")) != "exploration_progress_nonpublishable"
            or int(row.get("progresses") or 0) < 1
            or str(row.get("parentArtifactSha256") or "").strip().casefold() != current_parent
            or not _frontier_progress(row.get("lastExecutionEvidence"))
        ):
            continue
        fp = str(row.get("llmAdvisorExperimentFingerprint") or "").strip().casefold()
        experiment = validated_public_or_empty(row.get("llmAdvisorExperiment"), fp)
        stamp = observation_timestamp(row.get("lastObservedAt"))
        if not experiment or stamp is None:
            continue
        if best_stamp is None or stamp > best_stamp:
            best_stamp, best_fp, best, ambiguous = stamp, fp, experiment, False
        elif stamp == best_stamp and fp != best_fp:
            ambiguous = True
    return {} if ambiguous else copy.deepcopy(best)


def _next_choice(current: object, choices: tuple[str, ...], offset: int) -> str:
    value = str(current or "")
    try:
        index = choices.index(value)
    except ValueError:
        index = -1
    return choices[(index + max(1, offset)) % len(choices)]


def _variant(base: dict[str, Any], failure: str, generation: int) -> dict[str, Any]:
    """One-coordinate experiment around the current causal seed.

    Generation 0 is the exact seed. Later generations each change one public
    dimension only. A non-publishable frontier gain may therefore become the
    next seed without dragging unrelated random mutations with it.
    """
    value = copy.deepcopy(base)
    step = max(0, int(generation))
    if step == 0:
        assert set(value) == PUBLIC_KEYS
        return value

    routes = ("owned_only", "owned_plus_peer", "owned_plus_peer_generic")
    recipes = ("current_only", "current_plus_provider", "current_plus_provider_peer")
    op = step
    if op == 1:
        value["routePolicy"] = _next_choice(value["routePolicy"], routes, 1)
    elif op == 2:
        value["recipePolicy"] = _next_choice(value["recipePolicy"], recipes, 1)
    elif op == 3:
        roles = list(value["roleOrder"])
        if len(roles) > 1:
            value["roleOrder"] = roles[1:] + roles[:1]
    elif op == 4:
        value["routePolicy"] = _next_choice(value["routePolicy"], routes, 2)
    elif op == 5:
        value["recipePolicy"] = _next_choice(value["recipePolicy"], recipes, 2)
    elif op == 6:
        roles = list(value["roleOrder"])
        if len(roles) > 2:
            value["roleOrder"] = roles[2:] + roles[:2]
    elif op == 7:
        value["maxPages"] = min(36, max(6, int(value["maxPages"]) + 4))
    elif op == 8:
        value["maxEmbeds"] = min(36, max(6, int(value["maxEmbeds"]) + 4))
    elif op == 9:
        value["maxDepth"] = min(6, max(2, int(value["maxDepth"]) + 1))
    elif op == 10:
        value["maxRecipePasses"] = min(6, max(1, int(value["maxRecipePasses"]) + 1))
    elif op == 11:
        value["aliasSearch"] = True
    elif op == 12:
        value["responseSalvage"] = True
    elif op == 13:
        value["documentRequestMining"] = True
    elif op == 14:
        value["sessionBootstrap"] = True
    else:
        # Last bounded alternative keeps the same semantics and expands one
        # request-budget dimension only.
        value["maxPages"] = min(36, max(6, int(value["maxPages"]) + 8))
    assert set(value) == PUBLIC_KEYS
    return value


def synthesize_rows(
    *,
    census: dict[str, Any] | None = None,
    memory: dict[str, Any] | None = None,
    current_sha: str = "",
    max_rows: int = 64,
    provider_artifact_sha256: dict[str, str] | None = None,
) -> list[dict[str, Any]]:
    census = census if isinstance(census, dict) else _load(CENSUS)
    memory = memory if isinstance(memory, dict) else _load(MEMORY)
    repair_queue = {_provider(x) for x in census.get("repairQueue") or [] if _provider(x)}
    current_digests = (
        {
            _provider(provider): str(digest or "").strip().casefold()
            for provider, digest in provider_artifact_sha256.items()
            if _provider(provider)
        }
        if isinstance(provider_artifact_sha256, dict)
        else _published_provider_digests(repair_queue)
    )
    provider_rows = {
        _provider(row.get("provider")): row
        for row in census.get("providers") or []
        if isinstance(row, dict) and _provider(row.get("provider"))
    }
    memory_failure = _latest_failure_by_provider(memory)
    failed = _failed_fingerprints(memory)
    executed = _executed_profile_fingerprints(memory)
    rows: list[dict[str, Any]] = []
    for provider in sorted(repair_queue):
        status_failure = _status_failure(provider_rows.get(provider) or {})
        executed_failure = memory_failure.get(provider) or ""
        # Keep the census label when both signals describe the same causal
        # family; executor rotation already merges same-family history. If an
        # actually executed Repair observation crosses into another family,
        # however, that is a more specific current causal diagnosis than the
        # coarse ROUTE/CHAIN/CANDIDATE lifecycle floor.
        if (
            status_failure
            and executed_failure
            and _failure_family(status_failure) == _failure_family(executed_failure)
        ):
            failure = status_failure
        else:
            failure = executed_failure or status_failure or ""
        if failure not in FAILURE_EXECUTORS:
            continue
        base = BASE_EXPERIMENTS[failure]
        chosen: tuple[str, str, dict[str, Any], str] | None = None
        for profile, strategy in FAILURE_EXECUTOR_ROTATIONS.get(
            failure, (FAILURE_EXECUTORS[failure],)
        ):
            attempts = len(executed.get((provider, _failure_family(failure), profile), set()))
            if attempts >= MAX_EXECUTED_EXPERIMENTS_PER_EXECUTOR:
                continue
            progress_seed = _progress_seed_experiment(
                memory,
                provider=provider,
                failure=failure,
                profile=profile,
                current_parent_sha256=current_digests.get(provider, ""),
            )
            experiment_seed = progress_seed or base
            for generation in range(16):
                experiment = _variant(experiment_seed, failure, generation)
                fp = experiment_fingerprint(experiment)
                if (provider, profile, fp) not in failed:
                    chosen = profile, strategy, experiment, fp
                    break
            if chosen is not None:
                break
        if chosen is None:
            continue
        profile, strategy, experiment, fp = chosen
        rows.append({
            "providerId": provider,
            "failureClass": failure,
            "targetLayer": "provider",
            "strategy": strategy,
            "profile": profile,
            "confidence": 0.86,
            "priorOnly": True,
            "experiment": experiment,
            "experimentFingerprint": fp,
            "guidanceKind": "meta-gap-synthesis",
            "localForceAmbiguous": False,
            "sourceSha": str(current_sha or "").strip().casefold(),
        })
        if len(rows) >= max_rows:
            break
    return rows
