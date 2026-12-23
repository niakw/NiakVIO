#!/usr/bin/env python3
"""Reusable Provider v3 Lego for source-owned named reader recovery.

The provider owns the source page. Named reader origins come only from the
curated, provider-owned source_reader_origins list and are discovery hints, not
terminal playback authority. The generated runtime keeps the audited V5 media
proof, source identity and fail-closed gates.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Any

from provider_patch_blocks import replace_managed_fix

MANAGED_FIX_ID = "PROVIDER.GENERIC.SOURCE_OWNED_NAMED_READER.RUNTIME.V1"
GENERIC_REUSABLE = True
MARKER = "NIAKVIO_SOURCE_OWNED_NAMED_READER_RUNTIME_V1"

V5_PATH = Path(__file__).resolve().parent / "adaptive_runtime_recovery_v5.py"
_spec = importlib.util.spec_from_file_location("nuvio_adaptive_runtime_recovery_v5_lego", V5_PATH)
if _spec is None or _spec.loader is None:
    raise RuntimeError(f"cannot load {V5_PATH}")
_v5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_v5)


def _string_list(value: Any, *, limit: int = 64) -> list[str]:
    if not isinstance(value, (list, tuple)):
        return []
    out: list[str] = []
    for item in value:
        text = str(item or "").strip()
        if text and text not in out:
            out.append(text)
        if len(out) >= limit:
            break
    return out


def apply(
    text: str,
    options: dict[str, Any] | None = None,
    context: dict[str, Any] | None = None,
    **_kwargs: Any,
) -> str:
    raw = dict(options or {})
    provider_id = str(
        raw.get("provider")
        or raw.get("providerId")
        or (context or {}).get("provider_id")
        or ""
    ).strip().casefold().replace("_", "-")
    if not provider_id:
        raise ValueError("source-owned named reader Lego requires provider")
    context_provider = str((context or {}).get("provider_id") or "").strip().casefold().replace("_", "-")
    if context_provider and context_provider != provider_id:
        raise ValueError(
            f"source-owned named reader Lego provider mismatch: {provider_id} != {context_provider}"
        )
    base_url = str(raw.get("base_url") or raw.get("baseUrl") or "").strip().rstrip("/")
    if not base_url.startswith(("http://", "https://")):
        raise ValueError("source-owned named reader Lego requires HTTP(S) base_url")
    origins = [
        value.rstrip("/")
        for value in _string_list(raw.get("source_reader_origins") or raw.get("sourceReaderOrigins"), limit=3)
        if value.startswith(("http://", "https://"))
    ][:3]
    if not origins:
        raise ValueError("source-owned named reader Lego requires source_reader_origins")
    cfg = {
        "provider_name": str(raw.get("provider_name") or raw.get("providerName") or provider_id),
        "base_url": base_url,
        "types": _string_list(raw.get("types"), limit=3) or ["movie"],
        "endpoint_origins": _string_list(raw.get("endpoint_origins"), limit=32),
        "source_reader_origins": origins,
        "search_paths": _string_list(raw.get("search_paths"), limit=64),
        "direct_paths": _string_list(raw.get("direct_paths"), limit=64),
        "transition_prefixes": _string_list(raw.get("transition_prefixes"), limit=24),
        "request_recipes": list(raw.get("request_recipes") or [])[:32]
        if isinstance(raw.get("request_recipes"), list)
        else [],
        "contract_probes": list(raw.get("contract_probes") or [])[:6]
        if isinstance(raw.get("contract_probes"), list)
        else [],
        "scripted_request_mining": bool(raw.get("scripted_request_mining") or raw.get("scriptedRequestMining")),
        "document_request_mining": bool(raw.get("document_request_mining") or raw.get("documentRequestMining")),
        "session_bootstrap": bool(raw.get("session_bootstrap") or raw.get("sessionBootstrap")),
        "alias_search": bool(raw.get("alias_search") or raw.get("aliasSearch")),
        "runtime_response_salvage": bool(
            raw.get("runtime_response_salvage") or raw.get("runtimeResponseSalvage")
        ),
        "new_strategy_id": str(raw.get("new_strategy_id") or raw.get("strategyId") or ""),
        "experiment_failure_class": str(raw.get("experiment_failure_class") or raw.get("failureClass") or ""),
        "experiment_variant": raw.get("experiment_variant", raw.get("experimentVariant", 0)),
        "experiment_generation": raw.get("experiment_generation", raw.get("experimentGeneration", 1)),
        "negative_memory_matches": raw.get("negative_memory_matches", 0),
        "repair_focus": str(raw.get("repair_focus") or "media-extraction"),
        "census_status": str(raw.get("census_status") or ""),
        "max_reader_attempts": raw.get("max_reader_attempts", 18),
        "max_reader_route_visits": raw.get("max_reader_route_visits", 12),
        "max_pages": raw.get("max_pages", 10),
        "max_embeds": max(1, min(int(raw.get("max_embeds") or 40), 40)),
        "max_depth": raw.get("max_depth", 3),
        "max_recipe_passes": raw.get("max_recipe_passes", 3),
        "timeout_ms": raw.get("timeout_ms", 12000),
        "user_agent": str(raw.get("user_agent") or ""),
        "blocked_hosts": _string_list(raw.get("blocked_hosts"), limit=64),
        "blocked_path_patterns": _string_list(raw.get("blocked_path_patterns"), limit=64),
    }
    if not cfg["scripted_request_mining"] or not cfg["document_request_mining"]:
        raise ValueError("source-owned named reader Lego requires scripted/document request mining")
    wrapper = _v5.apply("", options=cfg).strip()
    old_params = (
        'var target=new URL(u);Object.keys(params).forEach(function(k)'
        '{target.searchParams.set(k,s(params[k]))});u=target.toString()'
    )
    new_params = (
        'var target=String(u),hash="",hi=target.indexOf("#");'
        'if(hi>=0){hash=target.slice(hi);target=target.slice(0,hi)}'
        'var qi=target.indexOf("?"),root=qi>=0?target.slice(0,qi):target,'
        'baseQ=qi>=0?target.slice(qi+1):"",pairs=[];if(baseQ)pairs.push(baseQ);'
        'Object.keys(params).forEach(function(k){pairs.push(encodeURIComponent(k)+"="+encodeURIComponent(s(params[k])))});'
        'u=root+(pairs.length?"?"+pairs.join("&"):"")+hash'
    )
    if wrapper.count(old_params) != 1:
        raise ValueError("source-owned named reader Lego lost URL parameter builder")
    wrapper = wrapper.replace(old_params, new_params, 1)
    if "searchParams.set(" in wrapper or "searchParams.delete(" in wrapper:
        raise ValueError("source-owned named reader Lego retains QuickJS-incompatible URLSearchParams mutation")
    if "NUVIO_VERIFIED_MEDIA_RUNTIME_RECOVERY_V5:" not in wrapper:
        raise ValueError("source-owned named reader Lego lost V5 marker")
    if "function sourceOwnedMoviePageIdentity" not in wrapper:
        raise ValueError("source-owned named reader Lego lost source identity function")
    if "}(" not in wrapper or "sourceReaderOrigins" not in wrapper:
        raise ValueError("source-owned named reader Lego lost source reader config")
    return replace_managed_fix(
        text,
        MANAGED_FIX_ID,
        wrapper,
        data={
            "runtimeFamily": "source-owned-named-reader-v1",
            "identity": "source-owned-reader-page-tmdb-v1",
            "sourceReaderDiscoveryOnly": True,
            "terminalProofRequired": True,
            "genericReusable": True,
            "legacyExecutableSeed": False,
            "upstreamJsExecuted": False,
        },
    )


if __name__ == "__main__":
    raise SystemExit("patch module only")
