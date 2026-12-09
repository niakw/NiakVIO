#!/usr/bin/env python3
"""Bounded, safe request-template transfer from executed Fast to Learning.

Only current-observation template shapes are eligible. No raw requests,
headers/values, URLs with secret query keys, signed HLS or private tokens.
This is a non-authoritative replay input, never a successful repair.
"""
from __future__ import annotations

import json
import re
from typing import Any
from urllib.parse import parse_qsl, urlparse


def safe_observation_recipes(value: Any, *, owned_hosts: set[str] | None = None) -> list[dict[str, Any]]:
    if not isinstance(value, list) or not 0 < len(value) <= 32:
        return []
    from adaptive_runtime import runtime_repair as runtime
    output: list[dict[str, Any]] = []
    for raw in value:
        if not isinstance(raw, dict) or raw.get("source") != "current-observation":
            return []
        recipe = runtime._safe_request_recipe(raw, peer=False)
        if not recipe:
            return []
        route = str(recipe.get("route") or "")
        if "://" in route or "\\" in route or "\r" in route or "\n" in route:
            return []
        query = route.partition("?")[2]
        if any(runtime._SENSITIVE_REQUEST_KEY.search(key)
               for key, _value in parse_qsl(query, keep_blank_values=True)):
            return []
        body = recipe.get("body") or {}
        if any(runtime._SENSITIVE_REQUEST_KEY.search(key) for key in body):
            return []
        origin = str(recipe.get("origin") or "")
        if origin:
            parsed = urlparse(origin)
            if (parsed.username or parsed.password or parsed.query or parsed.fragment
                    or parsed.path not in {"", "/"}):
                return []
        if owned_hosts is not None:
            if not runtime.provider_owned_observation_origin(origin, owned_hosts):
                return []
        recipe["source"] = "current-observation"
        # This requires every source field to survive sanitizer normalization,
        # so a lossy normalization cannot silently create different JS bytes.
        if recipe != raw:
            return []
        output.append(recipe)
    if len(json.dumps(output, separators=(",", ":"), ensure_ascii=True)) > 48000:
        return []
    return output

def safe_source_generation_plan(
    raw: Any, *, provider: str, parent_sha: str, profile: str,
) -> dict[str, Any]:
    """Freeze source-executed planner enums, tied to the exact parent SHA.

    Never transfer full model prompts, request URLs, private observations,
    mutation authority, or proof. Only this allowlisted sandbox prior.
    """
    if not isinstance(raw, dict):
        return {}
    provider = str(provider or "").strip().casefold().replace("_", "-")
    parent_sha = str(parent_sha or "").strip().casefold()
    profile = str(profile or "").strip().casefold()
    failure = str(raw.get("failureClass") or "").strip().casefold()
    evolved = str(raw.get("postExhaustionStrategyProfile") or "").strip().casefold()
    if evolved:
        from adaptive_runtime import runtime_repair as runtime
        if (evolved != profile or not runtime._is_causal_strategy_profile(evolved)
                or raw.get("forcePreferredRequested") or raw.get("forcePreferredSelected") is True):
            return {}
    cats = raw.get("targetCategories")
    variant = raw.get("experimentVariant")
    generation = raw.get("experimentGeneration")
    negatives = raw.get("negativeMemoryMatches")
    if not (
        re.fullmatch(r"[a-z0-9][a-z0-9-]{0,95}", provider)
        and re.fullmatch(r"[a-f0-9]{64}", parent_sha)
        and re.fullmatch(r"[a-z][a-z0-9_]{0,95}", profile)
        and str(raw.get("providerId") or "").strip().casefold().replace("_", "-") == provider
        and str(raw.get("parentArtifactSha256") or "").strip().casefold() == parent_sha
        and raw.get("action") == "probe-targeted-repair"
        and isinstance(raw.get("allowedProfiles"), list)
        and profile in raw["allowedProfiles"]
        and raw.get("llmAdvisorApplied") is not True
        and not raw.get("historicalStrategyProfile")
        and failure in {"search_gap", "route_proven_gap", "chain_terminal_gap",
                        "media_extraction_gap", "variant_coverage_gap",
                        "transport_blocked", "unknown_failure"}
        and type(variant) is int and 0 <= variant <= 4
        and type(generation) is int and 1 <= generation <= 8
        and type(negatives) is int and 0 <= negatives <= 10000
        and isinstance(cats, list) and len(cats) <= 3
        and all(c in {"movie", "tv", "anime"} for c in cats)
        and len(set(cats)) == len(cats)
    ):
        return {}
    return {
        "providerId": provider, "parentArtifactSha256": parent_sha,
        "action": "probe-targeted-repair", "allowedProfiles": [profile],
        "llmAdvisorApplied": False, "postExhaustionStrategyProfile": evolved,
        "historicalStrategyProfile": "", "failureClass": failure,
        "experimentVariant": variant, "experimentGeneration": generation,
        "targetCategories": list(cats), "negativeMemoryMatches": negatives,
    }
