#!/usr/bin/env python3
"""Fail-closed provider hub gate for disabled-provider reactivation.

A provider can be checked or repaired without a hub, but it must not be
reactivated unless the hub registry currently declares an active hub source.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import urlsplit

REMOVED_HUB_STATES = {"removed", "dead", "retired", "graveyard", "compromised"}
NON_AUTHORITATIVE_ROLES = {"supplementary", "reference", "discovery", "search", "manual"}


def canon(value: object) -> str:
    return str(value or "").strip().casefold().replace("_", "-")


def is_http_url(value: object) -> bool:
    if not isinstance(value, str):
        return False
    text = value.strip()
    if not text.casefold().startswith(("http://", "https://")):
        return False
    return bool(urlsplit(text).hostname)


def _active_source(source: Any, *, require_hub_type: bool) -> str:
    if not isinstance(source, dict):
        return ""
    kind = str(source.get("type") or "").strip().casefold()
    if require_hub_type and kind != "hub":
        return ""
    if kind not in {"hub", "telegram_public", "redirect"}:
        return ""
    role = str(source.get("role") or source.get("source_role") or "primary").strip().casefold()
    if role in NON_AUTHORITATIVE_ROLES:
        return ""
    state = str(source.get("source_status") or source.get("status") or "").strip().casefold()
    if state in REMOVED_HUB_STATES:
        return ""
    url = source.get("url")
    return url.strip() if is_http_url(url) else ""


def explicit_hub_url(cfg: Any) -> str:
    """Return the declared hub URL, or an empty string when no hub exists."""
    if not isinstance(cfg, dict):
        return ""
    state = str(cfg.get("hub_status") or "").strip().casefold()
    if state in REMOVED_HUB_STATES:
        return ""
    hub = cfg.get("hub")
    if is_http_url(hub):
        return str(hub).strip()
    for source in cfg.get("sources") or []:
        url = _active_source(source, require_hub_type=True)
        if url:
            return url
    return ""


def provider_hub_status(providers: Any, provider: str) -> dict[str, Any]:
    provider = canon(provider)
    mapping = providers if isinstance(providers, dict) else {}
    cfg = mapping.get(provider)
    if not isinstance(cfg, dict):
        for key, value in mapping.items():
            if canon(key) == provider and isinstance(value, dict):
                cfg = value
                break
    if not isinstance(cfg, dict):
        return {"provider": provider, "hasHub": False, "hubUrl": "", "reason": "missing_hub_registry_row"}
    url = explicit_hub_url(cfg)
    if not url:
        return {"provider": provider, "hasHub": False, "hubUrl": "", "reason": "missing_explicit_hub"}
    return {"provider": provider, "hasHub": True, "hubUrl": url, "reason": "declared_hub"}


def require_provider_hub(providers: Any, provider: str) -> dict[str, Any]:
    status = provider_hub_status(providers, provider)
    if status["hasHub"] is not True:
        raise RuntimeError(
            f"{canon(provider)}: reactivation blocked because no provider hub is declared "
            f"({status['reason']})"
        )
    return status
