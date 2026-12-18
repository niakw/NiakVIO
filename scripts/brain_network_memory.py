#!/usr/bin/env python3
"""Sanitize inert Brain network-execution evidence for cross-phase memory.

Only aggregate counters/enums and response-schema field names/types cross the
boundary. No response values, URLs, hosts, headers, cookies, bodies or tokens
are accepted here.
"""
from __future__ import annotations

import re
from typing import Any

_ALLOWED_METHODS = {"GET", "POST", "HEAD"}
_ALLOWED_STAGES = {"search", "content_lookup", "detail", "episode", "player", "media", "provider_fetch", "other"}
_ALLOWED_KINDS = {"html", "json", "javascript", "text", "binary", "media"}
_ALLOWED_FIELD_TYPES = {"string", "number", "boolean", "object", "array", "null"}
_ALLOWED_SCRIPT_RESOURCE_KINDS = {"absolute_url", "protocol_relative_url", "root_relative_url", "relative_path"}
_ALLOWED_SCRIPT_RESOURCE_ROLES = {"app_entry", "start_entry", "chunk", "other_script"}
_ALLOWED_SCRIPT_RESOURCE_LOCATIONS = {"src_attribute", "inline_import"}
_ALLOWED_SCRIPT_RESOURCE_ORIGINS = {"same_origin", "cross_origin", "unknown"}
_CONTINUATION_INTERNAL_FIELDS = (
    # Named-reader source discovery is not playback: only aggregate counts.
    "sourceOwnedNamedReaderPageIdentityVerifiedCount",
    "sourceOwnedNamedReaderPageIdentityUnverifiedCount",
    "sourceOwnedNamedReaderCandidatesCount",
    "sourceOwnedNamedReaderAttemptCount",
    "sourceOwnedNamedReaderTerminalCount",
    "sourceOwnedNamedReaderUnownedLinksIgnoredCount",
    "sourceOwnedNamedReaderRouteBudgetExhaustedCount",
    "sourceOwnedNamedReaderManifestSegmentVerifiedCount",
    "sourceOwnedNamedReaderManifestSegmentUnverifiedCount",
    # Same-origin reader-script diagnostics are inert evidence, not proof.
    "playerExternalScriptCandidatesFoundCount",
    "playerExternalScriptCandidatesEmptyCount",
    "playerObservedReaderHtmlSelectedCount",
    "playerObservedReaderScriptCandidatesCount",
    "playerObservedReaderScriptEmptyCount",
    "playerObservedReaderBootstrapDocsCount",
    "playerObservedReaderEmbeddedCandidateCount",
    "playerObservedReaderEmbeddedTerminalCount",
    "playerTypedHosterReaderTerminalCount",
    "playerTypedHosterTerminalCount",
    "playerExternalScriptTagsSeenCount",
    "playerExternalScriptSrcMissingCount",
    "playerExternalScriptSrcSeenCount",
    "playerExternalScriptUrlInvalidCount",
    "playerExternalScriptOriginRejectedCount",
    "playerExternalScriptDuplicateCount",
    "playerExternalScriptFetchAttemptedCount",
    "playerExternalScriptResponseMissingCount",
    "playerExternalScriptResponse4xxCount",
    "playerExternalScriptResponse5xxCount",
    "playerExternalScriptResponseOtherCount",
    "playerExternalScriptRedirectRejectedCount",
    "playerExternalScriptResponse2xxCount",
    "playerExternalScriptLengthRejectedCount",
    "playerExternalScriptTypeRejectedCount",
    "playerExternalScriptHtmlRejectedCount",
    "playerExternalScriptCodeAcceptedCount",
    "playerExternalScriptStaticRequestsEmptyCount",
    "playerExternalScriptRequestCandidateCount",
    "playerExternalScriptRequestOriginRejectedCount",
    "playerExternalScriptRequestExecutedCount",
    "playerExternalScriptRequestResponseAcceptedCount",
    "playerExternalScriptRequestResponseMissingCount",
    "playerExternalScriptFetchOrParseErrorCount",
    "playerContinuationInvocationCount",
    "playerContinuationDocumentCount",
    "playerContinuationRowExtractedCount",
    "playerContinuationOriginRejectedCount",
    "playerContinuationFingerprintDuplicateCount",
    "playerContinuationUrlDuplicateCount",
    "playerContinuationRowExecutedCount",
    "playerContinuationExternalScriptCount",
    "playerContinuationExternalFetchAcceptedCount",
    "playerContinuationExternalLengthRejectedCount",
    "playerContinuationExternalTypeRejectedCount",
    "playerContinuationExternalHtmlRejectedCount",
    "playerContinuationExternalCodeAcceptedCount",
    "playerContinuationExternalRowExtractedCount",
    "playerContinuationExternalOriginRejectedCount",
    "playerContinuationExternalRowExecutedCount",
    "playerContinuationExternalDocumentProducedCount",
    "playerContinuationExternalRowResponse2xxCount",
    "playerContinuationExternalRowResponse3xxCount",
    "playerContinuationExternalRowResponse4xxCount",
    "playerContinuationExternalRowResponse401Count",
    "playerContinuationExternalRowResponse403Count",
    "playerContinuationExternalRowResponse404Count",
    "playerContinuationExternalRow404PathPlayerRootBareCount",
    "playerContinuationExternalRow404PathPlayerRootSingleNumericCount",
    "playerContinuationExternalRow404PathPlayerRootSingleIdlikeCount",
    "playerContinuationExternalRow404PathPlayerRootSingleSlugCount",
    "playerContinuationExternalRow404PathPlayerRootMultiCount",
    "playerContinuationExternalRow404PathPlayerNestedCount",
    "playerContinuationExternalRow404PathOtherCount",
    "playerContinuationExternalRow404QueryPresentCount",
    "playerContinuationExternalRow404QueryAbsentCount",
    "playerContinuationExternalRowResponse405Count",
    "playerContinuationExternalRowResponse409Count",
    "playerContinuationExternalRowResponse422Count",
    "playerContinuationExternalRowResponse429Count",
    "playerContinuationExternalRowResponse4xxOtherCount",
    "playerContinuationExternalRowMethodGetCount",
    "playerContinuationExternalRowMethodPostCount",
    "playerContinuationExternalRowBodyNoneCount",
    "playerContinuationExternalRowBodyJsonCount",
    "playerContinuationExternalRowBodyFormCount",
    "playerContinuationExternalRowBodyRawCount",
    "playerContinuationExternalRowBodyOtherCount",
    "playerContinuationExternalRowCookiePresentCount",
    "playerContinuationExternalRowCookieAbsentCount",
    "playerContinuationExternalRowResponse5xxCount",
    "playerContinuationExternalRowResponseOtherCount",
    "playerContinuationExternalRowNetworkErrorCount",
    "playerContinuationExternalRowRedirectSameOriginCount",
    "playerContinuationExternalRowRedirectCrossOriginCount",
    "playerContinuationExternalRowRedirectInvalidCount",
    "playerContinuationExternalCallCount",
    "playerContinuationExternalFetchCallCount",
    "playerContinuationExternalMemberCallCount",
    "playerContinuationExternalAjaxCallCount",
    "playerContinuationExternalXhrCallCount",
    "playerContinuationExternalStaticUrlRejectedCount",
    "playerContinuationExternalBodyRejectedCount",
    "playerContinuationExternalIntentRejectedCount",
    "playerContinuationExternalIntentSensitiveRejectedCount",
    "playerContinuationExternalIntentPlayerPathRejectedCount",
    "playerContinuationExternalIntentOtherRejectedCount",
    "playerContinuationExternalStaticCandidateAcceptedCount",
    "playerContinuationExternalDirectLiteralMemberResolvedCount",
    "playerContinuationExternalUrlValueUnresolvedCount",
    "playerContinuationExternalUrlAddressRejectedCount",
    "playerContinuationExternalUrlOriginRejectedCount",
    "playerContinuationExternalUrlShapeIdentifierCount",
    "playerContinuationExternalUrlShapeMemberCount",
    "playerContinuationExternalUrlShapeTemplateCount",
    "playerContinuationExternalUrlShapeConcatCount",
    "playerContinuationExternalUrlShapeCallCount",
    "playerContinuationExternalUrlShapeConditionalCount",
    "playerContinuationExternalUrlShapeOtherCount",
    "playerContinuationExternalUrlIdentifierCollectedUnresolvedCount",
    "playerContinuationExternalUrlIdentifierDeclarationUncollectedCount",
    "playerContinuationExternalUrlIdentifierNoDeclarationCount",
    "playerContinuationExternalUrlIdentifierRhsIdentifierCount",
    "playerContinuationExternalUrlIdentifierRhsMemberCount",
    "playerContinuationExternalUrlIdentifierRhsTemplateCount",
    "playerContinuationExternalUrlIdentifierRhsConcatCount",
    "playerContinuationExternalUrlIdentifierRhsCallCount",
    "playerContinuationExternalUrlIdentifierRhsConditionalCount",
    "playerContinuationExternalUrlIdentifierRhsOtherCount",
)
_CONTINUATION_INTERNAL_DELTA_FIELDS = (
    "sourceOwnedNamedReaderPageIdentityVerifiedDelta",
    "sourceOwnedNamedReaderPageIdentityUnverifiedDelta",
    "sourceOwnedNamedReaderCandidatesDelta",
    "sourceOwnedNamedReaderAttemptDelta",
    "sourceOwnedNamedReaderTerminalDelta",
    "sourceOwnedNamedReaderUnownedLinksIgnoredDelta",
    "sourceOwnedNamedReaderRouteBudgetExhaustedDelta",
    "sourceOwnedNamedReaderManifestSegmentVerifiedDelta",
    "sourceOwnedNamedReaderManifestSegmentUnverifiedDelta",
    "playerExternalScriptCandidatesFoundDelta",
    "playerExternalScriptCandidatesEmptyDelta",
    "playerObservedReaderHtmlSelectedDelta",
    "playerObservedReaderScriptCandidatesDelta",
    "playerObservedReaderScriptEmptyDelta",
    "playerObservedReaderBootstrapDocsDelta",
    "playerObservedReaderEmbeddedCandidateDelta",
    "playerObservedReaderEmbeddedTerminalDelta",
    "playerTypedHosterReaderTerminalDelta",
    "playerTypedHosterTerminalDelta",
    "playerExternalScriptTagsSeenDelta",
    "playerExternalScriptSrcMissingDelta",
    "playerExternalScriptSrcSeenDelta",
    "playerExternalScriptUrlInvalidDelta",
    "playerExternalScriptOriginRejectedDelta",
    "playerExternalScriptDuplicateDelta",
    "playerExternalScriptFetchAttemptedDelta",
    "playerExternalScriptResponseMissingDelta",
    "playerExternalScriptResponse4xxDelta",
    "playerExternalScriptResponse5xxDelta",
    "playerExternalScriptResponseOtherDelta",
    "playerExternalScriptRedirectRejectedDelta",
    "playerExternalScriptResponse2xxDelta",
    "playerExternalScriptLengthRejectedDelta",
    "playerExternalScriptTypeRejectedDelta",
    "playerExternalScriptHtmlRejectedDelta",
    "playerExternalScriptCodeAcceptedDelta",
    "playerExternalScriptStaticRequestsEmptyDelta",
    "playerExternalScriptRequestCandidateDelta",
    "playerExternalScriptRequestOriginRejectedDelta",
    "playerExternalScriptRequestExecutedDelta",
    "playerExternalScriptRequestResponseAcceptedDelta",
    "playerExternalScriptRequestResponseMissingDelta",
    "playerExternalScriptFetchOrParseErrorDelta",
    "playerContinuationInvocationDelta",
    "playerContinuationDocumentDelta",
    "playerContinuationRowExtractedDelta",
    "playerContinuationOriginRejectedDelta",
    "playerContinuationFingerprintDuplicateDelta",
    "playerContinuationUrlDuplicateDelta",
    "playerContinuationRowExecutedDelta",
    "playerContinuationExternalScriptDelta",
    "playerContinuationExternalFetchAcceptedDelta",
    "playerContinuationExternalLengthRejectedDelta",
    "playerContinuationExternalTypeRejectedDelta",
    "playerContinuationExternalHtmlRejectedDelta",
    "playerContinuationExternalCodeAcceptedDelta",
    "playerContinuationExternalRowExtractedDelta",
    "playerContinuationExternalOriginRejectedDelta",
    "playerContinuationExternalRowExecutedDelta",
    "playerContinuationExternalDocumentProducedDelta",
    "playerContinuationExternalRowResponse2xxDelta",
    "playerContinuationExternalRowResponse3xxDelta",
    "playerContinuationExternalRowResponse4xxDelta",
    "playerContinuationExternalRowResponse401Delta",
    "playerContinuationExternalRowResponse403Delta",
    "playerContinuationExternalRowResponse404Delta",
    "playerContinuationExternalRow404PathPlayerRootBareDelta",
    "playerContinuationExternalRow404PathPlayerRootSingleNumericDelta",
    "playerContinuationExternalRow404PathPlayerRootSingleIdlikeDelta",
    "playerContinuationExternalRow404PathPlayerRootSingleSlugDelta",
    "playerContinuationExternalRow404PathPlayerRootMultiDelta",
    "playerContinuationExternalRow404PathPlayerNestedDelta",
    "playerContinuationExternalRow404PathOtherDelta",
    "playerContinuationExternalRow404QueryPresentDelta",
    "playerContinuationExternalRow404QueryAbsentDelta",
    "playerContinuationExternalRowResponse405Delta",
    "playerContinuationExternalRowResponse409Delta",
    "playerContinuationExternalRowResponse422Delta",
    "playerContinuationExternalRowResponse429Delta",
    "playerContinuationExternalRowResponse4xxOtherDelta",
    "playerContinuationExternalRowMethodGetDelta",
    "playerContinuationExternalRowMethodPostDelta",
    "playerContinuationExternalRowBodyNoneDelta",
    "playerContinuationExternalRowBodyJsonDelta",
    "playerContinuationExternalRowBodyFormDelta",
    "playerContinuationExternalRowBodyRawDelta",
    "playerContinuationExternalRowBodyOtherDelta",
    "playerContinuationExternalRowCookiePresentDelta",
    "playerContinuationExternalRowCookieAbsentDelta",
    "playerContinuationExternalRowResponse5xxDelta",
    "playerContinuationExternalRowResponseOtherDelta",
    "playerContinuationExternalRowNetworkErrorDelta",
    "playerContinuationExternalRowRedirectSameOriginDelta",
    "playerContinuationExternalRowRedirectCrossOriginDelta",
    "playerContinuationExternalRowRedirectInvalidDelta",
    "playerContinuationExternalCallDelta",
    "playerContinuationExternalFetchCallDelta",
    "playerContinuationExternalMemberCallDelta",
    "playerContinuationExternalAjaxCallDelta",
    "playerContinuationExternalXhrCallDelta",
    "playerContinuationExternalStaticUrlRejectedDelta",
    "playerContinuationExternalBodyRejectedDelta",
    "playerContinuationExternalIntentRejectedDelta",
    "playerContinuationExternalIntentSensitiveRejectedDelta",
    "playerContinuationExternalIntentPlayerPathRejectedDelta",
    "playerContinuationExternalIntentOtherRejectedDelta",
    "playerContinuationExternalStaticCandidateAcceptedDelta",
    "playerContinuationExternalDirectLiteralMemberResolvedDelta",
    "playerContinuationExternalUrlValueUnresolvedDelta",
    "playerContinuationExternalUrlAddressRejectedDelta",
    "playerContinuationExternalUrlOriginRejectedDelta",
    "playerContinuationExternalUrlShapeIdentifierDelta",
    "playerContinuationExternalUrlShapeMemberDelta",
    "playerContinuationExternalUrlShapeTemplateDelta",
    "playerContinuationExternalUrlShapeConcatDelta",
    "playerContinuationExternalUrlShapeCallDelta",
    "playerContinuationExternalUrlShapeConditionalDelta",
    "playerContinuationExternalUrlShapeOtherDelta",
    "playerContinuationExternalUrlIdentifierCollectedUnresolvedDelta",
    "playerContinuationExternalUrlIdentifierDeclarationUncollectedDelta",
    "playerContinuationExternalUrlIdentifierNoDeclarationDelta",
    "playerContinuationExternalUrlIdentifierRhsIdentifierDelta",
    "playerContinuationExternalUrlIdentifierRhsMemberDelta",
    "playerContinuationExternalUrlIdentifierRhsTemplateDelta",
    "playerContinuationExternalUrlIdentifierRhsConcatDelta",
    "playerContinuationExternalUrlIdentifierRhsCallDelta",
    "playerContinuationExternalUrlIdentifierRhsConditionalDelta",
    "playerContinuationExternalUrlIdentifierRhsOtherDelta",
)
_SENSITIVE_FIELD = re.compile(r"key|token|auth|signature|secret|password|cookie|session|nonce", re.IGNORECASE)
_RESPONSE_FIELD = re.compile(
    r"^[A-Za-z_$][\w$-]{0,47}(?:\[\])?"
    r"(?:\.[A-Za-z_$][\w$-]{0,47}(?:\[\])?){0,5}$"
)


