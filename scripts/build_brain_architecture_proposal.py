#!/usr/bin/env python3
"""Build a review-only Brain self-architecture proposal from Learning evidence."""
from __future__ import annotations

import argparse
import copy
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPTS = Path(__file__).resolve().parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

from brain_observation_memory import observation_timestamp
from brain_causal_followup import effective_causal_failure_class
from brain_meta_learning import (
    ARCHITECTURE_LAYERS,
    FAILURE_FAMILY_TAXONOMY,
    classify_failure_family,
    diagnose_gap,
    synthesize_gap_blueprint,
)
from brain_source_family_state import (
    RESOLVER_CONTRACT,
    source_family_parser_installed,
    source_family_resolver_installed,
)

def load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected object")
    return value


def load_optional(path: Path | None) -> dict[str, Any]:
    if path is None or not path.is_file():
        return {}
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return value if isinstance(value, dict) else {}


def load_jsonl(path: Path | None) -> list[dict[str, Any]]:
    if path is None or not path.is_file():
        return []
    rows: list[dict[str, Any]] = []
    try:
        for raw in path.read_text(encoding="utf-8").splitlines():
            if not raw.strip():
                continue
            value = json.loads(raw)
            if isinstance(value, dict):
                rows.append(value)
    except (OSError, json.JSONDecodeError):
        return []
    return rows


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def safe(value: Any, limit: int = 300) -> str:
    text = re.sub(r"https?://\S+", "<url>", str(value or ""))
    text = re.sub(r"(?i)(token|authorization|cookie|secret)\s*[:=]\s*\S+", r"\1=<redacted>", text)
    return " ".join(text.split())[:limit]


def get_path(root: dict[str, Any], dotted: str, default: Any = None) -> Any:
    current: Any = root
    for part in dotted.split("."):
        if not isinstance(current, dict) or part not in current:
            return default
        current = current[part]
    return current


def set_path(root: dict[str, Any], dotted: str, value: Any) -> None:
    current = root
    parts = dotted.split(".")
    for part in parts[:-1]:
        child = current.get(part)
        if not isinstance(child, dict):
            child = {}
            current[part] = child
        current = child
    current[parts[-1]] = value


def allowed_target(target: str, allowed: list[str]) -> bool:
    return target in allowed or any(
        target.startswith(prefix.rstrip("*"))
        for prefix in allowed
        if prefix.endswith("*")
    )


def route_evidence_count(value: Any) -> int:
    if isinstance(value, list):
        return sum(route_evidence_count(item) for item in value)
    if not isinstance(value, dict):
        return 0
    count = 0
    for key, child in value.items():
        lowered = str(key).casefold()
        if lowered in {
            "official_site", "site_final_url", "validated_api",
            "terminal_url", "resolved_domain",
        } and child:
            count += 1
        elif lowered in {"site_candidates", "api_candidates", "terminal_candidates"} and isinstance(child, list):
            count += len(child)
        if isinstance(child, (dict, list)):
            count += route_evidence_count(child)
    return count


def active_method_signatures(selection: dict[str, Any]) -> dict[str, set[str]]:
    """Return current Learning execution signatures by provider."""
    out: dict[str, set[str]] = {}
    for result in selection.get("results") or []:
        if not isinstance(result, dict):
            continue
        provider = str(result.get("provider") or "").strip().casefold()
        if not provider:
            continue
        for attempt in result.get("attempts") or []:
            if not isinstance(attempt, dict):
                continue
            for method in attempt.get("attemptedMethods") or []:
                parts = str(method or "").split("|", 4)
                if len(parts) < 5:
                    continue
                method_provider = parts[0].strip().casefold()
                signature = parts[1].strip().casefold()
                if method_provider == provider and signature:
                    out.setdefault(provider, set()).add(signature)
    return out


EXECUTABLE_REPAIR_PROFILE_SURFACES = (
    "scripts/brain_repair_runtime.py",
    "engine_v2/scripts/plan-repairs.mjs",
    "scripts/adaptive_runtime/runtime_repair.py",
)


def fully_installed_repair_profiles(root: Path = SCRIPTS.parent) -> set[str]:
    """Detect executable strategy ids wired in registry, planner and runtime."""
    try:
        registry = (root / EXECUTABLE_REPAIR_PROFILE_SURFACES[0]).read_text(encoding="utf-8")
        planner = (root / EXECUTABLE_REPAIR_PROFILE_SURFACES[1]).read_text(encoding="utf-8")
        runtime = (root / EXECUTABLE_REPAIR_PROFILE_SURFACES[2]).read_text(encoding="utf-8")
    except OSError:
        return set()
    registry_block = re.search(
        r"POST_EXHAUSTION_STRATEGY_PROFILES\s*=\s*\{(.*?)\n\}",
        registry,
        flags=re.DOTALL,
    )
    if registry_block is None:
        return set()
    registry_ids = set(re.findall(r"""["']([a-z][a-z0-9_]*_v\d+)["']""", registry_block.group(1)))
    planner_ids = set(re.findall(r"""\bprofile:\s*["']([a-z][a-z0-9_]*_v\d+)["']""", planner))
    runtime_ids = set(re.findall(
        r"""\b(?:if|elif)\s+new_strategy_id\s*==\s*["']([a-z][a-z0-9_]*_v\d+)["']\s*:""",
        runtime,
    ))
    return registry_ids & planner_ids & runtime_ids


def merge_executed_repair_negatives(
    learning_failures: dict[str, set[str]],
    repair_memory: dict[str, Any],
    deferred_providers: set[str],
) -> dict[str, set[str]]:
    """Merge actual Repair failures missing from asynchronous Learning memory."""
    merged = {provider: set(profiles) for provider, profiles in learning_failures.items()}
    for row in repair_memory.get("entries") or []:
        if not isinstance(row, dict) or row.get("executionObserved") is not True:
            continue
        provider = str(row.get("providerId") or "").strip().casefold()
        profile = str(row.get("profile") or "").strip()
        if provider not in deferred_providers or not re.fullmatch(r"[a-z][a-z0-9_]*_v\d+", profile):
            continue
        try:
            failures = max(int(row.get("failures") or 0), int(row.get("consecutiveFailures") or 0))
        except (TypeError, ValueError):
            continue
        if failures > 0:
            merged.setdefault(provider, set()).add(profile)
    return merged


EXECUTABLE_FAILURE_REPAIR_SCOPES = {
    "provider_transport_gap": "transport",
    "transport_blocked": "transport",
    "route_proven_gap": "route-to-terminal",
    "search_gap": "search",
    "content_identity_gap": "content-identity",
    "chain_terminal_gap": "terminal-extraction",
    "candidate_replay_gap": "candidate-replay",
    "variant_coverage_gap": "variant-coverage",
    "media_extraction_gap": "media-extraction",
}

EXECUTABLE_FAILURE_PRIORITY = (
    "content_identity_gap",
    "variant_coverage_gap",
    "media_extraction_gap",
    "chain_terminal_gap",
    "search_gap",
    "route_proven_gap",
    "candidate_replay_gap",
    "provider_transport_gap",
    "transport_blocked",
)

# Keep Architecture aligned with the planner's causal-method budget. Three
# genuinely executed children are enough to decide whether one method family
# works on a representative; a fourth/fifth numeric generation is not a new
# research direction even when its route ordering is source-distinct.
MAX_EXECUTED_CHILDREN_PER_METHOD = 3

# Distinct post-script method: consume already successful player *responses*
# through static request/response continuation rather than replaying request
# recipes or minting another document_request_contract_mining_vN.
PLAYER_RESPONSE_CONTINUATION_ESCALATION = {
    "strategyId": "player_response_continuation_v1",
    "evidenceRequirement": "executed_external_script_html_player_response",
    "causalTrigger": (
        "The previous external-script bootstrap was generated and executed on "
        "the exact published provider bytes. It reached HTML player responses "
        "but no terminal playable medium. Replaying a weaker request-contract "
        "miner or rotating routes cannot advance this established frontier."
    ),
    "method": (
        "create a provider-neutral bounded player-response continuation Bloc: "
        "statically infer response-body-to-next-request bindings from already "
        "retrieved provider-owned HTML/JSON and script contracts; retain the "
        "successful external-script and session/reader context, verify the "
        "follow-on request has terminal media intent before replay, and stop "
        "on no new response shape. Do not execute untrusted page JavaScript, "
        "crawl arbitrary origins, guess tokens, or persist URLs, headers or "
        "response bodies. Preserve same-work identity and require terminal "
        "segment plus native decoded playback before acceptance."
    ),
}

PLAYER_PATH_INTENT_PRIMITIVE_CONTRACT = "bounded-player-path-intent-v1"


def player_path_intent_primitive_installed(
    root: Path = SCRIPTS.parent,
) -> bool:
    runtime = root / "scripts/adaptive_runtime/runtime_recovery_generator.py"
    if not runtime.is_file():
        return False
    source = runtime.read_text(encoding="utf-8")
    return (
        "function bootstrapPlayerPathIntent(path){" in source
        and "||bootstrapPlayerPathIntent(path))return true;" in source
    )


