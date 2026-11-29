#!/usr/bin/env python3
"""Shared sanitized causal follow-up decisions for Repair -> Learning.

This module carries decision metadata only. It never retains provider URLs,
headers, bodies, cookies, request payloads, tokens or publication authority.
"""
from __future__ import annotations

import re
from typing import Any

from brain_network_memory import sanitize_player_response_fields

TOKEN = re.compile(r"^[a-z][a-z0-9_]{0,95}$")
PLAYER_RESPONSE_FOLLOWUP_PROFILE = "media_response_shape_inference_v1"
PLAYER_RESPONSE_FOLLOWUP_FAILURE = "media_extraction_gap"
FOLLOWUP_REASONS = {
    "search_candidate_reached_successful_player_response_without_terminal_media",
    "player_requests_succeeded_without_stage_or_response_shape_progress",
}
SAFE_STAGES = {"none", "search", "content_lookup", "detail", "episode", "player"}
_COUNTER_FIELDS = (
    "providerRequestCount",
    "successfulProviderRequestCount",
    "fourXxCount",
    "providerRequestDelta",
    "successfulProviderRequestDelta",
    "fourXxDelta",
)


def _provider(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def _token(value: object) -> str:
    text = str(value or "").strip().casefold()
    return text if TOKEN.fullmatch(text) else ""


def _bounded_int(value: object) -> int:
    try:
        return max(0, min(int(value or 0), 100000))
    except (TypeError, ValueError):
        return 0


def sanitize_followup_metadata(value: Any) -> dict[str, Any]:
    """Return the inert allowlisted handoff metadata or an empty object."""
    if not isinstance(value, dict):
        return {}
    profile = _token(value.get("profile"))
    failure = _token(value.get("failureClass"))
    reason = str(value.get("reason") or "").strip().casefold()
    if not profile or not failure or reason not in FOLLOWUP_REASONS:
        return {}
    out: dict[str, Any] = {
        "profile": profile,
        "failureClass": failure,
        "reason": reason,
        "proofAuthority": False,
        "publicationAuthority": False,
    }
    source = _token(value.get("sourceProfile"))
    if source:
        out["sourceProfile"] = source
    stage = str(value.get("deepestStage") or "").strip().casefold()
    if stage in SAFE_STAGES:
        out["deepestStage"] = stage
    for field in _COUNTER_FIELDS:
        if field in value:
            out[field] = _bounded_int(value.get(field))
    for field in ("playerResponseFields", "newPlayerResponseFields"):
        safe_fields = sanitize_player_response_fields(value.get(field))
        if safe_fields:
            out[field] = safe_fields
    return out


def player_response_followup(
    rows: list[dict[str, Any]],
    provider_id: str,
) -> dict[str, Any] | None:
    """Derive one response-shape follow-up from executed sanitized telemetry."""
    provider = _provider(provider_id)
    candidates: list[tuple[str, int, dict[str, Any], str]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or _provider(row.get("providerId")) != provider:
            continue
        failure = _token(row.get("failureClass"))
        if failure not in {"search_gap", "media_extraction_gap"}:
            continue
        if row.get("executionObserved") is not True or row.get("causalExerciseObserved") is False:
            continue
        if str(row.get("lastOutcome") or "").strip().casefold() not in {
            "rejected", "exploration_progress_nonpublishable",
        }:
            continue
        summary = row.get("networkExecutionSummary")
        if not isinstance(summary, dict):
            summary = row.get("network_execution")
        delta = row.get("networkExecutionDelta")
        if not isinstance(delta, dict):
            delta = row.get("network_execution_delta")
        if not isinstance(summary, dict) or not isinstance(delta, dict):
            continue
        requests = _bounded_int(summary.get("providerRequestCount"))
        successful = _bounded_int(summary.get("successfulProviderRequestCount"))
        network_failures = _bounded_int(summary.get("networkFailureCount"))
        buckets = summary.get("statusBuckets") if isinstance(summary.get("statusBuckets"), dict) else {}
        delta_buckets = delta.get("statusBucketDelta") if isinstance(delta.get("statusBucketDelta"), dict) else {}
        two_xx = _bounded_int(buckets.get("2xx"))
        two_xx_delta = _bounded_int(delta_buckets.get("2xx"))
        four_xx = _bounded_int(buckets.get("4xx"))
        four_xx_delta = _bounded_int(delta_buckets.get("4xx"))
        request_delta = _bounded_int(delta.get("providerRequestDelta"))
        successful_delta = _bounded_int(delta.get("successfulProviderRequestDelta"))
        kinds = {
            str(value or "").strip().casefold()
            for value in summary.get("responseKinds") or []
            if str(value or "").strip()
        }
        deepest = str(summary.get("deepestStage") or "none").strip().casefold()
        candidate_deepest = str(delta.get("candidateDeepestStage") or "none").strip().casefold()
        parent_deepest = str(delta.get("parentDeepestStage") or "none").strip().casefold()
        if deepest != "player" or candidate_deepest != "player":
            continue
        if requests <= 0 or successful <= 0 or two_xx <= 0:
            continue
        if request_delta <= 0 or successful_delta <= 0 or two_xx_delta <= 0:
            continue
        if successful * 2 < requests or network_failures >= successful:
            continue
        if not kinds or "media" in kinds or kinds - {"html", "json", "text"}:
            continue

        mode = ""
        if failure == "search_gap":
            if delta.get("stageAdvanced") is not True or int(delta.get("stageRankDelta") or 0) <= 0:
                continue
            if parent_deepest not in {"none", "search", "content_lookup", "detail", "episode"}:
                continue
            if "json" not in kinds:
                continue
            mode = "search-to-player"
        else:
            execution = row.get("lastExecutionEvidence") if isinstance(row.get("lastExecutionEvidence"), dict) else {}
            exploration_reason = str(
                execution.get("explorationReason")
                or row.get("exploration_reason")
                or row.get("lastReason")
                or ""
            ).strip().casefold()
            if exploration_reason != "exploration_request_amplification_without_frontier":
                continue
            if parent_deepest != "player":
                continue
            if delta.get("stageAdvanced") is True or int(delta.get("stageRankDelta") or 0) != 0:
                continue
            if delta.get("newStages") or delta.get("newResponseKinds"):
                continue
            mode = "player-response-stall"

        stamp = str(row.get("lastSeenAt") or row.get("lastObservedAt") or "")
        candidates.append((stamp, index, row, mode))

    if not candidates:
        return None
    _stamp, _index, source, mode = sorted(candidates, key=lambda item: (item[0], item[1]))[-1]
    summary = source.get("networkExecutionSummary")
    if not isinstance(summary, dict):
        summary = source.get("network_execution") or {}
    delta = source.get("networkExecutionDelta")
    if not isinstance(delta, dict):
        delta = source.get("network_execution_delta") or {}
    buckets = summary.get("statusBuckets") if isinstance(summary.get("statusBuckets"), dict) else {}
    delta_buckets = delta.get("statusBucketDelta") if isinstance(delta.get("statusBucketDelta"), dict) else {}
    return sanitize_followup_metadata({
        "profile": PLAYER_RESPONSE_FOLLOWUP_PROFILE,
        "failureClass": PLAYER_RESPONSE_FOLLOWUP_FAILURE,
        "reason": (
            "player_requests_succeeded_without_stage_or_response_shape_progress"
            if mode == "player-response-stall"
            else "search_candidate_reached_successful_player_response_without_terminal_media"
        ),
        "sourceProfile": source.get("profile"),
        "providerRequestCount": summary.get("providerRequestCount"),
        "successfulProviderRequestCount": summary.get("successfulProviderRequestCount"),
        "fourXxCount": buckets.get("4xx"),
        "providerRequestDelta": delta.get("providerRequestDelta"),
        "successfulProviderRequestDelta": delta.get("successfulProviderRequestDelta"),
        "fourXxDelta": delta_buckets.get("4xx"),
        "deepestStage": summary.get("deepestStage"),
        "playerResponseFields": summary.get("playerResponseFields"),
        "newPlayerResponseFields": delta.get("newPlayerResponseFields"),
    })
