#!/usr/bin/env python3
"""Public, exact and privacy-safe media fixture coordinates for Brain replay."""
from __future__ import annotations
from typing import Any

def fixture_coordinate(value: Any) -> str:
    if not isinstance(value, dict): return ""
    kind = str(value.get("mediaType") or "").strip().casefold()
    item = str(value.get("tmdbId") or "").strip()
    if kind not in {"movie", "tv", "anime"} or not item.isascii() or not item.isdigit() or not 1 <= len(item) <= 12 or int(item) == 0: return ""
    try:
        season = int(value.get("season") or 0)
        episode = int(value.get("episode") or 0)
    except (ValueError,TypeError): return ""
    if not 0 <= season <= 999 or not 0 <= episode <= 999: return ""
    if (kind == "movie" and (season or episode)) or (kind != "movie" and (not season or not episode)): return ""
    return f"{kind}:{int(item)}:{season}:{episode}"

def positive_fixture_coordinates(health_result: Any) -> list[str]:
    if not isinstance(health_result, dict): return []
    found: set[str] = set()
    for row in (health_result.get("tests") or [])[:60]:
        if not isinstance(row, dict): continue
        try:
            playable = int(row.get("streams_playable") or 0)
            contradictions = int(row.get("identity_contradiction_count") or 0)
        except (ValueError, TypeError): continue
        if playable > 0 and contradictions == 0:
            key = fixture_coordinate(row.get("fixture"))
            if key: found.add(key)
    return sorted(found)[:20]
