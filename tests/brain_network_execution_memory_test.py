#!/usr/bin/env python3
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / "scripts"
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import brain_repair_runtime as runtime
import deep_repair_loop as deep
import run_brain_learning_queue as queue
from brain_causal_followup import effective_causal_failure_class, _bounded_int, _stage_rank_delta
from brain_network_memory import sanitize_network_execution_delta, sanitize_network_execution_summary

# Persisted Brain memory must not convert malformed network counters into
# apparently executed requests or causal rank advancement.
for malformed in (True, False, 2.5, -0.5, "1_2", "1.5", "", float("inf"), float("nan"),
                  1e308, 1 << 53, str(1 << 53), {}, []):
    invalid_summary = sanitize_network_execution_summary({
        "providerRequestCount": malformed,
        "successfulProviderRequestCount": malformed,
        "statusBuckets": {"2xx": malformed},
        "successfulPlayerResponseCount": malformed,
    })
    invalid_delta = sanitize_network_execution_delta({
        "providerRequestDelta": malformed,
        "successfulProviderRequestDelta": malformed,
        "statusBucketDelta": {"2xx": malformed},
        "stageRankDelta": malformed,
        "successfulPlayerResponseDelta": malformed,
    })
    assert invalid_summary["providerRequestCount"] == 0, malformed
    assert invalid_summary["successfulProviderRequestCount"] == 0, malformed
    assert invalid_summary["successfulPlayerResponseCount"] == 0, malformed
    assert invalid_summary["statusBuckets"]["2xx"] == 0, malformed
    assert invalid_delta["providerRequestDelta"] == 0, malformed
    assert invalid_delta["successfulProviderRequestDelta"] == 0, malformed
    assert invalid_delta["statusBucketDelta"]["2xx"] == 0, malformed
    assert invalid_delta["stageRankDelta"] is None, malformed
    assert invalid_delta["successfulPlayerResponseDelta"] == 0, malformed
valid_summary = sanitize_network_execution_summary({
    "providerRequestCount": "5", "successfulProviderRequestCount": 3.0,
})
valid_delta = sanitize_network_execution_delta({
    "providerRequestDelta": "-2", "stageRankDelta": 2.0,
})
assert valid_summary["providerRequestCount"] == 5
assert valid_summary["successfulProviderRequestCount"] == 3
assert valid_delta["providerRequestDelta"] == -2
assert valid_delta["stageRankDelta"] == 2
assert sanitize_network_execution_delta({})["stageRankDelta"] == 0
assert sanitize_network_execution_delta({"stageRankDelta": None})["stageRankDelta"] is None

worker_source = (ROOT / "scripts/provider_worker.cjs").read_text(encoding="utf-8")
health_source = (ROOT / "scripts/health_check.mjs").read_text(encoding="utf-8")
assert "__nuvioBrainCausalEvent" in worker_source
# Causal counters need source-stack attribution in the actual worker;
# source-owned transport telemetry is never promoted from a synthetic label.
for event, owner in (
    ("source_owned_named_reader_page_identity_verified", "sourceOwnedNamedReaderRecovery"),
    ("source_owned_named_reader_page_identity_unverified", "sourceOwnedNamedReaderRecovery"),
    ("source_owned_named_reader_unowned_links_ignored", "namedReaderEvidenceUrls"),
    ("source_owned_named_reader_route_budget_exhausted", "resolve"),
    ("source_owned_named_reader_manifest_segment_verified", "verifyNamedReaderTerminal"),
    ("source_owned_named_reader_manifest_segment_unverified", "verifyNamedReaderTerminal"),
):
    assert f"['{event}', '{owner}']" in worker_source, (event, owner)
assert "brain_causal_events: safeBrainCausalEvents(worker.brain_causal_events)" in health_source

raw_result = {
    "tests": [{
        "network_observations": [
            {
                "url": "https://secret.example/player?token=do-not-keep",
                "host": "secret.example",
                "request_headers": {"authorization": "Bearer secret"},
                "response_body": "private",
                "stage": "episode",
                "method": "POST",
                "status": 200,
                "infrastructure": False,
                "response_structure": {"kind": "json", "keys": ["secret"]},
            },
            {
                "url": "https://secret.example/media",
                "stage": "media",
                "method": "GET",
                "status": 403,
                "infrastructure": False,
                "response_structure": {"kind": "html"},
            },
            {
                "url": "https://api.themoviedb.org/3/tv/1?api_key=secret",
                "stage": "search",
                "method": "GET",
                "status": 200,
                "infrastructure": True,
                "response_structure": {"kind": "json"},
            },
        ],
    }],
}
summary = deep.sanitized_network_execution_summary(raw_result)
assert summary["providerRequestCount"] == 2, summary
assert summary["successfulProviderRequestCount"] == 1, summary
assert summary["statusBuckets"] == {
    "2xx": 1, "3xx": 0, "4xx": 1, "5xx": 0, "network": 0,
}, summary
assert summary["methods"] == ["GET", "POST"], summary
assert summary["stages"] == ["episode", "media"], summary
assert summary["deepestStage"] == "media", summary
assert summary["responseKinds"] == ["html", "json"], summary
assert summary["successfulPlayerResponseCount"] == 0, summary
assert summary["playerResponseKinds"] == [], summary
assert summary["proofAuthority"] is False
assert summary["publicationAuthority"] is False
for forbidden in ("secret.example", "do-not-keep", "authorization", "private", "api.themoviedb.org"):
    assert forbidden not in repr(summary), (forbidden, summary)


html_player_result = {
    "tests": [{"network_observations": [{
        "stage": "player", "method": "GET", "status": 200, "infrastructure": False,
        "response_structure": {
            "kind": "html",
            "script_resources": [
                {"kind": "root_relative_url", "role": "chunk",
                 "location": "src_attribute", "origin": "same_origin"},
                {"kind": "absolute_url", "role": "app_entry",
                 "location": "src_attribute", "origin": "cross_origin"},
                {"kind": "PRIVATE", "role": "PRIVATE",
                 "location": "PRIVATE", "origin": "PRIVATE"},
            ],
            "inline_fields": [
                {"name": "epoch", "type": "number"},
                {"name": "partB", "type": "string"},
            ],
        },
    }]}],
}
html_player_summary = deep.sanitized_network_execution_summary(html_player_result)
assert html_player_summary["playerScriptResourceCount"] == 2, html_player_summary
assert html_player_summary["playerScriptResourceKinds"] == ["absolute_url", "root_relative_url"], html_player_summary
assert html_player_summary["playerScriptResourceRoles"] == ["app_entry", "chunk"], html_player_summary
assert html_player_summary["playerScriptResourceLocations"] == ["src_attribute"], html_player_summary
assert html_player_summary["playerScriptResourceOrigins"] == ["cross_origin", "same_origin"], html_player_summary
assert html_player_summary["playerInlineFieldCount"] == 2, html_player_summary
html_player_delta = deep.sanitized_network_execution_delta({"tests": []}, html_player_result)
assert html_player_delta["playerScriptResourceDelta"] == 2, html_player_delta
assert html_player_delta["playerInlineFieldDelta"] == 2, html_player_delta
assert html_player_delta["newPlayerScriptResourceOrigins"] == ["cross_origin", "same_origin"], html_player_delta

# The worker exposes provider function names only as bounded callsite names.
# Deep must collapse those names into fixed causal-role counters before memory:
# no raw stack, arbitrary function name, address, body or credential survives.
role_result = {
    "tests": [{"network_observations": [
        {
            "stage": "player", "method": "POST", "status": 200, "infrastructure": False,
            "provider_function_names": ["executeBootstrap", "playerResponseContinuation", "secretArbitraryHelper"],
            "response_structure": {"kind": "html"},
        },
        {
            "stage": "player", "method": "POST", "status": 403, "infrastructure": False,
            "provider_function_names": ["executeBootstrap", "playerResponseContinuation"],
            "response_structure": {"kind": "html"},
        },
        {
            "stage": "player", "method": "GET", "status": 200, "infrastructure": False,
            "provider_function_names": ["externalPlayerScriptBootstrap"],
            "response_structure": {"kind": "javascript"},
        },
        {
            "stage": "player", "method": "GET", "status": 404, "infrastructure": False,
            "provider_function_names": ["unrelatedResolver"],
            "response_structure": {"kind": "text"},
        },
    ]}],
}
role_summary = deep.sanitized_network_execution_summary(role_result)
assert role_summary["playerContinuationRequestCount"] == 2, role_summary
assert role_summary["playerContinuationStatusBuckets"] == {
    "2xx": 1, "3xx": 0, "4xx": 1, "5xx": 0, "network": 0,
}, role_summary
assert role_summary["playerContinuationResponseKinds"] == ["html"], role_summary
assert role_summary["externalScriptBootstrapRequestCount"] == 1, role_summary
assert role_summary["externalScriptBootstrapStatusBuckets"] == {
    "2xx": 1, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0,
}, role_summary
assert role_summary["externalScriptBootstrapResponseKinds"] == ["javascript"], role_summary
for forbidden in ("secretArbitraryHelper", "playerResponseContinuation", "executeBootstrap", "unrelatedResolver"):
    assert forbidden not in repr(role_summary), (forbidden, role_summary)

role_delta = deep.sanitized_network_execution_delta({"tests": []}, role_result)
assert role_delta["playerContinuationRequestDelta"] == 2, role_delta
assert role_delta["playerContinuationStatusBucketDelta"]["4xx"] == 1, role_delta
assert role_delta["newPlayerContinuationResponseKinds"] == ["html"], role_delta
assert role_delta["externalScriptBootstrapRequestDelta"] == 1, role_delta
assert role_delta["externalScriptBootstrapStatusBucketDelta"]["2xx"] == 1, role_delta
assert role_delta["newExternalScriptBootstrapResponseKinds"] == ["javascript"], role_delta

