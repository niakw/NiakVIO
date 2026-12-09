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


def safe_observation_recipes(value: Any) -> list[dict[str, Any]]:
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
        recipe["source"] = "current-observation"
        # This requires every source field to survive sanitizer normalization,
        # so a lossy normalization cannot silently create different JS bytes.
        if recipe != raw:
            return []
        output.append(recipe)
    if len(json.dumps(output, separators=(",", ":"), ensure_ascii=True)) > 48000:
        return []
    return output