def build_existing_repair_primitive_evolution_blueprints(
    repair_memory: dict[str, Any],
    target_providers: set[str],
    *,
    primitive_installed: bool | None = None,
    root: Path = SCRIPTS.parent,
) -> list[dict[str, Any]]:
    """Promote a proven sub-goulot inside an installed Repair strategy.

    This is deliberately stricter than ordinary known-family exhaustion.  It
    consumes only sanitized exact-parent Repair execution evidence and evolves
    an existing Brain primitive; it never invents a numeric strategy version.
    """
    targets = {
        str(value or "").strip().casefold()
        for value in target_providers
        if str(value or "").strip()
    }
    if primitive_installed is None:
        primitive_installed = player_path_intent_primitive_installed(root)
    if primitive_installed or not targets or not isinstance(repair_memory, dict):
        return []

    latest: dict[str, tuple[int, dict[str, Any]]] = {}
    latest_observed_run: dict[str, int] = {}
    for raw in repair_memory.get("entries") or []:
        if not isinstance(raw, dict):
            continue
        provider = str(raw.get("providerId") or "").strip().casefold()
        if (
            provider in targets
            and raw.get("executionObserved") is True
            and str(raw.get("profile") or "").strip().casefold()
                == "player_response_continuation_v1"
        ):
            try:
                observed_run = int(raw.get("lastObservedRunId") or 0)
            except (TypeError, ValueError, OverflowError):
                observed_run = 0
            if observed_run > latest_observed_run.get(provider, 0):
                latest_observed_run[provider] = observed_run

    for raw in repair_memory.get("entries") or []:
        if not isinstance(raw, dict):
            continue
        provider = str(raw.get("providerId") or "").strip().casefold()
        if (
            provider not in targets
            or raw.get("executionObserved") is not True
            or str(raw.get("profile") or "").strip()
               != "player_response_continuation_v1"
            or str(raw.get("lastOutcome") or "") not in {
                "rejected", "exploration_progress_nonpublishable",
            }
        ):
            continue
        parent = architecture_parent_artifact(raw)
        fingerprint = str(
            raw.get("strategyImplementationFingerprint") or ""
        ).strip().casefold()
        if (
            not parent
            or not re.fullmatch(r"[0-9a-f]{64}", fingerprint)
        ):
            continue
        summary = (
            raw.get("networkExecutionSummary")
            if isinstance(raw.get("networkExecutionSummary"), dict)
            else {}
        )
        try:
            run_id = int(raw.get("lastObservedRunId") or 0)
            code_accepted = max(
                0, int(summary.get("playerContinuationExternalCodeAcceptedCount") or 0)
            )
            intent_rejected = max(
                0, int(summary.get("playerContinuationExternalIntentRejectedCount") or 0)
            )
            sensitive = max(
                0, int(summary.get("playerContinuationExternalIntentSensitiveRejectedCount") or 0)
            )
            player_path = max(
                0, int(summary.get("playerContinuationExternalIntentPlayerPathRejectedCount") or 0)
            )
            other = max(
                0, int(summary.get("playerContinuationExternalIntentOtherRejectedCount") or 0)
            )
            static_candidate = max(
                0, int(summary.get("playerContinuationExternalStaticCandidateAcceptedCount") or 0)
            )
            row_extracted = max(
                0, int(summary.get("playerContinuationExternalRowExtractedCount") or 0)
            )
            document_produced = max(
                0, int(summary.get("playerContinuationExternalDocumentProducedCount") or 0)
            )
        except (TypeError, ValueError, OverflowError):
            continue
        if (
            run_id <= 0
            or str(summary.get("deepestStage") or "").strip().casefold() != "player"
            or summary.get("proofAuthority") is not False
            or summary.get("publicationAuthority") is not False
            or code_accepted <= 0
            or intent_rejected < 4
            or player_path < 2
            or player_path * 3 < intent_rejected * 2
            or sensitive != 0
            or player_path + other != intent_rejected
            or static_candidate != 0
            or row_extracted != 0
            or document_produced != 0
        ):
            continue
        if run_id != latest_observed_run.get(provider, 0):
            continue
        previous = latest.get(provider)
        if previous is None or run_id > previous[0]:
            latest[provider] = (run_id, raw)

    output: list[dict[str, Any]] = []
    for provider, (run_id, raw) in sorted(latest.items()):
        summary = raw["networkExecutionSummary"]
        intent_rejected = int(summary["playerContinuationExternalIntentRejectedCount"])
        player_path = int(summary["playerContinuationExternalIntentPlayerPathRejectedCount"])
        sensitive = int(summary["playerContinuationExternalIntentSensitiveRejectedCount"])
        other = int(summary["playerContinuationExternalIntentOtherRejectedCount"])
        output.append({
            "strategyId": "player_response_continuation_v1",
            "evolvesFromStrategyId": "player_response_continuation_v1",
            "groupId": (
                "existing-primitive-evolution|media_extraction_gap|"
                "player_response_continuation_v1|"
                + PLAYER_PATH_INTENT_PRIMITIVE_CONTRACT
            ),
            "repairScope": "media-extraction",
            "failureClass": "media_extraction_gap",
            "gapKind": "existing_repair_primitive_gap",
            "targetLayer": "brain",
            "providers": [provider],
            "providerCount": 1,
            "requiresNewExecutableRepairProfile": False,
            "requiresExistingRepairPrimitiveEvolution": True,
            "primitiveCompilerContract": PLAYER_PATH_INTENT_PRIMITIVE_CONTRACT,
            "existingExecutableRepairProfile": True,
            "forcePromotionEligible": True,
            "forcePromotionReason": "exact-execution-observed-primitive-frontier",
            "parentArtifactSha256": architecture_parent_artifact(raw),
            "sourceForceRunId": str(run_id),
            "causalTrigger": (
                "Exact-parent player_response_continuation_v1 execution reached "
                "provider-owned player scripts but the existing media-intent "
                "primitive rejected a dominant bounded player-path family before "
                "any request row could be admitted."
            ),
            "method": (
                "evolve the shared media-intent primitive in-place: after the "
                "existing sensitive-action deny-list, admit only bounded path "
                "segments watch/embed/play. Preserve static URL compilation, "
                "same-origin enforcement, GET/POST and body validation, request "
                "dedupe, row bounds, manual redirects, identity validation and "
                "all terminal/native playback gates. Do not execute page "
                "JavaScript and do not persist URLs, headers, bodies or tokens."
            ),
            "requiredEvidence": [
                "exact current-parent Repair execution",
                "player stage reached",
                "sanitized player-path intent rejection majority",
                "zero sensitive-path overlap",
                "zero static request candidate before primitive evolution",
            ],
            "acceptanceProof": [
                "player-path requests become bounded static candidates",
                "rows are extracted and executed only under existing safety gates",
                "provider-owned response documents or terminal media advance the frontier",
                "identity is not contradicted",
                "native decoded playback remains required for product success",
            ],
            "causalEvidence": {
                "intentRejectedCount": intent_rejected,
                "playerPathRejectedCount": player_path,
                "sensitiveRejectedCount": sensitive,
                "otherRejectedCount": other,
                "playerPathSharePermille": (player_path * 1000) // intent_rejected,
                "externalCodeAcceptedCount": int(
                    summary.get("playerContinuationExternalCodeAcceptedCount") or 0
                ),
                "staticCandidateAcceptedCount": int(
                    summary.get("playerContinuationExternalStaticCandidateAcceptedCount") or 0
                ),
                "rowExtractedCount": int(
                    summary.get("playerContinuationExternalRowExtractedCount") or 0
                ),
                "documentProducedCount": int(
                    summary.get("playerContinuationExternalDocumentProducedCount") or 0
                ),
            },
            "productionWritesAllowed": False,
            "providerPublicationAuthority": False,
            "requiresHumanMerge": True,
        })
    return output

SATURATED_METHOD_ESCALATIONS: dict[tuple[str, str], dict[str, str]] = {
    ("media_extraction_gap", "document_request_contract_mining"): {
        "strategyId": "external_player_script_request_bootstrap_v1",
        "evidenceRequirement": "same_origin_player_script_resource",
        "causalTrigger": (
            "Three distinct executable children of document_request_contract_mining_v2 "
            "were execution-negatively exercised without terminal media. Successful player "
            "documents are still reached, so another route/recipe permutation is no longer "
            "the right hypothesis."
        ),
        "method": (
            "add a distinct bounded external-player-script request bootstrap: only after "
            "sanitized player evidence proves same-origin script src/import resources, fetch "
            "a small bounded set of those provider-owned script resources, statically inspect "
            "their bytes with the existing request-program parser, replay only statically "
            "resolvable provider-owned requests with the existing session/header context, and "
            "pass responses through existing media/identity validators. Never execute page "
            "script or persist script text, addresses, response bodies, tokens or secrets."
        ),
    },
}


def planner_failure_profiles(root: Path = SCRIPTS.parent) -> dict[str, list[str]]:
    """Return current executable profile order for each planner failure class."""
    try:
        source = (root / "engine_v2/scripts/plan-repairs.mjs").read_text(encoding="utf-8")
    except OSError:
        return {}
    begin = source.find("const POST_EXHAUSTION_STRATEGIES = {")
    end = source.find("\n};", begin)
    if begin < 0 or end < 0:
        return {}
    block = source[begin:end]
    result: dict[str, list[str]] = {}
    for failure in EXECUTABLE_FAILURE_REPAIR_SCOPES:
        match = re.search(
            rf"(?ms)^  {re.escape(failure)}: \[\n(?P<body>.*?)^  \],",
            block,
        )
        if match is None:
            continue
        result[failure] = re.findall(
            r'''profile:\s*["']([a-z][a-z0-9_]*_v\d+)["']''',
            match.group("body"),
        )
    return result



ARCHITECTURE_STAGE_RANK = {
    "search": 1,
    "lookup": 1,
    "lookup_only": 1,
    "content_lookup": 1,
    "catalogue": 1,
    "detail": 2,
    "content_detail": 2,
    "metadata": 2,
    "episode": 3,
    "season": 3,
    "embed": 4,
    "player": 4,
    "source": 5,
    "stream": 5,
    "sources": 5,
    "manifest": 6,
    "segment": 6,
    "terminal": 6,
    "media": 6,
}


def architecture_frontier_stage_rank(row: dict[str, Any]) -> int:
    summary = (
        row.get("networkExecutionSummary")
        if isinstance(row.get("networkExecutionSummary"), dict)
        else {}
    )
    delta = (
        row.get("networkExecutionDelta")
        if isinstance(row.get("networkExecutionDelta"), dict)
        else {}
    )
    stage = str(
        summary.get("deepestStage")
        or delta.get("candidateDeepestStage")
        or row.get("observedPipelineStage")
        or ""
    ).strip().casefold().replace("-", "_")
    return ARCHITECTURE_STAGE_RANK.get(stage, 0)


def architecture_parent_artifact(row: dict[str, Any]) -> str:
    value = str(row.get("parentArtifactSha256") or "").strip().casefold()
    return value if re.fullmatch(r"[0-9a-f]{64}", value) else ""


def architecture_frontier_safe(row: dict[str, Any], failure: str) -> bool:
    evidence = (
        row.get("lastExecutionEvidence")
        if isinstance(row.get("lastExecutionEvidence"), dict)
        else {}
    )
    try:
        before = max(0, int(evidence.get("identityContradictionsBefore") or 0))
        after = max(0, int(evidence.get("identityContradictionsAfter") or 0))
    except (TypeError, ValueError):
        before = after = 0
    return failure == "content_identity_gap" or after <= before



def exact_force_architecture_prior(
    force_report: dict[str, Any],
    materialization: dict[str, Any],
    census: dict[str, Any],
    target_provider: str,
) -> list[dict[str, Any]]:
    """Source-pinned FORCE observation, usable for *architecture diagnosis only*.

    Same validator as Learning. No runtime repair candidate is promoted and
    no synthetic stream/identity success is inferred from HTML responses.
    """
    if not target_provider:
        return []
    from run_brain_learning_queue import exact_force_learning_followups

    candidates = {
        str(row.get("provider") or "").strip().casefold(): {"sha256": row.get("sha256")}
        for row in materialization.get("providers") or []
        if isinstance(row, dict)
    }
    current = {
        str(value or "").strip().casefold().replace("_", "-")
        for value in census.get("repairQueue") or []
    }
    admitted = exact_force_learning_followups(
        force_report, candidates, current & {target_provider},
    )
    row = admitted.get(target_provider)
    if not isinstance(row, dict):
        return []
    if (
        row.get("sourceProfile") != "external_player_script_request_bootstrap_v1"
        or row.get("profile") != "document_request_contract_mining_v2"
        or "html" not in row.get("playerResponseKinds", [])
        or int(row.get("successfulPlayerResponseDelta") or 0) <= 0
    ):
        return []
    return [{
        "providerId": target_provider,
        "providerVersion": "*",
        "parentArtifactSha256": row["parentArtifactSha256"],
        "parentAuthority": "published-exact-current-candidate",
        "sourceForceRunId": row["sourceRepairRunId"],
        "failureClass": "media_extraction_gap",
        "signature": "source-pinned-force-player-html-without-terminal",
        "profile": row["sourceProfile"],
        "executionObserved": True,
        "generationAttemptObserved": False,
        "causalExerciseObserved": True,
        "successes": 0,
        "failures": 1,
        "consecutiveFailures": 1,
        "lastOutcome": "exploration_progress_nonpublishable",
        "networkExecutionSummary": {
            "deepestStage": "player",
            "providerRequestCount": int(row["providerRequestCount"]),
            "successfulPlayerResponseCount": int(row["successfulPlayerResponseCount"]),
            "playerResponseKinds": list(row["playerResponseKinds"]),
        },
        "networkExecutionDelta": {
            "providerRequestDelta": int(row["providerRequestDelta"]),
            "successfulPlayerResponseDelta": int(row["successfulPlayerResponseDelta"]),
        },
        "publicationAllowed": False,
        "productionWritesAllowed": False,
        "proofAuthority": False,
    }]