trace_result = {
    "tests": [{
        "network_observations": [],
        "brain_causal_events": {
            "external_script_candidates_found": 3,
            "external_script_fetch_attempted": 2,
            "external_script_response_4xx": 1,
            "external_script_length_rejected": 4,
            "external_script_code_accepted": 1,
            "external_script_request_executed": 1,
            "continuation_invoked": 1,
            "continuation_doc_seen": 8,
            "continuation_row_extracted": 6,
            "continuation_row_origin_rejected": 1,
            "continuation_row_duplicate_fingerprint": 2,
            "continuation_row_duplicate_url": 3,
            "continuation_row_executed": 4,
            "continuation_external_script_seen": 11,
            "continuation_external_fetch_accepted": 12,
            "continuation_external_length_rejected": 13,
            "continuation_external_type_rejected": 14,
            "continuation_external_html_rejected": 15,
            "continuation_external_code_accepted": 16,
            "continuation_external_row_extracted": 17,
            "continuation_external_row_origin_rejected": 18,
            "continuation_external_row_executed": 19,
            "continuation_external_doc_produced": 20,
            "continuation_external_row_response_2xx": 53,
            "continuation_external_row_response_3xx": 54,
            "continuation_external_row_response_4xx": 55,
            "continuation_external_row_response_401": 62,
            "continuation_external_row_response_403": 63,
            "continuation_external_row_response_404": 64,
            "continuation_external_row_response_405": 65,
            "continuation_external_row_response_409": 66,
            "continuation_external_row_response_422": 67,
            "continuation_external_row_response_429": 68,
            "continuation_external_row_response_4xx_other": 69,
            "continuation_external_row_method_get": 70,
            "continuation_external_row_method_post": 71,
            "continuation_external_row_body_none": 72,
            "continuation_external_row_body_json": 73,
            "continuation_external_row_body_form": 74,
            "continuation_external_row_body_raw": 75,
            "continuation_external_row_body_other": 76,
            "continuation_external_row_cookie_present": 77,
            "continuation_external_row_cookie_absent": 78,
            "continuation_external_row_404_path_player_root_bare": 79,
            "continuation_external_row_404_path_player_root_single_numeric": 80,
            "continuation_external_row_404_path_player_root_single_idlike": 81,
            "continuation_external_row_404_path_player_root_single_slug": 82,
            "continuation_external_row_404_path_player_root_multi": 83,
            "continuation_external_row_404_path_player_nested": 84,
            "continuation_external_row_404_path_other": 85,
            "continuation_external_row_404_query_present": 86,
            "continuation_external_row_404_query_absent": 87,
            "continuation_external_row_response_5xx": 56,
            "continuation_external_row_response_other": 57,
            "continuation_external_row_network_error": 58,
            "continuation_external_row_redirect_same_origin": 59,
            "continuation_external_row_redirect_cross_origin": 60,
            "continuation_external_row_redirect_invalid": 61,
            "continuation_external_call_seen": 21,
            "continuation_external_fetch_call_seen": 22,
            "continuation_external_member_call_seen": 23,
            "continuation_external_ajax_call_seen": 24,
            "continuation_external_xhr_call_seen": 25,
            "continuation_external_static_url_rejected": 26,
            "continuation_external_body_rejected": 27,
            "continuation_external_intent_rejected": 28,
            "continuation_external_intent_sensitive_rejected": 50,
            "continuation_external_intent_player_path_rejected": 51,
            "continuation_external_intent_other_rejected": 52,
            "continuation_external_static_candidate_accepted": 29,
            "continuation_external_direct_literal_member_resolved": 53,
            "continuation_external_url_value_unresolved": 30,
            "continuation_external_url_address_rejected": 31,
            "continuation_external_url_origin_rejected": 32,
            "continuation_external_url_shape_identifier": 33,
            "continuation_external_url_shape_member": 34,
            "continuation_external_url_shape_template": 35,
            "continuation_external_url_shape_concat": 36,
            "continuation_external_url_shape_call": 37,
            "continuation_external_url_shape_conditional": 38,
            "continuation_external_url_shape_other": 39,
            "continuation_external_url_identifier_collected_unresolved": 40,
            "continuation_external_url_identifier_declaration_uncollected": 41,
            "continuation_external_url_identifier_no_declaration": 42,
            "continuation_external_url_identifier_rhs_identifier": 43,
            "continuation_external_url_identifier_rhs_member": 44,
            "continuation_external_url_identifier_rhs_template": 45,
            "continuation_external_url_identifier_rhs_concat": 46,
            "continuation_external_url_identifier_rhs_call": 47,
            "continuation_external_url_identifier_rhs_conditional": 48,
            "continuation_external_url_identifier_rhs_other": 49,
            "PRIVATE": 999,
        },
    }],
}
trace_summary = deep.sanitized_network_execution_summary(trace_result)
assert trace_summary["playerExternalScriptCandidatesFoundCount"] == 3, trace_summary
assert trace_summary["playerExternalScriptFetchAttemptedCount"] == 2, trace_summary
assert trace_summary["playerExternalScriptResponse4xxCount"] == 1, trace_summary
assert trace_summary["playerExternalScriptLengthRejectedCount"] == 4, trace_summary
assert trace_summary["playerExternalScriptCodeAcceptedCount"] == 1, trace_summary
assert trace_summary["playerExternalScriptRequestExecutedCount"] == 1, trace_summary
assert trace_summary["playerContinuationInvocationCount"] == 1, trace_summary
assert trace_summary["playerContinuationDocumentCount"] == 8, trace_summary
assert trace_summary["playerContinuationRowExtractedCount"] == 6, trace_summary
assert trace_summary["playerContinuationOriginRejectedCount"] == 1, trace_summary
assert trace_summary["playerContinuationFingerprintDuplicateCount"] == 2, trace_summary
assert trace_summary["playerContinuationUrlDuplicateCount"] == 3, trace_summary
assert trace_summary["playerContinuationRowExecutedCount"] == 4, trace_summary
assert trace_summary["playerContinuationExternalScriptCount"] == 11, trace_summary
assert trace_summary["playerContinuationExternalFetchAcceptedCount"] == 12, trace_summary
assert trace_summary["playerContinuationExternalLengthRejectedCount"] == 13, trace_summary
assert trace_summary["playerContinuationExternalTypeRejectedCount"] == 14, trace_summary
assert trace_summary["playerContinuationExternalHtmlRejectedCount"] == 15, trace_summary
assert trace_summary["playerContinuationExternalCodeAcceptedCount"] == 16, trace_summary
assert trace_summary["playerContinuationExternalRowExtractedCount"] == 17, trace_summary
assert trace_summary["playerContinuationExternalOriginRejectedCount"] == 18, trace_summary
assert trace_summary["playerContinuationExternalRowExecutedCount"] == 19, trace_summary
assert trace_summary["playerContinuationExternalDocumentProducedCount"] == 20, trace_summary
assert trace_summary["playerContinuationExternalRowResponse2xxCount"] == 53, trace_summary
assert trace_summary["playerContinuationExternalRowResponse3xxCount"] == 54, trace_summary
assert trace_summary["playerContinuationExternalRowResponse4xxCount"] == 55, trace_summary
assert trace_summary["playerContinuationExternalRowResponse401Count"] == 62, trace_summary
assert trace_summary["playerContinuationExternalRowResponse403Count"] == 63, trace_summary
assert trace_summary["playerContinuationExternalRowResponse404Count"] == 64, trace_summary
assert trace_summary["playerContinuationExternalRowResponse405Count"] == 65, trace_summary
assert trace_summary["playerContinuationExternalRowResponse409Count"] == 66, trace_summary
assert trace_summary["playerContinuationExternalRowResponse422Count"] == 67, trace_summary
assert trace_summary["playerContinuationExternalRowResponse429Count"] == 68, trace_summary
assert trace_summary["playerContinuationExternalRowResponse4xxOtherCount"] == 69, trace_summary
assert trace_summary["playerContinuationExternalRowMethodGetCount"] == 70, trace_summary
assert trace_summary["playerContinuationExternalRowMethodPostCount"] == 71, trace_summary
assert trace_summary["playerContinuationExternalRowBodyNoneCount"] == 72, trace_summary
assert trace_summary["playerContinuationExternalRowBodyJsonCount"] == 73, trace_summary
assert trace_summary["playerContinuationExternalRowBodyFormCount"] == 74, trace_summary
assert trace_summary["playerContinuationExternalRowBodyRawCount"] == 75, trace_summary
assert trace_summary["playerContinuationExternalRowBodyOtherCount"] == 76, trace_summary
assert trace_summary["playerContinuationExternalRowCookiePresentCount"] == 77, trace_summary
assert trace_summary["playerContinuationExternalRowCookieAbsentCount"] == 78, trace_summary
assert trace_summary["playerContinuationExternalRow404PathPlayerRootBareCount"] == 79, trace_summary
assert trace_summary["playerContinuationExternalRow404PathPlayerRootSingleNumericCount"] == 80, trace_summary
assert trace_summary["playerContinuationExternalRow404PathPlayerRootSingleIdlikeCount"] == 81, trace_summary
assert trace_summary["playerContinuationExternalRow404PathPlayerRootSingleSlugCount"] == 82, trace_summary
assert trace_summary["playerContinuationExternalRow404PathPlayerRootMultiCount"] == 83, trace_summary
assert trace_summary["playerContinuationExternalRow404PathPlayerNestedCount"] == 84, trace_summary
assert trace_summary["playerContinuationExternalRow404PathOtherCount"] == 85, trace_summary
assert trace_summary["playerContinuationExternalRow404QueryPresentCount"] == 86, trace_summary
assert trace_summary["playerContinuationExternalRow404QueryAbsentCount"] == 87, trace_summary
assert trace_summary["playerContinuationExternalRowResponse5xxCount"] == 56, trace_summary
assert trace_summary["playerContinuationExternalRowResponseOtherCount"] == 57, trace_summary
assert trace_summary["playerContinuationExternalRowNetworkErrorCount"] == 58, trace_summary
assert trace_summary["playerContinuationExternalRowRedirectSameOriginCount"] == 59, trace_summary
assert trace_summary["playerContinuationExternalRowRedirectCrossOriginCount"] == 60, trace_summary
assert trace_summary["playerContinuationExternalRowRedirectInvalidCount"] == 61, trace_summary
assert trace_summary["playerContinuationExternalCallCount"] == 21, trace_summary
assert trace_summary["playerContinuationExternalFetchCallCount"] == 22, trace_summary
assert trace_summary["playerContinuationExternalMemberCallCount"] == 23, trace_summary
assert trace_summary["playerContinuationExternalAjaxCallCount"] == 24, trace_summary
assert trace_summary["playerContinuationExternalXhrCallCount"] == 25, trace_summary
assert trace_summary["playerContinuationExternalStaticUrlRejectedCount"] == 26, trace_summary
assert trace_summary["playerContinuationExternalBodyRejectedCount"] == 27, trace_summary
assert trace_summary["playerContinuationExternalIntentRejectedCount"] == 28, trace_summary
assert trace_summary["playerContinuationExternalIntentSensitiveRejectedCount"] == 50, trace_summary
assert trace_summary["playerContinuationExternalIntentPlayerPathRejectedCount"] == 51, trace_summary
assert trace_summary["playerContinuationExternalIntentOtherRejectedCount"] == 52, trace_summary
assert trace_summary["playerContinuationExternalStaticCandidateAcceptedCount"] == 29, trace_summary
assert trace_summary["playerContinuationExternalDirectLiteralMemberResolvedCount"] == 53, trace_summary
assert trace_summary["playerContinuationExternalUrlValueUnresolvedCount"] == 30, trace_summary
assert trace_summary["playerContinuationExternalUrlAddressRejectedCount"] == 31, trace_summary
assert trace_summary["playerContinuationExternalUrlOriginRejectedCount"] == 32, trace_summary
assert trace_summary["playerContinuationExternalUrlShapeIdentifierCount"] == 33, trace_summary
assert trace_summary["playerContinuationExternalUrlShapeMemberCount"] == 34, trace_summary
assert trace_summary["playerContinuationExternalUrlShapeTemplateCount"] == 35, trace_summary
assert trace_summary["playerContinuationExternalUrlShapeConcatCount"] == 36, trace_summary
assert trace_summary["playerContinuationExternalUrlShapeCallCount"] == 37, trace_summary
assert trace_summary["playerContinuationExternalUrlShapeConditionalCount"] == 38, trace_summary
assert trace_summary["playerContinuationExternalUrlShapeOtherCount"] == 39, trace_summary
assert trace_summary["playerContinuationExternalUrlIdentifierCollectedUnresolvedCount"] == 40, trace_summary
assert trace_summary["playerContinuationExternalUrlIdentifierDeclarationUncollectedCount"] == 41, trace_summary
assert trace_summary["playerContinuationExternalUrlIdentifierNoDeclarationCount"] == 42, trace_summary
assert trace_summary["playerContinuationExternalUrlIdentifierRhsIdentifierCount"] == 43, trace_summary
assert trace_summary["playerContinuationExternalUrlIdentifierRhsMemberCount"] == 44, trace_summary
assert trace_summary["playerContinuationExternalUrlIdentifierRhsTemplateCount"] == 45, trace_summary
assert trace_summary["playerContinuationExternalUrlIdentifierRhsConcatCount"] == 46, trace_summary
assert trace_summary["playerContinuationExternalUrlIdentifierRhsCallCount"] == 47, trace_summary
assert trace_summary["playerContinuationExternalUrlIdentifierRhsConditionalCount"] == 48, trace_summary
assert trace_summary["playerContinuationExternalUrlIdentifierRhsOtherCount"] == 49, trace_summary
assert "PRIVATE" not in repr(trace_summary), trace_summary
trace_delta = deep.sanitized_network_execution_delta({"tests": []}, trace_result)
assert trace_delta["playerExternalScriptCandidatesFoundDelta"] == 3, trace_delta
assert trace_delta["playerExternalScriptFetchAttemptedDelta"] == 2, trace_delta
assert trace_delta["playerExternalScriptResponse4xxDelta"] == 1, trace_delta
assert trace_delta["playerExternalScriptLengthRejectedDelta"] == 4, trace_delta
assert trace_delta["playerExternalScriptCodeAcceptedDelta"] == 1, trace_delta
assert trace_delta["playerExternalScriptRequestExecutedDelta"] == 1, trace_delta
assert trace_delta["playerContinuationInvocationDelta"] == 1, trace_delta
assert trace_delta["playerContinuationDocumentDelta"] == 8, trace_delta
assert trace_delta["playerContinuationRowExtractedDelta"] == 6, trace_delta
assert trace_delta["playerContinuationOriginRejectedDelta"] == 1, trace_delta
assert trace_delta["playerContinuationFingerprintDuplicateDelta"] == 2, trace_delta
assert trace_delta["playerContinuationUrlDuplicateDelta"] == 3, trace_delta
assert trace_delta["playerContinuationRowExecutedDelta"] == 4, trace_delta
assert trace_delta["playerContinuationExternalScriptDelta"] == 11, trace_delta
assert trace_delta["playerContinuationExternalFetchAcceptedDelta"] == 12, trace_delta
assert trace_delta["playerContinuationExternalLengthRejectedDelta"] == 13, trace_delta
assert trace_delta["playerContinuationExternalTypeRejectedDelta"] == 14, trace_delta
assert trace_delta["playerContinuationExternalHtmlRejectedDelta"] == 15, trace_delta
assert trace_delta["playerContinuationExternalCodeAcceptedDelta"] == 16, trace_delta
assert trace_delta["playerContinuationExternalRowExtractedDelta"] == 17, trace_delta
assert trace_delta["playerContinuationExternalOriginRejectedDelta"] == 18, trace_delta
assert trace_delta["playerContinuationExternalRowExecutedDelta"] == 19, trace_delta
assert trace_delta["playerContinuationExternalDocumentProducedDelta"] == 20, trace_delta
assert trace_delta["playerContinuationExternalRowResponse2xxDelta"] == 53, trace_delta
assert trace_delta["playerContinuationExternalRowResponse3xxDelta"] == 54, trace_delta
assert trace_delta["playerContinuationExternalRowResponse4xxDelta"] == 55, trace_delta
assert trace_delta["playerContinuationExternalRowResponse401Delta"] == 62, trace_delta
assert trace_delta["playerContinuationExternalRowResponse403Delta"] == 63, trace_delta
assert trace_delta["playerContinuationExternalRowResponse404Delta"] == 64, trace_delta
assert trace_delta["playerContinuationExternalRowResponse405Delta"] == 65, trace_delta
assert trace_delta["playerContinuationExternalRowResponse409Delta"] == 66, trace_delta
assert trace_delta["playerContinuationExternalRowResponse422Delta"] == 67, trace_delta
assert trace_delta["playerContinuationExternalRowResponse429Delta"] == 68, trace_delta
assert trace_delta["playerContinuationExternalRowResponse4xxOtherDelta"] == 69, trace_delta
assert trace_delta["playerContinuationExternalRowMethodGetDelta"] == 70, trace_delta
assert trace_delta["playerContinuationExternalRowMethodPostDelta"] == 71, trace_delta
assert trace_delta["playerContinuationExternalRowBodyNoneDelta"] == 72, trace_delta
assert trace_delta["playerContinuationExternalRowBodyJsonDelta"] == 73, trace_delta
assert trace_delta["playerContinuationExternalRowBodyFormDelta"] == 74, trace_delta
assert trace_delta["playerContinuationExternalRowBodyRawDelta"] == 75, trace_delta
assert trace_delta["playerContinuationExternalRowBodyOtherDelta"] == 76, trace_delta
assert trace_delta["playerContinuationExternalRowCookiePresentDelta"] == 77, trace_delta
assert trace_delta["playerContinuationExternalRowCookieAbsentDelta"] == 78, trace_delta
assert trace_delta["playerContinuationExternalRow404PathPlayerRootBareDelta"] == 79, trace_delta
assert trace_delta["playerContinuationExternalRow404PathPlayerRootSingleNumericDelta"] == 80, trace_delta
assert trace_delta["playerContinuationExternalRow404PathPlayerRootSingleIdlikeDelta"] == 81, trace_delta
assert trace_delta["playerContinuationExternalRow404PathPlayerRootSingleSlugDelta"] == 82, trace_delta
assert trace_delta["playerContinuationExternalRow404PathPlayerRootMultiDelta"] == 83, trace_delta
assert trace_delta["playerContinuationExternalRow404PathPlayerNestedDelta"] == 84, trace_delta
assert trace_delta["playerContinuationExternalRow404PathOtherDelta"] == 85, trace_delta
assert trace_delta["playerContinuationExternalRow404QueryPresentDelta"] == 86, trace_delta
assert trace_delta["playerContinuationExternalRow404QueryAbsentDelta"] == 87, trace_delta
assert trace_delta["playerContinuationExternalRowResponse5xxDelta"] == 56, trace_delta
assert trace_delta["playerContinuationExternalRowResponseOtherDelta"] == 57, trace_delta
assert trace_delta["playerContinuationExternalRowNetworkErrorDelta"] == 58, trace_delta
assert trace_delta["playerContinuationExternalRowRedirectSameOriginDelta"] == 59, trace_delta
assert trace_delta["playerContinuationExternalRowRedirectCrossOriginDelta"] == 60, trace_delta
assert trace_delta["playerContinuationExternalRowRedirectInvalidDelta"] == 61, trace_delta
assert trace_delta["playerContinuationExternalCallDelta"] == 21, trace_delta
assert trace_delta["playerContinuationExternalFetchCallDelta"] == 22, trace_delta
assert trace_delta["playerContinuationExternalMemberCallDelta"] == 23, trace_delta
assert trace_delta["playerContinuationExternalAjaxCallDelta"] == 24, trace_delta
assert trace_delta["playerContinuationExternalXhrCallDelta"] == 25, trace_delta
assert trace_delta["playerContinuationExternalStaticUrlRejectedDelta"] == 26, trace_delta
assert trace_delta["playerContinuationExternalBodyRejectedDelta"] == 27, trace_delta
assert trace_delta["playerContinuationExternalIntentRejectedDelta"] == 28, trace_delta
assert trace_delta["playerContinuationExternalIntentSensitiveRejectedDelta"] == 50, trace_delta
assert trace_delta["playerContinuationExternalIntentPlayerPathRejectedDelta"] == 51, trace_delta
assert trace_delta["playerContinuationExternalIntentOtherRejectedDelta"] == 52, trace_delta
assert trace_delta["playerContinuationExternalStaticCandidateAcceptedDelta"] == 29, trace_delta
assert trace_delta["playerContinuationExternalDirectLiteralMemberResolvedDelta"] == 53, trace_delta
assert trace_delta["playerContinuationExternalUrlValueUnresolvedDelta"] == 30, trace_delta
assert trace_delta["playerContinuationExternalUrlAddressRejectedDelta"] == 31, trace_delta
assert trace_delta["playerContinuationExternalUrlOriginRejectedDelta"] == 32, trace_delta
assert trace_delta["playerContinuationExternalUrlShapeIdentifierDelta"] == 33, trace_delta
assert trace_delta["playerContinuationExternalUrlShapeMemberDelta"] == 34, trace_delta
assert trace_delta["playerContinuationExternalUrlShapeTemplateDelta"] == 35, trace_delta
assert trace_delta["playerContinuationExternalUrlShapeConcatDelta"] == 36, trace_delta
assert trace_delta["playerContinuationExternalUrlShapeCallDelta"] == 37, trace_delta
assert trace_delta["playerContinuationExternalUrlShapeConditionalDelta"] == 38, trace_delta
assert trace_delta["playerContinuationExternalUrlShapeOtherDelta"] == 39, trace_delta
assert trace_delta["playerContinuationExternalUrlIdentifierCollectedUnresolvedDelta"] == 40, trace_delta
assert trace_delta["playerContinuationExternalUrlIdentifierDeclarationUncollectedDelta"] == 41, trace_delta
assert trace_delta["playerContinuationExternalUrlIdentifierNoDeclarationDelta"] == 42, trace_delta
assert trace_delta["playerContinuationExternalUrlIdentifierRhsIdentifierDelta"] == 43, trace_delta
assert trace_delta["playerContinuationExternalUrlIdentifierRhsMemberDelta"] == 44, trace_delta
assert trace_delta["playerContinuationExternalUrlIdentifierRhsTemplateDelta"] == 45, trace_delta
assert trace_delta["playerContinuationExternalUrlIdentifierRhsConcatDelta"] == 46, trace_delta
assert trace_delta["playerContinuationExternalUrlIdentifierRhsCallDelta"] == 47, trace_delta
assert trace_delta["playerContinuationExternalUrlIdentifierRhsConditionalDelta"] == 48, trace_delta
assert trace_delta["playerContinuationExternalUrlIdentifierRhsOtherDelta"] == 49, trace_delta
trace_safe = sanitize_network_execution_summary({
    **trace_summary,
    "playerContinuationRowExtractedCount": 999999,
    "playerContinuationExternalFetchAcceptedCount": 999999,
    "playerContinuationExternalStaticUrlRejectedCount": 999999,
    "playerContinuationExternalUrlShapeMemberCount": 999999,
    "playerContinuationExternalUrlIdentifierCollectedUnresolvedCount": 999999,
    "PRIVATE": 999,
})
assert trace_safe["playerContinuationRowExtractedCount"] == 256, trace_safe
assert trace_safe["playerContinuationExternalFetchAcceptedCount"] == 256, trace_safe
assert trace_safe["playerContinuationExternalStaticUrlRejectedCount"] == 256, trace_safe
assert trace_safe["playerContinuationExternalUrlShapeMemberCount"] == 256, trace_safe
assert trace_safe["playerContinuationExternalUrlIdentifierCollectedUnresolvedCount"] == 256, trace_safe
assert "PRIVATE" not in repr(trace_safe), trace_safe
trace_delta_safe = sanitize_network_execution_delta({
    **trace_delta,
    "playerContinuationRowExecutedDelta": -999999,
    "playerContinuationExternalDocumentProducedDelta": -999999,
    "playerContinuationExternalIntentRejectedDelta": -999999,
    "playerContinuationExternalUrlValueUnresolvedDelta": -999999,
    "playerContinuationExternalUrlIdentifierRhsMemberDelta": -999999,
    "PRIVATE": 999,
})
assert trace_delta_safe["playerContinuationRowExecutedDelta"] == -256, trace_delta_safe
assert trace_delta_safe["playerContinuationExternalDocumentProducedDelta"] == -256, trace_delta_safe
assert trace_delta_safe["playerContinuationExternalIntentRejectedDelta"] == -256, trace_delta_safe
assert trace_delta_safe["playerContinuationExternalUrlValueUnresolvedDelta"] == -256, trace_delta_safe
assert trace_delta_safe["playerContinuationExternalUrlIdentifierRhsMemberDelta"] == -256, trace_delta_safe
assert "PRIVATE" not in repr(trace_delta_safe), trace_delta_safe

