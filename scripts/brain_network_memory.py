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
_SENSITIVE_FIELD = re.compile(r"key|token|auth|signature|secret|password|cookie|session|nonce", re.IGNORECASE)
_RESPONSE_FIELD = re.compile(
    r"^[A-Za-z_$][\w$-]{0,47}(?:\[\])?"
    r"(?:\.[A-Za-z_$][\w$-]{0,47}(?:\[\])?){0,5}$"
)


def _bounded(value: object, limit: int = 10000) -> int:
    try:
        return max(0, min(limit, int(value or 0)))
    except (TypeError, ValueError, OverflowError):
        return 0


def _signed(value: object, limit: int = 10000) -> int:
    try:
        return max(-limit, min(limit, int(value or 0)))
    except (TypeError, ValueError, OverflowError):
        return 0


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
        "stageRankDelta": _signed(value.get("stageRankDelta"), 16),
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
    return out