def build_known_family_exhaustion_blueprints(
    learning_entries: list[dict[str, Any]],
    repair_memory: dict[str, Any],
    deferred_providers: set[str],
    *,
    existing_executable_profiles: set[str] | None = None,
    root: Path = SCRIPTS.parent,
) -> list[dict[str, Any]]:
    """Escalate execution-observed known-family negatives into executable evolution.

    A learning repair scope is scheduling metadata and previously produced no
    architecture blueprint. This path is anchored to the planner failure family
    and an installed profile that was actually executed and rejected.
    """
    deferred = {
        str(value or "").strip().casefold()
        for value in deferred_providers
        if str(value or "").strip()
    }
    if not deferred:
        return []
    installed = (
        fully_installed_repair_profiles(root)
        if existing_executable_profiles is None
        else set(existing_executable_profiles)
    )
    planner_profiles = planner_failure_profiles(root)
    rows = [
        *[row for row in learning_entries if isinstance(row, dict)],
        *[
            row for row in repair_memory.get("entries") or []
            if isinstance(row, dict)
        ],
    ]
    failed: dict[str, dict[str, set[str]]] = {}
    failure_recency: dict[str, dict[str, Any]] = {}
    negative_rows: list[tuple[str, str, str, Any, str, dict[str, Any]]] = []
    latest_parent: dict[str, tuple[Any, str]] = {}

    for row in rows:
        if row.get("executionObserved") is not True:
            continue
        provider = str(row.get("providerId") or "").strip().casefold()
        if provider not in deferred:
            continue

        stamp = observation_timestamp(row.get("lastObservedAt"))
        if stamp is None and row.get("generationAttemptObserved") is not True:
            stamp = observation_timestamp(row.get("lastSeenAt"))
        parent_artifact = architecture_parent_artifact(row)
        if stamp is not None and parent_artifact:
            previous_parent = latest_parent.get(provider)
            if previous_parent is None or stamp > previous_parent[0]:
                latest_parent[provider] = (stamp, parent_artifact)

        failure = effective_causal_failure_class(row)
        profile = str(row.get("profile") or "").strip()
        if (
            failure not in EXECUTABLE_FAILURE_REPAIR_SCOPES
            or not re.fullmatch(r"[a-z][a-z0-9_]*_v\d+", profile)
        ):
            continue
        try:
            failures = max(
                int(row.get("failures") or 0),
                int(row.get("consecutiveFailures") or 0),
            )
            successes = int(row.get("successes") or 0)
            consecutive = int(row.get("consecutiveFailures") or 0)
        except (TypeError, ValueError):
            continue
        if failures <= 0 or (successes > 0 and consecutive <= 0):
            continue
        negative_rows.append(
            (provider, failure, profile, stamp, parent_artifact, row)
        )

    frontier_rows: dict[str, list[tuple[int, Any, str]]] = {}
    for provider, failure, profile, stamp, parent_artifact, row in negative_rows:
        current_parent = latest_parent.get(provider, (None, ""))[1]
        # Once an exact current parent is known, old/legacy parent negatives are
        # history only. They cannot authorize Architecture on materially
        # different provider bytes.
        if current_parent and parent_artifact != current_parent:
            continue
        failed.setdefault(provider, {}).setdefault(failure, set()).add(profile)
        if stamp is None or not architecture_frontier_safe(row, failure):
            continue
        frontier_rows.setdefault(provider, []).append(
            (architecture_frontier_stage_rank(row), stamp, failure)
        )

    # Within one exact parent, depth is monotone: a later search/content replay
    # cannot erase an earlier player/source frontier. Timestamp is only a
    # tiebreaker among observations at the same deepest stage.
    for provider, candidates in frontier_rows.items():
        deepest = max(rank for rank, _stamp, _failure in candidates)
        for rank, stamp, failure in candidates:
            if rank != deepest:
                continue
            previous = failure_recency.setdefault(provider, {}).get(failure)
            if previous is None or stamp > previous:
                failure_recency[provider][failure] = stamp

    player_script_resource_evidence: set[str] = set()
    external_player_response_exhausted: set[str] = set()
    for provider, failure, _profile, _stamp, parent_artifact, row in negative_rows:
        if failure != "media_extraction_gap":
            continue
        current_parent = latest_parent.get(provider, (None, ""))[1]
        if current_parent and parent_artifact != current_parent:
            continue
        summary = row.get("networkExecutionSummary")
        if not isinstance(summary, dict):
            continue
        if (
            _profile == "external_player_script_request_bootstrap_v1"
            and str(row.get("lastOutcome") or "") in {
                "rejected", "exploration_progress_nonpublishable",
            }
            and str(summary.get("deepestStage") or "") == "player"
            and "html" in {
                str(v or "").casefold()
                for v in summary.get("playerResponseKinds") or []
            }
            and int(summary.get("successfulPlayerResponseCount") or 0) > 0
            and architecture_frontier_safe(row, failure)
        ):
            external_player_response_exhausted.add(provider)
        try:
            count = max(0, int(summary.get("playerScriptResourceCount") or 0))
        except (TypeError, ValueError, OverflowError):
            count = 0
        origins = {
            str(value or "").strip().casefold()
            for value in summary.get("playerScriptResourceOrigins") or []
        }
        locations = {
            str(value or "").strip().casefold()
            for value in summary.get("playerScriptResourceLocations") or []
        }
        if count > 0 and "same_origin" in origins and locations & {"src_attribute", "inline_import"}:
            player_script_resource_evidence.add(provider)

    grouped: dict[tuple[str, str, str, str], dict[str, Any]] = {}
    priority_rank = {
        failure: index for index, failure in enumerate(EXECUTABLE_FAILURE_PRIORITY)
    }
    for provider in sorted(failed):
        selected: tuple[
            str, str, str, str, set[str], dict[str, str] | None, int
        ] | None = None
        provider_failures = [
            failure for failure in EXECUTABLE_FAILURE_PRIORITY
            if failed[provider].get(failure)
        ]
        provider_failures.sort(key=lambda failure: (
            0 if failure_recency.get(provider, {}).get(failure) is not None else 1,
            -failure_recency[provider][failure].timestamp()
            if failure_recency.get(provider, {}).get(failure) is not None else 0.0,
            priority_rank[failure],
        ))
        # A timestamped executed frontier is causal state, not merely another
        # candidate in a static priority list. If its newest installed child is
        # still untried, stop there; falling back to an older historical failure
        # would regress the architecture layer and reopen already-surpassed debt.
        if (
            provider_failures
            and failure_recency.get(provider, {}).get(provider_failures[0]) is not None
        ):
            provider_failures = provider_failures[:1]
        for failure in provider_failures:
            provider_failed = failed[provider].get(failure, set())
            ordered = planner_profiles.get(failure) or []
            executed_parents = [
                profile for profile in ordered
                if profile in provider_failed and profile in installed
            ]
            if not executed_parents:
                continue
            parent = executed_parents[0]
            match = re.fullmatch(r"(.+)_v(\d+)", parent)
            if match is None:
                continue
            base = match.group(1)
            # The external-script bootstrap has one causally distinct successor:
            # response-derived continuation. A numeric v2 would replay the same
            # method family and can also bypass exact-parent evidence when an
            # unrelated newer-parent row becomes the only retained negative.
            if parent == "external_player_script_request_bootstrap_v1":
                if (
                    provider in player_script_resource_evidence
                    and provider in external_player_response_exhausted
                    and PLAYER_RESPONSE_CONTINUATION_ESCALATION["strategyId"] not in installed
                ):
                    selected = (
                        failure,
                        parent,
                        PLAYER_RESPONSE_CONTINUATION_ESCALATION["strategyId"],
                        EXECUTABLE_FAILURE_REPAIR_SCOPES[failure],
                        provider_failed,
                        PLAYER_RESPONSE_CONTINUATION_ESCALATION,
                        0,
                    )
                break
            family_versions = sorted(
                (
                    (int(version.group(1)), profile)
                    for profile in installed
                    if (version := re.fullmatch(rf"{re.escape(base)}_v(\d+)", profile))
                ),
                key=lambda item: item[0],
            )
            parent_version = int(match.group(2))
            executed_children = [
                profile
                for version, profile in family_versions
                if version > parent_version and profile in provider_failed
            ]
            saturated = SATURATED_METHOD_ESCALATIONS.get((failure, base))
            if (
                saturated is not None
                and len(executed_children) >= MAX_EXECUTED_CHILDREN_PER_METHOD
            ):
                requirement = str(saturated.get("evidenceRequirement") or "")
                if (
                    requirement == "same_origin_player_script_resource"
                    and provider not in player_script_resource_evidence
                ):
                    # The method is exhausted, but the proposed successor must
                    # be chosen from observed player structure rather than from
                    # a guessed label. Stop vN minting and wait for the bounded
                    # structural observation to identify the missing primitive.
                    break
                target = saturated["strategyId"]
                # Once the distinct method exists, replay/negative memory owns
                # its next decision. Never keep minting request-contract vN
                # children or reopen an older causal family behind it.
                if target in installed:
                    # A distinct external-script executor was *actually*
                    # exercised and returned successful player HTML without
                    # media. Only then consider a new response-continuation
                    # capability. Installed-but-untried remains a strict veto.
                    if (
                        target == "external_player_script_request_bootstrap_v1"
                        and target in provider_failed
                        and provider in player_script_resource_evidence
                        and provider in external_player_response_exhausted
                        and PLAYER_RESPONSE_CONTINUATION_ESCALATION["strategyId"] not in installed
                    ):
                        selected = (
                            failure,
                            target,
                            PLAYER_RESPONSE_CONTINUATION_ESCALATION["strategyId"],
                            EXECUTABLE_FAILURE_REPAIR_SCOPES[failure],
                            provider_failed,
                            PLAYER_RESPONSE_CONTINUATION_ESCALATION,
                            len(executed_children),
                        )
                    break
                selected = (
                    failure,
                    parent,
                    target,
                    EXECUTABLE_FAILURE_REPAIR_SCOPES[failure],
                    provider_failed,
                    saturated,
                    len(executed_children),
                )
                break

            # Never generate over a NEWER installed implementation that this
            # provider has not execution-negatively exercised yet. Older
            # superseded versions are not a prerequisite: requiring v1 to fail
            # after v2 has already been causally exercised creates a deadlock
            # where the newest mechanism can never evolve.
            if any(
                version > parent_version and profile not in provider_failed
                for version, profile in family_versions
            ):
                continue
            next_version = (
                family_versions[-1][0] if family_versions else parent_version
            ) + 1
            selected = (
                failure,
                parent,
                f"{base}_v{next_version}",
                EXECUTABLE_FAILURE_REPAIR_SCOPES[failure],
                provider_failed,
                None,
                len(executed_children),
            )
            break
        if selected is None:
            continue
        (
            failure, parent, target, repair_scope, provider_failed,
            saturated_escalation, same_method_count,
        ) = selected
        key = (failure, parent, target, repair_scope)
        group = grouped.setdefault(key, {
            "providers": set(),
            "failedProfiles": set(),
            "saturatedEscalation": saturated_escalation,
            "sameMethodExecutedChildCount": 0,
        })
        group["providers"].add(provider)
        group["failedProfiles"].update(provider_failed)
        group["sameMethodExecutedChildCount"] = max(
            int(group.get("sameMethodExecutedChildCount") or 0),
            int(same_method_count),
        )

    output: list[dict[str, Any]] = []
    for (failure, parent, target, repair_scope), state in sorted(grouped.items()):
        providers = sorted(state["providers"])
        failed_profiles = sorted(state["failedProfiles"])
        diagnosis = diagnose_gap(
            failure_class=failure,
            profile=parent,
            exhausted_profiles=failed_profiles,
        )
        if not diagnosis.needs_new_strategy or diagnosis.gap_kind != "known_family_exhausted":
            continue
        row = synthesize_gap_blueprint(providers, diagnosis)
        saturated_escalation = (
            state.get("saturatedEscalation")
            if isinstance(state.get("saturatedEscalation"), dict)
            else None
        )
        row.update({
            "strategyId": target,
            "evolvesFromStrategyId": parent,
            "groupId": f"known-family-exhaustion|{failure}|{parent}",
            "repairScope": repair_scope,
            "failureClass": failure,
            "gapKind": "known_family_exhausted",
            "requiresNewExecutableRepairProfile": True,
            "existingExecutableRepairProfile": False,
            "forcePromotionEligible": True,
            "forcePromotionReason": (
                "execution-observed-method-family-exhaustion"
                if saturated_escalation is not None
                else "execution-observed-known-family-exhaustion"
            ),
            "exhaustedStrategyIds": failed_profiles,
            "methodFamilySaturated": saturated_escalation is not None,
            "sameMethodExecutedChildCount": int(
                state.get("sameMethodExecutedChildCount") or 0
            ),
            "causalTrigger": (
                saturated_escalation["causalTrigger"]
                if saturated_escalation is not None
                else (
                    "A deferred or explicitly FORCE-targeted Repair representative has execution-observed "
                    f"negative evidence for installed {failure} mechanisms, including {parent}; "
                    "no newer installed implementation of that mechanism family remains untried."
                )
            ),
            "method": (
                saturated_escalation["method"]
                if saturated_escalation is not None
                else (
                    f"derive a semantically new executable child {target} from {parent}; "
                    "change evidence or transition primitives rather than numeric budgets, preserve "
                    "the causal failure family, and require applied-byte playback and identity proof "
                    "before sibling transfer"
                )
            ),
            "requiresHumanMerge": True,
        })
        output.append(row)
    return output