role_poisoned = {
    **role_summary,
    "playerContinuationRequestCount": 999999,
    "playerContinuationStatusBuckets": {"2xx": 999999, "4xx": 1, "secret": 99},
    "playerContinuationResponseKinds": ["html", "private_blob"],
    "externalScriptBootstrapRequestCount": 999999,
    "externalScriptBootstrapStatusBuckets": {"2xx": 1, "4xx": 999999, "secret": 99},
    "externalScriptBootstrapResponseKinds": ["javascript", "private_blob"],
    "provider_function_names": ["secretArbitraryHelper"],
}
role_safe = sanitize_network_execution_summary(role_poisoned)
assert role_safe["playerContinuationRequestCount"] == 256, role_safe
assert role_safe["playerContinuationStatusBuckets"]["2xx"] == 256, role_safe
assert role_safe["playerContinuationResponseKinds"] == ["html"], role_safe
assert role_safe["externalScriptBootstrapRequestCount"] == 256, role_safe
assert role_safe["externalScriptBootstrapStatusBuckets"]["4xx"] == 256, role_safe
assert role_safe["externalScriptBootstrapResponseKinds"] == ["javascript"], role_safe
assert "secret" not in repr(role_safe) and "private_blob" not in repr(role_safe), role_safe

role_delta_safe = sanitize_network_execution_delta({
    **role_delta,
    "playerContinuationRequestDelta": 999999,
    "playerContinuationStatusBucketDelta": {"2xx": 999999, "4xx": -999999, "secret": 99},
    "newPlayerContinuationResponseKinds": ["html", "private_blob"],
    "externalScriptBootstrapRequestDelta": -999999,
    "externalScriptBootstrapStatusBucketDelta": {"2xx": -999999, "4xx": 999999, "secret": 99},
    "newExternalScriptBootstrapResponseKinds": ["javascript", "private_blob"],
})
assert role_delta_safe["playerContinuationRequestDelta"] == 256, role_delta_safe
assert role_delta_safe["playerContinuationStatusBucketDelta"]["4xx"] == -256, role_delta_safe
assert role_delta_safe["newPlayerContinuationResponseKinds"] == ["html"], role_delta_safe
assert role_delta_safe["externalScriptBootstrapRequestDelta"] == -256, role_delta_safe
assert role_delta_safe["externalScriptBootstrapStatusBucketDelta"]["4xx"] == 256, role_delta_safe
assert role_delta_safe["newExternalScriptBootstrapResponseKinds"] == ["javascript"], role_delta_safe

assert runtime.strategy_causal_exercise_observed(
    "player_response_continuation_v1", role_summary, role_delta,
) is True
internal_row_summary = {
    **role_summary,
    "playerContinuationRequestCount": 0,
    "playerContinuationExternalRowExecutedCount": 8,
}
assert runtime.strategy_causal_exercise_observed(
    "player_response_continuation_v1", internal_row_summary, role_delta,
) is True
assert runtime.strategy_successor_handoff_authorized(
    "player_response_continuation_v1", internal_row_summary, role_delta,
) is False
assert runtime.strategy_successor_handoff_authorized(
    "player_response_continuation_v1", role_summary, role_delta,
) is True
assert runtime.strategy_causal_exercise_observed(
    "player_response_continuation_v1",
    {**role_summary, "playerContinuationRequestCount": 0, "playerContinuationExternalRowExecutedCount": 0},
    role_delta,
) is False
assert runtime.strategy_causal_exercise_observed(
    "external_player_script_request_bootstrap_v1", role_summary, role_delta,
) is True

field_result = {
    "tests": [{"network_observations": [{
        "stage": "player", "method": "GET", "status": 200, "infrastructure": False,
        "response_structure": {"kind": "json", "fields": [
            {"path": "results", "type": "array"},
            {"path": "results[].servers", "type": "array"},
            {"path": "results[].servers[].embed", "type": "string"},
            {"path": "results[].poster", "type": "string"},
            {"path": "bad url", "type": "string"},
            {"path": "token", "type": "string"},
            {"path": "authorization", "type": "string"},
        ]},
    }]}],
}
field_summary = deep.sanitized_network_execution_summary(field_result)
assert field_summary["successfulPlayerResponseCount"] == 1, field_summary
assert field_summary["playerResponseKinds"] == ["json"], field_summary
assert field_summary["playerResponseFields"] == [
    "results:array", "results[].poster:string",
    "results[].servers:array", "results[].servers[].embed:string",
], field_summary
field_delta = deep.sanitized_network_execution_delta({"tests":[]}, field_result)
assert field_delta["successfulPlayerResponseDelta"] == 1, field_delta
assert field_delta["newPlayerResponseKinds"] == ["json"], field_delta
assert field_delta["newPlayerResponseFields"] == field_summary["playerResponseFields"], field_delta
assert "bad url" not in repr(field_summary) and "secret" not in repr(field_summary)