MAX_EXACT_INTEGER = (1 << 53) - 1  # Shared with JS Number.isSafeInteger.


def _strict_integer_telemetry(value: object) -> int | None:
    """Reject nonexact numeric telemetry before it can attest network work."""
    if value is None:
        return 0
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if abs(value) <= MAX_EXACT_INTEGER else None
    if isinstance(value, float):
        if not value.is_integer() or abs(value) > MAX_EXACT_INTEGER:
            return None
        return int(value)
    if isinstance(value, str):
        token = value.strip()
        if not re.fullmatch(r"[+-]?[0-9]+", token):
            return None
        try:
            number = int(token)
        except (ValueError, OverflowError):
            return None
        return number if abs(number) <= MAX_EXACT_INTEGER else None
    return None


def _bounded(value: object, limit: int = 10000) -> int:
    number = _strict_integer_telemetry(value)
    return max(0, min(limit, number)) if number is not None else 0


def _signed(value: object, limit: int = 10000) -> int:
    number = _strict_integer_telemetry(value)
    return max(-limit, min(limit, number)) if number is not None else 0


def response_field_token(path: object, field_type: object) -> str:
    name = str(path or "").strip()
    kind = str(field_type or "").strip().casefold()
    if (
        len(name) > 180
        or not _RESPONSE_FIELD.fullmatch(name)
        or _SENSITIVE_FIELD.search(name)
        or kind not in _ALLOWED_FIELD_TYPES
    ):
        return ""
    return f"{name}:{kind}"


