#!/usr/bin/env python3
"""Shared sanitized causal follow-up decisions for Repair -> Learning.

This module carries decision metadata only. It never retains provider URLs,
headers, bodies, cookies, request payloads, tokens or publication authority.
"""
from __future__ import annotations

import re
from typing import Any

from brain_network_memory import _strict_integer_telemetry, sanitize_player_response_fields, sanitize_response_kinds

TOKEN = re.compile(r"^[a-z][a-z0-9_]{0,95}$")
PLAYER_RESPONSE_FOLLOWUP_PROFILE = "media_response_shape_inference_v1"
PLAYER_DOCUMENT_FOLLOWUP_PROFILE = "document_request_contract_mining_v2"
PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE = "external_player_script_request_bootstrap_v1"
PLAYER_SCRIPT_CONTINUATION_FOLLOWUP_PROFILE = "player_response_continuation_v1"
PLAYER_RESPONSE_FOLLOWUP_FAILURE = "media_extraction_gap"
FOLLOWUP_REASONS = {
    "search_candidate_reached_successful_player_response_without_terminal_media",
    "chain_candidate_reached_successful_player_response_without_terminal_media",
    "player_requests_succeeded_without_stage_or_response_shape_progress",
    "player_html_has_unfetched_same_origin_script_resources",
    "external_player_script_http_2xx_without_executed_continuation",
}
SAFE_STAGES = {"none", "search", "content_lookup", "detail", "episode", "player"}
_COUNTER_FIELDS = (
    "providerRequestCount",
    "successfulProviderRequestCount",
    "successfulPlayerResponseCount",
    "fourXxCount",
    "providerRequestDelta",
    "successfulProviderRequestDelta",
    "successfulPlayerResponseDelta",
    "fourXxDelta",
    "playerScriptResourceCount",
    "playerScriptResourceDelta",
    "playerObservedReaderHtmlSelectedCount",
    "playerObservedReaderScriptCandidatesCount",
    "playerObservedReaderScriptEmptyCount",
    "externalScriptBootstrapRequestCount",
    "externalScriptBootstrapRequestDelta",
    "externalScriptBootstrapTwoXxCount",
    "playerContinuationRequestCount",
)