parent_result = {
    "tests": [{
        "network_observations": [{
            "stage": "episode",
            "method": "GET",
            "status": 403,
            "infrastructure": False,
            "response_structure": {"kind": "html"},
        }],
    }],
}
expected_delta = deep.sanitized_network_execution_delta(parent_result, raw_result)
assert expected_delta["providerRequestDelta"] == 1, expected_delta
assert expected_delta["successfulProviderRequestDelta"] == 1, expected_delta
assert expected_delta["networkFailureDelta"] == 0, expected_delta
assert expected_delta["statusBucketDelta"] == {
    "2xx": 1, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0,
}, expected_delta
assert expected_delta["newMethods"] == ["POST"], expected_delta
assert expected_delta["newStages"] == ["media"], expected_delta
assert expected_delta["newResponseKinds"] == ["json"], expected_delta
assert expected_delta["parentDeepestStage"] == "episode", expected_delta
assert expected_delta["candidateDeepestStage"] == "media", expected_delta
assert expected_delta["stageAdvanced"] is True, expected_delta

profile = "document_request_contract_mining_v2"
fingerprint = "a" * 64
plan = {
    "failureClass": "media_extraction_gap",
    "signature": "sig-player-bootstrap",
    "allowedProfiles": [profile],
    "experimentVariant": 4,
    "experimentGeneration": 5,
    "strategyImplementationFingerprint": fingerprint,
    "capabilityStrategy": "mixed_embed_resolver",
    "observedPipelineStage": "episode",
}
poisoned = {
    **summary,
    "url": "https://must-not-survive.example/signed",
    "headers": {"cookie": "secret"},
    "body": "secret body",
    "methods": [*summary["methods"], "DELETE"],
    "stages": [*summary["stages"], "credential_theft"],
    "responseKinds": [*summary["responseKinds"], "private_blob"],
    "playerResponseFields": [
        "results[].servers[].embed:string",
        "https://must-not-survive.example/private:string",
        "results[].token:secret",
    ],
    "playerScriptResourceCount": 999999,
    "playerInlineFieldCount": 999999,
    "playerScriptResourceKinds": ["root_relative_url", "PRIVATE"],
    "playerScriptResourceRoles": ["chunk", "PRIVATE"],
    "playerScriptResourceLocations": ["src_attribute", "PRIVATE"],
    "playerScriptResourceOrigins": ["same_origin", "PRIVATE"],
}
poisoned_delta = {
    **expected_delta,
    "url": "https://must-not-survive.example/delta",
    "headers": {"authorization": "secret"},
    "body": "secret delta body",
    "newMethods": [*expected_delta["newMethods"], "DELETE"],
    "newStages": [*expected_delta["newStages"], "credential_theft"],
    "newResponseKinds": [*expected_delta["newResponseKinds"], "private_blob"],
    "newPlayerResponseFields": [
        "results[].servers[].embed:string",
        "https://must-not-survive.example/private:string",
    ],
    "playerScriptResourceDelta": 999999,
    "playerInlineFieldDelta": 999999,
    "newPlayerScriptResourceKinds": ["root_relative_url", "PRIVATE"],
    "newPlayerScriptResourceRoles": ["chunk", "PRIVATE"],
    "newPlayerScriptResourceLocations": ["src_attribute", "PRIVATE"],
    "newPlayerScriptResourceOrigins": ["same_origin", "PRIVATE"],
}
repair = {
    "attemptedProfiles": [profile],
    "report": {
        "rounds": [{
            "attempts": [{
                "profile": profile,
                "status": "generated",
                "brain_plan": plan,
            }],
            "accepted": [],
            "exploration_progress": [],
            "rejected": [{
                "profile": profile,
                "brain_plan": plan,
                "reason": "safety_gate:no_playable_proof",
                "network_execution": poisoned,
                "network_execution_delta": poisoned_delta,
            }],
        }],
    },
}
entries = queue.phase_experiment_entries(
    "anime-sama",
    plan,
    repair,
    {"status": "unresolved"},
)
assert len(entries) == 1, entries
row = entries[0]
assert row["profile"] == profile
assert row["strategyImplementationFingerprint"] == fingerprint
assert row["executionObserved"] is True
# Requests reached `media`, but no successful player document was observed:
# a document-mining implementation was executed, not causally exercised.
assert row["causalExerciseObserved"] is False, row
assert row["lastOutcome"] == "executed_inconclusive", row
assert row["lastReason"] == "causal_capability_not_exercised", row
assert row["failures"] == 0 and row["consecutiveFailures"] == 0, row
persisted = row["networkExecutionSummary"]
expected_persisted = {
    **summary,
    "playerResponseFields": ["results[].servers[].embed:string"],
    "playerScriptResourceCount": 256,
    "playerInlineFieldCount": 256,
    "playerScriptResourceKinds": ["root_relative_url"],
    "playerScriptResourceRoles": ["chunk"],
    "playerScriptResourceLocations": ["src_attribute"],
    "playerScriptResourceOrigins": ["same_origin"],
}
assert persisted == expected_persisted, (persisted, expected_persisted)
persisted_delta = row["networkExecutionDelta"]
expected_persisted_delta = {
    **expected_delta,
    "newPlayerResponseFields": ["results[].servers[].embed:string"],
    "playerScriptResourceDelta": 256,
    "playerInlineFieldDelta": 256,
    "newPlayerScriptResourceKinds": ["root_relative_url"],
    "newPlayerScriptResourceRoles": ["chunk"],
    "newPlayerScriptResourceLocations": ["src_attribute"],
    "newPlayerScriptResourceOrigins": ["same_origin"],
}
assert persisted_delta == expected_persisted_delta, (persisted_delta, expected_persisted_delta)
for forbidden in ("must-not-survive", "cookie", "secret body", "DELETE", "credential_theft", "private_blob"):
    assert forbidden not in repr(persisted), (forbidden, persisted)
    assert forbidden not in repr(persisted_delta), (forbidden, persisted_delta)

state = queue.merge_phase_learning_state({}, entries)
saved = state["experimentMemory"]["entries"][0]
assert saved["strategyImplementationFingerprint"] == fingerprint
assert saved["networkExecutionSummary"] == expected_persisted
assert saved["networkExecutionDelta"] == expected_persisted_delta
assert state["publicationAllowed"] is False
assert state["productionWritesAllowed"] is False

# One-shot diagnostic replay must enrich an old executed negative without
# pretending it is a new experiment or changing its historical counters.
# Archived pre-prerequisite memory used to mark these child bytes as a
# negative. Retain the old label only for testing one-shot diagnostic backfill;
# do not let the current Brain debit it as a new failed extraction.
historical_row = {
    **row,
    "lastOutcome": "rejected",
    "causalExerciseObserved": True,
    "attempts": 7,
    "failures": 3,
    "consecutiveFailures": 1,
    "lastSeenAt": "2026-11-27T20:00:00+00:00",
}
historical_row.pop("networkExecutionDelta", None)
historical = {
    "schemaVersion": 1,
    "publicationAllowed": False,
    "productionWritesAllowed": False,
    "experimentMemory": {
        "schemaVersion": 1,
        "entries": [historical_row],
    },
}
diagnostic_target = queue.missing_network_diagnostic_negative(
    historical,
    "anime-sama",
    profile,
)
assert diagnostic_target is not None
assert diagnostic_target["strategyImplementationFingerprint"] == fingerprint
assert queue.diagnostic_replay_profile(
    "document_request_contract_mining_v2",
    {
        "profile": "document_request_contract_mining_v2",
        "sourceProfile": "player_response_continuation_v1",
    },
    0,
) == "player_response_continuation_v1"
assert queue.diagnostic_replay_profile(
    "document_request_contract_mining_v2",
    {
        "profile": "document_request_contract_mining_v2",
        "sourceProfile": "player_response_continuation_v1",
    },
    1,
) == "document_request_contract_mining_v2"
assert queue.diagnostic_replay_profile(
    "document_request_contract_mining_v2",
    {"sourceProfile": "PRIVATE://not-a-profile"},
    0,
) == "document_request_contract_mining_v2"

# The exact FORCE frontier may refine the causal class without rewriting the
# older Repair negative. Replay the source implementation under that current
# class, otherwise an old search_gap row can make the diagnostic profile
# incompatible with the planner family it is meant to measure.
assert queue.diagnostic_replay_failure_class(
    {"failureClass": "search_gap"},
    {
        "sourceProfile": "player_response_continuation_v1",
        "failureClass": "media_extraction_gap",
    },
    "player_response_continuation_v1",
) == "media_extraction_gap"
assert queue.diagnostic_replay_failure_class(
    {"failureClass": "search_gap"},
    {
        "sourceProfile": "external_player_script_request_bootstrap_v1",
        "failureClass": "media_extraction_gap",
    },
    "player_response_continuation_v1",
) == "search_gap"
assert queue.diagnostic_replay_failure_class(
    {"failureClass": "search_gap"},
    None,
    "player_response_continuation_v1",
) == "search_gap"

exact_internal_row = {
    "providerId": "shuttletv",
    "profile": "player_response_continuation_v1",
    "parentArtifactSha256": "d" * 64,
    "lastObservedRunId": 9991,
    "executionObserved": True,
    "networkExecutionSummary": {
        **role_summary,
        "playerContinuationRequestCount": 0,
        "playerContinuationExternalRowExecutedCount": 8,
    },
    "networkExecutionDelta": role_delta,
}
exact_internal_force = {
    "sourceProfile": "player_response_continuation_v1",
    "parentArtifactSha256": "d" * 64,
    "sourceRepairRunId": "9991",
}
assert queue.exact_force_source_causal_exercise(
    {"experimentMemory": {"entries": [exact_internal_row]}},
    "shuttletv", exact_internal_force,
) is True
assert queue.exact_force_source_successor_authorized(
    {"experimentMemory": {"entries": [exact_internal_row]}},
    "shuttletv", exact_internal_force,
) is False


# Exact FORCE may seed precisely one sanitized Repair negative into phase
# Learning so its already-counted execution can receive telemetry backfill.
seed_state = {
    "publicationAllowed": False,
    "productionWritesAllowed": False,
    "experimentMemory": {"schemaVersion": 1, "entries": []},
}
seed_row = {
    "providerId": "shuttletv",
    "providerVersion": "*",
    "parentArtifactSha256": "a" * 64,
    "parentAuthority": "published-exact-current-bytes",
    "failureClass": "media_extraction_gap",
    "signature": "seed-signature",
    "profile": "player_response_continuation_v1",
    "strategyImplementationFingerprint": "b" * 64,
    "experimentVariant": 4,
    "experimentGeneration": 2,
    "capabilityStrategy": "mixed_embed_resolver",
    "observedPipelineStage": "player",
    "attempts": 1,
    "failures": 1,
    "consecutiveFailures": 1,
    "successes": 0,
    "progresses": 1,
    "lastOutcome": "exploration_progress_nonpublishable",
    "lastReason": "sandbox_diagnostic_progress:provider-frontier:player",
    "executionObserved": True,
    "lastObservedRunId": 46332186225,
    "lastObservedAt": "2026-11-30T01:04:00+00:00",
    "unsafeUrl": "https://private.example/token",
}
seed_force = {
    "sourceProfile": "player_response_continuation_v1",
    "parentArtifactSha256": "a" * 64,
    "sourceRepairRunId": "46332186225",
}
seeded_state, seeded = queue.seed_exact_force_repair_negative(
    seed_state, {"entries": [seed_row]}, "shuttletv", seed_force,
)
assert seeded is True, seeded_state
seeded_rows = seeded_state["experimentMemory"]["entries"]
assert len(seeded_rows) == 1, seeded_rows
assert seeded_rows[0]["profile"] == "player_response_continuation_v1", seeded_rows
assert seeded_rows[0]["lastObservedRunId"] == 46332186225, seeded_rows
assert seeded_rows[0]["memoryRole"] == "sanitized-learning-negative-prior", seeded_rows
assert "unsafeUrl" not in seeded_rows[0] and "private.example" not in repr(seeded_rows[0]), seeded_rows

seeded_again, changed_again = queue.seed_exact_force_repair_negative(
    seeded_state, {"entries": [seed_row]}, "shuttletv", seed_force,
)
assert changed_again is False and len(seeded_again["experimentMemory"]["entries"]) == 1

for bad_force in (
    {**seed_force, "sourceRepairRunId": "46332186226"},
    {**seed_force, "parentArtifactSha256": "c" * 64},
    {**seed_force, "sourceProfile": "document_request_contract_mining_v2"},
):
    bad_state, bad_seeded = queue.seed_exact_force_repair_negative(
        seed_state, {"entries": [seed_row]}, "shuttletv", bad_force,
    )
    assert bad_seeded is False and not bad_state["experimentMemory"]["entries"], bad_force