def build_strategy_blueprints(
    batch_plan: dict[str, Any],
    deferred_providers: set[str],
    failed_profiles_by_provider: dict[str, set[str]] | None = None,
    existing_executable_profiles: set[str] | None = None,
) -> list[dict[str, Any]]:
    """Turn census repair families into bounded, reviewable new-strategy designs.

    These are architecture blueprints and the same strategy ids may be executed
    sandbox-only by Learning after bounded g2..g5 exhaustion. They never gain
    production mutation authority from this proposal: playback/identity proof,
    non-regression, and the normal publication gate remain mandatory.
    """
    templates: dict[str, dict[str, Any]] = {
        "route-to-terminal": {
            "strategyId": "route_transition_graph_v1",
            "causalTrigger": "catalogue/detail route is live and identity-qualified but no terminal/player media is reached",
            "method": "start from retained route proof; traverse only identity-correlated detail/player/server transitions; learn reusable route shapes without copying provider domains",
            "requiredEvidence": ["retained route proof", "same-work identity correlation", "terminal/player response trace"],
            "acceptanceProof": ["playback-verified media", "content identity not contradicted", "no green-lane regression"],
        },
        "terminal-extraction": {
            "strategyId": "terminal_transition_graph_v1",
            "causalTrigger": "retained chain hit reaches player/resolver territory but media extraction/validation is incomplete",
            "method": "replay retained chain hit first; classify terminal host/player family; apply bounded extractor/resolver capability and follow only scored player/media transitions",
            "requiredEvidence": ["retained chain hit", "terminal host/player family", "response/body route proof"],
            "acceptanceProof": ["playback-verified media", "terminal identity preserved", "no green-lane regression"],
        },
        "transport": {
            "strategyId": "transport_request_differential_v1",
            "causalTrigger": "provider request fails with HTTP/network exception before a code-level causal defect is proven",
            "method": "compare GitHub Node transport with representative native TV/mobile HTTP policy first; if native-like transport succeeds, classify harness mismatch; mutate provider code only when the same request fails under representative transport with implementation evidence",
            "requiredEvidence": ["sanitized request shape", "GitHub transport verdict", "representative native-transport verdict"],
            "acceptanceProof": ["causal transport classification", "provider mutation only after harness mismatch excluded", "no credential/challenge-token fabrication"],
        },
        "candidate-replay": {
            "strategyId": "candidate_divergence_trace_v1",
            "causalTrigger": "historical candidate/playback proof exists but current bytes no longer reproduce it",
            "method": "replay the exact retained fixture and proof path against current bytes before discovery; diff route/data/runtime changes and repair only the first proven divergence",
            "requiredEvidence": ["retained candidate fixture", "historical proof metadata", "current replay trace"],
            "acceptanceProof": ["current playback re-proven", "historical identity preserved", "no unrelated provider mutation"],
        },
        "harness-compatibility": {
            "strategyId": "representative_native_transport_alignment_v1",
            "causalTrigger": "GitHub Node/browser transport is challenged or diverges before provider-code breakage is established",
            "method": "use census harnessTransportClass to replay provider-owned safe routes under the closest audited native TV/mobile HTTP policy; classify native-policy-reachable, browser-profile-only, native-policy-inconclusive or all-transports-challenged before any provider mutation",
            "requiredEvidence": ["sanitized provider-owned route", "GitHub browser/profile matrix", "audited native transport policy result"],
            "acceptanceProof": ["harness/client divergence classified", "browser or native transport reachability is not promoted to playback", "provider JS mutation remains forbidden without implementation evidence"],
        },
    }
    failed_profiles_by_provider = failed_profiles_by_provider or {}
    installed_profiles = (
        fully_installed_repair_profiles()
        if existing_executable_profiles is None
        else set(existing_executable_profiles)
    )
    blueprints: list[dict[str, Any]] = []
    for group in batch_plan.get("groups") or []:
        if not isinstance(group, dict):
            continue
        scope = str(group.get("repairScope") or "").strip().casefold()
        template = templates.get(scope)
        if not template:
            continue
        group_providers = {
            str(value or "").strip().casefold()
            for value in group.get("providers") or []
            if str(value or "").strip()
        }
        providers = sorted(
            group_providers
            if scope == "harness-compatibility"
            else group_providers & deferred_providers
        )
        if not providers:
            continue
        row = dict(template)
        strategy_evolved = False
        if scope != "harness-compatibility":
            strategy_id = str(row.get("strategyId") or "").strip()
            exhausted_providers = [
                provider
                for provider in providers
                if strategy_id in failed_profiles_by_provider.get(provider, set())
            ]
            if exhausted_providers:
                exhausted_profiles = {
                    profile
                    for provider in exhausted_providers
                    for profile in failed_profiles_by_provider.get(provider, set())
                    if profile
                }
                match = re.fullmatch(r"(.+)_v(\d+)", strategy_id)
                base = match.group(1) if match else strategy_id
                version = int(match.group(2)) + 1 if match else 2
                while f"{base}_v{version}" in exhausted_profiles:
                    version += 1
                evolved_id = f"{base}_v{version}"
                row["evolvesFromStrategyId"] = (
                    f"{base}_v{version - 1}"
                    if f"{base}_v{version - 1}" in installed_profiles
                    else strategy_id
                )
                row["strategyId"] = evolved_id
                row["exhaustedStrategyIds"] = sorted(exhausted_profiles)
                row["existingExecutableRepairProfile"] = evolved_id in installed_profiles
                row["method"] = (
                    (
                        f"replay already installed executable Repair strategy {evolved_id} "
                        "against current-byte evidence before another FORCE evolution; "
                        "preserve playback/identity/non-regression gates"
                    )
                    if evolved_id in installed_profiles
                    else (
                        f"derive and implement a genuinely new executable Repair strategy {evolved_id} "
                        f"from negative evidence for exhausted {strategy_id}; preserve the causal intent "
                        "of the prior method without reusing its implementation, register the new profile "
                        "in Repair planning/runtime, and require targeted playback/identity proof"
                    )
                )
                providers = exhausted_providers
                strategy_evolved = True
        transport_signature = str(group.get("transportSignature") or "").strip().casefold()
        dominant_issues = {
            str(value or "").strip().casefold()
            for value in group.get("dominantIssues") or []
            if str(value or "").strip()
        }
        # Retained/historical ROUTE PROVEN is not today's successful
        # detail/player/identity traversal. The real 4khdhub FORCE 42504716876
        # had provider_network_zero_result and only lookup/none depths, yet the
        # template falsely asserted that detail was live and identity-qualified.
        # Do not evolve route_transition_graph_v53 on that unsupported premise.
        observed_depths = {
            str(value or "").strip().casefold().replace("-", "_")
            for value in group.get("evidenceDepths") or []
            if str(value or "").strip()
        }
        has_detail_frontier = bool(observed_depths & {
            "detail", "episode", "player", "media", "reader", "terminal", "stream",
        })
        if scope == "route-to-terminal" and not has_detail_frontier:
            row.update({
                "causalTrigger": (
                    "retained route authority exists, but current detail/player "
                    "and same-work identity evidence has not been established"
                ),
                "method": (
                    "requalify the retained provider-owned route against current "
                    "bytes and the exact movie/episode fixture; separate network, "
                    "search and harness failure before generating a new terminal "
                    "traversal. Do not silently treat historical route labels as "
                    "current executable evidence"
                ),
                "requiredEvidence": [
                    "current provider-owned detail/player HTTP evidence",
                    "current same-work TMDB and episode correlation",
                    "current route/transport failure differential",
                ],
                "currentRouteEvidenceReady": False,
                "currentObservedDepths": sorted(observed_depths),
            })
        elif scope == "route-to-terminal":
            row["currentRouteEvidenceReady"] = True
            row["currentObservedDepths"] = sorted(observed_depths)
        if scope == "harness-compatibility":
            if transport_signature == "residential-exit-all-challenged":
                row.update({
                    "strategyId": "persistent_challenge_session_boundary_v1",
                    "causalTrigger": "browser/direct/native-like transports remain challenged even through the private residential exit",
                    "method": "keep provider mutation disabled; isolate whether a legitimate browser session state/JavaScript challenge is required, prototype only a bounded provider-domain session bridge, and retain environment-blocked status unless the same mechanism is reproducible without fabricated challenge tokens",
                    "requiredEvidence": ["GitHub profile matrix", "residential profile matrix", "sanitized browser-session state requirement"],
                    "acceptanceProof": ["challenge/session cause reproduced", "no challenge-token fabrication", "no cross-provider cookie/session leakage", "playback proof required before functional promotion"],
                })
            elif transport_signature == "browser-profile-only-both-networks" and "network_exception" in dominant_issues:
                row.update({
                    "strategyId": "native_tls_browser_differential_v1",
                    "causalTrigger": "Chromium reaches content on GitHub and residential networks while native-like HTTP stacks fail before provider logic completes",
                    "method": "compare audited native TLS/SNI/ALPN/DNS/redirect behavior against Chromium, then prototype a platform transport compatibility layer or alternate audited native stack; never patch provider JavaScript to hide a client TLS defect",
                    "requiredEvidence": ["browser success on both networks", "native stack exception class", "sanitized TLS/client differential"],
                    "acceptanceProof": ["native transport reaches the same provider-owned route", "no provider-code mutation", "TV/mobile/desktop non-regression"],
                })
            elif transport_signature.startswith("browser-profile-only"):
                row.update({
                    "strategyId": "browser_session_transport_bridge_v1",
                    "causalTrigger": "a real browser session reaches provider content while direct/native-like fetch remains challenged or inconclusive",
                    "method": "isolate the minimal browser-only requirement (JavaScript execution, cookie/session continuity, redirect or fetch semantics) and prototype an opt-in provider-domain browser-backed transport bridge with strict domain/session isolation and platform capability gates",
                    "requiredEvidence": ["browser success", "native/direct failure", "minimal session/JavaScript requirement"],
                    "acceptanceProof": ["same provider route succeeds through the bounded bridge", "cookies/session remain provider-scoped", "no provider-code mutation", "playback proof required before status promotion"],
                })
        force_target_layer = {
            "route-to-terminal": "core",
            "terminal-extraction": "core",
            "candidate-replay": "core",
            "transport": "network",
        }.get(scope, "harness" if scope == "harness-compatibility" else "core")
        force_promotable = (
            scope != "harness-compatibility"
            and strategy_evolved
            and bool(providers)
            and not row.get("existingExecutableRepairProfile", False)
            and all(bool(failed_profiles_by_provider.get(provider)) for provider in providers)
            and (scope != "route-to-terminal" or has_detail_frontier)
        )
        row.update({
            "groupId": str(group.get("groupId") or ""),
            "repairScope": scope,
            "targetLayer": force_target_layer,
            "forcePromotionEligible": force_promotable,
            "requiresNewExecutableRepairProfile": (
                strategy_evolved and not row.get("existingExecutableRepairProfile", False)
            ),
            "forcePromotionReason": (
                "already-installed-profile-replay-first"
                if row.get("existingExecutableRepairProfile", False)
                else "deferred-known-family-exhaustion"
                if force_promotable
                else "current-route-identity-proof-unavailable"
                if scope == "route-to-terminal" and not has_detail_frontier
                else "diagnostic-only-or-no-exhaustion-proof"
            ),
            "transportSignature": transport_signature or "not-applicable",
            "capabilityStrategy": str(group.get("capabilityStrategy") or "unknown"),
            "providers": providers,
            "providerCount": len(providers),
            "runtimeFamilies": sorted({
                str(value or "").strip()
                for value in group.get("runtimeFamilies") or []
                if str(value or "").strip()
            }),
            "dominantIssues": sorted(dominant_issues),
            "harnessTransportClasses": sorted({
                str(value or "").strip()
                for value in group.get("harnessTransportClasses") or []
                if str(value or "").strip()
            }),
            "negativeMemorySignature": (
                f"strategy:{row['strategyId']}|scope:{scope}|"
                f"capability:{str(group.get('capabilityStrategy') or 'unknown')}|"
                f"transport:{transport_signature or 'not-applicable'}"
            ),
            "reentryPolicy": (
                "proposal -> executable harness contract -> native differential proof -> census refresh"
                if scope == "harness-compatibility"
                else "proposal -> executable contract -> Learning/Lab proof -> Core Repair eligibility"
            ),
            "productionWritesAllowed": False,
            "requiresHumanMerge": True,
        })
        blueprints.append(row)
    return blueprints



