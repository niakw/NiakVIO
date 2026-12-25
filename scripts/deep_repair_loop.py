#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
"""Run deep validation, diagnose common failures, repair and retest.

The loop is deliberately bounded and provider-agnostic:

baseline deep check -> runtime signature classification -> structural profile
application -> exact generated artifact validation -> deep retest -> strict
before/after comparison.

A repair is retained only when the generated JavaScript improves runtime
observations and does not introduce a hard failure. Otherwise the parent file
and parent health result remain authoritative.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from brain_fixture_coordinate import positive_fixture_coordinates
from apply_provider_overrides import load_overrides
from brain_network_memory import response_field_token, _strict_integer_telemetry
from brain_repair_runtime import (
    STRATEGY_EXECUTION_PROOF,
    strategy_causal_exercise_observed,
    strategy_successor_handoff_authorized,
)
from repair_identity_gate import automatic_repair_identity_gate
from runtime_repair import (
    compare_exploration_progress,
    compare_results,
    create_repair_candidate,
    health_counts,
    identity_contradiction_count,
    matching_profiles,
    malformed_request_count,
    playable_stream_count,
    quality_vector,
    result_error_summary,
    result_with_parent_key,
    runtime_error_count,
    stream_count,
)

ROOT = Path(__file__).resolve().parents[1]
HEALTH_CHECK = ROOT / "scripts" / "health_check.mjs"


def load_json(path: Path) -> dict[str, Any]:
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"{path}: expected JSON object")
    return value


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


_NETWORK_STAGE_ORDER = {
    "search": 1,
    "content_lookup": 2,
    "detail": 2,
    "episode": 3,
    "player": 4,
    "media": 5,
}
_OPTIONAL_NAMED_READER_CAUSAL_EVENTS = frozenset({
    "source_owned_named_reader_page_identity_verified",
    "source_owned_named_reader_page_identity_unverified",
    "source_owned_named_reader_candidates",
    "source_owned_named_reader_attempted",
    "source_owned_named_reader_terminal",
    "source_owned_named_reader_unowned_links_ignored",
    "source_owned_named_reader_route_budget_exhausted",
    "source_owned_named_reader_manifest_segment_verified",
    "source_owned_named_reader_manifest_segment_unverified",
})
_BRAIN_CAUSAL_EVENT_FIELDS = {
    # Inert source evidence + attempted/proven HTTP media, no native decode.
    "source_owned_named_reader_page_identity_verified": ("sourceOwnedNamedReaderPageIdentityVerifiedCount", "sourceOwnedNamedReaderPageIdentityVerifiedDelta"),
    "source_owned_named_reader_page_identity_unverified": ("sourceOwnedNamedReaderPageIdentityUnverifiedCount", "sourceOwnedNamedReaderPageIdentityUnverifiedDelta"),
    "source_owned_named_reader_candidates": ("sourceOwnedNamedReaderCandidatesCount", "sourceOwnedNamedReaderCandidatesDelta"),
    "source_owned_named_reader_attempted": ("sourceOwnedNamedReaderAttemptCount", "sourceOwnedNamedReaderAttemptDelta"),
    "source_owned_named_reader_terminal": ("sourceOwnedNamedReaderTerminalCount", "sourceOwnedNamedReaderTerminalDelta"),
    "source_owned_named_reader_unowned_links_ignored": ("sourceOwnedNamedReaderUnownedLinksIgnoredCount", "sourceOwnedNamedReaderUnownedLinksIgnoredDelta"),
    "source_owned_named_reader_route_budget_exhausted": ("sourceOwnedNamedReaderRouteBudgetExhaustedCount", "sourceOwnedNamedReaderRouteBudgetExhaustedDelta"),
    "source_owned_named_reader_manifest_segment_verified": ("sourceOwnedNamedReaderManifestSegmentVerifiedCount", "sourceOwnedNamedReaderManifestSegmentVerifiedDelta"),
    "source_owned_named_reader_manifest_segment_unverified": ("sourceOwnedNamedReaderManifestSegmentUnverifiedCount", "sourceOwnedNamedReaderManifestSegmentUnverifiedDelta"),
    "external_script_candidates_found": ("playerExternalScriptCandidatesFoundCount", "playerExternalScriptCandidatesFoundDelta"),
    "external_script_candidates_empty": ("playerExternalScriptCandidatesEmptyCount", "playerExternalScriptCandidatesEmptyDelta"),
    "observed_reader_html_selected": ("playerObservedReaderHtmlSelectedCount", "playerObservedReaderHtmlSelectedDelta"),
    "observed_reader_script_candidates": ("playerObservedReaderScriptCandidatesCount", "playerObservedReaderScriptCandidatesDelta"),
    "observed_reader_script_empty": ("playerObservedReaderScriptEmptyCount", "playerObservedReaderScriptEmptyDelta"),
    "observed_reader_bootstrap_docs": ("playerObservedReaderBootstrapDocsCount", "playerObservedReaderBootstrapDocsDelta"),
    "observed_reader_embedded_candidate": ("playerObservedReaderEmbeddedCandidateCount", "playerObservedReaderEmbeddedCandidateDelta"),
    "observed_reader_embedded_terminal": ("playerObservedReaderEmbeddedTerminalCount", "playerObservedReaderEmbeddedTerminalDelta"),
    "typed_hoster_terminal_media_probed": ("playerTypedHosterTerminalCount", "playerTypedHosterTerminalDelta"),
    "typed_hoster_reader_terminal_probed": ("playerTypedHosterReaderTerminalCount", "playerTypedHosterReaderTerminalDelta"),
    "external_script_tags_seen": ("playerExternalScriptTagsSeenCount", "playerExternalScriptTagsSeenDelta"),
    "external_script_src_missing": ("playerExternalScriptSrcMissingCount", "playerExternalScriptSrcMissingDelta"),
    "external_script_src_seen": ("playerExternalScriptSrcSeenCount", "playerExternalScriptSrcSeenDelta"),
    "external_script_url_invalid": ("playerExternalScriptUrlInvalidCount", "playerExternalScriptUrlInvalidDelta"),
    "external_script_origin_rejected": ("playerExternalScriptOriginRejectedCount", "playerExternalScriptOriginRejectedDelta"),
    "external_script_duplicate": ("playerExternalScriptDuplicateCount", "playerExternalScriptDuplicateDelta"),
    "external_script_fetch_attempted": ("playerExternalScriptFetchAttemptedCount", "playerExternalScriptFetchAttemptedDelta"),
    "external_script_response_missing": ("playerExternalScriptResponseMissingCount", "playerExternalScriptResponseMissingDelta"),
    "external_script_response_4xx": ("playerExternalScriptResponse4xxCount", "playerExternalScriptResponse4xxDelta"),
    "external_script_response_5xx": ("playerExternalScriptResponse5xxCount", "playerExternalScriptResponse5xxDelta"),
    "external_script_response_other": ("playerExternalScriptResponseOtherCount", "playerExternalScriptResponseOtherDelta"),
    "external_script_redirect_rejected": ("playerExternalScriptRedirectRejectedCount", "playerExternalScriptRedirectRejectedDelta"),
    "external_script_response_2xx": ("playerExternalScriptResponse2xxCount", "playerExternalScriptResponse2xxDelta"),
    "external_script_length_rejected": ("playerExternalScriptLengthRejectedCount", "playerExternalScriptLengthRejectedDelta"),
    "external_script_type_rejected": ("playerExternalScriptTypeRejectedCount", "playerExternalScriptTypeRejectedDelta"),
    "external_script_html_rejected": ("playerExternalScriptHtmlRejectedCount", "playerExternalScriptHtmlRejectedDelta"),
    "external_script_code_accepted": ("playerExternalScriptCodeAcceptedCount", "playerExternalScriptCodeAcceptedDelta"),
    "external_script_static_requests_empty": ("playerExternalScriptStaticRequestsEmptyCount", "playerExternalScriptStaticRequestsEmptyDelta"),
    "external_script_request_candidate": ("playerExternalScriptRequestCandidateCount", "playerExternalScriptRequestCandidateDelta"),
    "external_script_request_origin_rejected": ("playerExternalScriptRequestOriginRejectedCount", "playerExternalScriptRequestOriginRejectedDelta"),
    "external_script_request_executed": ("playerExternalScriptRequestExecutedCount", "playerExternalScriptRequestExecutedDelta"),
    "external_script_request_response_accepted": ("playerExternalScriptRequestResponseAcceptedCount", "playerExternalScriptRequestResponseAcceptedDelta"),
    "external_script_request_response_missing": ("playerExternalScriptRequestResponseMissingCount", "playerExternalScriptRequestResponseMissingDelta"),
    "external_script_fetch_or_parse_error": ("playerExternalScriptFetchOrParseErrorCount", "playerExternalScriptFetchOrParseErrorDelta"),
    "continuation_invoked": ("playerContinuationInvocationCount", "playerContinuationInvocationDelta"),
    "continuation_doc_seen": ("playerContinuationDocumentCount", "playerContinuationDocumentDelta"),
    "continuation_row_extracted": ("playerContinuationRowExtractedCount", "playerContinuationRowExtractedDelta"),
    "continuation_row_origin_rejected": ("playerContinuationOriginRejectedCount", "playerContinuationOriginRejectedDelta"),
    "continuation_row_duplicate_fingerprint": ("playerContinuationFingerprintDuplicateCount", "playerContinuationFingerprintDuplicateDelta"),
    "continuation_row_duplicate_url": ("playerContinuationUrlDuplicateCount", "playerContinuationUrlDuplicateDelta"),
    "continuation_row_executed": ("playerContinuationRowExecutedCount", "playerContinuationRowExecutedDelta"),
    "continuation_external_script_seen": ("playerContinuationExternalScriptCount", "playerContinuationExternalScriptDelta"),
    "continuation_external_fetch_accepted": ("playerContinuationExternalFetchAcceptedCount", "playerContinuationExternalFetchAcceptedDelta"),
    "continuation_external_length_rejected": ("playerContinuationExternalLengthRejectedCount", "playerContinuationExternalLengthRejectedDelta"),
    "continuation_external_type_rejected": ("playerContinuationExternalTypeRejectedCount", "playerContinuationExternalTypeRejectedDelta"),
    "continuation_external_html_rejected": ("playerContinuationExternalHtmlRejectedCount", "playerContinuationExternalHtmlRejectedDelta"),
    "continuation_external_code_accepted": ("playerContinuationExternalCodeAcceptedCount", "playerContinuationExternalCodeAcceptedDelta"),
    "continuation_external_row_extracted": ("playerContinuationExternalRowExtractedCount", "playerContinuationExternalRowExtractedDelta"),
    "continuation_external_row_origin_rejected": ("playerContinuationExternalOriginRejectedCount", "playerContinuationExternalOriginRejectedDelta"),
    "continuation_external_row_executed": ("playerContinuationExternalRowExecutedCount", "playerContinuationExternalRowExecutedDelta"),
    "continuation_external_doc_produced": ("playerContinuationExternalDocumentProducedCount", "playerContinuationExternalDocumentProducedDelta"),
    "continuation_external_row_response_2xx": ("playerContinuationExternalRowResponse2xxCount", "playerContinuationExternalRowResponse2xxDelta"),
    "continuation_external_row_response_3xx": ("playerContinuationExternalRowResponse3xxCount", "playerContinuationExternalRowResponse3xxDelta"),
    "continuation_external_row_response_4xx": ("playerContinuationExternalRowResponse4xxCount", "playerContinuationExternalRowResponse4xxDelta"),
    "continuation_external_row_response_401": ("playerContinuationExternalRowResponse401Count", "playerContinuationExternalRowResponse401Delta"),
    "continuation_external_row_response_403": ("playerContinuationExternalRowResponse403Count", "playerContinuationExternalRowResponse403Delta"),
    "continuation_external_row_response_404": ("playerContinuationExternalRowResponse404Count", "playerContinuationExternalRowResponse404Delta"),
    "continuation_external_row_404_path_player_root_bare": ("playerContinuationExternalRow404PathPlayerRootBareCount", "playerContinuationExternalRow404PathPlayerRootBareDelta"),
    "continuation_external_row_404_path_player_root_single_numeric": ("playerContinuationExternalRow404PathPlayerRootSingleNumericCount", "playerContinuationExternalRow404PathPlayerRootSingleNumericDelta"),
    "continuation_external_row_404_path_player_root_single_idlike": ("playerContinuationExternalRow404PathPlayerRootSingleIdlikeCount", "playerContinuationExternalRow404PathPlayerRootSingleIdlikeDelta"),
    "continuation_external_row_404_path_player_root_single_slug": ("playerContinuationExternalRow404PathPlayerRootSingleSlugCount", "playerContinuationExternalRow404PathPlayerRootSingleSlugDelta"),
    "continuation_external_row_404_path_player_root_multi": ("playerContinuationExternalRow404PathPlayerRootMultiCount", "playerContinuationExternalRow404PathPlayerRootMultiDelta"),
    "continuation_external_row_404_path_player_nested": ("playerContinuationExternalRow404PathPlayerNestedCount", "playerContinuationExternalRow404PathPlayerNestedDelta"),
    "continuation_external_row_404_path_other": ("playerContinuationExternalRow404PathOtherCount", "playerContinuationExternalRow404PathOtherDelta"),
    "continuation_external_row_404_query_present": ("playerContinuationExternalRow404QueryPresentCount", "playerContinuationExternalRow404QueryPresentDelta"),
    "continuation_external_row_404_query_absent": ("playerContinuationExternalRow404QueryAbsentCount", "playerContinuationExternalRow404QueryAbsentDelta"),
    "continuation_external_row_response_405": ("playerContinuationExternalRowResponse405Count", "playerContinuationExternalRowResponse405Delta"),
    "continuation_external_row_response_409": ("playerContinuationExternalRowResponse409Count", "playerContinuationExternalRowResponse409Delta"),
    "continuation_external_row_response_422": ("playerContinuationExternalRowResponse422Count", "playerContinuationExternalRowResponse422Delta"),
    "continuation_external_row_response_429": ("playerContinuationExternalRowResponse429Count", "playerContinuationExternalRowResponse429Delta"),
    "continuation_external_row_response_4xx_other": ("playerContinuationExternalRowResponse4xxOtherCount", "playerContinuationExternalRowResponse4xxOtherDelta"),
    "continuation_external_row_method_get": ("playerContinuationExternalRowMethodGetCount", "playerContinuationExternalRowMethodGetDelta"),
    "continuation_external_row_method_post": ("playerContinuationExternalRowMethodPostCount", "playerContinuationExternalRowMethodPostDelta"),
    "continuation_external_row_body_none": ("playerContinuationExternalRowBodyNoneCount", "playerContinuationExternalRowBodyNoneDelta"),
    "continuation_external_row_body_json": ("playerContinuationExternalRowBodyJsonCount", "playerContinuationExternalRowBodyJsonDelta"),
    "continuation_external_row_body_form": ("playerContinuationExternalRowBodyFormCount", "playerContinuationExternalRowBodyFormDelta"),
    "continuation_external_row_body_raw": ("playerContinuationExternalRowBodyRawCount", "playerContinuationExternalRowBodyRawDelta"),
    "continuation_external_row_body_other": ("playerContinuationExternalRowBodyOtherCount", "playerContinuationExternalRowBodyOtherDelta"),
    "continuation_external_row_cookie_present": ("playerContinuationExternalRowCookiePresentCount", "playerContinuationExternalRowCookiePresentDelta"),
    "continuation_external_row_cookie_absent": ("playerContinuationExternalRowCookieAbsentCount", "playerContinuationExternalRowCookieAbsentDelta"),
    "continuation_external_row_response_5xx": ("playerContinuationExternalRowResponse5xxCount", "playerContinuationExternalRowResponse5xxDelta"),
    "continuation_external_row_response_other": ("playerContinuationExternalRowResponseOtherCount", "playerContinuationExternalRowResponseOtherDelta"),
    "continuation_external_row_network_error": ("playerContinuationExternalRowNetworkErrorCount", "playerContinuationExternalRowNetworkErrorDelta"),
    "continuation_external_row_redirect_same_origin": ("playerContinuationExternalRowRedirectSameOriginCount", "playerContinuationExternalRowRedirectSameOriginDelta"),
    "continuation_external_row_redirect_cross_origin": ("playerContinuationExternalRowRedirectCrossOriginCount", "playerContinuationExternalRowRedirectCrossOriginDelta"),
    "continuation_external_row_redirect_invalid": ("playerContinuationExternalRowRedirectInvalidCount", "playerContinuationExternalRowRedirectInvalidDelta"),
    "continuation_external_call_seen": ("playerContinuationExternalCallCount", "playerContinuationExternalCallDelta"),
    "continuation_external_fetch_call_seen": ("playerContinuationExternalFetchCallCount", "playerContinuationExternalFetchCallDelta"),
    "continuation_external_member_call_seen": ("playerContinuationExternalMemberCallCount", "playerContinuationExternalMemberCallDelta"),
    "continuation_external_ajax_call_seen": ("playerContinuationExternalAjaxCallCount", "playerContinuationExternalAjaxCallDelta"),
    "continuation_external_xhr_call_seen": ("playerContinuationExternalXhrCallCount", "playerContinuationExternalXhrCallDelta"),
    "continuation_external_static_url_rejected": ("playerContinuationExternalStaticUrlRejectedCount", "playerContinuationExternalStaticUrlRejectedDelta"),
    "continuation_external_body_rejected": ("playerContinuationExternalBodyRejectedCount", "playerContinuationExternalBodyRejectedDelta"),
    "continuation_external_intent_rejected": ("playerContinuationExternalIntentRejectedCount", "playerContinuationExternalIntentRejectedDelta"),
    "continuation_external_intent_sensitive_rejected": ("playerContinuationExternalIntentSensitiveRejectedCount", "playerContinuationExternalIntentSensitiveRejectedDelta"),
    "continuation_external_intent_player_path_rejected": ("playerContinuationExternalIntentPlayerPathRejectedCount", "playerContinuationExternalIntentPlayerPathRejectedDelta"),
    "continuation_external_intent_other_rejected": ("playerContinuationExternalIntentOtherRejectedCount", "playerContinuationExternalIntentOtherRejectedDelta"),
    "continuation_external_static_candidate_accepted": ("playerContinuationExternalStaticCandidateAcceptedCount", "playerContinuationExternalStaticCandidateAcceptedDelta"),
    "continuation_external_direct_literal_member_resolved": ("playerContinuationExternalDirectLiteralMemberResolvedCount", "playerContinuationExternalDirectLiteralMemberResolvedDelta"),
    "continuation_external_url_value_unresolved": ("playerContinuationExternalUrlValueUnresolvedCount", "playerContinuationExternalUrlValueUnresolvedDelta"),
    "continuation_external_url_address_rejected": ("playerContinuationExternalUrlAddressRejectedCount", "playerContinuationExternalUrlAddressRejectedDelta"),
    "continuation_external_url_origin_rejected": ("playerContinuationExternalUrlOriginRejectedCount", "playerContinuationExternalUrlOriginRejectedDelta"),
    "continuation_external_url_shape_identifier": ("playerContinuationExternalUrlShapeIdentifierCount", "playerContinuationExternalUrlShapeIdentifierDelta"),
    "continuation_external_url_shape_member": ("playerContinuationExternalUrlShapeMemberCount", "playerContinuationExternalUrlShapeMemberDelta"),
    "continuation_external_url_shape_template": ("playerContinuationExternalUrlShapeTemplateCount", "playerContinuationExternalUrlShapeTemplateDelta"),
    "continuation_external_url_shape_concat": ("playerContinuationExternalUrlShapeConcatCount", "playerContinuationExternalUrlShapeConcatDelta"),
    "continuation_external_url_shape_call": ("playerContinuationExternalUrlShapeCallCount", "playerContinuationExternalUrlShapeCallDelta"),
    "continuation_external_url_shape_conditional": ("playerContinuationExternalUrlShapeConditionalCount", "playerContinuationExternalUrlShapeConditionalDelta"),
    "continuation_external_url_shape_other": ("playerContinuationExternalUrlShapeOtherCount", "playerContinuationExternalUrlShapeOtherDelta"),
    "continuation_external_url_identifier_collected_unresolved": ("playerContinuationExternalUrlIdentifierCollectedUnresolvedCount", "playerContinuationExternalUrlIdentifierCollectedUnresolvedDelta"),
    "continuation_external_url_identifier_declaration_uncollected": ("playerContinuationExternalUrlIdentifierDeclarationUncollectedCount", "playerContinuationExternalUrlIdentifierDeclarationUncollectedDelta"),
    "continuation_external_url_identifier_no_declaration": ("playerContinuationExternalUrlIdentifierNoDeclarationCount", "playerContinuationExternalUrlIdentifierNoDeclarationDelta"),
    "continuation_external_url_identifier_rhs_identifier": ("playerContinuationExternalUrlIdentifierRhsIdentifierCount", "playerContinuationExternalUrlIdentifierRhsIdentifierDelta"),
    "continuation_external_url_identifier_rhs_member": ("playerContinuationExternalUrlIdentifierRhsMemberCount", "playerContinuationExternalUrlIdentifierRhsMemberDelta"),
    "continuation_external_url_identifier_rhs_template": ("playerContinuationExternalUrlIdentifierRhsTemplateCount", "playerContinuationExternalUrlIdentifierRhsTemplateDelta"),
    "continuation_external_url_identifier_rhs_concat": ("playerContinuationExternalUrlIdentifierRhsConcatCount", "playerContinuationExternalUrlIdentifierRhsConcatDelta"),
    "continuation_external_url_identifier_rhs_call": ("playerContinuationExternalUrlIdentifierRhsCallCount", "playerContinuationExternalUrlIdentifierRhsCallDelta"),
    "continuation_external_url_identifier_rhs_conditional": ("playerContinuationExternalUrlIdentifierRhsConditionalCount", "playerContinuationExternalUrlIdentifierRhsConditionalDelta"),
    "continuation_external_url_identifier_rhs_other": ("playerContinuationExternalUrlIdentifierRhsOtherCount", "playerContinuationExternalUrlIdentifierRhsOtherDelta"),
}


def sanitized_network_execution_summary(result: dict[str, Any]) -> dict[str, Any]:
    """Persist causal network progress without addresses, headers or bodies.

    Health results already contain bounded network observations. Repair/Learning
    only needs to know whether an executed hypothesis emitted provider requests,
    whether they succeeded, and how deep they reached. Keeping only aggregate
    enums/counters makes rejected experiments useful without retaining private
    or signed network material.
    """
    tests = [
        row for row in result.get("tests") or []
        if isinstance(row, dict)
    ]
    observations = [
        row
        for test in tests
        for row in test.get("network_observations") or []
        if isinstance(row, dict) and row.get("infrastructure") is not True
    ]
    brain_causal_counts = {
        summary_field: 0
        for event, (summary_field, _delta_field) in _BRAIN_CAUSAL_EVENT_FIELDS.items()
        if event not in _OPTIONAL_NAMED_READER_CAUSAL_EVENTS
    }
    for test in tests:
        events = test.get("brain_causal_events")
        if not isinstance(events, dict):
            continue
        for event, (summary_field, _delta_field) in _BRAIN_CAUSAL_EVENT_FIELDS.items():
            # A boolean or fractional event is not evidence that the Lego ran.
            raw_count = _strict_integer_telemetry(events.get(event))
            value = max(0, min(256, raw_count)) if raw_count is not None else 0
            # The named-reader strategy is an opt-in causal observation.
            # Do not silently add optional zero-valued fields to every
            # historical provider's summary. Existing delta contracts are
            # byte-stable when the capability was not exercised.
            if event in _OPTIONAL_NAMED_READER_CAUSAL_EVENTS and value == 0:
                continue
            brain_causal_counts[summary_field] = min(
                256, brain_causal_counts.get(summary_field, 0) + value
            )

    status_buckets = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0}
    stages: set[str] = set()
    methods: set[str] = set()
    response_kinds: set[str] = set()
    player_response_kinds: set[str] = set()
    player_response_fields: set[str] = set()
    player_script_resource_kinds: set[str] = set()
    player_script_resource_roles: set[str] = set()
    player_script_resource_locations: set[str] = set()
    player_script_resource_origins: set[str] = set()
    player_script_resource_count = 0
    player_inline_field_count = 0
    player_continuation_request_count = 0
    player_continuation_status_buckets = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0}
    player_continuation_response_kinds: set[str] = set()
    external_script_bootstrap_request_count = 0
    external_script_bootstrap_status_buckets = {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0}
    external_script_bootstrap_response_kinds: set[str] = set()
    successful = 0
    successful_player_responses = 0
    network_failures = 0

    for row in observations:
        raw_stage = str(row.get("stage") or "provider_fetch").strip().casefold()
        stage = raw_stage if raw_stage in {*_NETWORK_STAGE_ORDER.keys(), "provider_fetch"} else "other"
        stages.add(stage)

        method = str(row.get("method") or "GET").strip().upper()
        if method in {"GET", "POST", "HEAD"}:
            methods.add(method)

        function_names = {
            str(value or "").strip()
            for value in row.get("provider_function_names") or []
            if isinstance(value, str) and str(value or "").strip()
        }
        is_player_continuation = "playerResponseContinuation" in function_names
        is_external_script_bootstrap = (
            ("externalPlayerScriptBootstrap" in function_names
             or "continuationExternalPlayerScriptBootstrap" in function_names)
            and not is_player_continuation
        )

        status = row.get("status")
        try:
            code = int(status) if status is not None else 0
        except (TypeError, ValueError):
            code = 0
        if 200 <= code < 300:
            bucket = "2xx"
            status_buckets[bucket] += 1
            successful += 1
        elif 300 <= code < 400:
            bucket = "3xx"
            status_buckets[bucket] += 1
            successful += 1
        elif 400 <= code < 500:
            bucket = "4xx"
            status_buckets[bucket] += 1
        elif code >= 500:
            bucket = "5xx"
            status_buckets[bucket] += 1
        else:
            bucket = "network"
            status_buckets[bucket] += 1
            network_failures += 1

        if is_player_continuation:
            player_continuation_request_count = min(256, player_continuation_request_count + 1)
            player_continuation_status_buckets[bucket] = min(
                256, player_continuation_status_buckets[bucket] + 1
            )
        elif is_external_script_bootstrap:
            external_script_bootstrap_request_count = min(
                256, external_script_bootstrap_request_count + 1
            )
            external_script_bootstrap_status_buckets[bucket] = min(
                256, external_script_bootstrap_status_buckets[bucket] + 1
            )

        shape = row.get("response_structure")
        kind = str(shape.get("kind") or "").strip().casefold() if isinstance(shape, dict) else ""
        if kind in {"html", "json", "javascript", "text", "binary", "media"}:
            response_kinds.add(kind)
            if 200 <= code < 400:
                if is_player_continuation:
                    player_continuation_response_kinds.add(kind)
                elif is_external_script_bootstrap:
                    external_script_bootstrap_response_kinds.add(kind)
        if stage == "player" and 200 <= code < 400:
            successful_player_responses += 1
            if kind in {"html", "json", "javascript", "text", "binary", "media"}:
                player_response_kinds.add(kind)
            if kind == "json" and isinstance(shape, dict):
                for field in (shape.get("fields") or [])[:64]:
                    if not isinstance(field, dict):
                        continue
                    token = response_field_token(field.get("path"), field.get("type"))
                    if token:
                        player_response_fields.add(token)
                        if len(player_response_fields) >= 64:
                            break
            if kind == "html" and isinstance(shape, dict):
                resources = shape.get("script_resources")
                if isinstance(resources, list):
                    for resource in resources[:8]:
                        if not isinstance(resource, dict):
                            continue
                        resource_kind = str(resource.get("kind") or "").strip().casefold()
                        resource_role = str(resource.get("role") or "").strip().casefold()
                        resource_location = str(resource.get("location") or "").strip().casefold()
                        resource_origin = str(resource.get("origin") or "").strip().casefold()
                        valid_kind = resource_kind in {"absolute_url", "protocol_relative_url", "root_relative_url", "relative_path"}
                        valid_role = resource_role in {"app_entry", "start_entry", "chunk", "other_script"}
                        valid_location = resource_location in {"src_attribute", "inline_import"}
                        valid_origin = resource_origin in {"same_origin", "cross_origin", "unknown"}
                        if not (valid_kind and valid_role and valid_location and valid_origin):
                            continue
                        player_script_resource_kinds.add(resource_kind)
                        player_script_resource_roles.add(resource_role)
                        player_script_resource_locations.add(resource_location)
                        player_script_resource_origins.add(resource_origin)
                        player_script_resource_count = min(256, player_script_resource_count + 1)
                inline_fields = shape.get("inline_fields")
                if isinstance(inline_fields, list):
                    player_inline_field_count = min(
                        256, player_inline_field_count + min(12, len(inline_fields))
                    )

    deepest = max(
        stages,
        key=lambda value: _NETWORK_STAGE_ORDER.get(value, 0),
        default="none",
    )
    return {
        "schemaVersion": 1,
        "providerRequestCount": len(observations),
        "successfulProviderRequestCount": successful,
        "networkFailureCount": network_failures,
        "statusBuckets": status_buckets,
        "methods": sorted(methods),
        "stages": sorted(stages, key=lambda value: (_NETWORK_STAGE_ORDER.get(value, 0), value)),
        "deepestStage": deepest,
        "responseKinds": sorted(response_kinds),
        "successfulPlayerResponseCount": successful_player_responses,
        "playerResponseKinds": sorted(player_response_kinds),
        "playerResponseFields": sorted(player_response_fields)[:64],
        "playerScriptResourceCount": player_script_resource_count,
        "playerScriptResourceKinds": sorted(player_script_resource_kinds),
        "playerScriptResourceRoles": sorted(player_script_resource_roles),
        "playerScriptResourceLocations": sorted(player_script_resource_locations),
        "playerScriptResourceOrigins": sorted(player_script_resource_origins),
        "playerInlineFieldCount": player_inline_field_count,
        "playerContinuationRequestCount": player_continuation_request_count,
        "playerContinuationStatusBuckets": player_continuation_status_buckets,
        "playerContinuationResponseKinds": sorted(player_continuation_response_kinds),
        "externalScriptBootstrapRequestCount": external_script_bootstrap_request_count,
        "externalScriptBootstrapStatusBuckets": external_script_bootstrap_status_buckets,
        "externalScriptBootstrapResponseKinds": sorted(external_script_bootstrap_response_kinds),
        **brain_causal_counts,
        "proofAuthority": False,
        "publicationAuthority": False,
        "rawAddressRetained": False,
        "headersRetained": False,
        "bodyRetained": False,
    }


def sanitized_network_execution_delta(
    parent_result: dict[str, Any],
    candidate_result: dict[str, Any],
) -> dict[str, Any]:
    """Return candidate-minus-parent causal network aggregates only."""
    parent = sanitized_network_execution_summary(parent_result)
    candidate = sanitized_network_execution_summary(candidate_result)
    parent_buckets = parent.get("statusBuckets") or {}
    candidate_buckets = candidate.get("statusBuckets") or {}
    bucket_names = ("2xx", "3xx", "4xx", "5xx", "network")
    bucket_delta = {
        name: int(candidate_buckets.get(name) or 0) - int(parent_buckets.get(name) or 0)
        for name in bucket_names
    }
    parent_methods = set(parent.get("methods") or [])
    candidate_methods = set(candidate.get("methods") or [])
    parent_stages = set(parent.get("stages") or [])
    candidate_stages = set(candidate.get("stages") or [])
    parent_kinds = set(parent.get("responseKinds") or [])
    candidate_kinds = set(candidate.get("responseKinds") or [])
    parent_player_kinds = set(parent.get("playerResponseKinds") or [])
    candidate_player_kinds = set(candidate.get("playerResponseKinds") or [])
    parent_fields = set(parent.get("playerResponseFields") or [])
    candidate_fields = set(candidate.get("playerResponseFields") or [])
    parent_script_kinds = set(parent.get("playerScriptResourceKinds") or [])
    candidate_script_kinds = set(candidate.get("playerScriptResourceKinds") or [])
    parent_script_roles = set(parent.get("playerScriptResourceRoles") or [])
    candidate_script_roles = set(candidate.get("playerScriptResourceRoles") or [])
    parent_script_locations = set(parent.get("playerScriptResourceLocations") or [])
    candidate_script_locations = set(candidate.get("playerScriptResourceLocations") or [])
    parent_script_origins = set(parent.get("playerScriptResourceOrigins") or [])
    candidate_script_origins = set(candidate.get("playerScriptResourceOrigins") or [])
    parent_continuation_buckets = parent.get("playerContinuationStatusBuckets") or {}
    candidate_continuation_buckets = candidate.get("playerContinuationStatusBuckets") or {}
    continuation_bucket_delta = {
        name: int(candidate_continuation_buckets.get(name) or 0)
        - int(parent_continuation_buckets.get(name) or 0)
        for name in bucket_names
    }
    parent_external_buckets = parent.get("externalScriptBootstrapStatusBuckets") or {}
    candidate_external_buckets = candidate.get("externalScriptBootstrapStatusBuckets") or {}
    external_bucket_delta = {
        name: int(candidate_external_buckets.get(name) or 0)
        - int(parent_external_buckets.get(name) or 0)
        for name in bucket_names
    }
    parent_continuation_kinds = set(parent.get("playerContinuationResponseKinds") or [])
    candidate_continuation_kinds = set(candidate.get("playerContinuationResponseKinds") or [])
    parent_external_kinds = set(parent.get("externalScriptBootstrapResponseKinds") or [])
    candidate_external_kinds = set(candidate.get("externalScriptBootstrapResponseKinds") or [])
    parent_deepest = str(parent.get("deepestStage") or "none")
    candidate_deepest = str(candidate.get("deepestStage") or "none")
    parent_rank = _NETWORK_STAGE_ORDER.get(parent_deepest, 0)
    candidate_rank = _NETWORK_STAGE_ORDER.get(candidate_deepest, 0)
    return {
        "schemaVersion": 1,
        "providerRequestDelta": (
            int(candidate.get("providerRequestCount") or 0)
            - int(parent.get("providerRequestCount") or 0)
        ),
        "successfulProviderRequestDelta": (
            int(candidate.get("successfulProviderRequestCount") or 0)
            - int(parent.get("successfulProviderRequestCount") or 0)
        ),
        "successfulPlayerResponseDelta": (
            int(candidate.get("successfulPlayerResponseCount") or 0)
            - int(parent.get("successfulPlayerResponseCount") or 0)
        ),
        "networkFailureDelta": (
            int(candidate.get("networkFailureCount") or 0)
            - int(parent.get("networkFailureCount") or 0)
        ),
        "statusBucketDelta": bucket_delta,
        "newMethods": sorted(candidate_methods - parent_methods),
        "newStages": sorted(
            candidate_stages - parent_stages,
            key=lambda value: (_NETWORK_STAGE_ORDER.get(value, 0), value),
        ),
        "newResponseKinds": sorted(candidate_kinds - parent_kinds),
        "newPlayerResponseKinds": sorted(candidate_player_kinds - parent_player_kinds),
        "newPlayerResponseFields": sorted(candidate_fields - parent_fields)[:64],
        "playerScriptResourceDelta": (
            int(candidate.get("playerScriptResourceCount") or 0)
            - int(parent.get("playerScriptResourceCount") or 0)
        ),
        "playerInlineFieldDelta": (
            int(candidate.get("playerInlineFieldCount") or 0)
            - int(parent.get("playerInlineFieldCount") or 0)
        ),
        "newPlayerScriptResourceKinds": sorted(candidate_script_kinds - parent_script_kinds),
        "newPlayerScriptResourceRoles": sorted(candidate_script_roles - parent_script_roles),
        "newPlayerScriptResourceLocations": sorted(candidate_script_locations - parent_script_locations),
        "newPlayerScriptResourceOrigins": sorted(candidate_script_origins - parent_script_origins),
        "playerContinuationRequestDelta": (
            int(candidate.get("playerContinuationRequestCount") or 0)
            - int(parent.get("playerContinuationRequestCount") or 0)
        ),
        "playerContinuationStatusBucketDelta": continuation_bucket_delta,
        "newPlayerContinuationResponseKinds": sorted(
            candidate_continuation_kinds - parent_continuation_kinds
        ),
        "externalScriptBootstrapRequestDelta": (
            int(candidate.get("externalScriptBootstrapRequestCount") or 0)
            - int(parent.get("externalScriptBootstrapRequestCount") or 0)
        ),
        "externalScriptBootstrapStatusBucketDelta": external_bucket_delta,
        "newExternalScriptBootstrapResponseKinds": sorted(
            candidate_external_kinds - parent_external_kinds
        ),
        **{
            delta_field: (
                int(candidate.get(summary_field) or 0)
                - int(parent.get(summary_field) or 0)
            )
            for event, (summary_field, delta_field) in _BRAIN_CAUSAL_EVENT_FIELDS.items()
            if event not in _OPTIONAL_NAMED_READER_CAUSAL_EVENTS
            or summary_field in candidate
            or summary_field in parent
        },
        "parentDeepestStage": parent_deepest,
        "candidateDeepestStage": candidate_deepest,
        "stageRankDelta": candidate_rank - parent_rank,
        "stageAdvanced": candidate_rank > parent_rank,
        "proofAuthority": False,
        "publicationAuthority": False,
        "rawAddressRetained": False,
        "headersRetained": False,
        "bodyRetained": False,
    }


def freeze_exploration_generation_context(
    candidate: dict[str, Any], executed_event: dict[str, Any],
) -> dict[str, Any]:
    """Freeze safe source inputs before the next speculative Deep replan.

    Only allowlisted plan enums and already normalized request templates
    survive. The frozen event is immutable source evidence, never authority
    to publish the child or to claim media decoding.
    """
    from fast_child_observation_context import (
        safe_observation_recipes, safe_source_generation_plan,
    )
    frozen: dict[str, Any] = {}
    plan = safe_source_generation_plan(
        candidate.get("brain_repair_plan"),
        provider=str(candidate.get("canonical_id") or candidate.get("upstream_id") or ""),
        parent_sha=str(executed_event.get("parent_sha256") or ""),
        profile=str(executed_event.get("profile") or ""),
    )
    if plan:
        frozen["source_generation_plan"] = plan
    from adaptive_runtime import runtime_repair as adaptive
    recipes = safe_observation_recipes(
        candidate.get("brain_observed_request_recipes"),
        owned_hosts=adaptive.provider_owned_observation_origins(candidate),
    )
    if recipes:
        frozen["source_observed_request_recipes"] = recipes
    return frozen


def durable_promotion_state(result: dict[str, Any], reason: str) -> tuple[bool, str]:
    """Keep quick-only endpoint improvements as Learning evidence, never mutations.

    A durable promotion still requires positive identity for every playable
    stream. Readable media without verified content identity is provisional
    evidence only; it cannot become a durable learning mutation.
    """
    identity_ok, proof = automatic_repair_identity_gate(result)
    if str(reason or "").startswith("provisional_quick_"):
        return False, "quick_candidate_requires_strict_identity_replay"
    if not identity_ok:
        return False, proof
    if proof == "positive_content_identity_proof":
        return True, proof
    evidence = result.get("evidence") if isinstance(result.get("evidence"), dict) else {}
    playable = int(evidence.get("streams_playable") or 0)
    verified = int(evidence.get("identity_verified_streams") or 0)
    unknown = int(evidence.get("identity_unverified_streams") or 0)
    if playable <= 0 or verified < playable or unknown > 0:
        return False, "identity_gate:no_positive_content_identity_proof"
    playable_tests = [
        row for row in (result.get("tests") or [])
        if isinstance(row, dict) and int(row.get("streams_playable") or 0) > 0
    ]
    if not playable_tests:
        return False, "identity_gate:no_fixture_level_playable_identity_proof"
    for row in playable_tests:
        count = int(row.get("streams_playable") or 0)
        row_verified = int(row.get("identity_verified_streams") or 0)
        row_unknown = int(row.get("identity_unverified_streams") or 0)
        if row_verified < count or row_unknown > 0:
            fixture = (row.get("fixture") or {}).get("label") or "fixture"
            return False, f"identity_gate:{fixture}:playable_identity_not_fully_verified"
    return True, "positive_content_identity_proof"


def compare_causally_exercised_exploration_progress(
    parent_result: dict[str, Any],
    candidate: dict[str, Any],
    selected_result: dict[str, Any],
) -> tuple[bool, str]:
    """A deeper *generic* network frontier cannot validate an unexercised Bloc.

    This is an execution-stage guard, not a decoded-media proof or a provider
    repair. An installed evolved strategy must reach its own named causal
    boundary before Deep can chain its generated child as the next parent.
    Keep the usual generic frontier comparison for unrelated profiles and
    the existing strict publication/identity gates for all strategies.
    """
    ok, reason = compare_exploration_progress(parent_result, selected_result)
    if not ok:
        return ok, reason
    repair = candidate.get("runtime_repair") if isinstance(candidate, dict) else {}
    repair = repair if isinstance(repair, dict) else {}
    profile = str(repair.get("profile") or "").strip().casefold()
    if profile not in STRATEGY_EXECUTION_PROOF:
        return ok, reason
    plan = candidate.get("brain_repair_plan") or {}
    plan = plan if isinstance(plan, dict) else {}
    summary = sanitized_network_execution_summary(selected_result)
    delta = sanitized_network_execution_delta(parent_result, selected_result)
    failure = str(plan.get("failureClass") or "")
    exercised = strategy_causal_exercise_observed(
        profile, summary, delta, failure_class=failure,
    )
    successor = strategy_successor_handoff_authorized(
        profile, summary, delta, failure_class=failure,
    )
    # A player-continuation Bloc can successfully execute extracted script
    # rows WITHOUT emitting a single role-attributed continuation request.
    # This is real internal execution evidence, not an authorized transition
    # to another player/terminal strategy. The actual 67movies Learning
    # artifact had 4 external rows executed and 0 continuation requests.
    # Do not mark the Bloc unexercised or debit it as a functional negative:
    # hold this intermediary frontier until a discriminating request is seen.
    if successor is True:
        return ok, reason
    if exercised is True:
        return False, "exploration_strategy_successor_unproven"
    return (
        False,
        "exploration_strategy_not_exercised"
        if exercised is False else "exploration_strategy_execution_unattributed",
    )


def choose_repair_variant(
    parent_result: dict[str, Any],
    variants: list[tuple[dict[str, Any], dict[str, Any]]],
    *,
    exploration_chain_enabled: bool,
) -> tuple[dict[str, Any], dict[str, Any], str]:
    """Select by executed proof first, raw quality *within* the safe tier.

    The old raw-stream ordering could choose ten identity-contradictory
    unplayable links over a sibling that reached an observed player frontier.
    Worse, a higher-count identity-unknown candidate could mask a distinct
    already identity-verified improvement. Both variants were independently
    generated and retested; no new requests or synthetic proof are permitted.
    """
    if not variants:
        raise ValueError("cannot select a repair variant from an empty group")
    ranked = sorted(variants, key=lambda pair: quality_vector(pair[1]), reverse=True)
    identity_verified: list[tuple[dict[str, Any], dict[str, Any]]] = []
    provisional: list[tuple[dict[str, Any], dict[str, Any]]] = []
    diagnostic: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for candidate, result in ranked:
        accepted, reason = compare_results(parent_result, result)
        if accepted:
            durable, _ = durable_promotion_state(result, reason)
            (identity_verified if durable else provisional).append((candidate, result))
        elif exploration_chain_enabled and compare_causally_exercised_exploration_progress(
            parent_result, candidate, result,
        )[0]:
            diagnostic.append((candidate, result))
    for label, rows in (
        ("strict_identity_proof", identity_verified),
        ("provisional_playable_improvement", provisional),
        ("safe_diagnostic_frontier", diagnostic),
    ):
        if rows:
            selected, result = rows[0]
            return selected, result, label
    return ranked[0][0], ranked[0][1], "rejected_best_raw_quality"


def learning_deadline_reached() -> bool:
    raw = str(os.environ.get("NUVIO_BRAIN_DEADLINE_EPOCH_MS") or "").strip()
    if not raw:
        return False
    try:
        return int(time.time() * 1000) >= int(raw)
    except ValueError:
        return False


def accepted_runtime_program(candidate: dict[str, Any], result: dict[str, Any] | None = None) -> dict[str, Any] | None:
    """Return the bounded, sanitized runtime program that produced an accepted repair.

    The program is DATA, not published JavaScript. It deliberately excludes raw
    responses, cookies, tokens and stage-local paths so downstream v3 persistence
    can compile the winning behavior without reverse-engineering ProviderBase.
    """
    allowed_option_keys = {
        "base_url", "endpoint_origins", "types", "search_paths", "direct_paths",
        "request_recipes", "contract_probes", "repair_focus", "census_status", "experiment_variant",
        "experiment_generation", "experiment_failure_class", "experiment_strategy", "new_strategy_id",
        "provider_name", "scripted_request_mining", "source_reader_origins", "dle_live_search",
        "max_reader_attempts", "max_reader_route_visits", "transition_prefixes",
        "alias_search", "runtime_response_salvage", "document_request_mining", "session_bootstrap",
        "peer_route_min_variant", "peer_recipe_min_variant", "negative_memory_matches",
        "max_pages", "max_embeds", "max_depth", "max_recipe_passes", "timeout_ms", "user_agent",
        "blocked_hosts", "blocked_path_patterns", "route_prior_counts",
        "llm_experiment_fingerprint", "llm_experiment_applied",
    }
    for record in reversed(candidate.get("local_patches") or []):
        if not isinstance(record, dict):
            continue
        if (
            record.get("type") != "patch_profile"
            or (
                record.get("profile") != "adaptive_runtime_recovery"
                and record.get("engine") != "adaptive_runtime_recovery"
            )
            or record.get("phase") != "runtime"
            or not isinstance(record.get("options"), dict)
        ):
            continue
        options = {
            str(key): copy.deepcopy(value)
            for key, value in record["options"].items()
            if str(key) in allowed_option_keys
        }
        return {
            "schemaVersion": 1,
            "profile": "adaptive_runtime_recovery",
            "executedProfile": str(record.get("profile") or "adaptive_runtime_recovery"),
            "revision": int(record.get("revision") or 0),
            "options": options,
        }
    return None


def persist_runtime_profiles(config: dict[str, Any], assignments: dict[str, set[str]]) -> list[dict[str, Any]]:
    """Persist only profiles already accepted by a strict real deep retest."""
    provider_patches = config.setdefault("provider_patches", {})
    if not isinstance(provider_patches, dict):
        raise ValueError("provider_patches must be an object")
    records: list[dict[str, Any]] = []
    for provider_id, profile_names in sorted(assignments.items()):
        if not provider_id or not profile_names:
            continue
        current = provider_patches.setdefault(provider_id.casefold(), {})
        if not isinstance(current, dict):
            raise ValueError(f"provider_patches.{provider_id} must be an object")
        profiles = [str(value) for value in current.get("profiles") or [] if str(value).strip()]
        before = set(profiles)
        for profile_name in sorted(profile_names):
            if profile_name not in before:
                profiles.append(profile_name)
                records.append({"provider_id": provider_id.casefold(), "profile": profile_name})
        if profiles:
            current["profiles"] = profiles
    return records


def no_matching_profile_diagnostic(
    parent_key: str,
    candidate: dict[str, Any],
    result: dict[str, Any],
    profiles: list[str],
) -> dict[str, Any]:
    """Explain a zero-generation round instead of leaving attempts empty."""
    plan = candidate.get("brain_repair_plan")
    row: dict[str, Any] = {
        "parent_key": parent_key,
        "parent_sha256": candidate.get("sha256"),
        "profile": None,
        "status": "no_matching_profile",
        "reason": "no_matching_runtime_profiles",
        "matching_profile_count": len(profiles or []),
        "baseline_status": result.get("status"),
        "baseline_score": result.get("score"),
        "baseline_streams_returned": stream_count(result),
        "baseline_streams_playable": playable_stream_count(result),
        "baseline_runtime_errors": runtime_error_count(result),
        "baseline_malformed_requests": malformed_request_count(result),
        "brain_plan": copy.deepcopy(plan) if isinstance(plan, dict) else {},
    }
    exhaustion = candidate.get("brain_runtime_layer_exhaustion")
    if isinstance(exhaustion, dict):
        row["runtime_layer_exhaustion"] = copy.deepcopy(exhaustion)
    return row


def run_health(
    *,
    stage: Path,
    registry_path: Path,
    output_dir: Path,
    mode: str,
    health_check: Path = HEALTH_CHECK,
    health_config: Path | None = None,
) -> dict[str, Any]:
    output_dir.mkdir(parents=True, exist_ok=True)
    env = os.environ.copy()
    if health_config is not None:
        env['NUVIO_HEALTH_CONFIG'] = str(health_config.resolve())
    # Deep validation is network-bound. Six workers materially reduce wall time
    # while remaining bounded; callers can lower/raise it explicitly (health
    # check itself clamps the value to 1..8). Quick/availability modes are not
    # routed through this loop and retain the repository default concurrency.
    env.setdefault("NUVIO_HEALTH_CONCURRENCY", "6")
    env.update(
        {
            "NUVIO_STAGE": str(stage),
            "NUVIO_CANDIDATES_PATH": str(registry_path),
            "NUVIO_HEALTH_OUTPUT": str(output_dir),
            "NUVIO_HEALTH_RESULTS_FILENAME": "health-results.json",
            "NUVIO_DNS_PREFLIGHT_RESULTS": os.environ.get(
                "NUVIO_DNS_PREFLIGHT_RESULTS",
                str(output_dir.parent / "dns-preflight-report.json"),
            ),
        }
    )
    command = ["node", str(health_check), f"--{mode}"]
    subprocess.run(command, cwd=ROOT, env=env, check=True)
    return load_json(output_dir / "health-results.json")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", type=Path, default=ROOT / "staging")
    parser.add_argument("--output", type=Path, default=ROOT / "health-output")
    parser.add_argument("--registry", type=Path, default=None)
    parser.add_argument("--mode", choices=["deep"], default="deep")
    parser.add_argument("--max-rounds", type=int)
    parser.add_argument("--health-check", type=Path, default=HEALTH_CHECK, help=argparse.SUPPRESS)
    args = parser.parse_args()

    stage = args.stage.resolve()
    output = args.output.resolve()
    registry_path = args.registry.resolve() if args.registry is not None else stage / "candidates.json"
    if not registry_path.exists():
        raise SystemExit(f"missing candidate registry: {registry_path}")
    output.mkdir(parents=True, exist_ok=True)

    config = load_overrides()
    repair_config = config.get("runtime_repair") or {}
    requested_rounds = int(args.max_rounds if args.max_rounds is not None else repair_config.get("max_rounds", 3))
    if str(os.environ.get("NUVIO_BRAIN_PLANNER_MODE") or "").strip().casefold() == "learning":
        max_rounds = max(1, requested_rounds)
    else:
        max_rounds = max(0, min(5, requested_rounds))
    started = time.monotonic()

    registry = load_json(registry_path)
    original_candidates = [item for item in registry.get("candidates") or [] if isinstance(item, dict)]
    candidate_order = [str(item.get("key")) for item in original_candidates]
    current_candidates = {str(item.get("key")): copy.deepcopy(item) for item in original_candidates}

    baseline_dir = output / "repair-round-0-baseline"
    health_check_path = args.health_check.resolve()
    if not health_check_path.is_file():
        raise SystemExit(f"missing health-check script: {health_check_path}")
    baseline = run_health(stage=stage, registry_path=registry_path, output_dir=baseline_dir, mode=args.mode, health_check=health_check_path)
    current_results = {
        str(item.get("key")): copy.deepcopy(item)
        for item in baseline.get("results") or []
        if isinstance(item, dict) and item.get("key")
    }
    missing = [key for key in candidate_order if key not in current_results]
    if missing:
        raise RuntimeError("baseline health check omitted candidates: " + ", ".join(missing[:20]))

    audit: dict[str, Any] = {
        "schema_version": 2,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "mode": args.mode,
        "provider_specific_rules": False,
        "max_rounds": max_rounds,
        "rounds": [],
    }

    accepted_total = 0
    exploration_total = 0
    exploration_chain_enabled = str(os.environ.get("NUVIO_BRAIN_EXPLORATION_CHAIN") or "").strip() == "1"
    accepted_profile_assignments: dict[str, set[str]] = {}
    attempted_fingerprints: set[tuple[str, str, str]] = set()
    for round_number in range(1, max_rounds + 1):
        if learning_deadline_reached():
            audit["exit_reason"] = "learning_global_time_budget_exhausted"
            break
        attempts: list[dict[str, Any]] = []
        repair_candidates: list[dict[str, Any]] = []

        for parent_key in candidate_order:
            candidate = current_candidates[parent_key]
            result = current_results[parent_key]
            source_path = (stage / str(candidate.get("local_path") or "")).resolve()
            if not source_path.is_file():
                attempts.append({"parent_key": parent_key, "status": "skipped", "reason": "missing_parent_artifact"})
                continue
            source_text = source_path.read_text(encoding="utf-8", errors="strict")
            profiles = matching_profiles(candidate, result, source_text, config)
            if not profiles:
                attempts.append(
                    no_matching_profile_diagnostic(
                        parent_key, candidate, result, profiles
                    )
                )
                continue
            for profile_name in profiles:
                repaired, error = create_repair_candidate(stage, candidate, profile_name, round_number)
                plan_snapshot = copy.deepcopy(
                    (repaired.get("brain_repair_plan") if isinstance(repaired, dict) else None)
                    or candidate.get("brain_repair_plan")
                    or {}
                )
                row = {
                    "parent_key": parent_key,
                    "parent_sha256": candidate.get("sha256"),
                    "profile": profile_name,
                    "brain_plan": plan_snapshot,
                    "baseline_status": result.get("status"),
                    "baseline_score": result.get("score"),
                    "baseline_streams_returned": stream_count(result),
                    "baseline_streams_playable": playable_stream_count(result),
                    "baseline_runtime_errors": runtime_error_count(result),
                    "baseline_malformed_requests": malformed_request_count(result),
                }
                if repaired is None:
                    row.update({"status": "not_generated", "reason": error})
                else:
                    fingerprint = (
                        str(repaired.get("runtime_repair", {}).get("parent_sha256") or candidate.get("sha256") or ""),
                        str(profile_name),
                        str(repaired.get("sha256") or ""),
                    )
                    if fingerprint in attempted_fingerprints:
                        row.update(
                            {
                                "status": "skipped",
                                "reason": "identical_repair_already_retested",
                                "repair_key": repaired["key"],
                                "repair_sha256": repaired["sha256"],
                            }
                        )
                        (stage / repaired["local_path"]).unlink(missing_ok=True)
                    else:
                        attempted_fingerprints.add(fingerprint)
                        row.update(
                            {
                                "status": "generated",
                                "repair_key": repaired["key"],
                                "repair_sha256": repaired["sha256"],
                            }
                        )
                        repair_candidates.append(repaired)
                attempts.append(row)

        round_audit: dict[str, Any] = {
            "round": round_number,
            "generated_candidates": len(repair_candidates),
            "attempts": attempts,
            "accepted": [],
            "exploration_progress": [],
            "rejected": [],
        }
        audit["rounds"].append(round_audit)
        if not repair_candidates:
            break

        round_registry = copy.deepcopy(registry)
        round_registry["candidates"] = repair_candidates
        round_registry["candidate_count"] = len(repair_candidates)
        round_registry["canonical_provider_count"] = len(
            {item.get("canonical_id") for item in repair_candidates}
        )
        round_registry_path = stage / f"repair-round-{round_number}-candidates.json"
        write_json(round_registry_path, round_registry)

        round_output = output / f"repair-round-{round_number}"
        repaired_report = run_health(
            stage=stage,
            registry_path=round_registry_path,
            output_dir=round_output,
            mode=args.mode,
            health_check=health_check_path,
        )
        repaired_results = {
            str(item.get("key")): item
            for item in repaired_report.get("results") or []
            if isinstance(item, dict) and item.get("key")
        }

        variants_by_parent: dict[str, list[tuple[dict[str, Any], dict[str, Any]]]] = {}
        for repaired in repair_candidates:
            result = repaired_results.get(str(repaired.get("key")))
            parent_key = str((repaired.get("runtime_repair") or {}).get("parent_key") or "")
            if not result or not parent_key:
                round_audit["rejected"].append(
                    {
                        "repair_key": repaired.get("key"),
                        "parent_key": parent_key,
                        "brain_plan": copy.deepcopy(repaired.get("brain_repair_plan") or {}),
                        "reason": "missing_retest_result",
                    }
                )
                (stage / repaired["local_path"]).unlink(missing_ok=True)
                continue
            variants_by_parent.setdefault(parent_key, []).append((repaired, result))

        accepted_this_round = 0
        exploration_this_round = 0
        retryable_exploration_rejections = 0
        for parent_key, variants in variants_by_parent.items():
            parent_result = current_results[parent_key]
            selected_candidate, selected_result, selected_tier = choose_repair_variant(
                parent_result, variants, exploration_chain_enabled=exploration_chain_enabled,
            )
            ranked = sorted(variants, key=lambda pair: quality_vector(pair[1]), reverse=True)
            if selected_candidate["key"] != ranked[0][0]["key"]:
                print(
                    "FIELD_PROVIDER_BRAIN_SAFE_VARIANT_PRIORITY "
                    f"parent={parent_key} tier={selected_tier} variants={len(variants)} "
                    "raw_quality_winner_discarded=true publication_authority=false",
                    flush=True,
                )
            accepted, reason = compare_results(parent_result, selected_result)
            durable_promotable, durable_proof = durable_promotion_state(selected_result, reason)
            exploration_ok, exploration_reason = (
                compare_causally_exercised_exploration_progress(
                    parent_result, selected_candidate, selected_result,
                )
                if exploration_chain_enabled and not accepted
                else (False, "exploration_disabled_or_already_accepted")
            )

            for candidate_variant, result_variant in variants:
                is_selected = candidate_variant["key"] == selected_candidate["key"]
                diagnostic_profile = str((candidate_variant.get("runtime_repair") or {}).get("profile") or "").strip().casefold()
                diagnostic_summary = sanitized_network_execution_summary(result_variant)
                diagnostic_delta = sanitized_network_execution_delta(parent_result, result_variant)
                diagnostic_causal = (
                    strategy_causal_exercise_observed(
                        diagnostic_profile, diagnostic_summary, diagnostic_delta,
                        failure_class=(candidate_variant.get("brain_repair_plan") or {}).get("failureClass", ""),
                    ) if diagnostic_profile in STRATEGY_EXECUTION_PROOF else None
                )
                if accepted and is_selected:
                    updated_candidate = copy.deepcopy(candidate_variant)
                    repair_event = copy.deepcopy(updated_candidate.pop("runtime_repair", {}))
                    history = list(current_candidates[parent_key].get("repair_history") or [])
                    repair_event.update(
                        {
                            "accepted": True,
                            "result_status": selected_result.get("status"),
                            "result_score": selected_result.get("score"),
                            "reason": reason,
                            "durable_promotion_eligible": durable_promotable,
                            "identity_strict_reason": durable_proof,
                            "streams_returned_before": stream_count(parent_result),
                            "streams_returned_after": stream_count(selected_result),
                            "streams_playable_before": playable_stream_count(parent_result),
                            "streams_playable_after": playable_stream_count(selected_result),
                            "runtime_errors_before": runtime_error_count(parent_result),
                            "runtime_errors_after": runtime_error_count(selected_result),
                            "identity_contradictions_before": identity_contradiction_count(parent_result),
                            "identity_contradictions_after": identity_contradiction_count(selected_result),
                            "network_execution": sanitized_network_execution_summary(selected_result),
                            "network_execution_delta": sanitized_network_execution_delta(parent_result, selected_result),
                        }
                    )
                    history.append(repair_event)
                    updated_candidate["repair_history"] = history
                    if durable_promotable:
                        updated_candidate["provider_base_change_authorized"] = {
                            "reason": "strict_identity_validated_runtime_repair",
                            "parent_sha256": str(repair_event.get("parent_sha256") or ""),
                            "profile": str(repair_event.get("profile") or ""),
                        }
                        accepted_program = accepted_runtime_program(updated_candidate, selected_result)
                        if accepted_program:
                            updated_candidate["accepted_runtime_program"] = accepted_program
                    else:
                        # Retain the hypothesis and its health delta; do not
                        # attach executable authority without decoded identity.
                        updated_candidate.pop("provider_base_change_authorized", None)
                        updated_candidate.pop("accepted_runtime_program", None)
                    updated_candidate["key"] = parent_key
                    current_candidates[parent_key] = updated_candidate
                    current_results[parent_key] = result_with_parent_key(
                        selected_result,
                        parent_key,
                        updated_candidate.get("sha256"),
                    )
                    accepted_this_round += 1
                    accepted_total += 1
                    accepted_provider_id = str(updated_candidate.get("canonical_id") or updated_candidate.get("upstream_id") or "").casefold()
                    accepted_profile = str(repair_event.get("profile") or "")
                    # Provisional quick/playable improvement may remain an
                    # experiment but must not persist a runtime auto-apply
                    # profile. Only the exact identity-positive deep replay
                    # may modify provider-overrides.json for subsequent runs.
                    if accepted_provider_id and accepted_profile and durable_promotable:
                        accepted_profile_assignments.setdefault(accepted_provider_id, set()).add(accepted_profile)
                    elif accepted_provider_id and accepted_profile:
                        print(
                            "FIELD_PROVIDER_BRAIN_PROVISIONAL_PROFILE "
                            f"provider={accepted_provider_id} persisted=false "
                            "reason=no_positive_content_identity_proof",
                            flush=True,
                        )
                    round_audit["accepted"].append(
                        {
                            "parent_key": parent_key,
                            "profile": repair_event.get("profile"),
                            "brain_plan": copy.deepcopy(candidate_variant.get("brain_repair_plan") or {}),
                            "durable_promotion_eligible": durable_promotable,
                            "identity_strict_reason": durable_proof,
                            "accepted_program": copy.deepcopy(updated_candidate.get("accepted_runtime_program") or {}),
                            "sha256": updated_candidate.get("sha256"),
                            "status_before": parent_result.get("status"),
                            "status_after": selected_result.get("status"),
                            "score_before": parent_result.get("score"),
                            "score_after": selected_result.get("score"),
                            "reason": reason,
                            "streams_returned_before": stream_count(parent_result),
                            "streams_returned_after": stream_count(selected_result),
                            "streams_playable_before": playable_stream_count(parent_result),
                            "streams_playable_after": playable_stream_count(selected_result),
                            "quickPositiveFixtureCoordinates": positive_fixture_coordinates(selected_result),
                            "runtime_errors_before": runtime_error_count(parent_result),
                            "runtime_errors_after": runtime_error_count(selected_result),
                            "identity_contradictions_before": identity_contradiction_count(parent_result),
                            "identity_contradictions_after": identity_contradiction_count(selected_result),
                        }
                    )
                elif exploration_ok and is_selected:
                    updated_candidate = copy.deepcopy(candidate_variant)
                    exploration_event = copy.deepcopy(updated_candidate.pop("runtime_repair", {}))
                    # Save the exact generation inputs at the executed
                    # child's selection, before round N+1 mutates its plan.
                    exploration_event.update(
                        freeze_exploration_generation_context(
                            updated_candidate, exploration_event,
                        )
                    )
                    exploration_history = list(current_candidates[parent_key].get("brain_exploration_history") or [])
                    exploration_event.update(
                        {
                            "accepted": False,
                            "explorationOnly": True,
                            "result_status": selected_result.get("status"),
                            "result_score": selected_result.get("score"),
                            "reason": exploration_reason,
                            "streams_returned_before": stream_count(parent_result),
                            "streams_returned_after": stream_count(selected_result),
                            "streams_playable_before": playable_stream_count(parent_result),
                            "streams_playable_after": playable_stream_count(selected_result),
                            "runtime_errors_before": runtime_error_count(parent_result),
                            "runtime_errors_after": runtime_error_count(selected_result),
                            "identity_contradictions_before": identity_contradiction_count(parent_result),
                            "identity_contradictions_after": identity_contradiction_count(selected_result),
                            "network_execution": sanitized_network_execution_summary(selected_result),
                            "network_execution_delta": sanitized_network_execution_delta(parent_result, selected_result),
                        }
                    )
                    exploration_history.append(exploration_event)
                    updated_candidate["brain_exploration_history"] = exploration_history
                    updated_candidate["brain_exploration_parent"] = {
                        "round": round_number,
                        "reason": exploration_reason,
                        "productionAccepted": False,
                    }
                    updated_candidate.pop("provider_base_change_authorized", None)
                    updated_candidate["key"] = parent_key
                    current_candidates[parent_key] = updated_candidate
                    current_results[parent_key] = result_with_parent_key(
                        selected_result,
                        parent_key,
                        updated_candidate.get("sha256"),
                    )
                    exploration_this_round += 1
                    exploration_total += 1
                    round_audit["exploration_progress"].append(
                        {
                            "parent_key": parent_key,
                            "profile": exploration_event.get("profile"),
                            "brain_plan": copy.deepcopy(candidate_variant.get("brain_repair_plan") or {}),
                            "sha256": updated_candidate.get("sha256"),
                            "status_before": parent_result.get("status"),
                            "status_after": selected_result.get("status"),
                            "score_before": parent_result.get("score"),
                            "score_after": selected_result.get("score"),
                            "reason": exploration_reason,
                            "streams_returned_before": stream_count(parent_result),
                            "streams_returned_after": stream_count(selected_result),
                            "streams_playable_before": playable_stream_count(parent_result),
                            "streams_playable_after": playable_stream_count(selected_result),
                            "runtime_errors_before": runtime_error_count(parent_result),
                            "runtime_errors_after": runtime_error_count(selected_result),
                            "identity_contradictions_before": identity_contradiction_count(parent_result),
                            "identity_contradictions_after": identity_contradiction_count(selected_result),
                            "network_execution": diagnostic_summary,
                            "network_execution_delta": diagnostic_delta,
                            "causal_exercise_observed": diagnostic_causal,
                        }
                    )
                else:
                    rejection_reason = reason if is_selected else "inferior_to_selected_variant"
                    round_audit["rejected"].append(
                        {
                            "parent_key": parent_key,
                            "repair_key": candidate_variant.get("key"),
                            # The exact executed child and its parent must survive
                            # sanitization, selection and later negative-memory audit.
                            "parent_sha256": str((candidate_variant.get("runtime_repair") or {}).get("parent_sha256") or ""),
                            "repair_sha256": str(candidate_variant.get("sha256") or ""),
                            "profile": (candidate_variant.get("runtime_repair") or {}).get("profile"),
                            "brain_plan": copy.deepcopy(candidate_variant.get("brain_repair_plan") or {}),
                            "status": result_variant.get("status"),
                            "score": result_variant.get("score"),
                            "reason": rejection_reason,
                            "exploration_reason": exploration_reason if is_selected else "",
                            "streams_returned": stream_count(result_variant),
                            "streams_returned_before": stream_count(parent_result),
                            "streams_returned_after": stream_count(result_variant),
                            "streams_playable": playable_stream_count(result_variant),
                            "streams_playable_before": playable_stream_count(parent_result),
                            "streams_playable_after": playable_stream_count(result_variant),
                            "runtime_errors": runtime_error_count(result_variant),
                            "runtime_errors_before": runtime_error_count(parent_result),
                            "runtime_errors_after": runtime_error_count(result_variant),
                            "identity_contradictions_before": identity_contradiction_count(parent_result),
                            "identity_contradictions_after": identity_contradiction_count(result_variant),
                            "malformed_requests": malformed_request_count(result_variant),
                            "error_summary": result_error_summary(result_variant),
                            "fixture_status_counts": (result_variant.get("evidence") or {}).get("fixture_status_counts") or {},
                            "network_execution": diagnostic_summary,
                            "network_execution_delta": diagnostic_delta,
                            "causal_exercise_observed": diagnostic_causal,
                        }
                    )
                    if (
                        is_selected
                        and exploration_chain_enabled
                        and isinstance(current_candidates[parent_key].get("brain_exploration_parent"), dict)
                    ):
                        plan_snapshot = candidate_variant.get("brain_repair_plan")
                        plan_snapshot = plan_snapshot if isinstance(plan_snapshot, dict) else {}
                        profile_name = str((candidate_variant.get("runtime_repair") or {}).get("profile") or "")
                        transient = {
                            "providerId": str(
                                current_candidates[parent_key].get("canonical_id")
                                or current_candidates[parent_key].get("upstream_id")
                                or ""
                            ).casefold(),
                            "failureClass": str(plan_snapshot.get("failureClass") or ""),
                            "signature": str(plan_snapshot.get("signature") or ""),
                            "profile": profile_name,
                            "positiveProgramFingerprint": str(plan_snapshot.get("positiveProgramFingerprint") or "").casefold(),
                            "strategyImplementationFingerprint": str(plan_snapshot.get("strategyImplementationFingerprint") or "").casefold(),
                            "llmAdvisorExperimentFingerprint": str(plan_snapshot.get("llmAdvisorExperimentFingerprint") or "").casefold(),
                            "experimentVariant": max(0, int(plan_snapshot.get("experimentVariant") or 0)),
                            "experimentGeneration": max(1, int(plan_snapshot.get("experimentGeneration") or 1)),
                            "failures": 1,
                            "consecutiveFailures": 1,
                            "successes": 0,
                            "executionObserved": True,
                            "reason": rejection_reason,
                        }
                        existing = list(current_candidates[parent_key].get("brain_exploration_rejections") or [])
                        identity = (
                            transient["failureClass"],
                            transient["signature"],
                            transient["profile"],
                            transient["experimentVariant"],
                            transient["experimentGeneration"],
                        )
                        if profile_name and not any(
                            (
                                str(row.get("failureClass") or ""),
                                str(row.get("signature") or ""),
                                str(row.get("profile") or ""),
                                max(0, int(row.get("experimentVariant") or 0)),
                                max(1, int(row.get("experimentGeneration") or 1)),
                            ) == identity
                            for row in existing
                            if isinstance(row, dict)
                        ):
                            existing.append(transient)
                            current_candidates[parent_key]["brain_exploration_rejections"] = existing[-12:]
                        retryable_exploration_rejections += 1
                    (stage / candidate_variant["local_path"]).unlink(missing_ok=True)

                if is_selected:
                    print(
                        "FIELD_PROVIDER_BRAIN_DEEP_DECISION "
                        f"parent={parent_key} "
                        f"profile={str((candidate_variant.get('runtime_repair') or {}).get('profile') or 'none')} "
                        f"production_ok={str(bool(accepted)).lower()} "
                        f"production_reason={reason} "
                        f"exploration_ok={str(bool(exploration_ok)).lower()} "
                        f"exploration_reason={exploration_reason} "
                        f"streams_before={stream_count(parent_result)} "
                        f"streams_after={stream_count(selected_result)} "
                        f"playable_before={playable_stream_count(parent_result)} "
                        f"playable_after={playable_stream_count(selected_result)} "
                        f"malformed_before={malformed_request_count(parent_result)} "
                        f"malformed_after={malformed_request_count(selected_result)} "
                        f"identity_before={identity_contradiction_count(parent_result)} "
                        f"identity_after={identity_contradiction_count(selected_result)}",
                        flush=True,
                    )

        if (
            accepted_this_round == 0
            and exploration_this_round == 0
            and retryable_exploration_rejections == 0
        ):
            break

    final_candidates = [current_candidates[key] for key in candidate_order]
    registry["candidates"] = final_candidates
    registry["candidate_count"] = len(final_candidates)
    registry["canonical_provider_count"] = len(
        {item.get("canonical_id") for item in final_candidates}
    )
    registry["runtime_repair"] = {
        "enabled": True,
        "provider_specific_rules": False,
        "rounds_executed": len(audit["rounds"]),
        "accepted_repairs": accepted_total,
        "exploration_progress_count": exploration_total,
        "exploration_chain_enabled": exploration_chain_enabled,
        "exploration_is_non_publishable": True,
        "requires_playable_stream_proof": True,
        "duplicate_retests_blocked": True,
    }
    write_json(registry_path, registry)

    final_results = [current_results[key] for key in candidate_order]
    final_report = copy.deepcopy(baseline)
    final_report["schema_version"] = max(64, int(final_report.get("schema_version") or 0))
    final_report["generated_at"] = datetime.now(timezone.utc).isoformat()
    final_report["duration_seconds"] = round(time.monotonic() - started)
    final_report["candidate_count"] = len(final_results)
    final_report["counts"] = health_counts(final_results)
    final_report["results"] = final_results
    final_report["runtime_repair"] = registry["runtime_repair"]
    write_json(output / "health-results.json", final_report)

    persisted_profiles: list[dict[str, Any]] = []
    if health_check_path == HEALTH_CHECK.resolve() and accepted_profile_assignments:
        persisted_profiles = persist_runtime_profiles(config, accepted_profile_assignments)
        if persisted_profiles:
            write_json(ROOT / "provider-overrides.json", config)

    audit["completed_at"] = datetime.now(timezone.utc).isoformat()
    audit["accepted_repairs"] = accepted_total
    audit["persisted_runtime_profiles"] = persisted_profiles
    audit["final_counts"] = final_report["counts"]
    write_json(output / "repair-report.json", audit)

    # The per-round registries are implementation details and must not be used by
    # promotion. Keeping only their reports makes the final artifact unambiguous.
    for path in stage.glob("repair-round-*-candidates.json"):
        path.unlink(missing_ok=True)

    print(
        f"Deep repair loop complete: {accepted_total} validated repair(s) accepted, "
        f"{exploration_total} sandbox exploration progression(s) across {len(audit['rounds'])} round(s)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