bad_outcome_state, bad_outcome_seeded = queue.seed_exact_force_repair_negative(
    seed_state,
    {"entries": [{**seed_row, "lastOutcome": "accepted"}]},
    "shuttletv",
    seed_force,
)
assert bad_outcome_seeded is False and not bad_outcome_state["experimentMemory"]["entries"]

# The diagnostic child report belongs to the source profile, not to the
# next-strategy recommendation carried by the FORCE handoff.
diagnostic_repair = {
    "report": {
        "rounds": [{
            "exploration_progress": [{
                "profile": "player_response_continuation_v1",
                "network_execution": role_summary,
                "network_execution_delta": role_delta,
            }],
        }],
    },
}
assert queue.repair_network_execution_summary(
    diagnostic_repair, "player_response_continuation_v1",
)["playerContinuationRequestCount"] == 2
assert queue.repair_network_execution_summary(
    diagnostic_repair, "document_request_contract_mining_v2",
) == {}
assert queue.repair_network_execution_delta(
    diagnostic_repair, "player_response_continuation_v1",
)["playerContinuationRequestDelta"] == 2
masked = queue.diagnostic_replay_memory(historical, diagnostic_target)
assert masked["experimentMemory"]["entries"] == []
assert historical["experimentMemory"]["entries"], "source memory must remain immutable"

diagnostic_plan = {
    **plan,
    "strategyImplementationFingerprint": fingerprint,
}
backfill = queue.diagnostic_network_backfill_entry(
    diagnostic_target,
    diagnostic_plan,
    summary,
    expected_delta,
)
assert backfill is not None
assert backfill["attempts"] == 7
assert backfill["failures"] == 3
assert backfill["consecutiveFailures"] == 1
assert backfill["lastOutcome"] == "rejected"
assert backfill["lastSeenAt"] == "2026-11-27T20:00:00+00:00"
assert backfill["networkExecutionSummary"] == summary
assert backfill["networkExecutionDelta"] == expected_delta
assert queue.diagnostic_network_backfill_entry(
    diagnostic_target,
    {**diagnostic_plan, "strategyImplementationFingerprint": "b" * 64},
    summary,
    expected_delta,
) is None

enriched = queue.apply_diagnostic_network_backfill(historical, backfill)
enriched_row = enriched["experimentMemory"]["entries"][0]
assert enriched_row["attempts"] == 7
assert enriched_row["failures"] == 3
assert enriched_row["consecutiveFailures"] == 1
assert enriched_row["lastOutcome"] == "rejected"
assert enriched_row["networkExecutionSummary"] == summary
assert enriched_row["networkExecutionDelta"] == expected_delta
assert queue.missing_network_diagnostic_negative(
    enriched,
    "anime-sama",
    profile,
) is None, "diagnostic replay must be one-shot once summary and delta telemetry exist"
# Media-stage errors without a successful player document did not exercise
# the document extractor. Backfill preserves the original historical counters;
# only the read-only planner projection may neutralize the stale negative.
assert backfill["causalExerciseObserved"] is False, backfill
assert enriched_row["causalExerciseObserved"] is False, enriched_row
assert enriched_row["lastOutcome"] == "rejected" and enriched_row["failures"] == 3
for missing_player_stage in ("player", "media"):
    stale = {
        **enriched_row,
        "networkExecutionSummary": {
            **summary, "deepestStage": missing_player_stage,
        },
    }
    projected = runtime.reproject_legacy_document_player_evidence(stale)
    assert projected is not stale
    assert projected["historicalCausalReprojection"] is True
    assert projected["lastOutcome"] == "executed_inconclusive"
    assert projected["causalExerciseObserved"] is False
    assert projected["failures"] == projected["consecutiveFailures"] == 0
    assert stale["lastOutcome"] == "rejected" and stale["failures"] == 3

# Conversely, a controlled successful HTTP player response *does* exercise
# the document miner; it does not certify playback or clear a negative result.
player_reached_result = {
    "tests": [{"network_observations": [
        *raw_result["tests"][0]["network_observations"],
        {"stage": "player", "method": "GET", "status": 200,
         "infrastructure": False, "response_structure": {"kind": "html"}},
    ]}],
}
player_reached_summary = deep.sanitized_network_execution_summary(player_reached_result)
player_reached_delta = deep.sanitized_network_execution_delta(parent_result, player_reached_result)
player_reached_backfill = queue.diagnostic_network_backfill_entry(
    diagnostic_target, diagnostic_plan, player_reached_summary, player_reached_delta,
)
assert player_reached_backfill is not None
assert player_reached_backfill["causalExerciseObserved"] is True
player_reached_row = {
    **enriched_row, "networkExecutionSummary": player_reached_summary,
    "networkExecutionDelta": player_reached_delta,
}
assert runtime.reproject_legacy_document_player_evidence(player_reached_row) is player_reached_row

# Legacy generic request telemetry is not sufficient to close a continuation
# replay. Current Deep always emits the role keys, even when their measured
# value is zero, so construct the legacy fixture by removing those keys rather
# than confusing "role measured = 0" with "role not measured".
legacy_summary = {
    key: value for key, value in summary.items()
    if not key.startswith(("playerContinuation", "externalScriptBootstrap"))
}
legacy_delta = {
    key: value for key, value in expected_delta.items()
    if not key.startswith((
        "playerContinuation", "newPlayerContinuation",
        "externalScriptBootstrap", "newExternalScriptBootstrap",
    ))
}
assert "playerContinuationRequestCount" not in legacy_summary
assert "playerContinuationRequestDelta" not in legacy_delta
continuation_target = {
    **historical_row,
    "providerId": "shuttletv-role-regression",
    "profile": "player_response_continuation_v1",
    "strategyImplementationFingerprint": "c" * 64,
    "parentArtifactSha256": "d" * 64,
    "failureClass": "media_extraction_gap",
    "causalExerciseObserved": False,
    "networkExecutionSummary": legacy_summary,
    "networkExecutionDelta": legacy_delta,
}
continuation_state = {
    "publicationAllowed": False,
    "productionWritesAllowed": False,
    "experimentMemory": {"schemaVersion": 1, "entries": [continuation_target]},
}
continuation_diagnostic = queue.missing_network_diagnostic_negative(
    continuation_state,
    "shuttletv-role-regression",
    "player_response_continuation_v1",
)
assert continuation_diagnostic is not None, continuation_state
assert queue.network_diagnostic_complete(
    continuation_target, "player_response_continuation_v1",
) is False

continuation_plan = {
    **plan,
    "strategyImplementationFingerprint": "c" * 64,
}
continuation_backfill = queue.diagnostic_network_backfill_entry(
    continuation_diagnostic,
    continuation_plan,
    role_summary,
    role_delta,
)
assert continuation_backfill is not None
assert continuation_backfill["causalExerciseObserved"] is True
continuation_enriched = queue.apply_diagnostic_network_backfill(
    continuation_state, continuation_backfill,
)
continuation_row = continuation_enriched["experimentMemory"]["entries"][0]
assert continuation_row["causalExerciseObserved"] is True
assert continuation_row["attempts"] == continuation_target["attempts"]
assert continuation_row["failures"] == continuation_target["failures"]
assert queue.network_diagnostic_complete(
    continuation_row, "player_response_continuation_v1",
) is True
assert queue.missing_network_diagnostic_negative(
    continuation_enriched,
    "shuttletv-role-regression",
    "player_response_continuation_v1",
) is None

# A diagnostic replay can also prove that the selected Bloc never exercised
# its own capability. Persist false explicitly so Architecture cannot mistake
# "executor ran" for "continuation ran".
zero_role_summary = {
    **role_summary,
    "playerContinuationRequestCount": 0,
    "playerContinuationStatusBuckets": {
        "2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0,
    },
    "playerContinuationResponseKinds": [],
}
zero_role_delta = {
    **role_delta,
    "playerContinuationRequestDelta": 0,
    "playerContinuationStatusBucketDelta": {
        "2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0,
    },
    "newPlayerContinuationResponseKinds": [],
}
zero_backfill = queue.diagnostic_network_backfill_entry(
    continuation_diagnostic,
    continuation_plan,
    zero_role_summary,
    zero_role_delta,
)
assert zero_backfill is not None
assert zero_backfill["causalExerciseObserved"] is False
zero_enriched = queue.apply_diagnostic_network_backfill(
    continuation_state, zero_backfill,
)
assert zero_enriched["experimentMemory"]["entries"][0]["causalExerciseObserved"] is False
assert queue.network_diagnostic_complete(
    zero_enriched["experimentMemory"]["entries"][0],
    "player_response_continuation_v1",
) is True

exact_role_force = {
    "sourceProfile": "player_response_continuation_v1",
    "profile": "document_request_contract_mining_v2",
    "failureClass": "media_extraction_gap",
    "sourceRepairRunId": "46332186225",
    "parentArtifactSha256": "d" * 64,
}
true_exact_row = continuation_enriched["experimentMemory"]["entries"][0]
true_exact_row["lastObservedRunId"] = 46332186225
false_exact_row = zero_enriched["experimentMemory"]["entries"][0]
false_exact_row["lastObservedRunId"] = 46332186225
assert queue.exact_force_source_causal_exercise(
    {"experimentMemory": {"entries": [true_exact_row]}},
    "shuttletv-role-regression",
    exact_role_force,
) is True
assert queue.exact_force_source_causal_exercise(
    {"experimentMemory": {"entries": [false_exact_row]}},
    "shuttletv-role-regression",
    exact_role_force,
) is False
unknown_exact_row = {
    **continuation_target,
    "lastObservedRunId": 46332186225,
}
unknown_exact_row.pop("networkExecutionSummary", None)
unknown_exact_row.pop("networkExecutionDelta", None)
assert queue.exact_force_source_causal_exercise(
    {"experimentMemory": {"entries": [unknown_exact_row]}},
    "shuttletv-role-regression",
    exact_role_force,
) is None
assert queue.exact_force_source_causal_exercise(
    {"experimentMemory": {"entries": [true_exact_row]}},
    "shuttletv-role-regression",
    {**exact_role_force, "sourceRepairRunId": "46332186226"},
) is None

# Executed network evidence must change the next causal action. A scripted
# request miner that emitted real requests, received some 2xx responses, but
# hit a 4xx-heavy HTML-only surface should try the existing session-bootstrap
# Bloc exactly once before inventing another request-contract generation.
session_summary = {
    "schemaVersion": 1,
    "providerRequestCount": 57,
    "successfulProviderRequestCount": 12,
    "networkFailureCount": 3,
    "statusBuckets": {"2xx": 12, "3xx": 0, "4xx": 42, "5xx": 0, "network": 3},
    "methods": ["GET", "POST"],
    "stages": ["content_lookup", "episode"],
    "deepestStage": "episode",
    "responseKinds": ["html"],
    "proofAuthority": False,
    "publicationAuthority": False,
    "rawAddressRetained": False,
    "headersRetained": False,
    "bodyRetained": False,
}
v2_negative = {
    **row,
    "providerId": "family-representative",
    "failureClass": "media_extraction_gap",
    "profile": queue.PLAYER_REQUEST_CONTRACT_PROFILE,
    "networkExecutionSummary": session_summary,
    "networkExecutionDelta": {
        "schemaVersion": 1,
        "providerRequestDelta": 24,
        "successfulProviderRequestDelta": 6,
        "networkFailureDelta": 1,
        "statusBucketDelta": {"2xx": 6, "3xx": 0, "4xx": 17, "5xx": 0, "network": 1},
        "newMethods": ["POST"],
        "newStages": ["episode"],
        "newResponseKinds": ["html"],
        "parentDeepestStage": "content_lookup",
        "candidateDeepestStage": "episode",
        "stageRankDelta": 1,
        "stageAdvanced": True,
        "proofAuthority": False,
        "publicationAuthority": False,
        "rawAddressRetained": False,
        "headersRetained": False,
        "bodyRetained": False,
    },
    "lastOutcome": "rejected",
    "executionObserved": True,
}
followup = queue.network_causal_followup(
    {"experimentMemory": {"schemaVersion": 1, "entries": [v2_negative]}},
    "family-representative",
)
assert followup is not None
assert followup["profile"] == queue.SESSION_BOOTSTRAP_FOLLOWUP_PROFILE
assert followup["failureClass"] == "media_extraction_gap"
assert followup["reason"] == "scripted_requests_reached_html_with_4xx_pressure_session_bootstrap_untried"
assert followup["providerRequestCount"] == "57"
assert followup["successfulProviderRequestCount"] == "12"
assert followup["fourXxCount"] == "42"
assert followup["providerRequestDelta"] == "24"
assert followup["successfulProviderRequestDelta"] == "6"
assert followup["fourXxDelta"] == "17"