def _provider(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def _token(value: object) -> str:
    text = str(value or "").strip().casefold()
    return text if TOKEN.fullmatch(text) else ""


def _bounded_int(value: object) -> int:
    number = _strict_integer_telemetry(value)
    return max(0, min(number, 100000)) if number is not None else 0


def _stage_rank_delta(value: object) -> int | None:
    # An absent legacy rank remains zero; malformed observed ranks fail closed.
    number = _strict_integer_telemetry(value)
    return max(-16, min(16, number)) if number is not None else None


def effective_causal_failure_class(row: dict[str, Any]) -> str:
    """Project an executed search/chain observation onto its deepest causal debt.

    This carries no proof or publication authority. It only prevents later
    architecture selection from treating a candidate that actually crossed into
    the player stage as if search/chain were still the missing capability.
    """
    if not isinstance(row, dict):
        return ""
    failure = _token(row.get("failureClass"))
    if failure not in {"search_gap", "chain_terminal_gap"}:
        return failure
    if row.get("executionObserved") is not True or row.get("causalExerciseObserved") is False:
        return failure
    if str(row.get("lastOutcome") or "").strip().casefold() not in {
        "rejected", "exploration_progress_nonpublishable",
    }:
        return failure
    summary = row.get("networkExecutionSummary")
    if not isinstance(summary, dict):
        summary = row.get("network_execution")
    delta = row.get("networkExecutionDelta")
    if not isinstance(delta, dict):
        delta = row.get("network_execution_delta")
    if not isinstance(summary, dict) or not isinstance(delta, dict):
        return failure

    requests = _bounded_int(summary.get("providerRequestCount"))
    successful = _bounded_int(summary.get("successfulProviderRequestCount"))
    buckets = summary.get("statusBuckets") if isinstance(summary.get("statusBuckets"), dict) else {}
    delta_buckets = delta.get("statusBucketDelta") if isinstance(delta.get("statusBucketDelta"), dict) else {}
    two_xx = _bounded_int(buckets.get("2xx"))
    request_delta = _bounded_int(delta.get("providerRequestDelta"))
    successful_delta = _bounded_int(delta.get("successfulProviderRequestDelta"))
    two_xx_delta = _bounded_int(delta_buckets.get("2xx"))
    network_failures = _bounded_int(summary.get("networkFailureCount"))
    kinds = {
        str(value or "").strip().casefold()
        for value in summary.get("responseKinds") or []
        if str(value or "").strip()
    }
    deepest = str(summary.get("deepestStage") or "none").strip().casefold()
    candidate_deepest = str(delta.get("candidateDeepestStage") or "none").strip().casefold()
    parent_deepest = str(delta.get("parentDeepestStage") or "none").strip().casefold()
    evidence = row.get("lastExecutionEvidence") if isinstance(row.get("lastExecutionEvidence"), dict) else {}
    identity_before = _bounded_int(evidence.get("identityContradictionsBefore"))
    identity_after = _bounded_int(evidence.get("identityContradictionsAfter"))

    if deepest != "player" or candidate_deepest != "player":
        return failure
    if delta.get("stageAdvanced") is not True or (_stage_rank_delta(delta.get("stageRankDelta")) or 0) <= 0:
        return failure
    if parent_deepest not in {"none", "search", "content_lookup", "detail", "episode"}:
        return failure
    if requests <= 0 or successful <= 0 or two_xx <= 0:
        return failure
    if request_delta <= 0 or successful_delta <= 0 or two_xx_delta <= 0:
        return failure
    if successful * 2 < requests or network_failures >= successful:
        return failure
    if not kinds or "media" in kinds or kinds - {"html", "json", "javascript", "text"}:
        return failure
    if identity_after > identity_before:
        return failure
    return PLAYER_RESPONSE_FOLLOWUP_FAILURE


from fast_child_observation_context import safe_observation_recipes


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
    for field in ("playerResponseKinds", "newPlayerResponseKinds", "externalScriptBootstrapResponseKinds"):
        kinds = sanitize_response_kinds(value.get(field))
        if kinds:
            out[field] = kinds
    # Origins are enum-only; preserve no script URLs, hosts, cookies or JS.
    raw_origins = value.get("playerScriptResourceOrigins")
    if isinstance(raw_origins, list):
        origins = sorted({str(item or "").casefold() for item in raw_origins}
                         & {"same_origin", "cross_origin"})
        if origins:
            out["playerScriptResourceOrigins"] = origins
    for field in ("playerResponseFields", "newPlayerResponseFields"):
        safe_fields = sanitize_player_response_fields(value.get(field))
        if safe_fields:
            out[field] = safe_fields
    # Only content-addressed, non-executable metadata is transferable. An
    # actual Learning sandbox must re-create and verify these exact bytes.
    if profile == PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE and source:
        parent = str(value.get("sourceParentSha256") or "").strip().casefold()
        child = str(value.get("sourceChildSha256") or "").strip().casefold()
        round_number = value.get("sourceChildRound")
        if (re.fullmatch(r"[a-f0-9]{64}", parent)
                and re.fullmatch(r"[a-f0-9]{64}", child)
                and parent != child
                and type(round_number) is int and 1 <= round_number <= 5):
            out["sourceParentSha256"] = parent
            out["sourceChildSha256"] = child
            out["sourceChildRound"] = round_number
            failure = _token(value.get("sourceFailureClass"))
            variant = value.get("sourceExperimentVariant")
            generation = value.get("sourceExperimentGeneration")
            categories = value.get("sourceTargetCategories")
            memory_matches = value.get("sourceNegativeMemoryMatches")
            if (
                failure in {"search_gap", "route_proven_gap", "chain_terminal_gap",
                            "media_extraction_gap", "variant_coverage_gap",
                            "transport_blocked", "unknown_failure"}
                and type(variant) is int and 0 <= variant <= 4
                and type(generation) is int and 1 <= generation <= 8
                and isinstance(categories, list) and len(categories) <= 3
                and all(item in {"movie", "tv", "anime"} for item in categories)
                and len(set(categories)) == len(categories)
                and type(memory_matches) is int and 0 <= memory_matches <= 10000
            ):
                out["sourceFailureClass"] = failure
                out["sourceExperimentVariant"] = variant
                out["sourceExperimentGeneration"] = generation
                out["sourceTargetCategories"] = list(categories)
                out["sourceNegativeMemoryMatches"] = memory_matches
                evolved = str(value.get("sourcePostExhaustionStrategyProfile") or "").strip().casefold()
                if evolved:
                    from adaptive_runtime import runtime_repair as adaptive
                    if evolved == source and adaptive._is_causal_strategy_profile(evolved):
                        out["sourcePostExhaustionStrategyProfile"] = evolved
                if "sourceObservedRequestRecipes" in value:
                    safe_recipes = safe_observation_recipes(value["sourceObservedRequestRecipes"])
                    if safe_recipes:
                        out["sourceObservedRequestRecipes"] = safe_recipes
    return out


def _external_script_continuation_followup(
    rows: list[dict[str, Any]],
    provider_id: str,
) -> dict[str, Any] | None:
    """Promote executed script-fetch progress to continuation, not another fetch.

    A successful same-origin script GET is evidence of a crossed causal stage,
    even if the Deep delta also observed an incidental search/text response.
    Only exact-parent, executed and identity-safe observations may order this
    next Bloc. If a continuation has since been executed on the same parent,
    the earlier script result cannot keep requesting the same successor.
    """
    provider = _provider(provider_id)
    scripts: list[tuple[str, int, dict[str, Any]]] = []
    continuations: list[tuple[str, str]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or _provider(row.get("providerId")) != provider:
            continue
        parent = str(row.get("parentArtifactSha256") or "").strip().casefold()
        if not re.fullmatch(r"[a-f0-9]{64}", parent):
            continue
        if row.get("executionObserved") is not True:
            continue
        if str(row.get("lastOutcome") or "").strip().casefold() not in {
            "rejected", "exploration_progress_nonpublishable",
        }:
            continue
        stamp = str(row.get("lastSeenAt") or row.get("lastObservedAt") or "")
        profile = _token(row.get("profile"))
        if profile == PLAYER_SCRIPT_CONTINUATION_FOLLOWUP_PROFILE:
            continuations.append((parent, stamp))
            continue
        if profile != PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE:
            continue
        if _token(row.get("failureClass")) != PLAYER_RESPONSE_FOLLOWUP_FAILURE:
            continue
        if row.get("causalExerciseObserved") is not True:
            continue
        summary = row.get("networkExecutionSummary")
        delta = row.get("networkExecutionDelta")
        if not isinstance(summary, dict) or not isinstance(delta, dict):
            continue
        evidence = row.get("lastExecutionEvidence")
        evidence = evidence if isinstance(evidence, dict) else {}
        if _bounded_int(evidence.get("identityContradictionsAfter")) > _bounded_int(
            evidence.get("identityContradictionsBefore")
        ):
            continue
        if (str(summary.get("deepestStage") or "") != "player"
                or str(delta.get("candidateDeepestStage") or "") != "player"):
            continue
        parent_stage = str(delta.get("parentDeepestStage") or "")
        if parent_stage == "player":
            # Preserve the old same-stage contract: an unrelated new-stage
            # signal cannot be used to manufacture a continuation.
            if delta.get("stageAdvanced") is True:
                continue
        elif parent_stage in {"none", "search", "content_lookup", "detail", "episode"}:
            # One Brain-generated candidate can first reach the player AND
            # successfully bootstrap its external same-origin scripts. This
            # crosses two causal frontiers in a single execution; the older
            # rule silently discarded the second, source-executed witness.
            # Require a positive, exact ranked stage advance rather than
            # deducing it from 2xx or merely counting provider requests.
            if (delta.get("stageAdvanced") is not True
                    or (_stage_rank_delta(delta.get("stageRankDelta")) or 0) <= 0):
                continue
        else:
            continue
        if _bounded_int(summary.get("successfulProviderRequestCount")) <= 0:
            continue
        if _bounded_int(summary.get("successfulPlayerResponseCount")) <= 0:
            continue
        kinds = set(sanitize_response_kinds(summary.get("responseKinds")))
        if "media" in kinds or not kinds or kinds - {"html", "text", "javascript", "json"}:
            continue
        if _bounded_int(summary.get("playerScriptResourceCount")) <= 0:
            continue
        if "same_origin" not in set(summary.get("playerScriptResourceOrigins") or []):
            continue
        if not {"src_attribute", "inline_import"} & set(summary.get("playerScriptResourceLocations") or []):
            continue
        fetched = _bounded_int(summary.get("externalScriptBootstrapRequestCount"))
        fetched_delta = _bounded_int(delta.get("externalScriptBootstrapRequestDelta"))
        buckets = summary.get("externalScriptBootstrapStatusBuckets")
        fetched_ok = _bounded_int(buckets.get("2xx")) if isinstance(buckets, dict) else 0
        script_response_kinds = set(sanitize_response_kinds(
            summary.get("externalScriptBootstrapResponseKinds")
        ))
        # HTTP 2xx does not mean JavaScript was served: player script URLs
        # can return HTML or generic text. Treat these as diagnostic evidence
        # only; the continuation must still compile a safe static request and
        # validate the terminal media independently. Unknown/binary bodies
        # do not justify another parser stage.
        if (fetched <= 0 or fetched_delta <= 0 or fetched_ok <= 0
                or not script_response_kinds
                or script_response_kinds - {"javascript", "html", "text"}):
            continue
        if (_bounded_int(summary.get("playerContinuationRequestCount")) > 0
                or _bounded_int(delta.get("playerContinuationRequestDelta")) > 0):
            continue
        # Stage-advance ownership is checked above. A real earlier player
        # frontier can coexist with a *new* script-fetch frontier in the same
        # execution, but scripts require all the independent guards above.
        scripts.append((stamp, index, row))
    for stamp, index, source in sorted(scripts, reverse=True):
        parent = str(source.get("parentArtifactSha256") or "").strip().casefold()
        if any(followup_parent == parent and (not stamp or followup_stamp >= stamp)
               for followup_parent, followup_stamp in continuations):
            continue
        summary = source["networkExecutionSummary"]
        delta = source["networkExecutionDelta"]
        buckets = summary["externalScriptBootstrapStatusBuckets"]
        return sanitize_followup_metadata({
            "profile": PLAYER_SCRIPT_CONTINUATION_FOLLOWUP_PROFILE,
            "failureClass": PLAYER_RESPONSE_FOLLOWUP_FAILURE,
            "reason": "external_player_script_http_2xx_without_executed_continuation",
            "sourceProfile": PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE,
            "providerRequestCount": summary.get("providerRequestCount"),
            "successfulProviderRequestCount": summary.get("successfulProviderRequestCount"),
            "successfulPlayerResponseCount": summary.get("successfulPlayerResponseCount"),
            "providerRequestDelta": delta.get("providerRequestDelta"),
            "successfulProviderRequestDelta": delta.get("successfulProviderRequestDelta"),
            "successfulPlayerResponseDelta": delta.get("successfulPlayerResponseDelta"),
            "deepestStage": "player",
            "playerScriptResourceCount": summary.get("playerScriptResourceCount"),
            "playerScriptResourceDelta": delta.get("playerScriptResourceDelta"),
            "externalScriptBootstrapRequestCount": summary.get("externalScriptBootstrapRequestCount"),
            "externalScriptBootstrapRequestDelta": delta.get("externalScriptBootstrapRequestDelta"),
            "externalScriptBootstrapTwoXxCount": buckets.get("2xx"),
            "externalScriptBootstrapResponseKinds": summary.get("externalScriptBootstrapResponseKinds"),
            "playerContinuationRequestCount": 0,
            "playerScriptResourceOrigins": summary.get("playerScriptResourceOrigins"),
        })
    return None


def player_response_followup(
    rows: list[dict[str, Any]],
    provider_id: str,
) -> dict[str, Any] | None:
    """Derive one response-shape follow-up from executed sanitized telemetry."""
    script_successor = _external_script_continuation_followup(rows, provider_id)
    if script_successor is not None:
        return script_successor
    provider = _provider(provider_id)
    candidates: list[tuple[str, int, dict[str, Any], str, str]] = []
    for index, row in enumerate(rows):
        if not isinstance(row, dict) or _provider(row.get("providerId")) != provider:
            continue
        failure = _token(row.get("failureClass"))
        if failure not in {"search_gap", "chain_terminal_gap", "media_extraction_gap"}:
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
        player_kinds = set(sanitize_response_kinds(summary.get("playerResponseKinds")))
        player_fields = sanitize_player_response_fields(summary.get("playerResponseFields"))
        if not player_kinds and player_fields:
            player_kinds.add("json")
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
        if not kinds or "media" in kinds or kinds - {"html", "json", "javascript", "text"}:
            continue
        execution = row.get("lastExecutionEvidence") if isinstance(row.get("lastExecutionEvidence"), dict) else {}
        if _bounded_int(execution.get("identityContradictionsAfter")) > _bounded_int(execution.get("identityContradictionsBefore")):
            # Wrong movie/episode cannot become the seed for a new player script.
            continue

        # An actually reached HTML player has script resources that can own
        # the missing terminal request. Generic document mining inspects the
        # same page again; bootstrap the unexplored, same-origin script first.
        # This is hypothesis ordering ONLY, not execution or media authority.
        # Bounded exact-parent Deep evidence must prove player requests, the
        # source must expose script src attributes, and no script bootstrap may
        # have been exercised yet. Cross-origin-only or URL-free observations
        # never authorize this pivot.
        # A global playerScriptResourceCount describes *all* observed HTML,
        # not necessarily the exact native reader which this successor replays.
        # Once the executed child has selected a reader document, its own
        # script candidates outweigh unrelated resource sightings. A zero
        # selected-reader candidate count vetoes this external-script pivot.
        # Legacy/unselected observations remain tentative and inert.
        reader_pages = _bounded_int(summary.get("playerObservedReaderHtmlSelectedCount"))
        reader_candidates = _bounded_int(summary.get("playerObservedReaderScriptCandidatesCount"))
        source_reader_scripts_possible = reader_pages == 0 or reader_candidates > 0
        script_unexplored = bool(
            source_reader_scripts_possible
            and "html" in player_kinds
            and _bounded_int(summary.get("successfulPlayerResponseCount")) > 0
            and _bounded_int(summary.get("playerScriptResourceCount")) > 0
            and "same_origin" in {
                str(x or "").casefold()
                for x in summary.get("playerScriptResourceOrigins") or []
            }
            and bool({"src_attribute", "inline_import"} & {
                str(x or "").casefold()
                for x in summary.get("playerScriptResourceLocations") or []
            })
            and _bounded_int(delta.get("playerScriptResourceDelta")) > 0
            and _bounded_int(summary.get("externalScriptBootstrapRequestCount")) == 0
            and _bounded_int(delta.get("externalScriptBootstrapRequestDelta")) == 0
        )


        # An older aggregate player observation cannot keep recommending the
        # same external-script method after a *newer* exact-parent, exact-
        # signature execution has proven that its selected reader exposes no
        # script candidate. Other fixtures/parents remain independent.
        # This is hypothesis scheduling only: no negative media verdict, no
        # provider mutation or new publication authority is inferred.
        if script_unexplored:
            parent_sha = str(row.get("parentArtifactSha256") or "").strip().casefold()
            signature = str(row.get("signature") or "").strip()
            source_stamp = str(row.get("lastSeenAt") or row.get("lastObservedAt") or "")
            if re.fullmatch(r"[a-f0-9]{64}", parent_sha) and signature and source_stamp:
                for newer in rows:
                    if not isinstance(newer, dict) or newer is row:
                        continue
                    if (_provider(newer.get("providerId")) != provider
                            or str(newer.get("parentArtifactSha256") or "").strip().casefold() != parent_sha
                            or str(newer.get("signature") or "").strip() != signature
                            or _token(newer.get("profile")) != PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE
                            or newer.get("executionObserved") is not True
                            or newer.get("causalExerciseObserved") is not False
                            or str(newer.get("lastOutcome") or "").strip().casefold() != "executed_inconclusive"):
                        continue
                    newer_stamp = str(newer.get("lastSeenAt") or newer.get("lastObservedAt") or "")
                    if not newer_stamp or newer_stamp <= source_stamp:
                        continue
                    selected = newer.get("networkExecutionSummary")
                    if not isinstance(selected, dict):
                        continue
                    selected_html = selected.get("playerObservedReaderHtmlSelectedCount")
                    selected_candidates = selected.get("playerObservedReaderScriptCandidatesCount")
                    selected_no_scripts = (
                        type(selected_html) is int and selected_html > 0
                        and type(selected_candidates) is int and selected_candidates == 0
                    )
                    tags = selected.get("playerExternalScriptTagsSeenCount")
                    missing = selected.get("playerExternalScriptSrcMissingCount")
                    seen_src = selected.get("playerExternalScriptSrcSeenCount")
                    fetched = selected.get("playerExternalScriptFetchAttemptedCount")
                    observed_no_src = (
                        type(tags) is int and tags > 0
                        and type(missing) is int and missing > 0
                        and type(seen_src) is int and seen_src == 0
                        and type(fetched) is int and fetched == 0
                    )
                    if selected_no_scripts or observed_no_src:
                        script_unexplored = False
                        break

        mode = ""
        followup_profile = ""
        if failure in {"search_gap", "chain_terminal_gap"}:
            if delta.get("stageAdvanced") is not True or (_stage_rank_delta(delta.get("stageRankDelta")) or 0) <= 0:
                continue
            if parent_deepest not in {"none", "search", "content_lookup", "detail", "episode"}:
                continue
            prefix = "search" if failure == "search_gap" else "chain"
            if "json" in player_kinds:
                followup_profile = PLAYER_RESPONSE_FOLLOWUP_PROFILE
                mode = prefix + "-to-player-json"
            elif player_kinds & {"html", "javascript"}:
                followup_profile = (
                    PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE
                    if script_unexplored else PLAYER_DOCUMENT_FOLLOWUP_PROFILE
                )
                mode = prefix + "-to-player-document"
            else:
                continue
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
            if "stageRankDelta" in delta and delta["stageRankDelta"] is None:
                # The canonical memory sanitizer preserves malformed present
                # telemetry as null. It must not simulate an observed stall.
                continue
            if delta.get("stageAdvanced") is True or _stage_rank_delta(delta.get("stageRankDelta")) != 0:
                continue
            if delta.get("newStages") or delta.get("newResponseKinds"):
                continue
            if "json" in player_kinds:
                followup_profile = PLAYER_RESPONSE_FOLLOWUP_PROFILE
                mode = "player-response-json-stall"
            elif player_kinds & {"html", "javascript"}:
                followup_profile = (
                    PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE
                    if script_unexplored else PLAYER_DOCUMENT_FOLLOWUP_PROFILE
                )
                mode = "player-response-document-stall"
            else:
                continue

        stamp = str(row.get("lastSeenAt") or row.get("lastObservedAt") or "")
        candidates.append((stamp, index, row, mode, followup_profile))

    if not candidates:
        return None
    _stamp, _index, source, mode, followup_profile = sorted(
        candidates, key=lambda item: (item[0], item[1])
    )[-1]
    summary = source.get("networkExecutionSummary")
    if not isinstance(summary, dict):
        summary = source.get("network_execution") or {}
    delta = source.get("networkExecutionDelta")
    if not isinstance(delta, dict):
        delta = source.get("network_execution_delta") or {}
    buckets = summary.get("statusBuckets") if isinstance(summary.get("statusBuckets"), dict) else {}
    delta_buckets = delta.get("statusBucketDelta") if isinstance(delta.get("statusBucketDelta"), dict) else {}
    return sanitize_followup_metadata({
        "profile": followup_profile,
        "failureClass": PLAYER_RESPONSE_FOLLOWUP_FAILURE,
        "reason": (
            "player_html_has_unfetched_same_origin_script_resources"
            if followup_profile == PLAYER_EXTERNAL_SCRIPT_FOLLOWUP_PROFILE
            else "player_requests_succeeded_without_stage_or_response_shape_progress"
            if mode.startswith("player-response-")
            else "chain_candidate_reached_successful_player_response_without_terminal_media"
            if mode.startswith("chain-to-player-")
            else "search_candidate_reached_successful_player_response_without_terminal_media"
        ),
        "sourceProfile": source.get("profile"),
        "providerRequestCount": summary.get("providerRequestCount"),
        "successfulProviderRequestCount": summary.get("successfulProviderRequestCount"),
        "successfulPlayerResponseCount": summary.get("successfulPlayerResponseCount"),
        "fourXxCount": buckets.get("4xx"),
        "providerRequestDelta": delta.get("providerRequestDelta"),
        "successfulProviderRequestDelta": delta.get("successfulProviderRequestDelta"),
        "successfulPlayerResponseDelta": delta.get("successfulPlayerResponseDelta"),
        "fourXxDelta": delta_buckets.get("4xx"),
        "deepestStage": summary.get("deepestStage"),
        "playerResponseKinds": summary.get("playerResponseKinds"),
        "newPlayerResponseKinds": delta.get("newPlayerResponseKinds"),
        "playerResponseFields": summary.get("playerResponseFields"),
        "newPlayerResponseFields": delta.get("newPlayerResponseFields"),
        "playerScriptResourceCount": summary.get("playerScriptResourceCount"),
        "playerScriptResourceDelta": delta.get("playerScriptResourceDelta"),
        "playerObservedReaderHtmlSelectedCount": summary.get("playerObservedReaderHtmlSelectedCount"),
        "playerObservedReaderScriptCandidatesCount": summary.get("playerObservedReaderScriptCandidatesCount"),
        "playerObservedReaderScriptEmptyCount": summary.get("playerObservedReaderScriptEmptyCount"),
        "externalScriptBootstrapRequestCount": summary.get("externalScriptBootstrapRequestCount"),
        "externalScriptBootstrapRequestDelta": delta.get("externalScriptBootstrapRequestDelta"),
        "playerContinuationRequestCount": summary.get("playerContinuationRequestCount"),
        "playerScriptResourceOrigins": summary.get("playerScriptResourceOrigins"),
    })