def source_contract_deferred_state_matches(
    queue_state: dict[str, Any],
    queue_summary: dict[str, Any],
    providers: list[str],
    expected_status: str,
) -> bool:
    """Validate provider-local source frontier state, with legacy fallback.

    New queue artifacts carry sourceContractProviderStates. Older historical
    artifacts used one global sourceContractFamilyExecutableStatus and remain
    readable for audit/replay only.
    """
    normalize = lambda value: str(value or "").strip().casefold().replace("_", "-")
    state_map = queue_state.get("sourceContractProviderStates")
    summary_map = queue_summary.get("sourceContractProviderStates")
    if isinstance(state_map, dict) or isinstance(summary_map, dict):
        if not isinstance(state_map, dict) or not isinstance(summary_map, dict):
            return False
        for provider in providers:
            key = normalize(provider)
            state_value = ""
            summary_value = ""
            for raw_key, raw_value in state_map.items():
                if normalize(raw_key) == key:
                    state_value = str(raw_value or "").strip()
                    break
            for raw_key, raw_value in summary_map.items():
                if normalize(raw_key) == key:
                    summary_value = str(raw_value or "").strip()
                    break
            if state_value != expected_status or summary_value != expected_status:
                return False
        return True
    return (
        queue_state.get("sourceContractFamilyExecutableStatus") == expected_status
        and queue_summary.get("sourceContractFamilyExecutableStatus") == expected_status
    )


def source_contract_family_blueprint(
    queue_state: dict[str, Any],
    queue_summary: dict[str, Any],
    *,
    installed_source_family: bool | None = None,
) -> dict[str, Any] | None:
    """Architectural handoff for a proved-infrastructure, NOT proved-playback gap.

    A string from the model or a generic zero-stream symptom is insufficient:
    only the independently source-pinned native-joined queue's typed evidence
    may ask FORCE to synthesize a new, *Brain-owned* family executor.
    """
    if not isinstance(queue_state, dict) or not isinstance(queue_summary, dict):
        return None
    if installed_source_family is None:
        installed_source_family = source_family_parser_installed(SCRIPTS.parent)
    if installed_source_family:
        return None
    if (queue_state.get("sourceContractFamilyEvidenceAuthority")
            != "native-parent-and-independent-source-exact-current-js-diagnostic-only"):
        return None
    providers = queue_state.get("sourceContractFamilyDeferredProviders")
    summary = queue_summary.get("sourceContractFamilyDeferredProviders")
    if (not isinstance(providers, list) or not isinstance(summary, list)
            or not 1 <= len(providers) <= 24
            or type(queue_state.get("sourceContractFamilyDeferredProviderCount")) is not int
            or queue_state["sourceContractFamilyDeferredProviderCount"] != len(providers)
            or type(queue_summary.get("sourceContractFamilyDeferredProviderCount")) is not int
            or queue_summary["sourceContractFamilyDeferredProviderCount"] != len(summary)):
        return None
    if not source_contract_deferred_state_matches(
            queue_state, queue_summary, providers, "new_family_required"
    ):
        return None
    normalized = [
        str(x or "").strip().casefold().replace("_", "-")
        for x in providers
    ]
    if (len(set(normalized)) != len(normalized)
            or any(not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,79}", p)
                   for p in normalized)
            or sorted(normalized) != sorted(str(x or "").strip().casefold().replace("_","-")
                                            for x in summary)):
        return None
    if not set(normalized).issubset({
        str(p or "").strip().casefold().replace("_", "-")
        for p in queue_state.get("deferredRepairProviders") or []
    }):
        return None
    return {
        "strategyId": "catalogue_inline_token_episode_source_family_v1",
        "groupId": "native-attested-independent-source-contract",
        "failureFamily": "catalogue_inline_episode_source",
        "targetLayer": "brain",
        "gapKind": "missing_source_contract_family_executable",
        "requiresNewExecutableRepairProfile": False,
        "requiresNewSourceFamilyLego": True,
        "forcePromotionEligible": True,  # Only an allowlisted Brain-layer candidate
        "providers": sorted(normalized),
        "providerCount": len(normalized),
        "causalTrigger": (
            "Official Android TV observed an episode JavaScript resource missing "
            "or replaced by HTML and zero extracted streams; independent runner "
            "observed inline epsN arrays, opaque lien identifiers and epsJeton "
            "on a separate catalogue path. No domain, episode, media or client "
            "playback identity has been verified."
        ),
        "method": (
            "Create a generic Brain-owned inline catalogue family executor and "
            "its regression tests; discover the catalogue slug and season/voice "
            "from real current source; reference hypothesis: epsN is a reader "
            "slot and the array index selects the episode, not the inverse. "
            "Verify this hypothesis on the exact current source; parse opaque identifiers "
            "without ever evaluating upstream scripts, resolve an allowlisted "
            "same-origin token API only in an isolated client test, and pass "
            "the result to existing trusted terminal-media validation. Never "
            "hard-code an Anime-Sama URL, slug, token or bypass legacy playback "
            "gates. Preserve other provider families, audio and subtitles."
        ),
        "requiredEvidence": [
            "exact current JS bytes plus native TV run/fixture/source SHA",
            "independent read-only source shape and selected episode index",
            "current source-owned token resolver response and output contract",
            "negative memory for exhausted script/route/adaptive profiles",
        ],
        "acceptanceProof": [
            "Brain-generated bounded family code and unit test compile",
            "candidate mutation actually generated, applied and rematerialized",
            "source-pinned episode season, title, voice and player differ correctly",
            "official NuvioTV decoded correct video and audio with terminal segments",
            "representative compatible sibling and native client non-regression",
        ],
        "negativeMemorySignature": "source-family:catalogue-inline-token-v2-reader-axis",
        "sourceContractReference": "independent-implementation-414c9bc8c8c2b904232264f279d9b4e814c4bde9",
        "episodeAxisHypothesis": "reader-slot-arrays-episode-index-within-slot",
        "episodeAxisVerifiedOnOfficialClient": False,
        "sourceCompilerContract": "reader-matrix-v2",
        "reentryPolicy": (
            "Brain family synthesis -> isolated compile -> exact current-byte "
            "rematerialize -> official NuvioTV episode/media/audio -> sibling "
            "non-regression -> Core eligibility; no direct publication"
        ),
        "productionWritesAllowed": False,
        "providerPublicationAuthority": False,
        "requiresHumanMerge": True,
    }