# A separate family-level transition covers successful search mutations that
# causally reach a JSON/HTML player surface without terminal media. That evidence
# disproves search as the deepest missing capability and should route the next
# bounded attempt to response-shape inference.
player_progress = {
    **v2_negative,
    "providerId": "lookup-family-representative",
    "failureClass": "search_gap",
    "profile": "adaptive_runtime_recovery",
    "lastOutcome": "exploration_progress_nonpublishable",
    "lastReason": "sandbox_diagnostic_progress:provider-frontier:player,provider-requests",
    "causalExerciseObserved": True,
    "networkExecutionSummary": {
        "schemaVersion": 1,
        "providerRequestCount": 54,
        "successfulProviderRequestCount": 54,
        "networkFailureCount": 0,
        "statusBuckets": {"2xx": 54, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0},
        "methods": ["GET"],
        "stages": ["search", "content_lookup", "episode", "player"],
        "deepestStage": "player",
        "responseKinds": ["html", "json"],
        "successfulPlayerResponseCount": 12,
        "playerResponseKinds": ["json"],
        "proofAuthority": False,
        "publicationAuthority": False,
        "rawAddressRetained": False,
        "headersRetained": False,
        "bodyRetained": False,
    },
    "networkExecutionDelta": {
        "schemaVersion": 1,
        "providerRequestDelta": 30,
        "successfulProviderRequestDelta": 30,
        "networkFailureDelta": 0,
        "statusBucketDelta": {"2xx": 30, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0},
        "newMethods": [],
        "newStages": ["content_lookup", "episode", "player"],
        "newResponseKinds": ["json"],
        "successfulPlayerResponseDelta": 12,
        "newPlayerResponseKinds": ["json"],
        "parentDeepestStage": "search",
        "candidateDeepestStage": "player",
        "stageRankDelta": 3,
        "stageAdvanced": True,
        "proofAuthority": False,
        "publicationAuthority": False,
        "rawAddressRetained": False,
        "headersRetained": False,
        "bodyRetained": False,
    },
}
player_followup = queue.player_response_causal_followup(
    {"experimentMemory": {"schemaVersion": 1, "entries": [player_progress]}},
    "lookup-family-representative",
)
assert player_followup is not None
assert player_followup["profile"] == queue.PLAYER_RESPONSE_FOLLOWUP_PROFILE
assert player_followup["failureClass"] == "media_extraction_gap"
assert player_followup["sourceProfile"] == "adaptive_runtime_recovery"
assert player_followup["providerRequestCount"] == "54"
assert player_followup["successfulProviderRequestCount"] == "54"
assert player_followup["deepestStage"] == "player"

# Causal feedback from the 46677392411 ten-provider cohort: HTML player
# responses and same-origin external scripts were reached, but NO script
# bootstrap was attempted. Re-reading HTML with v2 does not exercise the
# missing dependency; select the installed external-script executor.
script_player_progress = {
    **player_progress,
    "providerId": "script-player-representative",
    "networkExecutionSummary": {
        **player_progress["networkExecutionSummary"],
        "providerRequestCount": 292,
        "successfulProviderRequestCount": 288,
        "networkFailureCount": 4,
        "statusBuckets": {"2xx": 288, "3xx": 0, "4xx": 0, "5xx": 0, "network": 4},
        "successfulPlayerResponseCount": 80,
        "playerResponseKinds": ["html"],
        "playerScriptResourceCount": 80,
        "playerScriptResourceOrigins": ["same_origin", "cross_origin"],
        "playerScriptResourceLocations": ["src_attribute"],
        "externalScriptBootstrapRequestCount": 0,
        "playerContinuationRequestCount": 0,
    },
    "networkExecutionDelta": {
        **player_progress["networkExecutionDelta"],
        "providerRequestDelta": 197,
        "successfulProviderRequestDelta": 193,
        "successfulPlayerResponseDelta": 80,
        "newPlayerResponseKinds": ["html"],
        "playerScriptResourceDelta": 80,
        "externalScriptBootstrapRequestDelta": 0,
    },
}
def script_causal_choice(value):
    return queue.player_response_causal_followup(
        {"experimentMemory": {"entries": [value]}},
        "script-player-representative",
    )
script_handoff = script_causal_choice(script_player_progress)
assert script_handoff is not None, script_handoff
assert script_handoff["profile"] == "external_player_script_request_bootstrap_v1", script_handoff
assert script_handoff["reason"] == "player_html_has_unfetched_same_origin_script_resources"
assert script_handoff["playerScriptResourceCount"] == 80
assert script_handoff["playerScriptResourceDelta"] == 80
assert script_handoff["externalScriptBootstrapRequestCount"] == 0
assert script_handoff["playerScriptResourceOrigins"] == ["cross_origin", "same_origin"]
assert script_handoff["proofAuthority"] is False
assert script_handoff["publicationAuthority"] is False
# The new preference requires an actual, safe, current-source script signal;
# cross-origin-only, no src attribute, already-exercised bootstrap, and
# unexecuted hypotheses all fall back to bounded document analysis or none.
for forbidden_summary in (
    {"playerScriptResourceOrigins": ["cross_origin"]},
    {"playerScriptResourceLocations": ["inline_text"]},
    {"externalScriptBootstrapRequestCount": 1},
    {"playerScriptResourceCount": 0},
):
    without = {**script_player_progress,
               "networkExecutionSummary": {
                   **script_player_progress["networkExecutionSummary"], **forbidden_summary}}
    follow = script_causal_choice(without)
    assert follow and follow["profile"] == "document_request_contract_mining_v2", follow
for forbidden_delta in (
    {"playerScriptResourceDelta": 0},
    {"externalScriptBootstrapRequestDelta": 1},
):
    without = {**script_player_progress,
               "networkExecutionDelta": {
                   **script_player_progress["networkExecutionDelta"], **forbidden_delta}}
    follow = script_causal_choice(without)
    assert follow and follow["profile"] == "document_request_contract_mining_v2", follow
assert script_causal_choice({**script_player_progress, "executionObserved": False}) is None
assert script_causal_choice({**script_player_progress, "causalExerciseObserved": False}) is None
assert script_causal_choice({**script_player_progress, "lastExecutionEvidence": {"identityContradictionsBefore": 0, "identityContradictionsAfter": 1}}) is None
# No raw addresses or cookies may survive the causal handoff.
unsafe_script = {**script_player_progress,
                 "networkExecutionSummary": {
                     **script_player_progress["networkExecutionSummary"],
                     "playerScriptResourceOrigins": ["same_origin", "PRIVATE", "https://secret.example"]}}
safe_script = script_causal_choice(unsafe_script)
assert safe_script and safe_script["playerScriptResourceOrigins"] == ["same_origin"]
assert "https://" not in str(safe_script)



# Architecture consumes the same causal frontier semantics as Learning. A raw
# search/chain label that actually advanced to a safe 2xx player surface is
# media-extraction debt even when additive legacy memory lacks player-specific
# response-kind fields.
architecture_player_progress = {
    **player_progress,
    "profile": "provider_origin_failover_v1",
    "lastOutcome": "rejected",
    "networkExecutionSummary": {
        k: v for k, v in player_progress["networkExecutionSummary"].items()
        if k not in {"successfulPlayerResponseCount", "playerResponseKinds"}
    },
    "networkExecutionDelta": {
        k: v for k, v in player_progress["networkExecutionDelta"].items()
        if k not in {"successfulPlayerResponseDelta", "newPlayerResponseKinds"}
    },
    "lastExecutionEvidence": {
        "identityContradictionsBefore": 0,
        "identityContradictionsAfter": 0,
    },
}
# Untrusted/nonfinite counters must never crash a whole Learning cohort,
# prove player progression, or invent a zero-rank stalled frontier.
for invalid in (float("inf"), float("-inf"), float("nan"), True, "invalid"):
    assert _bounded_int(invalid) == 0, invalid
    assert _stage_rank_delta(invalid) is None, invalid
    assert effective_causal_failure_class({
        **architecture_player_progress,
        "networkExecutionDelta": {
            **architecture_player_progress["networkExecutionDelta"],
            "stageRankDelta": invalid,
        },
    }) == "search_gap", invalid
assert _stage_rank_delta("1") == 1
assert _stage_rank_delta("-1") == -1
assert _stage_rank_delta(None) == 0
assert _stage_rank_delta("0") == 0
assert _stage_rank_delta(0.0) == 0
assert _stage_rank_delta(1.0) == 1
assert _stage_rank_delta(200) == 16
assert _stage_rank_delta(-200) == -16
# Previously, 'value or 0' silently converted falsey malformed values to
# zero and int(0.5) truncated a fractional delta into a false stalled-stage.
for invalid in ([], {}, "", 0.5, -0.5, "1.5", "1_0"):
    assert _stage_rank_delta(invalid) is None, invalid
    assert _bounded_int(invalid) == 0, invalid
assert _bounded_int("4") == 4
assert _bounded_int(1.0) == 1
assert _bounded_int(200000) == 100000
assert _bounded_int(-200000) == 0
assert effective_causal_failure_class(architecture_player_progress) == "media_extraction_gap"
# Malformed positive counters must never authenticate a network execution.
for invalid in (54.5, "5_4"):
    invalid_execution_count = {
        **architecture_player_progress,
        "networkExecutionSummary": {
            **architecture_player_progress["networkExecutionSummary"],
            "providerRequestCount": invalid,
        },
    }
    assert effective_causal_failure_class(invalid_execution_count) == "search_gap", invalid
assert effective_causal_failure_class({
    **architecture_player_progress,
    "networkExecutionDelta": {
        **architecture_player_progress["networkExecutionDelta"],
        "stageAdvanced": False,
        "stageRankDelta": 0,
        "parentDeepestStage": "player",
    },
}) == "search_gap"
assert effective_causal_failure_class({
    **architecture_player_progress,
    "lastExecutionEvidence": {
        "identityContradictionsBefore": 0,
        "identityContradictionsAfter": 1,
    },
}) == "search_gap"

# A chain-terminal hypothesis that advances from episode to a real 2xx player
# surface has crossed the old terminal boundary. Treat it as media-extraction
# debt in the same run instead of leaving the provider stranded in the old
# failure class. This is the sanitized PrimeWire-shaped regression: 54/54
# provider requests succeeded, 18 player responses succeeded, no media or
# identity contradiction was produced.
chain_player_progress = {
    **player_progress,
    "providerId": "chain-player-representative",
    "failureClass": "chain_terminal_gap",
    "profile": "player_protocol_family_replay_v1",
    "lastOutcome": "exploration_progress_nonpublishable",
    "lastReason": "sandbox_diagnostic_progress:provider-frontier:player,provider-requests",
    "networkExecutionSummary": {
        **player_progress["networkExecutionSummary"],
        "providerRequestCount": 54,
        "successfulProviderRequestCount": 54,
        "successfulPlayerResponseCount": 18,
        "playerResponseKinds": ["html"],
    },
    "networkExecutionDelta": {
        **player_progress["networkExecutionDelta"],
        "providerRequestDelta": 45,
        "successfulProviderRequestDelta": 45,
        "successfulPlayerResponseDelta": 18,
        "newStages": ["player", "search"],
        "newResponseKinds": ["json"],
        "newPlayerResponseKinds": ["html"],
        "parentDeepestStage": "episode",
        "candidateDeepestStage": "player",
        "stageRankDelta": 1,
        "stageAdvanced": True,
    },
}
chain_player_followup = queue.player_response_causal_followup(
    {"experimentMemory": {"schemaVersion": 1, "entries": [chain_player_progress]}},
    "chain-player-representative",
)
assert chain_player_followup is not None, chain_player_followup
assert chain_player_followup["profile"] == queue.PLAYER_REQUEST_CONTRACT_PROFILE, chain_player_followup
assert chain_player_followup["failureClass"] == "media_extraction_gap", chain_player_followup
assert chain_player_followup["sourceProfile"] == "player_protocol_family_replay_v1", chain_player_followup
assert chain_player_followup["providerRequestCount"] == "54", chain_player_followup
assert chain_player_followup["successfulProviderRequestCount"] == "54", chain_player_followup
assert chain_player_followup["successfulPlayerResponseCount"] == "18", chain_player_followup
assert chain_player_followup["deepestStage"] == "player", chain_player_followup
assert chain_player_followup["reason"] == "chain_candidate_reached_successful_player_response_without_terminal_media", chain_player_followup

# Merely relabelling a chain-terminal row is not enough: without a causal stage
# advance from a shallower parent, the same aggregate player surface must not
# manufacture a new follow-up.
chain_not_advanced = {
    **chain_player_progress,
    "networkExecutionDelta": {
        **chain_player_progress["networkExecutionDelta"],
        "parentDeepestStage": "player",
        "stageRankDelta": 0,
        "stageAdvanced": False,
    },
}
assert queue.player_response_causal_followup(
    {"experimentMemory": {"entries": [chain_not_advanced]}},
    "chain-player-representative",
) is None

# A player-shaped aggregate that the candidate did not causally advance to is
# not enough, nor is a response set that already contains terminal media.
not_advanced = {
    **player_progress,
    "networkExecutionDelta": {
        **player_progress["networkExecutionDelta"],
        "stageAdvanced": False,
        "stageRankDelta": 0,
        "parentDeepestStage": "player",
    },
}
assert queue.player_response_causal_followup(
    {"experimentMemory": {"entries": [not_advanced]}},
    "lookup-family-representative",
) is None