def sanitize_player_response_fields(value: object, *, limit: int = 64) -> list[str]:
    if not isinstance(value, list):
        return []
    out: list[str] = []
    seen: set[str] = set()
    for raw in value[: max(1, min(256, limit * 4))]:
        text = str(raw or "").strip()
        if ":" not in text:
            continue
        path, kind = text.rsplit(":", 1)
        token = response_field_token(path, kind)
        if token and token not in seen:
            seen.add(token)
            out.append(token)
            if len(out) >= limit:
                break
    return sorted(out)


def sanitize_response_kinds(value: object) -> list[str]:
    if not isinstance(value, list):
        return []
    return sorted({
        str(item).strip().casefold()
        for item in value
        if str(item).strip().casefold() in _ALLOWED_KINDS
    })


def _sanitize_enum_list(value: object, allowed: set[str]) -> list[str]:
    if not isinstance(value, list):
        return []
    return sorted({
        str(item).strip().casefold()
        for item in value
        if str(item).strip().casefold() in allowed
    })


def _sanitize_status_buckets(value: object, *, signed: bool = False, limit: int = 256) -> dict[str, int]:
    source = value if isinstance(value, dict) else {}
    convert = _signed if signed else _bounded
    return {
        name: convert(source.get(name), limit)
        for name in ("2xx", "3xx", "4xx", "5xx", "network")
    }