def source_contract_resolver_blueprint(
    queue_state: dict[str, Any],
    queue_summary: dict[str, Any],
    *,
    installed_parser: bool | None = None,
    installed_resolver: bool | None = None,
) -> dict[str, Any] | None:
    """Promote sanitized V2 source evidence into a bounded executable Repair capability."""
    if not isinstance(queue_state, dict) or not isinstance(queue_summary, dict):
        return None
    if installed_parser is None:
        installed_parser = source_family_parser_installed(SCRIPTS.parent)
    if installed_resolver is None:
        installed_resolver = source_family_resolver_installed(SCRIPTS.parent)
    if not installed_parser or installed_resolver:
        return None
    if (
        queue_state.get("sourceContractFamilyEvidenceAuthority")
        != "native-parent-and-independent-source-exact-current-js-diagnostic-only"
        or queue_state.get("sourceContractResolverContract") != RESOLVER_CONTRACT
        or queue_summary.get("sourceContractResolverContract") != RESOLVER_CONTRACT
    ):
        return None
    providers = queue_state.get("sourceContractFamilyDeferredProviders")
    summary = queue_summary.get("sourceContractFamilyDeferredProviders")
    resolver = queue_state.get("sourceContractResolverProviders")
    resolver_summary = queue_summary.get("sourceContractResolverProviders")
    if (
        not isinstance(providers, list) or not isinstance(summary, list)
        or not isinstance(resolver, list) or not isinstance(resolver_summary, list)
        or not 1 <= len(providers) <= 24
        or type(queue_state.get("sourceContractFamilyDeferredProviderCount")) is not int
        or queue_state["sourceContractFamilyDeferredProviderCount"] != len(providers)
        or type(queue_summary.get("sourceContractFamilyDeferredProviderCount")) is not int
        or queue_summary["sourceContractFamilyDeferredProviderCount"] != len(summary)
        or type(queue_state.get("sourceContractResolverProviderCount")) is not int
        or queue_state["sourceContractResolverProviderCount"] != len(resolver)
        or type(queue_summary.get("sourceContractResolverProviderCount")) is not int
        or queue_summary["sourceContractResolverProviderCount"] != len(resolver_summary)
    ):
        return None
    if not source_contract_deferred_state_matches(
            queue_state, queue_summary, providers, "resolver_family_required"
    ):
        return None
    normalize = lambda values: [
        str(x or "").strip().casefold().replace("_", "-") for x in values
    ]
    normalized = normalize(providers)
    if (
        len(set(normalized)) != len(normalized)
        or any(not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,79}", p) for p in normalized)
        or sorted(normalized) != sorted(normalize(summary))
        or not set(normalized).issubset(set(normalize(resolver)))
        or not set(normalized).issubset(set(normalize(resolver_summary)))
        or not set(normalized).issubset(set(normalize(queue_state.get("deferredRepairProviders") or [])))
    ):
        return None
    return {
        "strategyId": "catalogue_inline_token_resolver_v2",
        "evolvesFromStrategyId": "runtime_response_salvage_v1",
        "groupId": "native-attested-independent-source-resolver-contract",
        "failureFamily": "catalogue_inline_episode_source",
        "repairScope": "terminal-extraction",
        "targetLayer": "brain",
        "gapKind": "missing_source_token_resolver_executable",
        "requiresNewExecutableRepairProfile": True,
        "requiresNewSourceFamilyLego": False,
        "forcePromotionEligible": True,
        "providers": sorted(normalized),
        "providerCount": len(normalized),
        "causalTrigger": (
            "The V1 reader-matrix parser is installed and replayed, but the provider still "
            "returns zero streams. Exact-parent independent diagnostics observed opaque lien "
            "identifiers plus epsJeton and one same-origin resolver response with HTTP 200, "
            "JSON object, URL field and HTTPS output. This is diagnostic source evidence only."
        ),
        "method": (
            "Generate a reusable typed opaque-token resolver profile. Preserve lien identifiers "
            "during episode selection, extract the source-owned token without evaluating scripts, "
            "resolve only the same-origin /api/lien.php contract, accept only an HTTPS URL field, "
            "then hand it to existing trusted media extraction. Never persist token/id/response URL."
        ),
        "requiredEvidence": [
            "installed and revalidated reader-matrix V1 parser",
            "exact current provider bytes plus official Android TV zero-extraction parent",
            "sanitized same-origin resolver HTTP/JSON/HTTPS contract",
        ],
        "acceptanceProof": [
            "typed Brain resolver program compiled and wired into all Repair selection gates",
            "candidate bytes actually differ, compile, rematerialize and replay",
            "official NuvioTV decodes the correct requested episode with audio",
            "compatible sibling non-regression before family fanout",
        ],
        "negativeMemorySignature": "source-family:catalogue-inline-token-resolver-v2",
        "sourceCompilerContract": "opaque-token-resolver-v1",
        "resolverContract": RESOLVER_CONTRACT,
        "episodeAxisVerifiedOnOfficialClient": False,
        "productionWritesAllowed": False,
        "providerPublicationAuthority": False,
        "requiresHumanMerge": True,
    }


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--learning-state", type=Path, required=True)
    p.add_argument("--policy", type=Path, required=True)
    p.add_argument("--self-config", type=Path, required=True)
    p.add_argument("--workflow", type=Path, required=True)
    p.add_argument("--targeted-lab", type=Path)
    p.add_argument("--target-selection", type=Path)
    p.add_argument("--route-report", type=Path)
    p.add_argument("--route-fallback", type=Path)
    p.add_argument("--queue-summary", type=Path)
    p.add_argument("--queue-state", type=Path)
    p.add_argument("--batch-plan", type=Path)
    p.add_argument("--architecture-force", action="store_true")
    p.add_argument("--force-target-provider", default="")
    p.add_argument("--repair-negative-memory", type=Path, default=SCRIPTS.parent / "automation" / "brain-repair-memory.json")
    p.add_argument("--llm-batch", type=Path)
    p.add_argument("--output-policy", type=Path, required=True)
    p.add_argument("--summary", type=Path, required=True)
    p.add_argument("--markdown", type=Path, required=True)
    a = p.parse_args()

    state = load_json(a.learning_state)
    policy = load_json(a.policy)
    self_config = load_json(a.self_config)
    targeted = load_optional(a.targeted_lab)
    targeted_rows = (
        [row for row in targeted.get("providers") or [] if isinstance(row, dict)]
        if isinstance(targeted.get("providers"), list)
        else ([targeted] if targeted else [])
    )
    queue_summary = load_optional(a.queue_summary)
    queue_state = load_optional(a.queue_state)
    batch_plan = load_optional(a.batch_plan)
    llm_batch = load_jsonl(a.llm_batch)
    raw_force_target = str(a.force_target_provider or "").strip().casefold().replace("_", "-")
    if raw_force_target and not a.architecture_force:
        raise ValueError("--force-target-provider requires --architecture-force")
    if a.architecture_force and not raw_force_target:
        raise ValueError("--architecture-force requires one exact --force-target-provider")
    batch_plan_providers = {
        str(provider or "").strip().casefold().replace("_", "-")
        for group in batch_plan.get("groups") or []
        if isinstance(group, dict)
        for provider in group.get("providers") or []
        if str(provider or "").strip()
    }
    if raw_force_target and raw_force_target not in batch_plan_providers:
        raise ValueError(
            "architecture FORCE target is absent from the exact current batch plan: "
            + raw_force_target
        )
    selection = queue_summary or load_optional(a.target_selection)
    route_report = load_optional(a.route_report)
    route_fallback = load_optional(a.route_fallback)
    workflow = a.workflow.read_text(encoding="utf-8")

    proposed = copy.deepcopy(policy)
    lab = proposed.setdefault("learningLab", {})
    if not isinstance(lab, dict):
        raise ValueError("learningLab must be object")

    allowed = [str(x) for x in lab.get("selfArchitectureAllowedTargets") or [] if str(x)]
    patch_allow = self_config.get("autoPatchAllowlist") if isinstance(self_config.get("autoPatchAllowlist"), dict) else {}
    thresholds = self_config.get("thresholds") if isinstance(self_config.get("thresholds"), dict) else {}

    proposals: list[dict[str, Any]] = []
    changes: list[dict[str, Any]] = []

    def add(kind: str, reason: str, targets: list[str], recommendation: str, priority: str = "high", evidence: dict[str, Any] | None = None) -> None:
        proposals.append({
            "type": "brain_architecture_evolution",
            "evolutionKind": kind,
            "priority": priority,
            "reason": safe(reason),
            "targets": [x for x in targets if allowed_target(x, allowed)],
            "recommendation": safe(recommendation, 800),
            "evidence": evidence or {},
            "requiresHumanMerge": True,
            "productionWritesAllowed": False,
            "publicationAllowed": False,
        })

    llm_architecture_guidance: list[dict[str, Any]] = []
    for llm_row in llm_batch:
        if llm_row.get("ok") is not True:
            continue
        proposal = llm_row.get("proposal") if isinstance(llm_row.get("proposal"), dict) else {}
        routing = llm_row.get("routing") if isinstance(llm_row.get("routing"), dict) else {}
        layer = str(proposal.get("target_layer") or routing.get("target_layer") or "").strip().casefold()
        mutations = proposal.get("mutations") if isinstance(proposal.get("mutations"), list) else []
        if layer not in {"core", "harness", "network"} or mutations or proposal.get("abstain") is not True:
            continue
        provider = safe(llm_row.get("provider"), 80)
        strategy = safe(proposal.get("strategy") or routing.get("strategy"), 240)
        if not provider or not strategy:
            continue
        try:
            confidence = round(float(proposal.get("confidence") or routing.get("prior_confidence") or 0.0), 4)
        except (TypeError, ValueError):
            confidence = 0.0
        guidance = {
            "providerId": provider,
            "failureClass": safe(llm_row.get("failure_class"), 120),
            "targetLayer": layer,
            "strategy": strategy,
            "confidence": confidence,
            "mutationAuthority": False,
            "proposalOnly": True,
        }
        llm_architecture_guidance.append(guidance)
        add(
            "llm_non_provider_diagnosis",
            f"Brain LLM routed {provider} to {layer} architecture debt after deterministic evidence exhausted the provider-local path.",
            ["scripts/nuvio_client_lab.cjs", "scripts/build_brain_architecture_proposal.py", ".github/workflows/brain-learning-lab.yml", "tests/brain_*"],
            f"Evaluate the bounded {strategy} strategy against representative native-client transport; keep provider mutation disabled until the Core/client gap is independently validated.",
            priority="critical" if layer in {"core", "harness"} else "high",
            evidence=guidance,
        )

    def patch_number(dotted: str, next_value: int, reason: str) -> None:
        current = int(get_path(proposed, dotted, 0) or 0)
        rule = patch_allow.get(dotted) if isinstance(patch_allow.get(dotted), dict) else {}
        maximum = int(rule.get("max") or next_value)
        minimum = int(rule.get("min") or 0)
        bounded = max(minimum, min(maximum, int(next_value)))
        if bounded <= current:
            return
        set_path(proposed, dotted, bounded)
        changes.append({
            "path": "engine_v2/config/brain-policy.json",
            "field": dotted,
            "from": current,
            "to": bounded,
            "reason": safe(reason, 500),
        })

    unresolved = state.get("unresolvedFailureCounts") if isinstance(state.get("unresolvedFailureCounts"), dict) else {}
    unknown = int(unresolved.get("unknown_failure") or 0)
    source_proposals = state.get("proposals") if isinstance(state.get("proposals"), list) else []

    if unknown >= int(thresholds.get("repeatedUnknownFailures") or 2):
        add(
            "missing_repair_capability",
            f"{unknown} unresolved observations still have no causal classification.",
            ["engine_v2/src/repair-brain.mjs", "scripts/run_brain_learning_sandbox.py", "engine_v2/scripts/learning-lab.mjs", "tests/brain_*"],
            "Design a new or evolved repair/evidence capability instead of forcing an existing type to explain an unknown case.",
            evidence={"unknownFailureCount": unknown},
        )

    all_client_rows = [
        client
        for lab_row in targeted_rows
        for client in ((lab_row.get("clients") or {}).values() if isinstance(lab_row.get("clients"), dict) else [])
        if isinstance(client, dict)
    ]
    runtime_streams = max((int(row.get("runtimeStreams") or 0) for row in all_client_rows), default=0)
    probed_streams = max((int(row.get("probedStreams") or 0) for row in all_client_rows), default=0)
    complete = all(bool(row.get("probeCoverageComplete", True)) for row in all_client_rows) if all_client_rows else True
    current_cap = int(lab.get("allStreamsSafetyCap") or 40)
    if all_client_rows and not complete and probed_streams >= current_cap:
        rule = patch_allow.get("learningLab.allStreamsSafetyCap") if isinstance(patch_allow.get("learningLab.allStreamsSafetyCap"), dict) else {}
        step = max(1, int(rule.get("step") or 20))
        patch_number(
            "learningLab.allStreamsSafetyCap",
            current_cap + step,
            "The independent Lab reached its own stream safety cap before covering every returned stream.",
        )
        add(
            "lab_self_limit",
            "The Learning Lab was unable to inspect every returned stream because its own safety cap was reached.",
            ["scripts/nuvio_client_lab.cjs", "engine_v2/config/brain-policy.json", "tests/brain_*"],
            "Increase the bounded Lab cap in review-only policy, then re-run the same provider/work before changing provider logic.",
            evidence={"runtimeStreams": runtime_streams, "probedStreams": probed_streams, "currentCap": current_cap},
        )

    queue_results = selection.get("results") if isinstance(selection.get("results"), list) else []
    blind_spots = []
    for row in queue_results:
        if not isinstance(row, dict):
            continue
        core_status = str((row.get("coreHypothesis") or {}).get("status") or "").strip().casefold()
        lab_status = str((row.get("finalLab") or {}).get("status") or "").strip().casefold()
        if core_status in {"healthy", "reachable"} and lab_status and lab_status != "playable":
            blind_spots.append({"provider": row.get("provider"), "coreStatus": core_status, "labStatus": lab_status})
    if blind_spots:
        add(
            "core_sampling_blind_spot",
            f"{len(blind_spots)} provider(s) looked healthy/reachable to Core but failed independent Learning Lab coverage.",
            ["scripts/nuvio_client_lab.cjs", "scripts/run_brain_learning_queue.py", "engine_v2/scripts/learning-lab.mjs", "tests/brain_*"],
            "Keep Core evidence non-authoritative and evolve Learning sampling/fixtures or causal classification before trusting the healthy sample.",
            evidence={"providers": blind_spots[:24]},
        )

    repeated = [
        row for row in source_proposals
        if isinstance(row, dict) and str(row.get("type") or "") in {
            "avoid_failed_profile", "native_reader_repeated_signature", "skill_candidate"
        }
    ]
    memory = state.get("experimentMemory") if isinstance(state.get("experimentMemory"), dict) else {}
    entries = [row for row in memory.get("entries") or [] if isinstance(row, dict)]
    target_provider = str(
        (targeted_rows[-1].get("providerId") if targeted_rows else "")
        or selection.get("provider")
        or ""
    ).strip().casefold()
    repeated_profiles = {
        str(row.get("profile") or "")
        for row in entries
        if str(row.get("providerId") or "").strip().casefold() == target_provider
        and int(row.get("successes") or 0) == 0
        and int(row.get("consecutiveFailures") or 0) >= int(thresholds.get("repeatedProfileFailures") or 2)
        and str(row.get("profile") or "")
    }
    deferred_repair_providers = sorted({
        str(value or "").strip().casefold()
        for value in [
            *(selection.get("deferredRepairProviders") or []),
            *(queue_state.get("deferredRepairProviders") or []),
        ]
        if str(value or "").strip()
    })
    deferred_set = set(deferred_repair_providers)
    failed_profiles_by_provider: dict[str, set[str]] = {}
    for row in entries:
        provider_id = str(row.get("providerId") or "").strip().casefold()
        profile = str(row.get("profile") or "").strip()
        if (
            provider_id in deferred_set
            and profile
            and int(row.get("successes") or 0) == 0
            and int(row.get("consecutiveFailures") or 0) > 0
        ):
            # Architecture novelty uses durable negative experience, not only
            # the most recent request signature. Otherwise an exhausted profile
            # can be incorrectly recycled when the active signature rotates.
            failed_profiles_by_provider.setdefault(provider_id, set()).add(profile)
    repair_negative_memory = load_optional(a.repair_negative_memory)
    failed_profiles_by_provider = merge_executed_repair_negatives(
        failed_profiles_by_provider, repair_negative_memory, deferred_set,
    )
    strategy_blueprints = build_strategy_blueprints(
        batch_plan,
        deferred_set,
        failed_profiles_by_provider,
    )
    known_family_targets = set(deferred_set)
    if raw_force_target:
        # Explicit architecture FORCE may inspect exactly one current-plan
        # representative before the ordinary deferred flag flips. The builder
        # still requires execution-observed negatives and an exhausted installed
        # mechanism; this grants architecture-generation authority only.
        known_family_targets.add(raw_force_target)
    force_architecture_priors: list[dict[str, Any]] = []
    if raw_force_target:
        force_architecture_priors = exact_force_architecture_prior(
            load_optional(SCRIPTS.parent / "automation/provider-brain-repair-latest.json"),
            load_optional(SCRIPTS.parent / "provider-v3-materialization.json"),
            load_optional(SCRIPTS.parent / "automation/provider-census-status.json"),
            raw_force_target,
        )
        if force_architecture_priors:
            print(
                "FIELD_BRAIN_ARCH_FORCE_EXACT_FRONTIER "
                f"provider={raw_force_target} "
                f"source_run={force_architecture_priors[0]['sourceForceRunId']} "
                "proof_authority=false publication=false",
                flush=True,
            )
    primitive_evolution_blueprints = build_existing_repair_primitive_evolution_blueprints(
        repair_negative_memory,
        known_family_targets,
    )
    for candidate in reversed(primitive_evolution_blueprints):
        candidate_providers = set(candidate.get("providers") or [])
        strategy_blueprints = [
            existing for existing in strategy_blueprints
            if not (
                isinstance(existing, dict)
                and str(existing.get("strategyId") or "")
                    == str(candidate.get("strategyId") or "")
                and bool(candidate_providers & set(existing.get("providers") or []))
            )
        ]
        strategy_blueprints.insert(0, candidate)
        print(
            "FIELD_BRAIN_ARCH_EXISTING_PRIMITIVE_FRONTIER "
            f"provider={candidate['providers'][0]} "
            f"contract={candidate['primitiveCompilerContract']} "
            f"source_run={candidate['sourceForceRunId']} "
            f"player_path={candidate['causalEvidence']['playerPathRejectedCount']} "
            f"intent={candidate['causalEvidence']['intentRejectedCount']} "
            "proof_authority=false publication=false",
            flush=True,
        )

    known_family_blueprints = build_known_family_exhaustion_blueprints(
        [*entries, *force_architecture_priors],
        repair_negative_memory,
        known_family_targets,
    )
    primitive_evolution_providers = {
        provider
        for row in primitive_evolution_blueprints
        for provider in row.get("providers") or []
    }
    for candidate in known_family_blueprints:
        candidate_providers = set(candidate.get("providers") or [])
        if candidate_providers & primitive_evolution_providers:
            continue
        duplicate = any(
            str(existing.get("strategyId") or "") == str(candidate.get("strategyId") or "")
            and bool(candidate_providers & set(existing.get("providers") or []))
            for existing in strategy_blueprints
            if isinstance(existing, dict)
        )
        if not duplicate:
            strategy_blueprints.append(candidate)
    source_blueprint = source_contract_resolver_blueprint(queue_state, queue_summary)
    if source_blueprint is None:
        source_blueprint = source_contract_family_blueprint(queue_state, queue_summary)
    if source_blueprint is not None:
        # Put the causally specific family before the generic exhaustion
        # blueprints so FORCE does not select another route-traversal variant.
        strategy_blueprints.insert(0, source_blueprint)
        add(
            "source_contract_family_executor_missing",
            "Native-parent-attested inline episode source cannot be repaired by the existing script/route profiles.",
            [
                "scripts/brain_layers/*",
                "scripts/brain_repair_runtime.py",
                "scripts/run_brain_learning_queue.py",
                "tests/brain_*",
            ],
            "Generate a Brain-owned reusable catalogue-inline-token source family, not a provider-specific patch. Build typed evidence -> source parsing -> bounded token resolution -> terminal media validation; require compilation, exact rematerialized bytes, official NuvioTV correct episode/audio and sibling non-regression. No mutation authority from independent CI.",
            priority="critical",
            evidence={
                "providers": source_blueprint["providers"],
                "sourceContractWitnessAuthority": "independent-runner-joined-to-official-tv-diagnostic-only",
                "sourceContractVerifiedOnOfficialTv": False,
                "mediaPlaybackVerified": False,
                "blueprint": source_blueprint,
            },
        )
    if deferred_repair_providers:
        cohort_rows = [
            row for row in entries
            if str(row.get("providerId") or "").strip().casefold() in deferred_set
            and int(row.get("successes") or 0) == 0
            and int(row.get("consecutiveFailures") or 0) > 0
        ]
        by_failure: dict[str, set[str]] = {}
        by_profile: dict[str, set[str]] = {}
        by_signature: dict[str, set[str]] = {}
        by_family: dict[str, set[str]] = {}
        unknown_family_providers: set[str] = set()
        for row in cohort_rows:
            provider_id = str(row.get("providerId") or "").strip().casefold()
            failure = str(row.get("failureClass") or "unknown_failure").strip() or "unknown_failure"
            profile = str(row.get("profile") or "unknown_profile").strip() or "unknown_profile"
            signature = str(row.get("signature") or "").strip()
            diagnosis = diagnose_gap(
                failure_class=failure,
                profile=profile,
                signature=signature,
                observed_stage=row.get("observedPipelineStage") or "",
                exhausted_profiles=sorted(failed_profiles_by_provider.get(provider_id, set())),
            )
            family = diagnosis.failure_family
            by_failure.setdefault(failure, set()).add(provider_id)
            by_profile.setdefault(profile, set()).add(provider_id)
            by_family.setdefault(family, set()).add(provider_id)
            if diagnosis.needs_new_strategy and family == "unknown_new_failure":
                unknown_family_providers.add(provider_id)
            if signature:
                by_signature.setdefault(signature, set()).add(provider_id)
        add(
            "repair_strategy_exhaustion_cohort",
            (
                f"{len(deferred_repair_providers)} provider(s) exhausted every bounded Core Repair "
                "experiment variant and were explicitly deferred for a new strategy."
            ),
            [
                "engine_v2/src/repair-brain.mjs",
                "scripts/brain_repair_runtime.py",
                "scripts/run_brain_learning_queue.py",
                "scripts/run_brain_learning_sandbox.py",
                "tests/brain_*",
            ],
            (
                "Synthesize one or more new bounded repair/evidence strategies from the common "
                "failure cohorts and independent Lab observations. Do not recycle the exhausted "
                "bounded g2..g5 family or increase retry counts. Each new strategy must have an explicit causal trigger, "
                "negative-memory signature, playback/identity acceptance proof and regression test "
                "before it may re-enter Core Repair."
            ),
            priority="critical",
            evidence={
                "deferredProviderCount": len(deferred_repair_providers),
                "providers": deferred_repair_providers[:48],
                "failureCohorts": {
                    key: sorted(value)[:48]
                    for key, value in sorted(by_failure.items())
                },
                "failedProfileCohorts": {
                    key: sorted(value)[:48]
                    for key, value in sorted(by_profile.items())
                },
                "failureFamilyCohorts": {
                    key: sorted(value)[:48]
                    for key, value in sorted(by_family.items())
                },
                "knownFailureFamilies": sorted(FAILURE_FAMILY_TAXONOMY),
                "unknownFailureProviders": sorted(unknown_family_providers)[:48],
                "unknownFailurePolicy": "synthesize-new-strategy-never-retry-blindly",
                "repeatedSignatureCount": len(by_signature),
                "strategyBlueprints": strategy_blueprints,
            },
        )
        if unknown_family_providers:
            unknown_diag = diagnose_gap(
                failure_class="opaque_unclassified_failure",
                profile="unknown_profile",
                exhausted_profiles=["bounded_known_profiles"],
            )
            novel_blueprint = synthesize_gap_blueprint(
                sorted(unknown_family_providers),
                unknown_diag,
            )
            novel_blueprint["requiresHumanMerge"] = True
            novel_blueprint["reentryPolicy"] = (
                "unknown -> architecture proposal -> executable Learning/Lab contract "
                "-> causal proof -> Core eligibility"
            )
            strategy_blueprints.append(novel_blueprint)
            add(
                "novel_failure_class",
                f"{len(unknown_family_providers)} deferred provider(s) expose evidence outside the known failure taxonomy.",
                [
                    "scripts/build_brain_architecture_proposal.py",
                    "scripts/brain_repair_runtime.py",
                    "scripts/run_brain_learning_sandbox.py",
                    "tests/brain_*",
                ],
                "Do not map the evidence to the nearest existing profile. Create and test a new bounded failure family/capability in Learning, record its negative-memory signature, and allow Core re-entry only after causal improvement is proven.",
                priority="critical",
                evidence={"providers": sorted(unknown_family_providers)[:48], "blueprint": novel_blueprint},
            )

    if repeated_profiles:
        add(
            "method_exhaustion",
            f"{len(repeated_profiles)} repeatedly failing repair profile(s) show that known methods are not solving the provider.",
            ["scripts/run_brain_learning_sandbox.py", "engine_v2/src/repair-brain.mjs", "tests/brain_*"],
            "Propose a genuinely different repair/evidence capability or compose existing capabilities differently; do not widen an arbitrary retry counter.",
            evidence={"providerId": target_provider, "failedProfiles": sorted(repeated_profiles)},
        )
    elif len(repeated) >= 2:
        add(
            "method_exhaustion",
            f"{len(repeated)} repeated failed method/signature observations indicate the current toolbox may be too narrow.",
            ["scripts/run_brain_learning_sandbox.py", "engine_v2/src/repair-brain.mjs", "tests/brain_*"],
            "Propose a different method or capability type instead of repeating a known failed method.",
            evidence={"repeatedMethodSignals": len(repeated)},
        )

    route_blind_spots = []
    for row in queue_results:
        if not isinstance(row, dict):
            continue
        core_hypothesis = row.get("coreHypothesis") if isinstance(row.get("coreHypothesis"), dict) else {}
        route = row.get("routeSearch") if isinstance(row.get("routeSearch"), dict) else {}
        if core_hypothesis.get("needs_route_search") and int(route.get("routeEvidenceCount") or 0) < int(thresholds.get("routeDiscoveryEmptyEvidence") or 1):
            route_blind_spots.append(str(row.get("provider") or ""))
    if route_blind_spots:
        add(
            "route_discovery_blind_spot",
            f"{len(route_blind_spots)} access-failure provider(s) produced no usable route evidence with the current search chain.",
            ["scripts/resolve_provider_hubs.py", "scripts/resolve_provider_hub_search_fallback.py", "scripts/run_brain_learning_queue.py", "tests/brain_*"],
            "Evolve route discovery with a new evidence source or extraction method before mutating provider code.",
            evidence={"providers": route_blind_spots[:24]},
        )

    architecture_checks = {
        "coreEvidenceIsHypothesis": lab.get("coreEvidenceAuthority") == "hypothesis_only",
        "timeBudgetedProviderQueue": lab.get("targetProvidersPerRun") == "time_budgeted_queue",
        "deadlineDrivenRepair": "maxRepairRounds" not in lab and "deadline" in str(lab.get("retryPolicy") or ""),
        "multiDeviceLab": "tv_desktop_mobile" in str(lab.get("clientSelection") or ""),
        "allStreamsLab": "all_returned_streams" in str(lab.get("streamSampling") or "") or "--stream-safety-cap 40" in workflow,
        "persistentQueue": "run_brain_learning_queue.py" in workflow,
        "crossDayScheduler": "--learning-queue-state" in workflow,
        "conditionalRouteSearch": "run_brain_learning_queue.py" in workflow,
        "selfArchitecturePr": "publish-architecture-proposal:" in workflow,
    }
    missing = sorted(key for key, ok in architecture_checks.items() if not ok)
    if missing:
        add(
            "brain_contract_drift",
            "The current Brain implementation drifted away from its declared adaptive Learning contract.",
            [".github/workflows/brain-learning-lab.yml", "engine_v2/config/brain-policy.json", "scripts/run_brain_learning_sandbox.py", "tests/brain_*"],
            "Restore the missing contract before trusting further Learning conclusions.",
            priority="critical",
            evidence={"missingCapabilities": missing},
        )

    policy_changed = proposed != policy
    write_json(a.output_policy, proposed)
    summary = {
        "schemaVersion": 2,
        "proposalCount": len(proposals),
        "policyChanged": policy_changed,
        "policyChanges": changes,
        "proposals": proposals,
        "allowedTargets": allowed,
        "architectureChecks": architecture_checks,
        "targetProvider": target_provider or None,
        "architectureForce": bool(a.architecture_force),
        "architectureForceTarget": raw_force_target or None,
        "knownFamilyEscalationProviders": sorted(known_family_targets),
        "deferredRepairProviders": deferred_repair_providers,
        "deferredRepairProviderCount": len(deferred_repair_providers),
        "strategyBlueprintCount": len(strategy_blueprints),
        "strategyBlueprints": strategy_blueprints,
        "failureTaxonomy": {
            "knownFamilies": sorted(FAILURE_FAMILY_TAXONOMY),
            "unknownFamily": "unknown_new_failure",
            "unknownPolicy": "synthesize-new-strategy-never-retry-blindly",
        },
        "architectureLayers": list(ARCHITECTURE_LAYERS),
        "llmArchitectureGuidanceCount": len(llm_architecture_guidance),
        "llmArchitectureGuidance": llm_architecture_guidance,
        "providersObserved": int(selection.get("processedProviderCount") or 0),
        "pendingProviders": int(queue_state.get("remainingProviderCount") or 0),
        "policy": {
            "publicationAllowed": False,
            "productionWritesAllowed": False,
            "pullRequestOnly": True,
            "requiresFreshCi": True,
            "requiresHumanMerge": True,
            "forcePromotionEligible": True,
            "forcePromotionRequiresExecutableDiff": True,
            "providerPublicationAuthority": False,
        },
    }
    write_json(a.summary, summary)

    lines = [
        "# NiakVIO Brain architecture evolution",
        "",
        "Review-only self-evolution proposal generated from sanitized Learning evidence.",
        "",
        f"- Proposals: {len(proposals)}",
        f"- Policy changed: {str(policy_changed).lower()}",
        f"- Human merge required: true",
        "",
    ]
    for row in proposals:
        lines.extend([
            f"## {row.get('evolutionKind')}",
            "",
            f"Priority: {row.get('priority')}",
            "",
            str(row.get("reason") or ""),
            "",
            "Recommendation:",
            str(row.get("recommendation") or ""),
            "",
            "Targets: " + ", ".join(row.get("targets") or []),
            "",
        ])
    if strategy_blueprints:
        lines.extend(["## New strategy blueprints", ""])
        for blueprint in strategy_blueprints:
            lines.extend([
                f"### {blueprint.get('strategyId')} — {blueprint.get('groupId')}",
                "",
                "Providers: " + ", ".join(blueprint.get("providers") or []),
                "",
                "Trigger: " + str(blueprint.get("causalTrigger") or ""),
                "",
                "Method: " + str(blueprint.get("method") or ""),
                "",
                "Acceptance: " + "; ".join(blueprint.get("acceptanceProof") or []),
                "",
            ])
    a.markdown.parent.mkdir(parents=True, exist_ok=True)
    a.markdown.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")

    print(
        f"FIELD_BRAIN_ARCHITECTURE_PROPOSAL proposals={len(proposals)} "
        f"policy_changed={str(policy_changed).lower()} target={target_provider or 'none'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