# Repeated successful requests at the already-reached player stage, with no new
# stage or response kind and an explicit request-amplification verdict, are a
# response-shape debt rather than a reason to add another request/session pass.
player_stall = {
    **player_progress,
    "providerId": "player-stall-representative",
    "failureClass": "media_extraction_gap",
    "profile": "provider_session_bootstrap_replay_v1",
    "lastOutcome": "rejected",
    "lastReason": "safety_gate:no_playable_proof",
    "lastExecutionEvidence": {
        "streamsReturnedBefore": 0,
        "streamsReturnedAfter": 0,
        "streamsPlayableBefore": 0,
        "streamsPlayableAfter": 0,
        "identityContradictionsBefore": 0,
        "identityContradictionsAfter": 0,
        "explorationReason": "exploration_request_amplification_without_frontier",
    },
    "networkExecutionSummary": {
        **player_progress["networkExecutionSummary"],
        "providerRequestCount": 57,
        "successfulProviderRequestCount": 48,
        "statusBuckets": {"2xx": 48, "3xx": 0, "4xx": 9, "5xx": 0, "network": 0},
        "responseKinds": ["html", "text"],
        "successfulPlayerResponseCount": 16,
        "playerResponseKinds": ["html"],
    },
    "networkExecutionDelta": {
        **player_progress["networkExecutionDelta"],
        "providerRequestDelta": 4,
        "successfulProviderRequestDelta": 4,
        "statusBucketDelta": {"2xx": 4, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0},
        "newStages": [],
        "newResponseKinds": [],
        "successfulPlayerResponseDelta": 4,
        "newPlayerResponseKinds": [],
        "parentDeepestStage": "player",
        "candidateDeepestStage": "player",
        "stageRankDelta": 0,
        "stageAdvanced": False,
    },
}
stall_followup = queue.player_response_causal_followup(
    {"experimentMemory": {"entries": [player_stall]}},
    "player-stall-representative",
)
assert stall_followup is not None
assert stall_followup["profile"] == queue.PLAYER_REQUEST_CONTRACT_PROFILE
assert stall_followup["failureClass"] == "media_extraction_gap"
assert stall_followup["reason"] == "player_requests_succeeded_without_stage_or_response_shape_progress"
assert stall_followup["sourceProfile"] == "provider_session_bootstrap_replay_v1"
assert stall_followup["providerRequestDelta"] == "4"
assert stall_followup["successfulProviderRequestDelta"] == "4"
assert stall_followup["successfulPlayerResponseDelta"] == "4"
assert stall_followup["playerResponseKinds"] == ["html"]

for invalid in ([], {}, "", 0.5, -0.5):
    invalid_stall = {
        **player_stall,
        "networkExecutionDelta": {
            **player_stall["networkExecutionDelta"],
            "stageRankDelta": invalid,
        },
    }
    assert queue.player_response_causal_followup(
        {"experimentMemory": {"entries": [invalid_stall]}},
        "player-stall-representative",
    ) is None, invalid
    # The important regression is after *persistence*, where rank invalidity
    # used to be lost as zero and could manufacture a stall successor.
    persisted_stall = {
        **invalid_stall,
        "networkExecutionDelta": sanitize_network_execution_delta(
            invalid_stall["networkExecutionDelta"]
        ),
    }
    assert persisted_stall["networkExecutionDelta"]["stageRankDelta"] is None
    assert queue.player_response_causal_followup(
        {"experimentMemory": {"entries": [persisted_stall]}},
        "player-stall-representative",
    ) is None, invalid

stall_with_new_shape = {
    **player_stall,
    "networkExecutionDelta": {
        **player_stall["networkExecutionDelta"],
        "newResponseKinds": ["json"],
    },
}
assert queue.player_response_causal_followup(
    {"experimentMemory": {"entries": [stall_with_new_shape]}},
    "player-stall-representative",
) is None

stall_without_causal_reason = {
    **player_stall,
    "lastExecutionEvidence": {
        **player_stall["lastExecutionEvidence"],
        "explorationReason": "",
    },
}
assert queue.player_response_causal_followup(
    {"experimentMemory": {"entries": [stall_without_causal_reason]}},
    "player-stall-representative",
) is None
global_json_but_html_player = {
    **player_progress,
    "networkExecutionSummary": {
        **player_progress["networkExecutionSummary"],
        "responseKinds": ["html", "json"],
        "playerResponseKinds": ["html"],
        "successfulPlayerResponseCount": 12,
    },
    "networkExecutionDelta": {
        **player_progress["networkExecutionDelta"],
        "newPlayerResponseKinds": ["html"],
        "successfulPlayerResponseDelta": 12,
    },
}
html_followup = queue.player_response_causal_followup(
    {"experimentMemory": {"entries": [global_json_but_html_player]}},
    "lookup-family-representative",
)
assert html_followup is not None
assert html_followup["profile"] == queue.PLAYER_REQUEST_CONTRACT_PROFILE, html_followup

already_media = {
    **player_progress,
    "networkExecutionSummary": {
        **player_progress["networkExecutionSummary"],
        "responseKinds": ["html", "json", "media"],
    },
}
assert queue.player_response_causal_followup(
    {"experimentMemory": {"entries": [already_media]}},
    "lookup-family-representative",
) is None

# Aggregate 4xx pressure that already belonged to the parent is not enough.
parent_owned_pressure = {
    **v2_negative,
    "networkExecutionDelta": {
        **v2_negative["networkExecutionDelta"],
        "providerRequestDelta": 0,
        "successfulProviderRequestDelta": 0,
        "statusBucketDelta": {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0},
        "newMethods": [],
        "newStages": [],
        "newResponseKinds": [],
        "stageRankDelta": 0,
        "stageAdvanced": False,
    },
}
assert queue.network_causal_followup(
    {"experimentMemory": {"entries": [parent_owned_pressure]}},
    "family-representative",
) is None

# A dead transport is not evidence for session bootstrap.
dead_transport = {
    **v2_negative,
    "networkExecutionSummary": {
        **session_summary,
        "successfulProviderRequestCount": 0,
        "networkFailureCount": 57,
        "statusBuckets": {"2xx": 0, "3xx": 0, "4xx": 0, "5xx": 0, "network": 57},
        "responseKinds": [],
    },
}
assert queue.network_causal_followup(
    {"experimentMemory": {"entries": [dead_transport]}},
    "family-representative",
) is None

# An older implementation of the follow-up profile cannot suppress a newly
# evolved implementation here. The planner owns exact implementation freshness
# through strategyImplementationFingerprint-aware negative memory.
session_negative = {
    **v2_negative,
    "profile": queue.SESSION_BOOTSTRAP_FOLLOWUP_PROFILE,
    "strategyImplementationFingerprint": "c" * 64,
    "networkExecutionSummary": {},
}
historical_followup = queue.network_causal_followup(
    {"experimentMemory": {"entries": [v2_negative, session_negative]}},
    "family-representative",
)
assert historical_followup is not None
assert historical_followup["profile"] == queue.SESSION_BOOTSTRAP_FOLLOWUP_PROFILE

# Executed 10-provider Learning archive: a player reached, 15/15 successful
# same-origin external script fetches, yet zero continuation requests. The
# Brain must select the existing continuation Bloc rather than re-mine docs.
# An unrelated later session experiment must not bury causal progress.
import copy
source_script_success = {
    "providerId": "script-success-representative",
    "profile": "external_player_script_request_bootstrap_v1",
    "parentArtifactSha256": "a" * 64,
    "failureClass": "media_extraction_gap",
    "lastOutcome": "rejected",
    "executionObserved": True,
    "causalExerciseObserved": True,
    "lastSeenAt": "2026-12-01T16:07:56+00:00",
    "lastExecutionEvidence": {
        "identityContradictionsBefore": 0,
        "identityContradictionsAfter": 0,
        "explorationReason": "exploration_request_amplification_without_frontier",
    },
    "networkExecutionSummary": {
        "deepestStage": "player",
        "providerRequestCount": 54,
        "successfulProviderRequestCount": 31,
        "networkFailureCount": 0,
        "successfulPlayerResponseCount": 9,
        "responseKinds": ["html", "text"],
        "playerResponseKinds": ["html", "text"],
        "playerScriptResourceCount": 18,
        "playerScriptResourceOrigins": ["cross_origin", "same_origin"],
        "playerScriptResourceLocations": ["src_attribute"],
        "externalScriptBootstrapRequestCount": 15,
        "externalScriptBootstrapResponseKinds": ["html", "text"],
        "externalScriptBootstrapStatusBuckets": {
            "2xx": 15, "3xx": 0, "4xx": 0, "5xx": 0, "network": 0,
        },
        "playerContinuationRequestCount": 0,
    },
    "networkExecutionDelta": {
        "providerRequestDelta": 45,
        "successfulProviderRequestDelta": 22,
        "successfulPlayerResponseDelta": 6,
        "externalScriptBootstrapRequestDelta": 15,
        "playerContinuationRequestDelta": 0,
        "parentDeepestStage": "player",
        "candidateDeepestStage": "player",
        "stageRankDelta": 0,
        "stageAdvanced": False,
        "newStages": ["search"],
        "newResponseKinds": ["text"],
    },
}
later_session = copy.deepcopy(source_script_success)
later_session["profile"] = "provider_session_bootstrap_replay_v1"
later_session["lastSeenAt"] = "2026-12-01T16:09:35+00:00"
later_session["networkExecutionSummary"]["externalScriptBootstrapRequestCount"] = 0
later_session["networkExecutionSummary"]["externalScriptBootstrapStatusBuckets"]["2xx"] = 0
later_session["networkExecutionDelta"]["externalScriptBootstrapRequestDelta"] = 0
def script_success_followup(*rows):
    return queue.player_response_causal_followup(
        {"experimentMemory": {"entries": list(rows)}},
        "script-success-representative",
    )
script_next = script_success_followup(source_script_success, later_session)
assert script_next and script_next["profile"] == "player_response_continuation_v1", script_next
# An earlier V2 4xx-heavy hypothesis and an executed player-script successor
# can coexist in negative memory. The later reached script frontier is the
# causal next capability, not another generic session/bootstrap replay.
legacy_v2_pressure = {
    **v2_negative,
    "providerId": "script-success-representative",
}
mixed_state = {"experimentMemory": {
    "entries": [legacy_v2_pressure, source_script_success, later_session],
}}
assert queue.network_causal_followup(mixed_state, "script-success-representative") is not None
assert queue.choose_causal_followup(
    mixed_state, "script-success-representative",
)["profile"] == "player_response_continuation_v1"
assert queue.choose_causal_followup(
    {"experimentMemory": {"entries": [legacy_v2_pressure]}},
    "script-success-representative",
)["profile"] == queue.SESSION_BOOTSTRAP_FOLLOWUP_PROFILE
assert queue.choose_causal_followup(
    {"experimentMemory": {"entries": [source_script_success]}},
    "script-success-representative",
)["profile"] == "player_response_continuation_v1"
# Source-byte freshness: the old unscoped selector preferred stale script
# evidence even when a different parent only had 4xx/session observations.
other_parent_v2 = {**legacy_v2_pressure, "parentArtifactSha256": "b" * 64}
cross_parent_state = {"experimentMemory": {
    "entries": [other_parent_v2, source_script_success, later_session],
}}
assert queue.choose_causal_followup(
    cross_parent_state, "script-success-representative",
    current_parent_sha256="a" * 64,
)["profile"] == "player_response_continuation_v1"
assert queue.choose_causal_followup(
    cross_parent_state, "script-success-representative",
    current_parent_sha256="b" * 64,
)["profile"] == queue.SESSION_BOOTSTRAP_FOLLOWUP_PROFILE
assert queue.choose_causal_followup(
    cross_parent_state, "script-success-representative",
    current_parent_sha256="c" * 64,
) is None
assert queue.choose_causal_followup(
    cross_parent_state, "script-success-representative",
    current_parent_sha256="invalid-sha",
) is None
assert queue.choose_causal_followup(
    {"experimentMemory": {"entries": [{**source_script_success, "parentArtifactSha256": None}]}},
    "script-success-representative", current_parent_sha256="a" * 64,
) is None
assert script_next["sourceProfile"] == "external_player_script_request_bootstrap_v1", script_next
assert script_next["reason"] == "external_player_script_http_2xx_without_executed_continuation"
assert script_next["externalScriptBootstrapResponseKinds"] == ["html", "text"]
# Runtime regression observed on source-pinned run 46699555844: the very
# causal metadata needed by Learning omitted fourXxCount, so its logger raised
# KeyError before Repair could execute. The lack of a 4xx field is legitimate
# for a script-successor Bloc. Keep missing distinct from zero.
script_log = queue.format_causal_followup_log("script-success-representative", script_next)
assert "profile=player_response_continuation_v1" in script_log, script_log
assert "source_profile=external_player_script_request_bootstrap_v1" in script_log, script_log
assert "four_xx=unobserved" in script_log and "four_xx_delta=unobserved" in script_log, script_log
assert "external_script_2xx=15" in script_log, script_log
assert "continuation_requests=0" in script_log, script_log
assert "proof_authority=false publication=false" in script_log, script_log
forbidden_log = queue.format_causal_followup_log(
    "script-success-representative",
    {**script_next, "providerUrl": "https://sensitive.example/path?token=private"},
)
assert "sensitive.example" not in forbidden_log and "token=private" not in forbidden_log
legacy_log = queue.format_causal_followup_log("script-success-representative", {
    **script_next, "fourXxCount": "4", "fourXxDelta": "3",
})
assert "four_xx=4" in legacy_log and "four_xx_delta=3" in legacy_log, legacy_log
# Logging is not proof authority: a non-integer, bool or object must not be
# silently coerced to an apparently executed request (int(True)==1, etc.).
for invalid in (True, 1.5, -0.5, "", "1_5", float("inf"), {}, []):
    malformed_log = queue.format_causal_followup_log(
        "script-success-representative",
        {**script_next, "providerRequestCount": invalid, "fourXxCount": invalid},
    )
    assert "requests=unobserved" in malformed_log, (invalid, malformed_log)
    assert "four_xx=unobserved" in malformed_log, (invalid, malformed_log)