def sanitize_network_execution_summary(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    buckets = value.get("statusBuckets") if isinstance(value.get("statusBuckets"), dict) else {}
    methods = sorted({str(item).upper() for item in value.get("methods") or [] if str(item).upper() in _ALLOWED_METHODS})
    stages = sorted({str(item).strip().casefold() for item in value.get("stages") or [] if str(item).strip().casefold() in _ALLOWED_STAGES})
    response_kinds = sanitize_response_kinds(value.get("responseKinds"))
    deepest = str(value.get("deepestStage") or "none").strip().casefold()
    if deepest not in _ALLOWED_STAGES | {"none"}:
        deepest = "none"
    out = {
        "schemaVersion": 1,
        "providerRequestCount": _bounded(value.get("providerRequestCount")),
        "successfulProviderRequestCount": _bounded(value.get("successfulProviderRequestCount")),
        "networkFailureCount": _bounded(value.get("networkFailureCount")),
        "statusBuckets": {name: _bounded(buckets.get(name)) for name in ("2xx", "3xx", "4xx", "5xx", "network")},
        "methods": methods,
        "stages": stages,
        "deepestStage": deepest,
        "responseKinds": response_kinds,
        "proofAuthority": False,
        "publicationAuthority": False,
        "rawAddressRetained": False,
        "headersRetained": False,
        "bodyRetained": False,
    }
    # Do not rewrite legacy observations with synthetic zero/empty values. The
    # stage-specific fields only exist when the producing runtime measured them.
    if "successfulPlayerResponseCount" in value:
        out["successfulPlayerResponseCount"] = _bounded(value.get("successfulPlayerResponseCount"))
    if "playerResponseKinds" in value:
        out["playerResponseKinds"] = sanitize_response_kinds(value.get("playerResponseKinds"))
    if "playerResponseFields" in value:
        out["playerResponseFields"] = sanitize_player_response_fields(value.get("playerResponseFields"))
    if "playerScriptResourceCount" in value:
        out["playerScriptResourceCount"] = _bounded(value.get("playerScriptResourceCount"), 256)
    if "playerInlineFieldCount" in value:
        out["playerInlineFieldCount"] = _bounded(value.get("playerInlineFieldCount"), 256)
    if "playerContinuationRequestCount" in value:
        out["playerContinuationRequestCount"] = _bounded(
            value.get("playerContinuationRequestCount"), 256
        )
    if "playerContinuationStatusBuckets" in value:
        out["playerContinuationStatusBuckets"] = _sanitize_status_buckets(
            value.get("playerContinuationStatusBuckets"), limit=256
        )
    if "playerContinuationResponseKinds" in value:
        out["playerContinuationResponseKinds"] = sanitize_response_kinds(
            value.get("playerContinuationResponseKinds")
        )
    if "externalScriptBootstrapRequestCount" in value:
        out["externalScriptBootstrapRequestCount"] = _bounded(
            value.get("externalScriptBootstrapRequestCount"), 256
        )
    if "externalScriptBootstrapStatusBuckets" in value:
        out["externalScriptBootstrapStatusBuckets"] = _sanitize_status_buckets(
            value.get("externalScriptBootstrapStatusBuckets"), limit=256
        )
    if "externalScriptBootstrapResponseKinds" in value:
        out["externalScriptBootstrapResponseKinds"] = sanitize_response_kinds(
            value.get("externalScriptBootstrapResponseKinds")
        )
    if "playerScriptResourceKinds" in value:
        out["playerScriptResourceKinds"] = _sanitize_enum_list(
            value.get("playerScriptResourceKinds"), _ALLOWED_SCRIPT_RESOURCE_KINDS
        )
    if "playerScriptResourceRoles" in value:
        out["playerScriptResourceRoles"] = _sanitize_enum_list(
            value.get("playerScriptResourceRoles"), _ALLOWED_SCRIPT_RESOURCE_ROLES
        )
    if "playerScriptResourceLocations" in value:
        out["playerScriptResourceLocations"] = _sanitize_enum_list(
            value.get("playerScriptResourceLocations"), _ALLOWED_SCRIPT_RESOURCE_LOCATIONS
        )
    if "playerScriptResourceOrigins" in value:
        out["playerScriptResourceOrigins"] = _sanitize_enum_list(
            value.get("playerScriptResourceOrigins"), _ALLOWED_SCRIPT_RESOURCE_ORIGINS
        )
    for field in _CONTINUATION_INTERNAL_FIELDS:
        if field in value:
            out[field] = _bounded(value.get(field), 256)
    return out


def sanitize_network_execution_delta(value: Any) -> dict[str, Any]:
    if not isinstance(value, dict):
        return {}
    raw_buckets = value.get("statusBucketDelta") if isinstance(value.get("statusBucketDelta"), dict) else {}
    parent = str(value.get("parentDeepestStage") or "none").strip().casefold()
    candidate = str(value.get("candidateDeepestStage") or "none").strip().casefold()
    if parent not in _ALLOWED_STAGES | {"none"}:
        parent = "none"
    if candidate not in _ALLOWED_STAGES | {"none"}:
        candidate = "none"
    out = {
        "schemaVersion": 1,
        "providerRequestDelta": _signed(value.get("providerRequestDelta")),
        "successfulProviderRequestDelta": _signed(value.get("successfulProviderRequestDelta")),
        "networkFailureDelta": _signed(value.get("networkFailureDelta")),
        "statusBucketDelta": {name: _signed(raw_buckets.get(name)) for name in ("2xx", "3xx", "4xx", "5xx", "network")},
        "newMethods": sorted({str(item).upper() for item in value.get("newMethods") or [] if str(item).upper() in _ALLOWED_METHODS}),
        "newStages": sorted({str(item).strip().casefold() for item in value.get("newStages") or [] if str(item).strip().casefold() in _ALLOWED_STAGES}),
        "newResponseKinds": sanitize_response_kinds(value.get("newResponseKinds")),
        "parentDeepestStage": parent,
        "candidateDeepestStage": candidate,
        # Invalid or explicitly null present ranks remain unobserved; a
        # completely absent legacy field still means zero.
        "stageRankDelta": (
            0 if "stageRankDelta" not in value
            else None if value["stageRankDelta"] is None
            or _strict_integer_telemetry(value["stageRankDelta"]) is None
            else max(-16, min(16, _strict_integer_telemetry(value["stageRankDelta"])))
        ),
        "stageAdvanced": value.get("stageAdvanced") is True,
        "proofAuthority": False,
        "publicationAuthority": False,
        "rawAddressRetained": False,
        "headersRetained": False,
        "bodyRetained": False,
    }
    if "successfulPlayerResponseDelta" in value:
        out["successfulPlayerResponseDelta"] = _signed(value.get("successfulPlayerResponseDelta"))
    if "newPlayerResponseKinds" in value:
        out["newPlayerResponseKinds"] = sanitize_response_kinds(value.get("newPlayerResponseKinds"))
    if "newPlayerResponseFields" in value:
        out["newPlayerResponseFields"] = sanitize_player_response_fields(value.get("newPlayerResponseFields"))
    if "playerScriptResourceDelta" in value:
        out["playerScriptResourceDelta"] = _signed(value.get("playerScriptResourceDelta"), 256)
    if "playerInlineFieldDelta" in value:
        out["playerInlineFieldDelta"] = _signed(value.get("playerInlineFieldDelta"), 256)
    if "playerContinuationRequestDelta" in value:
        out["playerContinuationRequestDelta"] = _signed(
            value.get("playerContinuationRequestDelta"), 256
        )
    if "playerContinuationStatusBucketDelta" in value:
        out["playerContinuationStatusBucketDelta"] = _sanitize_status_buckets(
            value.get("playerContinuationStatusBucketDelta"), signed=True, limit=256
        )
    if "newPlayerContinuationResponseKinds" in value:
        out["newPlayerContinuationResponseKinds"] = sanitize_response_kinds(
            value.get("newPlayerContinuationResponseKinds")
        )
    if "externalScriptBootstrapRequestDelta" in value:
        out["externalScriptBootstrapRequestDelta"] = _signed(
            value.get("externalScriptBootstrapRequestDelta"), 256
        )
    if "externalScriptBootstrapStatusBucketDelta" in value:
        out["externalScriptBootstrapStatusBucketDelta"] = _sanitize_status_buckets(
            value.get("externalScriptBootstrapStatusBucketDelta"), signed=True, limit=256
        )
    if "newExternalScriptBootstrapResponseKinds" in value:
        out["newExternalScriptBootstrapResponseKinds"] = sanitize_response_kinds(
            value.get("newExternalScriptBootstrapResponseKinds")
        )
    if "newPlayerScriptResourceKinds" in value:
        out["newPlayerScriptResourceKinds"] = _sanitize_enum_list(
            value.get("newPlayerScriptResourceKinds"), _ALLOWED_SCRIPT_RESOURCE_KINDS
        )
    if "newPlayerScriptResourceRoles" in value:
        out["newPlayerScriptResourceRoles"] = _sanitize_enum_list(
            value.get("newPlayerScriptResourceRoles"), _ALLOWED_SCRIPT_RESOURCE_ROLES
        )
    if "newPlayerScriptResourceLocations" in value:
        out["newPlayerScriptResourceLocations"] = _sanitize_enum_list(
            value.get("newPlayerScriptResourceLocations"), _ALLOWED_SCRIPT_RESOURCE_LOCATIONS
        )
    if "newPlayerScriptResourceOrigins" in value:
        out["newPlayerScriptResourceOrigins"] = _sanitize_enum_list(
            value.get("newPlayerScriptResourceOrigins"), _ALLOWED_SCRIPT_RESOURCE_ORIGINS
        )
    for field in _CONTINUATION_INTERNAL_DELTA_FIELDS:
        if field in value:
            out[field] = _signed(value.get(field), 256)
    return out
