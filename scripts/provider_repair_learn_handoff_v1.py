#!/usr/bin/env python3
"""Persist unresolved targeted Provider repair work as LEARN-owned state.

Only sanitized provider ids, media lanes, run ids and bounded counters are stored.
No routes, URLs, headers, request bodies, source code or secrets are copied from
repair artifacts.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from brain_counter_contract import typed_nonnegative_count
from brain_causal_followup import sanitize_followup_metadata
from export_retest_brain_evidence import current_sha256

PROVIDER_ID = re.compile(r"^[a-z0-9][a-z0-9-]{0,95}$")
SHA256 = re.compile(r"^[0-9a-f]{64}$")
LANES = {"movie", "tv", "anime"}
CENSUS_RUN_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,95}$")


def safe_census_run_id(value: object) -> str:
    """Preserve exact bounded Census identity for source-pinned Fast -> Learning replay.

    Truncation creates a plausible but false historical run id and prevents
    legitimate exact-child restoration; malformed/unbounded values fail closed.
    """
    value = value.strip() if isinstance(value, str) else ""
    return value if CENSUS_RUN_ID.fullmatch(value) else ""


def cid(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def safe_provider(value: object) -> str:
    provider = cid(value)
    return provider if PROVIDER_ID.fullmatch(provider) else ""


def load(path: Path, default: dict[str, Any] | None = None) -> dict[str, Any]:
    if not path.exists():
        return dict(default or {})
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: object required")
    return value


def write(path: Path, value: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def lost_lanes(summary: dict[str, Any]) -> dict[str, list[str]]:
    out: dict[str, set[str]] = {}
    for row in summary.get("lostUpstreamPositivePairs") or []:
        if not isinstance(row, list) or len(row) < 2:
            continue
        provider = safe_provider(row[0])
        lane = cid(row[1])
        if provider and lane in LANES:
            out.setdefault(provider, set()).add(lane)
    return {provider: sorted(values) for provider, values in out.items()}


def merge_summary(
    registry: dict[str, Any],
    summary: dict[str, Any],
    *,
    run_id: str = "",
    root: Path | None = None,
) -> dict[str, Any]:
    providers = registry.get("providers") if isinstance(registry.get("providers"), dict) else {}
    providers = {
        safe_provider(key): value
        for key, value in providers.items()
        if safe_provider(key) and isinstance(value, dict)
    }
    selected_summary = isinstance(summary.get("selectedProviders"), list)
    remat_summary = (
        selected_summary
        and isinstance(summary.get("candidateReplayProvenance"), dict)
        and isinstance(summary.get("statusesAfterRemat"), dict)
    )
    fast_summary = selected_summary and not remat_summary
    remat_before = (
        summary.get("before")
        if remat_summary and isinstance(summary.get("before"), dict)
        else {}
    )
    targeted = [
        provider
        for provider in (
            safe_provider(x)
            for x in (
                summary.get("selectedProviders")
                if selected_summary
                else summary.get("targetedProviders")
            ) or []
        )
        if provider
    ]
    if remat_summary:
        provenance = summary.get("candidateReplayProvenance") or {}
        verified = {
            provider
            for provider in targeted
            if isinstance(provenance.get(provider), dict)
            and provenance[provider].get("currentStrictRetestVerified") is True
        }
        remat_learn = {
            provider
            for provider in targeted
            if isinstance(provenance.get(provider), dict)
            and provenance[provider].get("currentStrictRetestVerified") is False
            and str(provenance[provider].get("nextRequiredAction") or "")
            == "locate_exact_candidate_program_or_reconstruct_via_Brain"
        }
    else:
        provenance = {}
        remat_learn = set()
        verified = {
            provider
            for provider in (
                safe_provider(x)
                for x in (
                    summary.get("validatedProviders")
                    if fast_summary
                    else summary.get("verifiedProviders")
                ) or []
            )
            if provider
        }
    deferred = {
        provider
        for provider in (safe_provider(x) for x in summary.get("brainDeferredLearningProviders") or [])
        if provider
    }
    remaining = {
        provider
        for provider in (safe_provider(x) for x in summary.get("brainRemainingProviders") or [])
        if provider
    }
    budget_incomplete = {
        provider
        for provider in (
            safe_provider(x) for x in summary.get("brainBudgetLearningHandoffProviders") or []
        )
        if provider in deferred and summary.get("brainTimeBudgetExhausted") is True
    }
    explicit_handoff = {
        provider
        for provider in (safe_provider(x) for x in summary.get("learnHandoffProviders") or [])
        if provider
    }
    # Fast Repair schema v2 owns the exact Learning handoff boundary. An empty
    # explicit list is meaningful: unresolved siblings may be intentionally
    # unvisited by the causal-family frontier and must not be reclassified as
    # Learning debt merely because they remain in the Repair queue.
    if fast_summary and "learnHandoffProviders" in summary:
        learn_owned = explicit_handoff
    else:
        learn_owned = deferred | remaining
    lost = lost_lanes(summary)
    attempts = typed_nonnegative_count(summary.get("maxAttemptsPerTask"), 20)

    for provider in targeted:
        # Even an explicitly empty Fast handoff is authoritative. The previous
        # truthiness check admitted ALL selected providers when none had run
        # an executable oracle, manufacturing Learning debt for unvisited siblings.
        if fast_summary and provider not in learn_owned:
            continue
        if remat_summary and provider not in verified and provider not in remat_learn:
            # Remat is diagnostic-only. Without an explicit causal handoff in
            # candidate provenance, preserve the existing owner rather than
            # inventing Learning authority.
            continue
        provider_lost_lanes = lost.get(provider, [])
        # Provider-level verification is intentionally weaker than lane-level
        # preservation. If movie is verified but TV lost an upstream-positive
        # lane, the TV debt remains LEARN-owned instead of being erased.
        if provider in verified and not provider_lost_lanes:
            providers.pop(provider, None)
            continue
        prior = providers.get(provider) if isinstance(providers.get(provider), dict) else {}
        source_lane = (
            "REMAT_TEST" if remat_summary
            else "FAST_REPAIR" if fast_summary
            else "TARGETED_REPAIR"
        )
        # Retries and workflow_run + explicit replay can ingest one exact run
        # more than once. Rebuild the sanitized handoff fields, but only
        # debit a new observation for a distinct run/lane receipt.
        already_ingested = bool(run_id) and (
            str(prior.get("lastRepairRunId") or "") == str(run_id)
            and str(prior.get("sourceLane") or "") == source_lane
        )
        observations = min(
            typed_nonnegative_count(prior.get("repairObservations"), 9999)
            + (0 if already_ingested else 1), 9999
        )
        if provider_lost_lanes:
            reason = "lost-upstream-positive"
        elif remat_summary and provider in remat_learn:
            reason = "remat-candidate-unverified"
        elif provider in budget_incomplete:
            # Previously executed, source-evidenced, but interrupted by the
            # portfolio clock. Learning already accepts brain-unresolved as
            # sandbox debt; do not falsely consume an exhausted strategy.
            reason = "brain-unresolved"
        elif provider in deferred:
            reason = "brain-strategy-exhausted"
        elif provider in remaining:
            reason = "brain-unresolved"
        else:
            reason = "target-not-verified"
        handoff_row = {
            "owner": "LEARN",
            "status": "pending",
            "reason": reason,
            "mediaTypes": provider_lost_lanes,
            "sourceLane": source_lane,
            "lastRepairRunId": str(run_id or prior.get("lastRepairRunId") or "")[:32],
            "sourceFastSha": (str(summary.get("sourceFastSha") or "").strip().casefold()
                              if fast_summary and re.fullmatch(r"[a-f0-9]{40}", str(summary.get("sourceFastSha") or "").strip().casefold()) else ""),
            "sourceCensusRunId": safe_census_run_id(summary.get("sourceCensusRunId")),
            "sourceCensusSha": str(summary.get("sourceCensusSha") or "").strip().casefold()[:40],
            "lastRepairAttemptsPerTask": attempts,
            "repairObservations": observations,
            "publicationAllowed": False,
        }
        if fast_summary:
            preferred_map = summary.get("brainLearningPreferredHandoffs")
            preferred_raw = (
                preferred_map.get(provider)
                if isinstance(preferred_map, dict)
                else None
            )
            preferred = sanitize_followup_metadata(preferred_raw)
            if preferred:
                handoff_row.update({
                    "preferredProfile": preferred["profile"],
                    "preferredFailureClass": preferred["failureClass"],
                    "preferredReason": preferred["reason"],
                    "preferredSourceProfile": str(preferred.get("sourceProfile") or ""),
                    "preferredDeepestStage": str(preferred.get("deepestStage") or ""),
                    "preferredProviderRequestCount": int(preferred.get("providerRequestCount") or 0),
                    "preferredSuccessfulProviderRequestCount": int(preferred.get("successfulProviderRequestCount") or 0),
                    "preferredSuccessfulPlayerResponseCount": int(preferred.get("successfulPlayerResponseCount") or 0),
                    "preferredProviderRequestDelta": int(preferred.get("providerRequestDelta") or 0),
                    "preferredSuccessfulProviderRequestDelta": int(preferred.get("successfulProviderRequestDelta") or 0),
                    "preferredSuccessfulPlayerResponseDelta": int(preferred.get("successfulPlayerResponseDelta") or 0),
                    "preferredPlayerResponseKinds": list(preferred.get("playerResponseKinds") or []),
                    "preferredNewPlayerResponseKinds": list(preferred.get("newPlayerResponseKinds") or []),
                    "preferredPlayerResponseFields": list(preferred.get("playerResponseFields") or []),
                    "preferredNewPlayerResponseFields": list(preferred.get("newPlayerResponseFields") or []),
                    # Research handoff remains bounded counters and enum origins only.
                    "preferredPlayerScriptResourceCount": int(preferred.get("playerScriptResourceCount") or 0),
                    "preferredPlayerScriptResourceDelta": int(preferred.get("playerScriptResourceDelta") or 0),
                    "preferredExternalScriptBootstrapRequestCount": int(preferred.get("externalScriptBootstrapRequestCount") or 0),
                    "preferredExternalScriptBootstrapRequestDelta": int(preferred.get("externalScriptBootstrapRequestDelta") or 0),
                    "preferredExternalScriptBootstrapTwoXxCount": int(preferred.get("externalScriptBootstrapTwoXxCount") or 0),
                    "preferredPlayerContinuationRequestCount": int(preferred.get("playerContinuationRequestCount") or 0),
                    "preferredPlayerScriptResourceOrigins": list(preferred.get("playerScriptResourceOrigins") or []),
                })
        if remat_summary:
            before_row = remat_before.get(provider)
            digest = (
                str(before_row.get("sha256") or "").strip().casefold()
                if isinstance(before_row, dict)
                else ""
            )
            if SHA256.fullmatch(digest):
                handoff_row["sourceProviderArtifactSha256"] = digest
        elif fast_summary:
            # A causal hypothesis is only transferable across a census when
            # the first executed Deep parent (not an exploratory child)
            # independently matches the exact published provider JS.
            source_run = str(summary.get("sourceCensusRunId") or "").strip()
            source_sha = str(summary.get("sourceCensusSha") or "").strip().casefold()
            parents = summary.get("brainObservedInitialParentSha256ByProvider")
            observed = (
                str(parents.get(provider) or "").strip().casefold()
                if isinstance(parents, dict) else ""
            )
            preferred = summary.get("brainLearningPreferredHandoffs")
            if (
                source_run and re.fullmatch(r"[a-f0-9]{40}", source_sha)
                and SHA256.fullmatch(observed)
                and isinstance(preferred, dict) and provider in preferred
            ):
                digest = current_sha256(root or SCRIPT_DIR.parent, provider)
                if digest == observed:
                    handoff_row["sourceProviderArtifactSha256"] = digest
                    raw_preferred = preferred.get(provider) if isinstance(preferred, dict) else None
                    safe_preferred = sanitize_followup_metadata(raw_preferred)
                    # Cross-run executable provenance only if the generated
                    # child was directly derived from still-published bytes.
                    # A second-generation child requires a separate chain.
                    if (
                        safe_preferred.get("profile") == "external_player_script_request_bootstrap_v1"
                        and safe_preferred.get("sourceParentSha256") == digest
                        and re.fullmatch(r"[a-f0-9]{64}", str(safe_preferred.get("sourceChildSha256") or ""))
                        and type(safe_preferred.get("sourceChildRound")) is int
                    ):
                        handoff_row["preferredSourceParentSha256"] = digest
                        handoff_row["preferredSourceChildSha256"] = safe_preferred["sourceChildSha256"]
                        handoff_row["preferredSourceChildRound"] = safe_preferred["sourceChildRound"]
                        if safe_preferred.get("sourceObservedRequestRecipes"):
                            handoff_row["preferredSourceObservedRequestRecipes"] = list(safe_preferred["sourceObservedRequestRecipes"])
                        if (
                            safe_preferred.get("sourceFailureClass")
                            and type(safe_preferred.get("sourceExperimentVariant")) is int
                            and type(safe_preferred.get("sourceExperimentGeneration")) is int
                            and isinstance(safe_preferred.get("sourceTargetCategories"), list)
                        ):
                            handoff_row["preferredSourceFailureClass"] = safe_preferred["sourceFailureClass"]
                            handoff_row["preferredSourceExperimentVariant"] = safe_preferred["sourceExperimentVariant"]
                            handoff_row["preferredSourceExperimentGeneration"] = safe_preferred["sourceExperimentGeneration"]
                            handoff_row["preferredSourceTargetCategories"] = list(safe_preferred["sourceTargetCategories"])
                            if type(safe_preferred.get("sourceNegativeMemoryMatches")) is int:
                                handoff_row["preferredSourceNegativeMemoryMatches"] = safe_preferred["sourceNegativeMemoryMatches"]
                            if safe_preferred.get("sourcePostExhaustionStrategyProfile"):
                                handoff_row["preferredSourcePostExhaustionStrategyProfile"] = safe_preferred["sourcePostExhaustionStrategyProfile"]
        providers[provider] = handoff_row

    return {
        "schemaVersion": 1,
        "policy": "Residual targeted repair failures, exhausted Fast Brain strategies, and Remat candidates whose exact executable program is absent are LEARN-owned; an exact-census sanitized causal preferred profile may order the next Learning hypothesis but grants no proof, mutation or publication authority.",
        "providerCount": len(providers),
        "providers": dict(sorted(providers.items())),
        "publicationAllowed": False,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--registry", type=Path, required=True)
    parser.add_argument("--summary", type=Path, action="append", default=[])
    parser.add_argument("--run-id", default="")
    args = parser.parse_args()

    registry = load(args.registry, {"schemaVersion": 1, "providers": {}})
    for summary_path in args.summary:
        registry = merge_summary(registry, load(summary_path), run_id=args.run_id)
    write(args.registry, registry)
    print(
        "FIELD_PROVIDER_REPAIR_LEARN_HANDOFF "
        f"providers={registry.get('providerCount', 0)} "
        f"run_id={str(args.run_id)[:32] or 'none'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