assert "requests=2" in queue.format_causal_followup_log(
    "script-success-representative", {**script_next, "providerRequestCount": 2.0},
)

assert script_next["externalScriptBootstrapTwoXxCount"] == 15
assert script_next["externalScriptBootstrapRequestCount"] == 15
assert script_next["playerContinuationRequestCount"] == 0
assert script_next["proofAuthority"] is False and script_next["publicationAuthority"] is False
assert "https://" not in repr(script_next) and "cookie" not in repr(script_next).lower()

# A real executed continuation on the exact same parent consumes that
# opportunity; retries require fresh causal observations or a new parent.
executed_continuation = copy.deepcopy(later_session)
executed_continuation["profile"] = "player_response_continuation_v1"
consumed = script_success_followup(source_script_success, later_session, executed_continuation)
assert consumed is None or consumed["profile"] != "player_response_continuation_v1", consumed
for change in (
    lambda x: x["networkExecutionSummary"]["externalScriptBootstrapStatusBuckets"].update({"2xx": 0}),
    lambda x: x["networkExecutionSummary"].update({"externalScriptBootstrapResponseKinds": []}),
    lambda x: x["networkExecutionSummary"].update({"externalScriptBootstrapResponseKinds": ["media"]}),
    lambda x: x["networkExecutionDelta"].update({"externalScriptBootstrapRequestDelta": 0}),
    lambda x: x["networkExecutionSummary"].update({"playerContinuationRequestCount": 1}),
    lambda x: x["networkExecutionSummary"].update({"playerScriptResourceOrigins": ["cross_origin"]}),
    lambda x: x["networkExecutionSummary"].update({"responseKinds": ["html", "media"]}),
    lambda x: x["lastExecutionEvidence"].update({"identityContradictionsAfter": 1}),
    lambda x: x.update({"executionObserved": False}),
    lambda x: x.update({"parentArtifactSha256": ""}),
):
    invalid = copy.deepcopy(source_script_success)
    change(invalid)
    negative = script_success_followup(invalid)
    assert negative is None or negative["profile"] != "player_response_continuation_v1", negative
assert queue.player_response_causal_followup(
    {"experimentMemory": {"entries": [source_script_success]}}, "different-provider"
) is None

print("Brain sanitized network execution memory contract passed")

# Canonical Repair (not only the Learning queue) must distinguish executed JS
# from a causally exercised external-script bootstrap. Corsflix's exact second
# wave saw six successful player pages and 12 aggregate resource hints, yet 36
# selected reader HTML documents had zero usable script-src candidates/fetches.
noncausal_summary = {
    "providerRequestCount": 286,
    "successfulPlayerResponseCount": 6,
    "playerScriptResourceCount": 12,
    "externalScriptBootstrapRequestCount": 0,
    "playerObservedReaderHtmlSelectedCount": 36,
    "playerObservedReaderScriptCandidatesCount": 0,
    "playerExternalScriptFetchAttemptedCount": 0,
}
assert runtime.strategy_causal_exercise_observed(
    "external_player_script_request_bootstrap_v1",
    noncausal_summary, {"providerRequestDelta": 25},
) is False
for historical_outcome in ("rejected", "exploration_progress_nonpublishable"):
    inert = {
        "executionObserved": True,
        "causalExerciseObserved": False,
        "lastOutcome": historical_outcome,
        "failures": 0,
        "consecutiveFailures": 0,
    }
    assert runtime.repair_negative_memory_causal_qualified(inert) is False
    assert inert["lastOutcome"] == "executed_inconclusive", inert
    assert inert["lastReason"] == "causal_capability_not_exercised", inert
    assert inert["failures"] == inert["consecutiveFailures"] == 0, inert
# An earlier genuine failure is retained, not erased by an inconclusive
# subsequent attempt under the same exact experiment identity.
older_failure = {
    "executionObserved": True, "causalExerciseObserved": False,
    "lastOutcome": "rejected", "failures": 3, "consecutiveFailures": 2,
}
assert runtime.repair_negative_memory_causal_qualified(older_failure) is False
assert older_failure["failures"] == 3 and older_failure["consecutiveFailures"] == 0
assert runtime.strategy_causal_exercise_observed(
    "external_player_script_request_bootstrap_v1",
    {**noncausal_summary, "externalScriptBootstrapRequestCount": 1}, {},
) is True
causal = {"executionObserved": True, "causalExerciseObserved": True,
          "lastOutcome": "rejected", "failures": 1, "consecutiveFailures": 1}
assert runtime.repair_negative_memory_causal_qualified(causal) is True
assert causal["lastOutcome"] == "rejected" and causal["failures"] == 1
unknown = {"executionObserved": True, "causalExerciseObserved": None,
           "lastOutcome": "rejected", "failures": 1}
assert runtime.repair_negative_memory_causal_qualified(unknown) is True
# Both canonical negative-event paths must honor this exact causal gate;
# a passing pure helper alone does not demonstrate pipeline integration.
brain_source = (ROOT / "scripts" / "brain_repair_runtime.py").read_text(encoding="utf-8")
assert brain_source.count("if not repair_negative_memory_causal_qualified(mem):") == 2


# Generated typed hoster Lego counters must traverse worker -> Repair -> Learning.
# The origin/URL/body/cookies never enter this receipt.
worker_source = (ROOT / "scripts" / "provider_worker.cjs").read_text(encoding="utf-8")
assert "['typed_hoster_terminal_media_probed', 'resolve']" in worker_source
assert "['typed_hoster_reader_terminal_probed', 'observedReaderScriptReplay']" in worker_source
typed_replay = {"tests": [{"network_observations": [], "brain_causal_events": {
    "typed_hoster_terminal_media_probed": 2,
    "typed_hoster_reader_terminal_probed": 1,
    "untrusted_private_token": 999,
}}]}
typed_summary = deep.sanitized_network_execution_summary(typed_replay)
assert typed_summary["playerTypedHosterTerminalCount"] == 2, typed_summary
assert typed_summary["playerTypedHosterReaderTerminalCount"] == 1, typed_summary
typed_delta = deep.sanitized_network_execution_delta({"tests": []}, typed_replay)
assert typed_delta["playerTypedHosterTerminalDelta"] == 2, typed_delta
assert typed_delta["playerTypedHosterReaderTerminalDelta"] == 1, typed_delta
stored_summary = sanitize_network_execution_summary(typed_summary)
stored_delta = sanitize_network_execution_delta(typed_delta)
assert stored_summary["playerTypedHosterTerminalCount"] == 2, stored_summary
assert stored_summary["playerTypedHosterReaderTerminalCount"] == 1, stored_summary
assert stored_delta["playerTypedHosterTerminalDelta"] == 2, stored_delta
assert stored_delta["playerTypedHosterReaderTerminalDelta"] == 1, stored_delta
for forbidden in ("untrusted_private_token", "https:", "cookie", "authorization"):
    assert forbidden not in repr(stored_summary), (forbidden, stored_summary)

# Malformed evidence must never create an event-count positive through int(bool).
for forged in (True, False, 1.25, float("inf"), {}, [], "1.2", "not-a-number"):
    bogus = {"tests":[{"brain_causal_events":{"typed_hoster_terminal_media_probed":forged}}]}
    counted = deep.sanitized_network_execution_summary(bogus)
    assert counted["playerTypedHosterTerminalCount"] == 0,(forged,counted)
    assert sanitize_network_execution_summary({"playerTypedHosterTerminalCount":forged})[
        "playerTypedHosterTerminalCount"] == 0, forged


# NAMED_READER_OPTIONAL_NETWORK_DELTA_V1
# Only a genuinely exercised, source-owned reader strategy may add the
# additional counters. Legacy providers must remain schema/byte-compatible.
no_named = deep.sanitized_network_execution_summary({"tests": []})
for field in ("sourceOwnedNamedReaderPageIdentityVerifiedCount",
              "sourceOwnedNamedReaderPageIdentityUnverifiedCount",
              "sourceOwnedNamedReaderCandidatesCount",
              "sourceOwnedNamedReaderAttemptCount",
              "sourceOwnedNamedReaderTerminalCount",
              "sourceOwnedNamedReaderUnownedLinksIgnoredCount",
              "sourceOwnedNamedReaderRouteBudgetExhaustedCount",
              "sourceOwnedNamedReaderManifestSegmentVerifiedCount",
              "sourceOwnedNamedReaderManifestSegmentUnverifiedCount"):
    assert field not in no_named, (field, no_named)
no_named_delta = deep.sanitized_network_execution_delta(
    {"tests": []}, {"tests": []}
)
for field in ("sourceOwnedNamedReaderPageIdentityVerifiedDelta",
              "sourceOwnedNamedReaderPageIdentityUnverifiedDelta",
              "sourceOwnedNamedReaderCandidatesDelta",
              "sourceOwnedNamedReaderAttemptDelta",
              "sourceOwnedNamedReaderTerminalDelta",
              "sourceOwnedNamedReaderUnownedLinksIgnoredDelta",
              "sourceOwnedNamedReaderRouteBudgetExhaustedDelta",
              "sourceOwnedNamedReaderManifestSegmentVerifiedDelta",
              "sourceOwnedNamedReaderManifestSegmentUnverifiedDelta"):
    assert field not in no_named_delta, (field, no_named_delta)

named_observed = {"tests": [{
    "brain_causal_events": {
        "source_owned_named_reader_page_identity_verified": 1,
        "source_owned_named_reader_page_identity_unverified": 2,
        "source_owned_named_reader_candidates": 1,
        "source_owned_named_reader_attempted": 18,
        "source_owned_named_reader_terminal": 2,
        "source_owned_named_reader_unowned_links_ignored": 1,
        "source_owned_named_reader_route_budget_exhausted": 6,
        "source_owned_named_reader_manifest_segment_verified": 1,
        "source_owned_named_reader_manifest_segment_unverified": 3,
        "signed_media_url": "https://private.example/hls?token=redact",
    },
    "network_observations": [],
}]}
named_summary = deep.sanitized_network_execution_summary(named_observed)
named_delta = deep.sanitized_network_execution_delta({"tests": []}, named_observed)
for field, count in (("sourceOwnedNamedReaderPageIdentityVerifiedCount", 1),
                     ("sourceOwnedNamedReaderPageIdentityUnverifiedCount", 2),
                     ("sourceOwnedNamedReaderCandidatesCount", 1),
                     ("sourceOwnedNamedReaderAttemptCount", 18),
                     ("sourceOwnedNamedReaderTerminalCount", 2),
                     ("sourceOwnedNamedReaderUnownedLinksIgnoredCount", 1),
                     ("sourceOwnedNamedReaderRouteBudgetExhaustedCount", 6),
                     ("sourceOwnedNamedReaderManifestSegmentVerifiedCount", 1),
                     ("sourceOwnedNamedReaderManifestSegmentUnverifiedCount", 3)):
    assert named_summary[field] == count, named_summary
    assert sanitize_network_execution_summary(named_summary)[field] == count
for field, count in (("sourceOwnedNamedReaderPageIdentityVerifiedDelta", 1),
                     ("sourceOwnedNamedReaderPageIdentityUnverifiedDelta", 2),
                     ("sourceOwnedNamedReaderCandidatesDelta", 1),
                     ("sourceOwnedNamedReaderAttemptDelta", 18),
                     ("sourceOwnedNamedReaderTerminalDelta", 2),
                     ("sourceOwnedNamedReaderUnownedLinksIgnoredDelta", 1),
                     ("sourceOwnedNamedReaderRouteBudgetExhaustedDelta", 6),
                     ("sourceOwnedNamedReaderManifestSegmentVerifiedDelta", 1),
                     ("sourceOwnedNamedReaderManifestSegmentUnverifiedDelta", 3)):
    assert named_delta[field] == count, named_delta
    assert sanitize_network_execution_delta(named_delta)[field] == count
assert "private.example" not in repr(named_summary)
assert "private.example" not in repr(named_delta)
for value in (True, 1.5, {}, [], "invalid"):
    fake = {"tests": [{"brain_causal_events": {
        "source_owned_named_reader_terminal": value,
    }}]}
    assert "sourceOwnedNamedReaderTerminalCount" not in (
        deep.sanitized_network_execution_summary(fake)
    ), value

print("FIELD_NAMED_READER_TELEMETRY optional=true source_page_identity=1 observed=18 terminal=2 budget=6 segment_verified=1 segment_rejected=3 historical_schema_stable=true")
